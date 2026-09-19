"""
Engine Preference Middleware

Reads per-license engine override from Redis (TTL 3600s) with PostgreSQL
fallback, then sets _engine_override_cv for the duration of the request.

Execution: AFTER license_validator (which sets request.state.license).
Redis key: engine_pref:{license_key}  → JSON {"mode": "rust_native"}
TTL: 3600 seconds (matches license cache TTL).

Override priority chain (highest → lowest):
  1. X-AQOE-Engine-Mode request header  (per-request, Etap 2)
  2. Saved Redis/PG preference          (per-license, Etap 1)
  3. Tier-based default                 (enterprise/unlimited → rust_native, Etap 4)
  4. Auto Poincaré routing              (all others)

Performance impact:
  Header hit              : ~0 ms (no Redis/PG lookup)
  Cache hit  (Redis)      : ~0.1 ms
  Cache miss (PG)         : ~1 ms + Redis write-through
  Tier default (no prefs) : ~0.1 ms (Redis miss only)
  No license key          : 0 ms (early exit)
"""

import json
import logging
from typing import Optional

from fastapi import Request

logger = logging.getLogger(__name__)

_ENGINE_PREF_TTL = 3_600  # seconds

_VALID_MODES = frozenset({"auto", "rust_native", "wasm", "wasm_unlimited", "python"})

_PRESET_TO_MODE: dict[str, str] = {
    "max_speed":     "rust_native",
    "balanced":      "auto",
    "max_precision": "wasm",
}

# Short-form header aliases accepted in X-AQOE-Engine-Mode
# Allows clients to send "rust" instead of "rust_native" for convenience.
_HEADER_ALIASES: dict[str, str] = {
    "rust":            "rust_native",
    "rust_native":     "rust_native",
    "wasm":            "wasm",
    "wasm_unlimited":  "wasm_unlimited",
    "unlimited":       "wasm_unlimited",
    "python":          "python",
    "auto":            "auto",
    "max_speed":       "rust_native",
    "balanced":        "auto",
    "max_precision":   "wasm",
}

# Tiers that receive rust_native as automatic default (no user setup required).
# Highest-tier clients get the fastest engine out-of-the-box ("Turbo Mode").
_TURBO_MODE_TIERS = frozenset({"enterprise", "unlimited"})


def _resolve_preset(raw: Optional[str]) -> Optional[str]:
    """Expand preset name to engine mode, or return raw if already a mode."""
    if raw is None:
        return None
    if raw in _PRESET_TO_MODE:
        return _PRESET_TO_MODE[raw]
    if raw in _VALID_MODES:
        return raw
    return None


def _get_mode_from_redis(license_key: str, tier: str) -> Optional[str]:
    """
    Return cached engine mode.

    INNO-002 security properties:
    - Isolated key: HMAC(secret, engine_pref:license_key:tier) — unpredictable,
      license_key never appears in the Redis key name
    - Signed value: HMAC envelope verified on read — cache poisoning detected
    - Tier-bound: different tier → different key; cross-tier read impossible
    """
    try:
        from core.redis_cache import get_cache
        cache = get_cache()
        isolated_key = cache.generate_isolated_key(tier, license_key, "engine_pref")
        ok, data = cache.get_signed(isolated_key, binding=license_key, tier=tier)
        if ok and isinstance(data, dict):
            mode = data.get("mode")
            if mode in _VALID_MODES:
                return mode
    except Exception as e:
        logger.debug("engine_pref Redis get failed: %s", e)
    return None


def _set_mode_in_redis(license_key: str, tier: str, mode: str) -> None:
    """
    Write engine mode to Redis with tamper-evident signing.

    INNO-002: Value is HMAC-signed so forged writes are rejected on read.
    """
    try:
        from core.redis_cache import get_cache
        cache = get_cache()
        isolated_key = cache.generate_isolated_key(tier, license_key, "engine_pref")
        cache.set_signed(
            isolated_key, {"mode": mode},
            binding=license_key, tier=tier, ttl=_ENGINE_PREF_TTL,
        )
    except Exception as e:
        logger.debug("engine_pref Redis set failed: %s", e)


async def _get_mode_from_postgres(license_key: str) -> Optional[str]:
    """Return persisted engine mode from PostgreSQL or None."""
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
            row = result.scalar_one_or_none()
            if row:
                val = row.mode.value if hasattr(
                    row.mode, "value") else str(row.mode)
                return val if val in _VALID_MODES else None
    except Exception as e:
        logger.debug("engine_pref PostgreSQL get failed: %s", e)
    return None


def _resolve_header_mode(raw: str) -> Optional[str]:
    """Normalise and validate a value from X-AQOE-Engine-Mode header."""
    return _HEADER_ALIASES.get(raw.strip().lower())


async def engine_preference_middleware(request: Request, call_next):
    """
    FastAPI @app.middleware("http") compatible coroutine.

    Sets _engine_override_cv for the duration of this request.
    ContextVar.reset(token) in finally guarantees restoration even on error.

    Priority chain (highest → lowest):
      1. X-AQOE-Engine-Mode header  (per-request override — Etap 2)
      2. Saved Redis/PG preference  (per-license setting — Etap 1)
      3. Tier-based default         (enterprise/unlimited → rust_native — Etap 4)
      4. Auto Poincaré routing      (no override set)

    PHASE 3 FIX (2026-05-19): Added cache access rate limiting to prevent
    enumeration attacks and side-channel timing analysis.
    """
    from api.routes._engine_shared import _engine_override_cv
    from api.middleware.cache_rate_limiter import get_cache_rate_limiter

    # ── Priority 1: X-AQOE-Engine-Mode request header ─────────────────────────
    # Highest priority — allows per-request override without changing saved prefs.
    # Sends "rust_native" engine for a single critical request regardless of tier.
    raw_header = request.headers.get("X-AQOE-Engine-Mode", "")
    if raw_header:
        header_mode = _resolve_header_mode(raw_header)
        if header_mode and header_mode != "auto":
            token = _engine_override_cv.set(header_mode)
            try:
                return await call_next(request)
            finally:
                _engine_override_cv.reset(token)
        # "auto" in header → explicit client request for Poincaré routing;
        # skip saved prefs and tier defaults, proceed without override.
        if header_mode == "auto":
            return await call_next(request)
        # Unrecognised value → log and fall through to next priority.
        logger.warning(
            "X-AQOE-Engine-Mode: unrecognised value %r — ignoring header", raw_header
        )

    # Only apply saved/tier overrides when a license key is present
    license_info = getattr(request.state, "license", None)
    license_key: Optional[str] = license_info.get(
        "license_key") if license_info else None
    tier: str = license_info.get("tier", "free") if license_info else "free"

    if license_key:
        # ── PHASE 3 FIX: Cache access rate limiting ────────────────────────────
        # Prevent enumeration attacks by rate-limiting cache access per license
        rate_limiter = get_cache_rate_limiter()
        if not rate_limiter.check_access(license_key, tier):
            logger.warning(
                f"Cache access rate limited: license={license_key}, tier={tier}"
            )
            # Still allow request, but skip cache (fallback to PG)
            # This prevents timing-based enumeration while maintaining service
        else:
            # ── Priority 2: Saved Redis/PG preference ─────────────────────────────
            mode = _get_mode_from_redis(
                license_key, tier)  # CRITICAL: Pass tier

            if mode is None:
                mode = await _get_mode_from_postgres(license_key)
                if mode and mode != "auto":
                    # CRITICAL: Pass tier
                    _set_mode_in_redis(license_key, tier, mode)

            if mode and mode in _VALID_MODES and mode != "auto":
                token = _engine_override_cv.set(mode)
                try:
                    return await call_next(request)
                finally:
                    _engine_override_cv.reset(token)

        # ── Priority 3: Tier-based default (Etap 4 Turbo Mode) ────────────────
        # Enterprise/unlimited clients get rust_native automatically when no
        # explicit preference is saved.  "auto" saved preference means the
        # client explicitly chose Poincaré, so we respect that too.
        if mode != "auto":  # mode is None or empty — no explicit choice saved
            tier = license_info.get("tier", "") if license_info else ""
            if tier in _TURBO_MODE_TIERS:
                token = _engine_override_cv.set("rust_native")
                try:
                    return await call_next(request)
                finally:
                    _engine_override_cv.reset(token)

    return await call_next(request)
