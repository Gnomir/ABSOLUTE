"""
tests/test_security_guard.py
=============================

Unit tests for SecurityGuard dead man's switch.

Covers:
  - OPEN mode (no key) always passes
  - Grace window (first 24 h, no heartbeat yet)
  - Heartbeat acceptance: valid / expired / bad-sig / hwid-mismatch / replay
  - Countdown timer
  - Emergency zeroize (require confirm word)
  - CLI helper: generate_token()
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

# ── Point storage at a temp dir so tests never touch ~/.aqoe_flasher ──────────
@pytest.fixture(autouse=True)
def _isolated_storage(tmp_path, monkeypatch):
    monkeypatch.setenv("AQPU_LICENSE_KEY", "")   # default: OPEN mode
    import core.security_guard as sg
    monkeypatch.setattr(sg, "_CFG_DIR",       tmp_path)
    monkeypatch.setattr(sg, "_GUARD_FILE",    tmp_path / "security_guard.json")
    monkeypatch.setattr(sg, "_HWID_FILE",     tmp_path / "hwid.bin")
    monkeypatch.setattr(sg, "_REGISTRY_FILE", tmp_path / "chips_registry.json")


_TEST_KEY  = "a" * 64   # 64-char hex license key
_TEST_HWID = "deadbeef01234567"   # fake 32-char hwid


def _make_guard(key: str = "", hwid: str = _TEST_HWID) -> "SecurityGuard":
    from core.security_guard import SecurityGuard
    g = SecurityGuard(license_key=key)
    g._hwid = hwid         # inject deterministic HWID
    return g


def _make_token(
    key: str,
    hwid_hash: str,
    issued_offset_h: float = 0.0,
    valid_h: float = 72.0,
    token_id: str | None = None,
    corrupt_sig: bool = False,
) -> str:
    """Helper: build a valid (or intentionally broken) heartbeat token."""
    from core.security_guard import _hmac, _utcnow_iso
    now     = datetime.now(timezone.utc) + timedelta(hours=issued_offset_h)
    expires = now + timedelta(hours=valid_h)
    tid = token_id or uuid.uuid4().hex[:16]

    issued_str  = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_str = expires.strftime("%Y-%m-%dT%H:%M:%SZ")

    payload = f"{issued_str}|{expires_str}|{hwid_hash}|{tid}"
    sig = _hmac(key, payload)
    if corrupt_sig:
        sig = "0" * len(sig)

    return json.dumps({
        "issued_utc":  issued_str,
        "expires_utc": expires_str,
        "hwid_hash":   hwid_hash,
        "token_id":    tid,
        "sig":         sig,
    })


def _hwid_hash(hwid: str = _TEST_HWID) -> str:
    return hashlib.sha256(hwid.encode()).hexdigest()[:16]


# ══════════════════════════════════════════════════════════════════════════════
# 1. OPEN mode
# ══════════════════════════════════════════════════════════════════════════════

class TestOpenMode:
    """No AQPU_LICENSE_KEY → unrestricted."""

    def test_mode_is_open(self):
        g = _make_guard(key="")
        assert g.mode == "OPEN"

    def test_is_alive_without_key(self):
        g = _make_guard(key="")
        assert g.is_alive() is True

    def test_hours_until_lockout_is_none(self):
        g = _make_guard(key="")
        assert g.hours_until_lockout() is None

    def test_heartbeat_not_required(self):
        g = _make_guard(key="")
        ok, msg = g.accept_heartbeat("{}")
        assert ok is True

    def test_status_mode_open(self):
        g = _make_guard(key="")
        assert g.get_status()["mode"] == "OPEN"


# ══════════════════════════════════════════════════════════════════════════════
# 2. Grace window (first 24 h, no heartbeat received)
# ══════════════════════════════════════════════════════════════════════════════

class TestGraceWindow:
    """Licensed mode, no heartbeat ever received → 24 h grace."""

    def test_alive_on_first_boot(self):
        g = _make_guard(key=_TEST_KEY)
        # No last_heartbeat_utc, no first_boot_utc → fresh install
        assert g.is_alive() is True

    def test_alive_within_24h(self, monkeypatch):
        from core import security_guard as sg
        # Simulate 20 h ago first boot
        past = (datetime.now(timezone.utc) - timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g = _make_guard(key=_TEST_KEY)
        g._state["first_boot_utc"] = past
        assert g.is_alive() is True

    def test_locked_after_24h_no_heartbeat(self):
        g = _make_guard(key=_TEST_KEY)
        past = (datetime.now(timezone.utc) - timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g._state["first_boot_utc"] = past
        assert g.is_alive() is False

    def test_mode_is_locked_after_grace(self):
        g = _make_guard(key=_TEST_KEY)
        past = (datetime.now(timezone.utc) - timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g._state["first_boot_utc"] = past
        assert g.mode == "LOCKED"

    def test_hours_until_lockout_decreases(self):
        g = _make_guard(key=_TEST_KEY)
        # 20 h elapsed → 4 h remaining
        past = (datetime.now(timezone.utc) - timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g._state["first_boot_utc"] = past
        h = g.hours_until_lockout()
        assert 3.9 <= h <= 4.1


# ══════════════════════════════════════════════════════════════════════════════
# 3. Heartbeat acceptance — happy path
# ══════════════════════════════════════════════════════════════════════════════

class TestHeartbeatAcceptance:

    def test_valid_token_accepted(self):
        g = _make_guard(key=_TEST_KEY)
        tok = _make_token(_TEST_KEY, _hwid_hash())
        ok, msg = g.accept_heartbeat(tok)
        assert ok is True, msg

    def test_accepted_sets_last_heartbeat(self):
        g = _make_guard(key=_TEST_KEY)
        tok = _make_token(_TEST_KEY, _hwid_hash())
        g.accept_heartbeat(tok)
        assert g._state.get("last_heartbeat_utc") is not None

    def test_accepted_increments_count(self):
        g = _make_guard(key=_TEST_KEY)
        tok = _make_token(_TEST_KEY, _hwid_hash())
        g.accept_heartbeat(tok)
        assert g._state.get("heartbeat_count") == 1

    def test_accepted_tool_becomes_alive(self):
        g = _make_guard(key=_TEST_KEY)
        # Simulate expired state
        past = (datetime.now(timezone.utc) - timedelta(hours=100)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g._state["last_heartbeat_utc"] = past
        assert g.is_alive() is False

        tok = _make_token(_TEST_KEY, _hwid_hash())
        ok, _ = g.accept_heartbeat(tok)
        assert ok is True
        assert g.is_alive() is True

    def test_hours_remaining_matches_token_window(self):
        g = _make_guard(key=_TEST_KEY)
        tok = _make_token(_TEST_KEY, _hwid_hash(), valid_h=48.0)
        g.accept_heartbeat(tok)
        h = g.hours_until_lockout()
        assert 47.0 <= h <= 48.1

    def test_multiple_tokens_accumulate_count(self):
        g = _make_guard(key=_TEST_KEY)
        for _ in range(3):
            tok = _make_token(_TEST_KEY, _hwid_hash())
            g.accept_heartbeat(tok)
        assert g._state.get("heartbeat_count") == 3


# ══════════════════════════════════════════════════════════════════════════════
# 4. Token rejection cases
# ══════════════════════════════════════════════════════════════════════════════

class TestTokenRejection:

    def test_bad_json_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        ok, msg = g.accept_heartbeat("not-json")
        assert ok is False
        assert "JSON" in msg

    def test_missing_fields_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        ok, msg = g.accept_heartbeat('{"issued_utc": "x"}')
        assert ok is False
        assert "Missing" in msg

    def test_bad_signature_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        tok = _make_token(_TEST_KEY, _hwid_hash(), corrupt_sig=True)
        ok, msg = g.accept_heartbeat(tok)
        assert ok is False
        assert "forged" in msg or "signature" in msg.lower()

    def test_wrong_key_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        tok = _make_token("b" * 64, _hwid_hash())   # signed with different key
        ok, msg = g.accept_heartbeat(tok)
        assert ok is False

    def test_expired_token_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        # issued 100h ago, valid for 72h → expired 28h ago
        tok = _make_token(_TEST_KEY, _hwid_hash(), issued_offset_h=-100.0, valid_h=72.0)
        ok, msg = g.accept_heartbeat(tok)
        assert ok is False
        assert "expired" in msg.lower()

    def test_wrong_hwid_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        wrong_hash = "0000000000000000"
        tok = _make_token(_TEST_KEY, wrong_hash)
        ok, msg = g.accept_heartbeat(tok)
        assert ok is False
        assert "HWID" in msg

    def test_replay_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        tid = "abc123def456abcd"
        tok = _make_token(_TEST_KEY, _hwid_hash(), token_id=tid)
        ok1, _ = g.accept_heartbeat(tok)
        ok2, msg = g.accept_heartbeat(tok)   # same token_id
        assert ok1 is True
        assert ok2 is False
        assert "Replay" in msg


# ══════════════════════════════════════════════════════════════════════════════
# 5. Countdown / lockout
# ══════════════════════════════════════════════════════════════════════════════

class TestCountdown:

    def test_alive_within_window(self):
        g = _make_guard(key=_TEST_KEY)
        recent = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g._state["last_heartbeat_utc"]  = recent
        g._state["max_offline_hours"]   = 72
        assert g.is_alive() is True

    def test_locked_after_window(self):
        g = _make_guard(key=_TEST_KEY)
        old = (datetime.now(timezone.utc) - timedelta(hours=73)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g._state["last_heartbeat_utc"]  = old
        g._state["max_offline_hours"]   = 72
        assert g.is_alive() is False

    def test_hours_until_lockout_zero_when_locked(self):
        g = _make_guard(key=_TEST_KEY)
        old = (datetime.now(timezone.utc) - timedelta(hours=73)).strftime("%Y-%m-%dT%H:%M:%SZ")
        g._state["last_heartbeat_utc"]  = old
        g._state["max_offline_hours"]   = 72
        assert g.hours_until_lockout() == 0.0

    def test_mode_transitions_open_to_licensed(self):
        g = _make_guard(key=_TEST_KEY)
        tok = _make_token(_TEST_KEY, _hwid_hash())
        g.accept_heartbeat(tok)
        assert g.mode == "LICENSED"

    def test_corrupt_state_locks(self):
        g = _make_guard(key=_TEST_KEY)
        g._state["last_heartbeat_utc"] = "NOT_A_DATE"
        g._state["max_offline_hours"]  = 72
        assert g.is_alive() is False


# ══════════════════════════════════════════════════════════════════════════════
# 6. Emergency zeroize
# ══════════════════════════════════════════════════════════════════════════════

class TestEmergencyZeroize:

    def test_zeroize_requires_confirm_word(self):
        g = _make_guard(key=_TEST_KEY)
        ok, msg = g.emergency_zeroize(confirm="yes")
        assert ok is False
        assert "ZEROIZE" in msg

    def test_zeroize_empty_confirm_rejected(self):
        g = _make_guard(key=_TEST_KEY)
        ok, _ = g.emergency_zeroize(confirm="")
        assert ok is False

    def test_zeroize_succeeds_with_correct_word(self, tmp_path):
        import core.security_guard as sg
        # Create fake sensitive files
        reg = tmp_path / "chips_registry.json"
        gf  = tmp_path / "security_guard.json"
        hf  = tmp_path / "hwid.bin"
        reg.write_text('[{"chip_id":"0x0450"}]')
        gf.write_text('{"last_heartbeat_utc":"2026-01-01"}')
        hf.write_text("deadbeef01234567deadbeef01234567")

        g = _make_guard(key=_TEST_KEY)
        ok, msg = g.emergency_zeroize(confirm="ZEROIZE")
        assert ok is True, msg

    def test_zeroize_clears_in_memory_key(self, tmp_path):
        g = _make_guard(key=_TEST_KEY)
        g.emergency_zeroize(confirm="ZEROIZE")
        assert g._key == ""
        assert g._hwid == ""

    def test_zeroize_tool_inert_after_wipe(self, tmp_path):
        g = _make_guard(key=_TEST_KEY)
        g.emergency_zeroize(confirm="ZEROIZE")
        # After wipe the guard's key is cleared → OPEN (always alive)
        assert g.mode == "OPEN"


# ══════════════════════════════════════════════════════════════════════════════
# 7. HWID hash
# ══════════════════════════════════════════════════════════════════════════════

class TestHwidHash:

    def test_hwid_hash_is_16_hex_chars(self):
        g = _make_guard()
        h = g.hwid_hash()
        assert len(h) == 16
        assert all(c in "0123456789abcdef" for c in h)

    def test_hwid_hash_deterministic(self):
        g1 = _make_guard(hwid="aabbccdd11223344aabbccdd11223344")
        g2 = _make_guard(hwid="aabbccdd11223344aabbccdd11223344")
        assert g1.hwid_hash() == g2.hwid_hash()

    def test_different_hwid_different_hash(self):
        g1 = _make_guard(hwid="a" * 32)
        g2 = _make_guard(hwid="b" * 32)
        assert g1.hwid_hash() != g2.hwid_hash()


# ══════════════════════════════════════════════════════════════════════════════
# 8. generate_heartbeat.py helper
# ══════════════════════════════════════════════════════════════════════════════

class TestGenerateHeartbeat:

    def test_generate_token_structure(self):
        from scripts.generate_heartbeat import generate_token
        tok_json = generate_token(_TEST_KEY, _hwid_hash(), valid_hours=72)
        tok = json.loads(tok_json)
        assert all(k in tok for k in ("issued_utc", "expires_utc", "hwid_hash", "token_id", "sig"))

    def test_generated_token_accepted_by_guard(self):
        from scripts.generate_heartbeat import generate_token
        g = _make_guard(key=_TEST_KEY)
        tok_json = generate_token(_TEST_KEY, _hwid_hash(), valid_hours=48)
        ok, msg = g.accept_heartbeat(tok_json)
        assert ok is True, msg

    def test_short_key_raises(self):
        from scripts.generate_heartbeat import generate_token
        with pytest.raises(ValueError, match="32 characters"):
            generate_token("short", _hwid_hash())

    def test_bad_hwid_hash_raises(self):
        from scripts.generate_heartbeat import generate_token
        with pytest.raises(ValueError, match="16"):
            generate_token(_TEST_KEY, "tooshort")

    def test_invalid_hours_raises(self):
        from scripts.generate_heartbeat import generate_token
        with pytest.raises(ValueError, match="1–720"):
            generate_token(_TEST_KEY, _hwid_hash(), valid_hours=0)

    def test_validity_window_matches(self):
        from scripts.generate_heartbeat import generate_token
        tok_json = generate_token(_TEST_KEY, _hwid_hash(), valid_hours=168)
        tok = json.loads(tok_json)
        issued  = datetime.fromisoformat(tok["issued_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(tok["expires_utc"].replace("Z", "+00:00"))
        diff_h  = (expires - issued).total_seconds() / 3600
        assert abs(diff_h - 168.0) < 0.01
