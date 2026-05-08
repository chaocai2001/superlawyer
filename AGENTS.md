# OpenCode Agent Instructions

This repository contains `gdpr-norm-mvp`, a CrewAI-based MVP for reviewing EU GDPR / DSGVO privacy compliance.

## Project Structure
- All code lives inside the `/gdpr-norm-mvp` directory.
- `app/api/main.py`: The FastAPI backend entrypoint.
- `app/ui/app.py`: The Streamlit frontend entrypoint.
- `app/crews/`: Contains CrewAI flows and logic for LLM-based privacy reviews.
- `config/rules/eu_gdpr/privacy_review_rules.yaml`: The core rule pack driving the compliance engine.
- `.env`: Holds Azure OpenAI credentials and CrewAI debug flags (copy from `.env.example`).

## Running the Application

Always change into the `gdpr-norm-mvp` directory first:
```bash
cd gdpr-norm-mvp
source .venv/bin/activate
```

**Run API (FastAPI)**
```bash
uvicorn app.api.main:app --reload
```

**Run UI (Streamlit)**
```bash
streamlit run app/ui/app.py
```

## Running Tests
Tests are located in `gdpr-norm-mvp/tests/` and use `pytest`.

```bash
cd gdpr-norm-mvp
source .venv/bin/activate
pytest
```

For sanity/integration check/test, you should use the sample at gdpr-norm-mvp/test_sample/sample.docx

## Agent Workflows & Quirks

- **LLM Engine Fallback:** The app defaults to Azure OpenAI (configured via `AZURE_OPENAI_*_5` environment variables). If these variables are missing, or if `azure-ai-inference` is not installed, it gracefully falls back to a deterministic local engine rather than crashing. Keep this in mind when debugging "unexpected" mock responses.
- **File Uploads:** The API (`/reviews/upload`) and UI both support `.pdf` and `.docx` uploads. Image files and scanned PDFs without extractable text are explicitly *not supported*. The extraction logic relies on `pypdf` and `python-docx`.
- **Debugging CrewAI:** If you need to trace what the agents are doing, check `logs/crew_output.json` and `logs/trace.jsonl`. You can enable verbose logging by setting `CREW_VERBOSE=true` and `CREW_AGENT_VERBOSE=true` in `.env`.
- **UI Styling:** The Streamlit UI (`app/ui/app.py`) overrides default Streamlit styles heavily using custom CSS (`inject_theme()`) to achieve a specific "Thom Browne" aesthetic (navy blue `#1f2a44`, sharp corners, rigid borders). When adding new UI elements, ensure they adhere to this CSS structure rather than relying solely on default Streamlit components.