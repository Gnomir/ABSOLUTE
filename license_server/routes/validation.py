"""
A.B.S.O.L.U.T.E. License Server — Validation Routes
Real license validation with PostgreSQL + hardware binding + threat detection

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import time
from typing import Dict

from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel, Field

from license_server.auth import validate_license_key
from license_server.db import Database
from license_server.models import ValidationRequest, ValidationResponse
from license_server.threat_detector import ThreatDetector
from license_server.two_factor_auth import TwoFactorAuthenticator
from utils.validators import get_real_client_ip

router = APIRouter()


# ── Request models ────────────────────────────────────────────────────────────

class ChallengeValidationRequest(BaseModel):
    """Body of `POST /validate-with-challenge` (SEC-006 / ISS-060).

    This endpoint used to take an untyped `body: Dict` and hand-check only
    that the three fields were non-empty. That meant no length bound on any
    of them on the one route that is reachable *before* a license is
    validated: a caller could post a multi-megabyte `license_key` and it
    would travel into the 2FA lookup and the audit log untouched.

    The bounds below are not invented here — they are the contract that
    `tests/unit/test_license_security.py::TestPydanticModelValidation` and
    `license_server/docs/LICENSE_SERVER_TECHNICAL_ABSTRACT.md` (line 312,
    "Pydantic `ChallengeValidationRequest`") have both asserted for months
    while the model did not exist at all. The test failed on the import, so
    nothing ever reported the gap.

    Field values are NOT sanitised for SQL or HTML here on purpose: every
    query downstream is parameterised, and nothing renders these strings as
    markup. Escaping them at the edge would corrupt legitimate keys while
    adding no protection — the length bound is the real control.
    """

    license_key: str = Field(..., min_length=1, max_length=100)
    hardware_fingerprint: str = Field(..., min_length=1, max_length=128)
    challenge_code: str = Field(..., min_length=4, max_length=10)


# ── Shared helpers ────────────────────────────────────────────────────────────

def _get_db() -> Database:
    # Import here to avoid circular import at module load time
    return __import__("license_server.main", fromlist=["get_db"]).get_db()


def _get_threat_detector() -> ThreatDetector:
    return __import__(
        "license_server.main", fromlist=["get_threat_detector"]
    ).get_threat_detector()


def _get_two_factor_auth() -> TwoFactorAuthenticator:
    return __import__(
        "license_server.main", fromlist=["get_two_factor_auth"]
    ).get_two_factor_auth()


def _get_client_ip(request: Request) -> str:
    """Client IP for audit logging and threat scoring.

    ISS-060 (10.11.2026): this used to return the first `X-Forwarded-For`
    entry whenever the header was present, with no check on who sent it —
    so any client could choose the IP recorded against its own validation
    attempts and threat score. `TRUSTED_PROXY_HOST`, which
    `tests/unit/test_license_security.py::TestIPSpoofingPrevention` has
    always asserted on, was read by no code in this package.

    There is now one trust model for the whole repository:
    `utils.validators.get_real_client_ip` (K-92 — trusts nothing unless a
    proxy is explicitly opted in). `TRUSTED_PROXY_HOST` names a single host,
    so it is handed over as that host's /32.
    """
    host = os.environ.get("TRUSTED_PROXY_HOST", "").strip()
    return get_real_client_ip(request, trusted_cidrs=f"{host}/32" if host else "")


async def _log_validation(
    db: Database,
    license_key: str,
    ip: str,
    hardware_id: str,
    user_agent: str,
    result: str,
    threat_level: str,
    geographic_location: Dict,
):
    """Append validation event to audit log.

    CRIT-02 FIX (2026-08-04 audit): `db` is the unified `Database`
    abstraction (license_server.db.Database), not a raw asyncpg.Pool —
    it has no `.acquire()`, only fetchrow/fetchval/fetchall/execute.

    Column list matches the real production schema
    (init_db.py::CREATE TABLE validation_logs) — the previous version
    inserted into columns (`license_id`, `response_time_ms`) that don't
    exist there.
    """
    try:
        await db.execute(
            """
            INSERT INTO validation_logs
                (license_key, ip_address, hardware_id, user_agent,
                 geographic_location, validation_result, threat_level,
                 validated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
            """,
            license_key, ip, hardware_id, user_agent,
            geographic_location, result, threat_level,
        )
    except Exception:
        pass   # log failure must never break the validation response


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/validate", response_model=ValidationResponse)
async def validate_license(
    body: ValidationRequest,
    request: Request,
    db: Database = Depends(_get_db),
    threat_det: ThreatDetector = Depends(_get_threat_detector),
):
    """
    Validate license key with hardware binding.

    Called by A.B.S.O.L.U.T.E. engine on every startup and periodically.

    Flow:
      1. Threat pre-check (IP reputation, rate abuse, replay, geo)
      2. DB lookup + hardware binding
      3. Issue AES-256-GCM + JWT session token
      4. Write validation log
    """
    t0 = time.perf_counter()
    ip = _get_client_ip(request)
    user_agent = request.headers.get("User-Agent", "unknown")

    # 1. Threat pre-check
    # CRIT-03 FIX (2026-08-04 audit): ThreatDetector has no `.analyze()`
    # method — the real method is `analyze_validation_request()`, taking
    # 5 real args and returning {"allowed", "threat_level", "block_reason",
    # "action"}, not {"score", "blocked"}.
    threat_level = "none"
    try:
        threat_result = await threat_det.analyze_validation_request(
            license_key=body.license_key,
            hardware_id=body.hardware_fingerprint,
            ip_address=ip,
            user_agent=user_agent,
            geographic_location=body.geographic_location,
        )
        threat_level = threat_result.get("threat_level", "none")
        if not threat_result.get("allowed", True):
            raise HTTPException(
                status_code=403,
                detail={
                    "error_code": "THREAT_DETECTED",
                    "error_message": threat_result.get("block_reason")
                    or "Request blocked by threat detection",
                },
            )
    except HTTPException:
        raise
    except Exception:
        pass   # threat detector failure is non-fatal

    # 2. Core validation (DB query + hardware binding)
    response = await validate_license_key(
        license_key=body.license_key,
        hardware_fingerprint=body.hardware_fingerprint,
        db_pool=db,
    )

    # 3. Async audit log (never blocks the response on failure)
    # CRIT-02 FIX: direct db.execute()/db.fetchrow(), no `.acquire()`.
    await _log_validation(
        db, body.license_key, ip,
        body.hardware_fingerprint, user_agent,
        "success" if response.valid else "failed",
        threat_level, body.geographic_location,
    )

    return response


@router.post("/validate-with-challenge", response_model=ValidationResponse)
async def validate_with_challenge(
    body: ChallengeValidationRequest,
    request: Request,
    db: Database = Depends(_get_db),
    totp: TwoFactorAuthenticator = Depends(_get_two_factor_auth),
):
    """
    Validate license when risk-based 2FA was triggered.

    Expects body:
        {
          "license_key": str,
          "hardware_fingerprint": str,
          "challenge_code": str   # code from /2fa send flow
        }
    """
    # ISS-060: presence AND length are now enforced by
    # ChallengeValidationRequest before this body runs, so the hand-rolled
    # `if not all([...])` check below is gone -- FastAPI returns 422 with
    # per-field detail instead of one flat message.
    license_key = body.license_key
    hardware_fp = body.hardware_fingerprint
    challenge_code = body.challenge_code

    # SEC-03 FIX (2026-08-04 audit): the real class is
    # `TwoFactorAuthenticator` (imported via the shared, correctly
    # constructed instance from main.py — not a bare, argument-less
    # `TwoFactorAuth()`, which doesn't exist). `verify_code()` is keyed
    # by the same `destination` string used when the code was sent; this
    # endpoint has no separate phone/email context, so the license key
    # itself is the destination namespace (matches how a real challenge
    # would have to have been issued via `send_verification_code()`).
    result = await totp.verify_code(destination=license_key, code=challenge_code)
    if not result.get("success", False):
        raise HTTPException(
            status_code=401,
            detail={
                "error_code": "INVALID_2FA",
                "error_message": result.get("error", "Invalid challenge code"),
            },
        )

    # Proceed with normal validation
    return await validate_license_key(
        license_key=license_key,
        hardware_fingerprint=hardware_fp,
        db_pool=db,
    )


@router.get("/status/{license_key}")
async def get_license_status(
    license_key: str,
    db: Database = Depends(_get_db),
):
    """
    Public license status (no sensitive data returned).
    Used by clients to check remaining validity without full validation.
    """
    row = await db.fetchrow(
        """
        SELECT license_key, tier, status, expires_at, modules
        FROM licenses
        WHERE license_key = $1
        """,
        license_key,
    )

    if not row:
        raise HTTPException(status_code=404, detail="License not found")

    expires_at = row["expires_at"]
    return {
        "license_key": row["license_key"],
        "tier": row["tier"],
        "status": row["status"],
        "expires_at": expires_at.isoformat() if hasattr(expires_at, "isoformat") else expires_at,
        "modules": row["modules"] or [],
    }
