from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class PreviewRule(BaseModel):
    rule_id: Optional[str] = None
    label: str
    match_type: str = "keyword"
    pattern: str
    risk_level: str = "medium"
    redaction_method: str = "placeholder"

    @field_validator("pattern")
    @classmethod
    def pattern_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("pattern must not be empty")
        return stripped

    @field_validator("risk_level")
    @classmethod
    def risk_level_must_be_supported(cls, value: str) -> str:
        if value not in {"low", "medium", "high"}:
            raise ValueError("risk_level must be one of: low, medium, high")
        return value

    @field_validator("redaction_method")
    @classmethod
    def redaction_method_must_be_supported(cls, value: str) -> str:
        if value not in {"placeholder", "mask", "black_box", "alias"}:
            raise ValueError("redaction_method must be one of: placeholder, mask, black_box, alias")
        return value


class PreviewRequest(BaseModel):
    rules: List[PreviewRule] = Field(min_length=1)
    context_chars: int = Field(default=20, ge=0, le=100)
    case_sensitive: bool = False


class PreviewMatch(BaseModel):
    match_id: str
    rule_id: str
    label: str
    risk_level: str
    redaction_method: str
    location_type: str
    item_id: str
    index_path: str
    start: int
    end: int
    matched_text_preview: str
    context_before: str
    context_after: str
    confirmed: bool = True
    page_number: Optional[int] = None
    bbox: Optional[List[float]] = None
    bbox_source: Optional[str] = None
    line_bbox: Optional[List[float]] = None


class DocxPreviewResponse(BaseModel):
    task_id: str
    file_ext: str
    status: str
    match_count: int
    matches: List[PreviewMatch]
