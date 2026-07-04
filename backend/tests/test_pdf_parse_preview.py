import json
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app
from app.services import pdf_parser


client = TestClient(app)

PDF_CONTENT_TYPE = "application/pdf"


def configure_pdf_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_pdf_bytes(lines=None) -> bytes:
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(lines or ["采购人名称：某某单位", "Alpha alpha ALPHA", "编号 ABC123"]):
        fontname = "china-s" if any("\u4e00" <= char <= "\u9fff" for char in line) else "helv"
        page.insert_text((72, 88 + index * 24), line, fontsize=12, fontname=fontname)
    data = document.tobytes()
    document.close()
    return data


def build_empty_pdf_bytes() -> bytes:
    document = fitz.open()
    document.new_page()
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


def upload_pdf(content: bytes, filename: str = "notice.pdf") -> dict:
    response = client.post(
        "/api/files",
        files={"file": (filename, content, PDF_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def parse_request(task_id: str):
    return client.post(f"/api/files/{task_id}/parse")


def preview_request(task_id: str, rules, context_chars=20, case_sensitive=False):
    return client.post(
        f"/api/files/{task_id}/preview",
        json={
            "rules": rules,
            "context_chars": context_chars,
            "case_sensitive": case_sensitive,
        },
    )


def keyword_rule(rule_id: str, label: str, pattern: str, risk_level="high", redaction_method="black_box") -> dict:
    return {
        "rule_id": rule_id,
        "label": label,
        "match_type": "keyword",
        "pattern": pattern,
        "risk_level": risk_level,
        "redaction_method": redaction_method,
    }


def test_parse_uploaded_text_pdf_returns_items_with_page_number_and_bbox(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["采购人名称：某某单位"]))

    response = parse_request(uploaded["task_id"])

    assert response.status_code == 200
    payload = response.json()
    assert payload["task_id"] == uploaded["task_id"]
    assert payload["file_ext"] == ".pdf"
    assert payload["status"] == "parsed"
    assert payload["item_count"] >= 1
    item = payload["items"][0]
    assert item["location_type"] == "pdf_text_line"
    assert item["index_path"].startswith("pages[0].blocks[")
    assert item["text"] == "采购人名称：某某单位"
    assert item["page_number"] == 1
    assert len(item["bbox"]) == 4
    assert all(isinstance(value, float) for value in item["bbox"])


def test_parse_empty_pdf_returns_zero_items_with_warning(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_empty_pdf_bytes())

    response = parse_request(uploaded["task_id"])

    assert response.status_code == 200
    payload = response.json()
    assert payload["file_ext"] == ".pdf"
    assert payload["item_count"] == 0
    assert payload["items"] == []
    assert payload["parse_warning"] == "No extractable text found. OCR is not supported yet."


def test_preview_pdf_matches_keyword_with_page_number_and_bbox(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["采购人名称：某某单位"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("buyer-name", "采购人名称", "某某单位")])

    assert response.status_code == 200
    payload = response.json()
    assert payload["file_ext"] == ".pdf"
    assert payload["status"] == "previewed"
    assert payload["match_count"] == 1
    match = payload["matches"][0]
    assert match["location_type"] == "pdf_text_line"
    assert match["page_number"] == 1
    assert len(match["bbox"]) == 4
    assert match["matched_text_preview"] == "某某单位"
    assert match["context_before"] == "采购人名称："


def test_preview_pdf_returns_keyword_bbox_from_search_for(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha Redaction"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha")])

    assert response.status_code == 200
    match = response.json()["matches"][0]
    assert match["bbox_source"] == "search_for"
    assert len(match["line_bbox"]) == 4
    assert match["bbox"][2] - match["bbox"][0] < match["line_bbox"][2] - match["line_bbox"][0]
    assert match["bbox"] != match["line_bbox"]


def test_preview_pdf_maps_repeated_keyword_to_each_matching_line(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Alpha first line", "middle text", "Alpha second line"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha")])

    assert response.status_code == 200
    matches = response.json()["matches"]
    assert len(matches) == 2
    assert all(match["bbox_source"] == "search_for" for match in matches)
    assert matches[0]["bbox"][1] < matches[1]["bbox"][1]
    for match in matches:
        assert match["line_bbox"][1] <= match["bbox"][1] <= match["line_bbox"][3]
        assert match["line_bbox"][1] <= match["bbox"][3] <= match["line_bbox"][3]


def test_preview_pdf_chinese_keyword_keeps_match_and_reports_bbox_source(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["采购人名称：某某单位"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("buyer-name", "采购人名称", "某某单位")])

    assert response.status_code == 200
    match = response.json()["matches"][0]
    assert match["matched_text_preview"] == "某某单位"
    assert match["bbox_source"] in {"search_for", "line_fallback"}
    assert len(match["line_bbox"]) == 4


def test_preview_pdf_falls_back_to_line_bbox_when_search_for_finds_no_rect(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    monkeypatch.setattr(pdf_parser, "_search_page_for", lambda page, text: [])
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha Redaction"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha")])

    assert response.status_code == 200
    match = response.json()["matches"][0]
    assert match["bbox_source"] == "line_fallback"
    assert match["bbox"] == match["line_bbox"]


def test_preview_pdf_supports_multiple_matches_in_same_line(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Alpha Alpha Alpha"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("supplier", "供应商", "Alpha")])

    assert response.status_code == 200
    matches = response.json()["matches"]
    assert len(matches) == 3
    assert [match["match_id"] for match in matches] == ["m-000001", "m-000002", "m-000003"]
    assert [match["start"] for match in matches] == [0, 6, 12]


def test_preview_pdf_supports_multiple_rules(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["Supplier Alpha", "Code ABC123"]))
    rules = [
        keyword_rule("supplier", "供应商", "Alpha", redaction_method="placeholder"),
        keyword_rule("code", "编号", "ABC123", risk_level="medium", redaction_method="mask"),
    ]

    response = preview_request(uploaded["task_id"], rules)

    assert response.status_code == 200
    assert [match["rule_id"] for match in response.json()["matches"]] == ["supplier", "code"]


def test_preview_pdf_supports_case_sensitive_and_insensitive_matching(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    insensitive_upload = upload_pdf(build_pdf_bytes(["Alpha alpha ALPHA"]))

    insensitive = preview_request(
        insensitive_upload["task_id"],
        [keyword_rule("supplier", "供应商", "alpha")],
        case_sensitive=False,
    )

    assert insensitive.status_code == 200
    assert insensitive.json()["match_count"] == 3

    sensitive_upload = upload_pdf(build_pdf_bytes(["Alpha alpha ALPHA"]))
    sensitive = preview_request(
        sensitive_upload["task_id"],
        [keyword_rule("supplier", "供应商", "alpha")],
        case_sensitive=True,
    )

    assert sensitive.status_code == 200
    assert sensitive.json()["match_count"] == 1
    assert sensitive.json()["matches"][0]["matched_text_preview"] == "alpha"


def test_pdf_preview_updates_metadata_without_saving_text_or_matches(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes(["采购人名称：某某单位"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("buyer-name", "采购人名称", "某某单位")])

    assert response.status_code == 200
    metadata_text = files.settings.task_metadata_path.read_text()
    metadata = json.loads(metadata_text)
    task_metadata = metadata[uploaded["task_id"]]
    assert task_metadata["status"] == "previewed"
    assert task_metadata["preview_match_count"] == 1
    assert "previewed_at" in task_metadata
    assert "matches" not in task_metadata
    assert "某某单位" not in metadata_text
    assert "采购人名称" not in metadata_text


def test_pdf_parse_missing_task_and_missing_internal_file_return_clear_errors(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)

    missing_task = parse_request("missing-task")
    assert missing_task.status_code == 404
    assert missing_task.json()["detail"] == "File task not found."

    uploaded = upload_pdf(build_pdf_bytes())
    (files.settings.upload_dir / f"{uploaded['task_id']}.pdf").unlink()
    missing_file = parse_request(uploaded["task_id"])
    assert missing_file.status_code == 500
    assert missing_file.json()["detail"] == "Stored upload file is missing."


def test_pdf_parse_corrupt_pdf_returns_clear_error(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(b"%PDF-1.7\nnot a valid pdf")

    response = parse_request(uploaded["task_id"])

    assert response.status_code == 400
    assert response.json()["detail"] == "PDF could not be opened or parsed."


def test_pdf_parse_encrypted_pdf_returns_clear_error(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_encrypted_pdf_bytes())

    response = parse_request(uploaded["task_id"])

    assert response.status_code == 400
    assert response.json()["detail"] == "Encrypted PDF files are not supported yet."


def test_pdf_preview_regex_match_type_returns_clear_error(monkeypatch, tmp_path):
    configure_pdf_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf(build_pdf_bytes())
    rule = keyword_rule("regex", "正则", "Alpha")
    rule["match_type"] = "regex"

    response = preview_request(uploaded["task_id"], [rule])

    assert response.status_code == 400
    assert response.json()["detail"] == "Only keyword match_type is supported."
