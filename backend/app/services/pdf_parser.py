from pathlib import Path
from typing import Optional

import fitz

from app.schemas.parse import ParsedTextItem
from app.schemas.preview import PreviewMatch


NO_EXTRACTABLE_TEXT_WARNING = "No extractable text found. OCR is not supported yet."


class PdfParserError(Exception):
    pass


class EncryptedPdfError(PdfParserError):
    pass


class InvalidPdfError(PdfParserError):
    pass


def _line_text(line: dict) -> str:
    return "".join(span.get("text", "") for span in line.get("spans", [])).strip()


def _bbox_values(raw_bbox) -> list[float]:
    return [float(value) for value in raw_bbox]


def _search_page_for(page, text: str):
    return page.search_for(text)


def _rect_to_bbox(rect) -> list[float]:
    return [float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)]


def _bbox_center(bbox: list[float]) -> tuple[float, float]:
    return ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)


def _vertical_overlap(a: list[float], b: list[float]) -> float:
    return max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _candidate_score(
    candidate_bbox: list[float],
    line_bbox: list[float],
    expected_center_x: float,
) -> tuple[int, float, float]:
    overlap = _vertical_overlap(candidate_bbox, line_bbox)
    candidate_center_x, candidate_center_y = _bbox_center(candidate_bbox)
    line_center_x, line_center_y = _bbox_center(line_bbox)
    intersects_line = 0 if overlap > 0 else 1
    expected_x_distance = abs(candidate_center_x - expected_center_x)
    center_distance = abs(candidate_center_x - line_center_x) + abs(candidate_center_y - line_center_y)
    return intersects_line, expected_x_distance, center_distance


def _expected_match_center_x(line_text: str, match: PreviewMatch, line_bbox: list[float]) -> float:
    if not line_text:
        return _bbox_center(line_bbox)[0]

    match_center_ratio = ((match.start + match.end) / 2) / len(line_text)
    return line_bbox[0] + (line_bbox[2] - line_bbox[0]) * match_center_ratio


def _fallback_to_line_bbox(match: PreviewMatch, line_bbox: list[float]) -> None:
    match.line_bbox = line_bbox
    match.bbox = line_bbox
    match.bbox_source = "line_fallback"


def enhance_pdf_match_bboxes(
    file_path: Path,
    matches: list[PreviewMatch],
    items: list[ParsedTextItem],
) -> None:
    item_text_by_id = {item.item_id: item.text for item in items}
    try:
        document = fitz.open(file_path)
    except Exception as exc:
        raise InvalidPdfError("PDF could not be opened or parsed.") from exc

    try:
        if document.needs_pass or document.is_encrypted:
            raise EncryptedPdfError("Encrypted PDF files are not supported yet.")

        for match in matches:
            line_bbox = match.bbox
            if match.page_number is None or line_bbox is None:
                continue

            match.line_bbox = line_bbox
            page_index = match.page_number - 1
            if page_index < 0 or page_index >= len(document):
                _fallback_to_line_bbox(match, line_bbox)
                continue

            try:
                rects = _search_page_for(document[page_index], match.matched_text_preview)
            except Exception:
                rects = []

            if not rects:
                _fallback_to_line_bbox(match, line_bbox)
                continue

            line_text = item_text_by_id.get(match.item_id, "")
            expected_center_x = _expected_match_center_x(line_text, match, line_bbox)
            candidate_bboxes = [_rect_to_bbox(rect) for rect in rects]
            best_bbox = min(
                candidate_bboxes,
                key=lambda candidate: _candidate_score(candidate, line_bbox, expected_center_x),
            )

            # PyMuPDF search_for can return multiple rectangles for complex or wrapped text.
            # This MVP selects the closest rectangle to the current text line and match offset;
            # later PDF black-box redaction may need to merge rectangles for cross-line terms.
            match.bbox = best_bbox
            match.bbox_source = "search_for"
    finally:
        document.close()


def extract_pdf_text_items(file_path: Path) -> tuple[list[ParsedTextItem], Optional[str]]:
    try:
        document = fitz.open(file_path)
    except Exception as exc:
        raise InvalidPdfError("PDF could not be opened or parsed.") from exc

    try:
        if document.needs_pass or document.is_encrypted:
            raise EncryptedPdfError("Encrypted PDF files are not supported yet.")

        items: list[ParsedTextItem] = []
        for page_index, page in enumerate(document):
            try:
                page_text = page.get_text("dict")
            except Exception as exc:
                raise InvalidPdfError("PDF could not be opened or parsed.") from exc

            for block_index, block in enumerate(page_text.get("blocks", [])):
                if block.get("type") != 0:
                    continue

                for line_index, line in enumerate(block.get("lines", [])):
                    text = _line_text(line)
                    if not text:
                        continue

                    # Current PDF preview uses the full text-line bbox. Later black-box
                    # redaction should refine this to keyword-level coordinates.
                    items.append(
                        ParsedTextItem(
                            item_id=f"pdf-p{page_index}-b{block_index}-l{line_index}",
                            location_type="pdf_text_line",
                            index_path=f"pages[{page_index}].blocks[{block_index}].lines[{line_index}]",
                            text=text,
                            page_number=page_index + 1,
                            bbox=_bbox_values(line.get("bbox", block.get("bbox", [0, 0, 0, 0]))),
                        )
                    )

        warning = NO_EXTRACTABLE_TEXT_WARNING if not items else None
        return items, warning
    finally:
        document.close()
