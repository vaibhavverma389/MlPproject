"""Secure email delivery (SMTP + Gmail OAuth2), encryption, rate limiting, and resume attachment guardrails."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import smtplib
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any

import httpx
from cryptography.fernet import Fernet, InvalidToken
from email_validator import EmailNotValidError, validate_email
from motor.motor_asyncio import AsyncIOMotorDatabase

from backend.app.core.config import Settings

logger = logging.getLogger(__name__)


class EmailConfigError(RuntimeError):
    """Raised when no valid SMTP or Gmail OAuth sender configuration exists."""


class EmailRateLimitError(RuntimeError):
    """Raised when per-minute or daily sending limits are exceeded."""


class EmailDuplicateError(RuntimeError):
    """Raised when a duplicate email send is prevented."""


class EmailAttachmentMismatchError(ValueError):
    """Raised when the resume attachment does not belong to the target company or draft."""


def _fernet_for_settings(settings: Settings) -> Fernet:
    raw_key = (settings.email_credential_encryption_key or "").strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            pass
    digest = hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()
    derived = base64.urlsafe_b64encode(digest)
    return Fernet(derived)


def encrypt_secret(plaintext: str, settings: Settings) -> str:
    if not plaintext:
        return ""
    return _fernet_for_settings(settings).encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str, settings: Settings) -> str:
    if not ciphertext:
        return ""
    try:
        return _fernet_for_settings(settings).decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return ""


def normalize_company_key(company_name: str) -> str:
    return "".join(ch for ch in (company_name or "").lower() if ch.isalnum())


def build_dedupe_key(user_id: str, recipient_email: str, company_name: str, job_role: str) -> str:
    payload = f"{user_id}|{recipient_email.strip().lower()}|{normalize_company_key(company_name)}|{job_role.strip().lower()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_recipient_email(recipient: str) -> str:
    if not recipient or not recipient.strip():
        raise ValueError("Recipient HR email address is required before sending.")
    try:
        info = validate_email(recipient.strip(), check_deliverability=False)
        return info.normalized
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid recipient email address: {exc}") from exc


async def resolve_effective_email_config(
    db: AsyncIOMotorDatabase,
    user_id: str,
    settings: Settings,
) -> dict[str, Any]:
    """Resolve user-configured encrypted SMTP/Gmail config or environment settings."""
    user_cfg = await db["email_settings"].find_one({"user_id": user_id})
    if user_cfg:
        provider = user_cfg.get("provider", "smtp")
        smtp_password = decrypt_secret(user_cfg.get("smtp_password_enc", ""), settings)
        gmail_refresh = decrypt_secret(user_cfg.get("gmail_refresh_token_enc", ""), settings)
        if provider == "smtp" and user_cfg.get("smtp_host") and user_cfg.get("from_email"):
            return {
                "source": "user",
                "provider": "smtp",
                "configured": bool(user_cfg.get("smtp_host") and user_cfg.get("from_email")),
                "smtp_host": user_cfg.get("smtp_host", ""),
                "smtp_port": int(user_cfg.get("smtp_port", 587)),
                "smtp_username": user_cfg.get("smtp_username", ""),
                "smtp_password": smtp_password,
                "smtp_use_tls": bool(user_cfg.get("smtp_use_tls", True)),
                "smtp_use_ssl": bool(user_cfg.get("smtp_use_ssl", False)),
                "from_email": user_cfg.get("from_email", ""),
                "from_name": user_cfg.get("from_name", settings.smtp_from_name),
                "has_smtp_password": bool(smtp_password),
                "gmail_sender_email": user_cfg.get("gmail_sender_email", ""),
                "has_gmail_refresh_token": bool(gmail_refresh),
            }
        if provider == "gmail_oauth" and user_cfg.get("gmail_sender_email") and gmail_refresh and settings.gmail_client_id:
            return {
                "source": "user",
                "provider": "gmail_oauth",
                "configured": True,
                "gmail_client_id": settings.gmail_client_id,
                "gmail_client_secret": settings.gmail_client_secret,
                "gmail_refresh_token": gmail_refresh,
                "gmail_sender_email": user_cfg.get("gmail_sender_email", ""),
                "from_email": user_cfg.get("gmail_sender_email", ""),
                "from_name": user_cfg.get("from_name", settings.smtp_from_name),
                "smtp_host": "",
                "smtp_port": 587,
                "smtp_username": "",
                "has_smtp_password": False,
                "smtp_use_tls": True,
                "smtp_use_ssl": False,
                "has_gmail_refresh_token": True,
            }

    if settings.email_provider == "gmail_oauth" and settings.gmail_refresh_token and settings.gmail_client_id:
        return {
            "source": "environment",
            "provider": "gmail_oauth",
            "configured": True,
            "gmail_client_id": settings.gmail_client_id,
            "gmail_client_secret": settings.gmail_client_secret,
            "gmail_refresh_token": settings.gmail_refresh_token,
            "gmail_sender_email": settings.gmail_sender_email,
            "from_email": settings.gmail_sender_email or settings.smtp_from_email,
            "from_name": settings.smtp_from_name,
            "smtp_host": "",
            "smtp_port": 587,
            "smtp_username": "",
            "has_smtp_password": False,
            "smtp_use_tls": True,
            "smtp_use_ssl": False,
            "has_gmail_refresh_token": True,
        }

    if settings.smtp_host and (settings.smtp_from_email or settings.smtp_username):
        return {
            "source": "environment",
            "provider": "smtp",
            "configured": True,
            "smtp_host": settings.smtp_host,
            "smtp_port": settings.smtp_port,
            "smtp_username": settings.smtp_username,
            "smtp_password": settings.smtp_password,
            "smtp_use_tls": settings.smtp_use_tls,
            "smtp_use_ssl": settings.smtp_use_ssl,
            "from_email": settings.smtp_from_email or settings.smtp_username,
            "from_name": settings.smtp_from_name,
            "has_smtp_password": bool(settings.smtp_password),
            "gmail_sender_email": "",
            "has_gmail_refresh_token": False,
        }

    return {
        "source": "none",
        "provider": "smtp",
        "configured": False,
        "smtp_host": "",
        "smtp_port": 587,
        "smtp_username": "",
        "has_smtp_password": False,
        "smtp_use_tls": True,
        "smtp_use_ssl": False,
        "from_email": "",
        "from_name": settings.smtp_from_name,
        "gmail_sender_email": "",
        "has_gmail_refresh_token": False,
    }


async def check_rate_and_duplicates(
    db: AsyncIOMotorDatabase,
    *,
    user_id: str,
    recipient_email: str,
    company_name: str,
    job_role: str,
    settings: Settings,
    allow_duplicate: bool,
    idempotency_key: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    one_min_ago = (now - timedelta(minutes=1)).isoformat()
    one_day_ago = (now - timedelta(hours=24)).isoformat()

    recent_min = await db["email_send_logs"].count_documents(
        {"user_id": user_id, "status": "sent", "sent_at": {"$gte": one_min_ago}}
    )
    if recent_min >= settings.email_rate_limit_per_minute:
        raise EmailRateLimitError(
            f"Rate limit exceeded: max {settings.email_rate_limit_per_minute} emails per minute."
        )

    recent_day = await db["email_send_logs"].count_documents(
        {"user_id": user_id, "status": "sent", "sent_at": {"$gte": one_day_ago}}
    )
    if recent_day >= settings.email_daily_limit:
        raise EmailRateLimitError(
            f"Daily email sending limit ({settings.email_daily_limit}/24h) reached."
        )

    if idempotency_key:
        existing_idem = await db["email_send_logs"].find_one(
            {"user_id": user_id, "idempotency_key": idempotency_key, "status": "sent"}
        )
        if existing_idem:
            raise EmailDuplicateError("Duplicate submission blocked by idempotency check.")

    dedupe_key = build_dedupe_key(user_id, recipient_email, company_name, job_role)
    if not allow_duplicate:
        window_start = (now - timedelta(hours=settings.email_duplicate_window_hours)).isoformat()
        existing_dup = await db["email_send_logs"].find_one(
            {
                "user_id": user_id,
                "dedupe_key": dedupe_key,
                "status": "sent",
                "sent_at": {"$gte": window_start},
            }
        )
        if existing_dup:
            raise EmailDuplicateError(
                f"An email to {recipient_email} for {company_name} ({job_role}) was already sent recently."
            )
    return dedupe_key


def verify_resume_attachment_match(
    *,
    email_draft: dict[str, Any],
    tailored_resume: dict[str, Any] | None,
    confirm_resume_id: str | None,
) -> None:
    """Guarantee that ONLY the matching company's tailored resume can be attached."""
    if not tailored_resume:
        raise EmailAttachmentMismatchError("Linked tailored resume was not found.")
    if str(tailored_resume.get("user_id")) != str(email_draft.get("user_id")):
        raise EmailAttachmentMismatchError("Tailored resume ownership mismatch.")
    if confirm_resume_id and confirm_resume_id != str(email_draft.get("tailored_resume_id")):
        raise EmailAttachmentMismatchError("Confirmation resume ID does not match this email draft's tailored resume.")
    draft_comp = normalize_company_key(str(email_draft.get("company_name", "")))
    res_comp = normalize_company_key(str(tailored_resume.get("company_name", "")))
    if draft_comp and res_comp and draft_comp != res_comp:
        raise EmailAttachmentMismatchError(
            f"Safety block: resume company '{tailored_resume.get('company_name')}' does not match email company '{email_draft.get('company_name')}'."
        )


def _build_mime_message(
    *,
    from_email: str,
    from_name: str,
    to_email: str,
    subject: str,
    body: str,
    attachment_bytes: bytes,
    attachment_filename: str,
    attachment_mime: str,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg["Message-ID"] = f"<{uuid.uuid4().hex}@hirematch.local>"
    msg.set_content(body)
    maintype, subtype = attachment_mime.split("/", 1)
    msg.add_attachment(
        attachment_bytes,
        maintype=maintype,
        subtype=subtype,
        filename=attachment_filename,
    )
    return msg


def _send_via_smtp_sync(cfg: dict[str, Any], msg: EmailMessage) -> str:
    host = cfg["smtp_host"]
    port = int(cfg["smtp_port"])
    use_ssl = bool(cfg.get("smtp_use_ssl"))
    use_tls = bool(cfg.get("smtp_use_tls", True))

    if use_ssl:
        with smtplib.SMTP_SSL(host, port, timeout=20) as server:
            if cfg.get("smtp_username"):
                server.login(cfg["smtp_username"], cfg.get("smtp_password", ""))
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=20) as server:
            server.ehlo()
            if use_tls:
                server.starttls()
                server.ehlo()
            if cfg.get("smtp_username"):
                server.login(cfg["smtp_username"], cfg.get("smtp_password", ""))
            server.send_message(msg)
    return str(msg["Message-ID"])


async def _send_via_gmail_oauth(cfg: dict[str, Any], msg: EmailMessage) -> str:
    async with httpx.AsyncClient(timeout=20.0) as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": cfg["gmail_client_id"],
                "client_secret": cfg["gmail_client_secret"],
                "refresh_token": cfg["gmail_refresh_token"],
                "grant_type": "refresh_token",
            },
        )
        token_resp.raise_for_status()
        access_token = token_resp.json()["access_token"]

        raw_b64 = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        send_resp = await client.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"raw": raw_b64},
        )
        send_resp.raise_for_status()
        return str(send_resp.json().get("id") or msg["Message-ID"])


async def deliver_approved_email(
    *,
    cfg: dict[str, Any],
    to_email: str,
    subject: str,
    body: str,
    attachment_bytes: bytes,
    attachment_filename: str,
    attachment_mime: str,
) -> tuple[str, str]:
    """Deliver email via configured SMTP or Gmail OAuth provider; raises on unconfigured/error."""
    if not cfg.get("configured"):
        raise EmailConfigError(
            "Email delivery provider is not configured. Configure SMTP or Gmail OAuth in Settings or backend .env."
        )

    msg = _build_mime_message(
        from_email=cfg["from_email"],
        from_name=cfg.get("from_name", ""),
        to_email=to_email,
        subject=subject,
        body=body,
        attachment_bytes=attachment_bytes,
        attachment_filename=attachment_filename,
        attachment_mime=attachment_mime,
    )

    if cfg.get("provider") == "gmail_oauth":
        msg_id = await _send_via_gmail_oauth(cfg, msg)
        return msg_id, "delivered_via_gmail_oauth"

    msg_id = await asyncio.to_thread(_send_via_smtp_sync, cfg, msg)
    return msg_id, "delivered_via_smtp"
