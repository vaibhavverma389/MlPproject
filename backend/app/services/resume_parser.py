"""Secure PDF and DOCX resume validation and text extraction."""

from __future__ import annotations

import hashlib
import io
import os
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from docx import Document

from ml.preprocessing.text_cleaner import normalize_text

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_PDF_MIMES = {"application/pdf", "application/x-pdf", "application/octet-stream", ""}
ALLOWED_DOCX_MIMES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/zip",
    "application/octet-stream",
    "",
}


class ResumeValidationError(ValueError):
    """Raised when an uploaded file fails format, size, magic-byte, or parsing checks."""


@dataclass
class ParsedResumeResult:
    safe_filename: str
    content_type: str
    file_size_bytes: int
    sha256_hash: str
    extracted_text: str
    word_count: int


def sanitize_filename(filename: str) -> str:
    base = os.path.basename((filename or "").strip())
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:160] or "resume"


def _extract_pdf_text(content: bytes) -> str:
    if not content.startswith(b"%PDF-"):
        raise ResumeValidationError("Invalid PDF signature: file header does not start with %PDF-.")
    try:
        with pymupdf.open(stream=content, filetype="pdf") as doc:
            if doc.is_encrypted:
                raise ResumeValidationError("Password-protected or encrypted PDFs are not supported.")
            if doc.page_count == 0:
                raise ResumeValidationError("PDF contains zero pages.")
            pages_text = [page.get_text("text") for page in doc]
    except ResumeValidationError:
        raise
    except Exception as exc:
        raise ResumeValidationError(f"Malformed or unreadable PDF document: {exc}") from exc

    return "\n".join(pages_text)


def _extract_docx_text(content: bytes) -> str:
    if not content.startswith(b"PK\x03\x04"):
        raise ResumeValidationError("Invalid DOCX signature: file is not a valid OpenXML ZIP archive.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise ResumeValidationError("Invalid DOCX structure: missing word/document.xml.")
        doc = Document(io.BytesIO(content))
        parts: list[str] = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_vals = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
                if row_vals:
                    parts.append(" | ".join(row_vals))
    except ResumeValidationError:
        raise
    except Exception as exc:
        raise ResumeValidationError(f"Malformed or unreadable DOCX document: {exc}") from exc

    return "\n".join(parts)


def validate_and_extract_resume(
    *,
    filename: str,
    content_type: str | None,
    content: bytes,
    max_bytes: int,
) -> ParsedResumeResult:
    """Validate size, extension, MIME, and magic bytes, then safely extract normalized text."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeValidationError(
            f"Unsupported file format '{ext or 'unknown'}'. Only PDF (.pdf) and DOCX (.docx) files are accepted."
        )

    if not content:
        raise ResumeValidationError("Uploaded file is empty (0 bytes).")

    if len(content) > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 2)
        raise ResumeValidationError(
            f"Uploaded file exceeds maximum allowed size of {max_mb} MB."
        )

    mime = (content_type or "").split(";")[0].strip().lower()
    if ext == ".pdf":
        if mime not in ALLOWED_PDF_MIMES:
            raise ResumeValidationError(f"Invalid MIME type '{mime}' for PDF upload.")
        raw_text = _extract_pdf_text(content)
        normalized_mime = "application/pdf"
    else:
        if mime not in ALLOWED_DOCX_MIMES:
            raise ResumeValidationError(f"Invalid MIME type '{mime}' for DOCX upload.")
        raw_text = _extract_docx_text(content)
        normalized_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    cleaned_text = normalize_text(raw_text, preserve_newlines=True)
    if len(cleaned_text) < 20:
        raise ResumeValidationError(
            "No meaningful readable text could be extracted from this resume (scanned image-only PDFs are not supported)."
        )

    word_count = len(cleaned_text.split())
    sha = hashlib.sha256(content).hexdigest()
    return ParsedResumeResult(
        safe_filename=safe_name,
        content_type=normalized_mime,
        file_size_bytes=len(content),
        sha256_hash=sha,
        extracted_text=cleaned_text,
        word_count=word_count,
    )
