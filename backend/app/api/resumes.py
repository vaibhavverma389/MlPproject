"""Resume upload, listing, and secure deletion endpoints."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.schemas import ResumeItemResponse, ResumeListResponse
from backend.app.services.resume_parser import ResumeValidationError, validate_and_extract_resume
from ml.inference.skill_extractor import extract_skills

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/resumes", tags=["Resumes"])


def _to_resume_response(doc: dict[str, Any]) -> ResumeItemResponse:
    text = str(doc.get("extracted_text", ""))
    preview = (text[:280] + "...") if len(text) > 280 else text
    return ResumeItemResponse(
        id=str(doc["id"]),
        filename=doc["filename"],
        content_type=doc["content_type"],
        file_size_bytes=int(doc["file_size_bytes"]),
        word_count=int(doc["word_count"]),
        extracted_skills=list(doc.get("extracted_skills", [])),
        text_preview=preview,
        extracted_text=text,
        retention_policy=doc.get("retention_policy", "text_only"),
        created_at=doc["created_at"],
    )


@router.post("/upload", response_model=ResumeItemResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ResumeItemResponse:
    settings = get_settings()
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    try:
        parsed = validate_and_extract_resume(
            filename=file.filename or "resume",
            content_type=file.content_type,
            content=raw_bytes,
            max_bytes=settings.max_upload_bytes,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    resume_id = uuid.uuid4().hex
    stored_path: str | None = None
    retention = "text_only"
    if settings.retain_uploaded_files:
        storage_dir = Path(settings.upload_storage_dir) / str(current_user["id"])
        storage_dir.mkdir(parents=True, exist_ok=True)
        dest = storage_dir / f"{resume_id}_{parsed.safe_filename}"
        dest.write_bytes(raw_bytes)
        stored_path = str(dest)
        retention = "retained_encrypted_fs_or_local"

    skills = [ev.skill for ev in extract_skills(parsed.extracted_text)]
    now = datetime.now(timezone.utc).isoformat()
    doc: dict[str, Any] = {
        "id": resume_id,
        "user_id": str(current_user["id"]),
        "filename": parsed.safe_filename,
        "content_type": parsed.content_type,
        "file_size_bytes": parsed.file_size_bytes,
        "sha256_hash": parsed.sha256_hash,
        "word_count": parsed.word_count,
        "extracted_text": parsed.extracted_text,
        "extracted_skills": skills,
        "stored_file_path": stored_path,
        "retention_policy": retention,
        "created_at": now,
    }
    await db["resumes"].insert_one(doc)
    logger.info("Resume uploaded id=%s user_id=%s bytes=%d", resume_id, current_user["id"], parsed.file_size_bytes)
    return _to_resume_response(doc)


@router.get("", response_model=ResumeListResponse)
async def list_resumes(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ResumeListResponse:
    cursor = db["resumes"].find({"user_id": str(current_user["id"])}).sort("created_at", -1)
    docs = await cursor.to_list(length=200)
    return ResumeListResponse(
        items=[_to_resume_response(d) for d in docs],
        total=len(docs),
    )


@router.delete("/{resume_id}", status_code=status.HTTP_200_OK)
async def delete_resume(
    resume_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    doc = await db["resumes"].find_one({"id": resume_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")

    stored_path = doc.get("stored_file_path")
    if stored_path:
        try:
            Path(stored_path).unlink(missing_ok=True)
        except Exception:
            logger.warning("Failed to remove stored file for resume_id=%s", resume_id)

    await db["resumes"].delete_one({"id": resume_id, "user_id": str(current_user["id"])})
    return {"status": "deleted", "id": resume_id}
