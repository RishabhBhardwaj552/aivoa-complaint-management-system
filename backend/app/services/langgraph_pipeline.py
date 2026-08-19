"""
LangGraph pipeline for the AI Complaint Intake Assistant.

Flow:
    extract_fields
        -> completeness_check
        -> risk_classification
        -> summarize
        -> root_cause_and_capa   (skipped if description too short to reason about)
        -> duplicate_check       (skipped if no candidate complaints supplied)
        -> END

Each node reads/writes a shared ComplaintState dict. Keeping the state as a
plain TypedDict (rather than passing individual args between functions) is
what makes this a LangGraph graph rather than just a chain of function calls -
every node can see the full accumulated context, and the graph is easy to
extend later (e.g. add a routing/QMS-classification node) without rewiring
every function signature.
"""
from typing import TypedDict, Optional, List, Dict, Any

from langgraph.graph import StateGraph, END

from app.config import get_settings
from app.services.groq_client import structured_completion

settings = get_settings()

REQUIRED_FIELDS = [
    "customer_name",
    "product_name",
    "batch_lot_number",
    "complaint_type",
    "complaint_description",
]


class ComplaintState(TypedDict, total=False):
    raw_text: str
    existing_complaints: List[Dict[str, Any]]  # candidates for duplicate check

    extracted: Dict[str, Any]
    field_confidence: Dict[str, float]

    completeness_score: float
    missing_fields: List[str]
    completeness_note: str

    risk_score: float
    risk_label: str
    risk_reasoning: str

    summary: str

    root_cause_suggestion: str
    capa_recommendation: str

    possible_duplicate_id: Optional[str]
    possible_duplicate_reason: Optional[str]

    errors: List[str]


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------

def extract_fields_node(state: ComplaintState) -> ComplaintState:
    """Pull structured fields out of the raw complaint text using the fast
    extraction model (openai/gpt-oss-20b). Also returns a rough 0-1 confidence per
    field so the frontend can visually flag anything the model guessed at."""
    system_prompt = (
        "You are a data extraction engine for a pharmaceutical Quality Management "
        "System. You read a raw customer complaint (email, letter, or free text) "
        "and extract structured fields. If a field is not mentioned in the text, "
        "return null for it - never invent values. Dates must be normalized to "
        "YYYY-MM-DD when a year is inferable, otherwise null. "
        "\n\ncustomer_name means the person or organization who submitted/reported "
        "this complaint (the sender - look at 'From:', a signature line, or who is "
        "speaking in first person), NOT the end patient or consumer who may be "
        "mentioned inside the narrative if they are a different, unnamed person. "
        "If the sender's name is given, use it even if the affected patient/consumer "
        "is anonymous within the same text."
        "\n\nquantity_affected and quantity_unit: report the total quantity of "
        "product impacted or quarantined as stated in the text (e.g. remaining "
        "stock, batch quantity affected), not a single sample/example unit "
        "mentioned in passing. Use whatever unit the text actually uses (kg, "
        "strips, capsules, units, tablets, etc.) rather than defaulting to kg."
        "\n\nRespond with a single JSON object with exactly two top-level keys: "
        "'fields' (the extracted values) and 'confidence' (a 0-1 score per field "
        "name in 'fields', reflecting how explicitly the text supported that value)."
        "\n\nThe 'fields' object must contain these keys: "
        "complaint_source, customer_name, product_name, product_strength_grade, "
        "batch_lot_number, manufacturing_date, expiry_date, quantity_affected, "
        "quantity_unit, complaint_type, complaint_date, complaint_description, "
        "initial_severity (one of Critical/Major/Minor), priority (one of High/Medium/Low)."
    )
    try:
        result = structured_completion(system_prompt, state["raw_text"])
        state["extracted"] = result.get("fields", {})
        state["field_confidence"] = result.get("confidence", {})
    except ValueError as exc:
        state.setdefault("errors", []).append(f"extraction_failed: {exc}")
        state["extracted"] = {}
        state["field_confidence"] = {}
    return state


def completeness_check_node(state: ComplaintState) -> ComplaintState:
    """Deterministic completeness scoring against the fields a QMS complaint
    record needs to be actionable, plus a short LLM-written note explaining
    why any missing field matters in a regulatory context (this is the part
    that's actually AI-driven - the scoring itself is plain arithmetic so it's
    fast and doesn't depend on the model being well-calibrated)."""
    extracted = state.get("extracted", {})
    missing = [f for f in REQUIRED_FIELDS if not extracted.get(f)]
    score = round((len(REQUIRED_FIELDS) - len(missing)) / len(REQUIRED_FIELDS), 2)

    state["completeness_score"] = score
    state["missing_fields"] = missing

    if not missing:
        state["completeness_note"] = "All required fields are present for triage."
        return state

    system_prompt = (
        "You are a QMS compliance assistant. Given a list of missing fields on a "
        "pharmaceutical customer complaint record, write ONE short sentence "
        "(under 30 words) explaining the compliance/investigation risk of "
        "submitting the record with these gaps. Respond as JSON: {\"note\": \"...\"}"
    )
    try:
        result = structured_completion(system_prompt, f"Missing fields: {missing}")
        state["completeness_note"] = result.get("note", "")
    except ValueError:
        state["completeness_note"] = f"Missing required fields: {', '.join(missing)}."
    return state


def risk_classification_node(state: ComplaintState) -> ComplaintState:
    """Classify complaint risk on a 0-100 scale with a label, based on product
    safety signals in the description (adverse events, contamination, dosage
    errors carry more weight than packaging/labeling complaints)."""
    extracted = state.get("extracted", {})
    system_prompt = (
        "You are a pharmacovigilance risk triage assistant for a QMS. Given a "
        "customer complaint's type and description, assign a risk_score from 0 "
        "to 100 and a risk_label from ['Low', 'Medium', 'High', 'Critical']. "
        "Weight signals of patient harm, contamination, or dosage/labeling errors "
        "heavily. Packaging or cosmetic defects without safety implications should "
        "score low. Respond as JSON: "
        "{\"risk_score\": number, \"risk_label\": string, \"reasoning\": string (<=25 words)}"
    )
    user_prompt = (
        f"Complaint type: {extracted.get('complaint_type')}\n"
        f"Description: {extracted.get('complaint_description')}\n"
        f"Severity as reported: {extracted.get('initial_severity')}"
    )
    try:
        result = structured_completion(
            system_prompt, user_prompt, model=settings.groq_reasoning_model, temperature=0.1
        )
        state["risk_score"] = float(result.get("risk_score", 0))
        state["risk_label"] = result.get("risk_label", "Low")
        state["risk_reasoning"] = result.get("reasoning", "")
    except (ValueError, TypeError):
        state["risk_score"] = 0.0
        state["risk_label"] = "Unclassified"
        state["risk_reasoning"] = "Risk classification failed; manual review required."
    return state


def summarize_node(state: ComplaintState) -> ComplaintState:
    """Two-sentence human-readable summary for quick reviewer scanning."""
    extracted = state.get("extracted", {})
    system_prompt = (
        "Summarize this pharmaceutical customer complaint in exactly 2 sentences "
        "for a quality reviewer who has not read the original text. Be factual, "
        "no speculation. Respond as JSON: {\"summary\": \"...\"}"
    )
    try:
        result = structured_completion(system_prompt, str(extracted), temperature=0.2)
        state["summary"] = result.get("summary", "")
    except ValueError:
        state["summary"] = ""
    return state


def root_cause_and_capa_node(state: ComplaintState) -> ComplaintState:
    """Suggest a likely root-cause category and a draft CAPA (Corrective and
    Preventive Action) recommendation. Skipped when there isn't enough
    description text to reason about, to avoid the model fabricating specifics."""
    extracted = state.get("extracted", {})
    description = extracted.get("complaint_description") or ""
    if len(description.strip()) < 15:
        state["root_cause_suggestion"] = ""
        state["capa_recommendation"] = ""
        return state

    system_prompt = (
        "You are a QMS investigation assistant. Given a complaint description, "
        "suggest ONE plausible root-cause category (e.g. 'Manufacturing deviation', "
        "'Packaging/labeling error', 'Cold-chain excursion', 'Raw material defect', "
        "'Customer handling/storage', 'Unable to determine from available data') and "
        "a one-sentence draft CAPA recommendation. This is a starting hypothesis for "
        "a human investigator, not a final finding. Respond as JSON: "
        "{\"root_cause_suggestion\": \"...\", \"capa_recommendation\": \"...\"}"
    )
    try:
        result = structured_completion(
            system_prompt, description, model=settings.groq_reasoning_model, temperature=0.3
        )
        state["root_cause_suggestion"] = result.get("root_cause_suggestion", "")
        state["capa_recommendation"] = result.get("capa_recommendation", "")
    except ValueError:
        state["root_cause_suggestion"] = ""
        state["capa_recommendation"] = ""
    return state


def duplicate_check_node(state: ComplaintState) -> ComplaintState:
    """Compare against a small set of candidate complaints (same product or
    batch, fetched from the DB by the caller before invoking the graph) and
    let the model judge whether this looks like a re-report of the same issue."""
    candidates = state.get("existing_complaints", [])
    if not candidates:
        state["possible_duplicate_id"] = None
        state["possible_duplicate_reason"] = None
        return state

    extracted = state.get("extracted", {})
    system_prompt = (
        "You compare a NEW complaint against a list of EXISTING complaints for the "
        "same product/batch. Decide if the new one is very likely reporting the same "
        "underlying issue as one of the existing ones. Respond as JSON: "
        "{\"duplicate_id\": \"<id or null>\", \"reason\": \"<short reason or null>\"}. "
        "Only flag a duplicate_id if you are reasonably confident - otherwise return null."
    )
    user_prompt = f"NEW: {extracted}\n\nEXISTING: {candidates}"
    try:
        result = structured_completion(
            system_prompt, user_prompt, model=settings.groq_reasoning_model, temperature=0.1
        )
        state["possible_duplicate_id"] = result.get("duplicate_id") or None
        state["possible_duplicate_reason"] = result.get("reason") or None
    except ValueError:
        state["possible_duplicate_id"] = None
        state["possible_duplicate_reason"] = None
    return state


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------

def build_graph():
    graph = StateGraph(ComplaintState)

    graph.add_node("extract_fields", extract_fields_node)
    graph.add_node("completeness_check", completeness_check_node)
    graph.add_node("risk_classification", risk_classification_node)
    graph.add_node("summarize", summarize_node)
    graph.add_node("root_cause_and_capa", root_cause_and_capa_node)
    graph.add_node("duplicate_check", duplicate_check_node)

    graph.set_entry_point("extract_fields")
    graph.add_edge("extract_fields", "completeness_check")
    graph.add_edge("completeness_check", "risk_classification")
    graph.add_edge("risk_classification", "summarize")
    graph.add_edge("summarize", "root_cause_and_capa")
    graph.add_edge("root_cause_and_capa", "duplicate_check")
    graph.add_edge("duplicate_check", END)

    return graph.compile()


_compiled_graph = None


def run_pipeline(raw_text: str, existing_complaints: Optional[List[Dict[str, Any]]] = None) -> ComplaintState:
    """Entry point used by the FastAPI router. Compiles the graph once and
    reuses it across requests."""
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()

    initial_state: ComplaintState = {
        "raw_text": raw_text,
        "existing_complaints": existing_complaints or [],
        "errors": [],
    }
    return _compiled_graph.invoke(initial_state)