from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class ReviewDecision(str, Enum):
    pending = "pending"
    approve = "approve"
    needs_revision = "needs_revision"
    override = "override"


class RiskLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class MaterialType(str, Enum):
    privacy_notice = "privacy_notice"
    processing_description = "processing_description"
    vendor_questionnaire = "vendor_questionnaire"
    internal_policy = "internal_policy"


class SubmissionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=20)
    material_type: MaterialType
    system_name: str = Field(default="privacy-review")
    audience_hint: Optional[str] = None


class MaterialClassification(BaseModel):
    material_type: MaterialType
    processing_context: str
    includes_personal_data: bool
    likely_special_category_data: bool
    confidence: float = Field(ge=0, le=1)


class AppliedRule(BaseModel):
    rule_id: str
    title: str
    severity: RiskLevel
    rationale: str


class Finding(BaseModel):
    rule_id: str
    title: str
    risk_level: RiskLevel
    issue_type: str
    matched_text: str
    rationale: str
    suggested_fix: str
    suggested_replacement: Optional[str] = None
    location_label: str = "未标注位置"
    line_number: Optional[int] = None
    start_offset: Optional[int] = None
    end_offset: Optional[int] = None
    confidence: float = Field(ge=0, le=1)


class ReviewReport(BaseModel):
    submission_id: str
    overall_risk: RiskLevel
    summary: str
    classification: MaterialClassification
    applied_rules: List[AppliedRule]
    findings: List[Finding]
    missing_requirements: List[str]
    revision_instructions: List[str] = Field(default_factory=list)
    suggested_rewrite: str
    generated_at: datetime


class ReviewDecisionCreate(BaseModel):
    reviewer: str = Field(min_length=1, max_length=100)
    decision: ReviewDecision
    comment: Optional[str] = None


class ReviewDecisionRecord(BaseModel):
    reviewer: str
    decision: ReviewDecision
    comment: Optional[str]
    decided_at: datetime


class ReviewRevisionCreate(BaseModel):
    comment: Optional[str] = None


class ReviewRevisionRecord(BaseModel):
    comment: str
    revised_content: str
    generated_at: datetime


class ReviewRecord(BaseModel):
    submission_id: str
    parent_submission_id: Optional[str] = None
    title: str
    content: str
    material_type: MaterialType
    status: ReviewDecision
    report: Optional[ReviewReport] = None
    decisions: List[ReviewDecisionRecord] = Field(default_factory=list)
    revisions: List[ReviewRevisionRecord] = Field(default_factory=list)
    created_at: datetime
