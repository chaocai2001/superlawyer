from datetime import datetime
from unittest.mock import MagicMock, patch

from app.schemas import MaterialClassification, MaterialType, ReviewReport, ReviewRevisionCreate, RiskLevel, SubmissionCreate
from app.services.review_service import ReviewService

@patch("app.services.review_service.build_runner")
@patch("app.services.review_service.ReviewRepository")
def test_create_review_calls_runner_directly(mock_repo_class, mock_build_runner):
    # Setup mocks
    mock_runner = MagicMock()
    mock_build_runner.return_value = mock_runner
    
    mock_report = MagicMock(spec=ReviewReport)
    mock_runner.run_review.return_value = mock_report
    
    mock_repo_instance = MagicMock()
    mock_repo_class.return_value = mock_repo_instance
    
    expected_record = MagicMock()
    mock_repo_instance.save_review.return_value = expected_record

    # Create service
    service = ReviewService(rule_pack_path="dummy/path.yaml")
    
    # Create submission
    submission = SubmissionCreate(
        title="Test Notice",
        content="This is a sufficiently long test content to pass Pydantic validation.",
        material_type=MaterialType.privacy_notice
    )
    
    # Execute
    result = service.create_review(submission)
    
    # Assertions
    mock_build_runner.assert_called_once_with("dummy/path.yaml")
    mock_runner.run_review.assert_called_once_with(submission)
    mock_repo_instance.save_review.assert_called_once_with(
        title="Test Notice",
        content="This is a sufficiently long test content to pass Pydantic validation.",
        material_type=MaterialType.privacy_notice.value,
        report=mock_report,
        parent_submission_id=None,
    )
    assert result == expected_record


@patch("app.services.review_service.build_runner")
@patch("app.services.review_service.ReviewRepository")
def test_generate_revision_uses_latest_comment_and_saves_history(mock_repo_class, mock_build_runner):
    mock_runner = MagicMock()
    mock_runner.revise_content.return_value = "Revised content"
    mock_build_runner.return_value = mock_runner

    report = ReviewReport(
        submission_id="sub-123",
        overall_risk=RiskLevel.medium,
        summary="summary",
        classification=MaterialClassification(
            material_type=MaterialType.privacy_notice,
            processing_context="customer data processing",
            includes_personal_data=True,
            likely_special_category_data=False,
            confidence=0.9,
        ),
        applied_rules=[],
        findings=[],
        missing_requirements=[],
        suggested_rewrite="rewrite",
        generated_at=datetime.utcnow(),
    )
    existing_record = MagicMock(
        submission_id="sub-123",
        title="Test Notice",
        content="Original content for revision generation.",
        material_type=MaterialType.privacy_notice,
        report=report,
        decisions=[MagicMock(comment="Please make retention language clearer.")],
    )

    updated_record = MagicMock()
    mock_repo_instance = MagicMock()
    mock_repo_instance.get_review.return_value = existing_record
    mock_repo_instance.add_revision.return_value = updated_record
    mock_repo_class.return_value = mock_repo_instance

    service = ReviewService(rule_pack_path="dummy/path.yaml")

    result = service.generate_revision("sub-123", ReviewRevisionCreate(comment=""))

    mock_build_runner.assert_called_once_with("dummy/path.yaml")
    runner_args = mock_runner.revise_content.call_args.args
    assert runner_args[0].content == "Original content for revision generation."
    assert runner_args[1] == report
    assert runner_args[2] == "Please make retention language clearer."
    mock_repo_instance.add_revision.assert_called_once_with(
        "sub-123",
        "Please make retention language clearer.",
        "Revised content",
    )
    assert result == updated_record


@patch("app.services.review_service.build_runner")
@patch("app.services.review_service.ReviewRepository")
def test_rerun_review_from_revision_creates_child_review(mock_repo_class, mock_build_runner):
    mock_runner = MagicMock()
    mock_report = MagicMock(spec=ReviewReport)
    mock_runner.run_review.return_value = mock_report
    mock_build_runner.return_value = mock_runner

    report = ReviewReport(
        submission_id="sub-123",
        overall_risk=RiskLevel.medium,
        summary="summary",
        classification=MaterialClassification(
            material_type=MaterialType.privacy_notice,
            processing_context="customer data processing",
            includes_personal_data=True,
            likely_special_category_data=False,
            confidence=0.9,
        ),
        applied_rules=[],
        findings=[],
        missing_requirements=[],
        suggested_rewrite="rewrite",
        generated_at=datetime.utcnow(),
    )
    existing_record = MagicMock(
        submission_id="sub-123",
        title="Test Notice",
        content="Original content for revision generation.",
        material_type=MaterialType.privacy_notice,
        report=report,
        revisions=[MagicMock(revised_content="Revised content that is long enough.")],
    )

    child_record = MagicMock()
    mock_repo_instance = MagicMock()
    mock_repo_instance.get_review.return_value = existing_record
    mock_repo_instance.save_review.return_value = child_record
    mock_repo_class.return_value = mock_repo_instance

    service = ReviewService(rule_pack_path="dummy/path.yaml")

    result = service.rerun_review_from_revision("sub-123")

    rerun_submission = mock_runner.run_review.call_args.args[0]
    assert rerun_submission.title == "Test Notice - AI revision"
    assert rerun_submission.content == "Revised content that is long enough."
    mock_repo_instance.save_review.assert_called_once_with(
        title="Test Notice - AI revision",
        content="Revised content that is long enough.",
        material_type=MaterialType.privacy_notice.value,
        report=mock_report,
        parent_submission_id="sub-123",
    )
    assert result == child_record
