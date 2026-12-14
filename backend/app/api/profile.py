"""Master Resume Profile management endpoints (upload PDF/DOCX, read, edit & verify)."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.application_studio import MasterProfilePayload, MasterProfileResponse
from backend.app.services.profile_extractor import extract_master_profile_from_text
from backend.app.services.resume_parser import ResumeValidationError, validate_and_extract_resume

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/profile", tags=["Master Profile"])


def _assign_item_ids(payload_dict: dict[str, Any]) -> dict[str, Any]:
    for key in (
        "education",
        "technical_skills",
        "work_experience",
        "internships",
        "projects",
        "certifications",
        "achievements",
        "coding_profiles",
    ):
        items = payload_dict.get(key)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict) and not item.get("id"):
                    item["id"] = uuid.uuid4().hex[:12]
    return payload_dict


def _to_profile_response(doc: dict[str, Any], *, exists: bool = True) -> MasterProfileResponse:
    return MasterProfileResponse(
        id=str(doc.get("id", "")),
        user_id=str(doc.get("user_id", "")),
        exists=exists,
        full_name=str(doc.get("full_name", "")),
        email=str(doc.get("email", "")),
        mobile_number=str(doc.get("mobile_number", "")),
        location=str(doc.get("location", "")),
        linkedin_url=str(doc.get("linkedin_url", "")),
        github_url=str(doc.get("github_url", "")),
        portfolio_url=str(doc.get("portfolio_url", "")),
        professional_summary_base=str(doc.get("professional_summary_base", "")),
        availability=str(doc.get("availability", "")),
        candidate_level=doc.get("candidate_level", "fresher"),
        education=doc.get("education", []),
        technical_skills=doc.get("technical_skills", []),
        work_experience=doc.get("work_experience", []),
        internships=doc.get("internships", []),
        projects=doc.get("projects", []),
        certifications=doc.get("certifications", []),
        achievements=doc.get("achievements", []),
        coding_profiles=doc.get("coding_profiles", []),
        is_verified=bool(doc.get("is_verified", False)),
        source_filename=str(doc.get("source_filename", "")),
        raw_resume_text=str(doc.get("raw_resume_text", "")),
        verified_at=doc.get("verified_at"),
        created_at=str(doc.get("created_at", "")),
        updated_at=str(doc.get("updated_at", "")),
    )


@router.post("/upload", response_model=MasterProfileResponse, status_code=status.HTTP_201_CREATED)
async def upload_master_resume(
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MasterProfileResponse:
    """Upload original PDF or DOCX resume once and extract structured Master Profile."""
    settings = get_settings()
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    try:
        parsed = validate_and_extract_resume(
            filename=file.filename or "master_resume",
            content_type=file.content_type,
            content=raw_bytes,
            max_bytes=settings.max_upload_bytes,
        )
    except ResumeValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    extracted = extract_master_profile_from_text(
        parsed.extracted_text,
        fallback_name=str(current_user.get("full_name", "")),
        fallback_email=str(current_user.get("email", "")),
    )

    user_id = str(current_user["id"])
    existing = await db["master_profiles"].find_one({"user_id": user_id})
    now = datetime.now(timezone.utc).isoformat()
    profile_data = _assign_item_ids(extracted.model_dump())

    doc: dict[str, Any] = {
        "id": str(existing["id"]) if existing else uuid.uuid4().hex,
        "user_id": user_id,
        **profile_data,
        "is_verified": False,
        "source_filename": parsed.safe_filename,
        "raw_resume_text": parsed.extracted_text,
        "verified_at": None,
        "created_at": existing["created_at"] if existing else now,
        "updated_at": now,
    }

    await db["master_profiles"].update_one({"user_id": user_id}, {"$set": doc}, upsert=True)
    logger.info("Master profile parsed from upload for user_id=%s filename=%s", user_id, parsed.safe_filename)
    return _to_profile_response(doc, exists=True)


@router.get("", response_model=MasterProfileResponse)
async def get_master_profile(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MasterProfileResponse:
    """Return the user's structured Master Resume profile (or initialized blank template)."""
    user_id = str(current_user["id"])
    doc = await db["master_profiles"].find_one({"user_id": user_id})
    if not doc:
        now = datetime.now(timezone.utc).isoformat()
        empty = {
            "id": "",
            "user_id": user_id,
            "full_name": str(current_user.get("full_name", "")),
            "email": str(current_user.get("email", "")),
            "created_at": now,
            "updated_at": now,
        }
        return _to_profile_response(empty, exists=False)
    return _to_profile_response(doc, exists=True)


@router.put("", response_model=MasterProfileResponse)
async def update_master_profile(
    payload: MasterProfilePayload,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MasterProfileResponse:
    """Manually edit, add unlimited skills/projects, and verify the Master Resume."""
    user_id = str(current_user["id"])
    existing = await db["master_profiles"].find_one({"user_id": user_id})
    now = datetime.now(timezone.utc).isoformat()

    data = _assign_item_ids(payload.model_dump())
    verified_flag = bool(data.get("is_verified", True))
    doc: dict[str, Any] = {
        "id": str(existing["id"]) if existing else uuid.uuid4().hex,
        "user_id": user_id,
        **data,
        "is_verified": verified_flag,
        "source_filename": existing.get("source_filename", "manual_profile") if existing else "manual_profile",
        "raw_resume_text": existing.get("raw_resume_text", "") if existing else "",
        "verified_at": now if verified_flag else (existing.get("verified_at") if existing else None),
        "created_at": existing["created_at"] if existing else now,
        "updated_at": now,
    }

    await db["master_profiles"].update_one({"user_id": user_id}, {"$set": doc}, upsert=True)
    return _to_profile_response(doc, exists=True)
