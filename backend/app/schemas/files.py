from typing import Optional

from pydantic import BaseModel


class FileUploadResponse(BaseModel):
    task_id: str
    original_filename: str
    file_ext: str
    content_type: str
    size_bytes: int
    sha256: str
    status: str
    created_at: str


class FileTaskPublicResponse(FileUploadResponse):
    updated_at: str


class FileTaskSummaryResponse(FileTaskPublicResponse):
    parsed_item_count: Optional[int] = None
    preview_match_count: Optional[int] = None
    redaction_count: Optional[int] = None
    total_match_count: Optional[int] = None
    excluded_match_count: Optional[int] = None
    fallback_redaction_count: Optional[int] = None
    verification_checked: Optional[bool] = None
    verification_passed: Optional[bool] = None
    verification_remaining_match_count: Optional[int] = None


class FileTaskListResponse(BaseModel):
    items: list[FileTaskSummaryResponse]
    total: int


class FileTaskMetadata(FileTaskPublicResponse):
    stored_filename: str
    stored_path: str
    parsed_at: Optional[str] = None
    parsed_item_count: Optional[int] = None
    previewed_at: Optional[str] = None
    preview_match_count: Optional[int] = None
    redacted_at: Optional[str] = None
    redaction_count: Optional[int] = None
    total_match_count: Optional[int] = None
    excluded_match_count: Optional[int] = None
    fallback_redaction_count: Optional[int] = None
    verification_checked: Optional[bool] = None
    verification_passed: Optional[bool] = None
    verification_remaining_match_count: Optional[int] = None
    redacted_file: Optional[dict] = None
