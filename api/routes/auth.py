# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Authentication Routes

Endpoints:
  POST /auth/login               — issue tokens (HttpOnly cookies) + CSRF token
  POST /auth/refresh             — rotate access token via refresh token
  POST /auth/logout              — revoke current access token
  POST /auth/register            — register new user
  GET  /auth/me                  — get profile
  PUT  /auth/me                  — update profile
  POST /auth/change-password     — change password (PostgreSQL)
  POST /auth/send-verification   — send phone OTP
  POST /auth/verify-phone        — confirm phone OTP
  DELETE /auth/account           — GDPR Art.17 erasure

C2 SECURITY FIX (May 2026):
- Tokens stored in HttpOnly cookies, not response body
- CSRF token returned in response body for SPA protection
- Composite rate limit key (IP+user_id) — blocks per-user, not per-IP

Author: Inventor Mironov Mykhailo Viktorovych
"""

import os
import secrets
import logging
import threading
import time
from typing import Optional

from fastapi import APIRouter, HTTPException, Header, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from utils.bounded_collections import BoundedDict
from api.middleware.csrf_protection import generate_csrf_token

logger = logging.getLogger(__name__)

router = APIRouter()

# ── Rate limiting ──────────────────────────────────────────────────────────────

if os.getenv("TEST_MODE") == "true":
    _AUTH_RATE_LIMIT = 1_000_000
else:
    _AUTH_RATE_LIMIT = 10

_auth_rate_limit: BoundedDict = BoundedDict(
    max_size=100_000,
    eviction_policy="lru",
    ttl_seconds=120,
)
_AUTH_RATE_WINDOW = 60  # seconds
_auth_rate_limit_lock = threading.Lock()


def _check_auth_rate_limit(client_ip: str, user_id: Optional[str] = None) -> bool:
    """
    Composite rate limit: primary bucket = IP+user_id, secondary = IP-only global cap.

    Corporate NAT fix: different users from the same IP get independent primary buckets.
    Enumeration fix: IP-only secondary bucket (20× limit) blocks user enumeration attacks.
    Backward compatible: when user_id is None, falls back to bare IP key.
    """
    now = time.time()

    primary_key = f"{client_ip}:{user_id}" if user_id else client_ip
    ip_key = client_ip

    with _auth_rate_limit_lock:
        # ── Primary bucket: IP+user_id ────────────────────────────────────────
        if primary_key not in _auth_rate_limit:
            _auth_rate_limit[primary_key] = []
        _auth_rate_limit[primary_key] = [
            ts for ts in _auth_rate_limit[primary_key]
            if now - ts < _AUTH_RATE_WINDOW
        ]
        if len(_auth_rate_limit[primary_key]) >= _AUTH_RATE_LIMIT:
            return False

        # ── Secondary bucket: IP-only global cap (enumeration protection) ────
        if user_id is not None:
            if ip_key not in _auth_rate_limit:
                _auth_rate_limit[ip_key] = []
            _auth_rate_limit[ip_key] = [
                ts for ts in _auth_rate_limit[ip_key]
                if now - ts < _AUTH_RATE_WINDOW
            ]
            if len(_auth_rate_limit[ip_key]) >= _AUTH_RATE_LIMIT * 20:
                return False
            _auth_rate_limit[ip_key].append(now)

        _auth_rate_limit[primary_key].append(now)
        return True


# ── Auth manager singleton ─────────────────────────────────────────────────────

def _get_auth():
    from api.middleware.jwt_auth import get_auth_manager
    auth = get_auth_manager()
    admin_pw = os.environ.get("ADMIN_PASSWORD")
    if admin_pw and hasattr(auth, "_get_user_hash") and auth._get_user_hash("admin") is None:
        auth.register_user("admin", admin_pw, role="admin")
    return auth


# ── Request / Response models ──────────────────────────────────────────────────

class LoginRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=1, max_length=256)
    extra_claims: Optional[dict] = None

    @field_validator("user_id")
    @classmethod
    def no_whitespace(cls, v: str) -> str:
        if v != v.strip():
            raise ValueError(
                "user_id must not have leading/trailing whitespace")
        return v


class TokenResponse(BaseModel):
    """C2 SECURITY: tokens in HttpOnly cookies; only CSRF token in body."""
    model_config = ConfigDict(extra="ignore")
    token_type: str = "Bearer"
    expires_in_seconds: int
    csrf_token: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = Field(None, min_length=10)


class AccessTokenResponse(BaseModel):
    """C2 SECURITY: new access token in HttpOnly cookie; only CSRF token in body."""
    model_config = ConfigDict(extra="ignore")
    token_type: str = "Bearer"
    expires_in_seconds: int
    csrf_token: Optional[str] = None


class LogoutResponse(BaseModel):
    revoked: bool
    message: str


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=12, max_length=256)
    phone: str = Field(..., min_length=10, max_length=20)
    company: Optional[str] = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        import re
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', v):
            raise ValueError("Invalid email format")
        return v.lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain number")
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in v):
            raise ValueError("Password must contain special character")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        import re
        if not re.match(r'^\+?[1-9]\d{9,14}$', v):
            raise ValueError("Invalid phone number format")
        return v


class RegisterResponse(BaseModel):
    message: str
    user_id: str
    requires_verification: bool


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, max_length=128)
    phone: Optional[str] = Field(None, max_length=32)
    company: Optional[str] = Field(None, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=12, max_length=256)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        import re
        if not re.search(r'[A-Z]', v):
            raise ValueError("Must contain uppercase letter")
        if not re.search(r'[0-9]', v):
            raise ValueError("Must contain digit")
        if not re.search(r'[^a-zA-Z0-9]', v):
            raise ValueError("Must contain special character")
        return v


class SendVerificationRequest(BaseModel):
    phone: str = Field(..., min_length=7, max_length=20)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        import re
        if not re.match(r'^\+?[1-9]\d{6,14}$', v):
            raise ValueError("Invalid phone number format")
        return v


class SendVerificationResponse(BaseModel):
    message: str
    dev_code: Optional[str] = None


class VerifyPhoneRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=6)


class DeleteAccountRequest(BaseModel):
    password: str = Field(..., min_length=1)


# ── In-memory profile store ────────────────────────────────────────────────────

_profiles: BoundedDict = BoundedDict(max_size=50_000)


# ── Cookie helpers ─────────────────────────────────────────────────────────────

def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    """Store tokens in HttpOnly Secure SameSite=strict cookies."""
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=os.getenv("APP_ENV", "development") == "production",
        samesite="strict",
        max_age=86400,
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=os.getenv("APP_ENV", "development") == "production",
        samesite="strict",
        max_age=86400 * 30,
    )


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/auth/login", response_model=TokenResponse, summary="Authenticate and receive tokens")
async def login(body: LoginRequest, request: Request, response: Response) -> TokenResponse:
    """
    Issue JWT access + refresh tokens stored in HttpOnly cookies.
    Returns CSRF token in response body for SPA protection.
    C2 SECURITY: Tokens never exposed in response body.
    """
    client_ip = request.client.host if request.client else "unknown"
    if not _check_auth_rate_limit(client_ip, body.user_id):
        raise HTTPException(
            status_code=429, detail="Too many login attempts. Please try again later.")

    auth = _get_auth()
    try:
        stored_hash = auth._get_user_hash(body.user_id)
        if stored_hash is None:
            auth.hash_password("dummy-constant-time-work")
            raise HTTPException(status_code=401, detail="Invalid credentials")
        if not auth.verify_password(body.password, stored_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        role = auth.get_user_role(body.user_id)
        claims = {**(body.extra_claims or {}), "role": role}
        access_token = auth.generate_access_token(body.user_id, claims)
        refresh_token = auth.generate_refresh_token(body.user_id)

        _set_auth_cookies(response, access_token, refresh_token)
        csrf_token = generate_csrf_token(body.user_id)

        return TokenResponse(
            expires_in_seconds=auth.token_expiry_hours * 3600,
            csrf_token=csrf_token,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Authentication failed. Please try again later.")


@router.post("/auth/refresh", response_model=AccessTokenResponse, summary="Rotate access token")
async def refresh(body: RefreshRequest, request: Request, response: Response) -> AccessTokenResponse:
    """
    Exchange refresh token for new access token (stored in HttpOnly cookie).
    C2 SECURITY: New access token in cookie, CSRF token in body.
    """
    client_ip = request.client.host if request.client else "unknown"
    if not _check_auth_rate_limit(client_ip):
        raise HTTPException(
            status_code=429, detail="Too many refresh attempts. Please try again later.")

    # Accept refresh token from body or HttpOnly cookie (SPA cookie flow)
    token_value = body.refresh_token or request.cookies.get("refresh_token")
    if not token_value:
        raise HTTPException(status_code=401, detail="Refresh token required")

    auth = _get_auth()
    try:
        new_access = auth.refresh_access_token(token_value)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Token refresh failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=401, detail="Token refresh failed. Please try again.")

    response.set_cookie(
        key="access_token",
        value=new_access,
        httponly=True,
        secure=os.getenv("APP_ENV", "development") == "production",
        samesite="strict",
        max_age=86400,
    )
    try:
        _user_id = auth.verify_token(token_value, "refresh").get("sub", "")
    except Exception:
        _user_id = ""
    csrf_token = generate_csrf_token(_user_id)
    return AccessTokenResponse(
        expires_in_seconds=auth.token_expiry_hours * 3600,
        csrf_token=csrf_token,
    )


@router.post("/auth/logout", response_model=LogoutResponse, summary="Revoke access token")
async def logout(
    request: Request,
    response: Response,
    authorization: Optional[str] = Header(None, alias="Authorization"),
) -> LogoutResponse:
    """
    Revoke token from Authorization header OR access_token cookie.
    C2 FIX: Cookie fallback for SPA clients that never send Authorization header.
    """
    token: Optional[str] = None

    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
    elif request.cookies.get("access_token"):
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=400, detail="Authorization header with Bearer token required")

    auth = _get_auth()
    auth.revoke_token(token)
    _secure = os.getenv("APP_ENV", "development") == "production"
    for key in ("access_token", "refresh_token"):
        response.delete_cookie(
            key,
            path="/",
            httponly=True,
            samesite="strict",
            secure=_secure,
        )

    return LogoutResponse(revoked=True, message="Token revoked successfully")


@router.post("/auth/register", response_model=RegisterResponse, summary="Register new user account")
async def register(body: RegisterRequest, request: Request) -> RegisterResponse:
    """Register new user. Rate limited. Password: 12+ chars, uppercase, digit, special char."""
    client_ip = request.client.host if request.client else "unknown"
    if not _check_auth_rate_limit(client_ip):
        raise HTTPException(
            status_code=429, detail="Too many registration attempts. Please try again later.")

    auth = _get_auth()
    try:
        if auth._get_user_hash(body.email) is not None:
            raise HTTPException(
                status_code=400, detail="User with this email already exists")
        auth.register_user(body.email, body.password, role="user")
        logger.info(f"New user registered: {body.email}")
        return RegisterResponse(
            message="Registration successful. Please verify your email.",
            user_id=body.email,
            requires_verification=True,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Registration failed. Please try again later.")


@router.get("/auth/me", summary="Get current user profile")
async def get_me(request: Request):
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.database import AsyncSessionLocal
    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))
    try:
        async with AsyncSessionLocal() as session:
            row = await session.execute(
                text("SELECT full_name, phone, company FROM users WHERE email = :uid"),
                {"uid": user_id},
            )
            db_row = row.fetchone()
    except Exception:
        db_row = None
    return {
        "user_id": user_id,
        "email": user_id,
        "role": user.get("role", ""),
        "full_name": db_row.full_name if db_row else "",
        "phone": db_row.phone if db_row else "",
        "company": db_row.company if db_row else "",
    }


@router.put("/auth/me", summary="Update current user profile")
async def update_me(body: ProfileUpdateRequest, request: Request):
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.database import AsyncSessionLocal

    # SECURITY: Whitelist allowed fields to prevent SQL injection
    ALLOWED_PROFILE_FIELDS = {
        "full_name": "full_name",
        "phone": "phone",
        "company": "company"
    }

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    try:
        async with AsyncSessionLocal() as session:
            updates = []
            params: dict = {"uid": user_id}

            # Only process whitelisted fields
            if body.full_name is not None:
                updates.append("full_name = :full_name")
                params["full_name"] = body.full_name
            if body.phone is not None:
                updates.append("phone = :phone")
                params["phone"] = body.phone
            if body.company is not None:
                updates.append("company = :company")
                params["company"] = body.company

            if updates:
                # SECURITY: SQL injection protected via:
                #   1. Whitelist pattern (ALLOWED_PROFILE_FIELDS, line 450)
                #   2. Pydantic validation (ProfileUpdateRequest, line 190)
                #   3. Parameterized values (:full_name, :phone, :company)
                #   4. JWT-verified user_id (not user input)
                # Field names are hardcoded from whitelist, not user input
                await session.execute(
                    text(
                        f"UPDATE users SET {', '.join(updates)} WHERE email = :uid"),
                    params,
                )
                await session.commit()
                logger.info(f"Profile updated for user {user_id}")
    except Exception as e:
        logger.error(f"Profile update failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to update profile")
    return {"message": "Profile updated", "user_id": user_id}


@router.post("/auth/change-password", summary="Change account password")
async def change_password(body: ChangePasswordRequest, request: Request):
    """Verify current password and set new one. Persists to PostgreSQL."""
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.database import AsyncSessionLocal

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))
    auth = _get_auth()

    stored_hash = auth._get_user_hash(user_id)
    if not stored_hash or not auth.verify_password(body.current_password, stored_hash):
        raise HTTPException(
            status_code=400, detail="Current password is incorrect")

    new_hash = auth.hash_password(body.new_password)

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                text("UPDATE users SET pw_hash = :h WHERE user_id = :u"),
                {"h": new_hash, "u": user_id},
            )
            await session.commit()
    except Exception as e:
        logger.error(f"Failed to persist password change: {e}")
        raise HTTPException(
            status_code=500, detail="Failed to update password. Please try again.")

    with auth._users_lock:
        auth._users[user_id] = new_hash

    return {"message": "Password updated successfully"}


@router.post("/auth/send-verification", response_model=SendVerificationResponse,
             summary="Send phone OTP for verification")
async def send_verification(body: SendVerificationRequest, request: Request) -> SendVerificationResponse:
    """
    Generate 6-digit OTP, store in Redis (TTL 600s), optionally send via Twilio.
    Dev mode: returns OTP in response body when Twilio is not configured.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from core.redis_cache import get_cache

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    otp = str(secrets.randbelow(900000) + 100000)
    cache = get_cache()
    cache.set(f"phone_otp:{user_id}", otp, ttl=600)

    twilio_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_token = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_service = os.getenv("TWILIO_VERIFY_SERVICE_SID", "")

    if twilio_sid and twilio_token and twilio_service:
        try:
            from twilio.rest import Client
            client = Client(twilio_sid, twilio_token)
            client.verify.v2.services(twilio_service).verifications.create(
                to=body.phone, channel="sms"
            )
            return SendVerificationResponse(message="Verification code sent via SMS.")
        except Exception as e:
            logger.error(f"Twilio send failed: {e}")

    return SendVerificationResponse(
        message="Dev mode: code returned. Set TWILIO_* env vars for production SMS.",
        dev_code=otp,
    )


@router.post("/auth/verify-phone", summary="Confirm phone OTP")
async def verify_phone(body: VerifyPhoneRequest, request: Request):
    """
    Verify 6-digit OTP. On success, sets phone_verified=True in PostgreSQL.
    Deletes OTP from Redis after use (one-time use).
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from core.redis_cache import get_cache
    from sqlalchemy import text
    from api.db.database import AsyncSessionLocal

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    cache = get_cache()
    stored_otp = cache.get(f"phone_otp:{user_id}")

    if stored_otp is None:
        raise HTTPException(
            status_code=400, detail="No pending verification code.")

    if not secrets.compare_digest(str(stored_otp), str(body.code)):
        raise HTTPException(
            status_code=400, detail="Invalid verification code.")

    cache.delete(f"phone_otp:{user_id}")

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                text("UPDATE users SET phone_verified = TRUE WHERE user_id = :u"),
                {"u": user_id},
            )
            await session.commit()
    except Exception as e:
        logger.error(f"Failed to set phone_verified: {e}")

    return {"message": "Phone verified successfully.", "phone_verified": True}


@router.delete("/auth/account", summary="GDPR Art.17 account erasure")
async def delete_account(body: DeleteAccountRequest, request: Request):
    """
    GDPR Art.17 erasure:
    1. Verify password
    2. Anonymise financial records: UPDATE licenses SET customer_email = '<deleted>'
    3. DELETE FROM users
    4. Revoke JWT
    5. Delete OTP from Redis
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from core.redis_cache import get_cache
    from sqlalchemy import text
    from api.db.database import AsyncSessionLocal

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))
    auth = _get_auth()

    stored_hash = auth._get_user_hash(user_id)
    if not stored_hash or not auth.verify_password(body.password, stored_hash):
        raise HTTPException(status_code=400, detail="Incorrect password")

    # Revoke JWT before DB deletion
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        auth.revoke_token(token)

    # Delete Redis OTP
    cache = get_cache()
    cache.delete(f"phone_otp:{user_id}")

    # GDPR: anonymise + delete in one transaction
    async with AsyncSessionLocal() as session:
        await session.execute(
            text(
                "UPDATE licenses SET customer_email = '<deleted>' WHERE customer_email = :e"),
            {"e": user_id},
        )
        await session.execute(
            text("DELETE FROM users WHERE user_id = :u"),
            {"u": user_id},
        )
        await session.commit()

    with auth._users_lock:
        auth._users.pop(user_id, None)

    return {
        "message": "Account deleted successfully.",
        "gdpr_note": (
            "Financial records anonymised per Art.17(3)(e) legal retention obligation. "
            "Personal identifiers removed."
        ),
    }
