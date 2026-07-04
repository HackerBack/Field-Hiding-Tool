from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.schemas.review import MockReviewResult, ReviewIssue, ReviewRequest, ReviewTaskMetadata, ReviewTaskResponse
from app.services.review_store import ReviewStoreError, get_review_metadata, save_review_metadata
from app.services.task_store import TaskStoreError, get_task_metadata


router = APIRouter(prefix="/api", tags=["reviews"])


def _public_review_response(review: ReviewTaskMetadata) -> ReviewTaskResponse:
    return ReviewTaskResponse(
        review_id=review.review_id,
        task_id=review.task_id,
        review_type=review.review_type,
        status=review.status,
        redacted_file_sha256=review.redacted_file_sha256,
        verification_passed=review.verification_passed,
        risk_accepted=review.risk_accepted,
        created_at=review.created_at,
        mock_result=review.mock_result,
    )


def _mock_result(verification_passed: bool, risk_accepted: bool) -> MockReviewResult:
    if verification_passed:
        return MockReviewResult(
            summary="Mock review task created. DeepSeek integration is not enabled yet.",
            issues=[],
        )

    if risk_accepted:
        return MockReviewResult(
            summary="Mock review task created with failed verification accepted by user.",
            issues=[
                ReviewIssue(
                    level="warning",
                    message="Redacted file verification failed before review.",
                )
            ],
        )

    return MockReviewResult(summary="Mock review task created.", issues=[])


@router.post("/files/{task_id}/review", response_model=ReviewTaskResponse)
def create_review_task(task_id: str, request: ReviewRequest) -> ReviewTaskResponse:
    try:
        task_metadata = get_task_metadata(settings.task_metadata_path, task_id)
    except TaskStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    if task_metadata is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File task not found.",
        )

    if not task_metadata.redacted_file:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A redacted file must be generated before review.",
        )

    if task_metadata.verification_checked is not True or task_metadata.verification_passed is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Redaction verification must be completed before review.",
        )

    verification_passed = bool(task_metadata.verification_passed)
    risk_accepted = False
    if not verification_passed:
        if not request.allow_failed_verification:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Redaction verification failed. Set allow_failed_verification=true to accept the risk.",
            )
        risk_accepted = True

    redacted_file_sha256 = task_metadata.redacted_file.get("sha256")
    if not redacted_file_sha256:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Redacted file metadata is missing sha256.",
        )

    redacted_file_ext = task_metadata.redacted_file.get("file_ext") or task_metadata.file_ext
    now = datetime.now().astimezone().isoformat()
    review_metadata = ReviewTaskMetadata(
        review_id=str(uuid4()),
        task_id=task_metadata.task_id,
        review_type=request.review_type,
        status="created",
        redacted_file_sha256=redacted_file_sha256,
        redacted_file_ext=redacted_file_ext,
        verification_passed=verification_passed,
        risk_accepted=risk_accepted,
        notes=request.notes,
        created_at=now,
        updated_at=now,
        mock_result=_mock_result(verification_passed=verification_passed, risk_accepted=risk_accepted),
    )

    try:
        save_review_metadata(settings.review_metadata_path, review_metadata)
    except ReviewStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    return _public_review_response(review_metadata)


@router.get("/reviews/{review_id}", response_model=ReviewTaskResponse)
def get_review_task(review_id: str) -> ReviewTaskResponse:
    try:
        review_metadata = get_review_metadata(settings.review_metadata_path, review_id)
    except ReviewStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    if review_metadata is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review task not found.",
        )

    return _public_review_response(review_metadata)
