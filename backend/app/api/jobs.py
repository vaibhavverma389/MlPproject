"""Job description CRUD endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.ml.engine import ml_engine
from backend.app.schemas.application_studio import (
    JobAnalyzeRequest,
    JobAnalyzeResponse,
    JobMetadataExtractRequest,
    JobMetadataExtractResponse,
)
from backend.app.schemas.schemas import JobCreateRequest, JobListResponse, JobResponse
from backend.app.services.jd_analyzer import extract_jd_metadata
from backend.app.services.studio_pipeline import run_jd_analysis_pipeline
from ml.inference.predictor import ModelNotAvailableError
from ml.inference.skill_extractor import partition_job_skills
from ml.preprocessing.text_cleaner import normalize_text

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _to_job_response(doc: dict[str, Any]) -> JobResponse:
    return JobResponse(
        id=str(doc["id"]),
        title=doc["title"],
        company=doc.get("company", ""),
        location=doc.get("location", "Remote / Hybrid"),
        employment_type=doc.get("employment_type", "Full-time"),
        description=doc["description"],
        required_skills=list(doc.get("required_skills", [])),
        optional_skills=list(doc.get("optional_skills", [])),
        created_at=doc["created_at"],
    )


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> JobResponse:
    clean_desc = normalize_text(payload.description, preserve_newlines=True)
    if len(clean_desc) < 25:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job description must contain at least 25 readable characters.",
        )
    req_skills, opt_skills, _ = partition_job_skills(clean_desc)
    now = datetime.now(timezone.utc).isoformat()
    doc: dict[str, Any] = {
        "id": uuid.uuid4().hex,
        "user_id": str(current_user["id"]),
        "title": payload.title.strip(),
        "company": payload.company.strip(),
        "location": payload.location.strip() or "Remote / Hybrid",
        "employment_type": payload.employment_type.strip() or "Full-time",
        "description": clean_desc,
        "required_skills": req_skills,
        "optional_skills": opt_skills,
        "created_at": now,
        "updated_at": now,
    }
    await db["jobs"].insert_one(doc)
    return _to_job_response(doc)


@router.get("", response_model=JobListResponse)
async def list_jobs(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> JobListResponse:
    cursor = db["jobs"].find({"user_id": str(current_user["id"])}).sort("created_at", -1)
    docs = await cursor.to_list(length=200)
    return JobListResponse(items=[_to_job_response(d) for d in docs], total=len(docs))


@router.post("/extract-metadata", response_model=JobMetadataExtractResponse)
async def api_extract_jd_metadata(
    payload: JobMetadataExtractRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> JobMetadataExtractResponse:
    """Auto-extract company, role, HR details, location, and employment type from pasted JD."""
    return extract_jd_metadata(normalize_text(payload.job_description, preserve_newlines=True))


@router.post("/analyze", response_model=JobAnalyzeResponse)
async def analyze_job_description(
    payload: JobAnalyzeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> JobAnalyzeResponse:
    """Analyze a job description with Gemini + Sentence-BERT against the verified Master Resume."""
    try:
        predictor = ml_engine.require_predictor()
    except ModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"ML inference model is unavailable: {exc}",
        ) from exc

    user_id = str(current_user["id"])
    profile = await db["master_profiles"].find_one({"user_id": user_id})
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Master Resume profile not found. Please upload or save your Master Resume first.",
        )

    settings = get_settings()
    doc, _ = await run_jd_analysis_pipeline(
        db=db,
        settings=settings,
        predictor=predictor,
        user_id=user_id,
        profile=profile,
        company_name=payload.company_name,
        job_role=payload.job_role,
        job_description=payload.job_description,
        hr_name=payload.hr_name,
        hr_email=payload.hr_email,
        job_location=payload.job_location,
        external_job_id=payload.external_job_id,
        job_application_url=payload.job_application_url,
        experience_required=payload.experience_required,
        employment_type=payload.employment_type,
        work_mode=payload.work_mode,
        additional_instructions=payload.additional_instructions,
        save_job=payload.save_job,
    )
    return JobAnalyzeResponse(**{k: v for k, v in doc.items() if k not in {"_id", "user_id", "_cached_ai_package"}})


@router.get("/analyses")
async def list_job_analyses(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    docs = (
        await db["job_analyses"]
        .find({"user_id": str(current_user["id"])})
        .sort("created_at", -1)
        .to_list(length=100)
    )
    items = [
        {k: v for k, v in d.items() if k not in {"_id", "user_id", "_cached_ai_package"}}
        for d in docs
    ]
    return {"items": items, "total": len(items)}


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> JobResponse:
    doc = await db["jobs"].find_one({"id": job_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job description not found.")
    return _to_job_response(doc)


@router.delete("/{job_id}", status_code=status.HTTP_200_OK)
async def delete_job(
    job_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    result = await db["jobs"].delete_one({"id": job_id, "user_id": str(current_user["id"])})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job description not found.")
    return {"status": "deleted", "id": job_id}
