from pathlib import Path

from app.schemas.preview import PreviewMatch
from app.schemas.redact import RedactRule, RedactionVerificationMatch, RedactionVerificationResult
from app.services.docx_parser import extract_docx_text_items
from app.services.pdf_parser import extract_pdf_text_items
from app.services.rule_matcher import find_keyword_matches


SENSITIVE_KEYWORDS_REMAIN_WARNING = "Redacted file still contains configured sensitive keywords."
POSSIBLE_ALLOWED_REMAIN_WARNING = "Some remaining keywords may come from matches intentionally excluded by the user."


def _rule_id(rule: RedactRule, index: int) -> str:
    return rule.rule_id or f"rule-{index + 1}"


def _rules_to_verify(
    rules: list[RedactRule],
    original_matches: list[PreviewMatch],
    excluded_match_ids: set[str],
) -> tuple[list[RedactRule], set[str]]:
    redacted_rule_ids = {match.rule_id for match in original_matches if match.match_id not in excluded_match_ids}
    excluded_rule_ids = {match.rule_id for match in original_matches if match.match_id in excluded_match_ids}
    filtered_rules = [rule for index, rule in enumerate(rules) if _rule_id(rule, index) in redacted_rule_ids]
    return filtered_rules, excluded_rule_ids


def _verification_match(match: PreviewMatch) -> RedactionVerificationMatch:
    return RedactionVerificationMatch(
        rule_id=match.rule_id,
        label=match.label,
        location_type=match.location_type,
        item_id=match.item_id,
        index_path=match.index_path,
        page_number=match.page_number,
        context_before=match.context_before,
        matched_text_preview=match.matched_text_preview,
        context_after=match.context_after,
    )


def verify_redacted_file(
    export_path: Path,
    file_ext: str,
    rules: list[RedactRule],
    case_sensitive: bool,
    original_matches: list[PreviewMatch],
    excluded_match_ids: set[str],
) -> RedactionVerificationResult:
    rules_for_verification, excluded_rule_ids = _rules_to_verify(
        rules=rules,
        original_matches=original_matches,
        excluded_match_ids=excluded_match_ids,
    )

    if not rules_for_verification:
        return RedactionVerificationResult(
            checked=True,
            passed=True,
            remaining_match_count=0,
            remaining_matches=[],
            possible_allowed_remaining_count=0,
            warning=None,
        )

    if file_ext == ".docx":
        items = extract_docx_text_items(export_path)
    else:
        items, _parse_warning = extract_pdf_text_items(export_path)

    remaining_matches = find_keyword_matches(
        items=items,
        rules=rules_for_verification,
        context_chars=20,
        case_sensitive=case_sensitive,
    )
    possible_allowed_remaining_count = sum(1 for match in remaining_matches if match.rule_id in excluded_rule_ids)
    warning = None
    if remaining_matches:
        warning = POSSIBLE_ALLOWED_REMAIN_WARNING if possible_allowed_remaining_count else SENSITIVE_KEYWORDS_REMAIN_WARNING

    return RedactionVerificationResult(
        checked=True,
        passed=not remaining_matches,
        remaining_match_count=len(remaining_matches),
        remaining_matches=[_verification_match(match) for match in remaining_matches],
        possible_allowed_remaining_count=possible_allowed_remaining_count,
        warning=warning,
    )
