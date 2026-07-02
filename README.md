# Field Hiding Tool

Internal procurement document redaction workbench for preparing DOCX and PDF files before AI-assisted review.

## Structure

- `backend/`: FastAPI API and redaction domain models.
- `frontend/`: React + Vite workbench.
- `docs/superpowers/specs/`: product and technical design specs.
- `docs/superpowers/plans/`: implementation plans.

## Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
uvicorn app.main:app --reload
```

## Frontend

```bash
cd frontend
npm install
npm test
npm run dev
```
