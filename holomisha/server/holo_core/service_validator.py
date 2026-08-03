"""
holomisha Service Token Validator (INT-03)
==========================================

Validates HMAC-SHA256 service tokens issued by A.B.S.O.L.U.T.E.

This module is the holomisha-side mirror of api/utils/service_auth.py.
It intentionally contains the same validation logic so holomisha can run
as an independent process (separate venv, separate container) without
importing from the A.B.S.O.L.U.T.E. codebase.

SECURITY CONTRACT:
  holomisha verifies: HMAC-SHA256(job_id:user_id:timestamp, INTER_SERVICE_SECRET)
  - Same INTER_SERVICE_SECRET env var on both sides
  - TTL 30s prevents replay attacks
  - Constant-time comparison prevents timing oracle
  - Missing secret → dev mode (warn, allow) not production block

ZERO DEPENDENCIES ON A.B.S.O.L.U.T.E.:
  Only stdlib: hashlib, hmac, os, time, logging
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import time
from typing import Optional, Tuple

logger = logging.getLogger("holomisha.service_validator")

_TOKEN_TTL_SECONDS = 30
_HEADER_TOKEN      = "x-service-token"
_HEADER_TIMESTAMP  = "x-service-timestamp"
_HEADER_JOB_ID     = "x-service-job-id"
_HEADER_USER_ID    = "x-service-user-id"


def _get_secret() -> Optional[bytes]:
    """Read INTER_SERVICE_SECRET from holomisha's environment."""
    s = os.getenv("INTER_SERVICE_SECRET", "").strip()
    return s.encode("utf-8") if s else None


def validate_service_token(
    token: str,
    timestamp_str: str,
    job_id: str,
    user_id: str = "",
) -> Tuple[bool, str]:
    """
    Validate HMAC-SHA256 service token from A.B.S.O.L.U.T.E.

    Returns (valid: bool, reason: str).

    Graceful degradation:
      - No INTER_SERVICE_SECRET → (True, "dev_mode") with WARNING log
      - Invalid token → (False, reason) — caller should return HTTP 401
    """
    secret = _get_secret()

    if not secret:
        logger.warning(
            "service_token_validation_skipped: INTER_SERVICE_SECRET not set "
            "(dev mode). Set in production to enforce inter-service auth."
        )
        return True, "dev_mode_no_secret"

    # Validate timestamp format
    try:
        ts = int(timestamp_str)
    except (ValueError, TypeError):
        logger.warning("service_token_invalid_timestamp: %r", timestamp_str)
        return False, "invalid_timestamp_format"

    # Validate TTL (allow ±30s for clock skew)
    age = int(time.time()) - ts
    if abs(age) > _TOKEN_TTL_SECONDS:
        logger.warning("service_token_expired: age=%ds ttl=%ds", age, _TOKEN_TTL_SECONDS)
        return False, f"token_expired_age={age}s"

    # Reconstruct HMAC and compare (constant-time)
    message = f"{job_id}:{user_id}:{timestamp_str}".encode("utf-8")
    expected = hmac.new(secret, message, hashlib.sha256).hexdigest()

    try:
        valid = hmac.compare_digest(
            expected.encode("utf-8"),
            token.encode("utf-8"),
        )
    except (TypeError, UnicodeEncodeError):
        return False, "comparison_error"

    if not valid:
        logger.warning("service_token_hmac_mismatch: job_id=%s", job_id)
        return False, "invalid_hmac_signature"

    logger.debug("service_token_valid: job_id=%s age=%ds", job_id, age)
    return True, "ok"


def extract_service_token_from_request(request) -> Tuple[str, str, str, str]:
    """
    Extract service token components from a FastAPI Request object.
    Returns (token, timestamp, job_id, user_id) — empty strings if headers missing.
    """
    headers = request.headers
    token     = headers.get(_HEADER_TOKEN, "")
    timestamp = headers.get(_HEADER_TIMESTAMP, "")
    job_id    = headers.get(_HEADER_JOB_ID, "")
    user_id   = headers.get(_HEADER_USER_ID, "")
    return token, timestamp, job_id, user_id


def require_service_token(request) -> Tuple[bool, str]:
    """
    High-level check: extract + validate from FastAPI request.
    Returns (valid: bool, reason: str).

    Usage in endpoint:
        valid, reason = require_service_token(request)
        if not valid:
            raise HTTPException(status_code=401, detail=f"Unauthorized: {reason}")
    """
    token, timestamp, job_id, user_id = extract_service_token_from_request(request)

    secret = _get_secret()
    if not secret:
        # Dev mode: no secret → allow but warn
        logger.warning(
            "require_service_token: INTER_SERVICE_SECRET not configured — "
            "inter-service auth disabled (dev mode)."
        )
        return True, "dev_mode_no_secret"

    # In production, all three headers are required
    if not token or not timestamp or not job_id:
        logger.warning(
            "require_service_token: missing headers token=%s ts=%s job=%s",
            bool(token), bool(timestamp), bool(job_id),
        )
        return False, "missing_service_auth_headers"

    return validate_service_token(token, timestamp, job_id, user_id)
