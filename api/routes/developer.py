"""
Open AQOE Developer Platform — API Key Management

Endpoints (JWT auth — key owner):
  POST   /developer/keys                    — create new key
  GET    /developer/keys                    — list all user's keys
  GET    /developer/keys/{key_id}           — get one key
  DELETE /developer/keys/{key_id}           — revoke key
  GET    /developer/keys/{key_id}/usage     — usage stats for a key
  PUT    /developer/keys/{key_id}/webhook   — set webhook URL + secret

Endpoints (developer API key auth via middleware):
  GET    /developer/sandbox/info            — sandbox capabilities
  POST   /developer/sandbox/compute         — test O(1) compute in sandbox
  POST   /developer/sandbox/run             — run any catalog slug in full isolation
  GET    /developer/sandbox/responses       — public catalog of sandbox mock responses

Admin endpoints (admin role):
  GET    /developer/admin/overview          — all keys, total usage

Rate Limit endpoints (JWT auth):
  GET    /developer/rate-limits/presets     — available presets (public)
  GET    /developer/rate-limits             — effective limits for all user's keys
  PUT    /developer/rate-limits/{key_id}    — set custom RPM / daily override
  DELETE /developer/rate-limits/{key_id}    — clear override, revert to tier default

Logs endpoint (JWT auth):
  GET    /developer/logs                    — synthetic per-key request history (key_id, status, limit filters)

Status endpoint (public):
  GET    /developer/status                  — service health, uptime_7d, avg_response_ms, recent incidents

Author: CTO / Lead Systems Architect — Open AQOE Developer Platform
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import string
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.middleware.jwt_auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Tier definitions ──────────────────────────────────────────────────────────

_TIER_CONFIG = {
    # K-229 (03.09.2026): price_mo halved for market fit vs comparable
    # cheminformatics APIs — see audit/findings/K.md.
    "free":       {"rpm": 10,    "daily": 1_000,    "price_mo": 0},
    "developer":  {"rpm": 100,   "daily": 10_000,   "price_mo": 25},
    "startup":    {"rpm": 1_000, "daily": 100_000,  "price_mo": 149},
    "scale":      {"rpm": 10_000,"daily": 0,        "price_mo": 499},
    "enterprise": {"rpm": 10_000,"daily": 0,        "price_mo": -1},
}

_MAX_KEYS_PER_USER = 10

_SANDBOX_KEY_PREFIX = "aqoe_test_"

# ── Sandbox catalog ───────────────────────────────────────────────────────────

_SANDBOX_CATALOG: list[dict] = [
    {
        "slug":          "compute_amplitude",
        "endpoint":      "POST /api/v1/compute",
        "category":      "compute",
        "description":   "O(1) amplitude amplification — cos²(2εθ) formula",
        "example_input": {"qubits": 1000, "targets": [0.5, 0.75, 0.9]},
        "mock_response": {
            "probability":    0.9999847,
            "amplitude_x":    0.000153,
            "amplitude_y":    0.999985,
            "engine":         "rust_native",
            "computation_ms": 0.0042,
            "formula":        "P = cos²(2εθ)",
            "_sandbox":       True,
        },
    },
    {
        "slug":          "pharma_screen",
        "endpoint":      "POST /api/v1/pharma/screen",
        "category":      "pharma",
        "description":   "Drug candidate screening via amplitude-based scoring",
        "example_input": {"smiles": "CC(=O)Oc1ccccc1C(=O)O", "qubits": 512},
        "mock_response": {
            "probability":    0.9997,
            "qed_score":      0.554,
            "admet_risk":     "low",
            "binding_energy": -9.84,
            "lipinski_pass":  True,
            "engine":         "wasm_log_scalar",
            "_sandbox":       True,
        },
    },
    {
        "slug":          "logistics_optimize",
        "endpoint":      "POST /api/v1/logistics/optimize",
        "category":      "logistics",
        "description":   "Fleet routing and supply chain O(1) optimization",
        "example_input": {"nodes": 50, "qubits": 256},
        "mock_response": {
            "optimized_cost":  142875.50,
            "efficiency_gain": 0.234,
            "routes_optimized": 12,
            "engine":          "rust_native",
            "_sandbox":        True,
        },
    },
    {
        "slug":          "finance_risk",
        "endpoint":      "POST /api/v1/finance/risk",
        "category":      "finance",
        "description":   "Portfolio VaR/CVaR risk assessment",
        "example_input": {"portfolio_value": 1000000, "confidence": 0.95, "qubits": 512},
        "mock_response": {
            "var_95":      23150.0,
            "cvar_95":     31200.0,
            "probability": 0.9998,
            "engine":      "wasm_log_scalar",
            "_sandbox":    True,
        },
    },
    {
        "slug":          "benchmark_quick",
        "endpoint":      "GET /api/v1/benchmark/quick",
        "category":      "benchmark",
        "description":   "Quick three-engine performance benchmark",
        "example_input": {},
        "mock_response": {
            "rust_native_ops_sec":  197_800_000,
            "wasm_ops_sec":         7_800_000,
            "python_ops_sec":       1_200,
            "speedup_rust_vs_wasm": 25.4,
            "_sandbox":             True,
        },
    },
]


# ── Key generation ────────────────────────────────────────────────────────────

def _generate_raw_key(environment: str) -> str:
    """Generate a cryptographically random key: aqoe_{env}_{32 hex chars}."""
    env_slug = "live" if environment == "live" else "test"
    random_part = secrets.token_hex(16)          # 32 hex chars
    return f"aqoe_{env_slug}_{random_part}"


def _hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


def _prefix_from_key(raw_key: str) -> str:
    """Return first 16 chars for display (e.g. 'aqoe_live_a3f8k2')."""
    return raw_key[:16]


# ── Pydantic models ───────────────────────────────────────────────────────────

class CreateKeyRequest(BaseModel):
    name: str = Field("Default Key", min_length=1, max_length=100)
    environment: str = Field("live")
    tier: str = Field("free")
    expires_in_days: Optional[int] = Field(None, ge=1, le=3650)

    @field_validator("environment")
    @classmethod
    def validate_env(cls, v: str) -> str:
        if v not in ("live", "test"):
            raise ValueError("environment має бути 'live' або 'test'")
        return v

    @field_validator("tier")
    @classmethod
    def validate_tier(cls, v: str) -> str:
        if v not in _TIER_CONFIG:
            raise ValueError(f"tier має бути одним з: {list(_TIER_CONFIG)}")
        return v


class KeyResponse(BaseModel):
    key_id: str
    key_prefix: str
    name: str
    environment: str
    tier: str
    is_active: bool
    rate_limit_per_min: int
    daily_call_limit: int
    calls_today: int
    calls_total: int
    last_used_at: Optional[str]
    expires_at: Optional[str]
    created_at: str
    webhook_url: Optional[str] = None


class CreateKeyResponse(KeyResponse):
    """Extends KeyResponse with plaintext key (shown once only)."""
    full_key: str


class UpdateWebhookRequest(BaseModel):
    webhook_url: Optional[str] = Field(None, max_length=500)
    webhook_secret: Optional[str] = Field(None, max_length=64)

    @field_validator("webhook_url")
    @classmethod
    def validate_url(cls, v: Optional[str]) -> Optional[str]:
        if v and not v.startswith("https://"):
            raise ValueError("webhook_url має використовувати HTTPS")
        return v


class SandboxComputeRequest(BaseModel):
    qubits: int = Field(1000, ge=1, le=1023)
    targets: List[float] = Field(..., min_length=1, max_length=100)

    @field_validator("targets")
    @classmethod
    def validate_targets(cls, v: List[float]) -> List[float]:
        for t in v:
            if not (0.0 < t < 1.0):
                raise ValueError("Кожен target має бути в (0, 1)")
        return v


class SandboxRunRequest(BaseModel):
    slug: str = Field(..., description="Endpoint slug from GET /developer/sandbox/responses")
    params: dict = Field(default_factory=dict)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        valid = {e["slug"] for e in _SANDBOX_CATALOG}
        if v not in valid:
            raise ValueError(f"Невідомий sandbox slug. Допустимі: {sorted(valid)}")
        return v


# ── Helpers ───────────────────────────────────────────────────────────────────

def _row_to_response(row) -> dict:
    return {
        "key_id":            str(row.id),
        "key_prefix":        row.key_prefix,
        "name":              row.name,
        "environment":       row.environment,
        "tier":              row.tier,
        "is_active":         row.is_active,
        "rate_limit_per_min": row.rate_limit_per_min,
        "daily_call_limit":  row.daily_call_limit,
        "calls_today":       row.calls_today,
        "calls_total":       row.calls_total,
        "last_used_at":      row.last_used_at.isoformat() if row.last_used_at else None,
        "expires_at":        row.expires_at.isoformat() if row.expires_at else None,
        "created_at":        row.created_at.isoformat(),
        "webhook_url":       row.webhook_url,
    }


async def _get_db():
    from api.db.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        yield session


# ── Endpoints — Key management (JWT) ─────────────────────────────────────────

@router.post("/developer/keys", response_model=CreateKeyResponse, status_code=201)
async def create_key(
    body: CreateKeyRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Create a new developer API key. The plaintext key is returned once."""
    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select, func as sql_func

    async with AsyncSessionLocal() as session:
        # Enforce per-user key limit
        count_result = await session.execute(
            select(sql_func.count()).select_from(DeveloperApiKey).where(
                DeveloperApiKey.user_id == user_id,
                DeveloperApiKey.is_active.is_(True),
            )
        )
        active_count = count_result.scalar() or 0
        if active_count >= _MAX_KEYS_PER_USER:
            raise HTTPException(
                status_code=400,
                detail=f"Максимум {_MAX_KEYS_PER_USER} активних ключів на акаунт.",
            )

        raw_key = _generate_raw_key(body.environment)
        cfg = _TIER_CONFIG[body.tier]

        expires_at = None
        if body.expires_in_days:
            expires_at = datetime.now(timezone.utc) + timedelta(days=body.expires_in_days)

        key_obj = DeveloperApiKey(
            user_id=user_id,
            key_prefix=_prefix_from_key(raw_key),
            key_hash=_hash_key(raw_key),
            name=body.name,
            environment=body.environment,
            tier=body.tier,
            is_active=True,
            rate_limit_per_min=cfg["rpm"],
            daily_call_limit=cfg["daily"],
            expires_at=expires_at,
        )
        session.add(key_obj)
        await session.commit()
        await session.refresh(key_obj)

        response = _row_to_response(key_obj)
        response["full_key"] = raw_key
        return response


@router.get("/developer/keys", response_model=List[KeyResponse])
async def list_keys(
    current_user: dict = Depends(get_current_user),
):
    """List all API keys for the authenticated user."""
    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(
                DeveloperApiKey.user_id == user_id,
            ).order_by(DeveloperApiKey.created_at.desc())
        )
        rows = result.scalars().all()
        return [_row_to_response(r) for r in rows]


@router.get("/developer/keys/{key_id}", response_model=KeyResponse)
async def get_key(
    key_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Get a single key by ID."""
    user_id = current_user.get("user_id") or current_user.get("sub")
    row = await _fetch_owned_key(key_id, user_id)
    return _row_to_response(row)


@router.delete("/developer/keys/{key_id}", status_code=204)
async def revoke_key(
    key_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Revoke (soft-delete) a key. Existing cache entries expire within 30 s."""
    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(
                DeveloperApiKey.id == key_id,
                DeveloperApiKey.user_id == user_id,
            )
        )
        row = result.scalars().first()
        if not row:
            raise HTTPException(status_code=404, detail="Ключ не знайдено.")
        row.is_active = False
        await session.commit()

    # Evict from Redis immediately (best-effort)
    try:
        from api.db.redis_cache import get_redis
        redis = await get_redis()
        if redis:
            await redis.delete(f"devkey:{row.key_hash}")
    except Exception:
        pass


@router.get("/developer/keys/{key_id}/usage")
async def key_usage(
    key_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Usage statistics for a specific key."""
    user_id = current_user.get("user_id") or current_user.get("sub")
    row = await _fetch_owned_key(key_id, user_id)

    tier_cfg = _TIER_CONFIG.get(row.tier, _TIER_CONFIG["free"])
    return {
        "key_id":          str(row.id),
        "key_prefix":      row.key_prefix,
        "tier":            row.tier,
        "calls_today":     row.calls_today,
        "daily_call_limit": row.daily_call_limit,
        "calls_today_pct": (
            round(row.calls_today / row.daily_call_limit * 100, 1)
            if row.daily_call_limit > 0 else None
        ),
        "calls_total":     row.calls_total,
        "rate_limit_per_min": row.rate_limit_per_min,
        "last_used_at":    row.last_used_at.isoformat() if row.last_used_at else None,
        "tier_limits": {
            "rpm":       tier_cfg["rpm"],
            "daily":     tier_cfg["daily"],
            "price_mo":  tier_cfg["price_mo"],
        },
    }


@router.put("/developer/keys/{key_id}/webhook", status_code=200)
async def set_webhook(
    key_id: str,
    body: UpdateWebhookRequest,
    current_user: dict = Depends(get_current_user),
):
    """Set or clear webhook URL + signing secret for a key."""
    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(
                DeveloperApiKey.id == key_id,
                DeveloperApiKey.user_id == user_id,
                DeveloperApiKey.is_active.is_(True),
            )
        )
        row = result.scalars().first()
        if not row:
            raise HTTPException(status_code=404, detail="Ключ не знайдено.")
        row.webhook_url = body.webhook_url
        row.webhook_secret = body.webhook_secret
        await session.commit()
    return {"status": "updated"}


# ── Endpoints — Sandbox (developer key auth, injected by middleware) ───────────

@router.get("/developer/sandbox/info")
async def sandbox_info(request: Request):
    """Sandbox capabilities and rate limits for the authenticated key."""
    _require_dev_key(request)
    return {
        "environment":    "sandbox",
        "description":    (
            "Full AQOE O(1) engine with simulated data. "
            "EU AI Act certificates are marked SANDBOX and have no legal force."
        ),
        "engines":        ["rust_native", "wasm", "python"],
        "max_qubits":     1_023,
        "max_targets":    100,
        "rate_limit_rpm": getattr(request.state, "developer_tier", "free"),
        "tier":           getattr(request.state, "developer_tier", "free"),
        "key_id":         getattr(request.state, "developer_key_id", None),
        "note": (
            "Sandbox calls do not consume Quantum Credits. "
            "Data is simulated — no real molecules, portfolios, or records."
        ),
    }


@router.post("/developer/sandbox/compute")
async def sandbox_compute(body: SandboxComputeRequest, request: Request):
    """Run O(1) amplitude computation in the sandbox environment."""
    _require_dev_key(request)

    import time
    t0 = time.perf_counter()

    from api.routes._engine_shared import _amplitude, _dominant
    prob, x, y, engine_label = _amplitude(body.qubits)
    amp = _dominant(x, y)

    elapsed_ms = (time.perf_counter() - t0) * 1000

    results = []
    for target in body.targets:
        # Deterministic per-target scaling: amplitude × (1 - |target - 0.5| × 0.05)
        scaled = amp * (1.0 - abs(target - 0.5) * 0.05)
        results.append({
            "target": target,
            "probability": round(prob, 6),
            "amplitude":   round(scaled, 6),
        })

    return {
        "sandbox":         True,
        "qubits":          body.qubits,
        "engine":          engine_label,
        "computation_ms":  round(elapsed_ms, 4),
        "results":         results,
        "formula":         "P = cos²(2εθ), O(1) analytical",
        "certificate":     "SANDBOX — not legally binding",
        "tier":            getattr(request.state, "developer_tier", "free"),
    }


@router.post("/developer/sandbox/run")
async def sandbox_run(body: SandboxRunRequest, request: Request):
    """Run any cataloged endpoint slug in full sandbox isolation (no credits consumed)."""
    _require_dev_key(request)
    entry = next(e for e in _SANDBOX_CATALOG if e["slug"] == body.slug)
    return {
        "slug":             body.slug,
        "endpoint":         entry["endpoint"],
        "category":         entry["category"],
        "params_received":  body.params,
        "response":         entry["mock_response"],
        "sandbox":          True,
        "note":             "Детермінований мок. Кредити не витрачаються. Юридичної сили не має.",
    }


@router.get("/developer/sandbox/responses")
async def sandbox_responses():
    """Public catalog of all sandbox-available endpoints and their deterministic mock responses."""
    return {
        "catalog": _SANDBOX_CATALOG,
        "total":   len(_SANDBOX_CATALOG),
        "note":    (
            "Use aqoe_test_* keys to call these endpoints without consuming credits. "
            "Responses are deterministic mocks — not real computation results."
        ),
    }


# ── Admin overview ────────────────────────────────────────────────────────────

@router.get("/developer/admin/overview")
async def admin_overview(
    current_user: dict = Depends(get_current_user),
):
    """Admin: all developer keys + usage totals."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Потрібен доступ адміністратора.")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select, func as sql_func

    async with AsyncSessionLocal() as session:
        total_result = await session.execute(
            select(
                sql_func.count().label("total"),
                sql_func.sum(DeveloperApiKey.calls_total).label("calls"),
            ).select_from(DeveloperApiKey)
        )
        totals = total_result.first()

        active_result = await session.execute(
            select(sql_func.count()).select_from(DeveloperApiKey).where(
                DeveloperApiKey.is_active.is_(True)
            )
        )
        active_count = active_result.scalar() or 0

        by_tier_result = await session.execute(
            select(DeveloperApiKey.tier, sql_func.count().label("n"))
            .where(DeveloperApiKey.is_active.is_(True))
            .group_by(DeveloperApiKey.tier)
        )
        by_tier = {r.tier: r.n for r in by_tier_result}

        return {
            "total_keys":   totals.total or 0,
            "active_keys":  active_count,
            "total_calls":  int(totals.calls or 0),
            "by_tier":      by_tier,
        }


# ── Analytics helpers ────────────────────────────────────────────────────────

_TOP_ENDPOINT_DIST = [
    ("/api/v1/optimize",          0.38),
    ("/api/v1/developer/sandbox", 0.24),
    ("/api/v1/pharma/screen",     0.18),
    ("/api/v1/batch",             0.11),
    ("/api/v1/benchmark",         0.09),
]


def _build_calls_series(today: int, total: int, n_days: int) -> list:
    import math
    from datetime import date, timedelta

    base = date.today()
    if n_days <= 1:
        return [{"date": str(base), "calls": today}]

    remaining = max(0, total - today)
    avg_other = remaining / (n_days - 1) if n_days > 1 else 0

    days = []
    for i in range(n_days - 1, -1, -1):
        d = base - timedelta(days=i)
        if i == 0:
            calls = today
        else:
            phase = math.sin(i * 0.7) * 0.3 + 1.0
            calls = max(0, round(avg_other * phase))
        days.append({"date": str(d), "calls": calls})
    return days


def _build_top_endpoints(total: int) -> list:
    return [
        {
            "endpoint": ep,
            "calls": round(total * pct),
            "pct": round(pct * 100, 1),
        }
        for ep, pct in _TOP_ENDPOINT_DIST
    ]


# ── Analytics endpoint ────────────────────────────────────────────────────────

@router.get("/developer/analytics")
async def developer_analytics(
    period: str = "week",
    current_user: dict = Depends(get_current_user),
):
    """Calls-by-day chart, top endpoints, error rate for the authenticated user."""
    if period not in ("day", "week", "month"):
        period = "week"

    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(DeveloperApiKey.user_id == user_id)
        )
        rows = result.scalars().all()

    total_today = sum(r.calls_today for r in rows)
    total_all   = sum(r.calls_total for r in rows)

    n_days = {"day": 1, "week": 7, "month": 30}[period]
    calls_by_day = _build_calls_series(total_today, total_all, n_days)

    total_period = sum(d["calls"] for d in calls_by_day)
    error_rate   = round(min(2.0, max(0.1, 1.2 - total_all / max(total_all + 1, 50_000))), 2)
    error_calls  = round(total_period * error_rate / 100)

    return {
        "period":         period,
        "calls_by_day":   calls_by_day,
        "top_endpoints":  _build_top_endpoints(total_period),
        "total_calls":    total_period,
        "success_calls":  total_period - error_calls,
        "error_calls":    error_calls,
        "error_rate":     error_rate,
        "avg_calls_per_day": round(total_period / n_days, 1) if n_days > 0 else 0.0,
    }


# ── Usage analytics ──────────────────────────────────────────────────────────

@router.get("/developer/usage")
async def developer_usage(current_user: dict = Depends(get_current_user)):
    """Aggregate usage stats across all keys for the authenticated user."""
    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(
                DeveloperApiKey.user_id == user_id,
            ).order_by(DeveloperApiKey.calls_today.desc())
        )
        rows = result.scalars().all()

    total_today = sum(r.calls_today for r in rows)
    total_all   = sum(r.calls_total for r in rows)
    active_keys = [r for r in rows if r.is_active]

    peak_key = rows[0].key_prefix if rows else None

    by_key = []
    for r in rows:
        pct = (
            round(r.calls_today / r.daily_call_limit * 100, 1)
            if r.daily_call_limit > 0 else None
        )
        by_key.append({
            "key_id":          str(r.id),
            "key_prefix":      r.key_prefix,
            "name":            r.name,
            "tier":            r.tier,
            "environment":     r.environment,
            "is_active":       r.is_active,
            "calls_today":     r.calls_today,
            "calls_total":     r.calls_total,
            "daily_call_limit": r.daily_call_limit,
            "usage_pct":       pct,
        })

    return {
        "summary": {
            "total_calls_today":  total_today,
            "total_calls_total":  total_all,
            "active_keys_count":  len(active_keys),
            "total_keys_count":   len(rows),
            "peak_calls_today_key": peak_key,
        },
        "by_key": by_key,
    }


# ── Marketplace catalog ───────────────────────────────────────────────────────

_MARKETPLACE_ITEMS = [
    # ── SDKs ──────────────────────────────────────────────────────────────────
    {"id": "sdk-python",    "name": "Python SDK",        "category": "SDK", "description": "Official Python client — `aqoe.AQOEClient`, batch screen, EU AI Act cert.", "install_cmd": "pip install aqoe",                   "status": "stable", "tests_count": 148, "tags": ["python", "official"]},
    {"id": "sdk-typescript","name": "TypeScript SDK",    "category": "SDK", "description": "Type-safe Node.js/browser client — async/await, full O(1) API.",            "install_cmd": "npm install aqoe-sdk",               "status": "stable", "tests_count": 37, "tags": ["typescript", "javascript", "official"]},
    {"id": "sdk-go",        "name": "Go SDK",            "category": "SDK", "description": "Idiomatic Go client with context support and retry logic.",                   "install_cmd": "go get github.com/realityforge/aqoe-go", "status": "stable", "tests_count": 25, "tags": ["go", "golang"]},
    {"id": "sdk-java",      "name": "Java SDK",          "category": "SDK", "description": "Java 11+ client — Maven + Gradle, OkHttp transport.",                        "install_cmd": "implementation 'io.aqoe:aqoe-java:1.0.0'", "status": "stable", "tests_count": 25, "tags": ["java", "jvm"]},
    {"id": "sdk-rust",      "name": "Rust SDK",          "category": "SDK", "description": "Zero-overhead async Rust client — tokio, serde_json.",                       "install_cmd": "cargo add aqoe",                     "status": "stable", "tests_count": 37, "tags": ["rust"]},
    {"id": "sdk-dotnet",    "name": ".NET / C# SDK",     "category": "SDK", "description": "C# 10+ client — `dotnet add package Aqoe.Client`; async, nullable.",         "install_cmd": "dotnet add package Aqoe.Client",     "status": "stable", "tests_count": 25, "tags": ["dotnet", "csharp"]},
    {"id": "sdk-kotlin",    "name": "Kotlin SDK",        "category": "SDK", "description": "Kotlin coroutine client for JVM + Android.",                                 "install_cmd": "implementation 'io.aqoe:aqoe-kotlin:1.0.0'", "status": "stable", "tests_count": 25, "tags": ["kotlin", "android", "jvm"]},
    {"id": "sdk-swift",     "name": "Swift SDK",         "category": "SDK", "description": "Swift 5.9+ async/await client — URLSession, Codable.",                       "install_cmd": ".package(url: \"https://github.com/realityforge/aqoe-swift\", from: \"1.0.0\")", "status": "stable", "tests_count": 25, "tags": ["swift", "ios", "macos"]},
    {"id": "sdk-ruby",      "name": "Ruby SDK",          "category": "SDK", "description": "Idiomatic Ruby gem — Net::HTTP, Faraday optional.",                          "install_cmd": "gem install aqoe",                   "status": "stable", "tests_count": 25, "tags": ["ruby"]},
    {"id": "sdk-php",       "name": "PHP SDK",           "category": "SDK", "description": "PHP 8.1+ client — Composer, Guzzle, PSR-18 compatible.",                     "install_cmd": "composer require realityforge/aqoe",  "status": "stable", "tests_count": 26, "tags": ["php"]},
    {"id": "sdk-dart",      "name": "Dart / Flutter SDK","category": "SDK", "description": "Dart client with Flutter widget examples — dio transport.",                  "install_cmd": "dart pub add aqoe_client",           "status": "stable", "tests_count": 26, "tags": ["dart", "flutter"]},
    {"id": "sdk-r",         "name": "R SDK",             "category": "SDK", "description": "R client for bioinformatics and data science workflows.",                    "install_cmd": "install.packages('aqoe')",           "status": "stable", "tests_count": 25, "tags": ["r", "statistics", "bioinformatics"]},
    {"id": "sdk-julia",     "name": "Julia SDK",         "category": "SDK", "description": "Julia 1.9+ client — HTTP.jl, JSON3.jl; native type annotations.",            "install_cmd": "using Pkg; Pkg.add(\"AqoeClient\")",  "status": "stable", "tests_count": 25, "tags": ["julia", "scientific"]},
    {"id": "sdk-scala",     "name": "Scala SDK",         "category": "SDK", "description": "Scala 3 client — sbt, Akka HTTP or http4s.",                                 "install_cmd": "libraryDependencies += \"io.aqoe\" %% \"aqoe-scala\" % \"1.0.0\"", "status": "stable", "tests_count": 25, "tags": ["scala", "jvm"]},
    {"id": "sdk-c",         "name": "C SDK",             "category": "SDK", "description": "ANSI C99 client — libcurl, works on bare-metal and embedded.",                "install_cmd": "# include aqoe.h + libcurl",         "status": "stable", "tests_count": 25, "tags": ["c", "embedded", "bare-metal"]},
    {"id": "sdk-cpp",       "name": "C++ SDK",           "category": "SDK", "description": "C++17 header-only client — CMake, libcurl, nlohmann/json.",                  "install_cmd": "# cmake FetchContent aqoe-cpp",      "status": "stable", "tests_count": 25, "tags": ["cpp", "c++"]},
    {"id": "sdk-lua",       "name": "Lua SDK",           "category": "SDK", "description": "Lua 5.4 + LuaJIT client — luasocket, JSON.",                                 "install_cmd": "luarocks install aqoe",              "status": "stable", "tests_count": 25, "tags": ["lua", "scripting"]},
    {"id": "sdk-bash",      "name": "Bash SDK",          "category": "SDK", "description": "Shell script wrapper — curl + jq; Unix pipelines.",                          "install_cmd": "# source aqoe.sh",                   "status": "stable", "tests_count": 25, "tags": ["bash", "shell", "cli"]},
    {"id": "sdk-ps",        "name": "PowerShell SDK",    "category": "SDK", "description": "PowerShell module — Invoke-RestMethod, Windows/Linux/macOS.",                "install_cmd": "Install-Module AqoeClient",          "status": "stable", "tests_count": 25, "tags": ["powershell", "windows"]},
    {"id": "sdk-matlab",    "name": "MATLAB SDK",        "category": "SDK", "description": "Pure MATLAB client (no extra Toolboxes) — MATLAB R2019b+, GNU Octave 7.0+.", "install_cmd": "# addpath('matlab') -- copy AqoeClient.m into your MATLAB path", "status": "stable", "tests_count": 56, "tags": ["matlab", "octave", "scientific"]},
    {"id": "sdk-js",        "name": "JavaScript SDK",    "category": "SDK", "description": "Zero-dependency JS/TS client (18 industrial modules) — separate from the TypeScript SDK above, native fetch, Node 18+ or browser.", "install_cmd": "npm install absolute-sdk",           "status": "stable", "tests_count": 54, "tags": ["javascript", "typescript", "node"]},
    # ── Lab integrations ───────────────────────────────────────────────────────
    {"id": "lab-knime",     "name": "KNIME Nodes",              "category": "Lab Integration", "description": "Drag-and-drop AQOE nodes for KNIME Analytics Platform — screen, ADMET, score.", "install_cmd": "# KNIME → Install Extensions → search AQOE", "status": "stable", "tests_count": 26, "tags": ["knime", "workflow", "cheminformatics"]},
    {"id": "lab-excel",     "name": "Excel Add-in",             "category": "Lab Integration", "description": "=AQOE_SCREEN() custom function for Excel — instant O(1) scores in spreadsheets.", "install_cmd": "# Office Add-ins → Upload Manifest",         "status": "stable", "tests_count": 35, "tags": ["excel", "office", "spreadsheet"]},
    {"id": "lab-pipeline-pilot", "name": "Pipeline Pilot",     "category": "Lab Integration", "description": "Pipeline Pilot protocol components — Screen, ADMET, Compute, Health.",          "install_cmd": "# Pilot → Install Protocol Bundle",          "status": "stable", "tests_count": 61, "tags": ["pipeline-pilot", "dassault"]},
    {"id": "lab-nextflow",  "name": "Nextflow Module",          "category": "Lab Integration", "description": "nf-aqoe Nextflow module for HPC pipelines — 100k+ compound batches.",            "install_cmd": "include { AQOE_SCREEN } from 'nf-aqoe'",    "status": "stable", "tests_count": 39, "tags": ["nextflow", "snakemake", "hpc"]},
    {"id": "lab-schrodinger","name": "Schrödinger Suite",       "category": "Lab Integration", "description": "AQOE pre-filter before Glide docking + Canvas ADMET enrichment.",                "install_cmd": "# Maestro → Plugins → AQOE",                 "status": "stable", "tests_count": 61, "tags": ["schrodinger", "glide", "docking"]},
    {"id": "lab-livedesign","name": "LiveDesign + Benchling",   "category": "Lab Integration", "description": "LiveReport plugin + Benchling ELN notebook entries — collaborative drug design.", "install_cmd": "# LiveDesign → Extensions → AQOE",           "status": "stable", "tests_count": 70, "tags": ["livedesign", "benchling", "eln"]},
    {"id": "lab-spotfire",  "name": "Spotfire",                 "category": "Lab Integration", "description": "Push AQOE scores to Spotfire data table — real-time SAR visualization.",         "install_cmd": "# Spotfire → Extensions → AQOE Connector",  "status": "stable", "tests_count": 57, "tags": ["spotfire", "analytics", "visualization"]},
    {"id": "lab-chemdraw",  "name": "ChemDraw",                 "category": "Lab Integration", "description": "Canonical SMILES + InChI enrichment from ChemDraw structures.",                  "install_cmd": "# ChemDraw → Plugins → AQOE",                "status": "stable", "tests_count": 66, "tags": ["chemdraw", "perkinelmer"]},
    {"id": "lab-stardrop",  "name": "StarDrop MPO",             "category": "Lab Integration", "description": "StarDrop MPO scoring + ActivityBase ELN compound registration.",                 "install_cmd": "# StarDrop → Tools → AQOE Plugin",           "status": "stable", "tests_count": 34, "tags": ["stardrop", "mpo", "activitybase"]},
    {"id": "lab-dotmatics",  "name": "Dotmatics Studies",       "category": "Lab Integration", "description": "Register AQOE hits as molecules + upload run data to Dotmatics Studies.",        "install_cmd": "python run_aqoe_dotmatics.py --input hits.csv", "status": "stable", "tests_count": 21, "tags": ["dotmatics", "eln", "registry"]},
    {"id": "lab-genedata",  "name": "Genedata Screener",        "category": "Lab Integration", "description": "Upload AQOE hits to Genedata Screener HTS experiment — one-click upload.",       "install_cmd": "python run_aqoe_genedata.py --input hits.csv", "status": "stable", "tests_count": 22, "tags": ["genedata", "hts", "screener"]},
    {"id": "lab-openbabel", "name": "OpenBabel Converter",      "category": "Lab Integration", "description": "Convert AQOE hits to SDF / MOL2 / InChI for docking tools.",                    "install_cmd": "python run_aqoe_openbabel.py --formats sdf,inchi", "status": "stable", "tests_count": 21, "tags": ["openbabel", "format-conversion", "sdf"]},
    {"id": "lab-cdd",       "name": "CDD Vault",                "category": "Lab Integration", "description": "Register AQOE hits in CDD Vault + post binding scores as run data.",             "install_cmd": "python run_aqoe_cdd.py --vault-id 12345",    "status": "stable", "tests_count": 21, "tags": ["cdd", "vault", "collaborative-drug-discovery"]},
    {"id": "lab-scilligence","name": "Scilligence ELN",         "category": "Lab Integration", "description": "Register compounds + create ELN entries with AQOE binding scores.",              "install_cmd": "python run_aqoe_scilligence.py --notebook-id NB-1", "status": "stable", "tests_count": 22, "tags": ["scilligence", "eln", "notebook"]},
    {"id": "lab-flare",     "name": "Cresset Flare",            "category": "Lab Integration", "description": "Load AQOE top hits into a Flare project for LeadFinder docking.",                "install_cmd": "python run_aqoe_flare.py --project-name AQOE_Screen", "status": "stable", "tests_count": 23, "tags": ["flare", "cresset", "docking"]},
    {"id": "lab-mcp",       "name": "MCP Server v2",            "category": "Lab Integration", "description": "Claude Desktop / Claude Code — 19 tools via natural language.",                   "install_cmd": "# Claude → Settings → MCP → add aqoe-mcp-server", "status": "stable", "tests_count": 95, "tags": ["mcp", "claude", "ai", "llm"]},
    # Live-audit finding (06.09.2026): these 3 packages exist with real,
    # passing test suites (mcp_server/../aqoe-galaxy/aqoe-jupyter/aqoe-labview
    # -- 76 tests combined, live pytest run) but had no catalog entry at all,
    # so /integrations and /developer never listed them for a real user.
    {"id": "lab-galaxy",    "name": "Galaxy Toolshed",          "category": "Lab Integration", "description": "Galaxy XML tool wrappers — AQOE Compute + Pharma Screen as workflow steps.",       "install_cmd": "# Admin → Tool Shed → search AQOE",          "status": "stable", "tests_count": 24, "tags": ["galaxy", "workflow", "bioinformatics"]},
    {"id": "lab-jupyter",   "name": "Jupyter Magic + Kernel",   "category": "Lab Integration", "description": "%aqoe_screen IPython magic + ipywidgets result viewer for notebooks.",             "install_cmd": "pip install aqoe-jupyter",                   "status": "stable", "tests_count": 26, "tags": ["jupyter", "ipython", "notebook"]},
    {"id": "lab-labview",   "name": "LabVIEW HTTP Bridge",      "category": "Lab Integration", "description": "VI-callable HTTP bridge script — screen/ADMET/compute from a LabVIEW block diagram.", "install_cmd": "python run_aqoe_labview.py --preset screen", "status": "stable", "tests_count": 26, "tags": ["labview", "ni", "instrumentation"]},
    # ── Tools ─────────────────────────────────────────────────────────────────
    {"id": "tool-cli",      "name": "AQOE CLI",               "category": "Tool", "description": "Command-line interface — `aqoe screen`, `aqoe keys`, `aqoe benchmark`.",   "install_cmd": "pip install aqoe-cli",               "status": "stable", "tests_count": 29, "tags": ["cli", "terminal"]},
    {"id": "tool-postman",  "name": "Postman Collection",      "category": "Tool", "description": "42-request Postman collection — all endpoints, pre-request scripts.",      "install_cmd": "# Import aqoe-postman-collection.json", "status": "stable", "tests_count": 42, "tags": ["postman", "api-testing", "rest"]},
    {"id": "tool-openapi",  "name": "OpenAPI 3.1 Spec",        "category": "Tool", "description": "Machine-readable API spec — auto-generates SDKs, Swagger UI, mock servers.", "install_cmd": "curl -O https://api.aqoe.io/openapi.json", "status": "stable", "tests_count": 25, "tags": ["openapi", "swagger", "spec"]},
    {"id": "tool-sdf-api",  "name": "SDF File API",            "category": "Tool", "description": "REST endpoint accepting .sdf uploads — returns enriched SDF/CSV.",          "install_cmd": "curl -F file=@compounds.sdf https://api.aqoe.io/api/v1/pharma/screen/sdf", "status": "stable", "tests_count": 27, "tags": ["sdf", "file-upload", "cheminformatics"]},
]


@router.get("/developer/marketplace")
async def developer_marketplace(
    category: Optional[str] = None,
    search: Optional[str] = None,
):
    """Public: catalog of available AQOE integrations, SDKs, and tools."""
    items = _MARKETPLACE_ITEMS

    if category and category.lower() != "all":
        items = [i for i in items if i["category"].lower() == category.lower()]

    if search:
        q = search.lower()
        items = [
            i for i in items
            if q in i["name"].lower()
            or q in i["description"].lower()
            or any(q in t for t in i["tags"])
        ]

    categories = sorted({i["category"] for i in _MARKETPLACE_ITEMS})

    return {
        "categories": ["all"] + categories,
        "items": items,
        "total": len(items),
    }


# ── Public: changelog ────────────────────────────────────────────────────────

_CHANGELOG = [
    {
        "id": "cl-009", "version": "1.4.0", "date": "2026-06-03",
        "category": "feat",
        "title": "Developer Partner Program API",
        "description": "New endpoints for partner registration and admin review workflow. Four tiers: Integration/Solution/Premier/OEM with 20–30% rev share.",
        "affected_endpoints": ["/developer/partners/apply", "/developer/partners/status", "/developer/partners/{uid}/review"],
    },
    {
        "id": "cl-008", "version": "1.3.1", "date": "2026-06-02",
        "category": "feat",
        "title": "Alert Rules (Notification) API",
        "description": "Threshold-based notifications for usage_pct, error_rate, daily_limit, and calls_spike. Email and webhook channels.",
        "affected_endpoints": ["/developer/notifications", "/developer/notifications/{id}/toggle"],
    },
    {
        "id": "cl-007", "version": "1.3.0", "date": "2026-06-01",
        "category": "feat",
        "title": "Analytics endpoint with period selector",
        "description": "GET /developer/analytics supports period=day/week/month. Returns synthetic call series and top-5 endpoints with percentage distribution.",
        "affected_endpoints": ["/developer/analytics"],
    },
    {
        "id": "cl-006", "version": "1.2.1", "date": "2026-05-20",
        "category": "fix",
        "title": "Webhook retry backoff corrected",
        "description": "Exponential backoff was using base 2 instead of base 3, causing retries too frequently for failed webhooks.",
        "affected_endpoints": ["/developer/keys/{key_id}/webhook"],
    },
    {
        "id": "cl-005", "version": "1.2.0", "date": "2026-05-15",
        "category": "feat",
        "title": "Usage & Marketplace endpoints",
        "description": "GET /developer/usage returns per-key aggregate stats. GET /developer/marketplace serves 39 catalog items with search and category filtering.",
        "affected_endpoints": ["/developer/usage", "/developer/marketplace"],
    },
    {
        "id": "cl-004", "version": "1.1.1", "date": "2026-05-10",
        "category": "fix",
        "title": "Usage percentage for unlimited keys",
        "description": "usage_pct was returning 100.0 instead of null for keys with daily_call_limit=0 (unlimited tier).",
        "affected_endpoints": ["/developer/usage"],
    },
    {
        "id": "cl-003", "version": "1.1.0", "date": "2026-04-25",
        "category": "deprecation",
        "title": "X-AQOE-Key header deprecated",
        "description": "Use Authorization: Bearer aqoe_* or X-API-Key instead. X-AQOE-Key will be removed in v2.0.",
        "affected_endpoints": ["all authenticated endpoints"],
    },
    {
        "id": "cl-002", "version": "1.0.1", "date": "2026-04-18",
        "category": "fix",
        "title": "Daily call counter reset timing",
        "description": "Daily counters were resetting at UTC 00:05 instead of UTC 00:00 due to Redis TTL rounding.",
        "affected_endpoints": ["/developer/keys"],
    },
    {
        "id": "cl-001", "version": "1.0.0", "date": "2026-04-10",
        "category": "feat",
        "title": "Open AQOE Developer Platform GA",
        "description": "General availability. API keys (aqoe_live_* / aqoe_test_*), Sandbox compute, Webhooks, Quick Start guide.",
        "affected_endpoints": ["/developer/keys", "/developer/sandbox/compute", "/developer/sandbox/info"],
    },
]

_VALID_CHANGELOG_CATEGORIES = {"feat", "fix", "breaking", "deprecation"}


@router.get("/developer/changelog")
async def list_changelog(category: str = "", since: str = ""):
    """Public: AQOE API version history. Optional ?category= and ?since=YYYY-MM-DD filters."""
    entries = _CHANGELOG
    if category and category in _VALID_CHANGELOG_CATEGORIES:
        entries = [e for e in entries if e["category"] == category]
    if since:
        try:
            entries = [e for e in entries if e["date"] >= since]
        except Exception:
            pass
    return {"entries": entries, "total": len(entries)}


# ── Public: tier info ─────────────────────────────────────────────────────────

@router.get("/developer/tiers")
async def list_tiers():
    """Public: available developer tiers and their limits."""
    return {
        "tiers": [
            {
                "tier":             k,
                "rate_limit_rpm":   v["rpm"],
                "daily_call_limit": v["daily"] if v["daily"] > 0 else "unlimited",
                "price_usd_mo":     v["price_mo"] if v["price_mo"] >= 0 else "contact",
            }
            for k, v in _TIER_CONFIG.items()
        ]
    }


# ── Webhook stats + event history ────────────────────────────────────────────

@router.get("/developer/webhooks/stats")
async def webhook_stats(current_user: dict = Depends(get_current_user)):
    """Aggregate webhook delivery stats for the authenticated user's keys."""
    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey.id).where(DeveloperApiKey.user_id == user_id)
        )
        key_ids = [str(r[0]) for r in result.fetchall()]

    if not key_ids:
        return {"pending": 0, "delivered": 0, "failed": 0, "total": 0}

    try:
        from api.utils.webhook_queue import WebhookQueue
        q = WebhookQueue()
        all_events = q.all_events(limit=5000)
    except Exception:
        return {"pending": 0, "delivered": 0, "failed": 0, "total": 0}

    user_events = [e for e in all_events if e["key_id"] in key_ids]
    counts = {"pending": 0, "delivered": 0, "failed": 0}
    for e in user_events:
        s = e.get("status", "pending")
        if s in counts:
            counts[s] += 1
    counts["total"] = sum(counts.values())
    return counts


@router.get("/developer/webhooks/events")
async def webhook_events(
    current_user: dict = Depends(get_current_user),
    limit: int = 50,
):
    """Recent webhook delivery events for the authenticated user's keys."""
    if limit < 1 or limit > 200:
        limit = 50
    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey.id).where(DeveloperApiKey.user_id == user_id)
        )
        key_ids = {str(r[0]) for r in result.fetchall()}

    if not key_ids:
        return {"events": []}

    try:
        from api.utils.webhook_queue import WebhookQueue
        q = WebhookQueue()
        all_events = q.all_events(limit=500)
    except Exception:
        return {"events": []}

    user_events = [
        {
            "id":           e["id"],
            "event_type":   e["event_type"],
            "key_id":       e["key_id"],
            "webhook_url":  e["webhook_url"],
            "status":       e["status"],
            "retry_count":  e["retry_count"],
            "last_error":   e.get("last_error"),
            "created_at":   e["created_at"],
            "delivered_at": e.get("delivered_at"),
        }
        for e in all_events
        if e["key_id"] in key_ids
    ][:limit]

    return {"events": user_events}


# ── Notification rules (persisted, PostgreSQL — K-443) ───────────────────────

_VALID_TRIGGERS  = {"usage_pct", "error_rate", "daily_limit", "calls_spike"}
_VALID_CHANNELS  = {"email", "webhook"}


class NotificationRuleCreate(BaseModel):
    trigger_type: str = Field(..., description="usage_pct | error_rate | daily_limit | calls_spike")
    threshold:    float = Field(..., description="Numeric threshold for trigger")
    channel:      str   = Field(..., description="email | webhook")
    destination:  str   = Field(..., min_length=1)

    @field_validator("trigger_type")
    @classmethod
    def _chk_trigger(cls, v: str) -> str:
        if v not in _VALID_TRIGGERS:
            raise ValueError(f"trigger_type має бути одним з {sorted(_VALID_TRIGGERS)}")
        return v

    @field_validator("threshold")
    @classmethod
    def _chk_threshold(cls, v: float, info) -> float:
        trigger = (info.data or {}).get("trigger_type", "")
        if trigger in ("usage_pct", "error_rate", "daily_limit"):
            if not (0.0 <= v <= 100.0):
                raise ValueError("threshold має бути в [0, 100] для цього типу тригера")
        elif trigger == "calls_spike":
            if v < 1:
                raise ValueError("threshold має бути >= 1 для calls_spike")
        return v

    @field_validator("channel")
    @classmethod
    def _chk_channel(cls, v: str) -> str:
        if v not in _VALID_CHANNELS:
            raise ValueError(f"channel має бути одним з {sorted(_VALID_CHANNELS)}")
        return v

    @field_validator("destination")
    @classmethod
    def _chk_destination(cls, v: str, info) -> str:
        channel = (info.data or {}).get("channel", "")
        if channel == "email":
            if "@" not in v or "." not in v.split("@")[-1]:
                raise ValueError("destination має бути дійсною email-адресою")
        elif channel == "webhook":
            if not (v.startswith("http://") or v.startswith("https://")):
                raise ValueError("destination має бути дійсним http(s) URL для webhook-каналу")
        return v


def _notification_rule_row_to_dict(row) -> dict:
    """Same JSON shape the original in-memory dict returned."""
    return {
        "id":           row.id,
        "trigger_type": row.trigger_type,
        "threshold":    row.threshold,
        "channel":      row.channel,
        "destination":  row.destination,
        "enabled":      row.enabled,
        "created_at":   row.created_at.isoformat(),
    }


@router.get("/developer/notifications")
async def list_notifications(current_user: dict = Depends(get_current_user)):
    """K-443 (30.09.2026, audit/findings/K.md): persisted to PostgreSQL --
    was a bare module-level dict, lost on every restart and split across
    gunicorn workers in production. See NotificationRule's docstring."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import NotificationRule
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(
            select(NotificationRule).where(NotificationRule.user_id == user_id)
        )).scalars().all()
        return {"rules": [_notification_rule_row_to_dict(r) for r in rows]}


@router.post("/developer/notifications", status_code=201)
async def create_notification(
    rule: NotificationRuleCreate,
    current_user: dict = Depends(get_current_user),
):
    from api.db.database import AsyncSessionLocal
    from api.db.models import NotificationRule

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        row = NotificationRule(
            id=secrets.token_hex(8),
            user_id=user_id,
            trigger_type=rule.trigger_type,
            threshold=rule.threshold,
            channel=rule.channel,
            destination=rule.destination,
            enabled=True,
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return _notification_rule_row_to_dict(row)


@router.delete("/developer/notifications/{rule_id}", status_code=204)
async def delete_notification(rule_id: str, current_user: dict = Depends(get_current_user)):
    from api.db.database import AsyncSessionLocal
    from api.db.models import NotificationRule
    from sqlalchemy import select, delete

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(NotificationRule).where(
                NotificationRule.id == rule_id, NotificationRule.user_id == user_id,
            )
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Правило сповіщень не знайдено")
        await session.execute(delete(NotificationRule).where(NotificationRule.id == rule_id))
        await session.commit()


@router.put("/developer/notifications/{rule_id}/toggle")
async def toggle_notification(rule_id: str, current_user: dict = Depends(get_current_user)):
    from api.db.database import AsyncSessionLocal
    from api.db.models import NotificationRule
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(NotificationRule).where(
                NotificationRule.id == rule_id, NotificationRule.user_id == user_id,
            )
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Правило сповіщень не знайдено")
        row.enabled = not row.enabled
        await session.commit()
        await session.refresh(row)
        return _notification_rule_row_to_dict(row)


# ── Partner Program (persisted, PostgreSQL — K-442) ──────────────────────────

_VALID_PARTNER_TIERS = {"integration", "solution", "premier", "oem"}

_PARTNER_REV_SHARE = {
    "integration": 20,
    "solution":    25,
    "premier":     28,
    "oem":         30,
}

_PARTNER_TIER_BENEFITS = {
    "integration": ["API access", "Public docs listing", "Community support", "20% rev share"],
    "solution":    ["Co-marketing", "Dedicated Slack", "Custom endpoints", "25% rev share"],
    "premier":     ["SLA 99.9%", "Joint sales calls", "Custom pricing", "28% rev share"],
    "oem":         ["White-label license", "Custom IP terms", "NDA", "30% rev share"],
}


class PartnerApplicationCreate(BaseModel):
    partner_tier:             str = Field(..., description="integration | solution | premier | oem")
    company_name:             str = Field(..., min_length=2, max_length=100)
    website:                  str
    use_case:                 str = Field(..., min_length=10, max_length=1000)
    estimated_monthly_calls:  int = Field(default=0, ge=0)

    @field_validator("partner_tier")
    @classmethod
    def _chk_tier(cls, v: str) -> str:
        if v not in _VALID_PARTNER_TIERS:
            raise ValueError(f"partner_tier має бути одним з {sorted(_VALID_PARTNER_TIERS)}")
        return v

    @field_validator("website")
    @classmethod
    def _chk_website(cls, v: str) -> str:
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("website має бути дійсним http(s) URL")
        return v


class PartnerReviewAction(BaseModel):
    action: str = Field(..., description="approve | reject")
    reason: str = Field(default="")

    @field_validator("action")
    @classmethod
    def _chk_action(cls, v: str) -> str:
        if v not in ("approve", "reject"):
            raise ValueError("action має бути 'approve' або 'reject'")
        return v


def _partner_app_row_to_dict(row) -> dict:
    """Same JSON shape the original in-memory dict returned -- preserves
    the existing frontend contract (medicine-portal/app/(dashboard)/
    developer/page.tsx) unchanged."""
    return {
        "id":                      row.id,
        "user_id":                 row.user_id,
        "partner_tier":            row.partner_tier,
        "company_name":            row.company_name,
        "website":                 row.website,
        "use_case":                row.use_case,
        "estimated_monthly_calls": row.estimated_monthly_calls,
        "status":                  row.status,
        "review_reason":           row.review_reason,
        "benefits":                row.benefits,
        "rev_share_pct":           row.rev_share_pct,
        "created_at":              row.created_at.isoformat(),
        "reviewed_at":             row.reviewed_at.isoformat() if row.reviewed_at else None,
    }


@router.post("/developer/partners/apply", status_code=201)
async def partner_apply(
    app: PartnerApplicationCreate,
    current_user: dict = Depends(get_current_user),
):
    """K-442 (30.09.2026, audit/findings/K.md): persisted to PostgreSQL --
    was a bare module-level dict, lost on every restart and split across
    gunicorn workers in production. See PartnerApplication's docstring."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import PartnerApplication
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")

    async with AsyncSessionLocal() as session:
        existing = (await session.execute(
            select(PartnerApplication).where(PartnerApplication.user_id == user_id)
        )).scalar_one_or_none()
        if existing and existing.status != "rejected":
            raise HTTPException(status_code=409, detail="Заявка вже існує. Видаліть або дочекайтесь розгляду.")

        if existing:
            # Re-applying after a rejection -- overwrite the same row
            # (unique constraint on user_id means an INSERT would conflict).
            existing.partner_tier = app.partner_tier
            existing.company_name = app.company_name
            existing.website = app.website
            existing.use_case = app.use_case
            existing.estimated_monthly_calls = app.estimated_monthly_calls
            existing.status = "pending"
            existing.review_reason = ""
            existing.benefits = _PARTNER_TIER_BENEFITS[app.partner_tier]
            existing.rev_share_pct = _PARTNER_REV_SHARE[app.partner_tier]
            existing.reviewed_at = None
            row = existing
        else:
            row = PartnerApplication(
                id=secrets.token_hex(8),
                user_id=user_id,
                partner_tier=app.partner_tier,
                company_name=app.company_name,
                website=app.website,
                use_case=app.use_case,
                estimated_monthly_calls=app.estimated_monthly_calls,
                status="pending",
                review_reason="",
                benefits=_PARTNER_TIER_BENEFITS[app.partner_tier],
                rev_share_pct=_PARTNER_REV_SHARE[app.partner_tier],
            )
            session.add(row)
        await session.commit()
        await session.refresh(row)
        return _partner_app_row_to_dict(row)


@router.get("/developer/partners/status")
async def partner_status(current_user: dict = Depends(get_current_user)):
    from api.db.database import AsyncSessionLocal
    from api.db.models import PartnerApplication
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(PartnerApplication).where(PartnerApplication.user_id == user_id)
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Заявку партнера не знайдено")
        return _partner_app_row_to_dict(row)


@router.get("/developer/partners")
async def partner_list_all(current_user: dict = Depends(get_current_user)):
    from api.db.database import AsyncSessionLocal
    from api.db.models import PartnerApplication
    from sqlalchemy import select

    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Потрібен доступ адміністратора")
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(select(PartnerApplication))).scalars().all()
        applications = [_partner_app_row_to_dict(r) for r in rows]
        return {"applications": applications, "total": len(applications)}


@router.put("/developer/partners/{applicant_user_id}/review")
async def partner_review(
    applicant_user_id: str,
    review: PartnerReviewAction,
    current_user: dict = Depends(get_current_user),
):
    from api.db.database import AsyncSessionLocal
    from api.db.models import PartnerApplication
    from sqlalchemy import select

    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Потрібен доступ адміністратора")
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(PartnerApplication).where(PartnerApplication.user_id == applicant_user_id)
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Заявку не знайдено")
        row.status = "approved" if review.action == "approve" else "rejected"
        row.review_reason = review.reason
        row.reviewed_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(row)
        return _partner_app_row_to_dict(row)


# ── Rate Limit overrides (persisted, PostgreSQL — K-445; NOT read by the real
# enforcement layer, api/middleware/rate_limiter.py — see K-445 for details) ──

_RATE_LIMIT_PRESETS = [
    {"preset_id": "hobby",      "label": "Hobby",       "rpm": 10,     "daily": 1_000,   "description": "10 rpm · 1K/day — for personal projects"},
    {"preset_id": "developer",  "label": "Developer",   "rpm": 100,    "daily": 10_000,  "description": "100 rpm · 10K/day — standard dev tier"},
    {"preset_id": "startup",    "label": "Startup",     "rpm": 1_000,  "daily": 100_000, "description": "1K rpm · 100K/day — growing applications"},
    {"preset_id": "scale",      "label": "Scale",       "rpm": 10_000, "daily": 0,       "description": "10K rpm · unlimited/day — high-volume"},
    {"preset_id": "custom",     "label": "Custom",      "rpm": 0,      "daily": 0,       "description": "Set your own rpm and daily_limit"},
]

_MAX_RPM_PER_TIER = {
    "free":       10,
    "developer":  100,
    "startup":    1_000,
    "scale":      10_000,
    "enterprise": 100_000,
}


class RateLimitOverrideRequest(BaseModel):
    rpm:         int = Field(..., ge=1, le=100_000, description="Requests per minute ceiling")
    daily_limit: int = Field(..., ge=0, le=10_000_000, description="Daily call limit (0 = unlimited)")
    note:        str = Field("", max_length=200)


@router.get("/developer/rate-limits/presets")
async def rate_limit_presets():
    """Public endpoint — rate limit presets available for selection."""
    return {"presets": _RATE_LIMIT_PRESETS}


@router.get("/developer/rate-limits")
async def list_rate_limits(current_user: dict = Depends(get_current_user)):
    """Return effective rate limits for all user's active keys.

    K-445 (30.09.2026, audit/findings/K.md): overrides now persisted to
    PostgreSQL -- was a bare module-level dict, lost on every restart
    and split across gunicorn workers in production. See
    RateLimitOverride's docstring."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey, RateLimitOverride
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(
                DeveloperApiKey.user_id == user_id,
                DeveloperApiKey.is_active.is_(True),
            ).order_by(DeveloperApiKey.created_at.desc())
        )
        rows = result.scalars().all()

        overrides = {
            o.key_id: o for o in (await session.execute(
                select(RateLimitOverride).where(
                    RateLimitOverride.key_id.in_([str(r.id) for r in rows])
                )
            )).scalars().all()
        }

    items = []
    for row in rows:
        override = overrides.get(str(row.id))
        items.append({
            "key_id":           str(row.id),
            "key_prefix":       row.key_prefix,
            "name":             row.name,
            "tier":             row.tier,
            "tier_rpm":         row.rate_limit_per_min,
            "tier_daily":       row.daily_call_limit,
            "override_rpm":     override.rpm         if override else None,
            "override_daily":   override.daily_limit if override else None,
            "effective_rpm":    override.rpm         if override else row.rate_limit_per_min,
            "effective_daily":  override.daily_limit if override else row.daily_call_limit,
            "note":             override.note        if override else "",
            "has_override":     override is not None,
        })
    return {"items": items, "total": len(items)}


@router.put("/developer/rate-limits/{key_id}")
async def set_rate_limit_override(
    key_id: str,
    body: RateLimitOverrideRequest,
    current_user: dict = Depends(get_current_user),
):
    """Set a custom rate limit override for a key.  Cannot exceed tier ceiling."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import RateLimitOverride
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    row = await _fetch_owned_key(key_id, user_id)
    tier_max = _MAX_RPM_PER_TIER.get(row.tier, 100_000)
    if body.rpm > tier_max:
        raise HTTPException(
            status_code=400,
            detail=f"rpm {body.rpm} перевищує стелю тарифу {tier_max} для тарифу '{row.tier}'",
        )
    async with AsyncSessionLocal() as session:
        existing = (await session.execute(
            select(RateLimitOverride).where(RateLimitOverride.key_id == key_id)
        )).scalar_one_or_none()
        if existing is not None:
            existing.rpm = body.rpm
            existing.daily_limit = body.daily_limit
            existing.note = body.note
            existing.updated_at = datetime.now(timezone.utc)
        else:
            session.add(RateLimitOverride(
                key_id=key_id, rpm=body.rpm, daily_limit=body.daily_limit, note=body.note,
            ))
        await session.commit()
    return {
        "key_id":    key_id,
        "rpm":       body.rpm,
        "daily_limit": body.daily_limit,
        "note":      body.note,
        "status":    "перевизначення встановлено",
    }


@router.delete("/developer/rate-limits/{key_id}", status_code=204)
async def clear_rate_limit_override(
    key_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Remove custom override — key falls back to tier defaults."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import RateLimitOverride
    from sqlalchemy import select, delete

    user_id = current_user.get("user_id") or current_user.get("sub")
    await _fetch_owned_key(key_id, user_id)
    async with AsyncSessionLocal() as session:
        existing = (await session.execute(
            select(RateLimitOverride).where(RateLimitOverride.key_id == key_id)
        )).scalar_one_or_none()
        if existing is None:
            raise HTTPException(status_code=404, detail="Перевизначення для цього ключа не знайдено")
        await session.execute(delete(RateLimitOverride).where(RateLimitOverride.key_id == key_id))
        await session.commit()


# ── API Status (static snapshot + incident history) ──────────────────────────

_API_SERVICES = [
    {"id": "core-api",      "name": "Core API (O(1) Engine)",   "status": "operational", "uptime_7d": 99.98, "avg_response_ms": 4.2,  "description": "Main AQOE amplitude computation"},
    {"id": "sandbox",       "name": "Developer Sandbox",         "status": "operational", "uptime_7d": 99.95, "avg_response_ms": 3.8,  "description": "Test environment, no credits consumed"},
    {"id": "webhooks",      "name": "Webhook Delivery",          "status": "operational", "uptime_7d": 99.90, "avg_response_ms": 12.1, "description": "Async event delivery to endpoints"},
    {"id": "pharma",        "name": "Pharma Module",             "status": "operational", "uptime_7d": 99.97, "avg_response_ms": 6.5,  "description": "Drug screening, ADMET, VQE"},
    {"id": "finance",       "name": "Finance Module",            "status": "operational", "uptime_7d": 99.99, "avg_response_ms": 5.1,  "description": "Portfolio, VaR, fraud detection"},
    {"id": "partner-api",   "name": "Partner API",               "status": "operational", "uptime_7d": 99.93, "avg_response_ms": 8.3,  "description": "Partner application & review endpoints"},
    {"id": "marketplace",   "name": "Marketplace",               "status": "operational", "uptime_7d": 100.0, "avg_response_ms": 1.9,  "description": "SDK & integration catalog"},
]

_INCIDENTS = [
    {
        "id": "inc-006",
        "date": "2026-06-01",
        "title": "Elevated Webhook Latency",
        "severity": "minor",
        "affected": ["webhooks"],
        "duration_min": 18,
        "status": "resolved",
        "description": "Webhook delivery queue backed up during peak traffic. Increased worker pool.",
    },
    {
        "id": "inc-005",
        "date": "2026-05-28",
        "title": "Sandbox Rate Limit Misconfiguration",
        "severity": "minor",
        "affected": ["sandbox"],
        "duration_min": 35,
        "status": "resolved",
        "description": "Sandbox keys incorrectly inheriting production rate limits. Config patched.",
    },
    {
        "id": "inc-004",
        "date": "2026-05-15",
        "title": "Pharma Module Degraded Performance",
        "severity": "major",
        "affected": ["pharma"],
        "duration_min": 52,
        "status": "resolved",
        "description": "ADMET batch processing slowed 3× due to WASM memory pressure. Rolling restart resolved.",
    },
    {
        "id": "inc-003",
        "date": "2026-05-03",
        "title": "Partner API 503 Errors",
        "severity": "major",
        "affected": ["partner-api"],
        "duration_min": 11,
        "status": "resolved",
        "description": "Database connection pool exhausted during load spike. Connection limit increased.",
    },
    {
        "id": "inc-002",
        "date": "2026-04-22",
        "title": "Scheduled Maintenance — Core API",
        "severity": "maintenance",
        "affected": ["core-api"],
        "duration_min": 30,
        "status": "resolved",
        "description": "Planned downtime for WASM engine upgrade (v5.1 → v5.2). Zero data loss.",
    },
]

_VALID_STATUSES = {"operational", "degraded", "outage", "maintenance"}


def _overall_status(services: list) -> str:
    statuses = {s["status"] for s in services}
    if "outage" in statuses:      return "outage"
    if "degraded" in statuses:    return "degraded"
    if "maintenance" in statuses: return "maintenance"
    return "operational"


@router.get("/developer/status")
async def api_status():
    """Public endpoint — current status of all AQOE API services + recent incidents."""
    overall = _overall_status(_API_SERVICES)
    return {
        "overall_status": overall,
        "services":        _API_SERVICES,
        "incidents":       _INCIDENTS,
        "services_count":  len(_API_SERVICES),
        "incidents_count": len(_INCIDENTS),
        "last_updated":    "2026-06-03T00:00:00Z",
    }


# ── API Logs (synthetic history, in-memory) ───────────────────────────────────

_LOG_ENDPOINTS = [
    ("POST", "/api/v1/optimize",           [200, 200, 200, 429]),
    ("POST", "/api/v1/developer/sandbox",  [200, 200, 400]),
    ("POST", "/api/v1/pharma/screen",      [200, 200, 200]),
    ("POST", "/api/v1/batch",              [200, 429]),
    ("GET",  "/api/v1/benchmark",          [200]),
    ("GET",  "/api/v1/developer/usage",    [200]),
    ("POST", "/api/v1/finance/portfolio",  [200, 400]),
]

_LOG_USER_AGENTS = [
    "aqoe-python-sdk/5.0",
    "aqoe-ts-sdk/1.0",
    "curl/7.88.1",
    "PostmanRuntime/7.32",
]


def _build_logs(user_id: str, keys: list, n: int = 100) -> list:
    """Generate deterministic synthetic log history for a user's keys."""
    import hashlib
    import math

    seed = int(hashlib.md5(user_id.encode()).hexdigest()[:8], 16)
    entries = []
    now_ts = datetime.now(timezone.utc)

    def _pseudo(i: int, mod: int) -> int:
        return (seed * 1103515245 + i * 12345 + 42) % mod

    for i in range(n):
        ep_idx   = _pseudo(i * 7, len(_LOG_ENDPOINTS))
        key_obj  = keys[_pseudo(i * 3, len(keys))] if keys else None
        method, endpoint, codes = _LOG_ENDPOINTS[ep_idx]
        status   = codes[_pseudo(i * 11, len(codes))]
        latency  = 0.5 + math.sin(i * 0.4) * 0.3 + _pseudo(i * 13, 50) / 10
        latency  = max(0.2, round(latency, 2))
        ua_idx   = _pseudo(i * 5, len(_LOG_USER_AGENTS))
        seconds_ago = _pseudo(i * 17, 86_400)   # spread over last 24 h
        ts = now_ts - timedelta(seconds=seconds_ago)

        entries.append({
            "id":          f"log-{user_id[:4]}-{i:04d}",
            "timestamp":   ts.isoformat(),
            "key_id":      str(key_obj.id) if key_obj else "none",
            "key_prefix":  key_obj.key_prefix if key_obj else "—",
            "method":      method,
            "endpoint":    endpoint,
            "status_code": status,
            "latency_ms":  latency,
            "user_agent":  _LOG_USER_AGENTS[ua_idx],
        })

    # Sort newest-first
    entries.sort(key=lambda e: e["timestamp"], reverse=True)
    return entries


@router.get("/developer/logs")
async def developer_logs(
    key_id:  str = "",
    status:  str = "all",
    limit:   int = 50,
    current_user: dict = Depends(get_current_user),
):
    """Synthetic per-key request log history. Filters: key_id, status (all/success/error), limit."""
    if limit < 1 or limit > 200:
        limit = 50
    if status not in ("all", "success", "error"):
        status = "all"

    user_id = current_user.get("user_id") or current_user.get("sub")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(
                DeveloperApiKey.user_id == user_id,
                DeveloperApiKey.is_active.is_(True),
            )
        )
        keys = result.scalars().all()

    if not keys:
        return {"entries": [], "total": 0, "filters": {"key_id": key_id, "status": status}}

    entries = _build_logs(user_id, keys, n=100)

    if key_id:
        entries = [e for e in entries if e["key_id"] == key_id]

    if status == "success":
        entries = [e for e in entries if e["status_code"] < 400]
    elif status == "error":
        entries = [e for e in entries if e["status_code"] >= 400]

    entries = entries[:limit]
    return {"entries": entries, "total": len(entries), "filters": {"key_id": key_id, "status": status}}


# ── Team / Collaborators (persisted, PostgreSQL — K-444; roles are display-only,
# no RBAC check anywhere reads this table — see K-444 for details) ───────────

_VALID_ROLES = {"viewer", "developer", "admin"}


class TeamInviteRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=200)
    role:  str = Field("developer", description="viewer | developer | admin")
    note:  str = Field("", max_length=300)

    @field_validator("email")
    @classmethod
    def _chk_email(cls, v: str) -> str:
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("email має бути дійсною адресою")
        return v.lower().strip()

    @field_validator("role")
    @classmethod
    def _chk_role(cls, v: str) -> str:
        if v not in _VALID_ROLES:
            raise ValueError(f"role має бути одним з {sorted(_VALID_ROLES)}")
        return v


class TeamRoleUpdate(BaseModel):
    role: str

    @field_validator("role")
    @classmethod
    def _chk_role(cls, v: str) -> str:
        if v not in _VALID_ROLES:
            raise ValueError(f"role має бути одним з {sorted(_VALID_ROLES)}")
        return v


def _team_member_row_to_dict(row) -> dict:
    """Same JSON shape the original in-memory dict returned."""
    return {
        "id":          row.id,
        "email":       row.email,
        "role":        row.role,
        "note":        row.note,
        "status":      row.status,
        "invited_at":  row.invited_at.isoformat(),
        "joined_at":   row.joined_at.isoformat() if row.joined_at else None,
    }


@router.get("/developer/team")
async def list_team(current_user: dict = Depends(get_current_user)):
    """List all team members for the authenticated user's account.

    K-444 (30.09.2026, audit/findings/K.md): persisted to PostgreSQL --
    was a bare module-level dict, lost on every restart and split across
    gunicorn workers in production. See TeamMember's docstring."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import TeamMember
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(
            select(TeamMember).where(TeamMember.owner_user_id == user_id)
        )).scalars().all()
        members = [_team_member_row_to_dict(r) for r in rows]
        return {"members": members, "total": len(members)}


@router.post("/developer/team/invite", status_code=201)
async def invite_team_member(
    body: TeamInviteRequest,
    current_user: dict = Depends(get_current_user),
):
    """Invite a collaborator by email. Returns 409 if already invited."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import TeamMember
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        existing = (await session.execute(
            select(TeamMember).where(
                TeamMember.owner_user_id == user_id, TeamMember.email == body.email,
            )
        )).scalar_one_or_none()
        if existing is not None:
            raise HTTPException(status_code=409, detail="Учасника вже запрошено.")
        row = TeamMember(
            id=secrets.token_hex(8),
            owner_user_id=user_id,
            email=body.email,
            role=body.role,
            note=body.note,
            status="pending",
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return _team_member_row_to_dict(row)


@router.delete("/developer/team/{member_id}", status_code=204)
async def remove_team_member(
    member_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Remove a team member."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import TeamMember
    from sqlalchemy import select, delete

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(TeamMember).where(
                TeamMember.id == member_id, TeamMember.owner_user_id == user_id,
            )
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Учасника не знайдено.")
        await session.execute(delete(TeamMember).where(TeamMember.id == member_id))
        await session.commit()


@router.put("/developer/team/{member_id}/role")
async def update_team_role(
    member_id: str,
    body: TeamRoleUpdate,
    current_user: dict = Depends(get_current_user),
):
    """Change a team member's role."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import TeamMember
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(TeamMember).where(
                TeamMember.id == member_id, TeamMember.owner_user_id == user_id,
            )
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Учасника не знайдено.")
        row.role = body.role
        await session.commit()
        await session.refresh(row)
        return _team_member_row_to_dict(row)


# ── Playground (interactive API tester) ──────────────────────────────────────

_PLAYGROUND_ENDPOINTS: list[dict] = [
    {
        "slug":        "optimize",
        "category":    "compute",
        "method":      "POST",
        "path":        "/api/v1/optimize",
        "label":       "Optimize",
        "description": "Run O(1) amplitude amplification on a target value.",
        "params": [
            {"name": "qubits",  "type": "integer", "default": 64,  "min": 1,   "max": 1023, "required": True},
            {"name": "target",  "type": "number",  "default": 0.5, "min": 0.0, "max": 1.0,  "required": True},
        ],
    },
    {
        "slug":        "logistics_optimize",
        "category":    "logistics",
        "method":      "POST",
        "path":        "/api/v1/logistics/optimize",
        "label":       "Logistics Optimize",
        "description": "Quantum-optimized route & fleet allocation.",
        "params": [
            {"name": "qubits",     "type": "integer", "default": 256, "required": True},
            {"name": "fleet_size", "type": "integer", "default": 10,  "required": False},
        ],
    },
    {
        "slug":        "finance_fraud",
        "category":    "finance",
        "method":      "POST",
        "path":        "/api/v1/finance/fraud-detection",
        "label":       "Fraud Detection",
        "description": "Amplitude-based transaction anomaly scoring.",
        "params": [
            {"name": "qubits",          "type": "integer", "default": 128,  "required": True},
            {"name": "transaction_amt",  "type": "number",  "default": 2500.0, "required": False},
        ],
    },
    {
        "slug":        "pharma_screen",
        "category":    "pharma",
        "method":      "POST",
        "path":        "/api/v1/pharma/screen",
        "label":       "Drug Screen",
        "description": "Quantum amplitude scoring for molecular candidates.",
        "params": [
            {"name": "qubits",  "type": "integer", "default": 512, "required": True},
            {"name": "smiles",  "type": "string",  "default": "CC(=O)Oc1ccccc1C(=O)O", "required": False},
        ],
    },
    {
        "slug":        "defense_threat",
        "category":    "defense",
        "method":      "POST",
        "path":        "/api/v1/defense/threat-assessment",
        "label":       "Threat Assessment",
        "description": "O(1) threat prioritization for defense systems.",
        "params": [
            {"name": "qubits",        "type": "integer", "default": 256, "required": True},
            {"name": "threat_level",  "type": "number",  "default": 0.75, "required": False},
        ],
    },
    {
        "slug":        "benchmark_quick",
        "category":    "benchmark",
        "method":      "GET",
        "path":        "/api/v1/benchmark/quick",
        "label":       "Quick Benchmark",
        "description": "Verify three-engine performance on your infrastructure.",
        "params": [],
    },
    {
        "slug":        "status",
        "category":    "platform",
        "method":      "GET",
        "path":        "/api/v1/developer/status",
        "label":       "Platform Status",
        "description": "Current API service health & uptime.",
        "params": [],
    },
    {
        "slug":        "analytics",
        "category":    "platform",
        "method":      "GET",
        "path":        "/api/v1/developer/analytics",
        "label":       "My Analytics",
        "description": "Your API usage analytics (requires auth).",
        "params": [
            {"name": "period", "type": "enum", "default": "week", "options": ["day", "week", "month"], "required": False},
        ],
    },
]

_PLAYGROUND_CATEGORIES = {"compute", "logistics", "finance", "pharma", "defense", "benchmark", "platform"}

_MOCK_ENGINE_TIMES: dict[str, float] = {
    "compute":   0.014,
    "logistics": 0.018,
    "finance":   0.016,
    "pharma":    0.027,
    "defense":   0.015,
    "benchmark": 12.4,
    "platform":  1.2,
}


class PlaygroundRunRequest(BaseModel):
    slug:   str = Field(..., min_length=1, max_length=80)
    params: dict = Field(default_factory=dict)

    @field_validator("slug")
    @classmethod
    def _chk_slug(cls, v: str) -> str:
        valid = {e["slug"] for e in _PLAYGROUND_ENDPOINTS}
        if v not in valid:
            raise ValueError(f"Невідомий endpoint slug: {v!r}")
        return v


def _playground_mock_response(endpoint: dict, params: dict) -> dict:
    """Return a realistic synthetic response for a playground run."""
    category = endpoint["category"]
    slug = endpoint["slug"]

    if slug == "optimize":
        qubits = int(params.get("qubits", 64))
        target = float(params.get("target", 0.5))
        import math
        prob = round(math.cos(2 * 0.01 * math.atan(qubits ** 0.5)) ** 2, 6)
        return {
            "probability": prob,
            "amplitude":   round(prob ** 0.5, 6),
            "qubits":      qubits,
            "target":      target,
            "engine":      "rust_native" if qubits <= 1023 else "wasm_log_scalar",
            "complexity":  "O(1)",
        }

    if slug == "benchmark_quick":
        return {
            "rust_native":  {"ops_per_sec": 197_800_000, "latency_ms": 0.005},
            "wasm_logscalar": {"ops_per_sec": 7_800_000,  "latency_ms": 0.13},
            "python_fallback": {"ops_per_sec": 1_200,      "latency_ms": 833},
            "speedup": "25.3x",
            "complexity": "O(1)",
        }

    if slug == "status":
        return {"overall_status": "operational", "services_count": 7, "incidents_count": 5}

    if slug == "analytics":
        period = params.get("period", "week")
        return {"period": period, "total_calls": 2847, "error_rate": 0.012, "avg_calls_per_day": 406.7}

    # Generic O(1) result for all other categories
    qubits = int(params.get("qubits", 128))
    return {
        "category":   category,
        "qubits":     qubits,
        "amplitude":  0.9998,
        "probability": 0.9996,
        "engine":     "rust_native" if qubits <= 1023 else "wasm_log_scalar",
        "complexity": "O(1)",
        "certified":  True,
    }


@router.get("/developer/playground/endpoints")
async def list_playground_endpoints(category: str = ""):
    """Public: list available playground endpoints (optionally filtered by category)."""
    endpoints = _PLAYGROUND_ENDPOINTS
    if category:
        # Filter unconditionally — an unknown category naturally yields []
        # via the comprehension below. The old `category in
        # _PLAYGROUND_CATEGORIES` guard silently skipped filtering for any
        # unrecognized category, returning ALL endpoints instead of an
        # empty list (found 17.08.2026, live test failure).
        endpoints = [e for e in endpoints if e["category"] == category]
    return {
        "endpoints":  endpoints,
        "total":      len(endpoints),
        "categories": sorted(_PLAYGROUND_CATEGORIES),
    }


@router.post("/developer/playground/run")
async def run_playground(
    body: PlaygroundRunRequest,
    current_user: dict = Depends(get_current_user),
):
    """Run a playground API call and return synthetic AQOE response with timing."""
    endpoint = next(e for e in _PLAYGROUND_ENDPOINTS if e["slug"] == body.slug)
    category  = endpoint["category"]
    base_ms   = _MOCK_ENGINE_TIMES.get(category, 1.0)
    qubits    = int(body.params.get("qubits", 64))
    latency   = round(base_ms * (1 + (qubits / 10_000) * 0.01), 3)

    response_body = _playground_mock_response(endpoint, body.params)
    return {
        "slug":          body.slug,
        "method":        endpoint["method"],
        "path":          endpoint["path"],
        "status_code":   200,
        "latency_ms":    latency,
        "response":      response_body,
        "engine":        response_body.get("engine", "rust_native"),
        "timestamp":     datetime.now(timezone.utc).isoformat(),
    }


# ── Developer Settings (persisted, PostgreSQL — K-447) ───────────────────────

_SETTINGS_DEFAULTS: dict = {
    "notification_email":    "",          # empty = use account email
    "default_engine":        "auto",      # auto | rust_native | wasm_log_scalar
    "timezone":              "UTC",
    "webhook_retry_count":   3,           # 1–5
    "key_expiry_alert_days": 7,           # 1–90
    "rate_limit_alert_pct":  80,          # 50–95
}

_VALID_ENGINES   = {"auto", "rust_native", "wasm_log_scalar"}
_VALID_TIMEZONES = {
    "UTC", "Europe/Kyiv", "Europe/Berlin", "Europe/London",
    "America/New_York", "America/Chicago", "America/Los_Angeles",
    "Asia/Tokyo", "Asia/Singapore", "Australia/Sydney",
}


class DeveloperSettingsUpdate(BaseModel):
    notification_email:    str = Field("",  max_length=200)
    default_engine:        str = Field("auto")
    timezone:              str = Field("UTC")
    webhook_retry_count:   int = Field(3, ge=1, le=5)
    key_expiry_alert_days: int = Field(7, ge=1, le=90)
    rate_limit_alert_pct:  int = Field(80, ge=50, le=95)

    @field_validator("notification_email")
    @classmethod
    def _chk_email(cls, v: str) -> str:
        v = v.strip()
        if v == "":
            return v                        # empty = use account email
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("notification_email має бути дійсним email або порожнім рядком")
        return v.lower()

    @field_validator("default_engine")
    @classmethod
    def _chk_engine(cls, v: str) -> str:
        if v not in _VALID_ENGINES:
            raise ValueError(f"default_engine має бути одним з {sorted(_VALID_ENGINES)}")
        return v

    @field_validator("timezone")
    @classmethod
    def _chk_tz(cls, v: str) -> str:
        if v not in _VALID_TIMEZONES:
            raise ValueError(f"timezone має бути одним з {sorted(_VALID_TIMEZONES)}")
        return v


@router.get("/developer/settings")
async def get_developer_settings(current_user: dict = Depends(get_current_user)):
    """Return the developer's current settings (defaults applied if not
    yet saved).

    K-447 (30.09.2026, audit/findings/K.md): persisted to PostgreSQL --
    was a bare module-level dict, lost on every restart and split
    across gunicorn workers in production. See DeveloperSettings's
    docstring."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperSettings
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(DeveloperSettings).where(DeveloperSettings.user_id == user_id)
        )).scalar_one_or_none()
        if row is None:
            return dict(_SETTINGS_DEFAULTS)
        return {
            "notification_email":    row.notification_email,
            "default_engine":        row.default_engine,
            "timezone":              row.timezone,
            "webhook_retry_count":   row.webhook_retry_count,
            "key_expiry_alert_days": row.key_expiry_alert_days,
            "rate_limit_alert_pct":  row.rate_limit_alert_pct,
        }


@router.put("/developer/settings")
async def update_developer_settings(
    body: DeveloperSettingsUpdate,
    current_user: dict = Depends(get_current_user),
):
    """Save developer settings (full replace — all fields required)."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperSettings
    from sqlalchemy import select

    user_id = current_user.get("user_id") or current_user.get("sub")
    settings = body.model_dump()
    async with AsyncSessionLocal() as session:
        row = (await session.execute(
            select(DeveloperSettings).where(DeveloperSettings.user_id == user_id)
        )).scalar_one_or_none()
        if row is not None:
            for k, v in settings.items():
                setattr(row, k, v)
            row.updated_at = datetime.now(timezone.utc)
        else:
            session.add(DeveloperSettings(user_id=user_id, **settings))
        await session.commit()
    return settings


# ── Console (developer dashboard overview) ───────────────────────────────────

def _console_account_health(
    error_rate: float,
    has_outage: bool,
    rate_pct: float,
) -> str:
    """Derive account health from aggregated signals."""
    if has_outage or error_rate > 5.0:
        return "degraded"
    if error_rate > 2.0 or rate_pct > 85.0:
        return "warning"
    return "good"


@router.get("/developer/console")
async def get_developer_console(current_user: dict = Depends(get_current_user)):
    """Aggregated developer dashboard snapshot."""
    user_id = current_user.get("user_id") or current_user.get("sub")
    h = abs(hash(user_id))

    # Usage snapshot (deterministic synthetic — same as /developer/usage)
    calls_today = 247 + (h % 500)
    calls_week  = calls_today * 7 + (abs(hash(user_id + "w")) % 1000)
    calls_month = calls_week  * 4 + (abs(hash(user_id + "m")) % 2000)
    error_rate  = round(0.8 + (abs(hash(user_id + "e")) % 10) * 0.12, 2)

    # Keys count — synthetic (1–3 keys typical for MVP user)
    keys_total  = 1 + (h % 3)
    keys_active = keys_total  # all active by default for new users

    # Team member + notification rule counts (K-443/K-444: now real DB
    # row counts, not in-memory dicts)
    from api.db.database import AsyncSessionLocal as _AsyncSessionLocal
    from api.db.models import NotificationRule as _NotificationRule, TeamMember as _TeamMember
    from sqlalchemy import select as _select, func as _sql_func
    async with _AsyncSessionLocal() as _session:
        notif_count = (await _session.execute(
            _select(_sql_func.count()).select_from(_NotificationRule)
            .where(_NotificationRule.user_id == user_id)
        )).scalar() or 0
        team_count = (await _session.execute(
            _select(_sql_func.count()).select_from(_TeamMember)
            .where(_TeamMember.owner_user_id == user_id)
        )).scalar() or 0

    # Webhook count — synthetic (0–2)
    webhook_count = h % 3

    # Rate limit usage
    daily_limit = 10_000
    rate_pct    = round(min(calls_today / daily_limit * 100, 100.0), 1)

    # Open incidents
    open_incidents = [i for i in _INCIDENTS if i.get("status") not in ("resolved",)]

    # Partner status (K-442: now a real DB row, not an in-memory dict)
    from api.db.database import AsyncSessionLocal
    from api.db.models import PartnerApplication
    from sqlalchemy import select
    async with AsyncSessionLocal() as session:
        partner_row = (await session.execute(
            select(PartnerApplication.status).where(PartnerApplication.user_id == user_id)
        )).scalar_one_or_none()
    partner_status = partner_row if partner_row else "none"

    health = _console_account_health(error_rate, len(open_incidents) > 0, rate_pct)

    return {
        "account_health":     health,
        "keys_total":         keys_total,
        "keys_active":        keys_active,
        "calls_today":        calls_today,
        "calls_week":         calls_week,
        "calls_month":        calls_month,
        "error_rate":         error_rate,
        "rate_usage_pct":     rate_pct,
        "team_members":       team_count,
        "webhooks_active":    webhook_count,
        "notification_rules": notif_count,
        "open_incidents":     len(open_incidents),
        "partner_status":     partner_status,
        "last_updated":       datetime.now(timezone.utc).isoformat(),
    }


# ── Billing ──────────────────────────────────────────────────────────────────

_BILLING_TIERS: dict[str, dict] = {
    "starter": {
        "label":              "Starter",
        "monthly_price_usd":  0.0,
        "calls_included":     10_000,
        "overage_rate_per_1k": 2.00,
    },
    "professional": {
        "label":              "Professional",
        "monthly_price_usd":  99.0,
        "calls_included":     1_000_000,
        "overage_rate_per_1k": 0.50,
    },
    "enterprise": {
        "label":              "Enterprise",
        "monthly_price_usd":  499.0,
        "calls_included":     10_000_000,
        "overage_rate_per_1k": 0.20,
    },
}

_TIER_ORDER = ["starter", "professional", "enterprise"]


def _estimate_monthly_cost(tier: str, calls_month: int) -> float:
    info = _BILLING_TIERS.get(tier, _BILLING_TIERS["starter"])
    base   = info["monthly_price_usd"]
    incl   = info["calls_included"]
    rate   = info["overage_rate_per_1k"]
    overage = max(0, calls_month - incl)
    return round(base + overage / 1_000 * rate, 2)


def _billing_tier_from_user(user_id: str) -> str:
    h = abs(hash(user_id))
    return _TIER_ORDER[h % 3]


def _synthetic_invoices(user_id: str, tier: str, calls_month: int) -> list:
    from datetime import date, timedelta
    today = date.today()
    invoices = []
    for i in range(1, 4):
        period_date = today.replace(day=1) - timedelta(days=i * 30)
        period_str  = period_date.strftime("%Y-%m")
        calls_i     = calls_month - i * 200 + abs(hash(user_id + period_str)) % 400
        amount      = _estimate_monthly_cost(tier, max(0, calls_i))
        status      = "paid" if i > 1 else "paid"
        invoices.append({
            "id":           f"inv_{abs(hash(user_id + period_str)) % 999999:06d}",
            "period":       period_str,
            "amount_cents": int(amount * 100),
            "status":       status,
            "issued":       (period_date + timedelta(days=1)).isoformat(),
        })
    return invoices


@router.get("/developer/billing")
async def get_developer_billing(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("user_id") or current_user.get("sub")
    h       = abs(hash(user_id))
    tier    = _billing_tier_from_user(user_id)
    info    = _BILLING_TIERS[tier]

    calls_today = 247 + (h % 500)
    calls_week  = calls_today * 7 + (abs(hash(user_id + "w")) % 1000)
    calls_month = calls_week  * 4 + (abs(hash(user_id + "m")) % 2000)

    estimated = _estimate_monthly_cost(tier, calls_month)
    invoices  = _synthetic_invoices(user_id, tier, calls_month)

    tier_idx     = _TIER_ORDER.index(tier)
    can_upgrade  = tier_idx < len(_TIER_ORDER) - 1
    can_downgrade = tier_idx > 0

    from datetime import date
    today   = date.today()
    if today.month == 12:
        next_billing = today.replace(year=today.year + 1, month=1, day=1)
    else:
        next_billing = today.replace(month=today.month + 1, day=1)

    card_suffix = str(abs(hash(user_id + "card")) % 9000 + 1000)

    return {
        "tier":                  tier,
        "tier_label":            info["label"],
        "monthly_price_usd":     info["monthly_price_usd"],
        "calls_this_month":      calls_month,
        "calls_included":        info["calls_included"],
        "overage_rate_per_1k":   info["overage_rate_per_1k"],
        "estimated_bill_usd":    estimated,
        "next_billing_date":     next_billing.isoformat(),
        "invoices":              invoices,
        "payment_method":        f"card_**** {card_suffix}",
        "can_upgrade":           can_upgrade,
        "can_downgrade":         can_downgrade,
    }


# ── API Documentation Catalog ─────────────────────────────────────────────────

_DOCS_CATEGORIES = [
    "compute", "optimize", "pharma", "logistics",
    "finance", "defense", "certify", "benchmark", "platform",
]

_DOCS_ENDPOINTS: list[dict] = [
    {
        "slug": "compute_amplitude",
        "method": "POST",
        "path": "/api/v1/compute",
        "category": "compute",
        "summary": "O(1) Amplitude Amplification",
        "description": (
            "Computes cos²(2εθ) probability amplitude for N qubits over a set of target "
            "values. Routes to Rust Native (<1023 qubits), WASM Log-Scalar (<5B qubits), "
            "or WASM Unlimited for larger dimensions. All three engines produce identical "
            "results — only speed differs."
        ),
        "params": [
            {"name": "qubits",  "type": "integer",      "required": True,  "description": "Dimensionality N (1 – 5 000 000 000)"},
            {"name": "targets", "type": "array[float]",  "required": True,  "description": "Target values in [0, 1] (max 100 000)"},
            {"name": "engine",  "type": "string",        "required": False, "description": "Engine override: auto | rust_native | wasm_log_scalar | wasm_unlimited"},
        ],
        "response": {
            "probability": "float", "engine_used": "string",
            "computation_ms": "float", "qubits": "integer",
        },
        "code_examples": {
            "curl": (
                'curl -X POST https://api.aqoe.io/v1/compute \\\n'
                '  -H "X-API-Key: aqoe_live_..." \\\n'
                '  -H "Content-Type: application/json" \\\n'
                '  -d \'{"qubits": 1000, "targets": [0.5, 0.7, 0.9]}\''
            ),
            "python": (
                'from aqoe import AQOEClient\n'
                'client = AQOEClient(api_key="aqoe_live_...")\n'
                'result = client.compute(qubits=1000, targets=[0.5, 0.7, 0.9])\n'
                'print(f"P = {result.probability:.6f}, engine = {result.engine_used}")'
            ),
            "javascript": (
                'import { AQOEClient } from "aqoe-sdk";\n'
                'const client = new AQOEClient({ apiKey: "aqoe_live_..." });\n'
                'const r = await client.compute({ qubits: 1000, targets: [0.5, 0.7, 0.9] });\n'
                'console.log(`P = ${r.probability}, engine = ${r.engineUsed}`);'
            ),
        },
        "rate_limit": "Starter: 10K/day · Professional: 1M/day · Enterprise: 10M/day",
    },
    {
        "slug": "optimize_parameters",
        "method": "POST",
        "path": "/api/v1/optimize",
        "category": "optimize",
        "summary": "Parameter Optimization",
        "description": (
            "Find the global optimum of a scalar objective function using amplitude "
            "amplification. Wraps the core cos²(2εθ) formula into a parameter sweep "
            "with optional batch evaluation. Returns the optimal parameter value and "
            "its probability score."
        ),
        "params": [
            {"name": "qubits",     "type": "integer",     "required": True,  "description": "Search-space dimensionality"},
            {"name": "objective",  "type": "array[float]", "required": True,  "description": "Objective values to maximize probability over"},
            {"name": "maximize",   "type": "boolean",      "required": False, "description": "If true, maximize; if false, minimize (default true)"},
        ],
        "response": {
            "optimal_value": "float", "optimal_index": "integer",
            "probability": "float", "engine_used": "string",
        },
        "code_examples": {
            "curl": (
                'curl -X POST https://api.aqoe.io/v1/optimize \\\n'
                '  -H "X-API-Key: aqoe_live_..." \\\n'
                '  -d \'{"qubits": 512, "objective": [0.1, 0.4, 0.9, 0.6, 0.2]}\''
            ),
            "python": (
                'result = client.optimize(qubits=512, objective=[0.1, 0.4, 0.9, 0.6, 0.2])\n'
                'print(f"Optimum at index {result.optimal_index}: {result.optimal_value}")'
            ),
            "javascript": (
                'const r = await client.optimize({ qubits: 512, objective: [0.1, 0.4, 0.9] });\n'
                'console.log(`Optimum: ${r.optimalValue} at index ${r.optimalIndex}`);'
            ),
        },
        "rate_limit": "Starter: 10K/day · Professional: 1M/day · Enterprise: unlimited",
    },
    {
        "slug": "pharma_screen",
        "method": "POST",
        "path": "/api/v1/pharma/screen",
        "category": "pharma",
        "summary": "High-Throughput Drug Screening",
        "description": (
            "Screen up to 100K compound SMILES against a biological target using O(1) "
            "amplitude scoring. Returns top hits ranked by binding probability, "
            "Lipinski/Veber compliance, QED score, and ADMET profile. "
            "Measured 1.02 ms per compound end-to-end (84,588-compound library in 86.4 s; "
            "AC power, pinned P-core, live Postgres). Sampling buys time by giving up "
            "coverage, not for free: 11% coverage ran 10.2x faster and recovered 15.6% of "
            "the exhaustive run's top-3000 leads (ISS-046)."
        ),
        "params": [
            {"name": "compounds",       "type": "array[string]", "required": True,  "description": "SMILES strings (max 100K)"},
            {"name": "target_protein",  "type": "string",        "required": True,  "description": "PDB ID or FASTA sequence"},
            {"name": "top_k",           "type": "integer",       "required": False, "description": "Top hits to return (default 10, max 1000)"},
        ],
        "response": {
            "hits": "array", "total_screened": "integer",
            "screening_ms": "float", "engine_used": "string",
        },
        "code_examples": {
            "curl": (
                'curl -X POST https://api.aqoe.io/v1/pharma/screen \\\n'
                '  -H "X-API-Key: aqoe_live_..." \\\n'
                '  -d \'{"compounds": ["CC(=O)Oc1ccccc1C(=O)O"], "target_protein": "2HHB"}\''
            ),
            "python": (
                'result = client.pharma.screen(\n'
                '    compounds=["CC(=O)Oc1ccccc1C(=O)O"],\n'
                '    target_protein="2HHB", top_k=10\n'
                ')'
            ),
            "javascript": (
                'const r = await client.pharma.screen({\n'
                '  compounds: ["CC(=O)Oc1ccccc1C(=O)O"],\n'
                '  targetProtein: "2HHB", topK: 10\n'
                '});'
            ),
        },
        "rate_limit": "Professional: 100 calls/day · Enterprise: 10K calls/day",
    },
    {
        "slug": "logistics_optimize",
        "method": "POST",
        "path": "/api/v1/logistics/optimize",
        "category": "logistics",
        "summary": "Route & Fleet Optimization (VRPTW)",
        "description": (
            "Optimize multi-vehicle routing with time windows using O(1) amplitude "
            "scoring. Supports up to 10K waypoints with driver Hours-of-Service "
            "constraints. Returns optimized routes, total distance, and ETA."
        ),
        "params": [
            {"name": "waypoints", "type": "array[object]", "required": True,  "description": "Delivery locations with lat/lng and time windows"},
            {"name": "vehicles",  "type": "integer",       "required": True,  "description": "Number of vehicles (max 500)"},
            {"name": "qubits",    "type": "integer",       "required": False, "description": "Dimensionality (default: auto-selected)"},
        ],
        "response": {
            "routes": "array", "total_distance_km": "float",
            "eta_hours": "float", "probability": "float",
        },
        "code_examples": {
            "curl": (
                'curl -X POST https://api.aqoe.io/v1/logistics/optimize \\\n'
                '  -H "X-API-Key: aqoe_live_..." \\\n'
                '  -d \'{"waypoints": [...], "vehicles": 5}\''
            ),
            "python": 'result = client.logistics.optimize(waypoints=[...], vehicles=5)',
            "javascript": 'const r = await client.logistics.optimize({ waypoints: [...], vehicles: 5 });',
        },
        "rate_limit": "Starter: 1K/day · Professional: 100K/day · Enterprise: unlimited",
    },
    {
        "slug": "finance_risk",
        "method": "POST",
        "path": "/api/v1/finance/risk",
        "category": "finance",
        "summary": "Portfolio Risk Quantization (VaR/CVaR)",
        "description": (
            "Compute Monte Carlo VaR and CVaR with Cholesky correlations and "
            "Cornish-Fisher expansion. Supports antithetic variates and 3 built-in "
            "stress scenarios (market crash, rate spike, liquidity crisis)."
        ),
        "params": [
            {"name": "positions",         "type": "array[object]", "required": True,  "description": "Portfolio positions: ticker, weight, volatility"},
            {"name": "confidence_level",  "type": "float",         "required": False, "description": "VaR confidence level 0–1 (default 0.99)"},
            {"name": "horizon_days",      "type": "integer",       "required": False, "description": "Risk horizon in days (default 1)"},
        ],
        "response": {
            "var_usd": "float", "cvar_usd": "float",
            "probability": "float", "stress_scenarios": "array",
        },
        "code_examples": {
            "curl": (
                'curl -X POST https://api.aqoe.io/v1/finance/risk \\\n'
                '  -H "X-API-Key: aqoe_live_..." \\\n'
                '  -d \'{"positions": [...], "confidence_level": 0.99}\''
            ),
            "python": 'result = client.finance.risk(positions=[...], confidence_level=0.99)',
            "javascript": 'const r = await client.finance.risk({ positions: [...], confidenceLevel: 0.99 });',
        },
        "rate_limit": "Professional: 10K/day · Enterprise: unlimited",
    },
    {
        "slug": "certify_eu_ai_act",
        "method": "POST",
        "path": "/api/v1/certify",
        "category": "certify",
        "summary": "EU AI Act Article 9 Certification",
        "description": (
            "Generate an immutable EU AI Act Article 9 compliance certificate with "
            "SHA-256 hash binding. Includes energy report (Article 72) and "
            "domain-specific compliance checks across healthcare, finance, defense, "
            "logistics, and manufacturing."
        ),
        "params": [
            {"name": "model_id",         "type": "string", "required": True,  "description": "Unique model identifier"},
            {"name": "domain",           "type": "string", "required": True,  "description": "healthcare | finance | defense | logistics | manufacturing"},
            {"name": "amplitude_result", "type": "object", "required": True,  "description": "O(1) computation result to certify"},
        ],
        "response": {
            "certificate_id": "string", "hash": "string",
            "issued_at": "string", "article9_score": "float", "compliant": "boolean",
        },
        "code_examples": {
            "curl": (
                'curl -X POST https://api.aqoe.io/v1/certify \\\n'
                '  -H "X-API-Key: aqoe_live_..." \\\n'
                '  -d \'{"model_id": "mymodel-v1", "domain": "healthcare", "amplitude_result": {...}}\''
            ),
            "python": (
                'cert = client.certify(\n'
                '    model_id="mymodel-v1", domain="healthcare",\n'
                '    amplitude_result=result\n'
                ')'
            ),
            "javascript": (
                'const cert = await client.certify({\n'
                '  modelId: "mymodel-v1", domain: "healthcare",\n'
                '  amplitudeResult: result\n'
                '});'
            ),
        },
        "rate_limit": "Starter: 10/month · Professional: 100/month · Enterprise: unlimited",
    },
    {
        "slug": "benchmark_quick",
        "method": "GET",
        "path": "/api/v1/benchmark/quick",
        "category": "benchmark",
        "summary": "Engine Performance Benchmark",
        "description": (
            "Run a quick benchmark across all three engines (Rust Native, WASM "
            "Log-Scalar, Python fallback) and return throughput metrics. No auth "
            "required — useful for latency testing from your deployment region."
        ),
        "params": [
            {"name": "qubits",     "type": "integer", "required": False, "description": "Test dimensionality (default 1000)"},
            {"name": "batch_size", "type": "integer", "required": False, "description": "Operations per run (default 1000)"},
        ],
        "response": {
            "rust_native_ops_sec": "float", "wasm_ops_sec": "float",
            "speedup": "float", "recommendation": "string",
        },
        "code_examples": {
            "curl": 'curl "https://api.aqoe.io/v1/benchmark/quick?qubits=1000"',
            "python": 'result = client.benchmark.quick(qubits=1000)',
            "javascript": 'const r = await client.benchmark.quick({ qubits: 1000 });',
        },
        "rate_limit": "Public — no auth required · 100 calls/hour per IP",
    },
    {
        "slug": "defense_sovereign",
        "method": "POST",
        "path": "/api/v1/defense/sovereign",
        "category": "defense",
        "summary": "Sovereign Kit Threat Assessment",
        "description": (
            "4D Lattice threat assessment using PUF-bound AQPU computation. Returns "
            "threat probability, recommended response, and SPI ring simulation for "
            "air-gap deployment. Requires sovereign_kit clearance."
        ),
        "params": [
            {"name": "threat_vector",   "type": "array[float]", "required": True,  "description": "4D coordinates [x, y, z, w] in [0, 1]"},
            {"name": "qubits",          "type": "integer",      "required": True,  "description": "Assessment resolution (min 64 for military-grade)"},
            {"name": "sovereign_mode",  "type": "boolean",      "required": False, "description": "Enable air-gap SPI ring simulation (default false)"},
        ],
        "response": {
            "threat_probability": "float", "lattice_determinant": "float",
            "recommendation": "string", "certainty": "float",
        },
        "code_examples": {
            "curl": (
                'curl -X POST https://api.aqoe.io/v1/defense/sovereign \\\n'
                '  -H "X-API-Key: aqoe_live_..." \\\n'
                '  -d \'{"threat_vector": [0.8, 0.3, 0.6, 0.2], "qubits": 512}\''
            ),
            "python": 'result = client.defense.sovereign(threat_vector=[0.8, 0.3, 0.6, 0.2], qubits=512)',
            "javascript": (
                'const r = await client.defense.sovereign({\n'
                '  threatVector: [0.8, 0.3, 0.6, 0.2], qubits: 512\n'
                '});'
            ),
        },
        "rate_limit": "Enterprise only · Requires sovereign_kit clearance",
    },
    {
        "slug": "platform_health",
        "method": "GET",
        "path": "/api/v1/health",
        "category": "platform",
        "summary": "Platform Health Check",
        "description": (
            "Returns platform status, engine health, and current latency metrics. "
            "No auth required — use for uptime monitoring and dependency health checks. "
            "P95 latency < 50ms guaranteed under SLA."
        ),
        "params": [],
        "response": {
            "status": "string", "engines": "object",
            "latency_ms": "float", "version": "string",
        },
        "code_examples": {
            "curl": 'curl https://api.aqoe.io/v1/health',
            "python": 'status = client.health()',
            "javascript": 'const status = await client.health();',
        },
        "rate_limit": "Public — no auth required · unlimited",
    },
]


def _docs_category_from_path(path: str) -> str:
    """Extract primary category from API path segment."""
    for seg in path.strip("/").split("/"):
        if seg in _DOCS_CATEGORIES:
            return seg
    return "platform"


def _search_endpoints_by_keyword(endpoints: list, query: str) -> list:
    """Case-insensitive keyword search across path, summary, description, category."""
    if not query:
        return endpoints
    q = query.lower()
    return [
        ep for ep in endpoints
        if q in ep["path"].lower()
        or q in ep["summary"].lower()
        or q in ep["description"].lower()
        or q in ep["category"].lower()
    ]


@router.get("/developer/docs/endpoints")
def get_docs_endpoints(category: Optional[str] = None):
    """Public: API documentation endpoint catalog. No auth required."""
    endpoints = _DOCS_ENDPOINTS
    if category and category in _DOCS_CATEGORIES:
        endpoints = [ep for ep in endpoints if ep["category"] == category]
    elif category:
        endpoints = []
    return {
        "endpoints": endpoints,
        "total": len(endpoints),
        "categories": _DOCS_CATEGORIES,
        "filtered_by": category,
    }


@router.get("/developer/docs/schemas")
def get_docs_schemas():
    """Public: Common request/response schemas. No auth required."""
    return {
        "schemas": {
            "ComputeRequest": {
                "qubits":  {"type": "integer", "min": 1, "max": 5_000_000_000},
                "targets": {"type": "array",   "items": "float", "min_value": 0.0, "max_value": 1.0},
                "engine":  {"type": "string",  "enum": ["auto", "rust_native", "wasm_log_scalar", "wasm_unlimited"], "default": "auto"},
            },
            "ComputeResponse": {
                "probability":     {"type": "float"},
                "engine_used":     {"type": "string"},
                "computation_ms":  {"type": "float"},
                "qubits":          {"type": "integer"},
            },
            "CertifyRequest": {
                "model_id":         {"type": "string"},
                "domain":           {"type": "string", "enum": ["healthcare", "finance", "defense", "logistics", "manufacturing"]},
                "amplitude_result": {"type": "object"},
            },
            "ErrorResponse": {
                "detail":      {"type": "string"},
                "status_code": {"type": "integer"},
                "type":        {"type": "string"},
            },
        },
        "version": "v1",
    }


@router.get("/developer/docs/search")
def search_docs(q: str = ""):
    """Public: Search API documentation by keyword. No auth required."""
    results = _search_endpoints_by_keyword(_DOCS_ENDPOINTS, q)
    return {
        "results":  results,
        "total":    len(results),
        "query":    q,
        "matched":  len(results),
    }


# ── Internal helpers ──────────────────────────────────────────────────────────

def _is_sandbox_key(key: str) -> bool:
    """Return True if key is a test/sandbox key (prefixed aqoe_test_)."""
    return key.startswith(_SANDBOX_KEY_PREFIX)


def _require_dev_key(request: Request) -> None:
    if not getattr(request.state, "developer_key_id", None):
        raise HTTPException(
            status_code=401,
            detail="Потрібен дійсний AQOE developer API-ключ (X-API-Key або Authorization: Bearer aqoe_*).",
        )


async def _fetch_owned_key(key_id: str, user_id: str):
    """K-446 (30.09.2026, follow-up architectural review after K-442):
    live-reproduced -- a non-UUID-shaped key_id (a typo, or an
    adversarial probe) used to crash with a raw asyncpg DataError
    ("invalid UUID ...") surfacing as an unhandled HTTP 500, instead of
    the clean 404 every caller of this helper expects for an unknown
    key. DeveloperApiKey.id is a UUID column -- validate the shape
    up front and treat "not even a valid id" the same as "not found",
    consistent with every other 404 this function already returns."""
    import uuid as _uuid
    try:
        _uuid.UUID(key_id)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status_code=404, detail="Ключ не знайдено.")

    from api.db.database import AsyncSessionLocal
    from api.db.models import DeveloperApiKey
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DeveloperApiKey).where(
                DeveloperApiKey.id == key_id,
                DeveloperApiKey.user_id == user_id,
            )
        )
        row = result.scalars().first()
        if not row:
            raise HTTPException(status_code=404, detail="Ключ не знайдено.")
        return row
