from __future__ import annotations

from pathlib import Path

import fitz

from app.schemas.preview import PreviewMatch
from app.services.pdf_parser import EncryptedPdfError, InvalidPdfError


REDACTION_PADDING_POINTS = 1.5


def _clip_bbox_to_page(bbox: list[float], page_rect) -> fitz.Rect | None:
    if len(bbox) != 4:
        return None

    try:
        x0, y0, x1, y1 = [float(value) for value in bbox]
    except (TypeError, ValueError):
        return None

    x0 -= REDACTION_PADDING_POINTS
    y0 -= REDACTION_PADDING_POINTS
    x1 += REDACTION_PADDING_POINTS
    y1 += REDACTION_PADDING_POINTS

    clipped = fitz.Rect(
        max(page_rect.x0, x0),
        max(page_rect.y0, y0),
        min(page_rect.x1, x1),
        min(page_rect.y1, y1),
    )
    if clipped.x1 <= clipped.x0 or clipped.y1 <= clipped.y0:
        return None
    return clipped


def redact_pdf_file(
    source_path: Path,
    export_path: Path,
    matches_to_redact: list[PreviewMatch],
) -> tuple[int, int]:
    try:
        document = fitz.open(source_path)
    except Exception as exc:
        raise InvalidPdfError("PDF could not be opened or parsed.") from exc

    try:
        if document.needs_pass or document.is_encrypted:
            raise EncryptedPdfError("Encrypted PDF files are not supported yet.")

        redaction_count = 0
        fallback_redaction_count = 0
        pages_with_redactions: set[int] = set()

        for match in matches_to_redact:
            if match.page_number is None or match.bbox is None:
                continue

            page_index = match.page_number - 1
            if page_index < 0 or page_index >= len(document):
                continue

            page = document[page_index]
            rect = _clip_bbox_to_page(match.bbox, page.rect)
            if rect is None:
                continue

            page.add_redact_annot(rect, fill=(0, 0, 0))
            pages_with_redactions.add(page_index)
            redaction_count += 1
            if match.bbox_source == "line_fallback":
                fallback_redaction_count += 1

        for page_index in pages_with_redactions:
            document[page_index].apply_redactions()

        export_path.parent.mkdir(parents=True, exist_ok=True)
        document.save(str(export_path), garbage=4, deflate=True)
        return redaction_count, fallback_redaction_count
    finally:
        document.close()
