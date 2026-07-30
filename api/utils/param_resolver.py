"""
ParamResolver — 3-tier parameter resolution for industrial modules.

Priority chain (highest → lowest):
  1. User's active/specified profile values (per-scientist customization)
  2. Platform defaults (admin-configured via /module-config/platform-defaults)
  3. Hardcoded schema defaults (from param_schema_registry — always available)

Usage in a module endpoint:
    params = await ParamResolver.resolve(request, module="pharma", endpoint="screen")
    threshold = params.get("pharma.screen.default_binding_threshold_kcal_mol")  # -7.0 fallback
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, Tuple

from fastapi import Request
from sqlalchemy import text

from api.db.param_schema_registry import SCHEMA_BY_KEY, get_module_schema

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────
# Cache
# ─────────────────────────────────────────────────────────────────

_PLATFORM_DEFAULTS_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHE_TTL = 300  # 5 minutes


def _cache_get(module: str) -> Optional[Dict[str, Any]]:
    entry = _PLATFORM_DEFAULTS_CACHE.get(module)
    if entry and time.monotonic() - entry[0] < _CACHE_TTL:
        return entry[1]
    return None


def _cache_set(module: str, data: Dict[str, Any]) -> None:
    _PLATFORM_DEFAULTS_CACHE[module] = (time.monotonic(), data)


def invalidate_platform_defaults_cache(module: Optional[str] = None) -> None:
    """Called by admin endpoints after writing platform defaults."""
    if module:
        _PLATFORM_DEFAULTS_CACHE.pop(module, None)
    else:
        _PLATFORM_DEFAULTS_CACHE.clear()


# ─────────────────────────────────────────────────────────────────
# ResolvedParams
# ─────────────────────────────────────────────────────────────────

class ResolvedParams:
    """
    Dict-like result returned by ParamResolver.resolve().

    Provides .get(key, fallback) convenience and exposes the
    source tier that provided each value for observability.
    """

    def __init__(
        self,
        values: Dict[str, Any],
        sources: Dict[str, str],  # param_key → "user_profile" | "platform" | "schema_default"
    ) -> None:
        self._values = values
        self._sources = sources

    def get(self, key: str, default: Any = None) -> Any:
        return self._values.get(key, default)

    def __getitem__(self, key: str) -> Any:
        return self._values[key]

    def __contains__(self, key: str) -> bool:
        return key in self._values

    def source(self, key: str) -> str:
        return self._sources.get(key, "schema_default")

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._values)

    def to_summary(self) -> Dict[str, Dict]:
        return {
            k: {"value": v, "source": self._sources.get(k, "schema_default")}
            for k, v in self._values.items()
        }


# ─────────────────────────────────────────────────────────────────
# ParamResolver
# ─────────────────────────────────────────────────────────────────

class ParamResolver:
    """
    Resolves parameter values for a given (module, endpoint) context.

    Tier access: params are filtered by the caller's license tier —
    professional params are silently omitted for starter-tier users
    (they receive the schema default instead).
    """

    TIER_ORDER = ["free", "starter", "professional", "enterprise", "unlimited"]

    @classmethod
    async def resolve(
        cls,
        request: Request,
        module: str,
        endpoint: Optional[str] = None,
        profile_id: Optional[int] = None,
    ) -> ResolvedParams:
        """
        Main entry point.  Pass the FastAPI Request from an endpoint handler.

        Args:
            request:    FastAPI Request (provides user_id and license_tier via state)
            module:     Module name, e.g. "pharma"
            endpoint:   Optional endpoint name, e.g. "screen"
            profile_id: Explicit profile id.  If None, loads the user's default profile.
        """
        user_id: Optional[int] = getattr(request.state, "user_id", None)
        tier: str = getattr(request.state, "license_tier", "starter") or "starter"

        return await cls.resolve_for_user(
            user_id=user_id,
            tier=tier,
            module=module,
            endpoint=endpoint,
            profile_id=profile_id,
            db=getattr(request.state, "db", None),
        )

    @classmethod
    async def resolve_for_user(
        cls,
        *,
        user_id: Optional[int],
        tier: str,
        module: str,
        endpoint: Optional[str] = None,
        profile_id: Optional[int] = None,
        db=None,   # AsyncSession — optional; if None, skip DB lookups
    ) -> ResolvedParams:
        """
        Lower-level resolver — usable without a FastAPI Request object.
        """
        tier_idx = cls.TIER_ORDER.index(tier) if tier in cls.TIER_ORDER else 1

        # Build base schema map for this module/endpoint
        schema_entries = get_module_schema(module)
        if endpoint:
            schema_entries = [
                e for e in schema_entries
                if e.get("endpoint") == endpoint or e.get("endpoint") is None
            ]

        values: Dict[str, Any] = {}
        sources: Dict[str, str] = {}

        # Tier 3 — schema defaults (always available, no DB needed)
        for entry in schema_entries:
            param_tier_idx = cls.TIER_ORDER.index(entry["min_tier"]) if entry["min_tier"] in cls.TIER_ORDER else 1
            if param_tier_idx <= tier_idx:
                values[entry["param_key"]] = entry["default_value"]
                sources[entry["param_key"]] = "schema_default"

        if db is None:
            return ResolvedParams(values, sources)

        # Tier 2 — platform defaults (admin-configured)
        platform = _cache_get(module)
        if platform is None:
            platform = await cls._load_platform_defaults(db, module)
            _cache_set(module, platform)

        for key, val in platform.items():
            if key in values:  # only override if key is tier-accessible
                values[key] = val
                sources[key] = "platform"

        # Tier 1 — user profile (highest priority)
        if user_id is not None:
            profile_vals = await cls._load_user_profile(
                db, user_id, module, endpoint, profile_id, tier_idx
            )
            for key, val in profile_vals.items():
                if key in values:
                    values[key] = val
                    sources[key] = "user_profile"

        return ResolvedParams(values, sources)

    # ── DB helpers ────────────────────────────────────────────────

    @staticmethod
    async def _load_platform_defaults(db, module: str) -> Dict[str, Any]:
        try:
            result = await db.execute(
                text("""
                    SELECT d.param_key, d.value
                    FROM module_parameter_defaults d
                    JOIN module_parameter_schemas s ON s.id = d.schema_id
                    WHERE s.module = :module
                """),
                {"module": module},
            )
            rows = result.fetchall()
            return {row[0]: row[1] for row in rows}
        except Exception as exc:
            logger.debug("Could not load platform defaults for %s: %s", module, exc)
            return {}

    @staticmethod
    async def _load_user_profile(
        db,
        user_id: int,
        module: str,
        endpoint: Optional[str],
        profile_id: Optional[int],
        tier_idx: int,
    ) -> Dict[str, Any]:
        try:
            if profile_id is not None:
                # Load specific profile (ownership enforced)
                profile_row = await db.execute(
                    text("""
                        SELECT id FROM module_parameter_profiles
                        WHERE id = :pid AND user_id = :uid AND module = :module
                    """),
                    {"pid": profile_id, "uid": user_id, "module": module},
                )
                row = profile_row.fetchone()
                if not row:
                    return {}
                active_profile_id = row[0]
            else:
                # Load user's default profile for this module
                profile_row = await db.execute(
                    text("""
                        SELECT id FROM module_parameter_profiles
                        WHERE user_id = :uid AND module = :module AND is_default = TRUE
                        LIMIT 1
                    """),
                    {"uid": user_id, "module": module},
                )
                row = profile_row.fetchone()
                if not row:
                    return {}
                active_profile_id = row[0]

            # Load values for this profile
            values_result = await db.execute(
                text("""
                    SELECT v.param_key, v.value
                    FROM module_parameter_values v
                    JOIN module_parameter_schemas s ON s.id = v.schema_id
                    WHERE v.profile_id = :pid
                      AND s.is_fixed = FALSE
                """),
                {"pid": active_profile_id},
            )
            rows = values_result.fetchall()
            return {row[0]: row[1] for row in rows}
        except Exception as exc:
            logger.debug("Could not load user profile for user=%s module=%s: %s", user_id, module, exc)
            return {}
