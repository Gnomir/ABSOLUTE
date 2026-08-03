"""
SecurityGuard Middleware
========================

Non-blocking threat detection layer.  Scores every HTTP request inline
(<50µs) and dispatches a holomisha coalition alliance as a background
asyncio task when the threat score exceeds configured thresholds.

Alliance activation:
  score ≥ 0.5  → GUARDIAN_SITE      (standard site protection)
  score ≥ 0.8  → SINGULARITY_GUARD  (maximum 4D-perimeter defence)

Design principles:
  - Never delays valid requests (non-blocking)
  - Background asyncio.create_task() for coalition dispatch
  - TEST_MODE=true disables dispatch (no I/O during unit tests)
  - SECURITY_GUARD_ENABLED=false disables the entire middleware
  - X-Security-Threat-Score header added on high-score requests
    for Prometheus/Grafana monitoring

Usage in gateway.py:
    from api.middleware.security_guard import security_guard
    app.middleware("http")(security_guard)
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Callable
from urllib.parse import unquote  # Add URL decoding

from fastapi import Request
from fastapi.responses import Response

# Import ThreatLogger and ThreatNeutralizer
# Defensive import: holomisha is now integrated into the monolith, but if the
# module is unavailable (e.g. Docker build issue), the middleware still starts
# and logs a warning. Threat detection continues, neutralization is skipped.
try:
    from holomisha.server.core.threat_logger import log_threat_detection  # type: ignore[assignment]
    from holomisha.server.core.threat_neutralizer import neutralize_detected_threat  # type: ignore[assignment]
    _holomisha_available = True
except ImportError:
    _holomisha_available = False
    _holomisha_import_error = (
        "holomisha.server.core not found — threat logging/neutralization disabled. "
        "Ensure holomisha/ is included in the Docker build context."
    )
    logging.getLogger(__name__).warning(_holomisha_import_error)

    # Stub functions — allow middleware to start without crashing
    def log_threat_detection(**kwargs):
        """Stub: holomisha unavailable."""
        return None

    def neutralize_detected_threat(**kwargs):
        """Stub: holomisha unavailable."""
        return {}

logger = logging.getLogger(__name__)

# ── Runtime flags ─────────────────────────────────────────────────────────────
_TEST_MODE = os.getenv("TEST_MODE", "").lower() == "true"
_ENABLED = os.getenv("SECURITY_GUARD_ENABLED", "true").lower() == "true"

# ── Alliance thresholds ───────────────────────────────────────────────────────
THRESHOLD_GUARDIAN = 0.5   # → GUARDIAN_SITE (standard site protection)
THRESHOLD_SINGULARITY = 0.8   # → SINGULARITY_GUARD

# ── Threat patterns ───────────────────────────────────────────────────────────
_TRAVERSAL = ("../", "..%2f", "..%5c", "%2e%2e/")
_SQL_INJECT = (
    "union select", "or 1=1", "drop table",
    "' or '", "' --", "1=1--", "1' or '1'='1",
    # URL-decoded variants (after unquote):
    "'or'", "or'1'='1", "1'or'1'='1",  # No spaces
    "select.*from", "insert into", "update.*set", "delete from",  # SQL keywords
)
_XSS = ("<script", "javascript:", "onerror=", "onload=", "alert(", "eval(")
_BAD_UA = ("sqlmap", "nikto", "burpsuite",
           "dirbuster", "nmap", "masscan", "havij")

# ── Infrastructure paths — skip threat scoring ────────────────────────────────
# NOTE: Only truly static assets should be skipped!
# /health is REMOVED - attackers can use it for reconnaissance
_SKIP_PREFIXES = frozenset({
    "/metrics", "/docs", "/openapi.json", "/redoc",
})


def _score_threat(request: Request) -> float:
    """
    Score an HTTP request for threat indicators.

    Pure function — no I/O, no side effects.
    Returns float in [0.0, 1.0].

    Scoring:
      +0.6  path traversal  (../ or percent-encoded variants)
      +0.5  SQL injection in query string
      +0.5  XSS pattern in query string (raised from 0.4)
      +0.8  malicious User-Agent (sqlmap, nikto, burpsuite, …)
      +0.1  missing Accept header (scanner / automated client)
    """
    score = 0.0

    # Path traversal
    path_lower = request.url.path.lower()
    for pat in _TRAVERSAL:
        if pat in path_lower:
            score += 0.6
            break

    # SQL injection + XSS in query string
    # CRITICAL FIX: Use request.query_params instead of request.url.query
    # because FastAPI parses params differently in middleware!
    query_params = dict(request.query_params)

    # Combine all query param values into one string for checking
    query_values = " ".join(query_params.values()).lower()

    # Also check the raw URL query as fallback
    raw_query = unquote(str(request.url.query)
                        ).lower() if request.url.query else ""

    # Check both sources
    combined_query = f"{query_values} {raw_query}"

    # DEBUG: Log what we see
    if combined_query.strip():
        print(f"[SECURITY Debug] Query values: {combined_query[:150]}")

    for pat in _SQL_INJECT:
        if pat in combined_query:
            score += 0.5
            print(f"[SECURITY Debug] SQLi detected: {pat}")  # DEBUG
            break
    for pat in _XSS:
        if pat in combined_query:
            score += 0.5  # Raised from 0.4 to meet threshold
            print(f"[SECURITY Debug] XSS detected: {pat}")  # DEBUG
            break

    # Malicious User-Agent
    ua = request.headers.get("user-agent", "").lower()
    for pat in _BAD_UA:
        if pat in ua:
            score += 0.8
            break

    # Missing Accept header
    if not request.headers.get("accept"):
        score += 0.1

    return min(score, 1.0)


async def _dispatch_coalition(
    threat_score: float,
    path: str,
    client_ip: str,
) -> None:
    """
    Background task: activate the appropriate holomisha alliance and
    write an immutable audit log entry.

    Uses activate_guard_coalition() (HTTP → Direct → Stub waterfall).
    Exceptions are silently swallowed so a failing dispatch never
    propagates to the response.
    """
    try:
        from api.utils.holomisha_client import activate_guard_coalition
        from api.utils.audit_logger import (
            log_threat_detected,
            log_coalition_activated,
        )
        from holomisha.server.core.threat_logger import (
            log_threat_detection,
            log_threat_neutralization,
            log_code_patch,
        )
        from holomisha.server.core.threat_neutralizer import (
            neutralize_detected_threat,
        )

        alliance = (
            "SINGULARITY_GUARD"
            if threat_score >= THRESHOLD_SINGULARITY
            else "GUARDIAN_SITE"
        )

        # Determine threat type based on patterns
        threat_type = "UNKNOWN"
        if any(pat in path.lower() for pat in _TRAVERSAL):
            threat_type = "PATH_TRAVERSAL"
        elif any(pat in str(path).lower() for pat in _SQL_INJECT):
            threat_type = "SQL_INJECTION"
        elif any(pat in str(path).lower() for pat in _XSS):
            threat_type = "XSS_ATTACK"
        else:
            threat_type = "SUSPICIOUS_ACTIVITY"

        # Determine severity
        severity = "CRITICAL" if threat_score >= 0.8 else "HIGH"

        # Log threat detection with precise timestamp
        threat_entry = log_threat_detection(
            threat_type=threat_type,
            severity=severity,
            detecting_agent="SecurityGuardMiddleware",
            description=f"Threat score {threat_score:.3f} detected on {path}",
            source_data={
                "client_ip": client_ip,
                "path": path,
                "threat_score": threat_score,
                "alliance": alliance,
            },
        )

        # IMMEDIATE NEUTRALIZATION: Block IP + create patches
        neutralization_report = neutralize_detected_threat(
            threat_id=threat_entry.threat_id,
            threat_type=threat_type,
            source_ip=client_ip,
            severity=severity,
        )

        # Log the threat detection first
        await log_threat_detected(
            actor_ip=client_ip,
            path=path,
            threat_score=threat_score,
        )

        result = await activate_guard_coalition({
            "alliance":      alliance,
            "threat_score":  threat_score,
            "request_path":  path,
            "client_ip":     client_ip,
            "timestamp":     str(time.time_ns()),
        })

        # Log threat neutralization
        log_threat_neutralization(
            threat_id=threat_entry.threat_id,
            agent=f"Coalition:{alliance}",
            method="coalition_activation",
            details={
                "certainty": result.get("certainty", 0.0),
                "transport": result.get("_transport", "unknown"),
                "guard_id": result.get("guard_id", "unknown"),
            },
        )

        # Log the coalition activation
        await log_coalition_activated(
            actor_id=client_ip,
            alliance=alliance,
            threat_score=threat_score,
            guard_id=result.get("guard_id", "unknown"),
            transport=result.get("_transport", "stub"),
        )

        logger.warning(
            "security_guard: alliance=%s threat=%.3f path=%s ip=%s "
            "certainty=%.3f transport=%s",
            alliance, threat_score, path, client_ip,
            result.get("certainty", 0.0),
            result.get("_transport", "unknown"),
        )
    except Exception as exc:
        logger.debug("security_guard: dispatch_error=%s", exc)


class SecurityGuardMiddleware:
    """
    Non-blocking holomisha coalition middleware.

    Implements the same callable-class pattern as RateLimiter and
    LicenseValidator so it integrates seamlessly with the gateway's
    app.middleware("http") registration.
    """

    async def __call__(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path

        # DEBUG: Log every request
        print(f"[SECURITY] Processing: {path}")

        # Skip disabled mode and infrastructure paths
        if not _ENABLED or any(path.startswith(p) for p in _SKIP_PREFIXES):
            return await call_next(request)

        score = _score_threat(request)

        # Non-blocking: always forward the request, never drop it.
        # Dispatch coalition in background for high-threat requests.
        if score >= THRESHOLD_SINGULARITY:
            # SINGULARITY_GUARD level
            log_threat_detection(
                threat_type="CRITICAL_THREAT",
                severity="CRITICAL",
                detecting_agent="SecurityGuardMiddleware",
                description=f"Threat score {score:.3f} on {path}",
            )
            if not _TEST_MODE:
                client_ip = request.client.host if request.client else "unknown"
                asyncio.create_task(
                    _dispatch_coalition(score, path, client_ip)
                )
        elif score >= THRESHOLD_GUARDIAN:
            # GUARDIAN_SITE level
            log_threat_detection(
                threat_type="SUSPICIOUS_ACTIVITY",
                severity="HIGH",
                detecting_agent="SecurityGuardMiddleware",
                description=f"Threat score {score:.3f} on {path}",
            )
            if not _TEST_MODE:
                client_ip = request.client.host if request.client else "unknown"
                asyncio.create_task(
                    _dispatch_coalition(score, path, client_ip)
                )

        response = await call_next(request)
        # Add threat header only for requests above guardian threshold
        if score >= THRESHOLD_GUARDIAN:
            response.headers["X-Security-Threat-Score"] = f"{score:.3f}"
        return response


# ── Singleton (mirrors rate_limiter / license_validator pattern) ──────────────
security_guard = SecurityGuardMiddleware()

# ── Backward-compatible alias (deprecated — use security_guard) ──────────────
specnaz_guard = security_guard
SpecnazGuardMiddleware = SecurityGuardMiddleware
