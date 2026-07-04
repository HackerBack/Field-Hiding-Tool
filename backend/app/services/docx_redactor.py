from __future__ import annotations

from pathlib import Path
from typing import Iterable

from docx import Document
from docx.text.paragraph import Paragraph

from app.schemas.preview import PreviewMatch
from app.schemas.redact import RedactRule


def mask_text(text: str) -> str:
    length = len(text)
    if length <= 2:
        return "*" * length
    if length <= 6:
        return text[0] + ("*" * (length - 2)) + text[-1]
    return text[:2] + ("*" * (length - 4)) + text[-2:]


def _replacement_for_match(matched_text: str, rule: RedactRule) -> str:
    if rule.redaction_method == "mask":
        return mask_text(matched_text)

    label = rule.label.strip()
    if label:
        return f"[已隐藏-{label}]"
    return "[已隐藏]"


def _replace_keyword(text: str, rule: RedactRule, case_sensitive: bool) -> tuple[str, int]:
    if case_sensitive:
        haystack = text
        needle = rule.pattern
    else:
        haystack = text.lower()
        needle = rule.pattern.lower()

    parts: list[str] = []
    replacement_count = 0
    cursor = 0

    while True:
        found = haystack.find(needle, cursor)
        if found == -1:
            break

        end = found + len(rule.pattern)
        matched_text = text[found:end]
        parts.append(text[cursor:found])
        parts.append(_replacement_for_match(matched_text, rule))
        replacement_count += 1
        cursor = end

    if replacement_count == 0:
        return text, 0

    parts.append(text[cursor:])
    return "".join(parts), replacement_count


def _redact_text(text: str, rules: Iterable[RedactRule], case_sensitive: bool) -> tuple[str, int]:
    redacted_text = text
    total_count = 0
    for rule in rules:
        redacted_text, count = _replace_keyword(redacted_text, rule, case_sensitive)
        total_count += count
    return redacted_text, total_count


def _redact_paragraph(paragraph: Paragraph, rules: Iterable[RedactRule], case_sensitive: bool) -> int:
    if not paragraph.text.strip():
        return 0

    redacted_text, count = _redact_text(paragraph.text, rules, case_sensitive)
    if count > 0:
        # MVP trade-off: replacing paragraph.text preserves the document structure but simplifies
        # local run styling inside the changed paragraph. Later work can do run-level replacement.
        paragraph.text = redacted_text
    return count


def _rules_by_match_rule_id(rules: list[RedactRule]) -> dict[str, RedactRule]:
    return {rule.rule_id or f"rule-{index + 1}": rule for index, rule in enumerate(rules)}


def _matches_by_item_id(matches: list[PreviewMatch]) -> dict[str, list[PreviewMatch]]:
    grouped: dict[str, list[PreviewMatch]] = {}
    for match in matches:
        grouped.setdefault(match.item_id, []).append(match)
    return grouped


def _redact_text_by_matches(
    text: str,
    matches: list[PreviewMatch],
    rule_lookup: dict[str, RedactRule],
) -> tuple[str, int]:
    if not text.strip() or not matches:
        return text, 0

    leading_offset = len(text) - len(text.lstrip())
    redacted_text = text
    redaction_count = 0

    for match in sorted(matches, key=lambda item: (item.start, item.end, item.match_id), reverse=True):
        rule = rule_lookup.get(match.rule_id)
        if rule is None:
            continue

        start = leading_offset + match.start
        end = leading_offset + match.end
        if start < 0 or end > len(redacted_text) or start >= end:
            continue

        matched_text = redacted_text[start:end]
        replacement = _replacement_for_match(matched_text, rule)
        redacted_text = redacted_text[:start] + replacement + redacted_text[end:]
        redaction_count += 1

    return redacted_text, redaction_count


def _redact_paragraph_by_matches(
    paragraph: Paragraph,
    matches: list[PreviewMatch],
    rule_lookup: dict[str, RedactRule],
) -> int:
    redacted_text, count = _redact_text_by_matches(paragraph.text, matches, rule_lookup)
    if count > 0:
        paragraph.text = redacted_text
    return count


def redact_docx_file(
    source_path: Path,
    export_path: Path,
    rules: list[RedactRule],
    case_sensitive: bool,
    matches_to_redact: list[PreviewMatch] | None = None,
) -> int:
    document = Document(str(source_path))
    redaction_count = 0

    if matches_to_redact is not None:
        matches_by_item = _matches_by_item_id(matches_to_redact)
        rule_lookup = _rules_by_match_rule_id(rules)

        for paragraph_index, paragraph in enumerate(document.paragraphs):
            redaction_count += _redact_paragraph_by_matches(
                paragraph,
                matches_by_item.get(f"p-{paragraph_index}", []),
                rule_lookup,
            )

        for table_index, table in enumerate(document.tables):
            for row_index, row in enumerate(table.rows):
                for cell_index, cell in enumerate(row.cells):
                    item_id = f"t-{table_index}-{row_index}-{cell_index}"
                    redacted_text, count = _redact_text_by_matches(cell.text, matches_by_item.get(item_id, []), rule_lookup)
                    if count > 0:
                        cell.text = redacted_text
                    redaction_count += count

        for section_index, section in enumerate(document.sections):
            for paragraph_index, paragraph in enumerate(section.header.paragraphs):
                redaction_count += _redact_paragraph_by_matches(
                    paragraph,
                    matches_by_item.get(f"h-{section_index}-p-{paragraph_index}", []),
                    rule_lookup,
                )

            for paragraph_index, paragraph in enumerate(section.footer.paragraphs):
                redaction_count += _redact_paragraph_by_matches(
                    paragraph,
                    matches_by_item.get(f"f-{section_index}-p-{paragraph_index}", []),
                    rule_lookup,
                )

        export_path.parent.mkdir(parents=True, exist_ok=True)
        document.save(str(export_path))
        return redaction_count

    for paragraph in document.paragraphs:
        redaction_count += _redact_paragraph(paragraph, rules, case_sensitive)

    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    redaction_count += _redact_paragraph(paragraph, rules, case_sensitive)

    for section in document.sections:
        for paragraph in section.header.paragraphs:
            redaction_count += _redact_paragraph(paragraph, rules, case_sensitive)

        for paragraph in section.footer.paragraphs:
            redaction_count += _redact_paragraph(paragraph, rules, case_sensitive)

    export_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(export_path))
    return redaction_count
