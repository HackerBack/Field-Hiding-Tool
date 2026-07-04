import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def configure_upload_settings(monkeypatch, tmp_path: Path, max_size: int = 50 * 1024 * 1024) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", max_size)


def test_upload_valid_docx_file_succeeds_and_saves_file(monkeypatch, tmp_path):
    configure_upload_settings(monkeypatch, tmp_path)
    content = b"fake docx bytes"

    response = client.post(
        "/api/files",
        files={"file": ("example.docx", content, DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["task_id"]
    assert payload["original_filename"] == "example.docx"
    assert payload["file_ext"] == ".docx"
    assert payload["content_type"] == DOCX_CONTENT_TYPE
    assert payload["size_bytes"] == len(content)
    assert payload["sha256"] == hashlib.sha256(content).hexdigest()
    assert payload["status"] == "uploaded"

    saved_files = list(files.settings.upload_dir.iterdir())
    assert len(saved_files) == 1
    assert saved_files[0].name == f"{payload['task_id']}.docx"
    assert saved_files[0].read_bytes() == content
    assert "created_at" in payload

    metadata = json.loads(files.settings.task_metadata_path.read_text())
    task_metadata = metadata[payload["task_id"]]
    assert task_metadata["task_id"] == payload["task_id"]
    assert task_metadata["original_filename"] == "example.docx"
    assert task_metadata["stored_filename"] == f"{payload['task_id']}.docx"
    assert task_metadata["file_ext"] == ".docx"
    assert task_metadata["sha256"] == payload["sha256"]
    assert task_metadata["status"] == "uploaded"
    assert task_metadata["created_at"] == payload["created_at"]
    assert task_metadata["updated_at"] == payload["created_at"]


def test_upload_valid_pdf_file_succeeds(monkeypatch, tmp_path):
    configure_upload_settings(monkeypatch, tmp_path)
    content = b"%PDF-1.7\nfake pdf bytes"

    response = client.post(
        "/api/files",
        files={"file": ("bid-file.pdf", content, "application/pdf")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["file_ext"] == ".pdf"
    assert payload["content_type"] == "application/pdf"
    assert payload["size_bytes"] == len(content)
    assert payload["status"] == "uploaded"
    assert (files.settings.upload_dir / f"{payload['task_id']}.pdf").exists()
    metadata = json.loads(files.settings.task_metadata_path.read_text())
    assert metadata[payload["task_id"]]["file_ext"] == ".pdf"


def test_upload_unsupported_file_type_fails(monkeypatch, tmp_path):
    configure_upload_settings(monkeypatch, tmp_path)

    response = client.post(
        "/api/files",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )

    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]
    assert not files.settings.upload_dir.exists()
    assert not files.settings.task_metadata_path.exists()


def test_upload_supported_extension_with_unsupported_content_type_fails(monkeypatch, tmp_path):
    configure_upload_settings(monkeypatch, tmp_path)

    response = client.post(
        "/api/files",
        files={"file": ("fake.pdf", b"not really a pdf", "text/plain")},
    )

    assert response.status_code == 400
    assert "Unsupported content type" in response.json()["detail"]
    assert not files.settings.upload_dir.exists()
    assert not files.settings.task_metadata_path.exists()


def test_upload_empty_file_fails(monkeypatch, tmp_path):
    configure_upload_settings(monkeypatch, tmp_path)

    response = client.post(
        "/api/files",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is empty."
    assert not files.settings.upload_dir.exists()
    assert not files.settings.task_metadata_path.exists()


def test_upload_file_over_size_limit_fails(monkeypatch, tmp_path):
    configure_upload_settings(monkeypatch, tmp_path, max_size=4)

    response = client.post(
        "/api/files",
        files={"file": ("large.pdf", b"12345", "application/pdf")},
    )

    assert response.status_code == 413
    assert "exceeds the maximum allowed size" in response.json()["detail"]
    assert not files.settings.upload_dir.exists()
    assert not files.settings.task_metadata_path.exists()


def test_upload_sanitizes_original_filename_for_display(monkeypatch, tmp_path):
    configure_upload_settings(monkeypatch, tmp_path)
    content = b"%PDF"

    response = client.post(
        "/api/files",
        files={"file": ("../secret.pdf", content, "application/pdf")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["original_filename"] == "secret.pdf"
    assert (files.settings.upload_dir / f"{payload['task_id']}.pdf").exists()
