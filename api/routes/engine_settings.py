"""
Engine Settings API — Per-License Compute Engine Override

Allows clients to override the default Poincaré Disk auto-routing
with a fixed engine choice (rust_native / wasm / wasm_unlimited) or a
speed preset (max_speed / balanced / max_precision). "python" remains a
valid internal value (automatic last-resort fallback when Rust and WASM
are both unavailable, api/routes/_engine_shared.py) but is deliberately
excluded from _TIER_ENGINES/available_modes below — K-318 (2026-09-19,
партнер): "Python — резервне ядро, його не потрібно вказувати ніде" —
it is not something a scientist should deliberately pick.

Auth: Bearer JWT (identifies user) + X-License-Key header (preference target).

Endpoints:
  GET  /engine-settings           — current preference for this license
  PUT  /engine-settings           — update preference
  GET  /engine-settings/available — engines/presets available for this tier
  POST /engine-settings/reset     — reset to auto (Poincaré routing)
"""

import hashlib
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

# Tier → available engine modes. "python" intentionally absent from every
# tier (see module docstring) -- it stays a valid _VALID_MODES/header
# value for the automatic fallback path, just never user-selectable.
# "wasm_unlimited" (WASM Unlimited Sovereign, N>5B, BigDecimal-grade
# Mantissa Horizon exactness -- verified live in benchmark_wasm_heavy.py,
# K-318) is gated the same as docs/ARCHITECTURE.md's Three-Engine table:
# Enterprise/Unlimited tier only.
_TIER_ENGINES: dict[str, list[str]] = {
    "free":         ["auto", "rust_native"],
    "starter":      ["auto", "rust_native"],
    "professional": ["auto", "rust_native", "wasm"],
    "enterprise":   ["auto", "rust_native", "wasm", "wasm_unlimited"],
    "unlimited":    ["auto", "rust_native", "wasm", "wasm_unlimited"],
    # K-326 (19.09.2026, партнер): "contract" (K-306's admin-provisioned
    # tier, "надає повний доступ до усіх інструментів... без лімітні")
    # was missing from this dict entirely -- every real lookup below falls
    # back to _TIER_ENGINES["starter"] (2 modes: auto/rust_native only)
    # when the tier key isn't found, so a real contract account saw NO
    # WASM/WASM Unlimited choice in Settings despite max_qubits already
    # being the unlimited tier's own default (K-306's create_contract()).
    # Matches enterprise/unlimited's full list -- a contract grants at
    # least that much by design.
    "contract":     ["auto", "rust_native", "wasm", "wasm_unlimited"],
}


# ── Pydantic models ───────────────────────────────────────────────────────────

class EngineSettingsUpdate(BaseModel):
    mode: Optional[str] = None    # "auto"|"rust_native"|"wasm"|"python"
    preset: Optional[str] = None  # "max_speed"|"balanced"|"max_precision"

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v):
        if v is not None and v not in _VALID_MODES:
            raise ValueError(f"mode має бути одним з: {sorted(_VALID_MODES)}")
        return v

    @field_validator("preset")
    @classmethod
    def validate_preset(cls, v):
        if v is not None and v not in _VALID_PRESETS:
            raise ValueError(
                f"preset має бути одним з: {sorted(_VALID_PRESETS)}")
        return v


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _require_jwt(request: Request):
    """Raise 401 if no valid JWT."""
    try:
        from api.middleware.jwt_auth import get_current_user_from_request
        return await get_current_user_from_request(request)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))


def _pseudo_license_key(user_id: str) -> str:
    """Stable per-account fallback identity for the engine_preferences.license_key
    column (String(64), unique) when the caller has no real X-License-Key.

    2026-08-29: found live -- GET/PUT/POST /engine-settings* all hard-required
    X-License-Key, while /engine-settings/available did not. Real registered
    accounts (auth.py::register -- user_id = email) are never issued a license
    key at all (only Stripe checkout provisions one; live DB check: 2 license
    rows total, both seed test keys) -- medicine is deliberately free (no
    paywall), so the Compute Engine tab in Settings 400'd for every real
    medicine user on page load. Hash instead of raw "user:<email>" because
    email can exceed the 64-char column; sha256 prefix is stable and collision-
    safe enough for a preference key (not a security boundary).
    """
    digest = hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:24]
    return f"u_{digest}"


async def _resolve_tier(request: Request) -> str:
    """Resolve the caller's REAL license tier, independent of
    `request.state.license`.

    2026-09-19 (K-316): `/api/v1/engine-settings` is deliberately listed
    in `license_checker.py::_is_quantum_endpoint()`'s `public_paths`
    ("engine preference — JWT-gated, not license-gated") so a missing
    X-License-Key never 401s here — but that also means the middleware
    NEVER populates `request.state.license` for this route, even when
    the caller DOES send a real, valid X-License-Key. Every account,
    regardless of real tier, silently fell back to the "starter" default
    below — confirmed live: a real UNLIMITED-tier key
    (`UNLIMITED-TEST-KEY-DEV`) still returned `"tier": "starter"`, hiding
    WASM Log-Scalar in the Settings → Compute Engine → MANUAL OVERRIDE
    list (only AUTO/RUST NATIVE/PYTHON FALLBACK shown) and rejecting a
    PUT to `mode=wasm` with a bogus 403 "requires Professional tier".

    Resolves the tier directly from the PostgreSQL License row when a
    real X-License-Key header is present (same pattern as
    `api/routes/license.py::_get_license_pg`/`_tier_str`), falling back
    to `request.state.license` (TEST_MODE / dev-mode-safe-path bypass —
    those DO set it) and finally "starter" only when neither has
    anything real to offer.
    """
    real_key = request.headers.get("X-License-Key", "").strip()
    if real_key:
        try:
            from api.db.database import AsyncSessionLocal
            from api.db.models import License
            from sqlalchemy import select
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(License).where(License.license_key == real_key)
                )
                row = result.scalar_one_or_none()
            if row is not None:
                if row.plan_type is None:
                    return "free"
                return row.plan_type.value if hasattr(row.plan_type, "value") else str(row.plan_type).lower()
        except Exception as e:
            logger.warning("engine_settings tier resolution DB lookup failed: %s", e)

    license_info = getattr(request.state, "license", {}) or {}
    return license_info.get("tier", "starter")


async def _resolve_identity(request: Request) -> tuple[str, dict]:
    """JWT-authenticated user -> (engine_preferences key, decoded token).

    Prefers a real X-License-Key when the caller supplies one (paid/API
    integrators keep their existing per-license preference); otherwise falls
    back to a per-account pseudo key so every logged-in user -- license or
    not -- gets a working preference, not a 400.
    """
    user = await _require_jwt(request)
    key = request.headers.get("X-License-Key", "").strip()
    if not key:
        user_id = user.get("sub") or user.get("user_id") or ""
        if not user_id:
            raise HTTPException(status_code=401, detail="Не вдалося визначити обліковий запис")
        key = _pseudo_license_key(user_id)
    return key, user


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
    """Return current engine preference for the authenticated account
    (or license key, if the caller supplies one)."""
    license_key, _user = await _resolve_identity(request)

    # 2026-08-29: found live -- this call was missing the required `tier` arg
    # (_get_mode_from_redis is (license_key, tier), INNO-002's tier-isolated
    # HMAC key scheme) and 500'd unconditionally, for every caller, license
    # key or not. No prior test exercised the real function here -- every
    # existing endpoint test mocks it out. Confirmed live against the real
    # Docker container before this fix (TypeError: missing 1 required
    # positional argument: 'tier').
    tier = await _resolve_tier(request)
    mode = _get_mode_from_redis(license_key, tier)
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
    license_key, _user = await _resolve_identity(request)

    if body.mode is None and body.preset is None:
        raise HTTPException(
            status_code=422,
            detail="Вкажіть хоча б одне з: mode, preset",
        )

    if body.mode is not None:
        resolved_mode = body.mode
        preset_label = body.preset
    else:
        resolved_mode = _PRESET_TO_MODE[body.preset]  # type: ignore[index]
        preset_label = body.preset

    # Check tier access for wasm
    tier = await _resolve_tier(request)
    allowed = _TIER_ENGINES.get(tier, _TIER_ENGINES["starter"])
    if resolved_mode not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Двигун '{resolved_mode}' потребує тарифу Professional або вищого",
        )

    try:
        await _pg_upsert(license_key, resolved_mode, preset_label)
    except Exception as e:
        logger.error("update_engine_settings DB write failed: %s", e)
        raise HTTPException(
            status_code=500, detail="Не вдалося зберегти налаштування рушія")

    # Same missing-arg bug as get_engine_settings above -- _set_mode_in_redis
    # is (license_key, tier, mode); `tier` is already resolved above.
    _set_mode_in_redis(license_key, tier, resolved_mode)

    return {
        "license_key":    license_key[:8] + "...",
        "mode":           resolved_mode,
        "preset":         preset_label,
        "effective_mode": resolved_mode,
        "ttl_seconds":    _ENGINE_PREF_TTL,
        "message":        f"Режим рушія встановлено на '{resolved_mode}'",
    }


@router.get("/engine-settings/available")
async def get_available_engines(request: Request):
    """Return engines and presets available for this license tier."""
    await _require_jwt(request)
    tier = await _resolve_tier(request)
    available_modes = _TIER_ENGINES.get(tier, _TIER_ENGINES["starter"])

    # K-317/K-318 (2026-09-19, партнер): throughput figures are LIVE
    # measured numbers from this repo's own benchmark scripts, re-run the
    # same day -- not a recalled "150-200M" estimate. Rust Native and WASM
    # Log-Scalar (typical N=1000 workload): benchmark_native_vs_wasm.py.
    # WASM Unlimited Sovereign (N=5-10 billion, the regime it actually
    # exists for): benchmark_wasm_heavy.py Part 4, which also verifies
    # precision against an independent 100-digit Decimal reference
    # (core/log_scalar_regime.py::compute_p_success_high_precision) --
    # not just self-reproducibility. "python" deliberately excluded here
    # (see module docstring) -- it is never user-selectable.
    return {
        "tier": tier,
        "available_modes": available_modes,
        "engines": {
            "auto": {
                "label": "Auto (Poincaré Disk)",
                "description": "Маршрутизує за N через метрику диска Пуанкаре R(N): N≤1023 → Rust Native, N>1023 → WASM Log-Scalar, без регресії на межі.",
                "throughput": "до 1.35 млрд оп/сек",
                "available": True,
            },
            "rust_native": {
                "label": "Rust Native",
                "description": "Примусово Rust-обчислення. 1.23 млрд оп/сек в середньому (пік 1.35 млрд, виміряно). Обмежено N=1023. Максимальна швидкість для інтерактивної роботи в реальному часі.",
                "throughput": "1.23 млрд оп/сек в середньому (пік 1.35 млрд)",
                "available": "rust_native" in available_modes,
            },
            "wasm": {
                "label": "WASM Log-Scalar",
                "description": "Примусово WASM-рушій — НЕ використовує маршрутизацію через диск Пуанкаре, завжди виконує log-scalar пайплайн log₂(P_fail) (0% похибки проти 100-значного Decimal-еталону). Обробляє N > 1023 до 5 мільярдів кубітів. Обирайте напряму, коли гарантована точність важливіша за швидкість.",
                "throughput": "121 млн оп/сек в середньому (пік 134 млн, виміряно)",
                "available": "wasm" in available_modes,
            },
            "wasm_unlimited": {
                "label": "WASM Unlimited (BigDecimal)",
                "description": "Примусово WASM Unlimited Sovereign — для N понад 5 мільярдів кубітів, за межею навіть власного ліміту WASM Log-Scalar. Режим Mantissa Horizon: ймовірність математично рівно 1.0 (не приблизно), незалежно перевірено проти 100-значного Decimal-еталону для N аж до 1 трильйона (benchmark_wasm_heavy.py). Тариф Enterprise/Unlimited — для справді масштабних наукових задач, не для щоденного скринінгу.",
                "throughput": "~98-125 млн оп/сек (виміряно, N=5-10 млрд)",
                "available": "wasm_unlimited" in available_modes,
            },
        },
        "presets": [
            {
                "name": "max_speed",
                "resolves_to": "rust_native",
                "label": "Max Speed",
                "description": "Примусово Rust Native (1.23 млрд оп/сек в середньому, пік 1.35 млрд). Найкраще для інтерактивної роботи в реальному часі, N≤1023.",
                "available": "rust_native" in available_modes,
            },
            {
                "name": "balanced",
                "resolves_to": "auto",
                "label": "Balanced",
                "description": "Автомаршрутизація через диск Пуанкаре (за замовчуванням): Rust Native для N≤1023, WASM Log-Scalar понад цим. Оптимально для більшості задач.",
                "available": True,
            },
            {
                "name": "max_precision",
                "resolves_to": "wasm",
                "label": "Max Precision",
                "description": "Примусово WASM Log-Scalar напряму (в обхід маршрутизації через диск Пуанкаре). Гарантована точність, без втрати значущих розрядів — найкраще, коли коректність важливіша за швидкість.",
                "available": "wasm" in available_modes,
            },
        ],
    }


@router.post("/engine-settings/reset")
async def reset_engine_settings(request: Request):
    """Reset engine preference to auto (Poincaré Disk routing)."""
    license_key, _user = await _resolve_identity(request)

    # 2026-08-29: the prior "CRITICAL FIX (2026-05-19)" comment claimed this
    # read tier from the JWT, but JWT payloads never carry a "tier" claim
    # (verified: no `"tier"` claim is ever set in jwt_auth.py) -- so this
    # always silently defaulted to "free", while get/update resolve tier from
    # request.state.license defaulting to "starter". Mismatched tier ->
    # mismatched HMAC-isolated Redis key (INNO-002) -> reset evicted the
    # WRONG key, so a reset call never actually cleared the cached mode
    # (confirmed live: GET after PUT+RESET still returned the pre-reset
    # mode). Aligned to the same resolution PUT/GET already use.
    tier = await _resolve_tier(request)

    await _pg_delete(license_key)
    _evict_redis(license_key, tier=tier)  # CRITICAL: Pass tier

    return {
        "license_key": license_key[:8] + "...",
        "mode":        "auto",
        "message":     "Налаштування двигуна скинуто на auto (маршрутизація Poincaré Disk)",
    }
