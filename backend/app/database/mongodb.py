"""Async MongoDB connection manager, indexes, and model/training artifact sync."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from backend.app.core.config import Settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages async Motor MongoDB client lifecycle and collection indexes."""

    def __init__(self) -> None:
        self.client: Any = None
        self.db: AsyncIOMotorDatabase | None = None
        self.connected: bool = False
        self.last_error: str | None = None

    async def connect(self, settings: Settings, custom_client: Any = None) -> None:
        """Connect to MongoDB Atlas / local MongoDB (or injected test client)."""
        try:
            if custom_client is not None:
                self.client = custom_client
            else:
                self.client = AsyncIOMotorClient(
                    settings.mongodb_uri,
                    serverSelectionTimeoutMS=3000,
                    connectTimeoutMS=3000,
                )
            self.db = self.client[settings.mongodb_db_name]
            await self.db.command("ping")
            await self.ensure_indexes()
            await self.sync_ml_artifacts(settings)
            self.connected = True
            self.last_error = None
        except Exception as exc:
            self.connected = False
            self.last_error = str(exc)
            logger.warning("MongoDB connection unavailable during startup: %s", exc)

    async def ping(self) -> bool:
        if self.db is None:
            return False
        try:
            await self.db.command("ping")
            self.connected = True
            self.last_error = None
            return True
        except Exception as exc:
            self.connected = False
            self.last_error = str(exc)
            return False

    async def disconnect(self) -> None:
        if self.client is not None:
            close_fn = getattr(self.client, "close", None)
            if callable(close_fn):
                close_fn()
        self.client = None
        self.db = None
        self.connected = False

    async def ensure_indexes(self) -> None:
        if self.db is None:
            return
        await self.db["users"].create_index([("email", ASCENDING)], unique=True)
        await self.db["resumes"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["jobs"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["analyses"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["analyses"].create_index([("user_id", ASCENDING), ("resume_id", ASCENDING)])
        await self.db["model_versions"].create_index([("model_version", ASCENDING)], unique=True)
        await self.db["training_runs"].create_index([("run_id", ASCENDING)], unique=True)

        # AI Application Studio & Tailoring collections
        await self.db["master_profiles"].create_index([("user_id", ASCENDING)], unique=True)
        await self.db["job_analyses"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["job_analyses"].create_index([("id", ASCENDING), ("user_id", ASCENDING)])
        await self.db["tailored_resumes"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["tailored_resumes"].create_index([("id", ASCENDING), ("user_id", ASCENDING)])
        await self.db["tailored_resumes"].create_index(
            [("user_id", ASCENDING), ("company_key", ASCENDING), ("job_role_key", ASCENDING)]
        )
        await self.db["email_drafts"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["email_drafts"].create_index([("id", ASCENDING), ("user_id", ASCENDING)])
        await self.db["email_drafts"].create_index([("user_id", ASCENDING), ("tailored_resume_id", ASCENDING)])
        await self.db["email_send_logs"].create_index([("user_id", ASCENDING), ("sent_at", DESCENDING)])
        await self.db["email_send_logs"].create_index([("user_id", ASCENDING), ("dedupe_key", ASCENDING)])
        await self.db["email_send_logs"].create_index([("email_draft_id", ASCENDING)])
        await self.db["applications"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["applications"].create_index([("user_id", ASCENDING), ("application_status", ASCENDING)])
        await self.db["applications"].create_index([("id", ASCENDING), ("user_id", ASCENDING)])
        await self.db["bulk_jobs"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["bulk_jobs"].create_index([("id", ASCENDING), ("user_id", ASCENDING)])
        await self.db["ai_usage_logs"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self.db["email_settings"].create_index([("user_id", ASCENDING)], unique=True)

    async def sync_ml_artifacts(self, settings: Settings) -> None:
        """Persist real evaluation and training run metadata from artifact files into MongoDB."""
        if self.db is None:
            return

        runs_path = Path(settings.training_runs_path)
        if runs_path.exists():
            try:
                runs_data = json.loads(runs_path.read_text(encoding="utf-8"))
                if isinstance(runs_data, list):
                    for run in runs_data:
                        run_id = run.get("run_id")
                        if not run_id:
                            continue
                        await self.db["training_runs"].update_one(
                            {"run_id": run_id},
                            {"$set": run},
                            upsert=True,
                        )
                        model_ver = run.get("model_version")
                        if model_ver:
                            await self.db["model_versions"].update_one(
                                {"model_version": model_ver},
                                {
                                    "$set": {
                                        "model_version": model_ver,
                                        "base_model": "sentence-transformers/all-MiniLM-L6-v2",
                                        "model_stage": "fine_tuned",
                                        "dataset_version": run.get("dataset_version"),
                                        "artifact_path": run.get("checkpoint_path"),
                                        "metrics": run.get("test_metrics"),
                                        "status": run.get("status", "completed"),
                                        "created_at": run.get("completed_at"),
                                    }
                                },
                                upsert=True,
                            )
            except Exception as exc:
                logger.warning("Could not sync training_runs.json: %s", exc)


db_manager = DatabaseManager()
