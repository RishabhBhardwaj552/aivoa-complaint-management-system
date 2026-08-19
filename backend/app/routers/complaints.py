"""
Routes for the complaint intake + management flow:

  POST /api/complaints/extract         raw pasted text -> AI-extracted fields
  POST /api/complaints/extract-file    uploaded document -> parsed text -> AI-extracted fields
  POST /api/complaints                 save a (possibly human-edited) complaint record
  GET  /api/complaints                 list, most recent first
  GET  /api/complaints/{id}            single record
"""
from datetime import date as date_type
from typing import List

from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Complaint
from app.schemas import (
    ExtractRequest,
    ExtractionResponse,
    ExtractedComplaint,
    ComplaintCreate,
    ComplaintOut,
)
from app.services.document_parser import extract_text_from_upload
from app.services.langgraph_pipeline import run_pipeline

router = APIRouter(prefix="/api/complaints", tags=["complaints"])

DATE_FIELDS = ("manufacturing_date", "expiry_date", "complaint_date")


def _parse_date(value):
    """Coerce a date-ish value (ISO string, or already a date) into a python
    date, or None. Blank strings from an untouched date input, or a
    malformed value the LLM produced, both fall back to None rather than
    raising - a missing date shouldn't block saving the rest of the record."""
    if not value:
        return None
    if isinstance(value, date_type):
        return value
    try:
        return date_type.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def _to_complaint_kwargs(payload: ComplaintCreate) -> dict:
    data = payload.model_dump(exclude_unset=True)
    for field in DATE_FIELDS:
        if field in data:
            data[field] = _parse_date(data[field])
    return data


def _recent_complaints_as_candidates(db: Session, limit: int = 15) -> list[dict]:
    """Small candidate pool for the duplicate-check node. Kept lightweight
    (id/product/batch/description only) so it's cheap to pass into the prompt."""
    rows = (
        db.query(Complaint)
        .order_by(desc(Complaint.created_at))
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "product_name": r.product_name,
            "batch_lot_number": r.batch_lot_number,
            "complaint_description": r.complaint_description,
        }
        for r in rows
    ]


def _run_and_shape_response(raw_text: str, db: Session) -> ExtractionResponse:
    candidates = _recent_complaints_as_candidates(db)
    result = run_pipeline(raw_text, existing_complaints=candidates)

    return ExtractionResponse(
        extracted=ExtractedComplaint(**result.get("extracted", {})),
        field_confidence=result.get("field_confidence", {}),
        completeness_score=result.get("completeness_score"),
        missing_fields=result.get("missing_fields", []),
        ai_risk_score=result.get("risk_score"),
        ai_risk_label=result.get("risk_label"),
        ai_summary=result.get("summary"),
        ai_capa_recommendation=result.get("capa_recommendation"),
        ai_root_cause_suggestion=result.get("root_cause_suggestion"),
        possible_duplicate_id=result.get("possible_duplicate_id"),
        possible_duplicate_reason=result.get("possible_duplicate_reason"),
    )


@router.post("/extract", response_model=ExtractionResponse)
def extract_from_text(payload: ExtractRequest, db: Session = Depends(get_db)):
    return _run_and_shape_response(payload.text, db)


@router.post("/extract-file", response_model=ExtractionResponse)
async def extract_from_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    text = await extract_text_from_upload(file)
    return _run_and_shape_response(text, db)


@router.post("", response_model=ComplaintOut, status_code=201)
def create_complaint(payload: ComplaintCreate, db: Session = Depends(get_db)):
    record = Complaint(**_to_complaint_kwargs(payload))
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("", response_model=List[ComplaintOut])
def list_complaints(db: Session = Depends(get_db)):
    return db.query(Complaint).order_by(desc(Complaint.created_at)).all()


@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(complaint_id: str, db: Session = Depends(get_db)):
    record = db.get(Complaint, complaint_id)
    if not record:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return record
