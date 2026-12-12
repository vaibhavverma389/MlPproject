"""Pytest fixtures and test utilities."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from mongomock_motor import AsyncMongoMockClient

# Configure safe isolated environment defaults before importing backend settings
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-characters-long")
os.environ.setdefault("MODEL_ALLOW_BASE_FALLBACK", "true")
os.environ.setdefault("MODEL_ARTIFACT_PATH", str(Path(__file__).resolve().parents[1] / "artifacts" / "models" / "hirematch-minilm-v1"))
os.environ.setdefault("RETAIN_UPLOADED_FILES", "false")


@pytest.fixture
def mock_mongo_client() -> AsyncMongoMockClient:
    return AsyncMongoMockClient()
