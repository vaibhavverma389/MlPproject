"""Personalized HR email generation, outreach drafts, provider settings, and approval-gated sending."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.ml.engine import ml_engine
from backend.app.schemas.application_studio import (
    EmailApproveSendRequest,
    EmailDraftListResponse,
    EmailDraftResponse,
    EmailGenerateRequest,
    EmailRegenerateRequest,
    EmailSettingsResponse,
    EmailSettingsUpdateRequest,
    EmailUpdateRequest,
)
from backend.app.services.email_sender import (
    EmailAttachmentMismatchError,
    EmailConfigError,
    EmailDuplicateError,
    EmailRateLimitError,
    check_rate_and_duplicates,
    deliver_approved_email,
    encrypt_secret,
    resolve_effective_email_config,
    validate_recipient_email,
    verify_resume_attachment_match,
)
from backend.app.services.resume_generator import generate_ats_resume_docx, generate_ats_resume_pdf
from backend.app.services.studio_pipeline import run_email_generation_pipeline, to_email_draft_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/emails", tags=["Emails & Outreach"])


@router.get("", response_model=EmailDraftListResponse)
async def list_email_drafts(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailDraftListResponse:
    docs = (
        await db["email_drafts"]
        .find({"user_id": str(current_user["id"])})
        .sort("created_at", -1)
        .to_list(length=200)
    )
    return EmailDraftListResponse(items=[to_email_draft_response(d) for d in docs], total=len(docs))


@router.get("/settings/provider", response_model=EmailSettingsResponse)
async def get_email_provider_settings(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailSettingsResponse:
    settings = get_settings()
    cfg = await resolve_effective_email_config(db, str(current_user["id"]), settings)
    return EmailSettingsResponse(
        provider=cfg.get("provider", "smtp"),
        configured=bool(cfg.get("configured")),
        source=cfg.get("source", "none"),
        smtp_host=str(cfg.get("smtp_host", "")),
        smtp_port=int(cfg.get("smtp_port", 587)),
        smtp_username=str(cfg.get("smtp_username", "")),
        has_smtp_password=bool(cfg.get("has_smtp_password", False)),
        smtp_use_tls=bool(cfg.get("smtp_use_tls", True)),
        smtp_use_ssl=bool(cfg.get("smtp_use_ssl", False)),
        from_email=str(cfg.get("from_email", "")),
        from_name=str(cfg.get("from_name", "")),
        gmail_sender_email=str(cfg.get("gmail_sender_email", "")),
        has_gmail_refresh_token=bool(cfg.get("has_gmail_refresh_token", False)),
    )


@router.put("/settings/provider", response_model=EmailSettingsResponse)
async def update_email_provider_settings(
    payload: EmailSettingsUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailSettingsResponse:
    settings = get_settings()
    user_id = str(current_user["id"])
    existing = await db["email_settings"].find_one({"user_id": user_id}) or {}
    now = datetime.now(timezone.utc).isoformat()

    smtp_password_enc = existing.get("smtp_password_enc", "")
    if payload.smtp_password is not None:
        smtp_password_enc = encrypt_secret(payload.smtp_password, settings) if payload.smtp_password else ""

    gmail_refresh_enc = existing.get("gmail_refresh_token_enc", "")
    if payload.gmail_refresh_token is not None:
        gmail_refresh_enc = encrypt_secret(payload.gmail_refresh_token, settings) if payload.gmail_refresh_token else ""

    doc: dict[str, Any] = {
        "user_id": user_id,
        "provider": payload.provider,
        "smtp_host": payload.smtp_host.strip(),
        "smtp_port": payload.smtp_port,
        "smtp_username": payload.smtp_username.strip(),
        "smtp_password_enc": smtp_password_enc,
        "smtp_use_tls": payload.smtp_use_tls,
        "smtp_use_ssl": payload.smtp_use_ssl,
        "from_email": payload.from_email.strip(),
        "from_name": payload.from_name.strip() or str(current_user.get("full_name", "")),
        "gmail_sender_email": payload.gmail_sender_email.strip(),
        "gmail_refresh_token_enc": gmail_refresh_enc,
        "updated_at": now,
    }
    await db["email_settings"].update_one({"user_id": user_id}, {"$set": doc}, upsert=True)
    return await get_email_provider_settings(current_user=current_user, db=db)


@router.post("/generate", response_model=EmailDraftResponse, status_code=status.HTTP_201_CREATED)
async def generate_email_draft(
    payload: EmailGenerateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailDraftResponse:
    user_id = str(current_user["id"])
    tailored_resume = await db["tailored_resumes"].find_one({"id": payload.tailored_resume_id, "user_id": user_id})
    if not tailored_resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found.")

    profile = await db["master_profiles"].find_one({"user_id": user_id})
    if not profile:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Master Resume profile not found.")

    settings = get_settings()
    predictor = ml_engine.predictor if ml_engine.is_ready else None
    doc = await run_email_generation_pipeline(
        db=db,
        settings=settings,
        predictor=predictor,
        user_id=user_id,
        profile=profile,
        tailored_resume_doc=tailored_resume,
        hr_name=payload.hr_name,
        hr_email=payload.hr_email,
        additional_instructions=payload.additional_instructions,
        preferred_variation=payload.preferred_variation,
    )
    return to_email_draft_response(doc)


@router.get("/{email_id}", response_model=EmailDraftResponse)
async def get_email_draft(
    email_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailDraftResponse:
    doc = await db["email_drafts"].find_one({"id": email_id, "user_id": str(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email draft not found.")
    return to_email_draft_response(doc)


@router.post("/{email_id}/regenerate", response_model=EmailDraftResponse)
async def regenerate_email_draft(
    email_id: str,
    payload: EmailRegenerateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailDraftResponse:
    user_id = str(current_user["id"])
    existing = await db["email_drafts"].find_one({"id": email_id, "user_id": user_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email draft not found.")
    if existing.get("status") == "sent":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot overwrite an email draft that has already been sent.",
        )

    tailored_resume = await db["tailored_resumes"].find_one(
        {"id": str(existing["tailored_resume_id"]), "user_id": user_id}
    )
    profile = await db["master_profiles"].find_one({"user_id": user_id})
    if not tailored_resume or not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked tailored resume or Master Profile missing.")

    settings = get_settings()
    predictor = ml_engine.predictor if ml_engine.is_ready else None
    regen_doc = await run_email_generation_pipeline(
        db=db,
        settings=settings,
        predictor=predictor,
        user_id=user_id,
        profile=profile,
        tailored_resume_doc=tailored_resume,
        hr_name=str(existing.get("hr_name", "")),
        hr_email=str(existing.get("hr_email", "")),
        additional_instructions=payload.instruction,
        preferred_variation=payload.variation or existing.get("selected_variation", "professional_detailed"),
    )
    # Preserve original email_id so callers inspecting this draft keep a stable reference
    await db["email_drafts"].delete_one({"id": regen_doc["id"], "user_id": user_id})
    regen_doc["id"] = email_id
    regen_doc["created_at"] = existing["created_at"]
    await db["email_drafts"].update_one({"id": email_id, "user_id": user_id}, {"$set": regen_doc})

    if existing.get("application_id"):
        await db["applications"].update_one(
            {"id": str(existing["application_id"]), "user_id": user_id},
            {
                "$set": {
                    "email_draft_id": email_id,
                    "email_subject": regen_doc["selected_subject"],
                    "email_status": "pending_approval",
                    "updated_at": regen_doc["updated_at"],
                }
            },
        )
    return to_email_draft_response(regen_doc)


@router.put("/{email_id}", response_model=EmailDraftResponse)
async def update_email_draft(
    email_id: str,
    payload: EmailUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailDraftResponse:
    user_id = str(current_user["id"])
    doc = await db["email_drafts"].find_one({"id": email_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email draft not found.")
    if doc.get("status") == "sent":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sent emails cannot be modified.")

    now = datetime.now(timezone.utc).isoformat()
    updates: dict[str, Any] = {"updated_at": now}
    if payload.hr_name is not None:
        updates["hr_name"] = payload.hr_name.strip()
    if payload.hr_email is not None:
        updates["hr_email"] = payload.hr_email.strip()
    if payload.selected_subject is not None:
        updates["selected_subject"] = payload.selected_subject.strip()
    if payload.selected_variation is not None:
        updates["selected_variation"] = payload.selected_variation
    if payload.variations is not None:
        updates["variations"] = payload.variations.model_dump()
    if payload.email_body is not None:
        body = payload.email_body.strip()
        updates["email_body"] = body
        updates["word_count"] = len(body.split())
    if payload.outreach_messages is not None:
        updates["outreach_messages"] = payload.outreach_messages.model_dump()

    await db["email_drafts"].update_one({"id": email_id, "user_id": user_id}, {"$set": updates})
    if doc.get("application_id"):
        app_updates: dict[str, Any] = {"updated_at": now}
        if "hr_name" in updates:
            app_updates["hr_name"] = updates["hr_name"]
        if "hr_email" in updates:
            app_updates["hr_email"] = updates["hr_email"]
        if "selected_subject" in updates:
            app_updates["email_subject"] = updates["selected_subject"]
        await db["applications"].update_one({"id": str(doc["application_id"]), "user_id": user_id}, {"$set": app_updates})

    return to_email_draft_response({**doc, **updates})


@router.post("/{email_id}/approve-and-send", response_model=EmailDraftResponse)
async def approve_and_send_email(
    email_id: str,
    payload: EmailApproveSendRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailDraftResponse:
    """Explicitly approve and send an HR email with the matching company-specific tailored resume attached."""
    if not payload.approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user approval (approved=true) is required before sending any email.",
        )

    user_id = str(current_user["id"])
    draft = await db["email_drafts"].find_one({"id": email_id, "user_id": user_id})
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email draft not found.")

    if draft.get("status") == "sent":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email draft has already been sent. Duplicate sends are blocked.",
        )

    raw_recipient = str(payload.recipient_email or draft.get("hr_email") or "")
    try:
        recipient = validate_recipient_email(raw_recipient)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    subject = (payload.subject or draft.get("selected_subject") or "").strip()
    body = (payload.body or draft.get("email_body") or "").strip()
    if not subject or not body:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email subject and body cannot be empty.")

    tailored_resume = await db["tailored_resumes"].find_one(
        {"id": str(draft["tailored_resume_id"]), "user_id": user_id}
    )
    try:
        verify_resume_attachment_match(
            email_draft=draft,
            tailored_resume=tailored_resume,
            confirm_resume_id=payload.confirm_resume_id,
        )
    except EmailAttachmentMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    assert tailored_resume is not None
    settings = get_settings()
    try:
        dedupe_key = await check_rate_and_duplicates(
            db,
            user_id=user_id,
            recipient_email=recipient,
            company_name=str(draft["company_name"]),
            job_role=str(draft["job_role"]),
            settings=settings,
            allow_duplicate=payload.allow_duplicate,
            idempotency_key=payload.idempotency_key,
        )
    except EmailRateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except EmailDuplicateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    if payload.attachment_format == "docx":
        attachment_bytes = generate_ats_resume_docx(
            tailored_resume["content"],
            template_id=tailored_resume.get("template_id", "classic_ats"),
            section_order=tailored_resume.get("section_order"),
        )
        attachment_filename = f"{tailored_resume['filename_base']}.docx"
        attachment_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        attachment_bytes = generate_ats_resume_pdf(
            tailored_resume["content"],
            template_id=tailored_resume.get("template_id", "classic_ats"),
            page_preference=tailored_resume.get("page_preference", "one_page"),
            section_order=tailored_resume.get("section_order"),
        )
        attachment_filename = f"{tailored_resume['filename_base']}.pdf"
        attachment_mime = "application/pdf"

    cfg = await resolve_effective_email_config(db, user_id, settings)
    now = datetime.now(timezone.utc).isoformat()
    attempts = int(draft.get("attempts", 0)) + 1

    try:
        provider_msg_id, delivery_status = await deliver_approved_email(
            cfg=cfg,
            to_email=recipient,
            subject=subject,
            body=body,
            attachment_bytes=attachment_bytes,
            attachment_filename=attachment_filename,
            attachment_mime=attachment_mime,
        )
    except EmailConfigError as exc:
        await db["email_send_logs"].insert_one(
            {
                "id": uuid.uuid4().hex,
                "user_id": user_id,
                "email_draft_id": email_id,
                "tailored_resume_id": str(tailored_resume["id"]),
                "company_name": str(draft["company_name"]),
                "dedupe_key": dedupe_key,
                "idempotency_key": payload.idempotency_key,
                "status": "failed",
                "error": str(exc),
                "sent_at": now,
            }
        )
        await db["email_drafts"].update_one(
            {"id": email_id, "user_id": user_id},
            {
                "$set": {
                    "hr_email": recipient,
                    "selected_subject": subject,
                    "email_body": body,
                    "word_count": len(body.split()),
                    "attachment_filename": attachment_filename,
                    "status": "failed",
                    "delivery_status": "provider_not_configured",
                    "last_error": str(exc),
                    "attempts": attempts,
                    "updated_at": now,
                }
            },
        )
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        err_msg = f"Email provider delivery failed ({type(exc).__name__}): {exc}"
        logger.warning("Email delivery failed draft_id=%s user_id=%s err=%s", email_id, user_id, type(exc).__name__)
        await db["email_send_logs"].insert_one(
            {
                "id": uuid.uuid4().hex,
                "user_id": user_id,
                "email_draft_id": email_id,
                "tailored_resume_id": str(tailored_resume["id"]),
                "company_name": str(draft["company_name"]),
                "dedupe_key": dedupe_key,
                "idempotency_key": payload.idempotency_key,
                "status": "failed",
                "error": err_msg,
                "sent_at": now,
            }
        )
        await db["email_drafts"].update_one(
            {"id": email_id, "user_id": user_id},
            {
                "$set": {
                    "hr_email": recipient,
                    "selected_subject": subject,
                    "email_body": body,
                    "word_count": len(body.split()),
                    "attachment_filename": attachment_filename,
                    "status": "failed",
                    "delivery_status": "delivery_error",
                    "last_error": err_msg,
                    "attempts": attempts,
                    "updated_at": now,
                }
            },
        )
        if draft.get("application_id"):
            await db["applications"].update_one(
                {"id": str(draft["application_id"]), "user_id": user_id},
                {"$set": {"email_status": "failed", "updated_at": now}},
            )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=err_msg) from exc

    # Confirmed sent by provider!
    await db["email_send_logs"].insert_one(
        {
            "id": uuid.uuid4().hex,
            "user_id": user_id,
            "email_draft_id": email_id,
            "tailored_resume_id": str(tailored_resume["id"]),
            "attached_filename": attachment_filename,
            "company_name": str(draft["company_name"]),
            "dedupe_key": dedupe_key,
            "idempotency_key": payload.idempotency_key,
            "status": "sent",
            "provider_message_id": provider_msg_id,
            "delivery_status": delivery_status,
            "sent_at": now,
        }
    )

    updates = {
        "hr_email": recipient,
        "selected_subject": subject,
        "email_body": body,
        "word_count": len(body.split()),
        "attachment_filename": attachment_filename,
        "status": "sent",
        "delivery_status": delivery_status,
        "provider_message_id": provider_msg_id,
        "last_error": None,
        "attempts": attempts,
        "sent_at": now,
        "updated_at": now,
    }
    await db["email_drafts"].update_one({"id": email_id, "user_id": user_id}, {"$set": updates})

    if draft.get("application_id"):
        await db["applications"].update_one(
            {"id": str(draft["application_id"]), "user_id": user_id},
            {
                "$set": {
                    "hr_email": recipient,
                    "email_subject": subject,
                    "email_status": "sent",
                    "application_status": "applied",
                    "resume_filename": attachment_filename,
                    "sent_at": now,
                    "updated_at": now,
                }
            },
        )

    return to_email_draft_response({**draft, **updates})
