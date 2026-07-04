from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class RedactRule(BaseModel):
    rule_id: Optional[str] = None
    label: str = ""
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


class RedactRequest(BaseModel):
    rules: List[RedactRule] = Field(min_length=1)
    case_sensitive: bool = False
    exclude_match_ids: List[str] = Field(default_factory=list)


class RedactedFileResponse(BaseModel):
    export_id: str
    filename: str
    file_ext: str
    size_bytes: int
    sha256: str
    created_at: str


class RedactionVerificationMatch(BaseModel):
    rule_id: str
    label: Optional[str] = None
    location_type: str
    item_id: str
    index_path: str
    page_number: Optional[int] = None
    context_before: str = ""
    matched_text_preview: str = ""
    context_after: str = ""


class RedactionVerificationResult(BaseModel):
    checked: bool
    passed: bool
    remaining_match_count: int
    remaining_matches: List[RedactionVerificationMatch] = Field(default_factory=list)
    possible_allowed_remaining_count: int = 0
    warning: Optional[str] = None


class DocxRedactResponse(BaseModel):
    task_id: str
    file_ext: str
    status: str
    redacted_file: RedactedFileResponse
    redaction_count: int
    total_match_count: int
    excluded_match_count: int
    skipped_unknown_match_ids: List[str]
    fallback_redaction_count: int = 0
    verification: Optional[RedactionVerificationResult] = None
