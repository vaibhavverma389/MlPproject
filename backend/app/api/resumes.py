"""Resume upload, listing, and secure deletion endpoints."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.ml.engine import ml_engine
from backend.app.schemas.application_studio import (
    RegenerateSectionRequest,
    ResumeComparisonMetrics,
    TailoredResumeContent,
    TailoredResumeGenerateRequest,
    TailoredResumeListResponse,
    TailoredResumeResponse,
    TailoredResumeUpdateRequest,
)
from backend.app.schemas.schemas import ResumeItemResponse, ResumeListResponse
from backend.app.services.ai_service import ai_service
from backend.app.services.resume_generator import generate_ats_resume_docx, generate_ats_resume_pdf
from backend.app.services.resume_parser import ResumeValidationError, validate_and_extract_resume
from backend.app.services.studio_pipeline import (
    run_jd_analysis_pipeline,
    run_tailored_resume_pipeline,
    to_tailored_resume_response,
)
from backend.app.services.truthfulness import (
    build_verified_tailored_resume,
    compute_before_after_comparison,
)
from ml.inference.predictor import ModelNotAvailableError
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


@router.post("/generate", response_model=TailoredResumeResponse, status_code=status.HTTP_201_CREATED)
async def generate_tailored_resume(
    payload: TailoredResumeGenerateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TailoredResumeResponse:
    """Generate a company-specific ATS-tailored resume without overwriting the Master Resume."""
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
            detail="Master Resume profile not found. Upload or save your Master Resume first.",
        )

    settings = get_settings()
    job_analysis_doc: dict[str, Any] | None = None
    if payload.job_analysis_id:
        job_analysis_doc = await db["job_analyses"].find_one(
            {"id": payload.job_analysis_id, "user_id": user_id}
        )
        if not job_analysis_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job analysis not found.")
    else:
        if len((payload.job_description or "").strip()) < 25:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide either a valid job_analysis_id or job_description (at least 25 characters).",
            )
        job_analysis_doc, _ = await run_jd_analysis_pipeline(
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
            additional_instructions=payload.additional_instructions,
            save_job=True,
        )

    doc = await run_tailored_resume_pipeline(
        db=db,
        settings=settings,
        predictor=predictor,
        user_id=user_id,
        profile=profile,
        job_analysis_doc=job_analysis_doc,
        template_id=payload.template_id,
        page_preference=payload.page_preference,
        section_order=payload.section_order,
        role_category_override=payload.role_category,
    )
    return to_tailored_resume_response(doc)


@router.post("/regenerate-section", response_model=TailoredResumeResponse)
async def regenerate_resume_section(
    payload: RegenerateSectionRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TailoredResumeResponse:
    """Regenerate a single section of a tailored resume and recalculate Sentence-BERT similarity."""
    try:
        predictor = ml_engine.require_predictor()
    except ModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"ML inference model is unavailable: {exc}",
        ) from exc

    user_id = str(current_user["id"])
    doc = await db["tailored_resumes"].find_one({"id": payload.tailored_resume_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")

    profile = await db["master_profiles"].find_one({"user_id": user_id})
    if not profile:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Master Resume profile not found.")

    settings = get_settings()
    ai_pkg, token_usage, provider = await ai_service.generate_application_package(
        settings=settings,
        db=db,
        user_id=user_id,
        profile=profile,
        company_name=str(doc["company_name"]),
        job_role=str(doc["job_role"]),
        job_description=str(doc.get("job_description", "")),
        additional_instructions=f"Focus regeneration specifically on section '{payload.section}'. {payload.instruction}".strip(),
        predictor=predictor,
    )

    regen_content, _, bullet_rewrites, content_removed, skills_prioritized, notes = build_verified_tailored_resume(
        profile=profile,
        ai_pkg=ai_pkg,
        job_description=str(doc.get("job_description", "")),
        company_name=str(doc["company_name"]),
        job_role=str(doc["job_role"]),
        role_category=doc.get("role_category", "general"),
        section_order=doc.get("section_order"),
        predictor=predictor,
    )

    current_content = TailoredResumeContent.model_validate(doc["content"])
    if payload.section == "professional_summary":
        current_content.professional_summary = regen_content.professional_summary
    elif payload.section == "technical_skills":
        current_content.technical_skills = regen_content.technical_skills
    elif payload.section == "experience":
        current_content.experience = regen_content.experience
        current_content.internships = regen_content.internships
    elif payload.section == "selected_projects":
        current_content.selected_projects = regen_content.selected_projects
    elif payload.section == "education":
        current_content.education = regen_content.education
    elif payload.section == "achievements_certifications":
        current_content.achievements = regen_content.achievements
        current_content.certifications = regen_content.certifications

    comparison = compute_before_after_comparison(
        predictor=predictor,
        profile=profile,
        tailored_content=current_content,
        job_description=str(doc.get("job_description", "")),
        skills_prioritized=skills_prioritized,
        content_removed=content_removed,
        bullet_rewrites=bullet_rewrites,
    )

    now = datetime.now(timezone.utc).isoformat()
    new_version = int(doc.get("version", 1)) + 1
    updates = {
        "content": current_content.model_dump(),
        "comparison": comparison.model_dump(),
        "truthfulness_notes": notes,
        "version": new_version,
        "ai_provider": provider,
        "token_usage": token_usage,
        "updated_at": now,
    }
    await db["tailored_resumes"].update_one({"id": doc["id"], "user_id": user_id}, {"$set": updates})
    if doc.get("application_id"):
        await db["applications"].update_one(
            {"id": str(doc["application_id"]), "user_id": user_id},
            {
                "$set": {
                    "match_score": comparison.tailored_similarity_pct,
                    "required_skill_coverage_pct": comparison.after_required_coverage_pct,
                    "resume_version": new_version,
                    "updated_at": now,
                }
            },
        )
    updated = {**doc, **updates}
    return to_tailored_resume_response(updated)


@router.get("/tailored", response_model=TailoredResumeListResponse)
async def list_tailored_resumes(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TailoredResumeListResponse:
    docs = (
        await db["tailored_resumes"]
        .find({"user_id": str(current_user["id"])})
        .sort("created_at", -1)
        .to_list(length=200)
    )
    return TailoredResumeListResponse(
        items=[to_tailored_resume_response(d) for d in docs],
        total=len(docs),
    )


@router.delete("/tailored/{resume_id}")
async def delete_tailored_resume(
    resume_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    res = await db["tailored_resumes"].delete_one({"id": resume_id, "user_id": str(current_user["id"])})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")
    return {"status": "deleted", "id": resume_id}


@router.get("/{resume_id}", response_model=TailoredResumeResponse)
async def get_tailored_resume(
    resume_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TailoredResumeResponse:
    doc = await db["tailored_resumes"].find_one({"id": resume_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")
    return to_tailored_resume_response(doc)


@router.put("/{resume_id}", response_model=TailoredResumeResponse)
async def update_tailored_resume(
    resume_id: str,
    payload: TailoredResumeUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TailoredResumeResponse:
    """Save manual edits, template changes, page preference, or section order for a tailored resume."""
    user_id = str(current_user["id"])
    doc = await db["tailored_resumes"].find_one({"id": resume_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")

    now = datetime.now(timezone.utc).isoformat()
    updates: dict[str, Any] = {"updated_at": now}
    if payload.template_id is not None:
        updates["template_id"] = payload.template_id
    if payload.page_preference is not None:
        updates["page_preference"] = payload.page_preference
    if payload.section_order is not None:
        updates["section_order"] = payload.section_order
    if payload.content is not None:
        updates["content"] = payload.content.model_dump()
        profile = await db["master_profiles"].find_one({"user_id": user_id})
        if profile and ml_engine.is_ready and doc.get("job_description"):
            predictor = ml_engine.require_predictor()
            prev_cmp = doc.get("comparison", {})
            new_cmp = compute_before_after_comparison(
                predictor=predictor,
                profile=profile,
                tailored_content=payload.content,
                job_description=str(doc["job_description"]),
                skills_prioritized=prev_cmp.get("skills_prioritized", []),
                content_removed=prev_cmp.get("content_removed", []),
                bullet_rewrites=[],
            )
            updates["comparison"] = new_cmp.model_dump()
            if doc.get("application_id"):
                await db["applications"].update_one(
                    {"id": str(doc["application_id"]), "user_id": user_id},
                    {
                        "$set": {
                            "match_score": new_cmp.tailored_similarity_pct,
                            "required_skill_coverage_pct": new_cmp.after_required_coverage_pct,
                            "updated_at": now,
                        }
                    },
                )

    await db["tailored_resumes"].update_one({"id": resume_id, "user_id": user_id}, {"$set": updates})
    return to_tailored_resume_response({**doc, **updates})


@router.get("/{resume_id}/pdf")
async def download_tailored_resume_pdf(
    resume_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    doc = await db["tailored_resumes"].find_one({"id": resume_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")

    pdf_bytes = generate_ats_resume_pdf(
        doc["content"],
        template_id=doc.get("template_id", "classic_ats"),
        page_preference=doc.get("page_preference", "one_page"),
        section_order=doc.get("section_order"),
    )
    filename = f"{doc['filename_base']}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{resume_id}/docx")
async def download_tailored_resume_docx(
    resume_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    doc = await db["tailored_resumes"].find_one({"id": resume_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")

    docx_bytes = generate_ats_resume_docx(
        doc["content"],
        template_id=doc.get("template_id", "classic_ats"),
        section_order=doc.get("section_order"),
    )
    filename = f"{doc['filename_base']}.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{resume_id}/compare", response_model=ResumeComparisonMetrics)
async def compare_tailored_resume(
    resume_id: str,
    refresh: bool = Query(default=False),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ResumeComparisonMetrics:
    user_id = str(current_user["id"])
    doc = await db["tailored_resumes"].find_one({"id": resume_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")

    if refresh:
        try:
            predictor = ml_engine.require_predictor()
        except ModelNotAvailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"ML inference model is unavailable: {exc}",
            ) from exc
        profile = await db["master_profiles"].find_one({"user_id": user_id})
        if profile and doc.get("job_description"):
            prev_cmp = doc.get("comparison", {})
            refreshed = compute_before_after_comparison(
                predictor=predictor,
                profile=profile,
                tailored_content=doc["content"],
                job_description=str(doc["job_description"]),
                skills_prioritized=prev_cmp.get("skills_prioritized", []),
                content_removed=prev_cmp.get("content_removed", []),
                bullet_rewrites=[],
            )
            await db["tailored_resumes"].update_one(
                {"id": resume_id, "user_id": user_id},
                {"$set": {"comparison": refreshed.model_dump()}},
            )
            return refreshed

    return ResumeComparisonMetrics.model_validate(doc["comparison"])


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
