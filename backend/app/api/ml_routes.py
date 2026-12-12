"""Machine Learning inference, batch matching, and skill extraction endpoints."""

from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.deps import get_current_user, get_db
from backend.app.ml.engine import ml_engine
from backend.app.schemas.schemas import (
    AnalysisResponse,
    AnalyzeRequest,
    BatchMatchItem,
    BatchMatchRequest,
    BatchMatchResponse,
    ExtractSkillsRequest,
    ExtractSkillsResponse,
)
from ml.inference.predictor import ModelNotAvailableError
from ml.inference.recommender import build_explainable_analysis
from ml.inference.skill_extractor import (
    compare_resume_and_job_skills,
    extract_skills,
    partition_job_skills,
)
from ml.preprocessing.text_cleaner import normalize_text

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


async def _resolve_resume(
    db: AsyncIOMotorDatabase,
    user_id: str,
    resume_id: str | None,
    resume_text: str | None,
) -> tuple[str | None, str, str]:
    if resume_id:
        doc = await db["resumes"].find_one({"id": resume_id, "user_id": user_id})
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
        return str(doc["id"]), str(doc["filename"]), str(doc["extracted_text"])

    clean = normalize_text(resume_text or "", preserve_newlines=True)
    if len(clean) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either a valid resume_id or resume_text (at least 20 characters).",
        )
    return None, "Direct Text Resume", clean


async def _resolve_job(
    db: AsyncIOMotorDatabase,
    user_id: str,
    job_id: str | None,
    job_text: str | None,
    job_title: str | None,
    job_company: str | None,
) -> tuple[str | None, str, str, str]:
    if job_id:
        doc = await db["jobs"].find_one({"id": job_id, "user_id": user_id})
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job description not found.")
        return str(doc["id"]), str(doc["title"]), str(doc.get("company", "")), str(doc["description"])

    clean = normalize_text(job_text or "", preserve_newlines=True)
    if len(clean) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either a valid job_id or job_text (at least 20 characters).",
        )
    return None, (job_title or "Target Role").strip(), (job_company or "").strip(), clean


@router.get("/model-info")
async def get_model_info(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return ml_engine.info()


@router.post("/extract-skills", response_model=ExtractSkillsResponse)
async def api_extract_skills(
    payload: ExtractSkillsRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ExtractSkillsResponse:
    clean = normalize_text(payload.text, preserve_newlines=True)
    evidence = [asdict(item) for item in extract_skills(clean)]
    if payload.mode == "job":
        req, opt, _ = partition_job_skills(clean)
        return ExtractSkillsResponse(
            mode="job",
            skills=evidence,
            required_skills=req,
            optional_skills=opt,
            total_detected=len(evidence),
        )
    return ExtractSkillsResponse(
        mode="resume",
        skills=evidence,
        total_detected=len(evidence),
    )


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_match(
    payload: AnalyzeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AnalysisResponse:
    try:
        predictor = ml_engine.require_predictor()
    except ModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"ML inference model is unavailable: {exc}",
        ) from exc

    user_id = str(current_user["id"])
    res_id, res_filename, res_text = await _resolve_resume(db, user_id, payload.resume_id, payload.resume_text)
    job_id, job_title, job_company, job_text = await _resolve_job(
        db,
        user_id,
        payload.job_id,
        payload.job_text,
        payload.job_title,
        payload.job_company,
    )

    prediction = predictor.predict_similarity(res_text, job_text)
    skills = compare_resume_and_job_skills(res_text, job_text)
    explanation = build_explainable_analysis(predictor, res_text, job_text, skills)

    now = datetime.now(timezone.utc).isoformat()
    analysis_id = uuid.uuid4().hex if payload.save_history else None

    doc: dict[str, Any] = {
        "id": analysis_id,
        "user_id": user_id,
        "resume_id": res_id,
        "resume_filename": res_filename,
        "job_id": job_id,
        "job_title": job_title,
        "job_company": job_company,
        "cosine_similarity": prediction.cosine_similarity,
        "similarity_percentage": prediction.similarity_percentage,
        "required_skill_coverage_pct": skills.required_coverage_pct,
        "overall_skill_coverage_pct": skills.overall_coverage_pct,
        "matched_required_skills": skills.matched_required_skills,
        "matched_optional_skills": skills.matched_optional_skills,
        "missing_required_skills": skills.missing_required_skills,
        "missing_optional_skills": skills.missing_optional_skills,
        "resume_skills": skills.resume_skills,
        "resume_evidence": explanation["resume_evidence"],
        "requirement_breakdown": explanation["requirement_breakdown"],
        "suggestions": explanation["suggestions"],
        "transparency_notes": skills.transparency_notes,
        "interpretation_disclaimer": explanation["interpretation_disclaimer"],
        "model_version": prediction.model_version,
        "model_stage": prediction.model_stage,
        "latency_ms": prediction.latency_ms,
        "created_at": now,
    }

    if payload.save_history and analysis_id is not None:
        await db["analyses"].insert_one({**doc})

    return AnalysisResponse(**{k: v for k, v in doc.items() if k != "user_id"})


@router.post("/batch-match", response_model=BatchMatchResponse)
async def batch_match_jobs(
    payload: BatchMatchRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BatchMatchResponse:
    try:
        predictor = ml_engine.require_predictor()
    except ModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"ML inference model is unavailable: {exc}",
        ) from exc

    user_id = str(current_user["id"])
    res_id, res_filename, res_text = await _resolve_resume(db, user_id, payload.resume_id, payload.resume_text)

    job_items: list[dict[str, Any]] = []
    if payload.jobs:
        for j in payload.jobs:
            job_items.append(
                {
                    "job_id": j.id,
                    "title": j.title.strip(),
                    "company": j.company.strip(),
                    "description": normalize_text(j.description, preserve_newlines=True),
                }
            )
    else:
        query: dict[str, Any] = {"user_id": user_id}
        if payload.job_ids:
            query["id"] = {"$in": payload.job_ids}
        docs = await db["jobs"].find(query).sort("created_at", -1).to_list(length=100)
        for d in docs:
            job_items.append(
                {
                    "job_id": str(d["id"]),
                    "title": str(d["title"]),
                    "company": str(d.get("company", "")),
                    "description": str(d["description"]),
                }
            )

    if not job_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No job descriptions available to rank. Create at least one job or supply jobs in the request.",
        )

    ranked_raw, latency_ms = predictor.rank_jobs_for_resume(res_text, job_items)
    ranked_items: list[BatchMatchItem] = []
    for entry in ranked_raw:
        skill_cmp = compare_resume_and_job_skills(res_text, entry["description"])
        ranked_items.append(
            BatchMatchItem(
                rank=entry["rank"],
                job_id=entry.get("job_id"),
                title=entry["title"],
                company=entry.get("company", ""),
                cosine_similarity=entry["cosine_similarity"],
                similarity_percentage=entry["similarity_percentage"],
                required_skill_coverage_pct=skill_cmp.required_coverage_pct,
                matched_required_skills=skill_cmp.matched_required_skills,
                missing_required_skills=[m["skill"] for m in skill_cmp.missing_required_skills],
            )
        )

    return BatchMatchResponse(
        resume_id=res_id,
        resume_filename=res_filename,
        model_version=predictor.model_version,
        model_stage=predictor.model_stage,
        latency_ms=latency_ms,
        total_jobs=len(ranked_items),
        ranked_jobs=ranked_items,
        interpretation_disclaimer=(
            "Rankings reflect semantic embedding cosine similarity and keyword coverage, "
            "not guaranteed ATS shortlisting or hiring probability."
        ),
    )
