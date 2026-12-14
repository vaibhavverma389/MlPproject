"""Pydantic v2 schemas for Master Resume, AI Application Studio, Resume Tailoring, Emails, Applications, and Bulk Processing."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


# ---------- 1. Master Resume Profile ----------

class EducationItem(BaseModel):
    id: str = ""
    institution: str = ""
    degree: str = ""
    field_of_study: str = ""
    start_date: str = ""
    end_date: str = ""
    grade_or_gpa: str = ""
    location: str = ""
    highlights: list[str] = Field(default_factory=list)


class SkillItem(BaseModel):
    id: str = ""
    name: str = ""
    category: str = "Technical"
    proficiency: str = ""
    description: str = ""


class ExperienceItem(BaseModel):
    id: str = ""
    company: str = ""
    role: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    is_current: bool = False
    employment_type: str = "Full-time"
    description: str = ""
    bullets: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    id: str = ""
    title: str = ""
    description: str = ""
    bullets: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    live_url: str = ""
    github_url: str = ""
    start_date: str = ""
    end_date: str = ""


class CertificationItem(BaseModel):
    id: str = ""
    name: str = ""
    issuer: str = ""
    issue_date: str = ""
    credential_url: str = ""
    credential_id: str = ""


class AchievementItem(BaseModel):
    id: str = ""
    title: str = ""
    description: str = ""
    date: str = ""
    issuer: str = ""


class CodingProfileItem(BaseModel):
    id: str = ""
    platform: str = ""
    username: str = ""
    url: str = ""
    rating_or_rank: str = ""


class MasterProfilePayload(BaseModel):
    full_name: str = Field(default="", max_length=140)
    email: str = Field(default="", max_length=160)
    mobile_number: str = Field(default="", max_length=40)
    location: str = Field(default="", max_length=140)
    linkedin_url: str = Field(default="", max_length=300)
    github_url: str = Field(default="", max_length=300)
    portfolio_url: str = Field(default="", max_length=300)
    professional_summary_base: str = Field(default="", max_length=3000)
    availability: str = Field(default="", max_length=160)
    candidate_level: Literal["fresher", "experienced"] = "fresher"
    education: list[EducationItem] = Field(default_factory=list)
    technical_skills: list[SkillItem] = Field(default_factory=list)
    work_experience: list[ExperienceItem] = Field(default_factory=list)
    internships: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)
    achievements: list[AchievementItem] = Field(default_factory=list)
    coding_profiles: list[CodingProfileItem] = Field(default_factory=list)
    is_verified: bool = True


class MasterProfileResponse(MasterProfilePayload):
    id: str
    user_id: str
    exists: bool = True
    source_filename: str = ""
    raw_resume_text: str = ""
    verified_at: str | None = None
    created_at: str
    updated_at: str


# ---------- 2 & 3. Job Description Input & Intelligent Analysis ----------

RoleArchetype = Literal["frontend", "backend", "fullstack", "sde", "aiml", "general"]


class JobMetadataExtractRequest(BaseModel):
    job_description: str = Field(..., min_length=15, max_length=40000)


class JobMetadataExtractResponse(BaseModel):
    company_name: str = ""
    job_role: str = ""
    hr_name: str = ""
    hr_email: str = ""
    job_location: str = ""
    external_job_id: str = ""
    job_application_url: str = ""
    experience_required: str = ""
    employment_type: str = ""
    work_mode: str = ""
    role_category: RoleArchetype = "general"


class JobAnalyzeRequest(BaseModel):
    company_name: str = Field(default="", max_length=160)
    job_role: str = Field(default="", max_length=180)
    job_description: str = Field(..., min_length=25, max_length=40000)
    hr_name: str = Field(default="", max_length=140)
    hr_email: str = Field(default="", max_length=160)
    job_location: str = Field(default="", max_length=140)
    external_job_id: str = Field(default="", max_length=100)
    job_application_url: str = Field(default="", max_length=400)
    experience_required: str = Field(default="", max_length=120)
    employment_type: str = Field(default="Full-time", max_length=80)
    work_mode: str = Field(default="", max_length=60)
    additional_instructions: str = Field(default="", max_length=2000)
    save_job: bool = True


class RelevantProjectMatch(BaseModel):
    project_id: str = ""
    title: str
    semantic_alignment_pct: float
    matched_skills: list[str] = Field(default_factory=list)
    reason: str = ""
    live_url: str = ""
    github_url: str = ""


class JobAnalyzeResponse(BaseModel):
    id: str
    job_id: str | None = None
    company_name: str
    job_role: str
    hr_name: str = ""
    hr_email: str = ""
    job_location: str = ""
    external_job_id: str = ""
    job_application_url: str = ""
    experience_required: str = ""
    employment_type: str = ""
    work_mode: str = ""
    additional_instructions: str = ""
    job_description: str
    role_category: RoleArchetype = "general"

    mandatory_technical_skills: list[str] = Field(default_factory=list)
    preferred_technical_skills: list[str] = Field(default_factory=list)
    programming_languages: list[str] = Field(default_factory=list)
    frameworks_and_libraries: list[str] = Field(default_factory=list)
    database_requirements: list[str] = Field(default_factory=list)
    cloud_and_devops_requirements: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    experience_requirements: str = ""
    educational_qualifications: str = ""
    job_responsibilities: list[str] = Field(default_factory=list)
    important_ats_keywords: list[str] = Field(default_factory=list)
    eligibility_requirements: list[str] = Field(default_factory=list)

    cosine_similarity: float
    semantic_similarity_pct: float
    required_skills_coverage_pct: float
    preferred_skills_coverage_pct: float
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    missing_skill_details: list[dict[str, Any]] = Field(default_factory=list)
    relevant_projects: list[RelevantProjectMatch] = Field(default_factory=list)
    eligibility_concerns: list[str] = Field(default_factory=list)
    resume_improvement_suggestions: list[dict[str, Any]] = Field(default_factory=list)

    ai_provider: str = "template_fallback"
    token_usage: dict[str, int] = Field(default_factory=dict)
    model_version: str = ""
    interpretation_disclaimer: str
    created_at: str


# ---------- 4 & 5 & 8. AI Resume Tailoring & Comparison ----------

ResumeTemplateId = Literal["classic_ats", "modern_professional", "minimal_technical"]
PagePreference = Literal["one_page", "two_pages"]
ResumeSectionKey = Literal[
    "professional_summary",
    "technical_skills",
    "experience",
    "selected_projects",
    "education",
    "achievements_certifications",
]


class TailoredResumeContent(BaseModel):
    full_name: str
    email: str = ""
    mobile_number: str = ""
    location: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""
    professional_summary: str = ""
    technical_skills: dict[str, list[str]] = Field(default_factory=dict)
    experience: list[ExperienceItem] = Field(default_factory=list)
    internships: list[ExperienceItem] = Field(default_factory=list)
    selected_projects: list[ProjectItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)
    achievements: list[AchievementItem] = Field(default_factory=list)
    coding_profiles: list[CodingProfileItem] = Field(default_factory=list)


class ResumeChangeItem(BaseModel):
    section: str
    change_type: str
    before: str = ""
    after: str = ""
    reason: str = ""


class ResumeComparisonMetrics(BaseModel):
    original_cosine_similarity: float
    original_similarity_pct: float
    tailored_cosine_similarity: float
    tailored_similarity_pct: float
    similarity_delta_pct: float
    before_required_coverage_pct: float
    after_required_coverage_pct: float
    before_matched_skills: list[str] = Field(default_factory=list)
    after_matched_skills: list[str] = Field(default_factory=list)
    skills_prioritized: list[str] = Field(default_factory=list)
    projects_selected: list[str] = Field(default_factory=list)
    keywords_added: list[str] = Field(default_factory=list)
    content_removed: list[str] = Field(default_factory=list)
    bullet_rewrites: list[ResumeChangeItem] = Field(default_factory=list)
    remaining_skill_gaps: list[str] = Field(default_factory=list)
    model_version: str = ""
    interpretation_disclaimer: str


class TailoredResumeGenerateRequest(BaseModel):
    job_analysis_id: str | None = None
    company_name: str = Field(default="", max_length=160)
    job_role: str = Field(default="", max_length=180)
    job_description: str = Field(default="", max_length=40000)
    hr_name: str = Field(default="", max_length=140)
    hr_email: str = Field(default="", max_length=160)
    job_location: str = Field(default="", max_length=140)
    external_job_id: str = Field(default="", max_length=100)
    job_application_url: str = Field(default="", max_length=400)
    experience_required: str = Field(default="", max_length=120)
    employment_type: str = Field(default="Full-time", max_length=80)
    additional_instructions: str = Field(default="", max_length=2000)
    template_id: ResumeTemplateId = "classic_ats"
    page_preference: PagePreference = "one_page"
    section_order: list[ResumeSectionKey] | None = None
    role_category: RoleArchetype | None = None


class RegenerateSectionRequest(BaseModel):
    tailored_resume_id: str
    section: ResumeSectionKey
    instruction: str = Field(default="", max_length=1000)


class TailoredResumeUpdateRequest(BaseModel):
    template_id: ResumeTemplateId | None = None
    page_preference: PagePreference | None = None
    section_order: list[ResumeSectionKey] | None = None
    content: TailoredResumeContent | None = None


class TailoredResumeResponse(BaseModel):
    id: str
    user_id: str
    job_analysis_id: str | None = None
    application_id: str | None = None
    company_name: str
    job_role: str
    role_category: RoleArchetype = "general"
    version: int = 1
    filename_base: str
    template_id: ResumeTemplateId = "classic_ats"
    page_preference: PagePreference = "one_page"
    section_order: list[ResumeSectionKey]
    content: TailoredResumeContent
    comparison: ResumeComparisonMetrics
    truthfulness_notes: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    eligibility_concerns: list[str] = Field(default_factory=list)
    ai_provider: str = "template_fallback"
    token_usage: dict[str, int] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class TailoredResumeListResponse(BaseModel):
    items: list[TailoredResumeResponse]
    total: int


# ---------- 6 & 7 & 10. Personalized Emails & Outreach ----------

EmailVariationKey = Literal["short_direct", "professional_detailed", "personalized_cold"]


class EmailVariations(BaseModel):
    short_direct: str = ""
    professional_detailed: str = ""
    personalized_cold: str = ""


class OutreachMessages(BaseModel):
    linkedin_connection_request: str = ""
    linkedin_hr_dm: str = ""
    employee_referral_request: str = ""
    whatsapp_message: str = ""
    follow_up_email: str = ""
    interview_availability_reply: str = ""
    thank_you_email: str = ""


class EmailGenerateRequest(BaseModel):
    tailored_resume_id: str
    hr_name: str = Field(default="", max_length=140)
    hr_email: str = Field(default="", max_length=160)
    additional_instructions: str = Field(default="", max_length=2000)
    preferred_variation: EmailVariationKey = "professional_detailed"


class EmailRegenerateRequest(BaseModel):
    variation: EmailVariationKey | None = None
    instruction: str = Field(default="", max_length=1000)


class EmailUpdateRequest(BaseModel):
    hr_name: str | None = Field(default=None, max_length=140)
    hr_email: str | None = Field(default=None, max_length=160)
    selected_subject: str | None = Field(default=None, max_length=240)
    selected_variation: EmailVariationKey | None = None
    email_body: str | None = Field(default=None, max_length=10000)
    variations: EmailVariations | None = None
    outreach_messages: OutreachMessages | None = None


class EmailApproveSendRequest(BaseModel):
    approved: bool = False
    recipient_email: EmailStr | None = None
    subject: str | None = Field(default=None, max_length=240)
    body: str | None = Field(default=None, max_length=10000)
    confirm_resume_id: str | None = None
    attachment_format: Literal["pdf", "docx"] = "pdf"
    allow_duplicate: bool = False
    idempotency_key: str | None = Field(default=None, max_length=120)


class EmailDraftResponse(BaseModel):
    id: str
    user_id: str
    application_id: str | None = None
    tailored_resume_id: str
    job_analysis_id: str | None = None
    company_name: str
    job_role: str
    hr_name: str = ""
    hr_email: str = ""
    attachment_filename: str
    subject_options: list[str] = Field(default_factory=list)
    selected_subject: str
    selected_variation: EmailVariationKey = "professional_detailed"
    email_body: str
    word_count: int = 0
    variations: EmailVariations
    outreach_messages: OutreachMessages
    status: Literal["draft", "pending_approval", "sent", "failed"] = "pending_approval"
    delivery_status: str = "not_sent"
    provider_message_id: str | None = None
    last_error: str | None = None
    attempts: int = 0
    sent_at: str | None = None
    ai_provider: str = "template_fallback"
    token_usage: dict[str, int] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class EmailDraftListResponse(BaseModel):
    items: list[EmailDraftResponse]
    total: int


# ---------- 9. Application Tracker ----------

ApplicationStatus = Literal[
    "draft",
    "pending_approval",
    "applied",
    "interview_scheduled",
    "rejected",
    "offer_received",
]


class ApplicationSummaryCards(BaseModel):
    total_jobs_analyzed: int = 0
    resumes_generated: int = 0
    emails_generated: int = 0
    pending_approval: int = 0
    applications_sent: int = 0
    interviews_scheduled: int = 0
    applications_rejected: int = 0
    offers_received: int = 0


class ApplicationItemResponse(BaseModel):
    id: str
    user_id: str
    company_name: str
    job_role: str
    job_location: str = ""
    employment_type: str = ""
    external_job_id: str = ""
    job_application_url: str = ""
    hr_name: str = ""
    hr_email: str = ""
    job_analysis_id: str | None = None
    tailored_resume_id: str | None = None
    email_draft_id: str | None = None
    match_score: float = 0.0
    required_skill_coverage_pct: float = 0.0
    resume_version: int = 1
    resume_filename: str = ""
    email_subject: str = ""
    email_status: str = "pending_approval"
    application_status: ApplicationStatus = "pending_approval"
    application_date: str
    follow_up_date: str | None = None
    sent_at: str | None = None
    notes: str = ""
    created_at: str
    updated_at: str


class ApplicationListResponse(BaseModel):
    summary: ApplicationSummaryCards
    items: list[ApplicationItemResponse]
    total: int
    page: int
    page_size: int


class ApplicationUpdateRequest(BaseModel):
    hr_name: str | None = Field(default=None, max_length=140)
    hr_email: str | None = Field(default=None, max_length=160)
    application_status: ApplicationStatus | None = None
    follow_up_date: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=4000)


# ---------- 11. Bulk Processing ----------

class BulkRowResult(BaseModel):
    row_number: int
    company_name: str
    job_role: str
    hr_email: str = ""
    status: Literal["pending", "completed", "failed"] = "pending"
    match_score: float | None = None
    required_skill_coverage_pct: float | None = None
    job_analysis_id: str | None = None
    tailored_resume_id: str | None = None
    email_draft_id: str | None = None
    application_id: str | None = None
    resume_filename: str = ""
    error: str | None = None


class BulkJobStatusResponse(BaseModel):
    id: str
    filename: str
    status: Literal["queued", "processing", "completed", "completed_with_errors", "failed"]
    total_rows: int
    processed_rows: int
    succeeded_rows: int
    failed_rows: int
    rows: list[BulkRowResult] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


# ---------- 13. Gemini Structured Output Schema ----------

class GeminiApplicationPackage(BaseModel):
    company: str = ""
    job_role: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    programming_languages: list[str] = Field(default_factory=list)
    frameworks_and_libraries: list[str] = Field(default_factory=list)
    database_requirements: list[str] = Field(default_factory=list)
    cloud_and_devops_requirements: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    experience_requirements: str = ""
    educational_qualifications: str = ""
    job_responsibilities: list[str] = Field(default_factory=list)
    important_ats_keywords: list[str] = Field(default_factory=list)
    eligibility_requirements: list[str] = Field(default_factory=list)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    professional_summary: str = ""
    technical_skills: dict[str, list[str]] = Field(default_factory=dict)
    selected_projects: list[dict[str, Any]] = Field(default_factory=list)
    experience: list[dict[str, Any]] = Field(default_factory=list)
    education: list[dict[str, Any]] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    email_subjects: list[str] = Field(default_factory=list)
    email_body: str = ""
    email_variations: dict[str, str] = Field(default_factory=dict)
    linkedin_message: str = ""
    linkedin_hr_dm: str = ""
    employee_referral_request: str = ""
    whatsapp_message: str = ""
    follow_up_email: str = ""
    interview_availability_reply: str = ""
    thank_you_email: str = ""
    resume_changes: list[dict[str, Any]] = Field(default_factory=list)
    eligibility_concerns: list[str] = Field(default_factory=list)


# ---------- Email Provider Settings ----------

class EmailSettingsUpdateRequest(BaseModel):
    provider: Literal["smtp", "gmail_oauth"] = "smtp"
    smtp_host: str = Field(default="", max_length=200)
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = Field(default="", max_length=200)
    smtp_password: str | None = Field(default=None, max_length=300)
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    from_email: str = Field(default="", max_length=200)
    from_name: str = Field(default="", max_length=140)
    gmail_sender_email: str = Field(default="", max_length=200)
    gmail_refresh_token: str | None = Field(default=None, max_length=1000)


class EmailSettingsResponse(BaseModel):
    provider: Literal["smtp", "gmail_oauth"] = "smtp"
    configured: bool = False
    source: Literal["user", "environment", "none"] = "none"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    has_smtp_password: bool = False
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    from_email: str = ""
    from_name: str = ""
    gmail_sender_email: str = ""
    has_gmail_refresh_token: bool = False
