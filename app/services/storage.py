from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile


def save_resume_file(upload_file: UploadFile, file_bytes: bytes, storage_dir: str) -> str:
    target_dir = Path(storage_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    suffix = Path(upload_file.filename or "").suffix.lower()
    stored_name = f"{uuid4()}{suffix}"
    file_path = target_dir / stored_name
    file_path.write_bytes(file_bytes)
    return str(file_path)
