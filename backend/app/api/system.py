"""System health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from backend.app.database.mongodb import db_manager
from backend.app.ml.engine import ml_engine

router = APIRouter(tags=["System"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "HireMatch AI API"}


@router.get("/ready")
async def readiness_check(response: Response) -> dict[str, object]:
    db_ok = await db_manager.ping()
    ml_ok = ml_engine.is_ready
    ready = db_ok and ml_ok
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "ready": ready,
        "database": {
            "connected": db_ok,
            "error": db_manager.last_error,
        },
        "ml_model": {
            "loaded": ml_ok,
            "model_version": ml_engine.info().get("model_version"),
            "model_stage": ml_engine.info().get("model_stage"),
            "error": ml_engine.load_error,
        },
    }
