"""
A.B.S.O.L.U.T.E. License Server — Validation Routes
Real license validation with PostgreSQL + hardware binding + threat detection

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import time
from typing import Dict

import asyncpg
from fastapi import APIRouter, HTTPException, Depends, Request

from license_server.auth import validate_license_key, LicenseAuthenticator
from license_server.models import ValidationRequest, ValidationResponse
from license_server.fingerprint import HardwareFingerprint
from license_server.threat_detector import ThreatDetector

router = APIRouter()


# ── Shared helpers ────────────────────────────────────────────────────────────

def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def _log_validation(
    db: asyncpg.Pool,
    license_id,
    ip: str,
    hardware_id: str,
    user_agent: str,
    result: str,
    threat_score: float,
    response_ms: int,
):
    """Append validation event to audit log."""
    try:
        async with db.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO validation_logs
                    (license_id, ip_address, hardware_id, user_agent,
                     validation_result, threat_score, response_time_ms)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                license_id, ip, hardware_id, user_agent,
                result, threat_score, response_ms,
            )
    except Exception:
        pass   # log failure must never break the validation response


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/validate", response_model=ValidationResponse)
async def validate_license(
    body: ValidationRequest,
    request: Request,
    db: asyncpg.Pool = Depends(
        # Import here to avoid circular import at module load time
        lambda: __import__(
            "license_server.main", fromlist=["get_db"]
        ).get_db()
    ),
    threat_det: ThreatDetector = Depends(
        lambda: __import__(
            "license_server.main", fromlist=["get_threat_detector"]
        ).get_threat_detector()
    ),
):
    """
    Validate license key with hardware binding.

    Called by A.B.S.O.L.U.T.E. engine on every startup and periodically.

    Flow:
      1. Threat pre-check (IP reputation, rate abuse)
      2. DB lookup + hardware binding
      3. Issue AES-256-GCM + JWT session token
      4. Write validation log
    """
    t0 = time.perf_counter()
    ip = _get_client_ip(request)
    user_agent = request.headers.get("User-Agent", "unknown")

    # 1. Threat pre-check
    threat_score = 0.0
    try:
        threat_result = await threat_det.analyze(ip, body.license_key)
        threat_score = threat_result.get("score", 0.0)
        if threat_result.get("blocked", False):
            raise HTTPException(
                status_code=403,
                detail={
                    "error_code": "THREAT_DETECTED",
                    "error_message": "Request blocked by threat detection",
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

    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    # 3. Async audit log (fire-and-forget, never blocks response)
    if response.license_key:
        async with db.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id FROM licenses WHERE license_key = $1",
                response.license_key,
            )
            license_id = row["id"] if row else None
        await _log_validation(
            db, license_id, ip,
            body.hardware_fingerprint, user_agent,
            "valid" if response.valid else "invalid",
            threat_score, elapsed_ms,
        )

    return response


@router.post("/validate-with-challenge", response_model=ValidationResponse)
async def validate_with_challenge(
    body: Dict,
    request: Request,
    db: asyncpg.Pool = Depends(
        lambda: __import__(
            "license_server.main", fromlist=["get_db"]
        ).get_db()
    ),
):
    """
    Validate license when risk-based 2FA was triggered.

    Expects body:
        {
          "license_key": str,
          "hardware_fingerprint": str,
          "challenge_code": str   # 6-digit TOTP
        }
    """
    from license_server.two_factor_auth import TwoFactorAuth

    license_key = body.get("license_key", "")
    hardware_fp = body.get("hardware_fingerprint", "")
    challenge_code = body.get("challenge_code", "")

    if not all([license_key, hardware_fp, challenge_code]):
        raise HTTPException(
            status_code=422,
            detail="license_key, hardware_fingerprint and challenge_code required",
        )

    # Verify 2FA code
    totp = TwoFactorAuth()
    if not totp.verify_challenge(license_key, challenge_code):
        raise HTTPException(
            status_code=401,
            detail={"error_code": "INVALID_2FA", "error_message": "Invalid challenge code"},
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
    db: asyncpg.Pool = Depends(
        lambda: __import__(
            "license_server.main", fromlist=["get_db"]
        ).get_db()
    ),
):
    """
    Public license status (no sensitive data returned).
    Used by clients to check remaining validity without full validation.
    """
    async with db.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT license_key, tier, status, expires_at, modules
            FROM licenses
            WHERE license_key = $1
            """,
            license_key,
        )

    if not row:
        raise HTTPException(status_code=404, detail="License not found")

    return {
        "license_key": row["license_key"],
        "tier": row["tier"],
        "status": row["status"],
        "expires_at": row["expires_at"].isoformat() if row["expires_at"] else None,
        "modules": row["modules"] or [],
    }
