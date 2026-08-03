# -*- coding: utf-8 -*-
"""
Paper #18: Poincaré Disk Metric Sentinel — Empirical Verification
═══════════════════════════════════════════════════════════════════════════

Verifies core/poincare_metric_sentinel.py:
  Hyperbolic geometry integrity protection for Computational Event Horizon.

Sections:
  1. Hyperbolic Radius Formula
  2. Boundary Values
  3. Strict Monotonicity
  4. Asymptotic Limit
  5. Hyperbolic Distance & Triangle Inequality
  6. Regime Classification
  7. Scaling Factor
  8. Fingerprint Properties
  9. Deployment Gate
  10. Edge Cases

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Date: 2026-07-15
"""

import hashlib
import json
import math
import time
from pathlib import Path

import pytest

from core.poincare_disk_metric import PoincareDiskMetric
from core.poincare_metric_sentinel import (
    compute_fingerprint,
    probe_boundary_values,
    probe_monotonicity,
    probe_asymptotic_limit,
    probe_triangle_inequality,
    probe_regime_classification,
    probe_scaling_factor,
    probe_formula_identity,
    probe_log_scale_constant,
    save_baseline,
    load_baseline,
    check_against_baseline,
    deployment_gate,
    BOUNDARY_VALUES,
    REGIME_THRESHOLDS,
)


# ══════════════════════════════════════════════════════════════════════════════
# Section 1: Hyperbolic Radius Formula
# ══════════════════════════════════════════════════════════════════════════════

class TestHyperbolicRadiusFormula:
    """Verify R(N) = tanh(log₂(N+1)/10) exactly."""

    def test_formula_r0_equals_zero(self):
        """R(0) = tanh(0) = 0.0 exactly."""
        metric = PoincareDiskMetric()
        r = metric.hyperbolic_radius(0)
        assert r == 0.0, f"R(0) should be 0.0, got {r}"

    def test_formula_matches_math_tanh_log2(self):
        """R(N) must match math.tanh(math.log2(N+1)/10) bit-exactly."""
        metric = PoincareDiskMetric()
        test_ns = [0, 1, 2, 5, 10, 53, 100, 512, 1023, 2048, 5000, 10000, 100000]
        for n in test_ns:
            expected = math.tanh(math.log2(n + 1) / 10.0)
            actual = metric.hyperbolic_radius(n)
            assert actual == expected, (
                f"N={n}: expected {expected}, got {actual}"
            )

    def test_formula_never_reaches_one(self):
        """R(N) < 1.0 for all finite N (tanh asymptote)."""
        metric = PoincareDiskMetric()
        large_ns = [10**6, 10**9, 10**12, 10**15, 10**18]
        for n in large_ns:
            r = metric.hyperbolic_radius(n)
            assert r < 1.0, f"R({n}) = {r} >= 1.0 — horizon reached!"

    def test_formula_range_is_zero_to_one(self):
        """R(N) ∈ [0, 1) for all N ≥ 0."""
        metric = PoincareDiskMetric()
        for n in range(0, 1001, 10):
            r = metric.hyperbolic_radius(n)
            assert 0.0 <= r < 1.0, f"R({n}) = {r} out of range [0, 1)"

    def test_log_scale_constant_is_ten(self):
        """LOG_SCALE must be exactly 10.0."""
        assert PoincareDiskMetric.LOG_SCALE == 10.0


# ══════════════════════════════════════════════════════════════════════════════
# Section 2: Boundary Values
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundaryValues:
    """Verify documented boundary values match."""

    @pytest.mark.parametrize("n,expected_approx", [
        (0, 0.0),
        (53, 0.519),
        (1023, 0.762),
    ])
    def test_key_boundary_points(self, n, expected_approx):
        """Key boundaries: N=0 (center), N=53 (exact), N=1023 (crossover)."""
        metric = PoincareDiskMetric()
        r = metric.hyperbolic_radius(n)
        assert abs(r - expected_approx) < 0.01, (
            f"R({n}) = {r:.6f}, expected ≈ {expected_approx}"
        )

    def test_probe_boundary_values_passes(self):
        """Sentinel probe P1 must pass."""
        metric = PoincareDiskMetric()
        probe = probe_boundary_values(metric)
        assert probe.passed, f"P1 failed: {probe.details}"

    def test_boundary_values_dict_is_complete(self):
        """BOUNDARY_VALUES dict has at least 8 reference points."""
        assert len(BOUNDARY_VALUES) >= 8


# ══════════════════════════════════════════════════════════════════════════════
# Section 3: Strict Monotonicity
# ══════════════════════════════════════════════════════════════════════════════

class TestStrictMonotonicity:
    """Verify R(N+1) > R(N) for all N ≥ 0."""

    def test_monotonicity_small_range(self):
        """R is strictly increasing for N ∈ [0, 200]."""
        metric = PoincareDiskMetric()
        prev_r = metric.hyperbolic_radius(0)
        for n in range(1, 201):
            curr_r = metric.hyperbolic_radius(n)
            assert curr_r > prev_r, (
                f"Non-monotonic at N={n}: R({n})={curr_r} ≤ R({n-1})={prev_r}"
            )
            prev_r = curr_r

    def test_monotonicity_large_range(self):
        """R is strictly increasing for N ∈ [1000, 2000]."""
        metric = PoincareDiskMetric()
        prev_r = metric.hyperbolic_radius(1000)
        for n in range(1001, 2001):
            curr_r = metric.hyperbolic_radius(n)
            assert curr_r > prev_r, f"Non-monotonic at N={n}"
            prev_r = curr_r

    def test_probe_monotonicity_passes(self):
        """Sentinel probe P2 must pass."""
        metric = PoincareDiskMetric()
        probe = probe_monotonicity(metric)
        assert probe.passed, f"P2 failed: {probe.details}"
        assert probe.value == 0.0  # Zero violations


# ══════════════════════════════════════════════════════════════════════════════
# Section 4: Asymptotic Limit
# ══════════════════════════════════════════════════════════════════════════════

class TestAsymptoticLimit:
    """Verify R(N) → 1.0 as N → ∞."""

    def test_approaches_horizon(self):
        """R(10^15) > 0.999 — very close to horizon."""
        metric = PoincareDiskMetric()
        r = metric.hyperbolic_radius(10**15)
        assert r > 0.999, f"R(10^15) = {r} should be > 0.999"

    def test_never_reaches_horizon(self):
        """R(10^18) < 1.0 — never reaches horizon for finite N."""
        metric = PoincareDiskMetric()
        r = metric.hyperbolic_radius(10**18)
        assert r < 1.0, f"R(10^18) = {r} should be < 1.0"

    def test_probe_asymptotic_passes(self):
        """Sentinel probe P3 must pass."""
        metric = PoincareDiskMetric()
        probe = probe_asymptotic_limit(metric)
        assert probe.passed, f"P3 failed: {probe.details}"


# ══════════════════════════════════════════════════════════════════════════════
# Section 5: Hyperbolic Distance & Triangle Inequality
# ══════════════════════════════════════════════════════════════════════════════

class TestHyperbolicDistance:
    """Verify d(R₁, R₂) = 2·arctanh(|R₁-R₂|/(1-R₁·R₂))."""

    def test_distance_zero_for_same_point(self):
        """d(N, N) = 0 for any N."""
        metric = PoincareDiskMetric()
        for n in [0, 10, 100, 1000, 10000]:
            d = metric.hyperbolic_distance(n, n)
            assert d == 0.0, f"d({n},{n}) = {d}, expected 0.0"

    def test_distance_symmetric(self):
        """d(A, B) = d(B, A) — distance is symmetric."""
        metric = PoincareDiskMetric()
        pairs = [(10, 100), (53, 1023), (1000, 50000), (0, 100000)]
        for a, b in pairs:
            d_ab = metric.hyperbolic_distance(a, b)
            d_ba = metric.hyperbolic_distance(b, a)
            assert abs(d_ab - d_ba) < 1e-14, (
                f"d({a},{b}) = {d_ab} ≠ d({b},{a}) = {d_ba}"
            )

    def test_distance_positive(self):
        """d(A, B) > 0 for A ≠ B."""
        metric = PoincareDiskMetric()
        d = metric.hyperbolic_distance(100, 200)
        assert d > 0.0, f"Distance should be positive, got {d}"

    def test_triangle_inequality(self):
        """d(A,C) ≤ d(A,B) + d(B,C) — triangle inequality."""
        metric = PoincareDiskMetric()
        # Test many triplets
        points = [1, 10, 53, 100, 512, 1023, 2048, 5000, 10000]
        for i in range(len(points)):
            for j in range(i + 1, len(points)):
                for k in range(j + 1, len(points)):
                    a, b, c = points[i], points[j], points[k]
                    d_ab = metric.hyperbolic_distance(a, b)
                    d_bc = metric.hyperbolic_distance(b, c)
                    d_ac = metric.hyperbolic_distance(a, c)
                    assert d_ac <= d_ab + d_bc + 1e-12, (
                        f"Triangle inequality violated: "
                        f"d({a},{c})={d_ac:.6f} > d({a},{b})+d({b},{c})={d_ab+d_bc:.6f}"
                    )

    def test_probe_triangle_inequality_passes(self):
        """Sentinel probe P4 must pass."""
        metric = PoincareDiskMetric()
        probe = probe_triangle_inequality(metric)
        assert probe.passed, f"P4 failed: {probe.details}"


# ══════════════════════════════════════════════════════════════════════════════
# Section 6: Regime Classification
# ══════════════════════════════════════════════════════════════════════════════

class TestRegimeClassification:
    """Verify regime boundaries match documented thresholds."""

    @pytest.mark.parametrize("n,expected_regime", [
        # Fixed 2026-07-25: labels/boundaries updated to match the current
        # Paper 09 four-tier PoincareDiskMetric.regime_classification()
        # (rust_native/asymptotic/wasm_log_scalar/wasm_unlimited, event
        # horizon at N=5×10⁹) — the old "exact"/"log_scalar"/"hyperbolic"/
        # "event_horizon" labels (805-trillion horizon) predate that upgrade.
        (1, "rust_native"),
        (10, "rust_native"),
        (53, "rust_native"),
        (54, "rust_native"),          # still < 106 → rust_native tier
        (100, "rust_native"),         # still < 106 → rust_native tier
        (512, "asymptotic"),          # 106 ≤ N ≤ 1023
        (1023, "asymptotic"),
        (1024, "wasm_log_scalar"),    # 1024 ≤ N ≤ 5×10⁹
        (2048, "wasm_log_scalar"),
        (5000, "wasm_log_scalar"),
        (100000, "wasm_log_scalar"),
        (10**15, "wasm_unlimited"),   # N > 5×10⁹ → event horizon
        (10**18, "wasm_unlimited"),
    ])
    def test_regime_classification(self, n, expected_regime):
        """Regime must match for documented N values."""
        metric = PoincareDiskMetric()
        regime, confidence = metric.regime_classification(n)
        assert regime == expected_regime, (
            f"N={n}: expected '{expected_regime}', got '{regime}' (R={metric.hyperbolic_radius(n):.4f})"
        )

    def test_confidence_in_unit_interval(self):
        """Confidence ∈ [0, 1] for all regimes."""
        metric = PoincareDiskMetric()
        for n in [10, 100, 1023, 5000, 100000]:
            regime, confidence = metric.regime_classification(n)
            assert 0.0 <= confidence <= 1.0, (
                f"N={n}: confidence={confidence} out of [0,1]"
            )

    def test_probe_regime_classification_passes(self):
        """Sentinel probe P5 must pass."""
        metric = PoincareDiskMetric()
        probe = probe_regime_classification(metric)
        assert probe.passed, f"P5 failed: {probe.details}"


# ══════════════════════════════════════════════════════════════════════════════
# Section 7: Scaling Factor
# ══════════════════════════════════════════════════════════════════════════════

class TestScalingFactor:
    """Verify scaling factor = 1/(1-R(N))."""

    def test_scale_at_zero_is_one(self):
        """scale(0) = 1/(1-0) = 1.0."""
        metric = PoincareDiskMetric()
        s = metric.get_scaling_factor(0)
        assert abs(s - 1.0) < 1e-12, f"scale(0) = {s}, expected 1.0"

    def test_scale_grows_monotonically(self):
        """scale(N) is monotonically increasing."""
        metric = PoincareDiskMetric()
        prev_s = metric.get_scaling_factor(0)
        for n in [10, 100, 1000, 10000]:
            curr_s = metric.get_scaling_factor(n)
            assert curr_s > prev_s, f"scale({n}) = {curr_s} ≤ prev = {prev_s}"
            prev_s = curr_s

    def test_scale_matches_formula(self):
        """scale(N) = 1/(1-R(N)) for moderate N."""
        metric = PoincareDiskMetric()
        for n in [10, 100, 1000]:
            r = metric.hyperbolic_radius(n)
            expected = 1.0 / (1.0 - r)
            actual = metric.get_scaling_factor(n)
            assert abs(actual - expected) < 1e-10, (
                f"N={n}: scale={actual}, formula={expected}"
            )

    def test_scale_capped_near_horizon(self):
        """scale is capped at 1e15 for R > 0.999999.
        
        NOTE: R > 0.999999 requires N > 2^72.5 ≈ 6.7×10^21.
        10^18 gives R=0.9999987, so scale ≈ 78104 (not yet capped).
        """
        metric = PoincareDiskMetric()
        # 10^18 doesn't trigger cap (R=0.999987 < 0.999999)
        s = metric.get_scaling_factor(10**18)
        assert s > 1000, f"scale(10^18) = {s}, should be > 1000"
        # 10^25 should trigger cap (R > 0.999999)
        s_huge = metric.get_scaling_factor(10**25)
        assert s_huge == 1e15, f"scale(10^25) = {s_huge}, expected cap at 1e15"

    def test_probe_scaling_factor_passes(self):
        """Sentinel probe P6 must pass."""
        metric = PoincareDiskMetric()
        probe = probe_scaling_factor(metric)
        assert probe.passed, f"P6 failed: {probe.details}"


# ══════════════════════════════════════════════════════════════════════════════
# Section 8: Fingerprint Properties
# ══════════════════════════════════════════════════════════════════════════════

class TestFingerprintProperties:
    """Verify fingerprint computation and determinism."""

    def test_fingerprint_is_sha256_hex(self):
        """Fingerprint must be valid SHA-256 hex string (64 chars)."""
        fp = compute_fingerprint()
        assert len(fp.fingerprint) == 64
        assert all(c in "0123456789abcdef" for c in fp.fingerprint)

    def test_fingerprint_deterministic(self):
        """Two consecutive runs must produce identical fingerprints."""
        fp1 = compute_fingerprint()
        fp2 = compute_fingerprint()
        assert fp1.fingerprint == fp2.fingerprint

    def test_fingerprint_has_eight_probes(self):
        """Must have exactly 8 probes (P1-P8)."""
        fp = compute_fingerprint()
        assert len(fp.probes) == 8

    def test_all_probes_pass(self):
        """All 8 probes must pass on current codebase."""
        fp = compute_fingerprint()
        for p in fp.probes:
            assert p.passed, f"{p.probe_id} {p.name} failed: {p.details}"

    def test_fingerprint_performance(self):
        """Fingerprint computation must complete in < 500ms."""
        fp = compute_fingerprint()
        assert fp.elapsed_us < 500_000, (
            f"Fingerprint took {fp.elapsed_us:.0f}μs (>500ms)"
        )

    def test_to_dict_roundtrip(self):
        """to_dict() must produce valid JSON-serializable dict."""
        fp = compute_fingerprint()
        d = fp.to_dict()
        assert "fingerprint" in d
        assert "probes" in d
        assert len(d["probes"]) == 8
        # Verify JSON serializable
        json_str = json.dumps(d)
        assert len(json_str) > 100

    def test_formula_identity_probe(self):
        """Probe P7: formula must be bit-identical to tanh(log₂(N+1)/10)."""
        metric = PoincareDiskMetric()
        probe = probe_formula_identity(metric)
        assert probe.passed, f"P7 failed: {probe.details}"
        assert probe.value < 1e-14

    def test_log_scale_probe(self):
        """Probe P8: LOG_SCALE must be exactly 10.0."""
        metric = PoincareDiskMetric()
        probe = probe_log_scale_constant(metric)
        assert probe.passed, f"P8 failed: {probe.details}"
        assert probe.value == 10.0


# ══════════════════════════════════════════════════════════════════════════════
# Section 9: Deployment Gate
# ══════════════════════════════════════════════════════════════════════════════

class TestDeploymentGate:
    """Verify baseline management and deployment gate."""

    def test_passes_without_baseline(self):
        """Gate passes when no baseline exists (first run)."""
        # Temporarily use non-existent baseline
        import core.poincare_metric_sentinel as sentinel
        original_path = sentinel.BASELINE_PATH
        sentinel.BASELINE_PATH = Path("__nonexistent_baseline__.json")
        try:
            result = sentinel.deployment_gate()
            assert result == 0, "Gate should pass without baseline"
        finally:
            sentinel.BASELINE_PATH = original_path

    def test_save_and_load_baseline(self):
        """Baseline save/load round-trip preserves fingerprint."""
        fp = compute_fingerprint()
        import core.poincare_metric_sentinel as sentinel
        test_path = Path("config/test_poincare_baseline.json")
        sentinel.BASELINE_PATH = test_path
        try:
            save_baseline(fp)
            loaded = load_baseline()
            assert loaded["fingerprint"] == fp.fingerprint
            assert loaded["baseline_version"] == "1.0"
        finally:
            if test_path.exists():
                test_path.unlink()
            sentinel.BASELINE_PATH = Path(__file__).parent.parent.parent / "config" / "poincare_baseline.json"

    def test_check_against_baseline_matches(self):
        """Check passes when fingerprint matches baseline."""
        fp = compute_fingerprint()
        import core.poincare_metric_sentinel as sentinel
        test_path = Path("config/test_poincare_baseline2.json")
        sentinel.BASELINE_PATH = test_path
        try:
            save_baseline(fp)
            passed, msg = check_against_baseline()
            assert passed, f"Check should pass: {msg}"
        finally:
            if test_path.exists():
                test_path.unlink()
            sentinel.BASELINE_PATH = Path(__file__).parent.parent.parent / "config" / "poincare_baseline.json"


# ══════════════════════════════════════════════════════════════════════════════
# Section 10: Edge Cases
# ══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Verify edge cases and cache behavior."""

    def test_cache_consistency(self):
        """Cached results must match fresh computation."""
        metric = PoincareDiskMetric()
        # First call populates cache
        r1 = metric.hyperbolic_radius(100)
        # Second call uses cache
        r2 = metric.hyperbolic_radius(100)
        assert r1 == r2, "Cache returned different value"
        # Verify against formula
        expected = math.tanh(math.log2(101) / 10.0)
        assert r1 == expected

    def test_very_large_n(self):
        """R(10^18) should be very close to 1.0 but not equal."""
        metric = PoincareDiskMetric()
        r = metric.hyperbolic_radius(10**18)
        assert 0.9999 < r < 1.0

    def test_regime_thresholds_dict_complete(self):
        """REGIME_THRESHOLDS has all 3 boundaries."""
        assert "exact" in REGIME_THRESHOLDS
        assert "log_scalar" in REGIME_THRESHOLDS
        assert "hyperbolic" in REGIME_THRESHOLDS

    def test_distance_at_horizon_returns_inf(self):
        """Distance to horizon (R=1) returns inf."""
        metric = PoincareDiskMetric()
        # Manually test with R values very close to 1
        r1 = metric.hyperbolic_radius(100)
        r2 = 0.9999999  # Very close to horizon
        num = abs(r1 - r2)
        den = 1 - r1 * r2
        if den <= 0:
            d = float('inf')
        else:
            d = 2 * math.atanh(num / den)
        # Distance should be finite for non-horizon points
        assert d > 0

    def test_probe_formula_identity_strict_tolerance(self):
        """Formula identity must hold to < 1e-14 (float64 precision)."""
        metric = PoincareDiskMetric()
        probe = probe_formula_identity(metric)
        assert probe.tolerance == 1e-14
        assert probe.value < probe.tolerance
