"""
Converts an uploaded complaint document into plain text before it goes into
the LangGraph pipeline. Deliberately simple - the assignment spec explicitly
says production-grade OCR/parsing is not required, so this handles the
common cases (typed PDF, DOCX, plain text, .eml) and fails loudly on
anything else rather than pretending to support it.
"""
import email
from email import policy
from io import BytesIO

from fastapi import UploadFile, HTTPException
from pypdf import PdfReader
from docx import Document


async def extract_text_from_upload(file: UploadFile) -> str:
    filename = (file.filename or "").lower()
    content = await file.read()

    if filename.endswith(".pdf"):
        return _extract_pdf(content)
    if filename.endswith(".docx"):
        return _extract_docx(content)
    if filename.endswith(".eml"):
        return _extract_eml(content)
    if filename.endswith(".txt"):
        return content.decode("utf-8", errors="ignore")

    raise HTTPException(
        status_code=400,
        detail=f"Unsupported file type for '{file.filename}'. Supported: PDF, DOCX, TXT, EML.",
    )


def _extract_pdf(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    if not text.strip():
        raise HTTPException(
            status_code=422,
            detail="No extractable text found in PDF (likely a scanned image - OCR is out of scope).",
        )
    return text


def _extract_docx(content: bytes) -> str:
    doc = Document(BytesIO(content))
    return "\n".join(p.text for p in doc.paragraphs)


def _extract_eml(content: bytes) -> str:
    msg = email.message_from_bytes(content, policy=policy.default)
    subject = msg.get("subject", "")
    body = msg.get_body(preferencelist=("plain",))
    body_text = body.get_content() if body else ""
    return f"Subject: {subject}\n\n{body_text}"
