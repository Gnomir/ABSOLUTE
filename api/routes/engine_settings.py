"""
Engine Settings API — Per-License Compute Engine Override

Allows clients to override the default Poincaré Disk auto-routing
with a fixed engine choice (rust_native / wasm / python) or a speed
preset (max_speed / balanced / max_precision).

Auth: Bearer JWT (identifies user) + X-License-Key header (preference target).

Endpoints:
  GET  /engine-settings           — current preference for this license
  PUT  /engine-settings           — update preference
  GET  /engine-settings/available — engines/presets available for this tier
  POST /engine-settings/reset     — reset to auto (Poincaré routing)
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, field_validator

from api.middleware.engine_pref import (
    _PRESET_TO_MODE,
    _VALID_MODES,
    _get_mode_from_redis,
    _set_mode_in_redis,
    _ENGINE_PREF_TTL,
)

logger = logging.getLogger(__name__)
router = APIRouter()

_VALID_PRESETS = frozenset(_PRESET_TO_MODE.keys())

# Tier → available engine modes
_TIER_ENGINES: dict[str, list[str]] = {
    "free":         ["auto", "rust_native", "python"],
    "starter":      ["auto", "rust_native", "python"],
    "professional": ["auto", "rust_native", "wasm", "python"],
    "enterprise":   ["auto", "rust_native", "wasm", "python"],
    "unlimited":    ["auto", "rust_native", "wasm", "python"],
}


# ── Pydantic models ───────────────────────────────────────────────────────────

class EngineSettingsUpdate(BaseModel):
    mode: Optional[str] = None    # "auto"|"rust_native"|"wasm"|"python"
    preset: Optional[str] = None  # "max_speed"|"balanced"|"max_precision"

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v):
        if v is not None and v not in _VALID_MODES:
            raise ValueError(f"mode must be one of: {sorted(_VALID_MODES)}")
        return v

    @field_validator("preset")
    @classmethod
    def validate_preset(cls, v):
        if v is not None and v not in _VALID_PRESETS:
            raise ValueError(
                f"preset must be one of: {sorted(_VALID_PRESETS)}")
        return v


# ── Helpers ───────────────────────────────────────────────────────────────────

def _require_license_key(request: Request) -> str:
    key = request.headers.get("X-License-Key", "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail="X-License-Key header is required for engine settings",
        )
    return key


async def _require_jwt(request: Request):
    """Raise 401 if no valid JWT."""
    try:
        from api.middleware.jwt_auth import get_current_user_from_request
        return await get_current_user_from_request(request)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))


async def _pg_get(license_key: str):
    """Fetch EnginePreference row from PostgreSQL, or None."""
    try:
        from api.db.database import AsyncSessionLocal
        from api.db.models import EnginePreference
        from sqlalchemy import select
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(EnginePreference).where(
                    EnginePreference.license_key == license_key
                )
            )
            return result.scalar_one_or_none()
    except Exception as e:
        logger.warning("engine_settings _pg_get failed: %s", e)
        return None


async def _pg_upsert(license_key: str, mode: str, preset: Optional[str]) -> None:
    """Insert or update EnginePreference in PostgreSQL."""
    from api.db.database import AsyncSessionLocal
    from api.db.models import EnginePreference, EnginePreferenceMode
    from sqlalchemy import select
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(EnginePreference).where(
                EnginePreference.license_key == license_key
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            row = EnginePreference(
                license_key=license_key,
                mode=EnginePreferenceMode(mode),
                preset=preset,
            )
            session.add(row)
        else:
            row.mode = EnginePreferenceMode(mode)
            row.preset = preset
        await session.commit()


async def _pg_delete(license_key: str) -> None:
    """Delete EnginePreference row from PostgreSQL."""
    try:
        from api.db.database import AsyncSessionLocal
        from api.db.models import EnginePreference
        from sqlalchemy import delete
        async with AsyncSessionLocal() as session:
            await session.execute(
                delete(EnginePreference).where(
                    EnginePreference.license_key == license_key
                )
            )
            await session.commit()
    except Exception as e:
        logger.warning("engine_settings _pg_delete failed: %s", e)


def _evict_redis(license_key: str, tier: str = "enterprise") -> None:
    """Remove engine_pref key from Redis cache using tier-isolated key."""
    try:
        from core.redis_cache import get_cache
        cache = get_cache()

        # CRITICAL FIX (2026-05-19): Use HMAC-signed tier-isolated key for eviction
        isolated_key = cache.generate_isolated_key(
            tier, license_key, "engine_pref")

        if hasattr(cache, "client") and cache.client:
            cache.client.delete(isolated_key)
        elif hasattr(cache, "_fallback_caches"):
            fallback = cache._get_fallback_cache(tier)
            fallback.pop(isolated_key, None)
    except Exception as e:
        logger.debug("engine_settings Redis evict failed: %s", e)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/engine-settings")
async def get_engine_settings(request: Request):
    """Return current engine preference for the authenticated license key."""
    await _require_jwt(request)
    license_key = _require_license_key(request)

    mode = _get_mode_from_redis(license_key)
    source = "redis" if mode else None
    preset_name: Optional[str] = None

    if mode is None:
        row = await _pg_get(license_key)
        if row:
            mode = row.mode.value if hasattr(
                row.mode, "value") else str(row.mode)
            preset_name = row.preset
            source = "postgresql"

    if mode is None:
        mode = "auto"
        source = "default"

    return {
        "license_key":    license_key[:8] + "...",
        "mode":           mode,
        "preset":         preset_name,
        "effective_mode": mode,
        "source":         source,
    }


@router.put("/engine-settings")
async def update_engine_settings(
    request: Request,
    body: EngineSettingsUpdate,
):
    """Update engine preference for the authenticated license key.

    Providing `preset` expands to the corresponding mode.
    Providing `mode` directly takes precedence over preset.
    """
    await _require_jwt(request)
    license_key = _require_license_key(request)

    if body.mode is None and body.preset is None:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one of: mode, preset",
        )

    if body.mode is not None:
        resolved_mode = body.mode
        preset_label = body.preset
    else:
        resolved_mode = _PRESET_TO_MODE[body.preset]  # type: ignore[index]
        preset_label = body.preset

    # Check tier access for wasm
    license_info = getattr(request.state, "license", {}) or {}
    tier = license_info.get("tier", "starter")
    allowed = _TIER_ENGINES.get(tier, _TIER_ENGINES["starter"])
    if resolved_mode not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Engine '{resolved_mode}' requires Professional tier or above",
        )

    try:
        await _pg_upsert(license_key, resolved_mode, preset_label)
    except Exception as e:
        logger.error("update_engine_settings DB write failed: %s", e)
        raise HTTPException(
            status_code=500, detail="Failed to persist engine preference")

    _set_mode_in_redis(license_key, resolved_mode)

    return {
        "license_key":    license_key[:8] + "...",
        "mode":           resolved_mode,
        "preset":         preset_label,
        "effective_mode": resolved_mode,
        "ttl_seconds":    _ENGINE_PREF_TTL,
        "message":        f"Engine mode set to '{resolved_mode}'",
    }


@router.get("/engine-settings/available")
async def get_available_engines(request: Request):
    """Return engines and presets available for this license tier."""
    await _require_jwt(request)
    license_info = getattr(request.state, "license", {}) or {}
    tier = license_info.get("tier", "starter")
    available_modes = _TIER_ENGINES.get(tier, _TIER_ENGINES["starter"])

    return {
        "tier": tier,
        "available_modes": available_modes,
        "engines": {
            "auto": {
                "label": "Auto (Poincaré Disk)",
                "description": "Automatic routing via R(N) = tanh(log₂(N+1)/10). Default.",
                "throughput": "up to 1.35B ops/sec",
                "available": True,
            },
            "rust_native": {
                "label": "Rust Native",
                "description": "Force Rust computation. 1.35B ops/sec. Caps at N=1023.",
                "throughput": "1.35B ops/sec",
                "available": "rust_native" in available_modes,
            },
            "wasm": {
                "label": "WASM Log-Scalar",
                "description": "Force WASM engine. 150M ops/sec. Handles N > 1023.",
                "throughput": "150M ops/sec",
                "available": "wasm" in available_modes,
            },
            "python": {
                "label": "Python Fallback",
                "description": "Emergency pure-Python O(1). ~1,200 ops/sec. Not recommended.",
                "throughput": "~1,200 ops/sec",
                "available": "python" in available_modes,
            },
        },
        "presets": [
            {
                "name": "max_speed",
                "resolves_to": "rust_native",
                "label": "Max Speed",
                "description": "Force Rust Native (1.35B ops/sec). Best for emergency/real-time.",
                "available": "rust_native" in available_modes,
            },
            {
                "name": "balanced",
                "resolves_to": "auto",
                "label": "Balanced",
                "description": "Auto Poincaré Disk routing (default). Optimal for most workloads.",
                "available": True,
            },
            {
                "name": "max_precision",
                "resolves_to": "wasm",
                "label": "Max Precision",
                "description": "Force WASM Log-Scalar. Best for research, large N > 1023.",
                "available": "wasm" in available_modes,
            },
        ],
    }


@router.post("/engine-settings/reset")
async def reset_engine_settings(request: Request):
    """Reset engine preference to auto (Poincaré Disk routing)."""
    user = await _require_jwt(request)
    license_key = _require_license_key(request)

    # CRITICAL FIX (2026-05-19): Extract tier from JWT for cache isolation
    tier = user.get("tier", "free")

    await _pg_delete(license_key)
    _evict_redis(license_key, tier=tier)  # CRITICAL: Pass tier

    return {
        "license_key": license_key[:8] + "...",
        "mode":        "auto",
        "message":     "Engine preference reset to auto (Poincaré Disk routing)",
    }
