"""
Pydantic schemas used at the API boundary.
Kept separate from ORM models (app.models) so the DB layer can evolve independently
of what the frontend contract looks like.
"""
from datetime import date as date_type, datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field


# ---------- Extraction (AI intake) ----------

class ExtractRequest(BaseModel):
    """Payload sent when the user pastes text or after a document has been
    converted to plain text on the client/server side."""
    text: str = Field(..., min_length=1, description="Raw complaint text: email body, letter, or pasted content")


class ExtractedComplaint(BaseModel):
    """Structured fields the LLM pulls out of raw complaint text.
    All fields are optional because the source text may not mention them;
    the frontend renders missing ones as blank rather than guessing."""
    complaint_source: Optional[str] = None
    customer_name: Optional[str] = None

    product_name: Optional[str] = None
    product_strength_grade: Optional[str] = None
    batch_lot_number: Optional[str] = None
    manufacturing_date: Optional[str] = None  # ISO string; parsed loosely by the LLM
    expiry_date: Optional[str] = None
    quantity_affected: Optional[float] = None
    quantity_unit: Optional[str] = "kg"

    complaint_type: Optional[str] = None
    complaint_date: Optional[str] = None
    complaint_description: Optional[str] = None

    initial_severity: Optional[str] = None
    priority: Optional[str] = None


class ExtractionResponse(BaseModel):
    """Full response of the /extract pipeline: extracted fields plus whatever
    bonus AI analysis ran alongside extraction."""
    extracted: ExtractedComplaint
    field_confidence: Dict[str, float] = {}
    completeness_score: Optional[float] = None
    missing_fields: List[str] = []
    ai_risk_score: Optional[float] = None
    ai_risk_label: Optional[str] = None
    ai_summary: Optional[str] = None
    ai_capa_recommendation: Optional[str] = None
    ai_root_cause_suggestion: Optional[str] = None
    possible_duplicate_id: Optional[str] = None
    possible_duplicate_reason: Optional[str] = None


# ---------- Complaint CRUD ----------

class ComplaintCreate(ExtractedComplaint):
    raw_input_text: Optional[str] = None
    ai_risk_score: Optional[float] = None
    ai_risk_label: Optional[str] = None
    ai_completeness_score: Optional[float] = None
    ai_missing_fields: Optional[List[str]] = None
    ai_summary: Optional[str] = None
    ai_capa_recommendation: Optional[str] = None
    ai_root_cause_suggestion: Optional[str] = None


class ComplaintOut(ComplaintCreate):
    id: str
    status: str
    created_at: datetime
    updated_at: datetime

    # Overridden from ExtractedComplaint: on the way in, dates are loose ISO
    # strings from the LLM (or an untouched form field). On the way out, the
    # DB gives back real `date` objects - the response model has to match
    # what SQLAlchemy actually returns, not what the frontend originally sent.
    manufacturing_date: Optional[date_type] = None
    expiry_date: Optional[date_type] = None
    complaint_date: Optional[date_type] = None

    class Config:
        from_attributes = True


# ---------- Chat copilot (bonus) ----------

class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    complaint_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Current state of the form on the frontend, so the assistant has context",
    )
    history: List[ChatMessage] = []
    message: str


class ChatResponse(BaseModel):
    reply: str
