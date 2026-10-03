# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Authentication Routes

Endpoints:
  POST /auth/login               — issue tokens (HttpOnly cookies) + CSRF token
  POST /auth/refresh             — rotate access token via refresh token
  POST /auth/logout              — revoke current access token
  POST /auth/register            — register new user
  GET  /auth/me                  — get profile
  GET  /auth/cli-token           — relay session token for `aqoe login` (K-449)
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
import json
import secrets
import logging
import threading
import time
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Header, Request, Response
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
                "user_id не повинен мати пробілів на початку/в кінці")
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
    # K-439 (30.09.2026): was unbounded -- the users.company DB column is
    # String(128) (alembic/versions/users_002_add_profile_columns.py), the
    # same bound ProfileUpdateRequest.company already enforces below. An
    # over-length value here previously risked a raw DB error surfacing as
    # an opaque 500 instead of a clean 422.
    company: Optional[str] = Field(None, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        import re
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', v):
            raise ValueError("Некоректний формат email")
        return v.lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Пароль має містити велику літеру")
        if not any(c.isdigit() for c in v):
            raise ValueError("Пароль має містити цифру")
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in v):
            raise ValueError("Пароль має містити спецсимвол")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        import re
        if not re.match(r'^\+?[1-9]\d{9,14}$', v):
            raise ValueError("Некоректний формат номера телефону")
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
            raise ValueError("Має містити велику літеру")
        if not re.search(r'[0-9]', v):
            raise ValueError("Має містити цифру")
        if not re.search(r'[^a-zA-Z0-9]', v):
            raise ValueError("Має містити спецсимвол")
        return v


class SendVerificationRequest(BaseModel):
    phone: str = Field(..., min_length=7, max_length=20)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        import re
        if not re.match(r'^\+?[1-9]\d{6,14}$', v):
            raise ValueError("Некоректний формат номера телефону")
        return v


class SendVerificationResponse(BaseModel):
    message: str
    dev_code: Optional[str] = None


class VerifyPhoneRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=6)


class TwoFactorSetupResponse(BaseModel):
    secret: str
    qr_code_url: str
    backup_codes: list[str]


class TwoFactorVerifyRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=9)


class TwoFactorVerifyResponse(BaseModel):
    success: bool
    enabled: bool
    message: str


class TrainingConsentRequest(BaseModel):
    enabled: bool


class TrainingConsentResponse(BaseModel):
    training_consent: bool
    bonus_credits_granted: bool = False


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
            status_code=429, detail="Забагато спроб входу. Спробуйте пізніше.")

    auth = _get_auth()
    try:
        stored_hash = auth._get_user_hash(body.user_id)
        if stored_hash is None:
            auth.hash_password("dummy-constant-time-work")
            raise HTTPException(status_code=401, detail="Невірні облікові дані")
        if not auth.verify_password(body.password, stored_hash):
            raise HTTPException(status_code=401, detail="Невірні облікові дані")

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
            status_code=500, detail="Помилка автентифікації. Спробуйте пізніше.")


@router.post("/auth/refresh", response_model=AccessTokenResponse, summary="Rotate access token")
async def refresh(body: RefreshRequest, request: Request, response: Response) -> AccessTokenResponse:
    """
    Exchange refresh token for new access token (stored in HttpOnly cookie).
    C2 SECURITY: New access token in cookie, CSRF token in body.
    """
    client_ip = request.client.host if request.client else "unknown"
    if not _check_auth_rate_limit(client_ip):
        raise HTTPException(
            status_code=429, detail="Забагато спроб оновлення. Спробуйте пізніше.")

    # Accept refresh token from body or HttpOnly cookie (SPA cookie flow)
    token_value = body.refresh_token or request.cookies.get("refresh_token")
    if not token_value:
        raise HTTPException(status_code=401, detail="Потрібен refresh-токен")

    auth = _get_auth()
    try:
        new_access = auth.refresh_access_token(token_value)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Token refresh failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=401, detail="Не вдалося оновити токен. Спробуйте ще раз.")

    response.set_cookie(
        key="access_token",
        value=new_access,
        httponly=True,
        secure=os.getenv("APP_ENV", "development") == "production",
        samesite="strict",
        max_age=86400,
    )
    # K-227 (02.09.2026) live-diagnosed: verify_token(token, "refresh")
    # passed a second positional arg the method never accepted
    # (JWTAuthManager.verify_token(self, token) is single-arg) --
    # TypeError every single call, silently swallowed by the bare except
    # below, so _user_id was ALWAYS "". The csrf_token minted just below
    # was therefore ALWAYS bound to session_id "" and could never match
    # any real user's session on the next request's HMAC check -- api-
    # client.ts's CSRF-403-retry-once logic (2026-08-11) looked like it
    # worked (this endpoint returns 200) but its retry silently 403'd
    # again, every time, for every user, since the day it was written.
    # The only real recovery was a full logout/login (which mints its
    # CSRF token from the LOGIN endpoint instead, unaffected by this).
    try:
        _user_id = auth.verify_token(token_value).get("sub", "")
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
            status_code=400, detail="Потрібен заголовок Authorization з Bearer-токеном")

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

    return LogoutResponse(revoked=True, message="Токен успішно відкликано")


@router.post("/auth/register", response_model=RegisterResponse, summary="Register new user account")
async def register(body: RegisterRequest, request: Request, background_tasks: BackgroundTasks) -> RegisterResponse:
    """Register new user. Rate limited. Password: 12+ chars, uppercase, digit, special char."""
    client_ip = request.client.host if request.client else "unknown"
    if not _check_auth_rate_limit(client_ip):
        raise HTTPException(
            status_code=429, detail="Забагато спроб реєстрації. Спробуйте пізніше.")

    auth = _get_auth()
    try:
        if auth._get_user_hash(body.email) is not None:
            raise HTTPException(
                status_code=400, detail="Користувач із цим email вже існує")
        auth.register_user(body.email, body.password, role="user",
                            phone=body.phone, company=body.company)
        logger.info(f"New user registered: {body.email}")

        # Send welcome email (non-blocking, best-effort).
        # 2026-08-09: send_welcome existed since an earlier session but was
        # never actually called from anywhere — new registrations never got it.
        # Uses FastAPI's BackgroundTasks, not bare asyncio.create_task(): a
        # task with no held reference is only weakly tracked by the event
        # loop and can be garbage-collected before it ever runs — confirmed
        # live (registered a real user, the coroutine's own log line never
        # appeared, no exception either — the task was silently dropped).
        # BackgroundTasks runs the callable after the response is sent, with
        # a guaranteed reference held by the ASGI framework itself.
        from utils.email_service import email_service
        background_tasks.add_task(
            email_service.send_welcome,
            to_email=body.email,
            user_name=body.email.split("@")[0],
        )

        return RegisterResponse(
            message="Реєстрація успішна. Підтвердіть свій email.",
            user_id=body.email,
            requires_verification=True,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Помилка реєстрації. Спробуйте пізніше.")


@router.get("/auth/me", summary="Get current user profile")
async def get_me(request: Request):
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.failover import get_resilient_session
    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))
    try:
        async with get_resilient_session() as session:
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


@router.get("/auth/cli-token", summary="Relay the caller's own session token for CLI browser login")
async def get_cli_token(request: Request):
    """
    K-449 (`aqoe login`): called same-origin, with cookies, by the website's
    /cli-auth page once the visitor is confirmed logged in. Client-side JS
    cannot read the HttpOnly access_token cookie directly -- this endpoint
    hands the SAME token back in a JSON body so the page can relay it onward
    to the CLI's local 127.0.0.1 callback server (the `gh auth login --web`
    pattern). No new or longer-lived credential is minted; this is exactly
    the token the browser session already holds, same TTL.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    user = await get_current_user(request)
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Не автентифіковано")
    return {
        "access_token": token,
        "user_id": user.get("user_id", user.get("sub", "")),
    }


@router.put("/auth/me", summary="Update current user profile")
async def update_me(body: ProfileUpdateRequest, request: Request):
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.failover import get_resilient_session

    # SECURITY: Whitelist allowed fields to prevent SQL injection
    ALLOWED_PROFILE_FIELDS = {
        "full_name": "full_name",
        "phone": "phone",
        "company": "company"
    }

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    try:
        async with get_resilient_session() as session:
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
        raise HTTPException(status_code=500, detail="Не вдалося оновити профіль")
    return {"message": "Профіль оновлено", "user_id": user_id}


@router.post("/auth/change-password", summary="Change account password")
async def change_password(body: ChangePasswordRequest, request: Request):
    """Verify current password and set new one. Persists to PostgreSQL."""
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.failover import get_resilient_session

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))
    auth = _get_auth()

    stored_hash = auth._get_user_hash(user_id)
    if not stored_hash or not auth.verify_password(body.current_password, stored_hash):
        raise HTTPException(
            status_code=400, detail="Поточний пароль неправильний")

    new_hash = auth.hash_password(body.new_password)

    try:
        async with get_resilient_session() as session:
            await session.execute(
                # C2-class fix (2026-08-04): real columns are `password_hash`/
                # `email`, not `pw_hash`/`user_id` (neither exists on `users` --
                # confirmed live against Postgres; same bug class already fixed
                # in verify_phone() the session before). This UPDATE previously
                # raised on every real call (caught by the except below and
                # reported as a generic 500), it did not silently no-op.
                text("UPDATE users SET password_hash = :h WHERE email = :u"),
                {"h": new_hash, "u": user_id},
            )
            await session.commit()
    except Exception as e:
        logger.error(f"Failed to persist password change: {e}")
        raise HTTPException(
            status_code=500, detail="Не вдалося оновити пароль. Спробуйте ще раз.")

    with auth._users_lock:
        auth._users[user_id] = new_hash

    return {"message": "Пароль успішно оновлено"}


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
    # Store the phone alongside the OTP — found live 2026-08-03: verify_phone()
    # previously had no way to know which number was actually verified (its
    # request body carries only the code), so nothing could ever persist
    # users.phone or dedupe by phone number.
    cache.set(f"phone_otp:{user_id}", {"otp": otp, "phone": body.phone}, ttl=600)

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
            return SendVerificationResponse(message="Код підтвердження надіслано через SMS.")
        except Exception as e:
            logger.error(f"Twilio send failed: {e}")

    return SendVerificationResponse(
        message="Dev-режим: код повернуто у відповіді. Встановіть змінні TWILIO_* для реального SMS у продакшені.",
        dev_code=otp,
    )


def _normalize_phone(phone: str) -> str:
    """Digits-only canonical form so '+380991234567' and '380991234567'
    dedupe to the same free_trial_grants row."""
    import re
    return re.sub(r"\D", "", phone)


_FREE_TRIAL_CREDITS = 20
_TRAINING_CONSENT_BONUS_CREDITS = 10


async def _grant_free_trial_if_new_phone(user_id: str, phone: str) -> bool:
    """
    One-time free-trial credit grant, deduped by phone number (not
    account) — a client can't get a second free trial by registering a new
    email with the same already-verified number. free_trial_grants.
    phone_normalized is a primary key: even under a concurrent-request
    race, only one INSERT can win; the loser's IntegrityError is caught
    below and treated as "already granted", not an error.

    Returns True iff credits were actually granted on this call.
    """
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError
    from api.db.database import AsyncSessionLocal

    phone_normalized = _normalize_phone(phone)
    if not phone_normalized:
        return False

    try:
        async with AsyncSessionLocal() as session:
            existing = await session.execute(
                text("SELECT 1 FROM free_trial_grants WHERE phone_normalized = :p"),
                {"p": phone_normalized},
            )
            if existing.first() is not None:
                return False

            await session.execute(
                text(
                    "INSERT INTO free_trial_grants (phone_normalized, user_id) "
                    "VALUES (:p, :u)"
                ),
                {"p": phone_normalized, "u": user_id},
            )
            await session.commit()
    except IntegrityError:
        # Lost a concurrent race for the same phone number — no grant.
        return False
    except Exception as e:
        logger.error(f"Free trial grant lookup failed: {e}")
        return False

    try:
        from api.utils.credit_manager import add_credits
        await add_credits(
            user_id, _FREE_TRIAL_CREDITS, operation_type="free_trial_grant",
            metadata={"phone_normalized": phone_normalized},
        )
    except Exception as e:
        # The grant row is already committed (dedup is preserved even if
        # this fails) — log loudly so it can be granted manually.
        logger.error(f"Free trial grant row saved but add_credits failed for {user_id}: {e}")
        return False

    return True


@router.post("/auth/verify-phone", summary="Confirm phone OTP")
async def verify_phone(body: VerifyPhoneRequest, request: Request):
    """
    Verify 6-digit OTP. On success, persists phone_verified=True and the
    verified number itself in PostgreSQL, then grants a one-time free-trial
    credit bonus keyed by phone number (not account) — see
    free_trial_grants (alembic/versions/free_trial_001_...).

    C2 FIX (2026-08-03): previously filtered UPDATE ... WHERE user_id = :u,
    but the real users table column is `email` (same class of bug already
    fixed in the 2FA endpoints this session) — the UPDATE always matched 0
    rows and silently reported success regardless.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from core.redis_cache import get_cache
    from sqlalchemy import text
    from api.db.failover import get_resilient_session

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    cache = get_cache()
    stored = cache.get(f"phone_otp:{user_id}")

    if stored is None:
        raise HTTPException(
            status_code=400, detail="Немає коду підтвердження в очікуванні.")

    stored_otp = stored.get("otp") if isinstance(stored, dict) else stored
    phone = stored.get("phone") if isinstance(stored, dict) else None

    if not secrets.compare_digest(str(stored_otp), str(body.code)):
        raise HTTPException(
            status_code=400, detail="Невірний код підтвердження.")

    cache.delete(f"phone_otp:{user_id}")

    try:
        async with get_resilient_session() as session:
            await session.execute(
                text(
                    "UPDATE users SET phone_verified = TRUE, phone = :p "
                    "WHERE email = :u"
                ),
                {"p": phone, "u": user_id},
            )
            await session.commit()
    except Exception as e:
        logger.error(f"Failed to set phone_verified: {e}")

    free_trial_granted = False
    if phone:
        free_trial_granted = await _grant_free_trial_if_new_phone(user_id, phone)

    return {
        "message": "Телефон успішно підтверджено.",
        "phone_verified": True,
        "free_trial_credits_granted": free_trial_granted,
    }


@router.post("/auth/2fa/totp/setup", response_model=TwoFactorSetupResponse,
             summary="Begin TOTP 2FA setup — generates secret + QR + backup codes")
async def setup_2fa_totp(request: Request) -> TwoFactorSetupResponse:
    """
    Generates a new TOTP secret and 10 backup codes. The secret is held
    pending in Redis (TTL 600s) — it is only written to PostgreSQL once
    the user proves possession of a working authenticator via
    POST /auth/2fa/verify. The QR code is rendered server-side (qrcode lib)
    so the raw secret never leaves this server — unlike license_server's
    TwoFactorAuthenticator.setup_totp(), which posts the provisioning URI
    (containing the secret) to the third-party api.qrserver.com.
    """
    import base64
    import io
    import pyotp
    import qrcode
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from core.redis_cache import get_cache

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    secret = pyotp.random_base32()
    provisioning_uri = pyotp.TOTP(secret).provisioning_uri(
        name=user_id, issuer_name="A.B.S.O.L.U.T.E."
    )

    img = qrcode.make(provisioning_uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    qr_data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    backup_codes = [
        f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
        for _ in range(10)
    ]

    auth = _get_auth()
    hashed_codes = [auth.hash_password(code) for code in backup_codes]

    cache = get_cache()
    cache.set(
        f"totp_pending:{user_id}",
        {"secret": secret, "backup_codes_hash": hashed_codes},
        ttl=600,
    )

    return TwoFactorSetupResponse(
        secret=secret,
        qr_code_url=qr_data_url,
        backup_codes=backup_codes,
    )


@router.post("/auth/2fa/verify", response_model=TwoFactorVerifyResponse,
             summary="Confirm TOTP setup or verify a 2FA code")
async def verify_2fa(body: TwoFactorVerifyRequest, request: Request) -> TwoFactorVerifyResponse:
    """
    Two modes, distinguished by server-side state (never by client input):
      1. Pending setup in Redis (totp_pending:{user_id}) — confirms setup,
         persists two_factor_secret/backup_codes_hash to PostgreSQL,
         enables 2FA.
      2. 2FA already enabled — verifies a live TOTP code, falling back to
         a single-use backup code if the live code does not match.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from core.redis_cache import get_cache
    from sqlalchemy import text, bindparam, JSON
    from api.db.failover import get_resilient_session
    import pyotp

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    # K-440 (30.09.2026, site-wide adversarial-input audit): this endpoint
    # had NO dedicated brute-force lockout -- only api/middleware/
    # rate_limiter.py's generic, cost-oriented API throughput limiter,
    # which for ANY signed-in non-admin account resolves to 100 req/min
    # here (tier="enterprise" 500rpm x the "/api/v1/auth/2fa/" 0.20
    # multiplier -- live-confirmed by reading that middleware's actual
    # decision path, api/middleware/rate_limiter.py:254-273). Against a
    # 6-digit TOTP code with valid_window=1 (~3 valid codes per 90s window
    # out of 1,000,000), that ceiling makes a sustained brute-force
    # guessing attack statistically expected to succeed within roughly 2-3
    # days of continuous requests -- not instant, but a real, completable
    # attack against the layer specifically meant to survive an already-
    # compromised password. /auth/login's own password step is protected
    # by the much stricter, purpose-built _check_auth_rate_limit (10
    # attempts/60s, escalating IP-level block) -- this brings the second
    # factor up to the same standard as the first, keyed on this request's
    # own JWT-verified user_id (not attacker-suppliable, unlike login's
    # body.user_id) so it cannot be evaded by claiming a different account.
    client_ip = request.client.host if request.client else "unknown"
    if not _check_auth_rate_limit(client_ip, user_id):
        raise HTTPException(
            status_code=429, detail="Забагато спроб. Спробуйте пізніше.")

    auth = _get_auth()
    cache = get_cache()

    pending = cache.get(f"totp_pending:{user_id}")
    if pending is not None:
        secret = pending["secret"]
        if not pyotp.TOTP(secret).verify(body.code, valid_window=1):
            raise HTTPException(status_code=400, detail="Невірний код підтвердження.")

        try:
            async with get_resilient_session() as session:
                # NOTE: raw CAST(:b AS json) is Postgres-only syntax — on
                # SQLite (dev fallback, or the K-328 failover mirror during
                # a real outage) it silently mangled the JSON array into
                # the literal string "0" (found live, 2026-08-03). A typed
                # bindparam lets SQLAlchemy's JSON type adapt correctly to
                # whichever dialect this session is actually bound to.
                update_stmt = text(
                    "UPDATE users SET two_factor_secret = :s, "
                    "two_factor_enabled = TRUE, "
                    "backup_codes_hash = :b "
                    "WHERE email = :u"
                ).bindparams(bindparam("b", type_=JSON))
                update_result = await session.execute(
                    update_stmt,
                    {
                        "s": secret,
                        "b": pending["backup_codes_hash"],
                        "u": user_id,
                    },
                )
                if update_result.rowcount == 0:
                    # No matching row — report the truth instead of a false
                    # "enabled" (found live: register_user() can leave a user
                    # existing only in JWTAuthManager's in-memory cache /
                    # PostgreSQL without a mirrored row in whichever target
                    # this session is bound to, e.g. the SQLite dev fallback).
                    raise HTTPException(
                        status_code=404,
                        detail="Запис користувача не знайдено — неможливо увімкнути 2FA.")
                await session.commit()
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Failed to persist 2FA enablement: {e}")
            raise HTTPException(
                status_code=500, detail="Не вдалося увімкнути 2FA. Спробуйте ще раз.")

        cache.delete(f"totp_pending:{user_id}")
        return TwoFactorVerifyResponse(success=True, enabled=True, message="2FA увімкнено.")

    # No pending setup — 2FA must already be enabled for this to succeed.
    try:
        async with get_resilient_session() as session:
            result = await session.execute(
                text(
                    "SELECT two_factor_secret, backup_codes_hash FROM users "
                    "WHERE email = :u"
                ),
                {"u": user_id},
            )
            row = result.first()
    except Exception as e:
        logger.error(f"Failed to load 2FA state: {e}")
        raise HTTPException(
            status_code=500, detail="Помилка перевірки 2FA. Спробуйте ще раз.")

    if row is None or row[0] is None:
        raise HTTPException(status_code=400, detail="2FA не увімкнено для цього акаунта.")

    secret = row[0]
    raw_backup = row[1]
    # Dialect divergence: asyncpg auto-decodes jsonb to a Python list, but
    # sqlite3/aiosqlite returns the raw JSON text — normalize both.
    if isinstance(raw_backup, str):
        backup_hashes = json.loads(raw_backup) if raw_backup else []
    else:
        backup_hashes = list(raw_backup or [])

    if pyotp.TOTP(secret).verify(body.code, valid_window=1):
        return TwoFactorVerifyResponse(success=True, enabled=True, message="Код підтверджено.")

    for i, hashed in enumerate(backup_hashes):
        if auth.verify_password(body.code, hashed):
            del backup_hashes[i]
            try:
                async with get_resilient_session() as session:
                    burn_stmt = text(
                        "UPDATE users SET backup_codes_hash = :b WHERE email = :u"
                    ).bindparams(bindparam("b", type_=JSON))
                    await session.execute(burn_stmt, {"b": backup_hashes, "u": user_id})
                    await session.commit()
            except Exception as e:
                logger.error(f"Failed to burn used backup code: {e}")
            return TwoFactorVerifyResponse(
                success=True, enabled=True, message="Резервний код прийнято.")

    raise HTTPException(status_code=400, detail="Невірний код підтвердження.")


@router.get("/auth/training-consent", response_model=TrainingConsentResponse,
            summary="Check whether Lab Assistant agent sessions may be used for training")
async def get_training_consent(request: Request) -> TrainingConsentResponse:
    """
    Read the caller's current training_consent flag. Defaults to False
    (opt-in) — a row missing the column value or the column itself never
    silently reads as True.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.failover import get_resilient_session

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    try:
        async with get_resilient_session() as session:
            result = await session.execute(
                text("SELECT training_consent FROM users WHERE email = :u"),
                {"u": user_id},
            )
            row = result.first()
    except Exception as e:
        logger.error(f"Failed to load training_consent: {e}")
        raise HTTPException(
            status_code=500, detail="Не вдалося завантажити налаштування згоди на навчання. Спробуйте ще раз.")

    return TrainingConsentResponse(training_consent=bool(row[0]) if row else False)


@router.put("/auth/training-consent", response_model=TrainingConsentResponse,
            summary="Set whether Lab Assistant agent sessions may be used for training")
async def set_training_consent(
    body: TrainingConsentRequest, request: Request
) -> TrainingConsentResponse:
    """
    Client-controlled opt-in/opt-out: does the Lab Assistant agent
    (api/utils/lab_agent.py) get to copy this user's conversation turns into
    the agent_training_examples corpus? Checked LIVE per-turn in
    agent_respond() — flipping this to False takes effect starting with the
    very next turn, not just new sessions.

    Turning consent ON pays a one-time credit bonus (never on the way back
    off — this is a reward for a voluntary choice, not something to farm by
    toggling). training_consent_bonus_claimed guards against a double-pay.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from sqlalchemy import text
    from api.db.failover import get_resilient_session

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    try:
        async with get_resilient_session() as session:
            update_result = await session.execute(
                text("UPDATE users SET training_consent = :v WHERE email = :u"),
                {"v": body.enabled, "u": user_id},
            )
            if update_result.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Запис користувача не знайдено — неможливо встановити згоду на навчання.")
            await session.commit()
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to persist training_consent: {e}")
        raise HTTPException(
            status_code=500, detail="Не вдалося оновити згоду на навчання. Спробуйте ще раз.")

    bonus_granted = False
    if body.enabled:
        try:
            async with get_resilient_session() as session:
                claim_result = await session.execute(
                    text(
                        "UPDATE users SET training_consent_bonus_claimed = TRUE "
                        "WHERE email = :u AND training_consent_bonus_claimed = FALSE"
                    ),
                    {"u": user_id},
                )
                await session.commit()
                bonus_granted = claim_result.rowcount > 0
        except Exception as e:
            logger.error(f"Training consent bonus claim check failed: {e}")

        if bonus_granted:
            try:
                from api.utils.credit_manager import add_credits
                await add_credits(
                    user_id, _TRAINING_CONSENT_BONUS_CREDITS,
                    operation_type="training_consent_bonus",
                )
            except Exception as e:
                logger.error(
                    f"Consent bonus claimed but add_credits failed for {user_id}: {e}")

    return TrainingConsentResponse(
        training_consent=body.enabled, bonus_credits_granted=bonus_granted)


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
    from api.db.failover import get_resilient_session

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))
    auth = _get_auth()

    stored_hash = auth._get_user_hash(user_id)
    if not stored_hash or not auth.verify_password(body.password, stored_hash):
        raise HTTPException(status_code=400, detail="Невірний пароль")

    # GDPR: anonymise + delete in one transaction. Done BEFORE revoking the
    # JWT / clearing the Redis OTP (2026-08-04 fix, was previously ordered
    # the other way around): `DELETE FROM users WHERE user_id = :u` referenced
    # a column that does not exist on `users` (real PK is `id`, real natural
    # key is `email` -- confirmed live against Postgres, same bug class as
    # change_password/verify_phone) and raised on every real call. With the
    # old ordering that meant the token was already revoked and the OTP
    # already deleted by the time the DB call blew up -- the user was kicked
    # out believing their data was erased while the row was still live.
    try:
        async with get_resilient_session() as session:
            await session.execute(
                # 2026-08-04 live find: `licenses` has no `customer_email`
                # column at all (real column is `user_id`, a VARCHAR holding
                # the account's email string on this table -- confirmed live
                # against Postgres) -- the GDPR anonymisation step had never
                # actually run successfully, it always raised.
                text(
                    "UPDATE licenses SET user_id = '<deleted>' WHERE user_id = :e"),
                {"e": user_id},
            )
            await session.execute(
                text("DELETE FROM users WHERE email = :u"),
                {"u": user_id},
            )
            await session.commit()
    except Exception as e:
        logger.error(f"Failed to erase account for {user_id}: {e}")
        raise HTTPException(
            status_code=500, detail="Не вдалося видалити акаунт. Спробуйте ще раз.")

    # Only revoke the session / clear OTP once the DB erasure actually succeeded.
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        auth.revoke_token(token)

    cache = get_cache()
    cache.delete(f"phone_otp:{user_id}")

    with auth._users_lock:
        auth._users.pop(user_id, None)

    return {
        "message": "Акаунт успішно видалено.",
        "gdpr_note": (
            "Фінансові записи анонімізовано згідно зі Ст.17(3)(e) юридичного обов'язку "
            "зберігання. Особисті ідентифікатори видалено."
        ),
    }
