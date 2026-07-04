from typing import List, Optional

from pydantic import BaseModel


class ParsedTextItem(BaseModel):
    item_id: str
    location_type: str
    index_path: str
    text: str
    page_number: Optional[int] = None
    bbox: Optional[List[float]] = None


class DocxParseResponse(BaseModel):
    task_id: str
    file_ext: str
    status: str
    items: List[ParsedTextItem]
    item_count: int
    parse_warning: Optional[str] = None
