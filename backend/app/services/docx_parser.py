from pathlib import Path
from typing import List

from docx import Document

from app.schemas.parse import ParsedTextItem


def _trim_text(text: str) -> str:
    return text.strip()


def _append_item(
    items: List[ParsedTextItem],
    item_id: str,
    location_type: str,
    index_path: str,
    text: str,
) -> None:
    trimmed = _trim_text(text)
    if not trimmed:
        return

    items.append(
        ParsedTextItem(
            item_id=item_id,
            location_type=location_type,
            index_path=index_path,
            text=trimmed,
        )
    )


def extract_docx_text_items(file_path: Path) -> List[ParsedTextItem]:
    document = Document(str(file_path))
    items: List[ParsedTextItem] = []

    for paragraph_index, paragraph in enumerate(document.paragraphs):
        _append_item(
            items=items,
            item_id=f"p-{paragraph_index}",
            location_type="paragraph",
            index_path=f"paragraphs[{paragraph_index}]",
            text=paragraph.text,
        )

    for table_index, table in enumerate(document.tables):
        for row_index, row in enumerate(table.rows):
            for cell_index, cell in enumerate(row.cells):
                _append_item(
                    items=items,
                    item_id=f"t-{table_index}-{row_index}-{cell_index}",
                    location_type="table_cell",
                    index_path=f"tables[{table_index}].rows[{row_index}].cells[{cell_index}]",
                    text=cell.text,
                )

    for section_index, section in enumerate(document.sections):
        for paragraph_index, paragraph in enumerate(section.header.paragraphs):
            _append_item(
                items=items,
                item_id=f"h-{section_index}-p-{paragraph_index}",
                location_type="header",
                index_path=f"sections[{section_index}].header.paragraphs[{paragraph_index}]",
                text=paragraph.text,
            )

        for paragraph_index, paragraph in enumerate(section.footer.paragraphs):
            _append_item(
                items=items,
                item_id=f"f-{section_index}-p-{paragraph_index}",
                location_type="footer",
                index_path=f"sections[{section_index}].footer.paragraphs[{paragraph_index}]",
                text=paragraph.text,
            )

    return items
