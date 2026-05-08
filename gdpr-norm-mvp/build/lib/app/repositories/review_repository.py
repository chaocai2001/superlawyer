from __future__ import annotations

from datetime import datetime
import json
from typing import List, Optional

from sqlalchemy import inspect, text

from app.repositories.db import Base, engine, session_scope
from app.repositories.models import ReviewRecordORM
from app.schemas import (
    MaterialType,
    ReviewDecision,
    ReviewDecisionCreate,
    ReviewDecisionRecord,
    ReviewRecord,
    ReviewReport,
    ReviewRevisionRecord,
)


Base.metadata.create_all(bind=engine)


def _ensure_review_records_schema() -> None:
    inspector = inspect(engine)
    if "review_records" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("review_records")}
    with engine.begin() as connection:
        if "revisions_json" not in columns:
            connection.execute(text("ALTER TABLE review_records ADD COLUMN revisions_json TEXT NOT NULL DEFAULT '[]'"))
        if "parent_submission_id" not in columns:
            connection.execute(text("ALTER TABLE review_records ADD COLUMN parent_submission_id VARCHAR(64)"))


_ensure_review_records_schema()


class ReviewRepository:
    def save_review(
        self,
        title: str,
        content: str,
        material_type: str,
        report: ReviewReport,
        parent_submission_id: str | None = None,
    ) -> ReviewRecord:
        record = ReviewRecordORM(
            submission_id=report.submission_id,
            parent_submission_id=parent_submission_id,
            title=title,
            content=content,
            material_type=material_type,
            status=ReviewDecision.pending.value,
            report_json=report.model_dump_json(),
            decisions_json="[]",
            revisions_json="[]",
        )
        with session_scope() as session:
            session.add(record)
        return self.get_review(report.submission_id)

    def get_review(self, submission_id: str) -> Optional[ReviewRecord]:
        with session_scope() as session:
            record = session.query(ReviewRecordORM).filter_by(submission_id=submission_id).first()
            if record is None:
                return None
            return self._to_schema(record)

    def list_reviews(self) -> List[ReviewRecord]:
        with session_scope() as session:
            rows = session.query(ReviewRecordORM).order_by(ReviewRecordORM.created_at.desc()).all()
            return [self._to_schema(row) for row in rows]

    def add_decision(self, submission_id: str, payload: ReviewDecisionCreate) -> Optional[ReviewRecord]:
        with session_scope() as session:
            record = session.query(ReviewRecordORM).filter_by(submission_id=submission_id).first()
            if record is None:
                return None
            decisions = json.loads(record.decisions_json)
            decisions.append(
                ReviewDecisionRecord(
                    reviewer=payload.reviewer,
                    decision=payload.decision,
                    comment=payload.comment,
                    decided_at=__import__('datetime').datetime.utcnow(),
                ).model_dump(mode="json")
            )
            record.decisions_json = json.dumps(decisions, ensure_ascii=False)
            record.status = payload.decision.value
        return self.get_review(submission_id)

    def add_revision(self, submission_id: str, comment: str, revised_content: str) -> Optional[ReviewRecord]:
        with session_scope() as session:
            record = session.query(ReviewRecordORM).filter_by(submission_id=submission_id).first()
            if record is None:
                return None
            revisions = json.loads(record.revisions_json or "[]")
            revisions.append(
                ReviewRevisionRecord(
                    comment=comment,
                    revised_content=revised_content,
                    generated_at=datetime.utcnow(),
                ).model_dump(mode="json")
            )
            record.revisions_json = json.dumps(revisions, ensure_ascii=False)
        return self.get_review(submission_id)

    def _to_schema(self, record: ReviewRecordORM) -> ReviewRecord:
        report = ReviewReport.model_validate_json(record.report_json) if record.report_json else None
        decisions = [ReviewDecisionRecord.model_validate(item) for item in json.loads(record.decisions_json)]
        revisions = [ReviewRevisionRecord.model_validate(item) for item in json.loads(record.revisions_json or "[]")]
        return ReviewRecord(
            submission_id=record.submission_id,
            parent_submission_id=record.parent_submission_id,
            title=record.title,
            content=record.content,
            material_type=MaterialType(record.material_type),
            status=ReviewDecision(record.status),
            report=report,
            decisions=decisions,
            revisions=revisions,
            created_at=record.created_at,
        )
