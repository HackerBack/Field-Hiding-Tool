import json
import threading
from json import JSONDecodeError
from pathlib import Path
from typing import Any, Optional

from app.schemas.files import FileTaskMetadata

_task_store_lock = threading.Lock()


class TaskStoreError(RuntimeError):
    pass


def _load_index(metadata_path: Path) -> dict[str, Any]:
    if not metadata_path.exists():
        return {}

    try:
        with metadata_path.open("r", encoding="utf-8") as metadata_file:
            data = json.load(metadata_file)
    except JSONDecodeError as exc:
        raise TaskStoreError(f"Task metadata file is not valid JSON: {metadata_path}") from exc
    except OSError as exc:
        raise TaskStoreError(f"Could not read task metadata file: {metadata_path}") from exc

    if not isinstance(data, dict):
        raise TaskStoreError(f"Task metadata file must contain a JSON object: {metadata_path}")

    return data


def _write_index(metadata_path: Path, data: dict[str, Any]) -> None:
    try:
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        with metadata_path.open("w", encoding="utf-8") as metadata_file:
            json.dump(data, metadata_file, ensure_ascii=False, indent=2)
    except OSError as exc:
        raise TaskStoreError(f"Could not write task metadata file: {metadata_path}") from exc


def save_task_metadata(metadata_path: Path, task_metadata: FileTaskMetadata) -> None:
    # This simple process-local lock is suitable for local development and low-concurrency deployments.
    # A production deployment should move this index to a database or a cross-process file lock.
    with _task_store_lock:
        data = _load_index(metadata_path)
        data[task_metadata.task_id] = task_metadata.model_dump()
        _write_index(metadata_path, data)


def get_task_metadata(metadata_path: Path, task_id: str) -> Optional[FileTaskMetadata]:
    with _task_store_lock:
        data = _load_index(metadata_path)

    raw_task = data.get(task_id)
    if raw_task is None:
        return None

    return FileTaskMetadata.model_validate(raw_task)


def list_task_metadata(metadata_path: Path) -> list[FileTaskMetadata]:
    with _task_store_lock:
        data = _load_index(metadata_path)

    tasks = [FileTaskMetadata.model_validate(raw_task) for raw_task in data.values()]
    return sorted(tasks, key=lambda task: task.updated_at, reverse=True)


def update_task_metadata(metadata_path: Path, task_id: str, updates: dict[str, Any]) -> FileTaskMetadata:
    with _task_store_lock:
        data = _load_index(metadata_path)
        raw_task = data.get(task_id)
        if raw_task is None:
            raise KeyError(task_id)

        updated_task = {**raw_task, **updates}
        task_metadata = FileTaskMetadata.model_validate(updated_task)
        data[task_id] = task_metadata.model_dump()
        _write_index(metadata_path, data)

    return task_metadata
