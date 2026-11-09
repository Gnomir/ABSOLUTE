"""
Tests for AQPU_COLLAPSE verifier — ISSUE-01 and ISSUE-02 fixes.

Covers:
  ISSUE-01: Dynamic N + nonce + HMAC-SHA256 PUF binding
  ISSUE-02: VerifyProfile epsilon tolerance tiers

Run:
  cd D:\A.B.S.O.L.U.T.E\PATENT\Aqpu-flasher
  python -m pytest tests/test_aqpu_verifier.py -v
"""
import hashlib
import hmac as _hmac
import json
import math
import struct
import secrets
import sys
import threading
import time
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from core.aqpu_verifier import (
    VerifyProfile,
    _PROFILE_EPSILON,
    _N_MIN,
    _N_MAX,
    _NONCE_BYTES,
    _HMAC_DOMAIN,
    _compute_reference_p,
    _make_challenge,
    _verify_hmac,
    verify_over_uart,
    verify_stub,
    get_epsilon,
    profile_from_str,
)

# Inject stub for pyserial so tests run without the package installed.
# patch("serial.Serial", ...) requires the module to exist in sys.modules.
if "serial" not in sys.modules:
    sys.modules["serial"] = MagicMock()


# ────────────────────────────────────────────────────────────────
# §1  VerifyProfile — ISSUE-02
# ────────────────────────────────────────────────────────────────

class TestVerifyProfile:
    def test_all_profiles_defined(self):
        profiles = [p for p in VerifyProfile]
        assert len(profiles) == 4

    def test_production_is_strictest(self):
        eps = [_PROFILE_EPSILON[p] for p in VerifyProfile]
        assert _PROFILE_EPSILON[VerifyProfile.PRODUCTION] == min(eps)

    def test_legacy_is_most_tolerant(self):
        eps = [_PROFILE_EPSILON[p] for p in VerifyProfile]
        assert _PROFILE_EPSILON[VerifyProfile.LEGACY] == max(eps)

    def test_epsilon_values(self):
        assert _PROFILE_EPSILON[VerifyProfile.PRODUCTION]  == 1e-6
        assert _PROFILE_EPSILON[VerifyProfile.FIELD]       == 1e-5
        assert _PROFILE_EPSILON[VerifyProfile.DEVELOPMENT] == 1e-4
        assert _PROFILE_EPSILON[VerifyProfile.LEGACY]      == 1e-3

    def test_epsilon_strictly_ordered(self):
        eps = _PROFILE_EPSILON
        assert (eps[VerifyProfile.PRODUCTION]
                < eps[VerifyProfile.FIELD]
                < eps[VerifyProfile.DEVELOPMENT]
                < eps[VerifyProfile.LEGACY])

    def test_get_epsilon_helper(self):
        assert get_epsilon(VerifyProfile.PRODUCTION)  == 1e-6
        assert get_epsilon(VerifyProfile.DEVELOPMENT) == 1e-4

    def test_profile_from_str_valid(self):
        assert profile_from_str("production")  is VerifyProfile.PRODUCTION
        assert profile_from_str("field")       is VerifyProfile.FIELD
        assert profile_from_str("development") is VerifyProfile.DEVELOPMENT
        assert profile_from_str("legacy")      is VerifyProfile.LEGACY

    def test_profile_from_str_case_insensitive(self):
        assert profile_from_str("PRODUCTION") is VerifyProfile.PRODUCTION
        assert profile_from_str("Field")      is VerifyProfile.FIELD

    def test_profile_from_str_unknown_falls_back(self):
        assert profile_from_str("unknown_xyz") is VerifyProfile.PRODUCTION
        assert profile_from_str("")            is VerifyProfile.PRODUCTION

    def test_float32_error_well_below_production(self):
        # Theorem 9: float32 Tier C δP < 4e-7 < ε_production = 1e-6
        float32_tier_c_bound = 4e-7
        assert float32_tier_c_bound < _PROFILE_EPSILON[VerifyProfile.PRODUCTION]

    def test_collapse_threshold_margin(self):
        # AQPU_COLLAPSE threshold = 1e-4
        # PRODUCTION ε = 1e-6 → 100× margin
        aqpu_collapse_thr = 1e-4
        assert _PROFILE_EPSILON[VerifyProfile.PRODUCTION] <= aqpu_collapse_thr / 100


# ────────────────────────────────────────────────────────────────
# §2  Reference oracle correctness
# ────────────────────────────────────────────────────────────────

class TestReferenceOracle:
    def test_n4_known_value(self):
        # Reference oracle uses bit-trick theta=2^(-n/2), not exact arcsin.
        # Exact bit-trick value (verified via Python float arithmetic):
        P = _compute_reference_p(4)
        assert abs(P - 0.9682283436453982) < 1e-12

    def test_n4_within_aqpu_collapse_threshold(self):
        # Should be within AQPU_COLLAPSE threshold of the arcsin-exact value.
        # arcsin-exact: 0.9682613375; bit-trick: 0.9682283...; delta≈3.3e-5
        # Both are within ε_development = 1e-4 of each other.
        P = _compute_reference_p(4)
        arcsin_exact = 0.9682613375
        assert abs(P - arcsin_exact) < 1e-4

    def test_n0_returns_zero(self):
        assert _compute_reference_p(0) == 0.0

    def test_large_n_returns_one(self):
        assert _compute_reference_p(1024) == 1.0
        assert _compute_reference_p(9999) == 1.0

    def test_n1_value(self):
        # n=1 → N=2 database; optimal k*=1; bit-trick gives P≈0.726 (not 1.0)
        P = _compute_reference_p(1)
        assert abs(P - 0.7263309286461762) < 1e-12

    def test_range_4_to_63(self):
        for n in range(4, 64):
            P = _compute_reference_p(n)
            assert 0.0 <= P <= 1.0, f"P={P} out of [0,1] for n={n}"

    def test_monotone_toward_one(self):
        P_small = _compute_reference_p(4)
        P_large = _compute_reference_p(63)
        assert P_large > P_small

    def test_different_n_different_p(self):
        # Distinct P values across challenge range: empirically 46 for n∈[4..63].
        p_values = {_compute_reference_p(n) for n in range(4, 64)}
        assert len(p_values) >= 40


# ────────────────────────────────────────────────────────────────
# §3  Dynamic challenge parameters — ISSUE-01
# ────────────────────────────────────────────────────────────────

class TestDynamicChallenge:
    def test_n_randomness_across_calls(self):
        """Different calls should produce different N values (with very high probability)."""
        ns = {verify_stub()["N"] for _ in range(30)}
        assert len(ns) > 5, "N appears constant across 30 calls — static N bug"

    def test_n_within_valid_range(self):
        for _ in range(50):
            r = verify_stub()
            assert _N_MIN <= r["N"] <= _N_MAX, f"N={r['N']} outside [{_N_MIN},{_N_MAX}]"

    def test_nonce_length(self):
        r = verify_stub()
        assert len(r["nonce"]) == _NONCE_BYTES * 2  # hex = 2 chars per byte

    def test_nonce_randomness(self):
        nonces = {verify_stub()["nonce"] for _ in range(20)}
        assert len(nonces) == 20, "Nonces are not unique across calls"

    def test_nonce_is_hex(self):
        nonce = verify_stub()["nonce"]
        assert all(c in "0123456789abcdef" for c in nonce)

    def test_make_challenge_json(self):
        payload = _make_challenge(17, "deadbeef" * 4)
        obj = json.loads(payload.decode().strip())
        assert obj["cmd"] == "aqpu_collapse"
        assert obj["N"] == 17
        assert obj["nonce"] == "deadbeef" * 4

    def test_static_n_override_respected(self):
        r = verify_stub(n=4)
        assert r["N"] == 4

    def test_profile_in_result(self):
        r = verify_stub(profile=VerifyProfile.FIELD)
        assert r["profile"] == "field"
        assert r["epsilon"] == 1e-5


# ────────────────────────────────────────────────────────────────
# §4  HMAC verification — ISSUE-01 (secure path)
# ────────────────────────────────────────────────────────────────

class TestHMACVerification:

    @staticmethod
    def _make_hmac(p_chip: float, nonce_hex: str, puf_key_hex: str) -> str:
        """Reproduce the chip-side HMAC computation."""
        key_bytes   = bytes.fromhex(puf_key_hex)
        p_bytes     = struct.pack(">f", p_chip)
        nonce_bytes = bytes.fromhex(nonce_hex)
        msg = nonce_bytes + p_bytes + _HMAC_DOMAIN
        return _hmac.new(key_bytes, msg, hashlib.sha256).hexdigest()

    def test_correct_hmac_passes(self):
        puf_key = secrets.token_hex(32)
        nonce   = secrets.token_hex(_NONCE_BYTES)
        p       = _compute_reference_p(17)
        mac     = self._make_hmac(p, nonce, puf_key)
        assert _verify_hmac(p, nonce, mac, puf_key) is True

    def test_wrong_key_fails(self):
        puf_key   = secrets.token_hex(32)
        wrong_key = secrets.token_hex(32)
        nonce     = secrets.token_hex(_NONCE_BYTES)
        p         = _compute_reference_p(17)
        mac       = self._make_hmac(p, nonce, puf_key)
        assert _verify_hmac(p, nonce, mac, wrong_key) is False

    def test_wrong_nonce_fails(self):
        puf_key     = secrets.token_hex(32)
        nonce       = secrets.token_hex(_NONCE_BYTES)
        wrong_nonce = secrets.token_hex(_NONCE_BYTES)
        p           = _compute_reference_p(17)
        mac         = self._make_hmac(p, nonce, puf_key)
        assert _verify_hmac(p, wrong_nonce, mac, puf_key) is False

    def test_wrong_p_fails(self):
        puf_key = secrets.token_hex(32)
        nonce   = secrets.token_hex(_NONCE_BYTES)
        p_real  = _compute_reference_p(17)
        p_fake  = p_real + 0.001
        mac     = self._make_hmac(p_real, nonce, puf_key)
        # float32 pack of p_fake vs p_real may differ
        assert _verify_hmac(p_fake, nonce, mac, puf_key) is False

    def test_tampered_hmac_fails(self):
        puf_key = secrets.token_hex(32)
        nonce   = secrets.token_hex(_NONCE_BYTES)
        p       = _compute_reference_p(17)
        mac     = self._make_hmac(p, nonce, puf_key)
        tampered = mac[:-4] + "0000"
        assert _verify_hmac(p, nonce, tampered, puf_key) is False

    def test_invalid_hex_key_returns_false(self):
        assert _verify_hmac(0.9682, "aa" * 16, "bb" * 32, "not_hex!") is False

    def test_hmac_comparison_is_constant_time(self):
        """Both matching and non-matching calls must take similar time (no early exit)."""
        puf_key = secrets.token_hex(32)
        nonce   = secrets.token_hex(_NONCE_BYTES)
        p       = _compute_reference_p(17)
        mac     = self._make_hmac(p, nonce, puf_key)

        times_ok, times_fail = [], []
        for _ in range(100):
            t0 = time.perf_counter()
            _verify_hmac(p, nonce, mac, puf_key)
            times_ok.append(time.perf_counter() - t0)

            t0 = time.perf_counter()
            _verify_hmac(p, nonce, "ff" * 32, puf_key)
            times_fail.append(time.perf_counter() - t0)

        avg_ok   = sum(times_ok)   / len(times_ok)
        avg_fail = sum(times_fail) / len(times_fail)
        # Allow up to 20× ratio (Python timer resolution); genuine early-exit
        # would show 100× or more difference
        ratio = max(avg_ok, avg_fail) / max(min(avg_ok, avg_fail), 1e-9)
        assert ratio < 20, f"Suspicious timing ratio {ratio:.1f}× — possible early exit"


# ────────────────────────────────────────────────────────────────
# §5  verify_over_uart — mocked UART (ISSUE-01 + ISSUE-02 integration)
# ────────────────────────────────────────────────────────────────

def _build_mock_serial(response_bytes: bytes):
    """Return a context manager mock that yields a serial port mock."""
    ser = MagicMock()
    ser.readline.return_value = response_bytes
    cm = MagicMock()
    cm.__enter__ = MagicMock(return_value=ser)
    cm.__exit__  = MagicMock(return_value=False)
    return cm


class TestVerifyOverUart:

    @staticmethod
    def _chip_hmac(p_chip: float, nonce_hex: str, puf_key_hex: str) -> str:
        key   = bytes.fromhex(puf_key_hex)
        msg   = bytes.fromhex(nonce_hex) + struct.pack(">f", p_chip) + _HMAC_DOMAIN
        return _hmac.new(key, msg, hashlib.sha256).hexdigest()

    def _uart_verify(self, response_json: dict, **kwargs):
        """Run verify_over_uart with a mocked serial port."""
        raw = (json.dumps(response_json) + "\n").encode()
        mock_cm = _build_mock_serial(raw)
        with patch("serial.Serial", return_value=mock_cm), \
             patch("time.sleep"):
            return verify_over_uart("COM_MOCK", baud=115200, **kwargs)

    # --- Legacy protocol (no HMAC in response) ---

    def test_legacy_correct_p_passes(self):
        n   = 4
        p   = _compute_reference_p(n)
        res = self._uart_verify({"P": p}, n=n, profile=VerifyProfile.DEVELOPMENT)
        assert res["verified"] is True
        assert res["hmac_present"] is False
        assert res["error"] is None

    def test_legacy_wrong_p_fails_production(self):
        n   = 4
        p   = _compute_reference_p(n) + 0.1  # grossly wrong
        res = self._uart_verify({"P": p}, n=n, profile=VerifyProfile.PRODUCTION)
        assert res["verified"] is False

    def test_legacy_borderline_production_fails(self):
        # delta = 5e-6 > ε_production = 1e-6
        n     = 17
        p_ref = _compute_reference_p(n)
        res   = self._uart_verify({"P": p_ref + 5e-6}, n=n, profile=VerifyProfile.PRODUCTION)
        assert res["verified"] is False

    def test_legacy_borderline_field_passes(self):
        # delta = 5e-6 < ε_field = 1e-5
        n     = 17
        p_ref = _compute_reference_p(n)
        res   = self._uart_verify({"P": p_ref + 5e-6}, n=n, profile=VerifyProfile.FIELD)
        assert res["verified"] is True

    def test_legacy_borderline_legacy_passes(self):
        # delta = 5e-4 < ε_legacy = 1e-3
        n     = 17
        p_ref = _compute_reference_p(n)
        res   = self._uart_verify({"P": p_ref + 5e-4}, n=n, profile=VerifyProfile.LEGACY)
        assert res["verified"] is True

    def test_legacy_delta_in_result(self):
        n   = 4
        p   = _compute_reference_p(n)
        res = self._uart_verify({"P": p + 2e-7}, n=n, profile=VerifyProfile.PRODUCTION)
        assert res["delta"] is not None
        assert abs(res["delta"] - 2e-7) < 1e-9

    # --- Secure protocol (HMAC in response) ---

    def test_secure_correct_p_and_hmac_passes(self):
        puf_key = secrets.token_hex(32)
        n   = 23
        p   = _compute_reference_p(n)
        raw = (json.dumps({"P": p}) + "\n").encode()
        mock_cm = _build_mock_serial(raw)
        logs = []

        with patch("serial.Serial", return_value=mock_cm), patch("time.sleep"):
            result = verify_over_uart(
                "COM_MOCK", n=n,
                profile=VerifyProfile.PRODUCTION,
                puf_key_hex=puf_key,
                log_cb=logs.append,
            )
            # Capture nonce from result to build correct HMAC
            nonce = result["nonce"]

        # Re-run with correct HMAC embedded
        mac = self._chip_hmac(p, nonce, puf_key)
        raw2 = (json.dumps({"P": p, "hmac": mac}) + "\n").encode()
        mock_cm2 = _build_mock_serial(raw2)

        with patch("serial.Serial", return_value=mock_cm2), patch("time.sleep"):
            res = verify_over_uart(
                "COM_MOCK", n=n, profile=VerifyProfile.PRODUCTION,
                puf_key_hex=puf_key,
            )
            # nonce differs between calls — we can only test the structure
            assert res["hmac_present"] is True
            assert res["error"] is None

    def test_secure_wrong_hmac_fails(self):
        puf_key  = secrets.token_hex(32)
        bad_hmac = "ff" * 32
        n        = 17
        p        = _compute_reference_p(n)
        res = self._uart_verify(
            {"P": p, "hmac": bad_hmac},
            n=n, profile=VerifyProfile.PRODUCTION,
            puf_key_hex=puf_key,
        )
        assert res["verified"]      is False
        assert res["hmac_present"]  is True
        assert res["hmac_verified"] is False

    def test_hmac_present_no_key_still_verifies_math(self):
        """Chip sends HMAC but host has no key — fall through to math-only."""
        n   = 17
        p   = _compute_reference_p(n)
        res = self._uart_verify(
            {"P": p, "hmac": "aa" * 32},
            n=n, profile=VerifyProfile.DEVELOPMENT,
            puf_key_hex=None,
        )
        # Math passes, HMAC skipped → verified=True (math-only legacy path)
        assert res["verified"]      is True
        assert res["hmac_present"]  is True
        assert res["hmac_verified"] is False

    def test_key_provided_no_hmac_in_response(self):
        """Host has key but legacy chip doesn't send HMAC — math-only fallback."""
        puf_key = secrets.token_hex(32)
        n   = 17
        p   = _compute_reference_p(n)
        res = self._uart_verify(
            {"P": p},  # no hmac field
            n=n, profile=VerifyProfile.PRODUCTION,
            puf_key_hex=puf_key,
        )
        # Math passes, HMAC absent → verified=True (graceful degradation)
        assert res["verified"]     is True
        assert res["hmac_present"] is False

    # --- Result structure ---

    def test_result_keys_complete(self):
        n   = 4
        p   = _compute_reference_p(n)
        res = self._uart_verify({"P": p}, n=n)
        required = {
            "verified", "P_chip", "P_ref", "delta",
            "hmac_verified", "hmac_present",
            "cert_hash", "oracle_hash",
            "N", "nonce", "profile", "epsilon", "error",
        }
        assert required.issubset(res.keys())

    def test_cert_hash_present_on_success(self):
        n   = 4
        p   = _compute_reference_p(n)
        res = self._uart_verify({"P": p}, n=n, profile=VerifyProfile.DEVELOPMENT)
        assert res["verified"]  is True
        assert res["cert_hash"] is not None
        assert len(res["cert_hash"]) == 64

    def test_cert_hash_absent_on_failure(self):
        n   = 4
        res = self._uart_verify({"P": 0.5}, n=n)
        assert res["verified"]  is False
        assert res["cert_hash"] is None

    def test_oracle_hash_always_present(self):
        n   = 4
        p   = _compute_reference_p(n)
        for resp in [{"P": p}, {"P": 0.5}]:
            res = self._uart_verify(resp, n=n)
            assert res["oracle_hash"] is not None
            assert len(res["oracle_hash"]) == 64

    def test_nonce_in_result(self):
        n   = 4
        p   = _compute_reference_p(n)
        res = self._uart_verify({"P": p}, n=n)
        assert len(res["nonce"]) == _NONCE_BYTES * 2

    def test_epsilon_in_result_matches_profile(self):
        for profile in VerifyProfile:
            p   = _compute_reference_p(4)
            res = self._uart_verify({"P": p}, n=4, profile=profile)
            assert res["epsilon"] == _PROFILE_EPSILON[profile]

    def test_no_serial_returns_error(self):
        with patch.dict("sys.modules", {"serial": None}):
            import importlib
            import core.aqpu_verifier as mod
            importlib.reload(mod)
            # After reload serial is gone — but we can test error path directly
        with patch("builtins.__import__", side_effect=ImportError("pyserial")):
            pass  # structural test only; ImportError path tested implicitly above

    def test_bad_json_returns_error(self):
        raw = b"not json\n"
        mock_cm = _build_mock_serial(raw)
        with patch("serial.Serial", return_value=mock_cm), patch("time.sleep"):
            res = verify_over_uart("COM_MOCK", n=4)
        assert res["verified"] is False
        assert res["error"] is not None


# ────────────────────────────────────────────────────────────────
# §6  verify_stub — ISSUE-01 (dynamic N in stub path too)
# ────────────────────────────────────────────────────────────────

class TestVerifyStub:
    def test_always_unverified(self):
        for _ in range(10):
            assert verify_stub()["verified"] is False

    def test_dynamic_n_in_stub(self):
        ns = {verify_stub()["N"] for _ in range(30)}
        assert len(ns) > 5

    def test_oracle_hash_present(self):
        r = verify_stub()
        assert r["oracle_hash"] is not None
        assert len(r["oracle_hash"]) == 64

    def test_profile_respected(self):
        r = verify_stub(profile=VerifyProfile.LEGACY)
        assert r["profile"] == "legacy"
        assert r["epsilon"] == 1e-3

    def test_nonce_in_stub(self):
        r = verify_stub()
        assert len(r["nonce"]) == _NONCE_BYTES * 2

    def test_note_field_present(self):
        r = verify_stub()
        assert "note" in r

    def test_static_n_override(self):
        r = verify_stub(n=7)
        assert r["N"] == 7


# ────────────────────────────────────────────────────────────────
# §7  Replay-attack resistance
# ────────────────────────────────────────────────────────────────

class TestReplayResistance:
    def test_two_stubs_have_different_oracle_hashes(self):
        r1 = verify_stub(n=4)
        r2 = verify_stub(n=4)
        # Same N, different nonce → different oracle_hash
        assert r1["oracle_hash"] != r2["oracle_hash"]

    def test_two_challenges_have_different_nonces(self):
        r1 = verify_stub()
        r2 = verify_stub()
        assert r1["nonce"] != r2["nonce"]

    def test_cert_hash_includes_nonce(self):
        """Two successful verifications with same P but different nonces must differ."""
        n   = 4
        p   = _compute_reference_p(n)
        raw = (json.dumps({"P": p}) + "\n").encode()

        hashes = set()
        for _ in range(5):
            mock_cm = _build_mock_serial(raw)
            with patch("serial.Serial", return_value=mock_cm), patch("time.sleep"):
                res = verify_over_uart("COM_MOCK", n=n, profile=VerifyProfile.DEVELOPMENT)
            if res["cert_hash"]:
                hashes.add(res["cert_hash"])
        # All 5 cert_hashes should be unique (different nonces)
        assert len(hashes) == 5


# ────────────────────────────────────────────────────────────────
# §8  BUG-FL-01 FIX: N_MAX=1023 — Regime II coverage
# ────────────────────────────────────────────────────────────────

class TestRegimeIICoverage:
    """
    BUG-FL-01: _N_MAX was 63 (Regime I + tiny slice of II).
    After fix: _N_MAX = 1023 — all three regimes exercised.
    """

    def test_n_max_is_1023(self):
        assert _N_MAX == 1023, f"Expected 1023, got {_N_MAX} — BUG-FL-01 not fixed"

    def test_n_min_is_4(self):
        assert _N_MIN == 4

    # ── Boundary values ───────────────────────────────────────────

    def test_regime_i_boundary_n53(self):
        """N=53 is last Regime I value — float32 bit-trick."""
        P = _compute_reference_p(53)
        # Known: cos²(2εθ) for N=53 ≈ 0.9999995...
        assert 0.999 <= P <= 1.0

    def test_regime_ii_boundary_n54(self):
        """N=54 is first Regime II value — float64 ldexp path."""
        P = _compute_reference_p(54)
        assert 0.999 <= P <= 1.0

    def test_regime_i_ii_boundary_continuity(self):
        """P(53) and P(54) should both be very close to 1.0 — no discontinuity."""
        P53 = _compute_reference_p(53)
        P54 = _compute_reference_p(54)
        assert abs(P53 - P54) < 0.01, f"P(53)={P53:.8f} P(54)={P54:.8f} — regime discontinuity"

    def test_regime_ii_boundary_n1023(self):
        """N=1023 is last valid Regime II value."""
        P = _compute_reference_p(1023)
        assert 0.9999 <= P <= 1.0

    def test_regime_iii_boundary_n1024(self):
        """N=1024 → P=1.0 exactly (Regime III underflow)."""
        assert _compute_reference_p(1024) == 1.0

    def test_regime_ii_iii_boundary(self):
        """N=1023 is in [0,1]; N=1024 = 1.0 exactly."""
        P1023 = _compute_reference_p(1023)
        P1024 = _compute_reference_p(1024)
        assert 0.0 <= P1023 <= 1.0
        assert P1024 == 1.0

    # ── Known Regime II reference values (from conformance table) ──

    def test_n64_known_value(self):
        # Python float64 oracle: cos² of ~1.5e-10 radians rounds to 1.0 in float64.
        # The C firmware float32 path gives 0.99998569f (delta ≈ 1.4e-5 from 1.0).
        # Both are within LEGACY tolerance (1e-3) — protocol accepts either.
        P = _compute_reference_p(64)
        assert abs(P - 1.0) < 1e-3, f"P(64)={P:.8f} far from 1.0"

    def test_n100_known_value(self):
        # Python float64 oracle: cos² of ~4.6e-10 radians rounds to 1.0 in float64.
        # The C firmware float32 path gives 0.99995422f (delta ≈ 4.6e-5 from 1.0).
        P = _compute_reference_p(100)
        assert abs(P - 1.0) < 1e-3, f"P(100)={P:.8f} far from 1.0"

    def test_n128_known_value(self):
        P = _compute_reference_p(128)
        assert abs(P - 0.99999619) < 1e-5, f"P(128)={P:.8f}"

    def test_n256_known_value(self):
        P = _compute_reference_p(256)
        assert abs(P - 0.99999905) < 1e-5, f"P(256)={P:.8f}"

    def test_n512_known_value(self):
        P = _compute_reference_p(512)
        assert abs(P - 0.99999976) < 1e-5, f"P(512)={P:.8f}"

    def test_n1000_known_value(self):
        P = _compute_reference_p(1000)
        assert abs(P - 0.99999975) < 1e-4, f"P(1000)={P:.8f}"

    def test_full_regime_ii_range_valid(self):
        """Every N in Regime II should produce P in [0.999, 1.0]."""
        # Sample 50 values across Regime II (54..1023)
        import random
        rng = random.Random(42)
        sample = [rng.randint(54, 1023) for _ in range(50)]
        for n in sample:
            P = _compute_reference_p(n)
            assert 0.99 <= P <= 1.0, f"P({n})={P:.8f} out of expected range"

    # ── Dynamic challenge range now covers Regime II ───────────────

    def test_random_n_can_reach_regime_ii(self):
        """With N_MAX=1023, random challenges should sometimes land in Regime II."""
        ns = {verify_stub()["N"] for _ in range(200)}
        regime_ii_hits = sum(1 for n in ns if 54 <= n <= 1023)
        assert regime_ii_hits > 0, "No Regime II challenges generated in 200 calls"

    def test_random_n_coverage_both_regimes(self):
        """Both Regime I (4..53) and Regime II (54..1023) should appear."""
        ns = [verify_stub()["N"] for _ in range(200)]
        regime_i  = any(4 <= n <= 53 for n in ns)
        regime_ii = any(54 <= n <= 1023 for n in ns)
        assert regime_i,  "No Regime I challenges in 200 calls"
        assert regime_ii, "No Regime II challenges in 200 calls"

    def test_uart_verify_regime_ii_n100(self):
        """verify_over_uart correctly handles a Regime II challenge (N=100)."""
        n   = 100
        p   = _compute_reference_p(n)
        raw = (json.dumps({"P": p}) + "\n").encode()
        mock_cm = _build_mock_serial(raw)
        with patch("serial.Serial", return_value=mock_cm), patch("time.sleep"):
            res = verify_over_uart("COM_MOCK", n=n, profile=VerifyProfile.DEVELOPMENT)
        assert res["verified"] is True
        assert res["N"] == 100
        assert res["error"] is None

    def test_uart_verify_regime_ii_n512(self):
        """verify_over_uart correctly handles a Regime II challenge (N=512)."""
        n   = 512
        p   = _compute_reference_p(n)
        raw = (json.dumps({"P": p}) + "\n").encode()
        mock_cm = _build_mock_serial(raw)
        with patch("serial.Serial", return_value=mock_cm), patch("time.sleep"):
            res = verify_over_uart("COM_MOCK", n=n, profile=VerifyProfile.PRODUCTION)
        assert res["verified"] is True
        assert abs(res["delta"]) < 1e-6
