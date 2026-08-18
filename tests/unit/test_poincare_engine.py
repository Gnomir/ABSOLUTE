# -*- coding: utf-8 -*-
"""
Tests for core/poincare_disk_metric.py — Production Poincaré Disk routing.

A-06 fix: replaces tests for POC poincare_engine.py (R=1-exp(-N/C)) with
tests for the production module (R = tanh(log₂(N+1)/10)).

Verifies:
- hyperbolic_radius: tanh formula, range [0,1), monotone, known boundaries
- hyperbolic_distance: 0 same point, symmetric, grows near boundary
- proximity_to_horizon: equals hyperbolic_radius
- regime_classification: exact/log_scalar/hyperbolic/event_horizon zones
- get_scaling_factor: ≥1, grows with N, capped at 1e15
"""

import math
import pytest

from core.poincare_disk_metric import PoincareDiskMetric


@pytest.fixture()
def metric():
    return PoincareDiskMetric()


# ── hyperbolic_radius ─────────────────────────────────────────────────────────

class TestHyperbolicRadius:
    def test_zero_n_gives_zero(self, metric):
        assert metric.hyperbolic_radius(0) == 0.0

    def test_returns_float(self, metric):
        assert isinstance(metric.hyperbolic_radius(100), float)

    def test_strictly_in_range(self, metric):
        for n in [1, 53, 100, 1023, 5_000_000_000]:
            R = metric.hyperbolic_radius(n)
            assert 0.0 <= R < 1.0, f"R={R} out of [0,1) for N={n}"

    def test_monotone_increasing(self, metric):
        ns = [1, 10, 53, 100, 1_023, 10_000, 5_000_000_000]
        radii = [metric.hyperbolic_radius(n) for n in ns]
        for i in range(len(radii) - 1):
            assert radii[i] < radii[i + 1], f"Non-monotone at index {i}"

    def test_known_rust_native_boundary(self, metric):
        # R(105) ≈ 0.588 — RUST_NATIVE boundary per docstring
        R = metric.hyperbolic_radius(105)
        assert abs(R - 0.588) < 0.002

    def test_known_asymptotic_crossover(self, metric):
        # R(1023) ≈ 0.762 — ASYMPTOTIC_CROSSOVER boundary per docstring
        R = metric.hyperbolic_radius(1023)
        assert abs(R - 0.762) < 0.002

    def test_known_wasm_log_tensor_boundary(self, metric):
        # R(5×10⁹) ≈ 0.997 — deep WASM_LOG_TENSOR per docstring
        R = metric.hyperbolic_radius(5_000_000_000)
        assert abs(R - 0.997) < 0.002

    def test_large_n_approaches_one(self, metric):
        R = metric.hyperbolic_radius(10_000_000_000)
        assert R > 0.997

    def test_formula_tanh_log2(self, metric):
        # Verify exact formula: tanh(log₂(N+1) / LOG_SCALE)
        for N in [1, 10, 100, 1023]:
            expected = math.tanh(math.log2(N + 1) / metric.LOG_SCALE)
            assert abs(metric.hyperbolic_radius(N) - expected) < 1e-12

    def test_caching_returns_same_value(self, metric):
        r1 = metric.hyperbolic_radius(512)
        r2 = metric.hyperbolic_radius(512)
        assert r1 == r2


# ── hyperbolic_distance ───────────────────────────────────────────────────────

class TestHyperbolicDistance:
    def test_same_n_zero_distance(self, metric):
        assert metric.hyperbolic_distance(100, 100) == pytest.approx(0.0, abs=1e-10)

    def test_distance_positive(self, metric):
        d = metric.hyperbolic_distance(100, 10_000)
        assert d > 0.0

    def test_distance_symmetric(self, metric):
        d1 = metric.hyperbolic_distance(100, 1000)
        d2 = metric.hyperbolic_distance(1000, 100)
        assert d1 == pytest.approx(d2, rel=1e-10)

    def test_distance_grows_with_separation(self, metric):
        d_small = metric.hyperbolic_distance(100, 200)
        d_large = metric.hyperbolic_distance(100, 1_000_000)
        assert d_large > d_small

    def test_n0_to_n1_positive(self, metric):
        assert metric.hyperbolic_distance(0, 1) > 0.0

    def test_zero_to_large_grows(self, metric):
        d_near = metric.hyperbolic_distance(0, 10)
        d_far = metric.hyperbolic_distance(0, 10_000_000)
        assert d_far > d_near


# ── proximity_to_horizon ──────────────────────────────────────────────────────

class TestProximityToHorizon:
    def test_equals_hyperbolic_radius(self, metric):
        for N in [1, 100, 1023, 10_000]:
            assert metric.proximity_to_horizon(N) == metric.hyperbolic_radius(N)

    def test_zero_for_zero_n(self, metric):
        assert metric.proximity_to_horizon(0) == 0.0

    def test_large_n_approaches_one(self, metric):
        # R(10^10) = tanh(log2(10^10+1)/10) = tanh(3.322) ≈ 0.9974
        assert metric.proximity_to_horizon(10_000_000_000) > 0.997


# ── regime_classification ─────────────────────────────────────────────────────

class TestRegimeClassification:
    # 2026-08-16 fix: these 6 assertions expected a regime-name vocabulary
    # ("exact"/"log_scalar"/"hyperbolic"/"event_horizon") that
    # regime_classification() has never actually returned -- the real
    # implementation (poincare_disk_metric.py:164-188) returns the Paper 09
    # Tier 1-4 names ("rust_native"/"asymptotic"/"wasm_log_scalar"/
    # "wasm_unlimited"), matching its own docstring. Root-caused by reading
    # the real source, not the stale test assertions: corrected here to
    # match production behavior rather than changing production to match an
    # imagined vocabulary that was never implemented.
    def test_exact_regime_small_n(self, metric):
        regime, _ = metric.regime_classification(1)
        assert regime == "rust_native"

    def test_exact_regime_n53(self, metric):
        regime, _ = metric.regime_classification(53)
        assert regime == "rust_native"

    def test_log_scalar_regime(self, metric):
        # N=200 → R≈0.72, 107 ≤ N ≤ 1023 → "asymptotic" tier
        regime, _ = metric.regime_classification(200)
        assert regime == "asymptotic"

    def test_log_scalar_includes_n1023(self, metric):
        # R(1023) ≈ 0.762 is the asymptotic/wasm_log_scalar boundary itself
        regime, _ = metric.regime_classification(1023)
        assert regime in ("asymptotic", "wasm_log_scalar")

    def test_hyperbolic_regime_n2000(self, metric):
        # N=2000 → just past the N<=1023 cutoff → wasm_log_scalar tier
        regime, _ = metric.regime_classification(2000)
        assert regime == "wasm_log_scalar"

    def test_event_horizon_large_n(self, metric):
        # N > 5e9 → wasm_unlimited tier (R ≥ 0.996829)
        regime, _ = metric.regime_classification(1_000_000_000_000)
        assert regime == "wasm_unlimited"

    def test_returns_tuple(self, metric):
        result = metric.regime_classification(100)
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_confidence_in_range(self, metric):
        for N in [1, 100, 1023, 10_000, 1_000_000]:
            _, confidence = metric.regime_classification(N)
            assert 0.0 <= confidence <= 1.0, f"confidence={confidence} for N={N}"

    def test_exact_regime_confidence_positive(self, metric):
        _, confidence = metric.regime_classification(10)
        assert confidence > 0.0


# ── get_scaling_factor ────────────────────────────────────────────────────────

class TestGetScalingFactor:
    def test_n0_gives_one(self, metric):
        # R(0)=0 → 1/(1-0) = 1.0
        assert metric.get_scaling_factor(0) == pytest.approx(1.0, rel=1e-10)

    def test_scaling_ge_one(self, metric):
        for N in [1, 100, 1023, 10_000]:
            assert metric.get_scaling_factor(N) >= 1.0

    def test_scaling_grows_with_n(self, metric):
        s1 = metric.get_scaling_factor(100)
        s2 = metric.get_scaling_factor(100_000)
        assert s2 > s1

    def test_very_large_n_capped(self, metric):
        # R → 1 would give infinite scale; capped at 1e15
        s = metric.get_scaling_factor(10_000_000_000)
        assert s <= 1e15

    def test_log_scale_constant(self, metric):
        assert metric.LOG_SCALE == 10.0
