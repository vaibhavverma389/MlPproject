"""Shared application studio orchestration logic for single and bulk pipelines."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import Settings
from backend.app.schemas.application_studio import (
    EmailDraftResponse,
    EmailVariations,
    OutreachMessages,
    PagePreference,
    ResumeSectionKey,
    ResumeTemplateId,
    TailoredResumeResponse,
)
from backend.app.services.ai_service import ai_service
from backend.app.services.email_sender import normalize_company_key
from backend.app.services.jd_analyzer import analyze_jd_against_profile, detect_role_archetype, extract_jd_metadata
from backend.app.services.truthfulness import (
    build_verified_tailored_resume,
    compute_before_after_comparison,
    sanitize_resume_filename,
)
from ml.inference.predictor import ResumeMatchPredictor
from ml.inference.skill_extractor import partition_job_skills
from ml.preprocessing.text_cleaner import normalize_text


async def run_jd_analysis_pipeline(
    *,
    db: AsyncIOMotorDatabase,
    settings: Settings,
    predictor: ResumeMatchPredictor,
    user_id: str,
    profile: dict[str, Any],
    company_name: str,
    job_role: str,
    job_description: str,
    hr_name: str = "",
    hr_email: str = "",
    job_location: str = "",
    external_job_id: str = "",
    job_application_url: str = "",
    experience_required: str = "",
    employment_type: str = "Full-time",
    work_mode: str = "",
    additional_instructions: str = "",
    save_job: bool = True,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Analyze a JD against Master Profile, optionally persist to jobs, and store job_analyses record."""
    clean_jd = normalize_text(job_description, preserve_newlines=True)
    extracted_meta = extract_jd_metadata(clean_jd)

    final_company = (company_name or extracted_meta.company_name or "Target Company").strip()
    final_role = (job_role or extracted_meta.job_role or "Software Engineer").strip()
    final_hr_name = (hr_name or extracted_meta.hr_name).strip()
    final_hr_email = (hr_email or extracted_meta.hr_email).strip()
    final_location = (job_location or extracted_meta.job_location or "Remote / Hybrid").strip()
    final_ext_id = (external_job_id or extracted_meta.external_job_id).strip()
    final_url = (job_application_url or extracted_meta.job_application_url).strip()
    final_exp = (experience_required or extracted_meta.experience_required).strip()
    final_emp_type = (employment_type or extracted_meta.employment_type or "Full-time").strip()
    final_work_mode = (work_mode or extracted_meta.work_mode).strip()

    ai_pkg, token_usage, provider = await ai_service.generate_application_package(
        settings=settings,
        db=db,
        user_id=user_id,
        profile=profile,
        company_name=final_company,
        job_role=final_role,
        job_description=clean_jd,
        hr_name=final_hr_name,
        additional_instructions=additional_instructions,
        predictor=predictor,
    )

    ai_insights = {
        "required_skills": ai_pkg.required_skills,
        "preferred_skills": ai_pkg.preferred_skills,
        "programming_languages": ai_pkg.programming_languages,
        "frameworks_and_libraries": ai_pkg.frameworks_and_libraries,
        "database_requirements": ai_pkg.database_requirements,
        "cloud_and_devops_requirements": ai_pkg.cloud_and_devops_requirements,
        "soft_skills": ai_pkg.soft_skills,
        "experience_requirements": ai_pkg.experience_requirements,
        "educational_qualifications": ai_pkg.educational_qualifications,
        "job_responsibilities": ai_pkg.job_responsibilities,
        "important_ats_keywords": ai_pkg.important_ats_keywords,
        "eligibility_requirements": ai_pkg.eligibility_requirements,
        "eligibility_concerns": ai_pkg.eligibility_concerns,
    }

    analysis_metrics = analyze_jd_against_profile(
        predictor=predictor,
        profile=profile,
        job_description=clean_jd,
        company_name=final_company,
        job_role=final_role,
        experience_required=final_exp,
        ai_jd_insights=ai_insights if provider.startswith("gemini") else None,
    )

    now = datetime.now(timezone.utc).isoformat()
    saved_job_id: str | None = None
    if save_job:
        req_skills, opt_skills, _ = partition_job_skills(clean_jd)
        saved_job_id = uuid.uuid4().hex
        await db["jobs"].insert_one(
            {
                "id": saved_job_id,
                "user_id": user_id,
                "title": final_role,
                "company": final_company,
                "location": final_location,
                "employment_type": final_emp_type,
                "description": clean_jd,
                "required_skills": req_skills,
                "optional_skills": opt_skills,
                "created_at": now,
                "updated_at": now,
            }
        )

    analysis_id = uuid.uuid4().hex
    doc: dict[str, Any] = {
        "id": analysis_id,
        "user_id": user_id,
        "job_id": saved_job_id,
        "company_name": final_company,
        "job_role": final_role,
        "hr_name": final_hr_name,
        "hr_email": final_hr_email,
        "job_location": final_location,
        "external_job_id": final_ext_id,
        "job_application_url": final_url,
        "experience_required": final_exp,
        "employment_type": final_emp_type,
        "work_mode": final_work_mode,
        "additional_instructions": additional_instructions.strip(),
        "job_description": clean_jd,
        **analysis_metrics,
        "ai_provider": provider,
        "token_usage": token_usage,
        "created_at": now,
        "_cached_ai_package": ai_pkg.model_dump(),
    }
    await db["job_analyses"].insert_one({**doc})
    return doc, ai_pkg.model_dump()


async def run_tailored_resume_pipeline(
    *,
    db: AsyncIOMotorDatabase,
    settings: Settings,
    predictor: ResumeMatchPredictor,
    user_id: str,
    profile: dict[str, Any],
    job_analysis_doc: dict[str, Any],
    template_id: ResumeTemplateId = "classic_ats",
    page_preference: PagePreference = "one_page",
    section_order: list[ResumeSectionKey] | None = None,
    role_category_override: str | None = None,
) -> dict[str, Any]:
    """Generate a company-specific verified tailored resume + linked application draft (never mutates Master Profile)."""
    company_name = str(job_analysis_doc.get("company_name") or "Company")
    job_role = str(job_analysis_doc.get("job_role") or "Role")
    job_description = str(job_analysis_doc.get("job_description") or "")
    hr_name = str(job_analysis_doc.get("hr_name") or "")
    hr_email = str(job_analysis_doc.get("hr_email") or "")
    additional_instructions = str(job_analysis_doc.get("additional_instructions") or "")

    role_cat = role_category_override or job_analysis_doc.get("role_category") or detect_role_archetype(job_role, job_description)

    cached_pkg = job_analysis_doc.get("_cached_ai_package")
    if cached_pkg:
        from backend.app.schemas.application_studio import GeminiApplicationPackage
        ai_pkg = GeminiApplicationPackage.model_validate(cached_pkg)
        token_usage = dict(job_analysis_doc.get("token_usage", {}))
        provider = str(job_analysis_doc.get("ai_provider", "template_fallback"))
    else:
        ai_pkg, token_usage, provider = await ai_service.generate_application_package(
            settings=settings,
            db=db,
            user_id=user_id,
            profile=profile,
            company_name=company_name,
            job_role=job_role,
            job_description=job_description,
            hr_name=hr_name,
            additional_instructions=additional_instructions,
            predictor=predictor,
        )

    content, resolved_order, bullet_rewrites, content_removed, skills_prioritized, truthfulness_notes = build_verified_tailored_resume(
        profile=profile,
        ai_pkg=ai_pkg,
        job_description=job_description,
        company_name=company_name,
        job_role=job_role,
        role_category=role_cat,
        section_order=section_order,
        predictor=predictor,
    )

    comparison = compute_before_after_comparison(
        predictor=predictor,
        profile=profile,
        tailored_content=content,
        job_description=job_description,
        skills_prioritized=skills_prioritized,
        content_removed=content_removed,
        bullet_rewrites=bullet_rewrites,
    )

    company_key = normalize_company_key(company_name)
    role_key = normalize_company_key(job_role)
    existing_count = await db["tailored_resumes"].count_documents(
        {"user_id": user_id, "company_key": company_key, "job_role_key": role_key}
    )
    version = existing_count + 1
    filename_base = sanitize_resume_filename(str(profile.get("full_name") or "Candidate"), company_name, job_role)

    now = datetime.now(timezone.utc).isoformat()
    resume_id = uuid.uuid4().hex
    application_id = uuid.uuid4().hex

    resume_doc: dict[str, Any] = {
        "id": resume_id,
        "user_id": user_id,
        "job_analysis_id": str(job_analysis_doc.get("id", "")),
        "application_id": application_id,
        "company_name": company_name,
        "company_key": company_key,
        "job_role": job_role,
        "job_role_key": role_key,
        "job_description": job_description,
        "role_category": role_cat,
        "version": version,
        "filename_base": filename_base,
        "template_id": template_id,
        "page_preference": page_preference,
        "section_order": resolved_order,
        "content": content.model_dump(),
        "comparison": comparison.model_dump(),
        "truthfulness_notes": truthfulness_notes,
        "missing_skills": list(job_analysis_doc.get("missing_skills", [])),
        "eligibility_concerns": list(job_analysis_doc.get("eligibility_concerns", [])),
        "ai_provider": provider,
        "token_usage": token_usage,
        "created_at": now,
        "updated_at": now,
    }
    await db["tailored_resumes"].insert_one({**resume_doc})

    # Create application tracker entry (never auto-sent!)
    app_doc: dict[str, Any] = {
        "id": application_id,
        "user_id": user_id,
        "company_name": company_name,
        "job_role": job_role,
        "job_location": str(job_analysis_doc.get("job_location", "")),
        "employment_type": str(job_analysis_doc.get("employment_type", "Full-time")),
        "external_job_id": str(job_analysis_doc.get("external_job_id", "")),
        "job_application_url": str(job_analysis_doc.get("job_application_url", "")),
        "hr_name": hr_name,
        "hr_email": hr_email,
        "job_analysis_id": str(job_analysis_doc.get("id", "")),
        "tailored_resume_id": resume_id,
        "email_draft_id": None,
        "match_score": comparison.tailored_similarity_pct,
        "required_skill_coverage_pct": comparison.after_required_coverage_pct,
        "resume_version": version,
        "resume_filename": f"{filename_base}.pdf",
        "email_subject": "",
        "email_status": "pending_approval",
        "application_status": "pending_approval",
        "application_date": now,
        "follow_up_date": None,
        "sent_at": None,
        "notes": "",
        "created_at": now,
        "updated_at": now,
    }
    await db["applications"].insert_one({**app_doc})

    return resume_doc


async def run_email_generation_pipeline(
    *,
    db: AsyncIOMotorDatabase,
    settings: Settings,
    predictor: ResumeMatchPredictor | None,
    user_id: str,
    profile: dict[str, Any],
    tailored_resume_doc: dict[str, Any],
    hr_name: str = "",
    hr_email: str = "",
    additional_instructions: str = "",
    preferred_variation: str = "professional_detailed",
) -> dict[str, Any]:
    """Generate personalized HR email + variations + LinkedIn/WhatsApp outreach drafts (never auto-sent)."""
    company_name = str(tailored_resume_doc.get("company_name") or "")
    job_role = str(tailored_resume_doc.get("job_role") or "")
    job_description = str(tailored_resume_doc.get("job_description") or "")
    job_analysis_id = tailored_resume_doc.get("job_analysis_id")

    final_hr_name = hr_name.strip()
    final_hr_email = hr_email.strip()
    if job_analysis_id and (not final_hr_name or not final_hr_email):
        ja = await db["job_analyses"].find_one({"id": str(job_analysis_id), "user_id": user_id})
        if ja:
            final_hr_name = final_hr_name or str(ja.get("hr_name", ""))
            final_hr_email = final_hr_email or str(ja.get("hr_email", ""))

    ai_pkg, token_usage, provider = await ai_service.generate_application_package(
        settings=settings,
        db=db,
        user_id=user_id,
        profile=profile,
        company_name=company_name,
        job_role=job_role,
        job_description=job_description,
        hr_name=final_hr_name,
        additional_instructions=additional_instructions,
        predictor=predictor,
    )

    variations = EmailVariations(
        short_direct=ai_pkg.email_variations.get("short_direct") or ai_pkg.email_body,
        professional_detailed=ai_pkg.email_variations.get("professional_detailed") or ai_pkg.email_body,
        personalized_cold=ai_pkg.email_variations.get("personalized_cold") or ai_pkg.email_body,
    )
    active_body = getattr(variations, preferred_variation, None) or variations.professional_detailed or ai_pkg.email_body
    subject_options = ai_pkg.email_subjects or [
        f"Application for {job_role} | {profile.get('full_name', 'Candidate')}",
        f"{job_role} Application – {profile.get('full_name', 'Candidate')}",
        f"Application for {job_role} at {company_name}",
    ]
    selected_subject = subject_options[0]

    outreach = OutreachMessages(
        linkedin_connection_request=ai_pkg.linkedin_message,
        linkedin_hr_dm=ai_pkg.linkedin_hr_dm,
        employee_referral_request=ai_pkg.employee_referral_request,
        whatsapp_message=ai_pkg.whatsapp_message,
        follow_up_email=ai_pkg.follow_up_email,
        interview_availability_reply=ai_pkg.interview_availability_reply,
        thank_you_email=ai_pkg.thank_you_email,
    )

    now = datetime.now(timezone.utc).isoformat()
    email_id = uuid.uuid4().hex
    attachment_filename = f"{tailored_resume_doc['filename_base']}.pdf"
    app_id = tailored_resume_doc.get("application_id")

    email_doc: dict[str, Any] = {
        "id": email_id,
        "user_id": user_id,
        "application_id": app_id,
        "tailored_resume_id": str(tailored_resume_doc["id"]),
        "job_analysis_id": job_analysis_id,
        "company_name": company_name,
        "job_role": job_role,
        "hr_name": final_hr_name,
        "hr_email": final_hr_email,
        "attachment_filename": attachment_filename,
        "subject_options": subject_options[:3],
        "selected_subject": selected_subject,
        "selected_variation": preferred_variation,
        "email_body": active_body,
        "word_count": len(active_body.split()),
        "variations": variations.model_dump(),
        "outreach_messages": outreach.model_dump(),
        "status": "pending_approval",
        "delivery_status": "not_sent",
        "provider_message_id": None,
        "last_error": None,
        "attempts": 0,
        "sent_at": None,
        "ai_provider": provider,
        "token_usage": token_usage,
        "created_at": now,
        "updated_at": now,
    }
    await db["email_drafts"].insert_one({**email_doc})

    if app_id:
        await db["applications"].update_one(
            {"id": str(app_id), "user_id": user_id},
            {
                "$set": {
                    "email_draft_id": email_id,
                    "email_subject": selected_subject,
                    "email_status": "pending_approval",
                    "hr_name": final_hr_name,
                    "hr_email": final_hr_email,
                    "updated_at": now,
                }
            },
        )

    return email_doc


def to_tailored_resume_response(doc: dict[str, Any]) -> TailoredResumeResponse:
    return TailoredResumeResponse(
        id=str(doc["id"]),
        user_id=str(doc["user_id"]),
        job_analysis_id=doc.get("job_analysis_id"),
        application_id=doc.get("application_id"),
        company_name=str(doc["company_name"]),
        job_role=str(doc["job_role"]),
        role_category=doc.get("role_category", "general"),
        version=int(doc.get("version", 1)),
        filename_base=str(doc["filename_base"]),
        template_id=doc.get("template_id", "classic_ats"),
        page_preference=doc.get("page_preference", "one_page"),
        section_order=doc.get("section_order", []),
        content=doc["content"],
        comparison=doc["comparison"],
        truthfulness_notes=list(doc.get("truthfulness_notes", [])),
        missing_skills=list(doc.get("missing_skills", [])),
        eligibility_concerns=list(doc.get("eligibility_concerns", [])),
        ai_provider=str(doc.get("ai_provider", "template_fallback")),
        token_usage=dict(doc.get("token_usage", {})),
        created_at=str(doc["created_at"]),
        updated_at=str(doc["updated_at"]),
    )


def to_email_draft_response(doc: dict[str, Any]) -> EmailDraftResponse:
    body = str(doc.get("email_body", ""))
    return EmailDraftResponse(
        id=str(doc["id"]),
        user_id=str(doc["user_id"]),
        application_id=doc.get("application_id"),
        tailored_resume_id=str(doc["tailored_resume_id"]),
        job_analysis_id=doc.get("job_analysis_id"),
        company_name=str(doc["company_name"]),
        job_role=str(doc["job_role"]),
        hr_name=str(doc.get("hr_name", "")),
        hr_email=str(doc.get("hr_email", "")),
        attachment_filename=str(doc["attachment_filename"]),
        subject_options=list(doc.get("subject_options", [])),
        selected_subject=str(doc.get("selected_subject", "")),
        selected_variation=doc.get("selected_variation", "professional_detailed"),
        email_body=body,
        word_count=int(doc.get("word_count") or len(body.split())),
        variations=doc["variations"],
        outreach_messages=doc["outreach_messages"],
        status=doc.get("status", "pending_approval"),
        delivery_status=str(doc.get("delivery_status", "not_sent")),
        provider_message_id=doc.get("provider_message_id"),
        last_error=doc.get("last_error"),
        attempts=int(doc.get("attempts", 0)),
        sent_at=doc.get("sent_at"),
        ai_provider=str(doc.get("ai_provider", "template_fallback")),
        token_usage=dict(doc.get("token_usage", {})),
        created_at=str(doc["created_at"]),
        updated_at=str(doc["updated_at"]),
    )
