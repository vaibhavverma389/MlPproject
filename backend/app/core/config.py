"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "HireMatch AI"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api"

    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-change-me-in-production-32chars",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "hirematch_ai"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_artifact_path: str = str(PROJECT_ROOT / "artifacts" / "models" / "hirematch-minilm-v1")
    model_fallback_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    model_allow_base_fallback: bool = True
    model_max_seq_length: int = 256
    model_device: str = "auto"
    embedding_cache_max_size: int = 2048

    evaluation_metrics_path: str = str(PROJECT_ROOT / "artifacts" / "evaluation" / "metrics_summary.json")
    training_runs_path: str = str(PROJECT_ROOT / "artifacts" / "evaluation" / "training_runs.json")

    max_upload_size_mb: int = 5
    upload_storage_dir: str = str(PROJECT_ROOT / "backend" / "uploads")
    retain_uploaded_files: bool = False

    # Gemini AI Configuration (Backend-only)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 45.0
    gemini_max_retries: int = 3
    gemini_rate_limit_rpm: int = 30

    # Email Delivery Configuration (SMTP or Gmail OAuth2)
    email_credential_encryption_key: str = ""
    email_provider: str = "smtp"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_from_email: str = ""
    smtp_from_name: str = "HireMatch AI Candidate"

    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_refresh_token: str = ""
    gmail_sender_email: str = ""

    email_rate_limit_per_minute: int = 5
    email_daily_limit: int = 40
    email_duplicate_window_hours: int = 168

    bulk_max_rows: int = 50

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
