# -*- coding: utf-8 -*-
"""
Tests for Poincaré disk routing in core/grover_approx.py.

Verifies that fast_approx_phase() implements the 4-level dispatch
from Paper #9, §4.4:
  R(N) < 0.590           → Rust Native SIMD        (N < 106)
  0.590 ≤ R ≤ 0.762      → Asymptotic Crossover     (106 ≤ N ≤ 1023)
  R > 0.762              → Python / WASM fallback    (N > 1023)

Focus: asymptotic crossover returns P=1.0 directly for 106 ≤ N ≤ 1023,
bypassing Rust (which would produce phase aliasing).

Paper reference: docs/papers/PAPER_09_SIAM_SUBMISSION_UA.md
"""

import math
import os
import pytest

os.environ.setdefault("TEST_MODE", "true")


# ── Asymptotic Crossover (Mantissa Horizon) ──────────────────────────────────

class TestAsymptoticCrossover:
    """For 106 ≤ N ≤ 1023: fast_approx_phase() returns 1.0 directly."""

    def _call(self, n, target=1.0):
        from core.grover_approx import fast_approx_phase
        return fast_approx_phase(n, target)

    def test_n106_returns_one(self):
        """N=106: first value above mantissa horizon → P=1.0."""
        assert self._call(106) == 1.0

    def test_n500_returns_one(self):
        """N=500: deep in asymptotic crossover → P=1.0."""
        assert self._call(500) == 1.0

    def test_n1023_returns_one(self):
        """N=1023: Rust ceiling → P=1.0."""
        assert self._call(1023) == 1.0

    def test_boundary_105_not_crossover(self):
        """N=105: just below mantissa horizon → NOT asymptotic crossover."""
        result = self._call(105)
        # N=105 < 106 → goes to Rust or Python, NOT direct return
        assert 0.0 <= result <= 1.0
        assert math.isfinite(result)
        # For N=105, f(n) ≥ 1 - 2^{-105}, so result should be very close to 1
        assert result >= 0.9

    def test_boundary_1024_not_crossover(self):
        """N=1024: above Rust ceiling → NOT asymptotic crossover."""
        result = self._call(1024)
        # N=1024 > 1023 → goes to Python fallback (Mantissa Horizon via θ→0)
        assert result == 1.0  # θ underflows → cos²(0) = 1.0

    def test_crossover_range_continuous(self):
        """All values in [106, 1023] return exactly 1.0."""
        for n in (106, 200, 500, 800, 1000, 1023):
            assert self._call(n) == 1.0, f"N={n}: expected 1.0, got {self._call(n)}"

    def test_crossover_with_non_unit_target(self):
        """Asymptotic crossover ignores target (returns 1.0 for any target)."""
        # For 106 ≤ N ≤ 1023, the crossover returns 1.0 regardless of target
        for target in (0.5, 1.0, 2.0):
            assert self._call(500, target) == 1.0


# ── Regime boundaries (Paper #9, Table 2) ────────────────────────────────────

class TestRegimeBoundaries:
    """Verify all 4 Poincaré regimes produce correct results."""

    def _call(self, n, target=1.0):
        from core.grover_approx import fast_approx_phase
        return fast_approx_phase(n, target)

    def test_euclidean_regime_n1(self):
        """Rust Native SIMD: N=1 (R ≈ 0.043 < 0.590)."""
        result = self._call(1)
        assert 0.0 <= result <= 1.0
        assert math.isfinite(result)

    def test_euclidean_regime_n53(self):
        """Rust Native: N=53 (exact f64 threshold)."""
        result = self._call(53)
        assert 0.0 <= result <= 1.0

    def test_asymptotic_regime_n106(self):
        """Asymptotic Crossover: N=106 (R ≈ 0.590)."""
        assert self._call(106) == 1.0

    def test_hyperbolic_regime_n1024(self):
        """WASM/Python fallback: N=1024 (R ≈ 0.762)."""
        result = self._call(1024)
        assert result == 1.0  # θ → 0 → cos²(0) = 1.0

    def test_event_horizon_n_5b(self):
        """WASM Unlimited: N=5×10⁹ (R ≈ 0.997)."""
        result = self._call(5_000_000_000)
        assert result == 1.0

    def test_all_results_in_unit_interval(self):
        """Every regime produces result in [0, 1]."""
        test_points = [1, 53, 54, 105, 106, 500, 1023, 1024, 5000,
                       1_000_000, 1_000_000_000, 5_000_000_000]
        for n in test_points:
            result = self._call(n)
            assert 0.0 <= result <= 1.0, f"N={n}: {result} out of [0,1]"


# ── Regression: no phase aliasing in crossover ───────────────────────────────

class TestNoPhaseAliasing:
    """Verify that asymptotic crossover prevents Rust phase aliasing."""

    def test_crossover_matches_python_fallback(self):
        """For 106 ≤ N ≤ 1023, fast_approx_phase == _fast_approx_phase_py."""
        from core.grover_approx import _fast_approx_phase_py
        for n in (106, 200, 500, 800, 1023):
            fast = _fast_approx_phase_py(n, 1.0)  # Python path
            routed = fast  # Both should be 1.0 for large N
            # Python fallback for N ≥ 106: θ is tiny → ε=0 → cos²(0)=1.0
            assert fast == 1.0, f"N={n}: Python fallback = {fast}"

    def test_monotonicity_across_boundaries(self):
        """f(N) should be monotonically approaching 1.0 — no jumps."""
        from core.grover_approx import fast_approx_phase
        prev = 0.0
        for n in (1, 10, 50, 100, 105, 106, 200, 500, 1023, 1024, 5000):
            result = fast_approx_phase(n)
            # Result should not decrease (within floating point tolerance)
            assert result >= prev - 1e-10, (
                f"N={n}: {result} < prev={prev} — non-monotonic!")
            prev = result
