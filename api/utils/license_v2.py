"""
RealityForge License v2.0 — Unified 3-Layer Model (INT-04) + Marketplace (Phase 3)
====================================================================================

Extends the existing tier/max_qubits license with two new resource layers:
  Layer 1 — COMPUTE (A.B.S.O.L.U.T.E.):  max_qubits, calls_per_day, search_credits,
                                          requests_per_minute, allowed_tools
  Layer 2 — VERIFY  (holomisha):           verify_credits, max_n_elements, coalition_tier
  Layer 2.5 — CERTIFICATE:                cert_credits (EU AI Act certificates)
  Layer 3 — HARDWARE (Universal Programmer): chip_slots, tier_allowed, sovereign_mode

CANONICAL SOURCE OF TRUTH (K-244/K-245, 06.09.2026): this module's
_TIER_DEFAULTS_V2 is the single place tier limits are defined.
api/middleware/rate_limiter.py, api/routes/subscriptions.py
(PLANS/_PLAN_MAX_QUBITS), api/routes/_engine_shared.py
(build_license_tiers/DOMAIN_LICENSE_LIMITS/LICENSE_LIMITS), and
api/routes/marketplace.py all read from here instead of keeping their
own copies -- a live audit (K-244) found 5 independently-hardcoded
copies of the same numbers, disagreeing by up to 1000x (e.g. the
public /billing page showed a 1,000,000,000-qubit enterprise ceiling
while the license actually issued was capped at 1,000,000).

CONTRACT TIER (K-245): "contract" is a real tier value but every
limit defaults to None ("not configured"). It is never self-service
(excluded from SubscribeRequest.validate_plan and PUBLIC_PLANS) --
created and filled in only via POST/PATCH /admin/contracts by an
admin, per a signed contract. LicenseV2.is_configured is False for
any account missing a required field; _engine_shared.py's domain
license check blocks all tool access until an admin fills it in.

BACKWARD COMPAT:
  `request.state.license` already contains {tier, max_qubits, source, valid}.
  LicenseV2.from_state(request.state.license) adds Layer 2+3 with tier defaults.
  Existing code that only reads `tier`/`max_qubits` is unaffected.

VERIFY CREDIT LIFECYCLE (Redis atomic fast path):
  1. `check_and_consume_verify_credit(license_key)` → bool
  2. Redis key `vc:{license_key_hash}`: integer counter
  3. DECRBY → if result < 0: INCR back, raise 429
  4. Background async: DB `verify_credits` field updated (INT-09 CI script)
  5. -1 means unlimited → skip Redis entirely

CHIP SLOT LIFECYCLE (identical pattern):
  Redis key `cs:{license_key_hash}`: integer counter
"""
from __future__ import annotations

import hashlib
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ── Tier defaults ─────────────────────────────────────────────────────────────
# -1 = unlimited; 0 = feature disabled

#: Named tool categories a license's `allowed_tools` list can grant.
#: api/routes/_engine_shared.py::check_tool_allowed() gates every pharma
#: domain call against this set; the value is the tool name threaded
#: through from each route's own _check_domain_license*(..., tool=...) call.
ALL_TOOLS: List[str] = ["screening", "admet", "chemistry", "genomics", "compliance"]

_TIER_DEFAULTS_V2: Dict[str, Dict[str, Any]] = {
    "starter": {
        # Layer 1 — COMPUTE
        "max_qubits":     20_000,
        "calls_per_day":  10_000,
        "requests_per_minute": 60,
        "search_credits": 50,             # 50 O(1) NAS searches/month
        "allowed_tools":  list(ALL_TOOLS),
        # Layer 2 — VERIFY
        "verify_credits": 100,            # 100 holomisha O(√N) verifications
        "max_n_elements": 1_000_000,
        "coalition_tier": "none",
        # Layer 2.5 — CERTIFICATE
        "cert_credits":   1,              # 1 EU AI Act certificate/month
        # Layer 3 — HARDWARE
        "chip_slots":     0,
        "tier_allowed":   [],
        "sovereign_mode": False,
    },
    "professional": {
        "max_qubits":     200_000,
        "calls_per_day":  100_000,
        "requests_per_minute": 100,
        "search_credits": 1_000,
        "allowed_tools":  list(ALL_TOOLS),
        "verify_credits": 1_000,
        "max_n_elements": 100_000_000,
        "coalition_tier": "basic",
        "cert_credits":   10,
        "chip_slots":     5,
        "tier_allowed":   ["A"],
        "sovereign_mode": False,
    },
    "enterprise": {
        "max_qubits":     1_000_000,
        "calls_per_day":  1_000_000,
        "requests_per_minute": 500,
        "search_credits": 10_000,
        "allowed_tools":  list(ALL_TOOLS),
        "verify_credits": 10_000,
        "max_n_elements": 1_000_000_000,
        "coalition_tier": "specnaz",
        "cert_credits":   100,
        "chip_slots":     50,
        "tier_allowed":   ["A", "B"],
        "sovereign_mode": False,
    },
    "unlimited": {
        "max_qubits":     1_000_000_000_000_000_000,
        "calls_per_day":  -1,
        "requests_per_minute": 10_000,
        "search_credits": -1,             # unlimited
        "allowed_tools":  list(ALL_TOOLS),
        "verify_credits": -1,
        "max_n_elements": -1,
        "coalition_tier": "specnaz",
        "cert_credits":   -1,
        "chip_slots":     -1,
        "tier_allowed":   ["A", "B", "C"],
        "sovereign_mode": True,
    },
    # K-245 (06.09.2026): admin-only tier for pharma companies, clinics,
    # commercial enterprises, government bodies, universities, and other
    # organizations needing custom terms -- never self-service (excluded
    # from SubscribeRequest.validate_plan / PUBLIC_PLANS). This all-None
    # dict is the FALLBACK template LicenseV2.from_state() uses for any
    # field a contract row genuinely leaves None -- it does NOT describe
    # what POST /admin/contracts writes at creation time any more (K-306,
    # 19.09.2026): a fresh contract is now seeded from this same dict's
    # "unlimited" sibling (full access immediately), and an admin narrows
    # individual fields back down via PATCH if the signed agreement is
    # more restrictive -- see api/routes/admin_contracts.py for the real
    # creation-time values and LicenseV2.is_configured for the safety net
    # that still blocks access if a field is ever reset to None by hand.
    "contract": {
        "max_qubits":     None,
        "calls_per_day":  None,
        "requests_per_minute": None,
        "search_credits": None,
        "allowed_tools":  None,
        "verify_credits": None,
        "max_n_elements": None,
        "coalition_tier": None,
        "cert_credits":   None,
        "chip_slots":     None,
        "tier_allowed":   None,
        "sovereign_mode": None,
    },
}

_DEFAULT_TIER = "starter"

#: Fields that MUST be non-None for a license to be usable. Deliberately
#: excludes tier_allowed/sovereign_mode/coalition_tier (Layer 3 hardware
#: fields not relevant to this site's tools) and coalition_tier (holomisha-
#: specific) -- an unconfigured contract is "blocked" based on the fields
#: that actually gate the medicine-portal tools in this pass.
_REQUIRED_CONFIGURED_FIELDS: Tuple[str, ...] = (
    "max_qubits", "calls_per_day", "requests_per_minute", "allowed_tools",
)


# ── LicenseV2 dataclass ───────────────────────────────────────────────────────

@dataclass
class LicenseV2:
    """
    Unified 3-layer license object.
    Built from request.state.license + DB-sourced v2 fields.
    """
    # Source metadata
    tier: str
    source: str
    valid: bool

    # Layer 1 — COMPUTE
    # Optional (K-245): a "contract" tier license can have any of these
    # unset (None) until an admin fills it in -- see is_configured below.
    max_qubits:    Optional[int] = 20_000
    calls_per_day: Optional[int] = 10_000
    requests_per_minute: Optional[int] = 60
    search_credits: Optional[int] = 50          # O(1) NAS search credits
    allowed_tools: Optional[List[str]] = None   # None = not configured (contract)

    # Layer 2 — VERIFY
    verify_credits: Optional[int] = 100         # O(√N) holomisha verifications
    max_n_elements: Optional[int] = 1_000_000
    coalition_tier: Optional[str] = "none"

    # Layer 2.5 — CERTIFICATE
    cert_credits: Optional[int] = 1             # EU AI Act compliance certificates

    # Layer 3 — HARDWARE
    chip_slots:     Optional[int] = 0
    tier_allowed:   Optional[List[str]] = field(default_factory=list)
    sovereign_mode: Optional[bool] = False

    @property
    def is_configured(self) -> bool:
        """False for a 'contract' license an admin hasn't filled in yet.

        Always True for the 4 standard tiers (their defaults never leave
        a required field None). Checked by _engine_shared.py before any
        tool/qubit/rate check -- an unconfigured contract account is
        blocked outright, not silently given some fallback tier."""
        return all(
            getattr(self, f) is not None for f in _REQUIRED_CONFIGURED_FIELDS
        )

    @classmethod
    def from_state(cls, license_info: Dict[str, Any]) -> "LicenseV2":
        """
        Build LicenseV2 from request.state.license dict.
        Uses tier defaults for any missing OR NULL v2 fields.
        """
        tier = license_info.get("tier", _DEFAULT_TIER)
        defaults = _TIER_DEFAULTS_V2.get(tier, _TIER_DEFAULTS_V2[_DEFAULT_TIER])

        def _field(key: str) -> Any:
            # 2026-08-22 fix: plain dict.get(key, default) only falls back
            # to `default` when `key` is ABSENT -- it returns None as-is
            # when the key is present with a NULL value, which is exactly
            # what every one of these columns does in practice (the
            # `licenses` table has no NOT NULL/DEFAULT on verify_credits/
            # max_n_elements/coalition_tier/chip_slots -- confirmed live:
            # UNLIMITED-TEST-KEY-DEV's row has all four NULL). That crashed
            # check_and_consume_verify_credit()'s `license.verify_credits -
            # 1` with "unsupported operand type(s) for -: 'NoneType' and
            # 'int'" on every real call to a synergy endpoint once the
            # license_checker fix above stopped short-circuiting first.
            v = license_info.get(key)
            return v if v is not None else defaults[key]

        return cls(
            tier          = tier,
            source        = license_info.get("source", "unknown"),
            valid         = license_info.get("valid", False),
            # Layer 1
            max_qubits     = _field("max_qubits"),
            calls_per_day  = _field("calls_per_day"),
            requests_per_minute = _field("requests_per_minute"),
            search_credits = _field("search_credits"),
            allowed_tools  = _field("allowed_tools"),
            # Layer 2
            verify_credits = _field("verify_credits"),
            max_n_elements = _field("max_n_elements"),
            coalition_tier = _field("coalition_tier"),
            # Layer 2.5
            cert_credits   = _field("cert_credits"),
            # Layer 3
            chip_slots     = _field("chip_slots"),
            tier_allowed   = _field("tier_allowed"),
            sovereign_mode = _field("sovereign_mode"),
        )

    def is_unlimited(self, resource: str) -> bool:
        """Check if a resource layer is unlimited (-1)."""
        return getattr(self, resource, 0) == -1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tier":            self.tier,
            "source":          self.source,
            "valid":           self.valid,
            "max_qubits":      self.max_qubits,
            "calls_per_day":   self.calls_per_day,
            "requests_per_minute": self.requests_per_minute,
            "search_credits":  self.search_credits,
            "allowed_tools":   self.allowed_tools,
            "is_configured":   self.is_configured,
            "verify_credits":  self.verify_credits,
            "max_n_elements":  self.max_n_elements,
            "coalition_tier":  self.coalition_tier,
            "cert_credits":    self.cert_credits,
            "chip_slots":      self.chip_slots,
            "tier_allowed":    self.tier_allowed,
            "sovereign_mode":  self.sovereign_mode,
        }


# ── Redis credit key helpers ──────────────────────────────────────────────────

_REDIS_VC_PREFIX = "vc:"    # verify credits
_REDIS_SC_PREFIX = "sc:"    # search credits
_REDIS_CC_PREFIX = "cc:"    # cert credits
_REDIS_CS_PREFIX = "cs:"    # chip slots
_REDIS_DC_PREFIX = "dc:"    # daily calls (K-245)
_REDIS_TTL_SECS  = 3600     # 1 hour cache; background sync handles persistence
_REDIS_DC_TTL_SECS = 172_800  # 2 days -- outlives the UTC day the key is keyed to


# ── Tool access gating (K-245) ────────────────────────────────────────────────

#: Maps each named tool category to the REST path prefixes it covers.
#: api/routes/_engine_shared.py's route handlers pass the matching key as
#: `tool=` to _check_domain_license()/_check_domain_license_or_credit();
#: this table exists mainly as living documentation of that mapping (the
#: call sites hardcode their own tool name, since each route already knows
#: which tool it is -- this dict is what a human/admin reads to know what
#: "screening" etc. actually covers).
TOOL_REGISTRY: Dict[str, List[str]] = {
    "screening":  ["/pharma/screen", "/pharma/screen-smiles",
                   "/pharma/library/screen", "/pharma/discovery/screen"],
    "admet":      ["/pharma/admet"],
    "chemistry":  ["/pharma/vqe", "/pharma/fold", "/pharma/ab-initio-vqe",
                   "/pharma-chem/"],
    "genomics":   ["/genomics/"],
    "compliance": ["/compliance/"],
}


class ToolNotAllowedError(Exception):
    """Raised by check_tool_allowed() when a tier's allowed_tools does not
    include the requested tool. Callers convert this to HTTP 403."""

    def __init__(self, tool: str, tier: str):
        self.tool = tool
        self.tier = tier
        super().__init__(
            f"Інструмент '{tool}' не входить у ваш тарифний пакет ({tier})."
        )


def check_tool_allowed(license: "LicenseV2", tool: str) -> None:
    """Raise ToolNotAllowedError unless `tool` is in license.allowed_tools.

    A None allowed_tools (unconfigured contract) never allows anything --
    callers should check license.is_configured first for a clearer error,
    but this fails safe (deny) either way."""
    allowed = license.allowed_tools
    if not allowed or tool not in allowed:
        raise ToolNotAllowedError(tool, license.tier)


def _redis_key(prefix: str, license_key: str) -> str:
    """Hash license key for Redis key (avoid storing raw key)."""
    h = hashlib.sha256(license_key.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}{h}"


def _get_redis():
    """Get Redis client via the project's cache manager."""
    try:
        from core.redis_cache import get_cache
        return get_cache()
    except Exception:
        return None


# ── Verify-credit operations ──────────────────────────────────────────────────

async def check_and_consume_verify_credit(
    license_key: str,
    license: LicenseV2,
) -> Tuple[bool, int]:
    """
    Atomically check and consume one verify_credit.

    Returns (allowed: bool, remaining: int).
      allowed=True  → credit consumed, proceed with holomisha call
      allowed=False → credits exhausted, return HTTP 429
      remaining=-1  → unlimited tier
    """
    if license.verify_credits == -1:
        return True, -1  # unlimited — no decrement needed

    if license.verify_credits == 0:
        return False, 0

    redis = _get_redis()
    rkey  = _redis_key(_REDIS_VC_PREFIX, license_key)

    if redis is not None:
        try:
            # Initialize Redis counter if not set
            existing = await redis.get(rkey) if hasattr(redis.get, '__await__') else redis.get(rkey)
            if existing is None:
                # Load from license object (already has DB value)
                init_val = max(0, license.verify_credits)
                if hasattr(redis.set_counter, '__await__'):
                    await redis.set_counter(rkey, init_val, ttl=_REDIS_TTL_SECS)
                else:
                    redis.set_counter(rkey, init_val, ttl=_REDIS_TTL_SECS)

            # Atomic DECRBY
            if hasattr(redis.decrby, '__await__'):
                remaining = int(await redis.decrby(rkey, 1))
            else:
                remaining = int(redis.decrby(rkey, 1))

            if remaining < 0:
                # Restore: we went below 0
                if hasattr(redis.incrby, '__await__'):
                    await redis.incrby(rkey, 1)
                else:
                    redis.incrby(rkey, 1)
                logger.warning(
                    "verify_credits_exhausted: license_key=%s... remaining=0",
                    license_key[:8],
                )
                return False, 0

            return True, remaining

        except Exception as exc:
            logger.warning(
                "verify_credit_redis_error (%s) — allowing (fail-open for dev)", exc
            )
            # Fail-open: allow the call but log the error
            return True, license.verify_credits - 1

    # No Redis: in-memory fallback (single-process, not atomic)
    logger.debug("verify_credit_no_redis: allowing without atomic decrement")
    return True, max(0, license.verify_credits - 1)


async def check_and_consume_chip_slot(
    license_key: str,
    license: LicenseV2,
    chip_tier: str = "A",
) -> Tuple[bool, int, str]:
    """
    Atomically check and consume one chip slot for UP CLI flash.

    Returns (allowed: bool, remaining: int, reason: str).
    """
    if license.chip_slots == -1:
        return True, -1, "unlimited"

    if license.chip_slots == 0:
        return False, 0, "no_chip_slots_in_license"

    if chip_tier not in license.tier_allowed and license.tier_allowed:
        return False, license.chip_slots, f"chip_tier_{chip_tier}_not_allowed"

    redis = _get_redis()
    rkey  = _redis_key(_REDIS_CS_PREFIX, license_key)

    if redis is not None:
        try:
            existing = await redis.get(rkey) if hasattr(redis.get, '__await__') else redis.get(rkey)
            if existing is None:
                init_val = max(0, license.chip_slots)
                if hasattr(redis.set_counter, '__await__'):
                    await redis.set_counter(rkey, init_val, ttl=_REDIS_TTL_SECS)
                else:
                    redis.set_counter(rkey, init_val, ttl=_REDIS_TTL_SECS)

            if hasattr(redis.decrby, '__await__'):
                remaining = int(await redis.decrby(rkey, 1))
            else:
                remaining = int(redis.decrby(rkey, 1))

            if remaining < 0:
                if hasattr(redis.incrby, '__await__'):
                    await redis.incrby(rkey, 1)
                else:
                    redis.incrby(rkey, 1)
                return False, 0, "chip_slots_exhausted"

            return True, remaining, "ok"

        except Exception as exc:
            logger.warning("chip_slot_redis_error (%s) — fail-open", exc)
            return True, max(0, license.chip_slots - 1), "redis_error_fail_open"

    return True, max(0, license.chip_slots - 1), "no_redis_fail_open"


async def check_and_consume_daily_call(
    license_key: str,
    license: "LicenseV2",
) -> Tuple[bool, int]:
    """
    Atomically check and consume one call against calls_per_day (K-245).

    Same Redis atomic DECRBY pattern as check_and_consume_verify_credit,
    except the key embeds today's UTC date (dc:{hash}:{YYYY-MM-DD}) so the
    quota resets naturally at UTC midnight with no separate cron/reset job
    -- a fresh key with no prior DECRBY simply starts from calls_per_day
    again the first time it's touched on a new day.

    Returns (allowed: bool, remaining: int). remaining=-1 means unlimited.
    """
    if license.calls_per_day is None:
        return False, 0  # unconfigured contract -- fail closed
    if license.calls_per_day == -1:
        return True, -1
    if license.calls_per_day == 0:
        return False, 0

    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    base_key = _redis_key(_REDIS_DC_PREFIX, license_key)
    rkey = f"{base_key}:{today}"

    redis = _get_redis()
    if redis is not None:
        try:
            existing = redis.get(rkey)
            if existing is None:
                redis.set_counter(rkey, max(0, license.calls_per_day), ttl=_REDIS_DC_TTL_SECS)
            remaining = int(redis.decrby(rkey, 1))
            if remaining < 0:
                redis.incrby(rkey, 1)
                logger.warning(
                    "daily_calls_exhausted: license_key=%s... date=%s",
                    license_key[:8], today,
                )
                return False, 0
            return True, remaining
        except Exception as exc:
            logger.warning(
                "daily_call_redis_error (%s) — allowing (fail-open for dev)", exc
            )
            return True, max(0, license.calls_per_day - 1)

    logger.debug("daily_call_no_redis: allowing without atomic decrement")
    return True, max(0, license.calls_per_day - 1)


# ── Quota query (for GET /license/verify-quota) ───────────────────────────────

async def get_verify_quota(
    license_key: str,
    license: LicenseV2,
) -> Dict[str, Any]:
    """
    Return current verify_credits status for the license.
    Reads from Redis if available, falls back to LicenseV2 object.
    """
    if license.verify_credits == -1:
        return {
            "verify_credits_remaining": -1,
            "verify_credits_total":     -1,
            "unlimited":                True,
            "coalition_tier":           license.coalition_tier,
            "source":                   "license_unlimited",
        }

    redis = _get_redis()
    rkey  = _redis_key(_REDIS_VC_PREFIX, license_key)
    remaining = license.verify_credits  # fallback

    if redis is not None:
        try:
            val = await redis.get(rkey) if hasattr(redis.get, '__await__') else redis.get(rkey)
            if val is not None:
                remaining = max(0, int(val))
        except Exception:
            pass

    return {
        "verify_credits_remaining": remaining,
        "verify_credits_total":     license.verify_credits,
        "unlimited":                False,
        "coalition_tier":           license.coalition_tier,
        "source":                   "redis" if redis else "license_object",
    }


# ── Search credit operations (Phase 3 Marketplace) ───────────────────────────

async def check_and_consume_search_credit(
    license_key: str,
    license: LicenseV2,
) -> Tuple[bool, int]:
    """
    Atomically check and consume one search_credit (O(1) NAS search).
    Same pattern as verify_credits — Redis atomic DECRBY with fallback.
    Returns (allowed: bool, remaining: int).
    """
    if license.search_credits == -1:
        return True, -1
    if license.search_credits == 0:
        return False, 0

    redis = _get_redis()
    rkey  = _redis_key(_REDIS_SC_PREFIX, license_key)

    if redis is not None:
        try:
            existing = redis.get(rkey)
            if existing is None:
                redis.set_counter(rkey, max(0, license.search_credits), ttl=_REDIS_TTL_SECS)
            remaining = int(redis.decrby(rkey, 1))
            if remaining < 0:
                redis.incrby(rkey, 1)
                return False, 0
            return True, remaining
        except Exception:
            pass

    # In-memory fallback: optimistic allow
    return True, max(0, license.search_credits - 1)


async def check_and_consume_cert_credit(
    license_key: str,
    license: LicenseV2,
) -> Tuple[bool, int]:
    """
    Atomically check and consume one cert_credit (EU AI Act certificate).
    Returns (allowed: bool, remaining: int).
    """
    if license.cert_credits == -1:
        return True, -1
    if license.cert_credits == 0:
        return False, 0

    redis = _get_redis()
    rkey  = _redis_key(_REDIS_CC_PREFIX, license_key)

    if redis is not None:
        try:
            existing = redis.get(rkey)
            if existing is None:
                redis.set_counter(rkey, max(0, license.cert_credits), ttl=_REDIS_TTL_SECS)
            remaining = int(redis.decrby(rkey, 1))
            if remaining < 0:
                redis.incrby(rkey, 1)
                return False, 0
            return True, remaining
        except Exception:
            pass

    return True, max(0, license.cert_credits - 1)


async def get_marketplace_balance(
    license_key: str,
    license: LicenseV2,
) -> Dict[str, Any]:
    """Full balance snapshot for marketplace UI — all three credit types."""
    redis = _get_redis()

    def _read(prefix: str, total: int) -> Dict[str, Any]:
        if total == -1:
            return {"remaining": -1, "total": -1, "unlimited": True}
        remaining = total
        if redis is not None:
            try:
                val = redis.get(_redis_key(prefix, license_key))
                if val is not None:
                    remaining = max(0, int(val))
            except Exception:
                pass
        return {"remaining": remaining, "total": total, "unlimited": False}

    return {
        "tier": license.tier,
        "search":  _read(_REDIS_SC_PREFIX, license.search_credits),
        "verify":  _read(_REDIS_VC_PREFIX, license.verify_credits),
        "cert":    _read(_REDIS_CC_PREFIX, license.cert_credits),
        "chips":   {"remaining": license.chip_slots, "total": license.chip_slots,
                    "unlimited": license.chip_slots == -1},
    }
