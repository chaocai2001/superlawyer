from __future__ import annotations

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from app.schemas import MaterialType, ReviewDecisionCreate, ReviewRevisionCreate, SubmissionCreate
from app.services.document_parser import DocumentParseError, parse_uploaded_document
from app.services.review_service import ReviewService

app = FastAPI(title="GDPR Norm MVP", version="0.1.0")
service = ReviewService()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reviews")
def create_review(payload: SubmissionCreate):
    return service.create_review(payload)


@app.post("/reviews/upload")
async def create_review_from_upload(
    title: str = Form(...),
    material_type: MaterialType = Form(...),
    audience_hint: str | None = Form(default=None),
    system_name: str = Form(default="gdpr-review"),
    document: UploadFile = File(...),
):
    try:
        content = parse_uploaded_document(document.filename or "uploaded-document", await document.read())
    except DocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    payload = SubmissionCreate(
        title=title,
        content=content,
        material_type=material_type,
        audience_hint=audience_hint,
        system_name=system_name,
    )
    return service.create_review(payload)


@app.get("/reviews")
def list_reviews():
    return service.list_reviews()


@app.get("/reviews/{submission_id}")
def get_review(submission_id: str):
    record = service.get_review(submission_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return record


@app.post("/reviews/{submission_id}/decision")
def add_decision(submission_id: str, payload: ReviewDecisionCreate):
    record = service.add_decision(submission_id, payload)
    if record is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return record


@app.post("/reviews/{submission_id}/revision")
def generate_revision(submission_id: str, payload: ReviewRevisionCreate):
    record = service.generate_revision(submission_id, payload)
    if record is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return record
