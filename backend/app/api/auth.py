"""Authentication and user profile endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from backend.app.core.config import get_settings
from backend.app.core.deps import get_current_user, get_db
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.schemas.schemas import (
    TokenResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_response(doc: dict[str, Any]) -> UserResponse:
    return UserResponse(
        id=str(doc["id"]),
        email=doc["email"],
        full_name=doc["full_name"],
        target_role=doc.get("target_role", "Software / ML Engineer"),
        theme_preference=doc.get("theme_preference", "system"),
        preferred_skills=doc.get("preferred_skills", []),
        created_at=doc["created_at"],
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    payload: UserRegisterRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TokenResponse:
    email = payload.email.strip().lower()
    existing = await db["users"].find_one({"email": email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(timezone.utc).isoformat()
    user_doc: dict[str, Any] = {
        "id": uuid.uuid4().hex,
        "email": email,
        "full_name": payload.full_name.strip(),
        "password_hash": hash_password(payload.password),
        "target_role": payload.target_role.strip() or "Software / ML Engineer",
        "theme_preference": "system",
        "preferred_skills": [],
        "created_at": now,
        "updated_at": now,
    }
    try:
        await db["users"].insert_one(user_doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    settings = get_settings()
    token = create_access_token(subject=user_doc["id"], extra_claims={"email": email})
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        user=_to_user_response(user_doc),
    )


@router.post("/login", response_model=TokenResponse)
async def login_user(
    payload: UserLoginRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TokenResponse:
    email = payload.email.strip().lower()
    user_doc = await db["users"].find_one({"email": email})
    if not user_doc or not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    settings = get_settings()
    token = create_access_token(subject=str(user_doc["id"]), extra_claims={"email": email})
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        user=_to_user_response(user_doc),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserResponse:
    return _to_user_response(current_user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    payload: UserProfileUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc).isoformat()}
    if payload.full_name is not None:
        updates["full_name"] = payload.full_name.strip()
    if payload.target_role is not None:
        updates["target_role"] = payload.target_role.strip()
    if payload.theme_preference is not None:
        updates["theme_preference"] = payload.theme_preference
    if payload.preferred_skills is not None:
        updates["preferred_skills"] = [s.strip() for s in payload.preferred_skills if s.strip()][:30]

    await db["users"].update_one({"id": str(current_user["id"])}, {"$set": updates})
    updated = await db["users"].find_one({"id": str(current_user["id"])})
    return _to_user_response(updated or {**current_user, **updates})
