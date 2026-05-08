from __future__ import annotations

import os

from app.agents.factory import build_runner
from app.repositories.review_repository import ReviewRepository
from app.schemas import ReviewDecisionCreate, ReviewRecord, ReviewRevisionCreate, SubmissionCreate


class ReviewService:
    def __init__(self, rule_pack_path: str | None = None):
        self.rule_pack_path = rule_pack_path or os.getenv(
            "RULE_PACK_PATH",
            "./config/rules/eu_gdpr/privacy_review_rules.yaml",
        )
        self.repository = ReviewRepository()

    def create_review(self, submission: SubmissionCreate, parent_submission_id: str | None = None) -> ReviewRecord:
        runner = build_runner(self.rule_pack_path)
        report = runner.run_review(submission)
        return self.repository.save_review(
            title=submission.title,
            content=submission.content,
            material_type=submission.material_type.value,
            report=report,
            parent_submission_id=parent_submission_id,
        )

    def list_reviews(self):
        return self.repository.list_reviews()

    def get_review(self, submission_id: str):
        return self.repository.get_review(submission_id)

    def add_decision(self, submission_id: str, payload: ReviewDecisionCreate):
        return self.repository.add_decision(submission_id, payload)

    def generate_revision(self, submission_id: str, payload: ReviewRevisionCreate):
        record = self.repository.get_review(submission_id)
        if record is None or record.report is None:
            return None
        latest_comment = (payload.comment or "").strip()
        if not latest_comment and record.decisions:
            latest_comment = next((item.comment.strip() for item in reversed(record.decisions) if item.comment and item.comment.strip()), "")
        runner = build_runner(self.rule_pack_path)
        submission = SubmissionCreate(
            title=record.title,
            content=record.content,
            material_type=record.material_type,
            audience_hint=record.report.classification.processing_context,
            system_name="gdpr-review",
        )
        revised_content = runner.revise_content(submission, record.report, latest_comment)
        return self.repository.add_revision(submission_id, latest_comment, revised_content)

    def rerun_review_from_revision(self, submission_id: str):
        record = self.repository.get_review(submission_id)
        if record is None or record.report is None or not record.revisions:
            return None
        latest_revision = record.revisions[-1]
        payload = SubmissionCreate(
            title=f"{record.title} - AI revision",
            content=latest_revision.revised_content,
            material_type=record.material_type,
            audience_hint=record.report.classification.processing_context,
            system_name="gdpr-review",
        )
        return self.create_review(payload, parent_submission_id=record.submission_id)
