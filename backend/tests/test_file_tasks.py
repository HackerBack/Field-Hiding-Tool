from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app
from app.services.task_store import update_task_metadata


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def configure_task_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def upload_pdf() -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("notice.pdf", b"%PDF-1.7 task lookup", "application/pdf")},
    )
    assert response.status_code == 200
    return response.json()


def test_get_file_task_returns_uploaded_task(monkeypatch, tmp_path):
    configure_task_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf()

    response = client.get(f"/api/files/{uploaded['task_id']}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["task_id"] == uploaded["task_id"]
    assert payload["original_filename"] == "notice.pdf"
    assert payload["file_ext"] == ".pdf"
    assert payload["content_type"] == "application/pdf"
    assert payload["size_bytes"] == uploaded["size_bytes"]
    assert payload["sha256"] == uploaded["sha256"]
    assert payload["status"] == "uploaded"
    assert payload["created_at"] == uploaded["created_at"]
    assert payload["updated_at"] == uploaded["created_at"]


def test_get_file_task_missing_task_returns_404(monkeypatch, tmp_path):
    configure_task_settings(monkeypatch, tmp_path)

    response = client.get("/api/files/does-not-exist")

    assert response.status_code == 404
    assert response.json()["detail"] == "File task not found."


def test_get_file_task_does_not_expose_internal_storage_paths(monkeypatch, tmp_path):
    configure_task_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf()

    response = client.get(f"/api/files/{uploaded['task_id']}")

    assert response.status_code == 200
    payload = response.json()
    assert "stored_path" not in payload
    assert "stored_filename" not in payload
    assert str(tmp_path) not in response.text


def test_get_file_task_returns_lifecycle_statistics(monkeypatch, tmp_path):
    configure_task_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf()
    update_task_metadata(
        files.settings.task_metadata_path,
        uploaded["task_id"],
        {
            "status": "redacted",
            "updated_at": "2999-07-04T12:00:00+08:00",
            "parsed_item_count": 6,
            "preview_match_count": 5,
            "redaction_count": 4,
            "total_match_count": 5,
            "excluded_match_count": 1,
            "fallback_redaction_count": 2,
            "verification_checked": True,
            "verification_passed": False,
            "verification_remaining_match_count": 1,
            "redacted_file": {
                "stored_path": str(tmp_path / "exports" / "redacted.pdf"),
                "stored_filename": "redacted.pdf",
                "file_ext": ".pdf",
            },
        },
    )

    response = client.get(f"/api/files/{uploaded['task_id']}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["parsed_item_count"] == 6
    assert payload["preview_match_count"] == 5
    assert payload["redaction_count"] == 4
    assert payload["total_match_count"] == 5
    assert payload["excluded_match_count"] == 1
    assert payload["fallback_redaction_count"] == 2
    assert payload["verification_checked"] is True
    assert payload["verification_passed"] is False
    assert payload["verification_remaining_match_count"] == 1
    assert "redacted_file" not in payload
    assert str(tmp_path) not in response.text


def test_task_metadata_file_is_created_when_missing(monkeypatch, tmp_path):
    configure_task_settings(monkeypatch, tmp_path)
    assert not files.settings.task_metadata_path.exists()

    uploaded = client.post(
        "/api/files",
        files={"file": ("proposal.docx", b"docx task metadata", DOCX_CONTENT_TYPE)},
    ).json()

    assert files.settings.task_metadata_path.exists()
    assert client.get(f"/api/files/{uploaded['task_id']}").status_code == 200


def test_list_file_tasks_returns_empty_list_when_metadata_missing(monkeypatch, tmp_path):
    configure_task_settings(monkeypatch, tmp_path)

    response = client.get("/api/files")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_list_file_tasks_returns_public_task_summaries(monkeypatch, tmp_path):
    configure_task_settings(monkeypatch, tmp_path)
    first = upload_pdf()
    second = upload_pdf()
    update_task_metadata(
        files.settings.task_metadata_path,
        second["task_id"],
        {
            "status": "redacted",
            "updated_at": "2999-07-04T12:00:00+08:00",
            "preview_match_count": 4,
            "redaction_count": 3,
            "verification_checked": True,
            "verification_passed": True,
            "redacted_file": {
                "stored_path": str(tmp_path / "exports" / "secret.pdf"),
                "stored_filename": "secret.pdf",
                "file_ext": ".pdf",
            },
        },
    )

    response = client.get("/api/files")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["items"][0]["task_id"] == second["task_id"]
    assert payload["items"][0]["status"] == "redacted"
    assert payload["items"][0]["preview_match_count"] == 4
    assert payload["items"][0]["redaction_count"] == 3
    assert payload["items"][0]["verification_passed"] is True
    assert payload["items"][1]["task_id"] == first["task_id"]
    assert "stored_path" not in response.text
    assert "stored_filename" not in response.text
    assert str(tmp_path) not in response.text
