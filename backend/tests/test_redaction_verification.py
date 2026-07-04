import io
import json
import shutil
from pathlib import Path

import fitz
from docx import Document
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_CONTENT_TYPE = "application/pdf"


def configure_verification_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "export_dir", tmp_path / "exports")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_docx_bytes(text: str = "采购人名称：某某单位") -> bytes:
    document = Document()
    document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def build_pdf_bytes(lines=None) -> bytes:
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(lines or ["Supplier Alpha"]):
        page.insert_text((72, 88 + index * 24), line, fontsize=12, fontname="helv")
    data = document.tobytes()
    document.close()
    return data


def upload_docx(content: bytes) -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("verify.docx", content, DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def upload_pdf(content: bytes) -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("verify.pdf", content, PDF_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def keyword_rule(rule_id: str, label: str, pattern: str, method: str = "placeholder") -> dict:
    return {
        "rule_id": rule_id,
        "label": label,
        "match_type": "keyword",
        "pattern": pattern,
        "risk_level": "high",
        "redaction_method": method,
    }


def preview_request(task_id: str, rules):
    return client.post(
        f"/api/files/{task_id}/preview",
        json={"rules": rules, "context_chars": 20, "case_sensitive": False},
    )


def redact_request(task_id: str, rules, exclude_match_ids=None):
    return client.post(
        f"/api/files/{task_id}/redact",
        json={"rules": rules, "case_sensitive": False, "exclude_match_ids": exclude_match_ids or []},
    )


def test_docx_redaction_verification_passes_after_redact(monkeypatch, tmp_path):
    configure_verification_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())

    response = redact_request(uploaded["task_id"], [keyword_rule("buyer", "采购人名称", "某某单位")])

    assert response.status_code == 200
    payload = response.json()
    assert payload["redacted_file"]["filename"].endswith(".docx")
    assert payload["verification"] == {
        "checked": True,
        "passed": True,
        "remaining_match_count": 0,
        "remaining_matches": [],
        "possible_allowed_remaining_count": 0,
        "warning": None,
    }


def test_pdf_redaction_verification_passes_after_redact(monkeypatch, tmp_path):
    configure_verification_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha", "Visible Beta"]))

    response = redact_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha", "black_box")])

    assert response.status_code == 200
    verification = response.json()["verification"]
    assert verification["checked"] is True
    assert verification["passed"] is True
    assert verification["remaining_match_count"] == 0


def test_docx_verification_fails_when_export_still_contains_keyword(monkeypatch, tmp_path):
    configure_verification_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes("采购人名称：某某单位"))

    def copy_without_redacting(source_path, export_path, rules, case_sensitive, matches_to_redact=None):
        export_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, export_path)
        return len(matches_to_redact or [])

    monkeypatch.setattr(files, "redact_docx_file", copy_without_redacting)
    response = redact_request(uploaded["task_id"], [keyword_rule("buyer", "采购人名称", "某某单位")])

    assert response.status_code == 200
    payload = response.json()
    assert payload["redacted_file"]["filename"].endswith(".docx")
    verification = payload["verification"]
    assert verification["checked"] is True
    assert verification["passed"] is False
    assert verification["remaining_match_count"] == 1
    assert verification["warning"] == "Redacted file still contains configured sensitive keywords."
    remaining = verification["remaining_matches"][0]
    assert remaining["location_type"] == "paragraph"
    assert remaining["index_path"] == "paragraphs[0]"
    assert remaining["context_before"] == "采购人名称："
    assert remaining["matched_text_preview"] == "某某单位"
    assert remaining["page_number"] is None


def test_pdf_verification_fails_when_export_still_contains_keyword(monkeypatch, tmp_path):
    configure_verification_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha"]))

    def copy_pdf_without_redacting(source_path, export_path, matches_to_redact):
        export_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, export_path)
        return len(matches_to_redact), 0

    monkeypatch.setattr(files, "redact_pdf_file", copy_pdf_without_redacting)
    response = redact_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha", "black_box")])

    assert response.status_code == 200
    payload = response.json()
    assert payload["redacted_file"]["filename"].endswith(".pdf")
    verification = payload["verification"]
    assert verification["passed"] is False
    assert verification["remaining_match_count"] == 1
    assert verification["remaining_matches"][0]["page_number"] == 1
    assert verification["remaining_matches"][0]["location_type"] == "pdf_text_line"


def test_verification_metadata_saves_only_statistics(monkeypatch, tmp_path):
    configure_verification_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes("采购人名称：某某单位"))

    def copy_without_redacting(source_path, export_path, rules, case_sensitive, matches_to_redact=None):
        export_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, export_path)
        return len(matches_to_redact or [])

    monkeypatch.setattr(files, "redact_docx_file", copy_without_redacting)
    response = redact_request(uploaded["task_id"], [keyword_rule("buyer", "采购人名称", "某某单位")])
    assert response.status_code == 200

    metadata_text = files.settings.task_metadata_path.read_text()
    metadata = json.loads(metadata_text)[uploaded["task_id"]]
    assert metadata["verification_checked"] is True
    assert metadata["verification_passed"] is False
    assert metadata["verification_remaining_match_count"] == 1
    assert "remaining_matches" not in metadata
    assert "matched_text_preview" not in metadata_text
    assert "某某单位" not in metadata_text
    assert "采购人名称：" not in metadata_text


def test_verification_ignores_rules_when_all_matches_are_excluded(monkeypatch, tmp_path):
    configure_verification_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes("保留某某单位"))
    rules = [keyword_rule("buyer", "采购人名称", "某某单位")]
    preview = preview_request(uploaded["task_id"], rules)
    excluded_match_ids = [match["match_id"] for match in preview.json()["matches"]]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=excluded_match_ids)

    assert response.status_code == 200
    payload = response.json()
    assert payload["redaction_count"] == 0
    assert payload["verification"]["passed"] is True
    assert payload["verification"]["remaining_match_count"] == 0


def test_verification_warns_when_remaining_keyword_may_be_user_excluded(monkeypatch, tmp_path):
    configure_verification_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes("保留某某单位，隐藏某某单位"))
    rules = [keyword_rule("buyer", "采购人名称", "某某单位")]
    preview = preview_request(uploaded["task_id"], rules)
    excluded_match_id = preview.json()["matches"][0]["match_id"]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=[excluded_match_id])

    assert response.status_code == 200
    verification = response.json()["verification"]
    assert verification["passed"] is False
    assert verification["remaining_match_count"] == 1
    assert verification["possible_allowed_remaining_count"] == 1
    assert verification["warning"] == "Some remaining keywords may come from matches intentionally excluded by the user."
