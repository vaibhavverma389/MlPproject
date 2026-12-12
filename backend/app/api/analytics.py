"""Analytics, analysis history, skill insights, and training metrics viewer endpoints."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import PROJECT_ROOT, get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.ml.engine import ml_engine
from backend.app.schemas.schemas import AnalyticsOverviewResponse

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _read_json_if_exists(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def get_analytics_overview(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AnalyticsOverviewResponse:
    user_id = str(current_user["id"])
    total_resumes = await db["resumes"].count_documents({"user_id": user_id})
    total_jobs = await db["jobs"].count_documents({"user_id": user_id})
    analyses = await db["analyses"].find({"user_id": user_id}).sort("created_at", -1).to_list(length=200)
    total_analyses = len(analyses)

    avg_sim: float | None = None
    avg_cov: float | None = None
    matched_counter: Counter[str] = Counter()
    missing_counter: Counter[str] = Counter()

    if analyses:
        avg_sim = round(sum(float(a.get("similarity_percentage", 0.0)) for a in analyses) / total_analyses, 2)
        avg_cov = round(
            sum(float(a.get("required_skill_coverage_pct", 0.0)) for a in analyses) / total_analyses,
            2,
        )
        for a in analyses:
            for sk in a.get("matched_required_skills", []):
                matched_counter[sk] += 1
            for m in a.get("missing_required_skills", []):
                sk = m.get("skill") if isinstance(m, dict) else str(m)
                if sk:
                    missing_counter[sk] += 1

    recent = [
        {
            "id": str(a["id"]),
            "resume_filename": a.get("resume_filename"),
            "job_title": a.get("job_title"),
            "job_company": a.get("job_company", ""),
            "similarity_percentage": a.get("similarity_percentage"),
            "required_skill_coverage_pct": a.get("required_skill_coverage_pct"),
            "model_version": a.get("model_version"),
            "created_at": a.get("created_at"),
        }
        for a in analyses[:8]
    ]

    info = ml_engine.info()
    return AnalyticsOverviewResponse(
        total_resumes=total_resumes,
        total_jobs=total_jobs,
        total_analyses=total_analyses,
        avg_similarity_percentage=avg_sim,
        avg_skill_coverage_pct=avg_cov,
        top_matched_skills=[{"skill": k, "count": v} for k, v in matched_counter.most_common(8)],
        top_missing_skills=[{"skill": k, "count": v} for k, v in missing_counter.most_common(8)],
        recent_analyses=recent,
        model_ready=bool(info.get("ready", False)),
        model_version=str(info.get("model_version", "unavailable")),
        model_stage=str(info.get("model_stage", "unavailable")),
    )


@router.get("/history")
async def get_analysis_history(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    user_id = str(current_user["id"])
    docs = await db["analyses"].find({"user_id": user_id}).sort("created_at", -1).to_list(length=limit)
    items = [{k: v for k, v in d.items() if k not in {"_id", "user_id"}} for d in docs]
    return {"items": items, "total": len(items)}


@router.get("/history/{analysis_id}")
async def get_analysis_detail(
    analysis_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    doc = await db["analyses"].find_one({"id": analysis_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found.")
    return {k: v for k, v in doc.items() if k not in {"_id", "user_id"}}


@router.delete("/history/{analysis_id}")
async def delete_analysis_history(
    analysis_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    res = await db["analyses"].delete_one({"id": analysis_id, "user_id": str(current_user["id"])})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found.")
    return {"status": "deleted", "id": analysis_id}


@router.get("/skills")
async def get_skill_analytics(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    user_id = str(current_user["id"])
    resumes = await db["resumes"].find({"user_id": user_id}).to_list(length=100)
    jobs = await db["jobs"].find({"user_id": user_id}).to_list(length=100)
    analyses = await db["analyses"].find({"user_id": user_id}).to_list(length=200)

    resume_skill_counts: Counter[str] = Counter()
    for r in resumes:
        for sk in r.get("extracted_skills", []):
            resume_skill_counts[sk] += 1

    job_required_counts: Counter[str] = Counter()
    job_optional_counts: Counter[str] = Counter()
    for j in jobs:
        for sk in j.get("required_skills", []):
            job_required_counts[sk] += 1
        for sk in j.get("optional_skills", []):
            job_optional_counts[sk] += 1

    matched_counts: Counter[str] = Counter()
    missing_counts: Counter[str] = Counter()
    for a in analyses:
        for sk in a.get("matched_required_skills", []):
            matched_counts[sk] += 1
        for m in a.get("missing_required_skills", []):
            sk = m.get("skill") if isinstance(m, dict) else str(m)
            if sk:
                missing_counts[sk] += 1

    return {
        "resume_skills": [{"skill": k, "count": v} for k, v in resume_skill_counts.most_common(20)],
        "job_required_demand": [{"skill": k, "count": v} for k, v in job_required_counts.most_common(20)],
        "job_optional_demand": [{"skill": k, "count": v} for k, v in job_optional_counts.most_common(20)],
        "analysis_matched": [{"skill": k, "count": v} for k, v in matched_counts.most_common(20)],
        "analysis_missing": [{"skill": k, "count": v} for k, v in missing_counts.most_common(20)],
    }


@router.get("/training-metrics")
async def get_training_and_eval_metrics(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Return genuine recorded evaluation and training-run artifacts."""
    settings = get_settings()
    eval_dir = Path(settings.evaluation_metrics_path).parent

    metrics_summary = _read_json_if_exists(Path(settings.evaluation_metrics_path))
    ranking_eval = _read_json_if_exists(eval_dir / "ranking_evaluation.json")
    error_analysis = _read_json_if_exists(eval_dir / "error_analysis.json")
    dataset_meta = _read_json_if_exists(PROJECT_ROOT / "datasets" / "processed" / "preprocessing_metadata.json")

    runs_file = _read_json_if_exists(Path(settings.training_runs_path)) or []
    db_runs = await db["training_runs"].find().sort("completed_at", -1).to_list(length=20)
    merged_runs: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for run in [*runs_file, *db_runs]:
        rid = str(run.get("run_id", ""))
        if rid and rid not in seen_ids:
            seen_ids.add(rid)
            merged_runs.append({k: v for k, v in run.items() if k != "_id"})

    return {
        "training_architecture_note": (
            "Model training is executed offline in Google Colab GPU (notebooks/hirematch_training.ipynb) "
            "or an offline ML worker. This API server performs inference only."
        ),
        "live_model": ml_engine.info(),
        "evaluation_summary": metrics_summary,
        "ranking_evaluation": ranking_eval,
        "error_analysis": error_analysis,
        "dataset_metadata": dataset_meta,
        "training_runs": merged_runs,
    }
