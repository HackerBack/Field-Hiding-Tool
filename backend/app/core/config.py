import os
from pathlib import Path


DEFAULT_CORS_ALLOW_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]


def _parse_csv_env(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings:
    def __init__(self) -> None:
        backend_root = Path(__file__).resolve().parents[2]
        self.max_upload_size_bytes = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(50 * 1024 * 1024)))
        self.upload_dir = Path(os.getenv("UPLOAD_DIR", str(backend_root / "storage" / "uploads")))
        self.export_dir = Path(os.getenv("EXPORT_DIR", str(backend_root / "storage" / "exports")))
        self.task_metadata_path = Path(
            os.getenv("TASK_METADATA_PATH", str(backend_root / "storage" / "tasks" / "tasks.json"))
        )
        self.review_metadata_path = Path(
            os.getenv("REVIEW_METADATA_PATH", str(backend_root / "storage" / "reviews" / "reviews.json"))
        )
        self.cors_allow_origins = _parse_csv_env(
            os.getenv("CORS_ALLOW_ORIGINS", ",".join(DEFAULT_CORS_ALLOW_ORIGINS))
        )


settings = Settings()
