"""
ORM models for the complaint management system.
"""
import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, Date, DateTime, Float, Boolean, JSON
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)

    # 1. Origin & Customer Details
    complaint_source = Column(String(120))
    customer_name = Column(String(200))

    # 2. Product & Batch Identification
    product_name = Column(String(200))
    product_strength_grade = Column(String(120))
    batch_lot_number = Column(String(120))
    manufacturing_date = Column(Date, nullable=True)
    expiry_date = Column(Date, nullable=True)
    quantity_affected = Column(Float, nullable=True)
    quantity_unit = Column(String(20), default="kg")

    # 3. Complaint Details
    complaint_type = Column(String(120))
    complaint_date = Column(Date, nullable=True)
    complaint_description = Column(Text)

    # 4. Initial Assessment & Priority
    initial_severity = Column(String(30))  # Critical / Major / Minor
    priority = Column(String(30))          # High / Medium / Low

    # AI metadata (bonus features)
    ai_risk_score = Column(Float, nullable=True)
    ai_risk_label = Column(String(30), nullable=True)
    ai_completeness_score = Column(Float, nullable=True)
    ai_missing_fields = Column(JSON, nullable=True)
    ai_summary = Column(Text, nullable=True)
    ai_capa_recommendation = Column(Text, nullable=True)
    ai_root_cause_suggestion = Column(Text, nullable=True)
    ai_duplicate_of = Column(UUID(as_uuid=False), nullable=True)
    ai_extraction_confidence = Column(JSON, nullable=True)  # per-field confidence

    raw_input_text = Column(Text, nullable=True)  # original pasted/parsed text, for audit trail
    status = Column(String(30), default="Pending Triage")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
