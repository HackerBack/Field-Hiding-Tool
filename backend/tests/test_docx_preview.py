import io
import json
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def configure_preview_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_docx_bytes(
    paragraphs=None,
    table_cell_text="表格联系人：张三",
    header_text="页眉内部资料",
    footer_text="页脚联系电话：123456",
) -> bytes:
    document = Document()
    for paragraph in paragraphs or ["采购人名称：某某单位，项目名称：测试项目"]:
        document.add_paragraph(paragraph)

    table = document.add_table(rows=2, cols=3)
    table.cell(1, 2).text = table_cell_text
    section = document.sections[0]
    section.header.paragraphs[0].text = header_text
    section.footer.paragraphs[0].text = footer_text

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def upload_docx(content: bytes) -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("preview.docx", content, DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def preview_request(task_id: str, rules, context_chars=20, case_sensitive=False):
    return client.post(
        f"/api/files/{task_id}/preview",
        json={
            "rules": rules,
            "context_chars": context_chars,
            "case_sensitive": case_sensitive,
        },
    )


def keyword_rule(rule_id: str, label: str, pattern: str, risk_level="high", redaction_method="placeholder") -> dict:
    return {
        "rule_id": rule_id,
        "label": label,
        "match_type": "keyword",
        "pattern": pattern,
        "risk_level": risk_level,
        "redaction_method": redaction_method,
    }


def test_preview_matches_docx_paragraph_table_header_and_footer(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())

    response = preview_request(
        uploaded["task_id"],
        [
            keyword_rule("buyer-name", "采购人名称", "某某单位"),
            keyword_rule("contact-name", "联系人", "张三", risk_level="medium", redaction_method="mask"),
            keyword_rule("header-secret", "页眉", "内部资料", risk_level="low"),
            keyword_rule("footer-phone", "联系电话", "123456", risk_level="medium", redaction_method="mask"),
        ],
        context_chars=6,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["task_id"] == uploaded["task_id"]
    assert payload["file_ext"] == ".docx"
    assert payload["status"] == "previewed"
    assert payload["match_count"] == 4

    matches_by_rule = {match["rule_id"]: match for match in payload["matches"]}
    assert matches_by_rule["buyer-name"]["location_type"] == "paragraph"
    assert matches_by_rule["buyer-name"]["item_id"] == "p-0"
    assert matches_by_rule["buyer-name"]["index_path"] == "paragraphs[0]"
    assert matches_by_rule["buyer-name"]["matched_text_preview"] == "某某单位"
    assert matches_by_rule["buyer-name"]["context_before"] == "采购人名称："
    assert matches_by_rule["buyer-name"]["context_after"] == "，项目名称："
    assert matches_by_rule["buyer-name"]["confirmed"] is True

    assert matches_by_rule["contact-name"]["location_type"] == "table_cell"
    assert matches_by_rule["contact-name"]["index_path"] == "tables[0].rows[1].cells[2]"
    assert matches_by_rule["header-secret"]["location_type"] == "header"
    assert matches_by_rule["header-secret"]["index_path"] == "sections[0].header.paragraphs[0]"
    assert matches_by_rule["footer-phone"]["location_type"] == "footer"
    assert matches_by_rule["footer-phone"]["index_path"] == "sections[0].footer.paragraphs[0]"


def test_preview_returns_multiple_matches_in_same_item(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["某某单位与某某单位共同投标"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("buyer-name", "采购人名称", "某某单位")])

    assert response.status_code == 200
    matches = response.json()["matches"]
    assert len(matches) == 2
    assert [match["start"] for match in matches] == [0, 5]
    assert [match["end"] for match in matches] == [4, 9]


def test_preview_match_ids_are_stable_for_same_file_rules_and_case_sensitivity(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["某某单位与某某单位共同投标，编号ABC123"]))
    rules = [
        keyword_rule("buyer-name", "采购人名称", "某某单位"),
        keyword_rule("project-code", "项目编号", "ABC123", risk_level="medium", redaction_method="mask"),
    ]

    first_response = preview_request(uploaded["task_id"], rules, case_sensitive=False)
    second_response = preview_request(uploaded["task_id"], rules, case_sensitive=False)

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    first_matches = first_response.json()["matches"]
    second_matches = second_response.json()["matches"]
    assert [match["match_id"] for match in first_matches] == ["m-000001", "m-000002", "m-000003"]
    assert [
        (match["match_id"], match["rule_id"], match["item_id"], match["index_path"], match["start"], match["end"])
        for match in first_matches
    ] == [
        (match["match_id"], match["rule_id"], match["item_id"], match["index_path"], match["start"], match["end"])
        for match in second_matches
    ]


def test_preview_supports_multiple_rules(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["采购人：某某单位；编号：ABC123"]))

    response = preview_request(
        uploaded["task_id"],
        [
            keyword_rule("buyer-name", "采购人名称", "某某单位"),
            keyword_rule("project-code", "项目编号", "ABC123", risk_level="medium", redaction_method="alias"),
        ],
    )

    assert response.status_code == 200
    assert [match["rule_id"] for match in response.json()["matches"]] == ["buyer-name", "project-code"]


def test_preview_case_insensitive_matching(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["Supplier Alpha alpha ALPHA"]))

    response = preview_request(
        uploaded["task_id"],
        [keyword_rule("supplier", "供应商", "alpha")],
        case_sensitive=False,
    )

    assert response.status_code == 200
    assert response.json()["match_count"] == 3


def test_preview_case_sensitive_matching(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["Supplier Alpha alpha ALPHA"]))

    response = preview_request(
        uploaded["task_id"],
        [keyword_rule("supplier", "供应商", "alpha")],
        case_sensitive=True,
    )

    assert response.status_code == 200
    matches = response.json()["matches"]
    assert len(matches) == 1
    assert matches[0]["matched_text_preview"] == "alpha"


def test_preview_updates_metadata_without_saving_matches_or_sensitive_text(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["采购人名称：某某单位"]))

    response = preview_request(uploaded["task_id"], [keyword_rule("buyer-name", "采购人名称", "某某单位")])

    assert response.status_code == 200
    metadata_text = files.settings.task_metadata_path.read_text()
    metadata = json.loads(metadata_text)
    task_metadata = metadata[uploaded["task_id"]]
    assert task_metadata["status"] == "previewed"
    assert task_metadata["preview_match_count"] == 1
    assert "previewed_at" in task_metadata
    assert task_metadata["updated_at"] == task_metadata["previewed_at"]
    assert "matches" not in task_metadata
    assert "某某单位" not in metadata_text
    assert "采购人名称：" not in metadata_text


def test_preview_pdf_no_longer_returns_unsupported_error(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    upload_response = client.post(
        "/api/files",
        files={"file": ("notice.pdf", b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF", "application/pdf")},
    )
    assert upload_response.status_code == 200

    response = preview_request(
        upload_response.json()["task_id"],
        [keyword_rule("pdf-keyword", "PDF", "PDF")],
    )

    assert response.status_code != 415


def test_preview_missing_task_returns_404(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)

    response = preview_request("missing-task", [keyword_rule("buyer-name", "采购人名称", "某某单位")])

    assert response.status_code == 404
    assert response.json()["detail"] == "File task not found."


def test_preview_missing_internal_file_returns_clear_error(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())
    (files.settings.upload_dir / f"{uploaded['task_id']}.docx").unlink()

    response = preview_request(uploaded["task_id"], [keyword_rule("buyer-name", "采购人名称", "某某单位")])

    assert response.status_code == 500
    assert response.json()["detail"] == "Stored upload file is missing."


def test_preview_empty_rules_returns_validation_error(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())

    response = preview_request(uploaded["task_id"], [])

    assert response.status_code == 422


def test_preview_empty_pattern_returns_validation_error(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())

    response = preview_request(uploaded["task_id"], [keyword_rule("empty", "空规则", "   ")])

    assert response.status_code == 422


def test_preview_regex_match_type_returns_clear_error(monkeypatch, tmp_path):
    configure_preview_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())
    rule = keyword_rule("regex-rule", "正则", "某某")
    rule["match_type"] = "regex"

    response = preview_request(uploaded["task_id"], [rule])

    assert response.status_code == 400
    assert response.json()["detail"] == "Only keyword match_type is supported."
