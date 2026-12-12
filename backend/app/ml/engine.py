"""Application-scoped ML predictor lifecycle management."""

from __future__ import annotations

import logging
from typing import Any

from backend.app.core.config import Settings
from ml.inference.predictor import ModelNotAvailableError, ResumeMatchPredictor

logger = logging.getLogger(__name__)


class MLEngineManager:
    """Holds a single ResumeMatchPredictor instance loaded once at app startup."""

    def __init__(self) -> None:
        self.predictor: ResumeMatchPredictor | None = None
        self.load_error: str | None = None

    def startup(self, settings: Settings) -> None:
        try:
            self.predictor = ResumeMatchPredictor(
                model_path=settings.model_artifact_path,
                fallback_model_name=settings.model_fallback_name,
                allow_base_fallback=settings.model_allow_base_fallback,
                max_seq_length=settings.model_max_seq_length,
                device=settings.model_device,
                cache_max_size=settings.embedding_cache_max_size,
            )
            self.load_error = None
            logger.info(
                "Loaded ML predictor: version=%s stage=%s device=%s",
                self.predictor.model_version,
                self.predictor.model_stage,
                self.predictor.device,
            )
        except ModelNotAvailableError as exc:
            self.predictor = None
            self.load_error = str(exc)
            logger.error("ML model unavailable on startup: %s", exc)
        except Exception as exc:
            self.predictor = None
            self.load_error = f"Unexpected ML initialization error: {exc}"
            logger.error("ML initialization failed: %s", exc)

    def shutdown(self) -> None:
        self.predictor = None

    @property
    def is_ready(self) -> bool:
        return self.predictor is not None and self.predictor.is_ready

    def require_predictor(self) -> ResumeMatchPredictor:
        if self.predictor is None or not self.predictor.is_ready:
            raise ModelNotAvailableError(
                self.load_error or "ML inference model is currently unavailable."
            )
        return self.predictor

    def info(self) -> dict[str, Any]:
        if self.predictor is not None:
            return self.predictor.get_model_info()
        return {
            "ready": False,
            "model_stage": "unavailable",
            "model_version": "unavailable",
            "load_error": self.load_error or "Model not initialized.",
        }


ml_engine = MLEngineManager()
