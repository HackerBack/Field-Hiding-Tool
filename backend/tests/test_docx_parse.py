import io
import json
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def configure_parse_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_docx_bytes() -> bytes:
    document = Document()
    document.add_paragraph("采购人名称：某某单位")
    document.add_paragraph("   ")
    table = document.add_table(rows=2, cols=3)
    table.cell(1, 2).text = "联系人：张三"
    section = document.sections[0]
    section.header.paragraphs[0].text = "内部资料"
    section.footer.paragraphs[0].text = "联系电话：123456"

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def upload_docx() -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("采购文件.docx", build_docx_bytes(), DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def test_parse_uploaded_docx_returns_paragraph_table_header_and_footer(monkeypatch, tmp_path):
    configure_parse_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()

    response = client.post(f"/api/files/{uploaded['task_id']}/parse")

    assert response.status_code == 200
    payload = response.json()
    assert payload["task_id"] == uploaded["task_id"]
    assert payload["file_ext"] == ".docx"
    assert payload["status"] == "parsed"
    assert payload["item_count"] == len(payload["items"])

    items_by_text = {item["text"]: item for item in payload["items"]}
    assert items_by_text["采购人名称：某某单位"]["location_type"] == "paragraph"
    assert items_by_text["采购人名称：某某单位"]["index_path"] == "paragraphs[0]"
    assert items_by_text["联系人：张三"]["location_type"] == "table_cell"
    assert items_by_text["联系人：张三"]["index_path"] == "tables[0].rows[1].cells[2]"
    assert items_by_text["内部资料"]["location_type"] == "header"
    assert items_by_text["内部资料"]["index_path"] == "sections[0].header.paragraphs[0]"
    assert items_by_text["联系电话：123456"]["location_type"] == "footer"
    assert items_by_text["联系电话：123456"]["index_path"] == "sections[0].footer.paragraphs[0]"

    assert "   " not in [item["text"] for item in payload["items"]]


def test_parse_updates_task_metadata_without_saving_extracted_body(monkeypatch, tmp_path):
    configure_parse_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()

    response = client.post(f"/api/files/{uploaded['task_id']}/parse")

    assert response.status_code == 200
    payload = response.json()
    metadata = json.loads(files.settings.task_metadata_path.read_text())
    task_metadata = metadata[uploaded["task_id"]]
    assert task_metadata["status"] == "parsed"
    assert task_metadata["parsed_item_count"] == payload["item_count"]
    assert "parsed_at" in task_metadata
    assert task_metadata["updated_at"] == task_metadata["parsed_at"]
    assert "items" not in task_metadata
    assert "采购人名称：某某单位" not in files.settings.task_metadata_path.read_text()
    assert "联系人：张三" not in files.settings.task_metadata_path.read_text()


def test_parse_pdf_no_longer_returns_unsupported_error(monkeypatch, tmp_path):
    configure_parse_settings(monkeypatch, tmp_path)
    response = client.post(
        "/api/files",
        files={"file": ("notice.pdf", b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF", "application/pdf")},
    )
    assert response.status_code == 200
    task_id = response.json()["task_id"]

    parse_response = client.post(f"/api/files/{task_id}/parse")

    assert parse_response.status_code != 415


def test_parse_missing_task_returns_404(monkeypatch, tmp_path):
    configure_parse_settings(monkeypatch, tmp_path)

    response = client.post("/api/files/missing-task/parse")

    assert response.status_code == 404
    assert response.json()["detail"] == "File task not found."


def test_parse_missing_internal_file_returns_clear_error(monkeypatch, tmp_path):
    configure_parse_settings(monkeypatch, tmp_path)
    uploaded = upload_docx()
    stored_file = files.settings.upload_dir / f"{uploaded['task_id']}.docx"
    stored_file.unlink()

    response = client.post(f"/api/files/{uploaded['task_id']}/parse")

    assert response.status_code == 500
    assert response.json()["detail"] == "Stored upload file is missing."
