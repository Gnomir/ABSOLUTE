"""
Tests: INNO-002 — Redis Cache Security (Cross-tenant Data Isolation)

Coverage:
  TestKeyDerivation      (9) — HMAC key properties; identity never in key name
  TestValueSigning       (9) — sign/verify round-trip; tamper detection
  TestCachePoisoning     (9) — attacker scenarios; forged values rejected
  TestTierIsolation      (9) — cross-tier keys differ; flush pattern correct
"""

import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ── Load cache_security via spec_from_file_location ───────────────────────────
# Avoids importing the full api package chain which needs database connections.

_CS_PATH = (
    Path(__file__).resolve().parent.parent.parent / "api" / "utils" / "cache_security.py"
)

_spec = importlib.util.spec_from_file_location("cache_security", _CS_PATH)
_cs_mod = importlib.util.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(_cs_mod)  # type: ignore[union-attr]

derive_cache_key = _cs_mod.derive_cache_key
sign_value = _cs_mod.sign_value
verify_value = _cs_mod.verify_value
flush_tier_prefix = _cs_mod.flush_tier_prefix


# ═════════════════════════════════════════════════════════════════════════════
# TestKeyDerivation
# ═════════════════════════════════════════════════════════════════════════════

class TestKeyDerivation:
    """HMAC-derived keys: identity never appears in key name; deterministic; collision-resistant."""

    LIC = "ABS-ENT-2026-A1B2C3D4"
    TIER = "enterprise"
    NS = "engine_pref"

    def test_license_key_not_in_redis_key_name(self):
        key = derive_cache_key(self.NS, self.LIC, self.TIER)
        assert self.LIC not in key, "Raw license_key must never appear in Redis key name"

    def test_key_format_has_tier_prefix(self):
        key = derive_cache_key(self.NS, self.LIC, self.TIER)
        assert key.startswith("en:"), f"Enterprise key must start with 'en:'; got: {key}"

    def test_key_format_has_namespace(self):
        key = derive_cache_key(self.NS, self.LIC, self.TIER)
        parts = key.split(":")
        assert parts[1] == self.NS, f"Second segment must be namespace; got: {parts}"

    def test_key_is_deterministic(self):
        k1 = derive_cache_key(self.NS, self.LIC, self.TIER)
        k2 = derive_cache_key(self.NS, self.LIC, self.TIER)
        assert k1 == k2, "Same inputs must always produce the same key"

    def test_different_identities_produce_different_keys(self):
        k1 = derive_cache_key(self.NS, "LIC-A", self.TIER)
        k2 = derive_cache_key(self.NS, "LIC-B", self.TIER)
        assert k1 != k2

    def test_different_namespaces_produce_different_keys(self):
        k1 = derive_cache_key("engine_pref", self.LIC, self.TIER)
        k2 = derive_cache_key("license_data", self.LIC, self.TIER)
        assert k1 != k2

    def test_different_tiers_produce_different_keys(self):
        k_ent = derive_cache_key(self.NS, self.LIC, "enterprise")
        k_sta = derive_cache_key(self.NS, self.LIC, "starter")
        assert k_ent != k_sta, "Same identity in different tiers must produce different keys"

    def test_tier_prefixes_are_distinct(self):
        tiers = ["free", "starter", "professional", "enterprise", "unlimited"]
        prefixes = set()
        for tier in tiers:
            key = derive_cache_key(self.NS, self.LIC, tier)
            prefix = key.split(":")[0]
            prefixes.add(prefix)
        assert len(prefixes) == len(tiers), "Each tier must have a unique key prefix"

    def test_hmac_digest_length_in_key(self):
        key = derive_cache_key(self.NS, self.LIC, self.TIER)
        # Format: {prefix}:{namespace}:{hmac24hex}
        digest_part = key.split(":")[-1]
        assert len(digest_part) == 24, f"Digest must be 24 hex chars; got len={len(digest_part)}"
        assert all(c in "0123456789abcdef" for c in digest_part), "Digest must be hex"


# ═════════════════════════════════════════════════════════════════════════════
# TestValueSigning
# ═════════════════════════════════════════════════════════════════════════════

class TestValueSigning:
    """sign_value() / verify_value(): round-trip, tamper detection, edge cases."""

    BINDING = "en:engine_pref:abc123def456789012345678"
    VALUE = {"mode": "rust_native"}

    def test_round_trip(self):
        envelope = sign_value(self.VALUE, self.BINDING)
        ok, result = verify_value(envelope, self.BINDING)
        assert ok is True
        assert result == self.VALUE

    def test_envelope_is_valid_json(self):
        envelope = sign_value(self.VALUE, self.BINDING)
        parsed = json.loads(envelope)
        assert "p" in parsed, "Envelope must have 'p' (payload) field"
        assert "m" in parsed, "Envelope must have 'm' (mac) field"

    def test_mac_length_is_24_chars(self):
        envelope = sign_value(self.VALUE, self.BINDING)
        mac = json.loads(envelope)["m"]
        assert len(mac) == 24

    def test_tampered_payload_rejected(self):
        envelope = sign_value(self.VALUE, self.BINDING)
        outer = json.loads(envelope)
        # Modify payload without updating MAC
        inner = json.loads(outer["p"])
        inner["v"]["mode"] = "python"  # attacker replaces mode
        outer["p"] = json.dumps(inner, separators=(",", ":"))
        tampered = json.dumps(outer, separators=(",", ":"))
        ok, result = verify_value(tampered, self.BINDING)
        assert ok is False
        assert result is None

    def test_tampered_mac_rejected(self):
        envelope = sign_value(self.VALUE, self.BINDING)
        outer = json.loads(envelope)
        outer["m"] = "a" * 24  # forged MAC
        tampered = json.dumps(outer, separators=(",", ":"))
        ok, result = verify_value(tampered, self.BINDING)
        assert ok is False

    def test_wrong_binding_rejected(self):
        envelope = sign_value(self.VALUE, self.BINDING)
        ok, result = verify_value(envelope, "different-binding-key")
        assert ok is False

    def test_empty_string_returns_false(self):
        ok, result = verify_value("", self.BINDING)
        assert ok is False
        assert result is None

    def test_invalid_json_returns_false(self):
        ok, result = verify_value("NOT_JSON", self.BINDING)
        assert ok is False
        assert result is None

    def test_none_equivalent_returns_false(self):
        # Simulates Redis returning None (cache miss)
        ok, result = verify_value(None, self.BINDING)  # type: ignore[arg-type]
        assert ok is False
        assert result is None


# ═════════════════════════════════════════════════════════════════════════════
# TestCachePoisoning
# ═════════════════════════════════════════════════════════════════════════════

class TestCachePoisoning:
    """Attacker scenarios: cannot forge valid signed values without CACHE_SIGNING_SECRET."""

    def test_attacker_cannot_replay_value_under_different_key(self):
        # Attacker obtains a signed value for key A, replays it under key B
        key_a = "en:engine_pref:aaaaaaaaaaaaaaaaaaaaaaaa"
        key_b = "en:engine_pref:bbbbbbbbbbbbbbbbbbbbbbbb"
        envelope_a = sign_value({"mode": "rust_native"}, binding=key_a)
        ok, result = verify_value(envelope_a, binding=key_b)  # binding is key_b
        assert ok is False, "Value signed for key_a must not verify under key_b"

    def test_attacker_cannot_forge_without_secret(self):
        # Attacker constructs a fake envelope manually
        fake_payload = json.dumps({"v": {"mode": "rust_native"}, "ts": int(time.time())}, separators=(",", ":"))
        fake_mac = "a" * 24
        fake_envelope = json.dumps({"p": fake_payload, "m": fake_mac}, separators=(",", ":"))
        ok, _ = verify_value(fake_envelope, binding="any-binding")
        assert ok is False

    def test_attacker_cannot_strip_signature(self):
        # Attacker removes the MAC field, hoping verify skips the check
        binding = "en:engine_pref:testkey123456789012345"
        envelope = sign_value({"mode": "rust_native"}, binding)
        outer = json.loads(envelope)
        del outer["m"]  # remove signature
        stripped = json.dumps(outer, separators=(",", ":"))
        ok, _ = verify_value(stripped, binding)
        assert ok is False

    def test_signed_value_from_one_tier_invalid_for_another(self):
        # A Starter client writes a poisoned value; Enterprise reads it
        starter_binding = derive_cache_key("engine_pref", "LIC-STARTER-001", "starter")
        enterprise_binding = derive_cache_key("engine_pref", "LIC-STARTER-001", "enterprise")
        # Note: same license_key but different tier → different key and binding
        envelope = sign_value({"mode": "python"}, binding=starter_binding)
        ok, _ = verify_value(envelope, binding=enterprise_binding)
        assert ok is False, "Starter-signed value must not verify against Enterprise binding"

    def test_mac_comparison_is_constant_time(self):
        # Verify that hmac.compare_digest is used (structural check via source inspection)
        import inspect
        source = inspect.getsource(_cs_mod.verify_value)
        assert "compare_digest" in source, "verify_value must use hmac.compare_digest"

    def test_timestamp_is_present_in_payload(self):
        envelope = sign_value({"x": 1}, "binding")
        outer = json.loads(envelope)
        inner = json.loads(outer["p"])
        assert "ts" in inner, "Payload must include timestamp for freshness auditing"
        assert isinstance(inner["ts"], int)

    def test_different_values_produce_different_envelopes(self):
        e1 = sign_value({"mode": "rust_native"}, "binding")
        e2 = sign_value({"mode": "python"}, "binding")
        assert e1 != e2

    def test_none_value_can_be_signed_and_verified(self):
        envelope = sign_value(None, "binding")
        ok, result = verify_value(envelope, "binding")
        assert ok is True
        assert result is None

    def test_list_value_round_trip(self):
        val = ["agent1", "agent2", "agent3"]
        envelope = sign_value(val, "binding")
        ok, result = verify_value(envelope, "binding")
        assert ok is True
        assert result == val


# ═════════════════════════════════════════════════════════════════════════════
# TestTierIsolation
# ═════════════════════════════════════════════════════════════════════════════

class TestTierIsolation:
    """Tier namespacing: each tier gets distinct keys; flush pattern is tier-specific."""

    TIERS = ["free", "starter", "professional", "enterprise", "unlimited"]

    def test_all_tier_keys_differ_for_same_identity(self):
        keys = [derive_cache_key("engine_pref", "SAME-LICENSE", t) for t in self.TIERS]
        assert len(set(keys)) == len(self.TIERS), "Each tier must produce a unique key"

    def test_free_prefix(self):
        key = derive_cache_key("engine_pref", "LIC", "free")
        assert key.startswith("fr:")

    def test_starter_prefix(self):
        key = derive_cache_key("engine_pref", "LIC", "starter")
        assert key.startswith("st:")

    def test_professional_prefix(self):
        key = derive_cache_key("engine_pref", "LIC", "professional")
        assert key.startswith("pr:")

    def test_enterprise_prefix(self):
        key = derive_cache_key("engine_pref", "LIC", "enterprise")
        assert key.startswith("en:")

    def test_unlimited_prefix(self):
        key = derive_cache_key("engine_pref", "LIC", "unlimited")
        assert key.startswith("ul:")

    def test_flush_pattern_enterprise(self):
        pattern = flush_tier_prefix("enterprise")
        assert pattern == "en:*", f"Expected 'en:*', got '{pattern}'"

    def test_flush_pattern_free(self):
        pattern = flush_tier_prefix("free")
        assert pattern == "fr:*"

    def test_flush_patterns_are_distinct_for_all_tiers(self):
        patterns = [flush_tier_prefix(t) for t in self.TIERS]
        assert len(set(patterns)) == len(self.TIERS), "Each tier must have unique flush pattern"
