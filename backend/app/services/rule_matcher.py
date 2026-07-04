from typing import List, Tuple

from app.schemas.parse import ParsedTextItem
from app.schemas.preview import PreviewMatch, PreviewRule


def _find_all_occurrences(text: str, pattern: str, case_sensitive: bool) -> List[Tuple[int, int]]:
    if case_sensitive:
        haystack = text
        needle = pattern
    else:
        haystack = text.lower()
        needle = pattern.lower()

    positions: List[Tuple[int, int]] = []
    start = 0
    while True:
        found = haystack.find(needle, start)
        if found == -1:
            break

        end = found + len(pattern)
        positions.append((found, end))
        start = found + len(needle)

    return positions


def find_keyword_matches(
    items: List[ParsedTextItem],
    rules: List[PreviewRule],
    context_chars: int,
    case_sensitive: bool,
) -> List[PreviewMatch]:
    indexed_matches: List[Tuple[int, int, int, PreviewMatch]] = []

    for item_index, item in enumerate(items):
        if not item.text:
            continue

        for rule_index, rule in enumerate(rules):
            rule_id = rule.rule_id or f"rule-{rule_index + 1}"
            for start, end in _find_all_occurrences(item.text, rule.pattern, case_sensitive):
                indexed_matches.append(
                    (
                        item_index,
                        start,
                        rule_index,
                        PreviewMatch(
                            match_id="",
                            rule_id=rule_id,
                            label=rule.label,
                            risk_level=rule.risk_level,
                            redaction_method=rule.redaction_method,
                            location_type=item.location_type,
                            item_id=item.item_id,
                            index_path=item.index_path,
                            start=start,
                            end=end,
                            matched_text_preview=item.text[start:end],
                            context_before=item.text[max(0, start - context_chars) : start],
                            context_after=item.text[end : min(len(item.text), end + context_chars)],
                            confirmed=True,
                            page_number=item.page_number,
                            bbox=item.bbox,
                        ),
                    )
                )

    indexed_matches.sort(key=lambda match: (match[0], match[1], match[2]))
    matches: List[PreviewMatch] = []
    for match_index, (_item_index, _start, _rule_index, match) in enumerate(indexed_matches, start=1):
        match.match_id = f"m-{match_index:06d}"
        matches.append(match)

    return matches
