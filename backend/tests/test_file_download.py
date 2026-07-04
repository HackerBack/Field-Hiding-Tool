import io
import json
from pathlib import Path

import fitz
from docx import Document
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_CONTENT_TYPE = "application/pdf"


def configure_download_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "export_dir", tmp_path / "exports")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_docx_bytes() -> bytes:
    document = Document()
    document.add_paragraph("采购人名称：某某单位")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def build_pdf_bytes() -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 88), "Supplier Alpha", fontsize=12, fontname="helv")
    data = document.tobytes()
    document.close()
    return data


def upload_docx() -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("source.docx", build_docx_bytes(), DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def upload_pdf(filename: str = "unsafe/../source.pdf") -> dict:
    response = client.post(
        "/api/files",
        files={"file": (filename, build_pdf_bytes(), PDF_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def redact_docx(task_id: str) -> dict:
    response = client.post(
        f"/api/files/{task_id}/redact",
        json={
            "rules": [
                {
                    "rule_id": "buyer",
                    "label": "采购人名称",
                    "match_type": "keyword",
                    "pattern": "某某单位",
                    "risk_level": "high",
                    "redaction_method": "placeholder",
                }
            ],
            "case_sensitive": False,
        },
    )
    assert response.status_code == 200
    return response.json()


def redact_pdf(task_id: str) -> dict:
    response = client.post(
        f"/api/files/{task_id}/redact",
        json={
            "rules": [
                {
                    "rule_id": "supplier",
                    "label": "供应商",
                    "match_type": "keyword",
                    "pattern": "Alpha",
                    "risk_level": "high",
                    "redaction_method": "black_box",
                }
            ],
            "case_sensitive": False,
        },
    )
    assert response.status_code == 200
    return response.json()


def load_downloaded_docx_text(response) -> str:
    document = Document(io.BytesIO(response.content))
    return "\n".join(paragraph.text for paragraph in document.paragraphs)


def load_downloaded_pdf_text(response) -> str:
    document = fitz.open(stream=response.content, filetype="pdf")
    try:
        return "\n".join(page.get_text() for page in document)
    finally:
        document.close()


def read_metadata() -> dict:
    return json.loads(files.settings.task_metadata_path.read_text())


def write_metadata(metadata: dict) -> None:
    files.settings.task_metadata_path.write_text(json.dumps(metadata), encoding="utf-8")


def test_download_redacted_docx_succeeds(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    redact_docx(uploaded["task_id"])

    response = client.get(f"/api/files/{uploaded['task_id']}/redacted/download")

    assert response.status_code == 200
    assert response.headers["content-type"] == DOCX_CONTENT_TYPE
    assert "attachment" in response.headers["content-disposition"]
    assert "source_redacted.docx" in response.headers["content-disposition"]
    assert "某某单位" not in load_downloaded_docx_text(response)
    assert "[已隐藏-采购人名称]" in load_downloaded_docx_text(response)


def test_download_redacted_pdf_succeeds(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf("source.pdf")
    redact_pdf(uploaded["task_id"])

    response = client.get(f"/api/files/{uploaded['task_id']}/redacted/download")

    assert response.status_code == 200
    assert response.headers["content-type"] == PDF_CONTENT_TYPE
    assert "attachment" in response.headers["content-disposition"]
    assert "source_redacted.pdf" in response.headers["content-disposition"]
    assert "Alpha" not in load_downloaded_pdf_text(response)


def test_download_missing_task_returns_404(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)

    response = client.get("/api/files/missing-task/redacted/download")

    assert response.status_code == 404
    assert response.json()["detail"] == "File task not found."


def test_download_before_redaction_returns_clear_error(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()

    response = client.get(f"/api/files/{uploaded['task_id']}/redacted/download")

    assert response.status_code == 409
    assert response.json()["detail"] == "Redacted file is not available for this task."


def test_download_missing_redacted_file_metadata_returns_clear_error(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    redact_docx(uploaded["task_id"])
    metadata = read_metadata()
    metadata[uploaded["task_id"]].pop("redacted_file")
    write_metadata(metadata)

    response = client.get(f"/api/files/{uploaded['task_id']}/redacted/download")

    assert response.status_code == 409
    assert response.json()["detail"] == "Redacted file is not available for this task."


def test_download_missing_stored_path_metadata_returns_clear_error(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    redact_docx(uploaded["task_id"])
    metadata = read_metadata()
    metadata[uploaded["task_id"]]["redacted_file"].pop("stored_path")
    write_metadata(metadata)

    response = client.get(f"/api/files/{uploaded['task_id']}/redacted/download")

    assert response.status_code == 500
    assert response.json()["detail"] == "Redacted file metadata is missing stored_path."
    assert str(tmp_path) not in response.text


def test_download_missing_disk_file_returns_clear_error_without_internal_path(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    redact_docx(uploaded["task_id"])
    metadata = read_metadata()
    redacted_path = Path(metadata[uploaded["task_id"]]["redacted_file"]["stored_path"])
    redacted_path.unlink()

    response = client.get(f"/api/files/{uploaded['task_id']}/redacted/download")

    assert response.status_code == 404
    assert response.json()["detail"] == "Redacted file is missing."
    assert str(tmp_path) not in response.text


def test_download_rejects_unknown_redacted_file_metadata(monkeypatch, tmp_path):
    configure_download_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    redact_docx(uploaded["task_id"])
    metadata = read_metadata()
    metadata[uploaded["task_id"]]["redacted_file"]["file_ext"] = ".txt"
    write_metadata(metadata)

    response = client.get(f"/api/files/{uploaded['task_id']}/redacted/download")

    assert response.status_code == 415
    assert response.json()["detail"] == "Only redacted DOCX and PDF files can be downloaded."
