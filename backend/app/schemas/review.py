from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    review_type: Literal["deepseek_mock"] = "deepseek_mock"
    allow_failed_verification: bool = False
    notes: Optional[str] = Field(default=None, max_length=500)


class ReviewIssue(BaseModel):
    level: str
    message: str


class MockReviewResult(BaseModel):
    summary: str
    issues: List[ReviewIssue] = Field(default_factory=list)


class ReviewTaskMetadata(BaseModel):
    review_id: str
    task_id: str
    review_type: str
    status: str
    redacted_file_sha256: str
    redacted_file_ext: str
    verification_passed: bool
    risk_accepted: bool
    notes: Optional[str] = None
    created_at: str
    updated_at: str
    mock_result: MockReviewResult


class ReviewTaskResponse(BaseModel):
    review_id: str
    task_id: str
    review_type: str
    status: str
    redacted_file_sha256: str
    verification_passed: bool
    risk_accepted: bool
    created_at: str
    mock_result: MockReviewResult
