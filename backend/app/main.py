"""HireMatch AI FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.analytics import router as analytics_router
from backend.app.api.applications import router as applications_router
from backend.app.api.auth import router as auth_router
from backend.app.api.bulk import router as bulk_router
from backend.app.api.emails import router as emails_router
from backend.app.api.jobs import router as jobs_router
from backend.app.api.ml_routes import router as ml_router
from backend.app.api.profile import router as profile_router
from backend.app.api.reports import router as reports_router
from backend.app.api.resumes import router as resumes_router
from backend.app.api.system import router as system_router
from backend.app.core.config import get_settings
from backend.app.database.mongodb import db_manager
from backend.app.ml.engine import ml_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await db_manager.connect(settings)
    ml_engine.startup(settings)
    try:
        yield
    finally:
        ml_engine.shutdown()
        await db_manager.disconnect()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="HireMatch AI API",
        version="1.0.0",
        description=(
            "Semantic resume-job matching, transparent technical skill gap analysis, "
            "and ML model evaluation platform."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal server error occurred."},
        )

    app.include_router(system_router)
    app.include_router(auth_router, prefix=settings.api_v1_prefix)
    app.include_router(profile_router, prefix=settings.api_v1_prefix)
    app.include_router(resumes_router, prefix=settings.api_v1_prefix)
    app.include_router(jobs_router, prefix=settings.api_v1_prefix)
    app.include_router(ml_router, prefix=settings.api_v1_prefix)
    app.include_router(emails_router, prefix=settings.api_v1_prefix)
    app.include_router(applications_router, prefix=settings.api_v1_prefix)
    app.include_router(bulk_router, prefix=settings.api_v1_prefix)
    app.include_router(analytics_router, prefix=settings.api_v1_prefix)
    app.include_router(reports_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
