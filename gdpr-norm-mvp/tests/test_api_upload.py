from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient

from app.api.main import app


def build_docx_bytes(*paragraphs: str) -> bytes:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


client = TestClient(app)


@patch("app.api.main.service")
def test_create_review_from_upload_uses_parsed_document(mock_service):
    mock_service.create_review.return_value = SimpleNamespace(submission_id="sub-123")

    response = client.post(
        "/reviews/upload",
        data={
            "title": "Upload Notice",
            "material_type": "privacy_notice",
            "audience_hint": "customer data processing",
            "system_name": "gdpr-review",
        },
        files={
            "document": (
                "notice.docx",
                build_docx_bytes(
                    "This privacy notice explains how customer data is processed lawfully.",
                    "It includes legal basis, retention, and data subject rights.",
                ),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    payload = mock_service.create_review.call_args.args[0]
    assert payload.title == "Upload Notice"
    assert payload.material_type.value == "privacy_notice"
    assert "customer data is processed lawfully" in payload.content


def test_create_review_from_upload_rejects_bad_document():
    response = client.post(
        "/reviews/upload",
        data={
            "title": "Broken Upload",
            "material_type": "privacy_notice",
        },
        files={"document": ("broken.pdf", b"not-a-real-pdf", "application/pdf")},
    )

    assert response.status_code == 400
    assert "Failed to read uploaded .pdf document" in response.json()["detail"]


@patch("app.api.main.service")
def test_generate_revision_endpoint_returns_updated_record(mock_service):
    mock_service.generate_revision.return_value = SimpleNamespace(
        submission_id="sub-123",
        revisions=[
            {
                "comment": "Please add a clearer retention clause.",
                "revised_content": "Updated privacy notice",
            }
        ],
    )

    response = client.post(
        "/reviews/sub-123/revision",
        json={"comment": "Please add a clearer retention clause."},
    )

    assert response.status_code == 200
    payload = mock_service.generate_revision.call_args.args[1]
    assert payload.comment == "Please add a clearer retention clause."
    assert response.json()["submission_id"] == "sub-123"


@patch("app.api.main.service")
def test_generate_revision_endpoint_returns_404_when_missing(mock_service):
    mock_service.generate_revision.return_value = None

    response = client.post(
        "/reviews/missing/revision",
        json={"comment": "Please revise."},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Review not found"
