"""
The 'Ask me anything about this complaint' copilot panel. Stateless on the
backend - the frontend sends the current form state as context plus the
running message history each turn.
"""
from fastapi import APIRouter

from app.schemas import ChatRequest, ChatResponse
from app.services.groq_client import chat_completion

router = APIRouter(prefix="/api/chat", tags=["chat"])

SYSTEM_PROMPT = (
    "You are the AI Copilot inside a pharmaceutical Customer Complaint Management "
    "System. You help the quality/complaints reviewer understand the complaint "
    "currently open on their screen - answer questions about its severity, likely "
    "risk, what's missing, or what QMS/regulatory considerations apply. You are "
    "given the current form state as JSON context. Be concise and factual. If asked "
    "something the context can't answer, say so rather than guessing. You are not a "
    "substitute for the human investigator's final sign-off."
)


@router.post("", response_model=ChatResponse)
def chat(payload: ChatRequest):
    context_note = f"Current complaint form state:\n{payload.complaint_context}"
    messages = [{"role": "user", "content": context_note}]
    for turn in payload.history:
        messages.append({"role": turn.role, "content": turn.content})
    messages.append({"role": "user", "content": payload.message})

    reply = chat_completion(SYSTEM_PROMPT, messages)
    return ChatResponse(reply=reply)
