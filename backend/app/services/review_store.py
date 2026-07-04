import json
import threading
from json import JSONDecodeError
from pathlib import Path
from typing import Any, Optional

from app.schemas.review import ReviewTaskMetadata


_review_store_lock = threading.Lock()


class ReviewStoreError(RuntimeError):
    pass


def _load_index(metadata_path: Path) -> dict[str, Any]:
    if not metadata_path.exists():
        return {}

    try:
        with metadata_path.open("r", encoding="utf-8") as metadata_file:
            data = json.load(metadata_file)
    except JSONDecodeError as exc:
        raise ReviewStoreError(f"Review metadata file is not valid JSON: {metadata_path}") from exc
    except OSError as exc:
        raise ReviewStoreError(f"Could not read review metadata file: {metadata_path}") from exc

    if not isinstance(data, dict):
        raise ReviewStoreError(f"Review metadata file must contain a JSON object: {metadata_path}")

    return data


def _write_index(metadata_path: Path, data: dict[str, Any]) -> None:
    try:
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        with metadata_path.open("w", encoding="utf-8") as metadata_file:
            json.dump(data, metadata_file, ensure_ascii=False, indent=2)
    except OSError as exc:
        raise ReviewStoreError(f"Could not write review metadata file: {metadata_path}") from exc


def save_review_metadata(metadata_path: Path, review_metadata: ReviewTaskMetadata) -> None:
    # This process-local lock mirrors task_store and is intended for local development/low concurrency.
    # A production review workflow should use a database or cross-process file lock.
    with _review_store_lock:
        data = _load_index(metadata_path)
        data[review_metadata.review_id] = review_metadata.model_dump()
        _write_index(metadata_path, data)


def get_review_metadata(metadata_path: Path, review_id: str) -> Optional[ReviewTaskMetadata]:
    with _review_store_lock:
        data = _load_index(metadata_path)

    raw_review = data.get(review_id)
    if raw_review is None:
        return None

    return ReviewTaskMetadata.model_validate(raw_review)
