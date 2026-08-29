"""
SpecnazGuard Middleware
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
  - SPECNAZ_GUARD_ENABLED=false disables the entire middleware
  - X-Specnaz-Threat-Score header added on high-score requests
    for Prometheus/Grafana monitoring

Usage in gateway.py:
    from api.middleware.specnaz_guard import specnaz_guard
    app.middleware("http")(specnaz_guard)
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import unquote  # Add URL decoding

from fastapi import Request
from fastapi.responses import Response

# Import ThreatLogger and ThreatNeutralizer
from holomisha.server.core.threat_logger import log_threat_detection
from holomisha.server.core.threat_neutralizer import neutralize_detected_threat
from utils.bounded_collections import BoundedDict

logger = logging.getLogger(__name__)

# ── Runtime flags ─────────────────────────────────────────────────────────────
_TEST_MODE = os.getenv("TEST_MODE", "").lower() == "true"
_ENABLED = os.getenv("SPECNAZ_GUARD_ENABLED", "true").lower() == "true"


def _cfg():
    """Lazy import to avoid a hard dependency at module load (mirrors the
    license_checker.py / rate_limiter.py ConfigManager pattern)."""
    try:
        from api.db.config_manager import config_manager
        return config_manager
    except Exception:
        return None


# ── Alliance thresholds — admin-tunable via GET/PUT /admin/config/specnaz.* ────
# Hardcoded fallbacks below are only used when ConfigManager/PG is unavailable.

def _threshold_guardian() -> float:
    cfg = _cfg()
    return cfg.get_float("specnaz.threshold_guardian", 0.5) if cfg else 0.5


def _threshold_singularity() -> float:
    cfg = _cfg()
    return cfg.get_float("specnaz.threshold_singularity", 0.8) if cfg else 0.8


# Backward-compatible module-level snapshots (tests import these names directly).
# Real per-request scoring always re-reads live via _threshold_guardian()/
# _threshold_singularity() so an admin config change takes effect immediately —
# these two constants are just the documented defaults.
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

def _load_adapter(name: str):
    """
    Load a holomisha adapter module via spec_from_file_location, exactly
    like holomisha/server/core/self_healing_pipeline.py does — NOT a normal
    `from holomisha.server.adapters.X import Y` package import. That
    package's own __init__.py eagerly imports every adapter (Scout, Tracer,
    GhostHunter, Sentinel, Oracle, Inquisitor, Architect, Validator,
    HardwareGuardian, ...), most of which are much heavier and were never
    part of the api image's Docker build — importing smith_adapter/
    exorcist_adapter normally would drag that whole chain in and fail on
    the first missing one. This loads only the single self-contained file
    actually needed (judge/smith/exorcist_adapter.py have no cross-adapter
    imports of their own).
    """
    import importlib.util as _ilu
    # __file__ = <repo_root>/api/middleware/specnaz_guard.py -> up 3 levels
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    adapter_dir = os.path.join(repo_root, "holomisha", "server", "adapters")
    spec = _ilu.spec_from_file_location(name, os.path.join(adapter_dir, f"{name}.py"))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load holomisha adapter: {name}")
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


# ── Repeated-attack tracker (per-process, bounded) ─────────────────────────────
# Keyed by (threat_type, client_ip) -> list of detection epoch timestamps
# within the current window. Per-worker only (each gunicorn worker has its
# own copy) — under multi-worker load this undercounts rather than
# overcounts, so the worst case is auto-tighten firing somewhat later than
# it would with a shared store, never firing on phantom activity.
_recent_threats: "BoundedDict" = BoundedDict(max_size=10_000)


def _score_threat(request: Request) -> float:
    """
    Score an HTTP request for threat indicators.

    Pure function — no network/disk I/O, no side effects. Reads scoring
    weights from ConfigManager's in-memory cache (dict lookup, not a DB
    call), so an admin edit via PUT /admin/config/specnaz.weight_* takes
    effect on the very next request with no restart.

    Default scoring (admin-tunable, see api/db/config_manager.py _DEFAULTS):
      +0.6  path traversal  (../ or percent-encoded variants)
      +0.5  SQL injection in query string
      +0.5  XSS pattern in query string
      +0.8  malicious User-Agent (sqlmap, nikto, burpsuite, …)
      +0.1  missing Accept header (scanner / automated client)
    """
    cfg = _cfg()
    def _w(key: str, default: float) -> float:
        return cfg.get_float(key, default) if cfg else default

    score = 0.0

    # Path traversal
    path_lower = request.url.path.lower()
    for pat in _TRAVERSAL:
        if pat in path_lower:
            score += _w("specnaz.weight_traversal", 0.6)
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

    if combined_query.strip():
        logger.debug("specnaz_guard: query_values=%s", combined_query[:150])

    for pat in _SQL_INJECT:
        if pat in combined_query:
            score += _w("specnaz.weight_sql_injection", 0.5)
            logger.debug("specnaz_guard: sqli_pattern=%s", pat)
            break
    for pat in _XSS:
        if pat in combined_query:
            score += _w("specnaz.weight_xss", 0.5)
            logger.debug("specnaz_guard: xss_pattern=%s", pat)
            break

    # Malicious User-Agent
    ua = request.headers.get("user-agent", "").lower()
    for pat in _BAD_UA:
        if pat in ua:
            score += _w("specnaz.weight_bad_user_agent", 0.8)
            break

    # Missing Accept header
    if not request.headers.get("accept"):
        score += _w("specnaz.weight_missing_accept", 0.1)

    return min(score, 1.0)


async def _maybe_auto_tighten(
    threat_type: str,
    client_ip: str,
    severity: str,
) -> Optional[Dict[str, Any]]:
    """
    Real Judge-free Smith→Exorcist→Apply loop.

    Records this detection, and if the same (threat_type, client_ip) pair
    has repeated >= specnaz.repeat_attack_count_trigger times within
    specnaz.repeat_attack_window_secs, generates a threshold_tuning patch
    (SmithAdapter), verifies it (ExorcistAdapter), and — only if approved —
    actually lowers the relevant specnaz.* coefficient live
    (specnaz_patch_applicator.apply_approved_patches).

    Returns the {smith, exorcist, applied} bundle when a patch was
    attempted, or None when nothing fired (below trigger, disabled, or the
    patch was rejected/produced no applicable action).
    """
    cfg = _cfg()
    if cfg and not cfg.get_bool("specnaz.auto_tighten_enabled", True):
        return None

    now = time.time()
    window = cfg.get_int("specnaz.repeat_attack_window_secs", 300) if cfg else 300
    trigger = cfg.get_int("specnaz.repeat_attack_count_trigger", 3) if cfg else 3

    track_key = f"{threat_type}|{client_ip}"
    timestamps: List[float] = list(_recent_threats.get(track_key, []))
    timestamps = [t for t in timestamps if now - t <= window]
    timestamps.append(now)
    _recent_threats[track_key] = timestamps

    if len(timestamps) < trigger:
        return None

    key = "specnaz.threshold_singularity" if severity == "CRITICAL" else "specnaz.threshold_guardian"
    default = 0.8 if severity == "CRITICAL" else 0.5
    current = cfg.get_float(key, default) if cfg else default

    finding = {
        "type":                    "repeated_attack_pattern",
        "severity":                severity,
        "threat_type":             threat_type,
        "client_ip":               client_ip,
        "occurrences":             len(timestamps),
        "window_secs":             window,
        "current_threshold_key":   key,
        "current_threshold_value": current,
        "tighten_step":            cfg.get_float("specnaz.auto_tighten_step", 0.05) if cfg else 0.05,
        "tighten_min":             cfg.get_float("specnaz.auto_tighten_min", 0.2) if cfg else 0.2,
    }

    try:
        smith_mod    = _load_adapter("smith_adapter")
        exorcist_mod = _load_adapter("exorcist_adapter")
        from api.utils.specnaz_patch_applicator import apply_approved_patches

        smith_result    = smith_mod.SmithAdapter().generate_from_findings([finding], verdict="REVIEW_NEEDED", risk=0.75)
        exorcist_result = exorcist_mod.ExorcistAdapter().verify(smith_result)
        applied         = await apply_approved_patches(smith_result, exorcist_result)

        # Reset the counter for this pair once a tighten attempt has been
        # made — otherwise the very next request would immediately re-fire
        # (the list would still be at/above trigger).
        _recent_threats[track_key] = []

        return {"smith": smith_result, "exorcist": exorcist_result, "applied": applied}
    except Exception as exc:
        logger.debug("specnaz_guard: auto_tighten_error=%s", exc)
        return None


async def _dispatch_coalition(
    threat_score: float,
    path: str,
    client_ip: str,
) -> None:
    """
    Background task: record a structured, honest log entry for a scored
    request. This middleware never blocks a request either way (see
    SpecnazGuardMiddleware below) -- this function's job is visibility,
    not defense, and it no longer pretends otherwise.

    K-180 (29.08.2026, partner: "надмірність та ускладнення не дають
    переваги... подвійне призначення" -- dual-purpose-era leftover audit):
    this used to also call neutralize_detected_threat() (holomisha/server/
    core/threat_neutralizer.py) and activate_guard_coalition() (holomisha
    CoalitionOrchestrator). Traced both end to end and found neither ever
    protects anything on the live request path:
      - neutralize_detected_threat()'s only reachable action here is
        _block_ip(), which appends the IP to data/ip_blocklist.json --
        a file NO other module in this codebase reads. Write-only,
        zero enforcement, confirmed by repo-wide grep. Its sibling
        _neutralize_file() does a real shutil.move() on a real path --
        never reachable from here (source_file is never passed), but the
        capability sat wired one refactor away from a real self-DoS risk
        (a false-positive score deleting/moving an app file) for no
        offsetting benefit.
      - _maybe_auto_tighten() only lowers THIS middleware's own
        threshold_guardian/threshold_singularity -- which gate nothing
        that blocks traffic (see __call__ below: always call_next).
        Tightening a threshold that controls no enforcement is a no-op
        dressed as an adaptive-defense loop.
      - activate_guard_coalition() (HTTP/direct/stub to holomisha's
        CoalitionOrchestrator) computes a "certainty" score and returns
        -- same pattern documented elsewhere in this codebase (see
        docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md): a real,
        honestly-computed number, but not a defensive action. Paid for
        with a real HTTP round-trip / CPU cost on every scored request.
    None of this touches _score_threat() itself (still real, still the
    X-Specnaz-Threat-Score header, still genuinely useful Prometheus/
    Grafana signal) or the underlying holomisha/threat_neutralizer
    modules (left in place, just no longer called from here -- easy to
    re-wire if a real enforcement action is ever built on top of them).
    """
    try:
        from api.utils.audit_logger import log_threat_detected
        from holomisha.server.core.threat_logger import log_threat_detection

        threshold_singularity = _threshold_singularity()
        alliance = (
            "SINGULARITY_GUARD"
            if threat_score >= threshold_singularity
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
        severity = "CRITICAL" if threat_score >= threshold_singularity else "HIGH"

        # Structured detection log — the actual, honest output of this
        # middleware: "a request scored this high, looked like this".
        log_threat_detection(
            threat_type=threat_type,
            severity=severity,
            detecting_agent="SpecnazGuardMiddleware",
            description=f"Threat score {threat_score:.3f} detected on {path}",
            source_data={
                "client_ip": client_ip,
                "path": path,
                "threat_score": threat_score,
                "alliance": alliance,
            },
        )

        # Audit-trail entry (separate store from the structured log above).
        await log_threat_detected(
            actor_ip=client_ip,
            path=path,
            threat_score=threat_score,
        )

        logger.warning(
            "specnaz_guard: scored alliance=%s threat=%.3f path=%s ip=%s "
            "(detection-only — see K-180, no enforcement action taken)",
            alliance, threat_score, path, client_ip,
        )
    except Exception as exc:
        logger.debug("specnaz_guard: dispatch_error=%s", exc)


class SpecnazGuardMiddleware:
    """
    Non-blocking holomisha coalition middleware.

    Implements the same callable-class pattern as RateLimiter and
    LicenseValidator so it integrates seamlessly with the gateway's
    app.middleware("http") registration.
    """

    async def __call__(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        logger.debug("specnaz_guard: processing %s", path)

        # Skip disabled mode and infrastructure paths
        if not _ENABLED or any(path.startswith(p) for p in _SKIP_PREFIXES):
            return await call_next(request)

        score = _score_threat(request)
        threshold_guardian = _threshold_guardian()
        threshold_singularity = _threshold_singularity()

        # Non-blocking: always forward the request, never drop it.
        # Dispatch coalition in background for high-threat requests.
        if score >= threshold_singularity:
            # SINGULARITY_GUARD level
            log_threat_detection(
                threat_type="CRITICAL_THREAT",
                severity="CRITICAL",
                detecting_agent="SpecnazGuardMiddleware",
                description=f"Threat score {score:.3f} on {path}",
            )
            if not _TEST_MODE:
                client_ip = request.client.host if request.client else "unknown"
                asyncio.create_task(
                    _dispatch_coalition(score, path, client_ip)
                )
        elif score >= threshold_guardian:
            # GUARDIAN_SITE level
            log_threat_detection(
                threat_type="SUSPICIOUS_ACTIVITY",
                severity="HIGH",
                detecting_agent="SpecnazGuardMiddleware",
                description=f"Threat score {score:.3f} on {path}",
            )
            if not _TEST_MODE:
                client_ip = request.client.host if request.client else "unknown"
                asyncio.create_task(
                    _dispatch_coalition(score, path, client_ip)
                )

        response = await call_next(request)
        # Add threat header only for requests above guardian threshold
        if score >= threshold_guardian:
            response.headers["X-Specnaz-Threat-Score"] = f"{score:.3f}"
        return response


# ── Singleton (mirrors rate_limiter / license_validator pattern) ──────────────
specnaz_guard = SpecnazGuardMiddleware()
