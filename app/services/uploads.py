"""Bounded CV extraction shared by API and UI. Never uses the supplied filename as a path."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from app.services.resume_parser import extract_text_from_file

MAX_CV_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 100_000
MIME_TYPES = {
    ".pdf": {"application/pdf"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    ".txt": {"text/plain"},
    ".md": {"text/plain", "text/markdown"},
}


class UploadError(ValueError):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def extract_cv(data: bytes, filename: str, content_type: str | None = None) -> str:
    if len(data) > MAX_CV_BYTES:
        raise UploadError("CV exceeds the 5 MiB limit.", 413)
    suffix = Path(filename).suffix.lower()
    if suffix not in MIME_TYPES:
        raise UploadError("Use PDF, DOCX, TXT or MD.", 415)
    mime = (content_type or "").split(";")[0].lower()
    if mime and mime not in MIME_TYPES[suffix] | {"application/octet-stream"}:
        raise UploadError("CV content type does not match its extension.", 415)
    if not data:
        raise UploadError("CV is empty.")
    try:
        if suffix == ".pdf" and not data.startswith(b"%PDF-"):
            raise UploadError("Invalid PDF.")
        if suffix == ".docx":
            with ZipFile(BytesIO(data)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise UploadError("Invalid DOCX.")
                if sum(i.file_size for i in archive.infolist()) > 20 * 1024 * 1024:
                    raise UploadError("DOCX expanded content exceeds 20 MiB.", 413)
        if suffix in {".txt", ".md"}:
            text = data.decode("utf-8-sig")
            if "\x00" in text:
                raise UploadError("Invalid text CV.")
        else:
            # Closed before extraction for Windows; directory is private and removed on every exit.
            with TemporaryDirectory(prefix="jobcopilot-cv-") as temp_dir:
                path = Path(temp_dir) / ("cv" + suffix)
                path.write_bytes(data)
                text = extract_text_from_file(path)
    except UploadError:
        raise
    except Exception:
        # Parser messages may contain paths or document text. Never expose or log them.
        raise UploadError("CV could not be read. Use an unencrypted PDF, DOCX or UTF-8 text.") from None
    if not text.strip():
        raise UploadError("CV contains no extractable text. Scanned PDFs require OCR outside this app.")
    if len(text) > MAX_TEXT_CHARS:
        raise UploadError("Extracted CV exceeds 100,000 characters.", 413)
    return text
