"""Application Tracker dashboard metrics, filtering, sorting, pagination, and updates."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.deps import get_current_user, get_db
from backend.app.schemas.application_studio import (
    ApplicationItemResponse,
    ApplicationListResponse,
    ApplicationSummaryCards,
    ApplicationUpdateRequest,
)

router = APIRouter(prefix="/applications", tags=["Applications"])


def _to_application_response(doc: dict[str, Any]) -> ApplicationItemResponse:
    return ApplicationItemResponse(
        id=str(doc["id"]),
        user_id=str(doc["user_id"]),
        company_name=str(doc.get("company_name", "")),
        job_role=str(doc.get("job_role", "")),
        job_location=str(doc.get("job_location", "")),
        employment_type=str(doc.get("employment_type", "")),
        external_job_id=str(doc.get("external_job_id", "")),
        job_application_url=str(doc.get("job_application_url", "")),
        hr_name=str(doc.get("hr_name", "")),
        hr_email=str(doc.get("hr_email", "")),
        job_analysis_id=doc.get("job_analysis_id"),
        tailored_resume_id=doc.get("tailored_resume_id"),
        email_draft_id=doc.get("email_draft_id"),
        match_score=float(doc.get("match_score", 0.0)),
        required_skill_coverage_pct=float(doc.get("required_skill_coverage_pct", 0.0)),
        resume_version=int(doc.get("resume_version", 1)),
        resume_filename=str(doc.get("resume_filename", "")),
        email_subject=str(doc.get("email_subject", "")),
        email_status=str(doc.get("email_status", "pending_approval")),
        application_status=doc.get("application_status", "pending_approval"),
        application_date=str(doc.get("application_date") or doc.get("created_at", "")),
        follow_up_date=doc.get("follow_up_date"),
        sent_at=doc.get("sent_at"),
        notes=str(doc.get("notes", "")),
        created_at=str(doc.get("created_at", "")),
        updated_at=str(doc.get("updated_at", "")),
    )


@router.get("", response_model=ApplicationListResponse)
async def list_applications(
    search: str = Query(default="", max_length=120),
    application_status: str = Query(default="", max_length=40),
    email_status: str = Query(default="", max_length=40),
    employment_type: str = Query(default="", max_length=60),
    sort_by: Literal["created_at", "match_score", "company_name", "follow_up_date"] = Query(default="created_at"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ApplicationListResponse:
    user_id = str(current_user["id"])

    # Compute 8 summary dashboard cards accurately from MongoDB collections
    total_jobs_analyzed = await db["job_analyses"].count_documents({"user_id": user_id})
    resumes_generated = await db["tailored_resumes"].count_documents({"user_id": user_id})
    emails_generated = await db["email_drafts"].count_documents({"user_id": user_id})

    all_apps = await db["applications"].find({"user_id": user_id}).to_list(length=500)
    pending_approval = sum(1 for a in all_apps if a.get("application_status") in {"draft", "pending_approval"})
    applications_sent = sum(1 for a in all_apps if a.get("email_status") == "sent" or a.get("application_status") == "applied")
    interviews_scheduled = sum(1 for a in all_apps if a.get("application_status") == "interview_scheduled")
    applications_rejected = sum(1 for a in all_apps if a.get("application_status") == "rejected")
    offers_received = sum(1 for a in all_apps if a.get("application_status") == "offer_received")

    summary = ApplicationSummaryCards(
        total_jobs_analyzed=total_jobs_analyzed,
        resumes_generated=resumes_generated,
        emails_generated=emails_generated,
        pending_approval=pending_approval,
        applications_sent=applications_sent,
        interviews_scheduled=interviews_scheduled,
        applications_rejected=applications_rejected,
        offers_received=offers_received,
    )

    # Filter in Python cleanly for deterministic sorting & regex-safe search across mongomock/MongoDB
    q = search.strip().lower()
    filtered = []
    for doc in all_apps:
        if q:
            haystack = " ".join(
                str(doc.get(k, "")).lower()
                for k in ("company_name", "job_role", "hr_name", "hr_email", "email_subject", "resume_filename")
            )
            if q not in haystack:
                continue
        if application_status and doc.get("application_status") != application_status:
            continue
        if email_status and doc.get("email_status") != email_status:
            continue
        if employment_type and employment_type.lower() not in str(doc.get("employment_type", "")).lower():
            continue
        filtered.append(doc)

    reverse = sort_dir == "desc"

    def _sort_key(d: dict[str, Any]) -> Any:
        val = d.get(sort_by)
        if sort_by == "match_score":
            return float(val or 0.0)
        return str(val or "").lower()

    filtered.sort(key=_sort_key, reverse=reverse)

    total = len(filtered)
    start = (page - 1) * page_size
    paged = filtered[start : start + page_size]

    return ApplicationListResponse(
        summary=summary,
        items=[_to_application_response(d) for d in paged],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/{application_id}", response_model=ApplicationItemResponse)
async def update_application(
    application_id: str,
    payload: ApplicationUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ApplicationItemResponse:
    user_id = str(current_user["id"])
    doc = await db["applications"].find_one({"id": application_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application record not found.")

    now = datetime.now(timezone.utc).isoformat()
    updates: dict[str, Any] = {"updated_at": now}
    if payload.hr_name is not None:
        updates["hr_name"] = payload.hr_name.strip()
    if payload.hr_email is not None:
        updates["hr_email"] = payload.hr_email.strip()
    if payload.application_status is not None:
        updates["application_status"] = payload.application_status
    if payload.follow_up_date is not None:
        updates["follow_up_date"] = payload.follow_up_date.strip() or None
    if payload.notes is not None:
        updates["notes"] = payload.notes.strip()

    await db["applications"].update_one({"id": application_id, "user_id": user_id}, {"$set": updates})
    return _to_application_response({**doc, **updates})


@router.delete("/{application_id}")
async def delete_application(
    application_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    res = await db["applications"].delete_one({"id": application_id, "user_id": str(current_user["id"])})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application record not found.")
    return {"status": "deleted", "id": application_id}
