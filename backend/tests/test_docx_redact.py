import io
import json
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app.api.routes import files
from app.main import app


client = TestClient(app)

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def configure_redact_settings(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(files.settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(files.settings, "export_dir", tmp_path / "exports")
    monkeypatch.setattr(files.settings, "task_metadata_path", tmp_path / "tasks" / "tasks.json")
    monkeypatch.setattr(files.settings, "max_upload_size_bytes", 50 * 1024 * 1024)


def build_docx_bytes(
    paragraphs=None,
    table_cell_text="表格供应商：某某单位",
    header_text="页眉供应商：某某单位",
    footer_text="页脚电话：13812345678",
) -> bytes:
    document = Document()
    for paragraph in paragraphs or ["采购人名称：某某单位"]:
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
        files={"file": ("redact.docx", content, DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    return response.json()


def upload_pdf() -> dict:
    response = client.post(
        "/api/files",
        files={"file": ("notice.pdf", b"%PDF-1.7", "application/pdf")},
    )
    assert response.status_code == 200
    return response.json()


def keyword_rule(rule_id: str, label: str, pattern: str, redaction_method="placeholder") -> dict:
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


def read_docx_texts(path: Path) -> list[str]:
    document = Document(str(path))
    texts: list[str] = []
    texts.extend(paragraph.text for paragraph in document.paragraphs)
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                texts.extend(paragraph.text for paragraph in cell.paragraphs)
    for section in document.sections:
        texts.extend(paragraph.text for paragraph in section.header.paragraphs)
        texts.extend(paragraph.text for paragraph in section.footer.paragraphs)
    return texts


def test_redact_replaces_paragraph_keyword_with_placeholder(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["采购人名称：某某单位"]))

    response = redact_request(uploaded["task_id"], [keyword_rule("buyer", "采购人名称", "某某单位")])

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "redacted"
    assert payload["redaction_count"] == 3
    texts = read_docx_texts(exported_path(payload))
    assert "采购人名称：[已隐藏-采购人名称]" in texts


def test_redact_replaces_table_header_and_footer_keywords(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())

    response = redact_request(
        uploaded["task_id"],
        [
            keyword_rule("supplier", "供应商", "某某单位"),
            keyword_rule("phone", "联系电话", "13812345678", redaction_method="mask"),
        ],
    )

    assert response.status_code == 200
    texts = read_docx_texts(exported_path(response.json()))
    assert "表格供应商：[已隐藏-供应商]" in texts
    assert "页眉供应商：[已隐藏-供应商]" in texts
    assert "页脚电话：13*******78" in texts


def test_redact_mask_handles_phone_and_short_chinese_text(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["联系人：张三；手机：13812345678"]))

    response = redact_request(
        uploaded["task_id"],
        [
            keyword_rule("name", "联系人", "张三", redaction_method="mask"),
            keyword_rule("phone", "手机", "13812345678", redaction_method="mask"),
        ],
    )

    assert response.status_code == 200
    texts = read_docx_texts(exported_path(response.json()))
    assert "联系人：**；手机：13*******78" in texts


def test_redact_replaces_multiple_occurrences_and_multiple_rules(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["某某单位、某某单位，编号ABC123"],
            table_cell_text="表格无关内容",
            header_text="页眉无关内容",
        )
    )

    response = redact_request(
        uploaded["task_id"],
        [
            keyword_rule("buyer", "单位", "某某单位"),
            keyword_rule("code", "编号", "ABC123", redaction_method="mask"),
        ],
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["redaction_count"] == 3
    texts = read_docx_texts(exported_path(payload))
    assert "[已隐藏-单位]、[已隐藏-单位]，编号A****3" in texts


def test_redact_case_insensitive_and_case_sensitive(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    insensitive_upload = upload_docx(build_docx_bytes(paragraphs=["Supplier Alpha alpha ALPHA"]))

    insensitive = redact_request(
        insensitive_upload["task_id"],
        [keyword_rule("supplier", "供应商", "alpha")],
        case_sensitive=False,
    )

    assert insensitive.status_code == 200
    assert insensitive.json()["redaction_count"] == 3

    sensitive_upload = upload_docx(build_docx_bytes(paragraphs=["Supplier Alpha alpha ALPHA"]))
    sensitive = redact_request(
        sensitive_upload["task_id"],
        [keyword_rule("supplier", "供应商", "alpha")],
        case_sensitive=True,
    )

    assert sensitive.status_code == 200
    assert sensitive.json()["redaction_count"] == 1
    assert "Supplier Alpha [已隐藏-供应商] ALPHA" in read_docx_texts(exported_path(sensitive.json()))


def test_redact_export_does_not_overwrite_original_and_can_be_opened(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["采购人名称：某某单位"]))
    original_path = files.settings.upload_dir / f"{uploaded['task_id']}.docx"
    original_bytes = original_path.read_bytes()

    response = redact_request(uploaded["task_id"], [keyword_rule("buyer", "采购人名称", "某某单位")])

    assert response.status_code == 200
    redacted_path = exported_path(response.json())
    assert redacted_path.exists()
    assert redacted_path != original_path
    assert original_path.read_bytes() == original_bytes
    assert "某某单位" not in "\n".join(read_docx_texts(redacted_path))


def test_redact_updates_metadata_without_saving_sensitive_body_or_matches(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes(paragraphs=["采购人名称：某某单位"]))

    response = redact_request(uploaded["task_id"], [keyword_rule("buyer", "采购人名称", "某某单位")])

    assert response.status_code == 200
    metadata_text = files.settings.task_metadata_path.read_text()
    metadata = json.loads(metadata_text)
    task_metadata = metadata[uploaded["task_id"]]
    assert task_metadata["status"] == "redacted"
    assert task_metadata["redaction_count"] == response.json()["redaction_count"]
    assert "redacted_at" in task_metadata
    assert task_metadata["updated_at"] == task_metadata["redacted_at"]
    assert task_metadata["redacted_file"]["sha256"] == response.json()["redacted_file"]["sha256"]
    assert task_metadata["redacted_file"]["size_bytes"] == response.json()["redacted_file"]["size_bytes"]
    assert "stored_path" in task_metadata["redacted_file"]
    assert "matches" not in task_metadata
    assert "某某单位" not in metadata_text
    assert "采购人名称：" not in metadata_text


def test_redact_pdf_no_longer_returns_docx_only_unsupported_error(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_pdf()

    response = redact_request(uploaded["task_id"], [keyword_rule("pdf", "PDF", "PDF", redaction_method="black_box")])

    assert response.status_code != 415


def test_redact_missing_task_returns_404(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)

    response = redact_request("missing-task", [keyword_rule("buyer", "采购人名称", "某某单位")])

    assert response.status_code == 404
    assert response.json()["detail"] == "File task not found."


def test_redact_missing_internal_file_returns_clear_error(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())
    (files.settings.upload_dir / f"{uploaded['task_id']}.docx").unlink()

    response = redact_request(uploaded["task_id"], [keyword_rule("buyer", "采购人名称", "某某单位")])

    assert response.status_code == 500
    assert response.json()["detail"] == "Stored upload file is missing."


def test_redact_empty_rules_and_empty_pattern_return_validation_error(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())

    assert redact_request(uploaded["task_id"], []).status_code == 422
    assert redact_request(uploaded["task_id"], [keyword_rule("empty", "空规则", "   ")]).status_code == 422


def test_redact_regex_and_unsupported_method_return_clear_error(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(build_docx_bytes())
    regex_rule = keyword_rule("regex", "正则", "某某")
    regex_rule["match_type"] = "regex"
    unsupported_method_rule = keyword_rule("alias", "别名", "某某单位", redaction_method="alias")

    regex_response = redact_request(uploaded["task_id"], [regex_rule])
    unsupported_method_response = redact_request(uploaded["task_id"], [unsupported_method_rule])

    assert regex_response.status_code == 400
    assert regex_response.json()["detail"] == "Only keyword match_type is supported."
    assert unsupported_method_response.status_code == 400
    assert unsupported_method_response.json()["detail"] == "Only placeholder and mask redaction_method are supported."


def test_redact_without_exclusions_keeps_full_redaction_behavior_and_reports_counts(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["某某单位、某某单位，编号ABC123"],
            table_cell_text="表格无关内容",
            header_text="页眉无关内容",
            footer_text="页脚无关内容",
        )
    )
    rules = [
        keyword_rule("buyer", "单位", "某某单位"),
        keyword_rule("code", "编号", "ABC123", redaction_method="mask"),
    ]

    response = redact_request(uploaded["task_id"], rules)

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_match_count"] == 3
    assert payload["excluded_match_count"] == 0
    assert payload["redaction_count"] == 3
    assert payload["skipped_unknown_match_ids"] == []
    assert "[已隐藏-单位]、[已隐藏-单位]，编号A****3" in read_docx_texts(exported_path(payload))


def test_redact_can_exclude_one_existing_paragraph_match(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["第一处某某单位，第二处某某单位"],
            table_cell_text="表格无关内容",
            header_text="页眉无关内容",
            footer_text="页脚无关内容",
        )
    )
    rules = [keyword_rule("buyer", "单位", "某某单位")]
    preview = preview_request(uploaded["task_id"], rules)
    assert preview.status_code == 200
    excluded_match_id = preview.json()["matches"][0]["match_id"]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=[excluded_match_id])

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_match_count"] == 2
    assert payload["excluded_match_count"] == 1
    assert payload["redaction_count"] == 1
    assert "第一处某某单位，第二处[已隐藏-单位]" in read_docx_texts(exported_path(payload))


def test_redact_can_exclude_one_match_in_same_table_cell(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["正文无关内容"],
            table_cell_text="表格甲方某某单位，乙方某某单位",
            header_text="页眉无关内容",
            footer_text="页脚无关内容",
        )
    )
    rules = [keyword_rule("supplier", "供应商", "某某单位")]
    preview = preview_request(uploaded["task_id"], rules)
    assert preview.status_code == 200
    excluded_match_id = preview.json()["matches"][1]["match_id"]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=[excluded_match_id])

    assert response.status_code == 200
    payload = response.json()
    assert payload["redaction_count"] == 1
    assert "表格甲方[已隐藏-供应商]，乙方某某单位" in read_docx_texts(exported_path(payload))


def test_redact_can_exclude_header_and_footer_matches(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["正文无关内容"],
            table_cell_text="表格无关内容",
            header_text="页眉供应商：某某单位",
            footer_text="页脚供应商：某某单位",
        )
    )
    rules = [keyword_rule("supplier", "供应商", "某某单位")]
    preview = preview_request(uploaded["task_id"], rules)
    assert preview.status_code == 200
    matches = preview.json()["matches"]
    header_match_id = next(match["match_id"] for match in matches if match["location_type"] == "header")
    footer_match_id = next(match["match_id"] for match in matches if match["location_type"] == "footer")

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=[header_match_id, footer_match_id])

    assert response.status_code == 200
    payload = response.json()
    assert payload["redaction_count"] == 0
    assert payload["excluded_match_count"] == 2
    texts = read_docx_texts(exported_path(payload))
    assert "页眉供应商：某某单位" in texts
    assert "页脚供应商：某某单位" in texts


def test_redact_can_exclude_single_match_across_multiple_rules(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["单位某某单位，编号ABC123"],
            table_cell_text="表格无关内容",
            header_text="页眉无关内容",
            footer_text="页脚无关内容",
        )
    )
    rules = [
        keyword_rule("buyer", "单位", "某某单位"),
        keyword_rule("code", "编号", "ABC123", redaction_method="mask"),
    ]
    preview = preview_request(uploaded["task_id"], rules)
    assert preview.status_code == 200
    code_match_id = next(match["match_id"] for match in preview.json()["matches"] if match["rule_id"] == "code")

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=[code_match_id])

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_match_count"] == 2
    assert payload["excluded_match_count"] == 1
    assert payload["redaction_count"] == 1
    assert "单位[已隐藏-单位]，编号ABC123" in read_docx_texts(exported_path(payload))


def test_redact_ignores_unknown_exclude_match_ids_and_reports_them(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["采购人名称：某某单位"],
            table_cell_text="表格无关内容",
            header_text="页眉无关内容",
            footer_text="页脚无关内容",
        )
    )
    rules = [keyword_rule("buyer", "采购人名称", "某某单位")]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=["m-999999"])

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_match_count"] == 1
    assert payload["excluded_match_count"] == 0
    assert payload["redaction_count"] == 1
    assert payload["skipped_unknown_match_ids"] == ["m-999999"]


def test_redact_exclusion_metadata_does_not_save_sensitive_body_or_matches(monkeypatch, tmp_path):
    configure_redact_settings(monkeypatch, tmp_path)
    uploaded = upload_docx(
        build_docx_bytes(
            paragraphs=["保留某某单位，隐藏某某单位"],
            table_cell_text="表格无关内容",
            header_text="页眉无关内容",
            footer_text="页脚无关内容",
        )
    )
    rules = [keyword_rule("buyer", "采购人名称", "某某单位")]
    preview = preview_request(uploaded["task_id"], rules)
    excluded_match_id = preview.json()["matches"][0]["match_id"]

    response = redact_request(uploaded["task_id"], rules, exclude_match_ids=[excluded_match_id])

    assert response.status_code == 200
    metadata_text = files.settings.task_metadata_path.read_text()
    metadata = json.loads(metadata_text)
    task_metadata = metadata[uploaded["task_id"]]
    assert task_metadata["total_match_count"] == 2
    assert task_metadata["excluded_match_count"] == 1
    assert task_metadata["redaction_count"] == 1
    assert "matches" not in task_metadata
    assert "matched_text_preview" not in metadata_text
    assert "某某单位" not in metadata_text
    assert "保留" not in metadata_text
