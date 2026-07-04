import hashlib
from pathlib import Path
from uuid import uuid4


def sanitize_filename(filename: str) -> str:
    normalized = filename.replace("\\", "/")
    safe_name = Path(normalized).name.strip()
    return safe_name or "uploaded-file"


def save_uploaded_file(content: bytes, file_ext: str, upload_dir: Path) -> tuple[str, str, Path]:
    task_id = str(uuid4())
    sha256 = hashlib.sha256(content).hexdigest()
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_path = upload_dir / f"{task_id}{file_ext}"
    stored_path.write_bytes(content)
    return task_id, sha256, stored_path


def compute_file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
