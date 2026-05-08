from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader


SUPPORTED_DOCUMENT_EXTENSIONS = {".pdf", ".docx"}


class DocumentParseError(ValueError):
    pass


def parse_uploaded_document(filename: str, data: bytes) -> str:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_DOCUMENT_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_DOCUMENT_EXTENSIONS))
        raise DocumentParseError(f"Unsupported file type: {extension or 'unknown'}. Supported types: {supported}")

    try:
        if extension == ".pdf":
            text = _parse_pdf(data)
        else:
            text = _parse_docx(data)
    except Exception as exc:
        raise DocumentParseError(f"Failed to read uploaded {extension} document") from exc

    normalized = _normalize_text(text)
    if len(normalized) < 20:
        raise DocumentParseError("The uploaded document did not contain enough readable text for review")
    return normalized


def _parse_pdf(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _parse_docx(data: bytes) -> str:
    document = Document(BytesIO(data))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    return "\n".join(paragraphs)


def _normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()
