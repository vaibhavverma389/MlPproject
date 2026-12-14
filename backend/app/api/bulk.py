"""Bulk CSV/Excel job description processing and company-wise ZIP resume export endpoints."""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import openpyxl
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import Settings, get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.ml.engine import ml_engine
from backend.app.schemas.application_studio import BulkJobStatusResponse, BulkRowResult
from backend.app.services.resume_generator import generate_ats_resume_pdf
from backend.app.services.studio_pipeline import (
    run_email_generation_pipeline,
    run_jd_analysis_pipeline,
    run_tailored_resume_pipeline,
)
from ml.inference.predictor import ModelNotAvailableError, ResumeMatchPredictor

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/bulk", tags=["Bulk Processing"])


def _normalize_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").strip().lower())


def _extract_row_fields(raw_row: dict[str, Any]) -> dict[str, str]:
    norm_map = {_normalize_col(k): str(v or "").strip() for k, v in raw_row.items() if k is not None}

    def _pick(*aliases: str) -> str:
        for a in aliases:
            val = norm_map.get(_normalize_col(a), "")
            if val:
                return val
        return ""

    return {
        "company_name": _pick("Company Name", "Company", "Organization"),
        "job_role": _pick("Job Role", "Role", "Title", "Job Title", "Position"),
        "job_description": _pick("Job Description", "Description", "JD", "Details"),
        "hr_name": _pick("HR Name", "Recruiter Name", "Contact Name", "HR"),
        "hr_email": _pick("HR Email", "Recruiter Email", "Email", "Contact Email"),
        "job_link": _pick("Job Link", "Job URL", "Application URL", "URL", "Link"),
    }


def _parse_spreadsheet_rows(filename: str, raw_bytes: bytes) -> list[dict[str, str]]:
    ext = Path(filename or "").suffix.lower()
    if ext == ".csv":
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        return [_extract_row_fields(r) for r in reader]

    if ext in {".xlsx", ".xlsm"}:
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            headers = [str(h or "").strip() for h in next(rows_iter)]
        except StopIteration:
            return []
        parsed: list[dict[str, str]] = []
        for row_vals in rows_iter:
            if not any(v is not None and str(v).strip() for v in row_vals):
                continue
            raw_dict = {headers[i]: row_vals[i] for i in range(min(len(headers), len(row_vals)))}
            parsed.append(_extract_row_fields(raw_dict))
        return parsed

    raise ValueError("Unsupported file format. Upload a .csv or .xlsx spreadsheet.")


async def _process_bulk_rows_task(
    *,
    bulk_id: str,
    user_id: str,
    profile: dict[str, Any],
    parsed_rows: list[dict[str, str]],
    db: AsyncIOMotorDatabase,
    settings: Settings,
    predictor: ResumeMatchPredictor,
) -> None:
    await db["bulk_jobs"].update_one(
        {"id": bulk_id, "user_id": user_id},
        {"$set": {"status": "processing", "updated_at": datetime.now(timezone.utc).isoformat()}},
    )

    row_results: list[dict[str, Any]] = []
    errors: list[str] = []
    succeeded = 0
    failed = 0

    for idx, row in enumerate(parsed_rows, start=1):
        company = row["company_name"]
        role = row["job_role"]
        jd = row["job_description"]
        hr_name = row["hr_name"]
        hr_email = row["hr_email"]
        job_link = row["job_link"]

        try:
            if len(jd.strip()) < 25:
                raise ValueError(f"Row {idx}: Job Description is missing or shorter than 25 characters.")

            ja_doc, _ = await run_jd_analysis_pipeline(
                db=db,
                settings=settings,
                predictor=predictor,
                user_id=user_id,
                profile=profile,
                company_name=company,
                job_role=role,
                job_description=jd,
                hr_name=hr_name,
                hr_email=hr_email,
                job_application_url=job_link,
                save_job=True,
            )

            resume_doc = await run_tailored_resume_pipeline(
                db=db,
                settings=settings,
                predictor=predictor,
                user_id=user_id,
                profile=profile,
                job_analysis_doc=ja_doc,
            )

            email_doc = await run_email_generation_pipeline(
                db=db,
                settings=settings,
                predictor=predictor,
                user_id=user_id,
                profile=profile,
                tailored_resume_doc=resume_doc,
                hr_name=hr_name,
                hr_email=hr_email,
            )

            succeeded += 1
            row_results.append(
                BulkRowResult(
                    row_number=idx,
                    company_name=str(resume_doc["company_name"]),
                    job_role=str(resume_doc["job_role"]),
                    hr_email=hr_email,
                    status="completed",
                    match_score=float(resume_doc["comparison"]["tailored_similarity_pct"]),
                    required_skill_coverage_pct=float(resume_doc["comparison"]["after_required_coverage_pct"]),
                    job_analysis_id=str(ja_doc["id"]),
                    tailored_resume_id=str(resume_doc["id"]),
                    email_draft_id=str(email_doc["id"]),
                    application_id=resume_doc.get("application_id"),
                    resume_filename=f"{resume_doc['filename_base']}.pdf",
                ).model_dump()
            )
        except Exception as exc:
            failed += 1
            err_msg = f"Row {idx} ({company or 'Unknown'} - {role or 'Unknown'}): {exc}"
            errors.append(err_msg)
            row_results.append(
                BulkRowResult(
                    row_number=idx,
                    company_name=company or "Unknown",
                    job_role=role or "Unknown",
                    hr_email=hr_email,
                    status="failed",
                    error=str(exc),
                ).model_dump()
            )

        await db["bulk_jobs"].update_one(
            {"id": bulk_id, "user_id": user_id},
            {
                "$set": {
                    "processed_rows": idx,
                    "succeeded_rows": succeeded,
                    "failed_rows": failed,
                    "rows": row_results,
                    "errors": errors,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            },
        )

    final_status = "completed" if failed == 0 else ("failed" if succeeded == 0 else "completed_with_errors")
    await db["bulk_jobs"].update_one(
        {"id": bulk_id, "user_id": user_id},
        {
            "$set": {
                "status": final_status,
                "processed_rows": len(parsed_rows),
                "succeeded_rows": succeeded,
                "failed_rows": failed,
                "rows": row_results,
                "errors": errors,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        },
    )


def _to_bulk_status_response(doc: dict[str, Any]) -> BulkJobStatusResponse:
    return BulkJobStatusResponse(
        id=str(doc["id"]),
        filename=str(doc["filename"]),
        status=doc["status"],
        total_rows=int(doc["total_rows"]),
        processed_rows=int(doc.get("processed_rows", 0)),
        succeeded_rows=int(doc.get("succeeded_rows", 0)),
        failed_rows=int(doc.get("failed_rows", 0)),
        rows=doc.get("rows", []),
        errors=doc.get("errors", []),
        created_at=str(doc["created_at"]),
        updated_at=str(doc["updated_at"]),
    )


@router.post("/process", response_model=BulkJobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def process_bulk_jobs(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BulkJobStatusResponse:
    """Upload CSV or Excel file to independently analyze JDs, tailor resumes, and save email drafts."""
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
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Spreadsheet exceeds maximum upload size of {settings.max_upload_size_mb} MB.",
        )
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded spreadsheet is empty.")

    try:
        rows = _parse_spreadsheet_rows(file.filename or "jobs.csv", raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid spreadsheet: {exc}") from exc

    if not rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Spreadsheet contains no data rows.")
    if len(rows) > settings.bulk_max_rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Spreadsheet exceeds maximum limit of {settings.bulk_max_rows} rows per batch.",
        )

    now = datetime.now(timezone.utc).isoformat()
    bulk_id = uuid.uuid4().hex
    doc: dict[str, Any] = {
        "id": bulk_id,
        "user_id": user_id,
        "filename": (file.filename or "bulk_jobs.csv")[:140],
        "status": "queued",
        "total_rows": len(rows),
        "processed_rows": 0,
        "succeeded_rows": 0,
        "failed_rows": 0,
        "rows": [],
        "errors": [],
        "created_at": now,
        "updated_at": now,
    }
    await db["bulk_jobs"].insert_one({**doc})

    background_tasks.add_task(
        _process_bulk_rows_task,
        bulk_id=bulk_id,
        user_id=user_id,
        profile=profile,
        parsed_rows=rows,
        db=db,
        settings=settings,
        predictor=predictor,
    )
    return _to_bulk_status_response(doc)


@router.get("", response_model=list[BulkJobStatusResponse])
async def list_bulk_jobs(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[BulkJobStatusResponse]:
    docs = (
        await db["bulk_jobs"]
        .find({"user_id": str(current_user["id"])})
        .sort("created_at", -1)
        .to_list(length=50)
    )
    return [_to_bulk_status_response(d) for d in docs]


@router.get("/{bulk_id}/status", response_model=BulkJobStatusResponse)
async def get_bulk_job_status(
    bulk_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BulkJobStatusResponse:
    doc = await db["bulk_jobs"].find_one({"id": bulk_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bulk processing job not found.")
    return _to_bulk_status_response(doc)


@router.get("/{bulk_id}/download")
async def download_bulk_resumes_zip(
    bulk_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    user_id = str(current_user["id"])
    doc = await db["bulk_jobs"].find_one({"id": bulk_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bulk processing job not found.")

    completed_rows = [r for r in doc.get("rows", []) if r.get("status") == "completed" and r.get("tailored_resume_id")]
    if not completed_rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No completed tailored resumes are available in this batch yet.",
        )

    zip_buf = io.BytesIO()
    summary_buf = io.StringIO()
    writer = csv.writer(summary_buf)
    writer.writerow(["Row", "Company", "Role", "HR Email", "Match Score %", "Skill Coverage %", "Resume File"])

    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for row in completed_rows:
            res_doc = await db["tailored_resumes"].find_one(
                {"id": str(row["tailored_resume_id"]), "user_id": user_id}
            )
            if not res_doc:
                continue
            pdf_bytes = generate_ats_resume_pdf(
                res_doc["content"],
                template_id=res_doc.get("template_id", "classic_ats"),
                page_preference=res_doc.get("page_preference", "one_page"),
                section_order=res_doc.get("section_order"),
            )
            company_folder = re.sub(r"[^A-Za-z0-9_-]+", "_", str(res_doc["company_name"])).strip("_") or "Company"
            filename = f"{res_doc['filename_base']}.pdf"
            zf.writestr(f"{company_folder}/{filename}", pdf_bytes)
            writer.writerow(
                [
                    row.get("row_number"),
                    res_doc["company_name"],
                    res_doc["job_role"],
                    row.get("hr_email", ""),
                    row.get("match_score", ""),
                    row.get("required_skill_coverage_pct", ""),
                    f"{company_folder}/{filename}",
                ]
            )
        zf.writestr("applications_summary.csv", summary_buf.getvalue())

    zip_name = f"HireMatch_Bulk_Resumes_{bulk_id[:8]}.zip"
    return Response(
        content=zip_buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{zip_name}"'},
    )
