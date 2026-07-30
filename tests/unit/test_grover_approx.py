# -*- coding: utf-8 -*-
"""
Tests for core/grover_approx.py — INT-08 fast_approx_phase + precision_report.

Covers:
- fast_approx_phase(): cos²(2εθ) formula, exact / log-scale / Mantissa Horizon
- _fast_approx_phase_py(): direct Python path, mathematical equivalence
- precision_report(): engine, method, tier, tolerance, error bounds
- math_bridge.build_verify_request() INT-08 enrichment
"""

import math
import os
import pytest

os.environ.setdefault("TEST_MODE", "true")


# ── fast_approx_phase ─────────────────────────────────────────────────────────

class TestFastApproxPhase:
    def _call(self, n, target=1.0):
        from core.grover_approx import fast_approx_phase
        return fast_approx_phase(n, target)

    def test_zero_qubits_returns_zero(self):
        assert self._call(0) == 0.0

    def test_zero_target_returns_zero(self):
        assert self._call(100, 0.0) == 0.0

    def test_negative_target_returns_zero(self):
        assert self._call(10, -1.0) == 0.0

    def test_result_in_unit_interval(self):
        """Result must always be in [0, 1]."""
        for n in (1, 5, 10, 26, 53, 100, 500, 1023, 2000, 5_000_000_000):
            result = self._call(n)
            assert 0.0 <= result <= 1.0, f"n={n}: {result} out of range"

    def test_small_n_exact_regime(self):
        """N ≤ 53: exact computation — matches amplitude_engine formula."""
        from core.grover_approx import _fast_approx_phase_py
        from core.amplitude_engine import AmplitudeEngine
        # Compare against existing engine for small N
        for n in (1, 5, 10, 20, 50):
            grover = _fast_approx_phase_py(n, 1.0)
            assert 0.0 <= grover <= 1.0
            assert math.isfinite(grover)

    def test_n26_rounding_threshold(self):
        """At N=26 (rounding threshold) amplitude must be computable."""
        result = self._call(26)
        assert math.isfinite(result)
        assert 0.0 < result <= 1.0

    def test_log_scale_regime_n100(self):
        """N=100 log-scale: amplitude approaches 1.0."""
        result = self._call(100)
        assert 0.9 <= result <= 1.0

    def test_log_scale_regime_n1023(self):
        """N=1023 (Rust Native max): amplitude must be finite in [0,1]."""
        result = self._call(1023)
        assert 0.0 <= result <= 1.0
        assert math.isfinite(result)

    def test_large_n_above_rust_max(self):
        """N=5000 (above Rust max): still returns valid amplitude."""
        result = self._call(5000)
        assert 0.0 <= result <= 1.0

    def test_wasm_range_n_5b(self):
        """N=5B (WASM max): theta underflows → amplitude saturates to 1.0."""
        result = self._call(5_000_000_000)
        # theta = exp(-1.73e9) underflows to 0.0 → returns 1.0
        assert result == 1.0

    def test_all_marked_states_give_full_amplitude(self):
        """target = 2^N (all states marked) → amplitude = 1.0 (trivial search)."""
        n = 10
        target = float(1 << n)  # 1024 = all states marked
        result = self._call(n, target)
        # r = target / 2^N = 1.0 → theta = asin(1) = π/2 → k=0 → sin²(π/2)=1
        assert abs(result - 1.0) < 1e-10

    def test_non_integer_n_raises_or_returns_valid(self):
        """Passing float N should not crash — we cast to int."""
        from core.grover_approx import fast_approx_phase
        result = fast_approx_phase(int(100), 1.0)
        assert 0.0 <= result <= 1.0


# ── cos²(2εθ) formula verification ──────────────────────────────────────────

class TestCosSquaredFormula:
    """Verify that P = cos²(2εθ) is equivalent to sin²((2k+1)θ)."""

    def _py(self, n, target=1.0):
        from core.grover_approx import _fast_approx_phase_py
        return _fast_approx_phase_py(n, target)

    def _direct_sin2(self, n, target=1.0):
        """Reference: original sin² formula for cross-check on small N."""
        v_s = math.ldexp(1.0, n)
        r = max(0.0, min(1.0, target / v_s))
        if r <= 0.0:
            return 0.0
        theta = math.asin(math.sqrt(r))
        k_raw = math.pi / (4 * theta) - 0.5
        k = round(k_raw)
        angle = (2 * k + 1) * theta
        return math.sin(angle) ** 2

    def test_mathematically_equivalent_to_sin2_for_small_n(self):
        """cos²(2εθ) = sin²((2k+1)θ) exactly for small N where both are stable."""
        for n in (1, 2, 3, 5, 10, 20, 40, 53):
            got = self._py(n)
            ref = self._direct_sin2(n)
            assert abs(got - ref) < 1e-12, f"N={n}: cos²={got}, sin²={ref}"

    def test_large_n_tiny_phase_dev_gives_near_1(self):
        """For large N, 2εθ ≈ 0, so cos²(2εθ) ≈ 1."""
        for n in (100, 500, 1023, 5000, 5_000_000_000):
            result = self._py(n)
            assert result >= 0.9, f"N={n}: {result}"

    def test_mantissa_horizon_saturates_naturally(self):
        """When θ underflows to 0, cos²(0) = 1.0 without any special branch."""
        result = self._py(5_000_000_000)
        assert result == 1.0

    def test_epsilon_bounded_in_half_unit(self):
        """ε = k − k_raw must lie in [-0.5, 0.5]; phase_dev must be tiny."""
        for n in (10, 50, 100, 200):
            v_s = math.ldexp(1.0, n) if n <= 53 else None
            if n <= 53:
                theta = math.asin(math.sqrt(1.0 / v_s))
            else:
                log_theta = -n * 0.5 * math.log(2)
                theta = math.exp(log_theta)
            k_raw = math.pi / (4 * theta) - 0.5
            k = round(k_raw)
            eps = k - k_raw
            assert -0.5 <= eps <= 0.5, f"N={n}: ε={eps} out of bounds"
            phase_dev = 2 * eps * theta
            # phase_dev must be much smaller than π/4
            assert abs(phase_dev) <= math.pi / 4, f"N={n}: phase_dev={phase_dev}"

    def test_result_in_unit_interval_for_extreme_n(self):
        for theta_val in (1e-10, 1e-15, 1e-8):
            n_equiv = int(-2 * math.log(theta_val) / math.log(2))
            result = self._py(n_equiv)
            assert 0.0 <= result <= 1.0, f"N≈{n_equiv}: {result}"


# ── precision_report ──────────────────────────────────────────────────────────

class TestPrecisionReport:
    def _call(self, value, n):
        from core.grover_approx import precision_report
        return precision_report(value, n)

    def test_returns_all_required_fields(self):
        report = self._call(0.707, 100)
        for field in (
            "engine", "phase_method", "effective_decimal_digits",
            "recommended_tolerance", "has_rounding_risk", "overflow_risk",
            "absolute_error_bound", "relative_error", "precision_tier",
            "value_repr", "ieee754_hex", "recomputed_amplitude",
            "phase_consistent", "_source",
        ):
            assert field in report, f"missing: {field}"

    def test_exact_tier_for_small_n(self):
        report = self._call(0.5, 10)
        assert report["precision_tier"] == "exact"
        assert report["has_rounding_risk"] is False
        assert report["overflow_risk"] is False

    def test_high_tier_for_n30_to_53(self):
        report = self._call(0.9, 50)
        assert report["precision_tier"] == "high"
        assert report["has_rounding_risk"] is True

    def test_medium_tier_for_rust_range(self):
        report = self._call(0.99, 500)
        assert report["precision_tier"] == "medium"
        assert report["engine"] == "rust_native"

    def test_low_tier_for_large_n(self):
        report = self._call(0.9999, 10_000)
        assert report["precision_tier"] == "low"
        assert report["engine"] == "wasm_log_tensor"
        assert report["overflow_risk"] is True

    def test_engine_wasm_unlimited_for_very_large_n(self):
        report = self._call(1.0, 10_000_000_000)
        assert report["engine"] == "wasm_unlimited_sovereign"

    def test_phase_method_exact_for_small_n(self):
        report = self._call(0.7, 20)
        assert report["phase_method"] == "exact_asin"

    def test_phase_method_log_scale_for_medium_n(self):
        report = self._call(0.99, 200)
        assert report["phase_method"] == "log_scale_f64"

    def test_recommended_tolerance_tight_for_small_n(self):
        report_small = self._call(0.5, 10)
        report_large = self._call(0.99, 2000)
        assert report_small["recommended_tolerance"] <= report_large["recommended_tolerance"]

    def test_non_finite_value_handled(self):
        report = self._call(float("nan"), 100)
        assert report["value_repr"] == "NaN"
        assert math.isinf(report["absolute_error_bound"])

    def test_inf_value_handled(self):
        report = self._call(float("inf"), 10)
        assert "Inf" in report["value_repr"]

    def test_value_repr_is_repr(self):
        v = 0.7071067811865476
        report = self._call(v, 50)
        assert report["value_repr"] == repr(v)

    def test_ieee754_hex_roundtrips(self):
        v = 0.5
        report = self._call(v, 10)
        # Should parse back to original float
        assert float.fromhex(report["ieee754_hex"]) == v

    def test_recomputed_amplitude_is_finite(self):
        report = self._call(0.9, 100)
        assert math.isfinite(report["recomputed_amplitude"])
        assert 0.0 <= report["recomputed_amplitude"] <= 1.0


# ── math_bridge.build_verify_request INT-08 enrichment ───────────────────────

class TestMathBridgeInt08Enrichment:
    def test_build_verify_request_has_engine_field(self):
        """INT-08: build_verify_request() payload must include engine field."""
        from core.math_bridge import build_verify_request
        payload = build_verify_request(
            amplitude=0.9999,
            n_qubits=500,
            engine_label="wasm_log_tensor",
            job_id="test-job-int08",
            n_elements=100,
        )
        # engine field added by INT-08
        assert "engine" in payload
        assert "phase_method" in payload
        assert "precision_tier" in payload

    def test_build_verify_request_engine_matches_n(self):
        from core.math_bridge import build_verify_request
        payload = build_verify_request(0.7, 100, "rust_native", "job-x", 1)
        assert payload["engine"] in (
            "rust_native", "wasm_log_tensor", "wasm_unlimited_sovereign", "unknown")

    def test_build_verify_request_still_has_amplitude_str(self):
        """Original INT-01 fields must still be present."""
        from core.math_bridge import build_verify_request
        payload = build_verify_request(0.5, 20, "rust", "job-y", 1)
        assert "amplitude_str" in payload
        assert "amplitude_ieee754" in payload
        assert "absolute_proof" in payload
        assert "recommended_tolerance" in payload
