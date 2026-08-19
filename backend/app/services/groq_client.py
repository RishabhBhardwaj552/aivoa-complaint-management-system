"""
Thin wrapper around the Groq API.

Two call shapes are needed across the app:
  - structured_completion: force JSON output for pipeline nodes (extraction,
    risk classification, completeness check, etc.)
  - chat_completion: free-form text for the complaint copilot chat.

Isolating this here means the LangGraph nodes and the chat router don't
need to know anything about the Groq SDK directly, and the model name can
be swapped per-call without touching call sites.
"""
import json
import re
from typing import Optional

from groq import Groq

from app.config import get_settings

settings = get_settings()
_client: Optional[Groq] = None


def get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=settings.groq_api_key)
    return _client


def _strip_code_fences(text: str) -> str:
    """LLMs sometimes wrap JSON in ```json ... ``` even when told not to."""
    match = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def structured_completion(
    system_prompt: str,
    user_prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.1,
) -> dict:
    """Call Groq and parse the response as JSON. Raises ValueError if the
    model didn't return parseable JSON, so callers can decide how to degrade."""
    client = get_client()
    model = model or settings.groq_extraction_model

    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content
    try:
        return json.loads(_strip_code_fences(raw))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Model did not return valid JSON: {raw[:300]}") from exc


def chat_completion(
    system_prompt: str,
    messages: list[dict],
    model: Optional[str] = None,
    temperature: float = 0.4,
) -> str:
    """Plain conversational completion, used by the complaint copilot chat panel."""
    client = get_client()
    model = model or settings.groq_reasoning_model

    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=[{"role": "system", "content": system_prompt}, *messages],
    )
    return response.choices[0].message.content
