# GDPR Norm MVP

CrewAI-based MVP for reviewing EU personal data processing and privacy compliance scenarios.

## Scope
- EU GDPR / DSGVO privacy review
- Privacy notice, processing description, internal workflow, and vendor questionnaire
- Direct text input, `.pdf`, and `.docx` document review
- Structured rule pack + CrewAI workflow + human review

## Setup
```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
cp .env.example .env
```

Document upload support is provided by these project dependencies:
- `pypdf`
- `python-docx`
- `python-multipart`

## Azure OpenAI
This MVP uses Azure OpenAI by default through these environment variables:
- `AZURE_OPENAI_ENDPOINT_5`
- `AZURE_OPENAI_API_KEY_5`
- `AZURE_OPENAI_MODEL_NAME_5`
- `AZURE_OPENAI_API_VERSION_5`

If the Azure variables are missing, the app falls back to the deterministic local engine.
If Azure variables are present but `azure-ai-inference` is not installed, the app also falls back locally instead of crashing.

## Run API
```bash
source .venv/bin/activate
uvicorn app.api.main:app --reload
```

## API Examples

### Health Check
```bash
curl http://127.0.0.1:8000/health
```

### Create Review from JSON Text
```bash
curl -X POST http://127.0.0.1:8000/reviews \
  -H "Content-Type: application/json" \
  -d '{
    "title": "GDPR Privacy Notice",
    "content": "We process customer names, email addresses, and order history for contract fulfilment and support. We explain retention periods, legal basis, and how data subjects can exercise their rights.",
    "material_type": "privacy_notice",
    "audience_hint": "customer data processing",
    "system_name": "gdpr-review"
  }'
```

### Create Review from PDF or DOCX Upload
```bash
curl -X POST http://127.0.0.1:8000/reviews/upload \
  -F "title=GDPR Privacy Notice" \
  -F "material_type=privacy_notice" \
  -F "audience_hint=customer data processing" \
  -F "system_name=gdpr-review" \
  -F "document=@./examples/privacy-notice.docx"
```

Supported upload types:
- `.pdf`
- `.docx`

Notes:
- The server extracts text from the uploaded document, then runs the existing review pipeline.
- Image files and scanned PDFs without extractable text are not supported in this version.

### List Reviews
```bash
curl http://127.0.0.1:8000/reviews
```

### Get Review Details
```bash
curl http://127.0.0.1:8000/reviews/<submission_id>
```

### Submit Human Decision
```bash
curl -X POST http://127.0.0.1:8000/reviews/<submission_id>/decision \
  -H "Content-Type: application/json" \
  -d '{
    "reviewer": "alice",
    "decision": "needs_revision",
    "comment": "Please add a clearer retention clause."
  }'
```

### Generate AI Revision from Human Comments
```bash
curl -X POST http://127.0.0.1:8000/reviews/<submission_id>/revision \
  -H "Content-Type: application/json" \
  -d '{
    "comment": "Please add a clearer retention clause and tighten the legal basis wording."
  }'
```

Notes:
- Each generated revision is saved in revision history for the review record.
- If `comment` is empty, the server reuses the latest non-empty human review comment when available.

## Run UI
```bash
source .venv/bin/activate
streamlit run app/ui/app.py
```

## UI Usage
- The UI now separates `新任务` and `历史任务` into top-level tabs so new work starts cleanly without mixing in prior reviews
- Paste text directly into the `材料内容` field, or
- Upload a `.pdf` or `.docx` file in `上传文档（可选）`
- If both are provided, the uploaded document content is used for review
- After human review, use `AI 结合人工意见迭代修改` to generate and save iterative drafts based on review comments
- Use `将最新 AI 迭代稿发起新一轮审查` to create a fresh review record from the latest saved AI revision
- Re-review records keep a parent link to the source review so you can trace revision lineage in the UI
- The latest AI revision view now highlights all detected changes against the original root draft, including both initial AI edits and later human-comment-driven iterations
- Each revision history entry also shows a diff against the immediately previous version so you can isolate what changed in that round
- AI revision browsing is organized with tabs so you can switch between the latest draft and timestamped history without the page growing indefinitely

## CrewAI Logs and Traces
```bash
source .venv/bin/activate
cp .env.example .env
```

Enable local logs by setting these values in `.env`:

```bash
CREW_VERBOSE=true
CREW_AGENT_VERBOSE=true
CREW_OUTPUT_LOG_FILE=./logs/crew_output.json
CREW_TRACE_LOG=./logs/trace.jsonl
CREWAI_DISABLE_TELEMETRY=true
```

What each file contains:
- `logs/crew_output.json`: CrewAI built-in crew execution log file
- `logs/trace.jsonl`: local JSONL trace with submission, agent steps, task completion, fallback reason, and final result

Useful commands:
```bash
cat logs/crew_output.json
cat logs/trace.jsonl
```

If you want to see agent logs in terminal, keep both `CREW_VERBOSE=true` and `CREW_AGENT_VERBOSE=true`.
`CREW_AGENT_VERBOSE` defaults to `true` in this project.
