"""
RealityForge License v2.0 — Unified 3-Layer Model (INT-04) + Marketplace (Phase 3)
====================================================================================

Extends the existing tier/max_qubits license with two new resource layers:
  Layer 1 — COMPUTE (A.B.S.O.L.U.T.E.):  max_qubits, calls_per_day, search_credits
  Layer 2 — VERIFY  (holomisha):           verify_credits, max_n_elements, coalition_tier
  Layer 2.5 — CERTIFICATE:                cert_credits (EU AI Act certificates)
  Layer 3 — HARDWARE (Universal Programmer): chip_slots, tier_allowed, sovereign_mode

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

_TIER_DEFAULTS_V2: Dict[str, Dict[str, Any]] = {
    "starter": {
        # Layer 1 — COMPUTE
        "max_qubits":     20_000,
        "calls_per_day":  10_000,
        "search_credits": 50,             # 50 O(1) NAS searches/month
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
        "search_credits": 1_000,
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
        "search_credits": 10_000,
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
        "search_credits": -1,             # unlimited
        "verify_credits": -1,
        "max_n_elements": -1,
        "coalition_tier": "specnaz",
        "cert_credits":   -1,
        "chip_slots":     -1,
        "tier_allowed":   ["A", "B", "C"],
        "sovereign_mode": True,
    },
}

_DEFAULT_TIER = "starter"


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
    max_qubits:    int = 20_000
    calls_per_day: int = 10_000
    search_credits: int = 50          # O(1) NAS search credits

    # Layer 2 — VERIFY
    verify_credits: int = 100         # O(√N) holomisha verifications
    max_n_elements: int = 1_000_000
    coalition_tier: str = "none"

    # Layer 2.5 — CERTIFICATE
    cert_credits: int = 1             # EU AI Act compliance certificates

    # Layer 3 — HARDWARE
    chip_slots:     int = 0
    tier_allowed:   List[str] = field(default_factory=list)
    sovereign_mode: bool = False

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
            search_credits = _field("search_credits"),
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
            "search_credits":  self.search_credits,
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
_REDIS_TTL_SECS  = 3600     # 1 hour cache; background sync handles persistence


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
                if hasattr(redis.set, '__await__'):
                    await redis.set(rkey, str(init_val), ttl=_REDIS_TTL_SECS)
                else:
                    redis.set(rkey, str(init_val), ttl=_REDIS_TTL_SECS)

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
                if hasattr(redis.set, '__await__'):
                    await redis.set(rkey, str(init_val), ttl=_REDIS_TTL_SECS)
                else:
                    redis.set(rkey, str(init_val), ttl=_REDIS_TTL_SECS)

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
                redis.set(rkey, str(max(0, license.search_credits)), ttl=_REDIS_TTL_SECS)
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
                redis.set(rkey, str(max(0, license.cert_credits)), ttl=_REDIS_TTL_SECS)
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
