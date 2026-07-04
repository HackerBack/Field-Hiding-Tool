# Field Hiding Tool

Independent sensitive field hiding platform for DOCX and copyable-text PDF files. It can be opened directly or launched from another business/review system with URL parameters, then return the processing result after redaction.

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

Important backend environment variables:

- `MAX_UPLOAD_SIZE_BYTES`: max upload size, default `52428800`.
- `UPLOAD_DIR`: original file storage directory.
- `EXPORT_DIR`: redacted file export directory.
- `TASK_METADATA_PATH`: JSON task metadata index.
- `REVIEW_METADATA_PATH`: JSON review handoff metadata index.
- `CORS_ALLOW_ORIGINS`: comma-separated frontend origins allowed to call the API.

## Frontend

```bash
cd frontend
npm install
npm test
npm run dev
```

Important frontend environment variables:

- `VITE_API_BASE_URL`: backend API base URL, default can be `http://127.0.0.1:8000`.
- `VITE_ALLOWED_RETURN_ORIGINS`: optional comma-separated allowlist for external `return_url` origins. If set, only these origins can receive return links.

## External System Launch

Another system can open this tool with:

```text
http://tool.example.local/?source=ReviewHub&external_task_id=review-42&return_url=https%3A%2F%2Freview.example.com%2Ftasks%2F42
```

After redaction, the return link appends result fields such as:

- `field_hiding_status`
- `field_hiding_task_id`
- `external_task_id`
- `file_ext`
- `redaction_count`
- `verification_passed`

For production, configure both:

- backend `CORS_ALLOW_ORIGINS` to allow the deployed frontend origin;
- frontend `VITE_ALLOWED_RETURN_ORIGINS` to allow only trusted review/business system origins.

## Storage And Retention

Uploaded originals, exported redacted files, and task metadata are stored locally under the configured storage paths. This project currently provides configuration points and metadata tracking, but automatic retention cleanup is not yet implemented. In production, deploy with a scheduled cleanup policy matching your data retention requirements.
