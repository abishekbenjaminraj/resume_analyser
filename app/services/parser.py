from io import BytesIO
from pathlib import Path

import pdfplumber
from docx import Document
from fastapi import HTTPException, UploadFile, status

try:
    import fitz
except ImportError:
    fitz = None


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


async def read_upload_file(upload_file: UploadFile, max_file_size_mb: int) -> tuple[bytes, str]:
    extension = Path(upload_file.filename or "").suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    file_bytes = await upload_file.read()
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    max_size_bytes = max_file_size_mb * 1024 * 1024
    if len(file_bytes) > max_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum allowed size is {max_file_size_mb} MB",
        )

    return file_bytes, extension


async def extract_text_from_upload(upload_file: UploadFile, max_file_size_mb: int) -> str:
    file_bytes, extension = await read_upload_file(upload_file, max_file_size_mb)
    return extract_text_from_bytes(file_bytes, extension)


def extract_text_from_bytes(file_bytes: bytes, extension: str) -> str:
    if extension == ".pdf":
        return _extract_pdf_text(file_bytes)
    if extension == ".docx":
        return _extract_docx_text(file_bytes)
    return file_bytes.decode("utf-8", errors="ignore")


def _extract_pdf_text(file_bytes: bytes) -> str:
    text_parts: list[str] = []

    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            extracted = page.extract_text() or ""
            if extracted.strip():
                text_parts.append(extracted)

    if not "\n".join(text_parts).strip() and fitz is not None:
        with fitz.open(stream=file_bytes, filetype="pdf") as pdf_document:
            for page in pdf_document:
                text_parts.append(page.get_text())

    extracted_text = "\n".join(part for part in text_parts if part.strip()).strip()
    if not extracted_text:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unable to extract text from PDF")
    return extracted_text


def _extract_docx_text(file_bytes: bytes) -> str:
    document = Document(BytesIO(file_bytes))
    extracted_text = "\n".join(paragraph.text for paragraph in document.paragraphs).strip()
    if not extracted_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to extract text from DOCX",
        )
    return extracted_text
