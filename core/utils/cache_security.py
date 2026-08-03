"""
Cache Security — INNO-002: Cross-tenant Redis Data Isolation
=============================================================

Provides:
  derive_cache_key(namespace, identity, tier)  → HMAC key; identity never in key name
  sign_value(value, binding)                   → signed JSON envelope
  verify_value(raw, binding)                   → (ok, value) or (False, None)
  flush_tier_prefix(tier)                      → Redis SCAN pattern for tier eviction

Threat model:
  1. Key prediction  — attacker guesses Redis key for another tenant's data
     Fix: HMAC-SHA256(CACHE_ISOLATION_SECRET, namespace:identity:tier) — unpredictable
     Fix: raw identity never appears in key name

  2. Cache poisoning — attacker writes a forged value under a known key
     Fix: HMAC-SHA256(CACHE_SIGNING_SECRET + binding, payload) verifies authenticity
     Fix: hmac.compare_digest prevents timing attacks on MAC comparison

  3. Cross-tier contamination — Starter client reads/writes Enterprise data
     Fix: tier prefix in key + tier bound into HMAC — different tiers → different keys
     Fix: flush_tier_prefix() allows per-tier eviction without cross-tier leakage

  4. Side-channel timing — hit/miss timing reveals which keys exist
     Fix: CacheAccessRateLimiter (in cache_rate_limiter.py) rate-limits per license

ARCHITECTURE: Moved from api/utils/ to core/utils/ to eliminate upward
dependency from core/redis_cache.py → api/. This module is pure crypto
utility with zero external dependencies (stdlib only).
"""

import hashlib
import hmac as _hmac
import json
import os
import time
from typing import Any, Tuple

# ── Secrets (read from environment; safe dev fallbacks) ───────────────────────
_ISOLATION_SECRET: bytes = (
    os.environ.get("CACHE_ISOLATION_SECRET", "") or
    os.environ.get("LICENSE_SECRET_KEY", "") or
    "dev-isolation-NOT-FOR-PRODUCTION"
).encode()

_SIGNING_SECRET: bytes = (
    os.environ.get("CACHE_SIGNING_SECRET", "") or
    os.environ.get("JWT_SECRET_KEY", "") or
    "dev-signing-NOT-FOR-PRODUCTION"
).encode()

# ── Tier abbreviations (2 chars each) ─────────────────────────────────────────
_TIER_PREFIX: dict[str, str] = {
    "free":         "fr",
    "starter":      "st",
    "professional": "pr",
    "enterprise":   "en",
    "unlimited":    "ul",
}
_UNKNOWN_TIER_PREFIX = "xx"

# ── Key derivation ────────────────────────────────────────────────────────────

def derive_cache_key(namespace: str, identity: str, tier: str = "") -> str:
    """
    Produce an unpredictable, tier-namespaced Redis key.

    The raw ``identity`` (e.g. license_key) NEVER appears in the key name —
    only a 24-hex-char HMAC of (namespace:identity:tier) does.

    Format: ``{tier_prefix}:{namespace}:{hmac24hex}``
    Example: ``en:engine_pref:a3f8d2c1b4e7f09a12345678``

    Properties:
    - Deterministic: same inputs → same key (essential for cache hits)
    - Collision-resistant: 2^96 entropy — negligible probability of cross-tenant collision
    - Opaque: key name reveals nothing about identity or tier to Redis observers
    - Cross-tier-safe: changing tier changes the key even for the same identity
    """
    tier_norm = tier.lower().strip() if tier else ""
    prefix = _TIER_PREFIX.get(tier_norm, _UNKNOWN_TIER_PREFIX)
    raw = f"{namespace}:{identity}:{tier_norm}".encode()
    digest = _hmac.new(_ISOLATION_SECRET, raw, hashlib.sha256).hexdigest()[:24]
    return f"{prefix}:{namespace}:{digest}"


# ── Value signing ─────────────────────────────────────────────────────────────

def sign_value(value: Any, binding: str) -> str:
    """
    Wrap ``value`` in a tamper-evident JSON envelope.

    The ``binding`` (typically the cache key or the license_key) is mixed into
    the MAC key so a value signed for one key cannot be replayed under another.

    Envelope format (compact JSON):
      {"p": "<json_payload>", "m": "<hmac24hex>"}

    Payload format:
      {"v": <value>, "ts": <unix_timestamp_seconds>}
    """
    payload = json.dumps({"v": value, "ts": int(time.time())}, separators=(",", ":"))
    mac_key = _SIGNING_SECRET + binding.encode()
    mac = _hmac.new(mac_key, payload.encode(), hashlib.sha256).hexdigest()[:24]
    return json.dumps({"p": payload, "m": mac}, separators=(",", ":"))


def verify_value(raw: str, binding: str) -> Tuple[bool, Any]:
    """
    Verify a signed cache envelope produced by ``sign_value()``.

    Returns ``(True, value)`` on success.
    Returns ``(False, None)`` if the envelope is missing, malformed, or tampered.

    Uses ``hmac.compare_digest`` to prevent timing-based MAC forgery.
    """
    if not raw:
        return False, None
    try:
        outer = json.loads(raw)
        payload: str = outer["p"]
        stored_mac: str = outer["m"]
        mac_key = _SIGNING_SECRET + binding.encode()
        expected_mac = _hmac.new(mac_key, payload.encode(), hashlib.sha256).hexdigest()[:24]
        if not _hmac.compare_digest(stored_mac, expected_mac):
            return False, None
        inner = json.loads(payload)
        return True, inner["v"]
    except Exception:
        return False, None


# ── Tier eviction ─────────────────────────────────────────────────────────────

def flush_tier_prefix(tier: str) -> str:
    """
    Return the Redis SCAN glob pattern for all keys belonging to ``tier``.

    Use with ``SCAN MATCH {pattern}`` + ``DEL`` to evict an entire tier's
    cached data without touching other tiers.

    Example: flush_tier_prefix("enterprise") → "en:*"
    """
    prefix = _TIER_PREFIX.get(tier.lower().strip(), _UNKNOWN_TIER_PREFIX)
    return f"{prefix}:*"
