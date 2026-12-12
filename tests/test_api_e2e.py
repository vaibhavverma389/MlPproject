"""End-to-end FastAPI + MongoDB integration tests covering auth, upload validation, ML, and PDF reports."""

from __future__ import annotations

import io
from pathlib import Path

import docx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from backend.app.core.config import Settings, get_settings
from backend.app.database.mongodb import db_manager
from backend.app.main import app
from backend.app.ml.engine import ml_engine


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_docx_bytes(text: str) -> bytes:
    d = docx.Document()
    d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    mock_client = AsyncMongoMockClient()
    settings = Settings(
        app_env="test",
        jwt_secret_key="test-secret-key-at-least-32-characters-long",
        mongodb_db_name="hirematch_test_db",
        model_artifact_path=str(tmp_path / "nonexistent_finetuned"),
        model_fallback_name="sentence-transformers/all-MiniLM-L6-v2",
        model_allow_base_fallback=True,
        max_upload_size_mb=1,
        retain_uploaded_files=False,
    )
    get_settings.cache_clear()
    monkeypatch.setattr("backend.app.core.config.get_settings", lambda: settings)
    monkeypatch.setattr("backend.app.core.security.get_settings", lambda: settings)
    monkeypatch.setattr("backend.app.api.auth.get_settings", lambda: settings)
    monkeypatch.setattr("backend.app.api.resumes.get_settings", lambda: settings)
    monkeypatch.setattr("backend.app.api.analytics.get_settings", lambda: settings)
    monkeypatch.setattr("backend.app.main.get_settings", lambda: settings)

    # Inject mock MongoDB client during lifespan connect
    orig_connect = db_manager.connect

    async def _test_connect(_settings: Settings, custom_client=None):
        return await orig_connect(_settings, custom_client=mock_client)

    monkeypatch.setattr(db_manager, "connect", _test_connect)

    # Redirect local pretrained lookup cleanly if available in repo
    repo_pretrained = Path("artifacts/models/pretrained-all-MiniLM-L6-v2")
    if repo_pretrained.exists():
        settings.model_artifact_path = str(Path("artifacts/models/hirematch-minilm-v1"))

    with TestClient(app) as tc:
        yield tc


def _register_and_headers(client: TestClient, email: str = "alice@example.com") -> dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Alice Engineer",
            "password": "StrongPassword123!",
            "target_role": "Backend & ML Engineer",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_ready_and_auth_flow(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["ready"] is True

    headers = _register_and_headers(client, "user1@example.com")
    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "email": "user1@example.com",
            "full_name": "Dup",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "user1@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login + /me
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "user1@example.com", "password": "StrongPassword123!"},
    )
    assert ok_login.status_code == 200
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "user1@example.com"


def test_resume_upload_validation_and_security(client: TestClient) -> None:
    headers = _register_and_headers(client, "upload@example.com")

    # 1. Empty file -> 400
    r_empty = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert r_empty.status_code == 400

    # 2. Malformed PDF -> 400
    r_bad_pdf = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("broken.pdf", b"%PDF-1.4 corrupted-garbage-bytes", "application/pdf")},
    )
    assert r_bad_pdf.status_code == 400

    # 3. Unsupported format -> 400
    r_txt = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("notes.txt", b"Python developer resume text", "text/plain")},
    )
    assert r_txt.status_code == 400

    # 4. Oversized upload (> 1 MB test limit) -> 413
    r_big = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("huge.pdf", b"%PDF-1.4 " + (b"0" * (1024 * 1024 + 50)), "application/pdf")},
    )
    assert r_big.status_code == 413

    # 5. Valid PDF & DOCX succeed
    pdf_bytes = _make_pdf_bytes("Senior Software Engineer skilled in Python, FastAPI, Docker, MongoDB, and NLP.")
    r_ok_pdf = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_ok_pdf.status_code == 201
    assert "Python" in r_ok_pdf.json()["extracted_skills"]

    docx_bytes = _make_docx_bytes("Frontend Engineer proficient in React, TypeScript, Next.js, and Tailwind CSS.")
    r_ok_docx = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={
            "file": (
                "cv.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert r_ok_docx.status_code == 201
    assert "React" in r_ok_docx.json()["extracted_skills"]


def test_end_to_end_analysis_batch_match_ownership_and_pdf(client: TestClient) -> None:
    headers_a = _register_and_headers(client, "owner@example.com")
    headers_b = _register_and_headers(client, "other@example.com")

    pdf_bytes = _make_pdf_bytes(
        "Applied ML & Backend Engineer with 4 years in Python, FastAPI, PyTorch, "
        "Sentence Transformers, NLP, Docker, MongoDB, PostgreSQL, AWS, and Git."
    )
    res_resp = client.post(
        "/api/resumes/upload",
        headers=headers_a,
        files={"file": ("ml_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert res_resp.status_code == 201
    resume_id = res_resp.json()["id"]

    job1 = client.post(
        "/api/jobs",
        headers=headers_a,
        json={
            "title": "Senior Python NLP Engineer",
            "company": "Acme AI",
            "description": "Requirements: Python, FastAPI, PyTorch, NLP, Docker, MongoDB. Preferred: Kubernetes, AWS.",
        },
    ).json()
    job2 = client.post(
        "/api/jobs",
        headers=headers_a,
        json={
            "title": "Registered ICU Nurse",
            "company": "General Hospital",
            "description": "Requirements: Active RN license, ICU critical care, ventilator management, ACLS certification.",
        },
    ).json()

    # Ownership enforcement: User B cannot view/delete User A's job or resume
    assert client.get(f"/api/jobs/{job1['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/resumes/{resume_id}", headers=headers_b).status_code == 404

    # Full analysis
    analysis_resp = client.post(
        "/api/ml/analyze",
        headers=headers_a,
        json={"resume_id": resume_id, "job_id": job1["id"]},
    )
    assert analysis_resp.status_code == 200, analysis_resp.text
    analysis = analysis_resp.json()
    assert 0.0 <= analysis["similarity_percentage"] <= 100.0
    assert "Python" in analysis["matched_required_skills"]
    assert "NOT a hiring probability" in analysis["interpretation_disclaimer"]

    # Batch match ranks Python NLP Engineer above ICU Nurse
    batch_resp = client.post(
        "/api/ml/batch-match",
        headers=headers_a,
        json={"resume_id": resume_id, "job_ids": [job1["id"], job2["id"]]},
    )
    assert batch_resp.status_code == 200
    ranked = batch_resp.json()["ranked_jobs"]
    assert ranked[0]["job_id"] == job1["id"]

    # Analytics & PDF report download
    assert client.get("/api/analytics/overview", headers=headers_a).status_code == 200
    assert client.get("/api/analytics/history", headers=headers_a).status_code == 200
    assert client.get("/api/analytics/skills", headers=headers_a).status_code == 200
    assert client.get("/api/analytics/training-metrics", headers=headers_a).status_code == 200

    pdf_report = client.get(f"/api/reports/{analysis['id']}/pdf", headers=headers_a)
    assert pdf_report.status_code == 200
    assert pdf_report.headers["content-type"] == "application/pdf"
    assert pdf_report.content.startswith(b"%PDF-")

    # User B cannot download User A's report
    assert client.get(f"/api/reports/{analysis['id']}/pdf", headers=headers_b).status_code == 404

    # Fail-closed check: if model becomes unavailable, /api/ml/analyze returns 503 (never fake scores)
    orig_predictor = ml_engine.predictor
    try:
        ml_engine.predictor = None
        ml_engine.load_error = "Simulated model outage"
        outage_resp = client.post(
            "/api/ml/analyze",
            headers=headers_a,
            json={"resume_id": resume_id, "job_id": job1["id"]},
        )
        assert outage_resp.status_code == 503
    finally:
        ml_engine.predictor = orig_predictor
        ml_engine.load_error = None
