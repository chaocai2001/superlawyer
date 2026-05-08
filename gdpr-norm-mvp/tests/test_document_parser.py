from io import BytesIO

import pytest
from docx import Document

from app.services.document_parser import DocumentParseError, parse_uploaded_document


def build_docx_bytes(*paragraphs: str) -> bytes:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_parse_uploaded_docx_extracts_text():
    content = parse_uploaded_document(
        "notice.docx",
        build_docx_bytes(
            "This privacy notice describes how customer data is processed lawfully.",
            "It also explains retention, legal basis, and data subject rights.",
        ),
    )

    assert "customer data" in content
    assert "data subject rights" in content


def test_parse_uploaded_document_rejects_unsupported_extension():
    with pytest.raises(DocumentParseError, match="Unsupported file type"):
        parse_uploaded_document("notice.txt", b"plain text content")


def test_parse_uploaded_document_rejects_unreadable_file():
    with pytest.raises(DocumentParseError, match="Failed to read uploaded .pdf document"):
        parse_uploaded_document("broken.pdf", b"not-a-real-pdf")


def test_parse_uploaded_document_rejects_too_little_text():
    with pytest.raises(DocumentParseError, match="did not contain enough readable text"):
        parse_uploaded_document("short.docx", build_docx_bytes("too short"))
