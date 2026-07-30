# -*- coding: utf-8 -*-
"""
Tests for core/math_bridge.py — INT-01 boundary layer.

Verifies the float64 → string → Decimal transport contract:
- No Decimal in A.B.S.O.L.U.T.E. domain
- No numpy in holomisha domain
- repr() round-trip guarantee
- SHA-256 proof chain
- precision_report correctness
"""

import hashlib
import math
import struct

import pytest


# ── Import target ─────────────────────────────────────────────────────────────

from core.math_bridge import (
    float_to_transport_str,
    float_to_ieee754_hex,
    transport_str_to_float,
    compute_proof,
    precision_report,
    build_verify_request,
    parse_verify_response,
    F64_DECIMAL_TOLERANCE,
    FLOAT64_ROUNDING_THRESHOLD_QUBITS,
    # Phase 10-D
    xxh3_canonical,
    batch_merkle_root,
    _k_star_from_n,
    _eps_q31_from_n,
)


# ── float_to_transport_str ────────────────────────────────────────────────────

class TestFloatToTransportStr:
    def test_normal_values_round_trip(self):
        for v in (0.0, 0.1, 0.5, 1.0, 0.123456789012345, 1e-15, 1e15):
            s = float_to_transport_str(v)
            assert float(s) == v, f"round-trip failed for {v!r}"

    def test_nan_returns_nan_string(self):
        assert float_to_transport_str(float("nan")) == "NaN"

    def test_positive_inf(self):
        assert float_to_transport_str(float("inf")) == "Inf"

    def test_negative_inf(self):
        assert float_to_transport_str(float("-inf")) == "-Inf"

    def test_uses_repr_semantics(self):
        # repr(0.1) should be "0.1" in Python 3.1+ (shortest round-trip string)
        assert float_to_transport_str(0.1) == repr(0.1)

    def test_zero(self):
        s = float_to_transport_str(0.0)
        assert float(s) == 0.0

    def test_very_small(self):
        v = 1.23e-300
        assert float(float_to_transport_str(v)) == v

    def test_negative(self):
        v = -0.7654321
        s = float_to_transport_str(v)
        assert float(s) == v


# ── float_to_ieee754_hex ──────────────────────────────────────────────────────

class TestFloatToIEEE754Hex:
    def test_known_value(self):
        # 1.0 in IEEE 754 double = 0x3FF0000000000000
        assert float_to_ieee754_hex(1.0) == "3ff0000000000000"

    def test_zero(self):
        assert float_to_ieee754_hex(0.0) == "0000000000000000"

    def test_round_trip_via_struct(self):
        for v in (0.5, -1.5, 1.23456789e10):
            hex_s = float_to_ieee754_hex(v)
            recovered = struct.unpack(">d", bytes.fromhex(hex_s))[0]
            assert recovered == v

    def test_hex_length(self):
        assert len(float_to_ieee754_hex(0.1)) == 16  # 8 bytes = 16 hex chars


# ── transport_str_to_float ───────────────────────────────────────────────────

class TestTransportStrToFloat:
    def test_valid_strings(self):
        for v in (0.0, 0.5, 1.0, 1e-10, -3.14):
            assert transport_str_to_float(repr(v)) == v

    def test_nan_returns_none(self):
        assert transport_str_to_float("NaN") is None

    def test_inf_returns_none(self):
        assert transport_str_to_float("Inf") is None

    def test_garbage_returns_none(self):
        assert transport_str_to_float("not_a_float") is None

    def test_empty_returns_none(self):
        assert transport_str_to_float("") is None


# ── compute_proof ─────────────────────────────────────────────────────────────

class TestComputeProof:
    def test_returns_64_hex_chars(self):
        proof = compute_proof(0.5, 100, "rust_native", "job-abc")
        assert len(proof) == 64
        assert all(c in "0123456789abcdef" for c in proof)

    def test_deterministic(self):
        p1 = compute_proof(0.5, 100, "rust_native", "job-abc")
        p2 = compute_proof(0.5, 100, "rust_native", "job-abc")
        assert p1 == p2

    def test_changes_with_amplitude(self):
        p1 = compute_proof(0.5,  100, "rust_native", "job-abc")
        p2 = compute_proof(0.51, 100, "rust_native", "job-abc")
        assert p1 != p2

    def test_changes_with_qubits(self):
        p1 = compute_proof(0.5, 100, "rust_native", "job-abc")
        p2 = compute_proof(0.5, 101, "rust_native", "job-abc")
        assert p1 != p2

    def test_changes_with_engine(self):
        p1 = compute_proof(0.5, 100, "rust_native",   "job-abc")
        p2 = compute_proof(0.5, 100, "wasm_log_tensor", "job-abc")
        assert p1 != p2

    def test_manual_sha256(self):
        amplitude = 0.9876
        n_qubits = 512
        engine = "wasm_log_tensor"
        job_id = "test-job-001"
        canonical = repr(amplitude)
        payload = f"{canonical}|{n_qubits}|{engine}|{job_id}"
        expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        assert compute_proof(amplitude, n_qubits, engine, job_id) == expected

    def test_empty_job_id(self):
        proof = compute_proof(0.5, 100, "rust_native", "")
        assert len(proof) == 64


# ── precision_report ─────────────────────────────────────────────────────────

class TestPrecisionReport:
    def test_normal_range_tolerance(self):
        r = precision_report(0.7, 10)
        assert r["recommended_tolerance"] == F64_DECIMAL_TOLERANCE
        assert r["has_rounding_risk"] is False
        assert r["safe_decimal_digits"] == 15

    def test_large_n_rounding_risk(self):
        r = precision_report(1.0, FLOAT64_ROUNDING_THRESHOLD_QUBITS * 2)
        assert r["has_rounding_risk"] is True
        assert r["recommended_tolerance"] == 1e-6

    def test_near_zero_value(self):
        r = precision_report(1e-11, 10)
        assert r["recommended_tolerance"] == 1e-6

    def test_non_finite_value(self):
        r = precision_report(float("nan"), 10)
        assert r["has_rounding_risk"] is True
        assert r["recommended_tolerance"] == 1.0

    def test_value_repr_in_report(self):
        v = 0.12345
        r = precision_report(v, 10)
        assert r["value_repr"] == repr(v)

    def test_ieee754_hex_in_report(self):
        v = 0.5
        r = precision_report(v, 10)
        assert r["ieee754_hex"] == "3fe0000000000000"


# ── build_verify_request ──────────────────────────────────────────────────────

class TestBuildVerifyRequest:
    def _make(self, amplitude=0.75, qubits=200, engine="rust_native",
              job_id="j1", n_elements=1000):
        return build_verify_request(amplitude, qubits, engine, job_id, n_elements)

    def test_keys_present(self):
        r = self._make()
        for key in ("amplitude_str", "amplitude_ieee754", "n_qubits",
                    "engine_label", "job_id", "n_elements",
                    "recommended_tolerance", "has_rounding_risk", "absolute_proof"):
            assert key in r, f"missing key: {key}"

    def test_amplitude_str_round_trips(self):
        amp = 0.9876543210987654
        r = self._make(amplitude=amp)
        assert float(r["amplitude_str"]) == amp

    def test_absolute_proof_matches_compute_proof(self):
        amp = 0.5
        r = build_verify_request(amp, 100, "rust_native", "job-x", 10)
        expected = compute_proof(amp, 100, "rust_native", "job-x")
        assert r["absolute_proof"] == expected

    def test_no_decimal_object_in_output(self):
        r = self._make()
        from decimal import Decimal
        def check(v):
            assert not isinstance(v, Decimal), f"Decimal leaked: {v!r}"
        for v in r.values():
            check(v)

    def test_no_numpy_in_output(self):
        r = self._make()
        try:
            import numpy as np
        except ImportError:
            return  # numpy not present — pass
        for v in r.values():
            assert not isinstance(v, np.ndarray)
            assert not isinstance(v, np.floating)


# ── parse_verify_response ─────────────────────────────────────────────────────

class TestParseVerifyResponse:
    def test_normal(self):
        resp = {"verified": True, "verification_proof": "abc123", "certainty": 0.99}
        verified, cert, certainty = parse_verify_response(resp)
        assert verified is True
        assert cert == "abc123"
        assert certainty == 0.99

    def test_defaults_on_missing(self):
        verified, cert, certainty = parse_verify_response({})
        assert verified is False
        assert cert == ""
        assert certainty == 0.0

    def test_verified_false(self):
        resp = {"verified": False, "verification_proof": "x", "certainty": 0.5}
        verified, _, certainty = parse_verify_response(resp)
        assert verified is False
        assert certainty == 0.5


# ── Phase 10-D: xxHash + Merkle + k_star + eps_q31 ───────────────────────────

class TestKStarEpsQ31:
    """Arch-independent canonical integer parameters."""

    def test_k_star_positive(self):
        # For any valid N, k* should be a non-negative integer
        for n in [1, 4, 10, 50, 100, 500, 1000]:
            k = _k_star_from_n(n)
            assert isinstance(k, int)
            assert k >= 0, f"k_star negative for N={n}"

    def test_k_star_zero_input(self):
        assert _k_star_from_n(0) == 0

    def test_k_star_grows_with_n(self):
        # Grover requires more iterations for larger search spaces
        k4  = _k_star_from_n(4)
        k10 = _k_star_from_n(10)
        k50 = _k_star_from_n(50)
        assert k4 < k10 < k50

    def test_eps_q31_range(self):
        # ε ∈ [-0.5, 0.5] → eps_q31 ∈ [-2^30, 2^30]
        limit = 2 ** 30
        for n in [4, 10, 50, 100, 500]:
            e = _eps_q31_from_n(n)
            assert isinstance(e, int)
            assert -limit <= e <= limit, f"eps_q31={e} out of range for N={n}"

    def test_eps_q31_reproducible(self):
        # Must give same result on repeated calls (deterministic)
        for n in [7, 42, 100]:
            assert _eps_q31_from_n(n) == _eps_q31_from_n(n)


class TestXXH3Canonical:
    """xxh3_64 or SHA-256 fallback — arch-independent."""

    def test_returns_hex_string(self):
        h = xxh3_canonical(100, 45, 134217728)
        assert isinstance(h, str)
        assert len(h) == 16  # 64-bit hash → 16 hex chars

    def test_deterministic(self):
        h1 = xxh3_canonical(100, 45, 0)
        h2 = xxh3_canonical(100, 45, 0)
        assert h1 == h2

    def test_different_params_different_hash(self):
        h1 = xxh3_canonical(100, 45, 0)
        h2 = xxh3_canonical(200, 45, 0)
        h3 = xxh3_canonical(100, 46, 0)
        h4 = xxh3_canonical(100, 45, 1)
        assert len({h1, h2, h3, h4}) == 4  # all different

    def test_build_verify_request_has_canonical_fields(self):
        r = build_verify_request(0.9, 100, "rust_native", "job-1", 10)
        assert "k_star"         in r
        assert "eps_q31"        in r
        assert "xxh3_canonical" in r
        assert isinstance(r["k_star"],  int)
        assert isinstance(r["eps_q31"], int)
        assert len(r["xxh3_canonical"]) == 16


class TestBatchMerkleRoot:
    """O(log n) batch verification."""

    def _item(self, n):
        return {
            "n_qubits": n,
            "k_star":   _k_star_from_n(n),
            "eps_q31":  _eps_q31_from_n(n),
        }

    def test_empty_batch(self):
        root = batch_merkle_root([])
        assert isinstance(root, str)
        assert len(root) == 64  # SHA-256

    def test_single_item(self):
        root = batch_merkle_root([self._item(100)])
        assert len(root) == 64

    def test_batch_deterministic(self):
        items = [self._item(n) for n in [10, 50, 100, 500]]
        r1 = batch_merkle_root(items)
        r2 = batch_merkle_root(items)
        assert r1 == r2

    def test_different_order_different_root(self):
        items  = [self._item(n) for n in [10, 50, 100]]
        items2 = [self._item(n) for n in [100, 50, 10]]
        assert batch_merkle_root(items) != batch_merkle_root(items2)

    def test_root_changes_on_item_change(self):
        items  = [self._item(10), self._item(50)]
        items2 = [self._item(10), self._item(51)]  # different N
        assert batch_merkle_root(items) != batch_merkle_root(items2)

    def test_power_of_two_batch(self):
        items = [self._item(n) for n in [4, 8, 16, 32]]
        root = batch_merkle_root(items)
        assert len(root) == 64

    def test_odd_batch_size(self):
        # Odd number: last leaf duplicated → should not crash
        items = [self._item(n) for n in [10, 50, 100]]
        root = batch_merkle_root(items)
        assert len(root) == 64
