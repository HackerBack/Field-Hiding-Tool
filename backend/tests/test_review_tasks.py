import io
import json
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def configure_review_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "export_dir", tmp_path / "exports")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "review_metadata_path", tmp_path / "reviews" / "reviews.json", raising=False)
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_docx_bytes(text: str = "公开测试内容") -> bytes:
    document = Document()
    document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def upload_docx() -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("review.docx", build_docx_bytes(), DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def read_task_index() -> dict:
    return json.loads(files.settings.task_metadata_path.read_text(encoding="utf-8"))


def write_task_index(index: dict) -> None:
    files.settings.task_metadata_path.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")


def mark_task_redacted(
    task_id: str,
    *,
    verification_checked=True,
    verification_passed=True,
    include_redacted_file=True,
    include_sha256=True,
) -> None:
    index = read_task_index()
    task = index[task_id]
    task["status"] = "redacted"
    if include_redacted_file:
        task["redacted_file"] = {
            "export_id": "export-review",
            "stored_filename": "export-review_redacted.docx",
            "stored_path": str(files.settings.export_dir / "export-review_redacted.docx"),
            "file_ext": ".docx",
            "size_bytes": 123,
            "created_at": "2026-07-02T12:00:00+08:00",
        }
        if include_sha256:
            task["redacted_file"]["sha256"] = "redacted-sha256"
    if verification_checked is not None:
        task["verification_checked"] = verification_checked
    if verification_passed is not None:
        task["verification_passed"] = verification_passed
    task["verification_remaining_match_count"] = 0 if verification_passed else 2
    write_task_index(index)


def create_review(task_id: str, **overrides):
    body = {
        "review_type": "deepseek_mock",
        "allow_failed_verification": False,
        "notes": "送审前测试",
    }
    body.update(overrides)
    return client.post(f"/api/files/{task_id}/review", json=body)


def test_create_review_for_verified_redacted_task_and_query_it(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    mark_task_redacted(uploaded["task_id"], verification_passed=True)

    response = create_review(uploaded["task_id"])

    assert response.status_code == 200
    payload = response.json()
    assert payload["review_id"]
    assert payload["task_id"] == uploaded["task_id"]
    assert payload["review_type"] == "deepseek_mock"
    assert payload["status"] == "created"
    assert payload["redacted_file_sha256"] == "redacted-sha256"
    assert payload["verification_passed"] is True
    assert payload["risk_accepted"] is False
    assert payload["mock_result"]["summary"] == "Mock review task created. DeepSeek integration is not enabled yet."
    assert payload["mock_result"]["issues"] == []
    assert "stored_path" not in json.dumps(payload)

    reviews = json.loads(files.settings.review_metadata_path.read_text(encoding="utf-8"))
    assert payload["review_id"] in reviews
    assert reviews[payload["review_id"]]["notes"] == "送审前测试"
    assert "stored_path" not in json.dumps(reviews)
    assert str(tmp_path) not in json.dumps(reviews)
    assert "公开测试内容" not in json.dumps(reviews, ensure_ascii=False)

    query = client.get(f"/api/reviews/{payload['review_id']}")
    assert query.status_code == 200
    assert query.json() == payload


def test_get_missing_review_returns_404(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)

    response = client.get("/api/reviews/missing-review")

    assert response.status_code == 404
    assert response.json()["detail"] == "Review task not found."


def test_create_review_missing_task_returns_404(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)

    response = create_review("missing-task")

    assert response.status_code == 404
    assert response.json()["detail"] == "File task not found."


def test_create_review_requires_redacted_file(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()

    response = create_review(uploaded["task_id"])

    assert response.status_code == 409
    assert response.json()["detail"] == "A redacted file must be generated before review."


def test_create_review_requires_verification_result(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    mark_task_redacted(uploaded["task_id"], verification_checked=None, verification_passed=None)

    response = create_review(uploaded["task_id"])

    assert response.status_code == 409
    assert response.json()["detail"] == "Redaction verification must be completed before review."


def test_create_review_rejects_failed_verification_without_risk_acceptance(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    mark_task_redacted(uploaded["task_id"], verification_passed=False)

    response = create_review(uploaded["task_id"])

    assert response.status_code == 409
    assert response.json()["detail"] == "Redaction verification failed. Set allow_failed_verification=true to accept the risk."


def test_create_review_allows_failed_verification_when_risk_is_accepted(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    mark_task_redacted(uploaded["task_id"], verification_passed=False)

    response = create_review(uploaded["task_id"], allow_failed_verification=True)

    assert response.status_code == 200
    payload = response.json()
    assert payload["verification_passed"] is False
    assert payload["risk_accepted"] is True
    assert payload["mock_result"]["summary"] == "Mock review task created with failed verification accepted by user."
    assert payload["mock_result"]["issues"] == [
        {"level": "warning", "message": "Redacted file verification failed before review."}
    ]


def test_create_review_rejects_missing_redacted_sha256(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    mark_task_redacted(uploaded["task_id"], verification_passed=True, include_sha256=False)

    response = create_review(uploaded["task_id"])

    assert response.status_code == 500
    assert response.json()["detail"] == "Redacted file metadata is missing sha256."


def test_create_review_validates_review_type_and_notes_length(monkeypatch, tmp_path):
    configure_review_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    mark_task_redacted(uploaded["task_id"], verification_passed=True)

    invalid_type = create_review(uploaded["task_id"], review_type="deepseek")
    long_notes = create_review(uploaded["task_id"], notes="x" * 501)

    assert invalid_type.status_code == 422
    assert long_notes.status_code == 422
