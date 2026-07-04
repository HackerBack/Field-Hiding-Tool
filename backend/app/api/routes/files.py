from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.schemas.parse import DocxParseResponse
from app.schemas.files import FileTaskListResponse, FileTaskMetadata, FileTaskPublicResponse, FileTaskSummaryResponse, FileUploadResponse
from app.schemas.preview import DocxPreviewResponse, PreviewRequest
from app.schemas.redact import DocxRedactResponse, RedactedFileResponse, RedactRequest
from app.services.file_storage import compute_file_sha256, sanitize_filename, save_uploaded_file
from app.services.docx_parser import extract_docx_text_items
from app.services.docx_redactor import redact_docx_file
from app.services.pdf_parser import EncryptedPdfError, InvalidPdfError, enhance_pdf_match_bboxes, extract_pdf_text_items
from app.services.pdf_redactor import redact_pdf_file
from app.services.redaction_verifier import verify_redacted_file
from app.services.rule_matcher import find_keyword_matches
from app.services.task_store import TaskStoreError, get_task_metadata, list_task_metadata, save_task_metadata, update_task_metadata
from uuid import uuid4

router = APIRouter(prefix="/api", tags=["files"])
DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MEDIA_TYPE = "application/pdf"

ALLOWED_CONTENT_TYPES = {
    ".docx": {
        DOCX_MEDIA_TYPE,
        "application/zip",
    },
    ".pdf": {
        "application/pdf",
    },
}


def _redacted_download_filename(original_filename: str, file_ext: str) -> str:
    safe_original = sanitize_filename(original_filename)
    stem = Path(safe_original).stem.strip() or "redacted"
    return f"{stem}_redacted{file_ext}"


def _to_task_summary(task_metadata: FileTaskMetadata) -> FileTaskSummaryResponse:
    return FileTaskSummaryResponse(
        task_id=task_metadata.task_id,
        original_filename=task_metadata.original_filename,
        file_ext=task_metadata.file_ext,
        content_type=task_metadata.content_type,
        size_bytes=task_metadata.size_bytes,
        sha256=task_metadata.sha256,
        status=task_metadata.status,
        created_at=task_metadata.created_at,
        updated_at=task_metadata.updated_at,
        parsed_item_count=task_metadata.parsed_item_count,
        preview_match_count=task_metadata.preview_match_count,
        redaction_count=task_metadata.redaction_count,
        total_match_count=task_metadata.total_match_count,
        excluded_match_count=task_metadata.excluded_match_count,
        fallback_redaction_count=task_metadata.fallback_redaction_count,
        verification_checked=task_metadata.verification_checked,
        verification_passed=task_metadata.verification_passed,
        verification_remaining_match_count=task_metadata.verification_remaining_match_count,
    )


@router.post("/files", response_model=FileUploadResponse)
async def upload_file(file: UploadFile) -> FileUploadResponse:
    original_filename = sanitize_filename(file.filename or "")
    file_ext = Path(original_filename).suffix.lower()

    if file_ext not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only .docx and .pdf files are allowed.",
        )

    content_type = file.content_type or ""
    if content_type not in ALLOWED_CONTENT_TYPES[file_ext]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported content type for {file_ext}: {content_type or 'unknown'}.",
        )

    content = await file.read()
    size_bytes = len(content)

    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if size_bytes > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file exceeds the maximum allowed size of {settings.max_upload_size_bytes} bytes.",
        )

    task_id, sha256, _stored_path = save_uploaded_file(
        content=content,
        file_ext=file_ext,
        upload_dir=settings.upload_dir,
    )
    stored_filename = _stored_path.name
    created_at = datetime.now().astimezone().isoformat()
    task_metadata = FileTaskMetadata(
        task_id=task_id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        stored_path=str(_stored_path),
        file_ext=file_ext,
        content_type=content_type,
        size_bytes=size_bytes,
        sha256=sha256,
        status="uploaded",
        created_at=created_at,
        updated_at=created_at,
    )

    try:
        save_task_metadata(settings.task_metadata_path, task_metadata)
    except TaskStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    return FileUploadResponse(
        task_id=task_id,
        original_filename=original_filename,
        file_ext=file_ext,
        content_type=content_type,
        size_bytes=size_bytes,
        sha256=sha256,
        status="uploaded",
        created_at=created_at,
    )


@router.get("/files", response_model=FileTaskListResponse)
def list_file_tasks() -> FileTaskListResponse:
    try:
        task_metadata_items = list_task_metadata(settings.task_metadata_path)
    except TaskStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    items = [_to_task_summary(task_metadata) for task_metadata in task_metadata_items]
    return FileTaskListResponse(items=items, total=len(items))


@router.get("/files/{task_id}", response_model=FileTaskSummaryResponse)
def get_file_task(task_id: str) -> FileTaskSummaryResponse:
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

    return _to_task_summary(task_metadata)


@router.post("/files/{task_id}/parse", response_model=DocxParseResponse)
def parse_file_task(task_id: str) -> DocxParseResponse:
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

    if task_metadata.file_ext not in {".docx", ".pdf"}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Parsing is only supported for .docx and .pdf files.",
        )

    stored_path = Path(task_metadata.stored_path)
    if not stored_path.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored upload file is missing.",
        )

    parse_warning = None
    if task_metadata.file_ext == ".docx":
        items = extract_docx_text_items(stored_path)
    else:
        try:
            items, parse_warning = extract_pdf_text_items(stored_path)
        except EncryptedPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except InvalidPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    parsed_at = datetime.now().astimezone().isoformat()

    try:
        update_task_metadata(
            settings.task_metadata_path,
            task_id,
            {
                "status": "parsed",
                "updated_at": parsed_at,
                "parsed_at": parsed_at,
                "parsed_item_count": len(items),
            },
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File task not found.",
        ) from exc
    except TaskStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    return DocxParseResponse(
        task_id=task_id,
        file_ext=task_metadata.file_ext,
        status="parsed",
        items=items,
        item_count=len(items),
        parse_warning=parse_warning,
    )


@router.post("/files/{task_id}/preview", response_model=DocxPreviewResponse)
def preview_file_task(task_id: str, request: PreviewRequest) -> DocxPreviewResponse:
    unsupported_rules = [rule for rule in request.rules if rule.match_type != "keyword"]
    if unsupported_rules:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only keyword match_type is supported.",
        )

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

    if task_metadata.file_ext not in {".docx", ".pdf"}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Preview is only supported for .docx and .pdf files.",
        )

    stored_path = Path(task_metadata.stored_path)
    if not stored_path.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored upload file is missing.",
        )

    if task_metadata.file_ext == ".docx":
        items = extract_docx_text_items(stored_path)
    else:
        try:
            items, _parse_warning = extract_pdf_text_items(stored_path)
        except EncryptedPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except InvalidPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    matches = find_keyword_matches(
        items=items,
        rules=request.rules,
        context_chars=request.context_chars,
        case_sensitive=request.case_sensitive,
    )
    if task_metadata.file_ext == ".pdf":
        try:
            enhance_pdf_match_bboxes(stored_path, matches, items)
        except EncryptedPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except InvalidPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    previewed_at = datetime.now().astimezone().isoformat()

    try:
        update_task_metadata(
            settings.task_metadata_path,
            task_id,
            {
                "status": "previewed",
                "updated_at": previewed_at,
                "previewed_at": previewed_at,
                "preview_match_count": len(matches),
            },
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File task not found.",
        ) from exc
    except TaskStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    return DocxPreviewResponse(
        task_id=task_id,
        file_ext=task_metadata.file_ext,
        status="previewed",
        match_count=len(matches),
        matches=matches,
    )


@router.post("/files/{task_id}/redact", response_model=DocxRedactResponse)
def redact_file_task(task_id: str, request: RedactRequest) -> DocxRedactResponse:
    unsupported_match_types = [rule for rule in request.rules if rule.match_type != "keyword"]
    if unsupported_match_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only keyword match_type is supported.",
        )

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

    if task_metadata.file_ext not in {".docx", ".pdf"}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Redaction is only supported for .docx and .pdf files.",
        )

    if task_metadata.file_ext == ".docx":
        unsupported_methods = [rule for rule in request.rules if rule.redaction_method not in {"placeholder", "mask"}]
        if unsupported_methods:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only placeholder and mask redaction_method are supported.",
            )
    else:
        unsupported_methods = [rule for rule in request.rules if rule.redaction_method != "black_box"]
        if unsupported_methods:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PDF redaction currently only supports black_box redaction_method.",
            )

    stored_path = Path(task_metadata.stored_path)
    if not stored_path.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored upload file is missing.",
        )

    export_id = str(uuid4())
    export_file_ext = task_metadata.file_ext
    export_filename = f"{export_id}_redacted{export_file_ext}"
    export_path = settings.export_dir / export_filename
    fallback_redaction_count = 0

    if task_metadata.file_ext == ".docx":
        items = extract_docx_text_items(stored_path)
    else:
        try:
            items, _parse_warning = extract_pdf_text_items(stored_path)
        except EncryptedPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except InvalidPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    matches = find_keyword_matches(
        items=items,
        rules=request.rules,
        context_chars=0,
        case_sensitive=request.case_sensitive,
    )
    requested_excluded_match_ids = list(dict.fromkeys(request.exclude_match_ids))
    known_match_ids = {match.match_id for match in matches}
    excluded_match_ids = {match_id for match_id in requested_excluded_match_ids if match_id in known_match_ids}
    skipped_unknown_match_ids = [
        match_id for match_id in requested_excluded_match_ids if match_id not in known_match_ids
    ]
    matches_to_redact = [match for match in matches if match.match_id not in excluded_match_ids]

    if task_metadata.file_ext == ".docx":
        redaction_count = redact_docx_file(
            source_path=stored_path,
            export_path=export_path,
            rules=request.rules,
            case_sensitive=request.case_sensitive,
            matches_to_redact=matches_to_redact,
        )
    else:
        try:
            enhance_pdf_match_bboxes(stored_path, matches, items)
            matches_to_redact = [match for match in matches if match.match_id not in excluded_match_ids]
            redaction_count, fallback_redaction_count = redact_pdf_file(
                source_path=stored_path,
                export_path=export_path,
                matches_to_redact=matches_to_redact,
            )
        except EncryptedPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except InvalidPdfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    redacted_at = datetime.now().astimezone().isoformat()
    redacted_file = {
        "export_id": export_id,
        "stored_filename": export_filename,
        "stored_path": str(export_path),
        "file_ext": export_file_ext,
        "size_bytes": export_path.stat().st_size,
        "sha256": compute_file_sha256(export_path),
        "created_at": redacted_at,
    }
    try:
        verification = verify_redacted_file(
            export_path=export_path,
            file_ext=task_metadata.file_ext,
            rules=request.rules,
            case_sensitive=request.case_sensitive,
            original_matches=matches,
            excluded_match_ids=excluded_match_ids,
        )
    except EncryptedPdfError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except InvalidPdfError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    try:
        update_task_metadata(
            settings.task_metadata_path,
            task_id,
            {
                "status": "redacted",
                "updated_at": redacted_at,
                "redacted_at": redacted_at,
                "redaction_count": redaction_count,
                "total_match_count": len(matches),
                "excluded_match_count": len(excluded_match_ids),
                "fallback_redaction_count": fallback_redaction_count,
                "redacted_file": redacted_file,
                "verification_checked": verification.checked,
                "verification_passed": verification.passed,
                "verification_remaining_match_count": verification.remaining_match_count,
            },
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File task not found.",
        ) from exc
    except TaskStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    return DocxRedactResponse(
        task_id=task_id,
        file_ext=task_metadata.file_ext,
        status="redacted",
        redacted_file=RedactedFileResponse(
            export_id=redacted_file["export_id"],
            filename=redacted_file["stored_filename"],
            file_ext=redacted_file["file_ext"],
            size_bytes=redacted_file["size_bytes"],
            sha256=redacted_file["sha256"],
            created_at=redacted_file["created_at"],
        ),
        redaction_count=redaction_count,
        total_match_count=len(matches),
        excluded_match_count=len(excluded_match_ids),
        skipped_unknown_match_ids=skipped_unknown_match_ids,
        fallback_redaction_count=fallback_redaction_count,
        verification=verification,
    )


@router.get("/files/{task_id}/redacted/download")
def download_redacted_file(task_id: str) -> FileResponse:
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

    redacted_file = task_metadata.redacted_file
    if not redacted_file:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Redacted file is not available for this task.",
        )

    redacted_file_ext = redacted_file.get("file_ext")
    if redacted_file_ext not in {".docx", ".pdf"}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only redacted DOCX and PDF files can be downloaded.",
        )

    stored_path = redacted_file.get("stored_path")
    if not stored_path:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Redacted file metadata is missing stored_path.",
        )

    redacted_path = Path(stored_path)
    if redacted_path.suffix.lower() != redacted_file_ext:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only redacted DOCX and PDF files can be downloaded.",
        )

    if not redacted_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Redacted file is missing.",
        )

    media_type = DOCX_MEDIA_TYPE if redacted_file_ext == ".docx" else PDF_MEDIA_TYPE
    return FileResponse(
        path=redacted_path,
        media_type=media_type,
        filename=_redacted_download_filename(task_metadata.original_filename, redacted_file_ext),
    )
