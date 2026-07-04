import json
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app
from app.services import pdf_parser


client = TestClient(app)

PDF_CONTENT_TYPE = "application/pdf"


def configure_pdf_redact_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "export_dir", tmp_path / "exports")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_pdf_bytes(lines=None) -> bytes:
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(lines or ["Supplier Alpha", "Code ABC123"]):
        page.insert_text((72, 88 + index * 24), line, fontsize=12, fontname="helv")
    data = document.tobytes()
    document.close()
    return data


def build_encrypted_pdf_bytes() -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 88), "Secret Alpha", fontsize=12)
    data = document.tobytes(
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner-password",
        user_pw="user-password",
        permissions=0,
    )
    document.close()
    return data


def upload_pdf(content: bytes, filename: str = "source.pdf") -> dict:
    response = client.post(
        "/api/files",
        files={"file": (filename, content, PDF_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def keyword_rule(rule_id: str, label: str, pattern: str, redaction_method="black_box") -> dict:
    return {
        "rule_id": rule_id,
        "label": label,
        "match_type": "keyword",
        "pattern": pattern,
        "risk_level": "high",
        "redaction_method": redaction_method,
    }


def preview_request(task_id: str, rules, case_sensitive=False):
    return client.post(
        f"/api/files/{task_id}/preview",
        json={
            "rules": rules,
            "context_chars": 20,
            "case_sensitive": case_sensitive,
        },
    )


def redact_request(task_id: str, rules, case_sensitive=False, exclude_match_ids=None):
    return client.post(
        f"/api/files/{task_id}/redact",
        json={
            "rules": rules,
            "case_sensitive": case_sensitive,
            "exclude_match_ids": exclude_match_ids or [],
        },
    )


def exported_path(payload: dict) -> Path:
    return files.settings.export_dir / payload["redacted_file"]["filename"]


def read_pdf_text(path: Path) -> str:
    document = fitz.open(path)
    try:
        return "\n".join(page.get_text() for page in document)
    finally:
        document.close()


def test_pdf_black_box_redact_generates_pdf_and_removes_underlying_text(monkeypatch, tmp_path):
    configure_pdf_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha", "Visible Beta"]))

    response = redact_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha")])

    assert response.status_code == 200
    payload = response.json()
    assert payload["file_ext"] == ".pdf"
    assert payload["status"] == "redacted"
    assert payload["redacted_file"]["file_ext"] == ".pdf"
    assert payload["redaction_count"] == 1
    assert payload["total_match_count"] == 1
    assert payload["excluded_match_count"] == 0
    assert payload["fallback_redaction_count"] == 0
    redacted_path = exported_path(payload)
    assert redacted_path.exists()
    assert redacted_path != files.settings.upload_dir / f"{uploaded['task_id']}.pdf"
    assert "Alpha" not in read_pdf_text(redacted_path)
    assert "Visible Beta" in read_pdf_text(redacted_path)
    document = fitz.open(redacted_path)
    document.close()


def test_pdf_redact_respects_excluded_match_ids_and_keeps_excluded_text(monkeypatch, tmp_path):
    configure_pdf_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Alpha first", "Alpha second"]))
    rules = [keyword_rule("supplier", "供应商", "Alpha")]
    preview = preview_request(uploaded["task_id"], rules)
    assert preview.status_code == 200
    excluded_match_id = preview.json()["matches"][0]["match_id"]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=[excluded_match_id])

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_match_count"] == 2
    assert payload["excluded_match_count"] == 1
    assert payload["redaction_count"] == 1
    text = read_pdf_text(exported_path(payload))
    assert text.count("Alpha") == 1
    assert "first" in text
    assert "second" in text


def test_pdf_redact_can_redact_multiple_rules_and_report_unknown_excludes(monkeypatch, tmp_path):
    configure_pdf_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha", "Code ABC123"]))
    rules = [
        keyword_rule("supplier", "供应商", "Alpha"),
        keyword_rule("code", "编号", "ABC123"),
    ]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=["m-999999"])

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_match_count"] == 2
    assert payload["excluded_match_count"] == 0
    assert payload["redaction_count"] == 2
    assert payload["skipped_unknown_match_ids"] == ["m-999999"]
    text = read_pdf_text(exported_path(payload))
    assert "Alpha" not in text
    assert "ABC123" not in text


def test_pdf_redact_counts_line_fallback_redactions(monkeypatch, tmp_path):
    configure_pdf_redact_settings(monkeypatch, tmp_path)
    monkeypatch.setattr(pdf_parser, "_search_page_for", lambda page, text: [])
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha"]))

    response = redact_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha")])

    assert response.status_code == 200
    payload = response.json()
    assert payload["redaction_count"] == 1
    assert payload["fallback_redaction_count"] == 1
    assert "Alpha" not in read_pdf_text(exported_path(payload))


def test_pdf_redact_rejects_placeholder_and_mask_methods(monkeypatch, tmp_path):
    configure_pdf_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha"]))

    placeholder = redact_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha", "placeholder")])
    mask = redact_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha", "mask")])

    assert placeholder.status_code == 400
    assert placeholder.json()["detail"] == "PDF redaction currently only supports black_box redaction_method."
    assert mask.status_code == 400
    assert mask.json()["detail"] == "PDF redaction currently only supports black_box redaction_method."


def test_pdf_redact_corrupt_and_encrypted_pdf_return_clear_errors(monkeypatch, tmp_path):
    configure_pdf_redact_settings(monkeypatch, tmp_path)
    corrupt = upload_pdf(b"%PDF-1.7\nnot a valid pdf")
    encrypted = upload_pdf(build_encrypted_pdf_bytes())
    rules = [keyword_rule("supplier", "供应商", "Alpha")]

    corrupt_response = redact_request(corrupt["task_id"], rules)
    encrypted_response = redact_request(encrypted["task_id"], rules)

    assert corrupt_response.status_code == 400
    assert corrupt_response.json()["detail"] == "PDF could not be opened or parsed."
    assert encrypted_response.status_code == 400
    assert encrypted_response.json()["detail"] == "Encrypted PDF files are not supported yet."


def test_pdf_redact_metadata_does_not_save_sensitive_text_or_matches(monkeypatch, tmp_path):
    configure_pdf_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier SecretAlpha"]))

    response = redact_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "SecretAlpha")])

    assert response.status_code == 200
    metadata_text = files.settings.task_metadata_path.read_text()
    metadata = json.loads(metadata_text)
    task_metadata = metadata[uploaded["task_id"]]
    assert task_metadata["status"] == "redacted"
    assert task_metadata["fallback_redaction_count"] == response.json()["fallback_redaction_count"]
    assert task_metadata["redacted_file"]["file_ext"] == ".pdf"
    assert "matches" not in task_metadata
    assert "matched_text_preview" not in metadata_text
    assert "SecretAlpha" not in metadata_text
    assert "Supplier" not in metadata_text
