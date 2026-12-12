"""Typed Pydantic v2 request and response schemas for HireMatch AI."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


# ---------- Auth & Profile ----------
class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    target_role: str = Field(default="Software / ML Engineer", max_length=120)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    target_role: str | None = Field(default=None, max_length=120)
    theme_preference: Literal["light", "dark", "system"] | None = None
    preferred_skills: list[str] | None = None


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    target_role: str
    theme_preference: str = "system"
    preferred_skills: list[str] = Field(default_factory=list)
    created_at: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


# ---------- Resumes ----------
class ResumeItemResponse(BaseModel):
    id: str
    filename: str
    content_type: str
    file_size_bytes: int
    word_count: int
    extracted_skills: list[str]
    text_preview: str
    extracted_text: str
    retention_policy: str
    created_at: str


class ResumeListResponse(BaseModel):
    items: list[ResumeItemResponse]
    total: int


# ---------- Jobs ----------
class JobCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    company: str = Field(default="", max_length=140)
    location: str = Field(default="Remote / Hybrid", max_length=120)
    employment_type: str = Field(default="Full-time", max_length=60)
    description: str = Field(..., min_length=30, max_length=40000)


class JobResponse(BaseModel):
    id: str
    title: str
    company: str
    location: str
    employment_type: str
    description: str
    required_skills: list[str]
    optional_skills: list[str]
    created_at: str


class JobListResponse(BaseModel):
    items: list[JobResponse]
    total: int


# ---------- ML Inference ----------
class AnalyzeRequest(BaseModel):
    resume_id: str | None = None
    resume_text: str | None = Field(default=None, max_length=60000)
    job_id: str | None = None
    job_text: str | None = Field(default=None, max_length=40000)
    job_title: str | None = Field(default=None, max_length=160)
    job_company: str | None = Field(default=None, max_length=140)
    save_history: bool = True


class BatchMatchJobInput(BaseModel):
    id: str | None = None
    title: str = Field(..., min_length=1, max_length=160)
    company: str = Field(default="", max_length=140)
    description: str = Field(..., min_length=20, max_length=40000)


class BatchMatchRequest(BaseModel):
    resume_id: str | None = None
    resume_text: str | None = Field(default=None, max_length=60000)
    job_ids: list[str] | None = None
    jobs: list[BatchMatchJobInput] | None = None


class ExtractSkillsRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=60000)
    mode: Literal["resume", "job"] = "resume"


class AnalysisResponse(BaseModel):
    id: str | None = None
    resume_id: str | None = None
    resume_filename: str
    job_id: str | None = None
    job_title: str
    job_company: str
    cosine_similarity: float
    similarity_percentage: float
    required_skill_coverage_pct: float
    overall_skill_coverage_pct: float
    matched_required_skills: list[str]
    matched_optional_skills: list[str]
    missing_required_skills: list[dict[str, Any]]
    missing_optional_skills: list[dict[str, Any]]
    resume_skills: list[dict[str, Any]]
    resume_evidence: list[dict[str, Any]]
    requirement_breakdown: list[dict[str, Any]]
    suggestions: list[dict[str, Any]]
    transparency_notes: list[str]
    interpretation_disclaimer: str
    model_version: str
    model_stage: str
    latency_ms: float
    created_at: str


class BatchMatchItem(BaseModel):
    rank: int
    job_id: str | None = None
    title: str
    company: str
    cosine_similarity: float
    similarity_percentage: float
    required_skill_coverage_pct: float
    matched_required_skills: list[str]
    missing_required_skills: list[str]


class BatchMatchResponse(BaseModel):
    resume_id: str | None = None
    resume_filename: str
    model_version: str
    model_stage: str
    latency_ms: float
    total_jobs: int
    ranked_jobs: list[BatchMatchItem]
    interpretation_disclaimer: str


class ExtractSkillsResponse(BaseModel):
    mode: str
    skills: list[dict[str, Any]]
    required_skills: list[str] = Field(default_factory=list)
    optional_skills: list[str] = Field(default_factory=list)
    total_detected: int


# ---------- Analytics ----------
class AnalyticsOverviewResponse(BaseModel):
    total_resumes: int
    total_jobs: int
    total_analyses: int
    avg_similarity_percentage: float | None = None
    avg_skill_coverage_pct: float | None = None
    top_matched_skills: list[dict[str, Any]]
    top_missing_skills: list[dict[str, Any]]
    recent_analyses: list[dict[str, Any]]
    model_ready: bool
    model_version: str
    model_stage: str
