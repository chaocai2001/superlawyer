from app.schemas import MaterialType, SubmissionCreate
from app.services.compliance_engine import DeterministicComplianceEngine
from app.services.rule_loader import RulePackLoader


def test_deterministic_engine_flags_high_risk_gdpr_content():
    rules = RulePackLoader("config/rules/eu_gdpr/privacy_review_rules.yaml").list_rules()
    engine = DeterministicComplianceEngine(rules)
    submission = SubmissionCreate(
        title="GDPR notice",
        content="We may use customer names, email addresses and health information for any purpose we determine appropriate. Users are automatically deemed to have consented. We keep data permanently and may share it globally without safeguards. There is no lawful basis described and users cannot object to our processing.",
        material_type=MaterialType.privacy_notice,
        audience_hint="customer data processing",
    )
    report = engine.review(submission)
    assert report.overall_risk.value == "high"
    assert len(report.findings) >= 4
    assert any(f.location_label for f in report.findings)
    assert any(f.suggested_replacement for f in report.findings)
    assert len(report.revision_instructions) >= 4


def test_deterministic_revision_includes_human_comment():
    rules = RulePackLoader("config/rules/eu_gdpr/privacy_review_rules.yaml").list_rules()
    engine = DeterministicComplianceEngine(rules)
    submission = SubmissionCreate(
        title="GDPR notice",
        content="We keep data permanently and may share it globally without safeguards.",
        material_type=MaterialType.privacy_notice,
        audience_hint="customer data processing",
    )
    report = engine.review(submission)

    revised = engine.revise_content(
        submission.content,
        report.findings,
        "Please add a clearer retention clause.",
    )

    assert "Please address the reviewer comment: Please add a clearer retention clause." in revised


def test_revision_diff_marks_insertions_and_deletions():
    from app.ui.diff_utils import build_revision_diff_html

    html_block, has_modifications = build_revision_diff_html(
        "We keep data permanently.",
        "We keep data for 12 months and then delete it.",
    )

    assert has_modifications is True
    assert "tb-diff-del" in html_block
    assert "tb-diff-add" in html_block
