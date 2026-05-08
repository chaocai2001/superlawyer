from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, Text, String

from app.repositories.db import Base


class ReviewRecordORM(Base):
    __tablename__ = "review_records"

    id = Column(Integer, primary_key=True, index=True)
    submission_id = Column(String(64), unique=True, nullable=False, index=True)
    parent_submission_id = Column(String(64), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    material_type = Column(String(50), nullable=False)
    status = Column(String(30), nullable=False, default="pending")
    report_json = Column(Text, nullable=True)
    decisions_json = Column(Text, nullable=False, default="[]")
    revisions_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
