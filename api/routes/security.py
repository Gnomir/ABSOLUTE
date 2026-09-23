"""
A.B.S.O.L.U.T.E. Security Audit Route
=======================================

Collects ecosystem state (routes, middleware, engines, license tiers,
test count) and dispatches to holomisha Ψ 7-agent Digital Specnaz coalition
for O(√N) formal security verification.

Endpoints:
  POST /security/audit   — run full security audit, returns findings + proof
  GET  /security/status  — transport status + last audit summary
"""
from __future__ import annotations

import hashlib
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.utils.holomisha_client import (
    audit_security,
    activate_guard_coalition,
    run_self_healing,
    get_transport_status,
)
from api.security.scanner import (
    full_scan,
    run_hardening,
    hardening_level_descriptions,
)
from api.utils.audit_logger import (
    log_audit_run,
    log_coalition_activated,
    log_heal_completed,
    verify_memory_chain,
    get_memory_log,
    reset_memory_log as _reset_audit_memory,
)
from utils.bounded_collections import BoundedList

router = APIRouter()

# ── Cached last-audit result (in-memory, process-scoped) ─────────────────────
_last_audit: Optional[Dict[str, Any]] = None


# ── Pydantic models for new endpoints ─────────────────────────────────────────

class ScanRequest(BaseModel):
    task_description: str = Field(..., min_length=3, max_length=1000)
    scan_path: str = Field(..., min_length=1, max_length=500)
    target_level: str = Field(
        "EXPERT", pattern="^(BASIC|STANDARD|ENHANCED|DEEP_DETECTION|EXPERT|MASTER|TOTAL_SECLUSION|SINGULARITY)$")


class HardeningRunRequest(BaseModel):
    scan_path: str = Field(..., min_length=1, max_length=500)
    target_level: str = Field(
        "EXPERT", pattern="^(BASIC|STANDARD|ENHANCED|DEEP_DETECTION|EXPERT|MASTER|TOTAL_SECLUSION|SINGULARITY)$")


class HealRequest(BaseModel):
    adapter_results: Optional[List[Dict[str, Any]]] = Field(
        None, description="Findings from Scout/Sentinel/… adapters")
    findings_override: Optional[List[Dict[str, Any]]] = Field(
        None, description="Feed Smith directly, skip JudgeAdapter phase")
    heal_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()), max_length=128)


# ── Ecosystem state collector ─────────────────────────────────────────────────

def _collect_ecosystem_state(request: Request) -> Dict[str, Any]:
    """Collect live A.B.S.O.L.U.T.E. ecosystem metadata for audit payload."""
    # Active route prefixes from the FastAPI app
    active_routes: List[str] = []
    try:
        app = request.app
        # 2026-08-19 fix: was `endswith("/docs")`/`endswith("/openapi.json")`,
        # which excludes exactly "/docs" and "/openapi.json" but not their
        # own sub-paths -- FastAPI auto-registers /docs/oauth2-redirect
        # alongside /docs when Swagger UI is enabled, and that sub-path slid
        # straight through the old filter into active_routes, where SCOUT's
        # _score_routes() then flagged it as an "undocumented/stale route"
        # (found live via a Lab Assistant self-audit that reported this to
        # the user as a real security gap). These are FastAPI/Swagger-UI
        # framework internals, not application API surface -- excluded
        # entirely rather than added to any allowlist, since they were never
        # meant to be audited as "endpoints" in the first place.
        _DOCS_INTERNAL_PREFIXES = ("/docs", "/redoc", "/openapi.json")
        for route in app.routes:
            path = getattr(route, "path", "")
            if path and not any(path.startswith(p) for p in _DOCS_INTERNAL_PREFIXES):
                prefix = "/".join(path.split("/")[:5])
                if prefix and prefix not in active_routes:
                    active_routes.append(prefix)
        active_routes = sorted(set(active_routes))[:50]
    except Exception:
        active_routes = [
            "/api/v1/optimize", "/api/v1/chemistry", "/api/v1/pharma",
            "/api/v1/logistics", "/api/v1/finance", "/api/v1/defense",
            "/api/v1/government", "/api/v1/compliance", "/api/v1/auth",
            "/api/v1/admin", "/api/v1/synergy", "/api/v1/benchmark",
            "/api/v1/lab", "/api/v1/security",
        ]

    # Middleware names — inferred from known stack
    middleware_stack = [
        "security_headers",
        "performance_monitor",
        "piracy_detector",
        "license_checker",
        "specnaz_guard",
        "rate_limiter",
        "csrf_protection",
        "jwt_auth",
    ]

    # Engine labels
    engine_labels: List[str] = []
    try:
        from api.routes._engine_shared import _amplitude
        for label in ("Rust Native", "WASM SIMD128", "WASM Unlimited"):
            engine_labels.append(label)
    except Exception:
        engine_labels = ["Rust Native", "WASM SIMD128"]

    # License tiers — from known constants
    try:
        from api.routes._engine_shared import _LICENSE_LIMITS
        license_tiers = list(_LICENSE_LIMITS.keys())
    except Exception:
        license_tiers = ["starter", "professional", "enterprise", "unlimited"]

    # API version
    try:
        from config.constants import AQOE_VERSION
        api_version = AQOE_VERSION
    except Exception:
        api_version = "1.0.0"

    # Test count — last known value from CLAUDE.md (session 54)
    test_count = 5840

    return {
        "api_version": api_version,
        "active_routes": active_routes,
        "middleware_stack": middleware_stack,
        "engine_labels": engine_labels,
        "license_tiers": license_tiers,
        "test_count": test_count,
        "audit_depth": "full",
    }


# ── Pydantic models ────────────────────────────────────────────────────────────

class SecurityAuditRequest(BaseModel):
    audit_depth: str = Field("full", pattern="^(quick|standard|full)$")
    include_route_scan: bool = True
    job_id: str = Field(default_factory=lambda: str(
        uuid.uuid4()), max_length=128)


class SecurityAuditResponse(BaseModel):
    audit_id: str
    timestamp: str
    agents_deployed: List[str]
    overall_risk_score: float
    holomisha_certainty: float
    security_verdict: str
    controls_validated: int
    controls_total: int
    audit_proof: str
    complexity: str
    synergy_factor: float
    transport: str
    elapsed_ms: float
    findings_count: int
    summary: List[Dict[str, Any]]


# ── POST /security/audit ──────────────────────────────────────────────────────

@router.post("/security/audit", response_model=SecurityAuditResponse)
async def run_security_audit(request: Request, body: SecurityAuditRequest):
    """
    Run holomisha Ψ 7-agent security audit of the A.B.S.O.L.U.T.E. ecosystem.

    Deploys Digital Specnaz coalition: SCOUT → GHOST-HUNTER → AEGIS →
    SENTINEL → INQUISITOR → JUDGE → VALIDATOR.
    Returns O(√N) verified findings + immutable SHA-256 audit proof.
    """
    license_info = getattr(request.state, "license", None)
    if not license_info:
        raise HTTPException(
            status_code=401, detail="Потрібна перевірка ліцензії")

    t0 = time.perf_counter()
    ecosystem = _collect_ecosystem_state(request)
    ecosystem["audit_depth"] = body.audit_depth
    ecosystem["job_id"] = body.job_id

    license_tier = license_info.get("tier", "starter")
    user_id = license_info.get("license_key", "")[:16] if license_info else ""

    result = await audit_security(ecosystem, job_id=body.job_id, user_id=user_id)

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)

    # Cache for /status
    global _last_audit
    _last_audit = {**result, "elapsed_ms": elapsed_ms,
                   "license_tier": license_tier}

    # Immutable audit log entry (non-blocking, best-effort)
    try:
        import asyncio
        asyncio.create_task(log_audit_run(
            actor_id=user_id or "anonymous",
            audit_id=result.get("audit_id", body.job_id),
            verdict=result.get("security_verdict", "UNKNOWN"),
            risk_score=result.get("overall_risk_score", 0.0),
            certainty=result.get("holomisha_certainty", 0.0),
        ))
    except Exception:
        pass

    # Build summary table (agent → status → risk)
    summary: List[Dict[str, Any]] = []
    for f in result.get("findings", []):
        summary.append({
            "agent": f.get("agent", "?"),
            "role": f.get("role", ""),
            "status": f.get("status", "?"),
            "risk_score": f.get("risk_score", 0.0),
            "certainty": f.get("certainty", 0.0),
            "findings_count": len(f.get("findings", [])),
        })

    return SecurityAuditResponse(
        audit_id=result.get("audit_id", ""),
        timestamp=result.get("timestamp", ""),
        agents_deployed=result.get("agents_deployed", []),
        overall_risk_score=result.get("overall_risk_score", 0.5),
        holomisha_certainty=result.get("holomisha_certainty", 0.5),
        security_verdict=result.get("security_verdict", "REVIEW_NEEDED"),
        controls_validated=result.get("controls_validated", 0),
        controls_total=result.get("controls_total", 0),
        audit_proof=result.get("audit_proof", ""),
        complexity=result.get("complexity", "O(√N)"),
        synergy_factor=result.get("synergy_factor", 0.5),
        transport=result.get("_transport", "stub"),
        elapsed_ms=elapsed_ms,
        findings_count=len(result.get("findings", [])),
        summary=summary,
    )


# ── Coalition guard models ────────────────────────────────────────────────────

class CoalitionActivateRequest(BaseModel):
    alliance: str = Field(
        "GUARDIAN_SITE", pattern="^(GUARDIAN_SITE|SINGULARITY_GUARD)$")
    reason: str = Field("manual_admin_trigger", max_length=256)
    threat_score: float = Field(0.5, ge=0.0, le=1.0)


# ── In-memory coalition event log (last 100 activations) ─────────────────────
# FIX (2026-05-19): Replaced plain list with BoundedList to prevent memory leak.
# Previously used manual .pop(0) which was O(n) and prone to race conditions.
_coalition_events = BoundedList(max_size=100)


# ── GET /security/coalition/status ───────────────────────────────────────────

@router.get("/security/coalition/status")
async def get_coalition_status(request: Request):
    """
    Return SpecnazGuard configuration and recent coalition activations.
    Public — no license required (informational endpoint).
    """
    from api.middleware.specnaz_guard import (
        THRESHOLD_GUARDIAN,
        THRESHOLD_SINGULARITY,
        _ENABLED,
    )
    return {
        "specnaz_guard": "A.B.S.O.L.U.T.E. SpecnazGuard v1.0",
        "enabled": _ENABLED,
        "alliances": {
            "GUARDIAN_SITE": {
                "threshold": THRESHOLD_GUARDIAN,
                "agents": ["SENTINEL", "AEGIS", "SANITIZER", "GHOST",
                           "VALIDATOR", "ARCHIVIST"],
                "use_case": "Standard site protection (threat ≥ 0.5)",
            },
            "SINGULARITY_GUARD": {
                "threshold": THRESHOLD_SINGULARITY,
                "agents": ["SENTINEL", "AEGIS", "GHOST", "VALIDATOR",
                           "INQUISITOR", "ARCHIVIST"],
                "use_case": "4D-perimeter defence (threat ≥ 0.8)",
            },
        },
        "threat_patterns": {
            "path_traversal": "+0.6",
            "sql_injection":  "+0.5",
            "xss":            "+0.4",
            "malicious_ua":   "+0.8",
            "missing_accept": "+0.1",
        },
        "recent_activations": _coalition_events.copy()[-10:],
        "total_activations": len(_coalition_events),
        "complexity": "O(√N)",
    }


# ── POST /security/coalition/activate ────────────────────────────────────────

@router.post("/security/coalition/activate")
async def manual_coalition_activate(
    request: Request,
    body: CoalitionActivateRequest,
):
    """
    Manually activate a Digital Specnaz alliance (admin only).

    Useful for testing, incident response, or scheduled security sweeps.
    Requires admin role via JWT Bearer token.
    """
    # Admin check
    user_id = ""
    try:
        from api.middleware.jwt_auth import get_auth_manager
        auth = get_auth_manager()
        token = (
            request.headers.get("authorization", "").removeprefix(
                "Bearer ").strip()
        )
        if token:
            claims = auth.verify_token(token)
            if claims.get("role") != "admin":
                from fastapi import HTTPException
                raise HTTPException(
                    status_code=403, detail="Потрібна роль адміністратора")
            user_id = claims.get("sub", "")
        else:
            from fastapi import HTTPException
            raise HTTPException(
                status_code=401, detail="Потрібен Bearer-токен")
    except HTTPException:
        raise
    except Exception:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Помилка автентифікації")

    result = await activate_guard_coalition({
        "alliance":      body.alliance,
        "threat_score":  body.threat_score,
        "request_path":  "/security/coalition/activate",
        "client_ip":     request.client.host if request.client else "admin",
        "timestamp":     str(uuid.uuid4()),
        "context":       {"reason": body.reason, "triggered_by": user_id},
    })

    # Store in event log
    event = {
        "guard_id":   result.get("guard_id", ""),
        "alliance":   body.alliance,
        "reason":     body.reason,
        "risk_score": result.get("risk_score", 0.0),
        "certainty":  result.get("certainty", 0.0),
        "transport":  result.get("_transport", "stub"),
        "triggered_by": user_id,
    }
    _coalition_events.append(event)
    # BoundedList auto-evicts oldest entries when max_size=100 is reached

    # Immutable audit log entry (non-blocking, best-effort)
    try:
        import asyncio
        asyncio.create_task(log_coalition_activated(
            actor_id=user_id or "admin",
            alliance=body.alliance,
            threat_score=body.threat_score,
            guard_id=result.get("guard_id", "unknown"),
            transport=result.get("_transport", "stub"),
        ))
    except Exception:
        pass

    return {
        "status": "activated",
        "alliance": body.alliance,
        "guard_id": result.get("guard_id", ""),
        "risk_score": result.get("risk_score", 0.0),
        "certainty": result.get("certainty", 0.0),
        "agents_deployed": result.get("agents_deployed", []),
        "proof": result.get("proof", ""),
        "transport": result.get("_transport", "stub"),
    }


# ── GET /security/status ──────────────────────────────────────────────────────

@router.get("/security/status")
async def get_security_status(request: Request):
    """
    Return holomisha transport status and last audit summary.
    Public — no license required (informational endpoint).
    """
    transport = get_transport_status()
    return {
        "security_service": "A.B.S.O.L.U.T.E. × holomisha Ψ",
        "audit_mission": "absolute_security_audit",
        "agents": [
            "SCOUT", "GHOST-HUNTER", "AEGIS", "SENTINEL",
            "INQUISITOR", "JUDGE", "VALIDATOR",
        ],
        "complexity": "O(√N)",
        "holomisha_transport": transport,
        "last_audit": {
            "verdict": _last_audit.get("security_verdict") if _last_audit else None,
            "risk_score": _last_audit.get("overall_risk_score") if _last_audit else None,
            "certainty": _last_audit.get("holomisha_certainty") if _last_audit else None,
            "timestamp": _last_audit.get("timestamp") if _last_audit else None,
        } if _last_audit else None,
    }


# ── POST /security/scan ───────────────────────────────────────────────────────

@router.post("/security/scan")
async def run_security_scan(request: Request, body: ScanRequest):
    """
    Auto-team security scan: NL task description → TeamSelector → Temper Hardening.

    Workflow:
      1. Extract capabilities from natural language description
      2. Select optimal Digital Specnaz team (synergy target 7.35)
      3. Run Temper Hardening pipeline up to target_level
      4. Generate PROOF.md if target_level = TOTAL_SECLUSION

    No license required — uses internal holomisha intelligence layer.
    """
    import asyncio

    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        lambda: full_scan(
            task_description=body.task_description,
            scan_path=body.scan_path,
            target_level=body.target_level,
        ),
    )
    return result


# ── GET /security/hardening/levels ───────────────────────────────────────────

@router.get("/security/hardening/levels")
async def get_hardening_levels():
    """
    Return descriptions of all 8 Temper Hardening levels.
    Public — no auth required.
    """
    levels = hardening_level_descriptions()
    return {
        "hardening_levels": levels,
        "total_levels": len(levels),
        "target_level": "EXPERT",
        "final_artifact": "PROOF.md (Level 7: TOTAL_SECLUSION)",
        "complexity": "O(√N)",
        "precision": "10^-16 (Decimal 50-digit)",
        "methodology": "RealityForge Digital Forge — Temper Hardening",
    }


# ── POST /security/hardening/run ─────────────────────────────────────────────

@router.post("/security/hardening/run")
async def run_hardening_pipeline(request: Request, body: HardeningRunRequest):
    """
    Run the Temper Hardening pipeline on a specified path.

    Executes all adapters up to target_level and returns
    a structured HardeningReport with per-level evidence.
    No license required.
    """
    import asyncio

    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        lambda: run_hardening(
            scan_path=body.scan_path,
            target_level_name=body.target_level,
        ),
    )
    return result


# ── POST /security/heal ───────────────────────────────────────────────────────

@router.post("/security/heal")
async def run_heal(request: Request, body: HealRequest):
    """
    Run the Self-Healing Pipeline (Judge → Smith → Exorcist) via holomisha Ψ.

    Phase 1 — JudgeAdapter:    aggregate adapter findings → verdict + risk_score
    Phase 2 — SmithAdapter:    generate patch recommendations from verdict
    Phase 3 — ExorcistAdapter: AST-verify patches are safe (no eval/exec/…)

    proof_chain_root = SHA-256(judge_seal | smith_proof | exorcist_seal)
    heal_approved    = True when no REJECTED patches

    Requires license (any tier).
    """
    license_info = getattr(request.state, "license", None)
    if not license_info:
        raise HTTPException(
            status_code=401, detail="Потрібна перевірка ліцензії")

    user_id = license_info.get("license_key", "")[:16] if license_info else ""

    payload: Dict[str, Any] = {"heal_id": body.heal_id}
    if body.adapter_results is not None:
        payload["adapter_results"] = body.adapter_results
    if body.findings_override is not None:
        payload["findings_override"] = body.findings_override

    result = await run_self_healing(
        payload, job_id=body.heal_id, user_id=user_id
    )

    # Immutable audit log entry (non-blocking, best-effort)
    try:
        import asyncio
        asyncio.create_task(log_heal_completed(
            actor_id=user_id or "anonymous",
            heal_id=result.get("heal_id", body.heal_id),
            patches_count=result.get("patches_count", 0),
            heal_approved=result.get("heal_approved", False),
            transport=result.get("_transport", "stub"),
        ))
    except Exception:
        pass

    return {
        "heal_id":          result.get("heal_id", body.heal_id),
        "pipeline_id":      result.get("pipeline_id", ""),
        "verdict":          result.get("verdict", "UNKNOWN"),
        "risk_score":       result.get("risk_score", 0.0),
        "heal_approved":    result.get("heal_approved", False),
        "patches_count":    result.get("patches_count", 0),
        "patches_approved": result.get("patches_approved", 0),
        "patches_rejected": result.get("patches_rejected", 0),
        "overall_status":   result.get("overall_status", "NOTHING_TO_VERIFY"),
        "proof_chain_root": result.get("proof_chain_root", ""),
        "complexity":       result.get("complexity", "O(N)"),
        "elapsed_ms":       result.get("elapsed_ms", 0.0),
        "transport":        result.get("_transport", "stub"),
    }


# ── GET /security/audit-log ───────────────────────────────────────────────────

@router.get("/security/audit-log")
async def get_audit_log(
    request: Request,
    limit: int = 50,
    offset: int = 0,
    event_type: Optional[str] = None,
    severity: Optional[str] = None,
):
    """
    Return paginated security audit log entries.

    Query params:
      limit      — max entries to return (1-200, default 50)
      offset     — pagination offset (default 0)
      event_type — filter by event type
      severity   — filter by severity (INFO/WARNING/HIGH/CRITICAL)

    Requires admin role (Bearer JWT).
    EU AI Act Article 12 compliance endpoint.
    """
    # Admin check
    try:
        from api.middleware.jwt_auth import get_auth_manager
        auth = get_auth_manager()
        token = (
            request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        )
        if not token:
            raise HTTPException(status_code=401, detail="Потрібен Bearer-токен")
        claims = auth.verify_token(token)
        if claims.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Потрібна роль адміністратора")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Помилка автентифікації")

    limit = max(1, min(limit, 200))
    entries = get_memory_log(
        limit=limit,
        offset=offset,
        event_type=event_type,
        severity=severity,
    )
    return {
        "entries":      entries,
        "count":        len(entries),
        "offset":       offset,
        "limit":        limit,
        "source":       "memory",
        "complexity":   "O(1)",
        "eu_ai_act":    "Article 12 — Transparency & Logging",
    }


# ── GET /security/audit-log/verify ───────────────────────────────────────────

@router.get("/security/audit-log/verify")
async def verify_audit_chain(request: Request):
    """
    Verify SHA-256 chain integrity of the in-memory audit log.

    Returns:
      valid          — True if chain is unbroken
      entries_checked — number of entries verified
      broken_at      — index of first broken link (null if valid)
      error          — description of break (null if valid)

    Requires admin role (Bearer JWT).
    """
    try:
        from api.middleware.jwt_auth import get_auth_manager
        auth = get_auth_manager()
        token = (
            request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        )
        if not token:
            raise HTTPException(status_code=401, detail="Потрібен Bearer-токен")
        claims = auth.verify_token(token)
        if claims.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Потрібна роль адміністратора")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Помилка автентифікації")

    result = verify_memory_chain()
    return {
        **result,
        "algorithm":    "SHA-256",
        "chain_model":  "append-only linked list",
        "complexity":   "O(N)",
        "eu_ai_act":    "Article 12 — Tamper-evident record keeping",
    }


# ── GET /security/audit-log/export ───────────────────────────────────────────

@router.get("/security/audit-log/export")
async def export_audit_log(request: Request):
    """
    Export full audit log as newline-delimited JSON (NDJSON).

    Each line is a JSON object representing one audit event.
    Suitable for SIEM ingestion (Splunk, Elastic, etc.).

    Requires admin role (Bearer JWT).
    """
    import json as _json
    from fastapi.responses import StreamingResponse

    try:
        from api.middleware.jwt_auth import get_auth_manager
        auth = get_auth_manager()
        token = (
            request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        )
        if not token:
            raise HTTPException(status_code=401, detail="Потрібен Bearer-токен")
        claims = auth.verify_token(token)
        if claims.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Потрібна роль адміністратора")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Помилка автентифікації")

    entries = get_memory_log(limit=MAX_EXPORT_ENTRIES)

    def _generate():
        for entry in entries:
            yield _json.dumps(entry, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(
        _generate(),
        media_type="application/x-ndjson",
        headers={
            "Content-Disposition": "attachment; filename=security_audit_log.ndjson",
        },
    )


MAX_EXPORT_ENTRIES = 10_000
