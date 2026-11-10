# -*- coding: utf-8 -*-
"""
Tests for EngineRouter.compute_amplitude() — Paper #9, §4.4 pipeline.

Verifies the 4-level dispatch + Python fallback:
  R < 0.5886  → Rust Native SIMD       (N < 107)
  0.5886–0.762 → Asymptotic Crossover    (107 ≤ N ≤ 1023)
  0.762–0.9999 → WASM Log-Scalar          (1024 ≤ N < 805T)
  R ≥ 0.9999 → WASM Unlimited Sovereign  (N ≥ 805T)
  fallback   → Pure Python O(1) formula

All results must satisfy: P ∈ [0, 1], X ∈ [-1, 1], Y ∈ [0, 1].
"""

# ISS-064 (10.11.2026) — Mantissa Horizon corrected 106 -> 107.
# This file used to assert the boundary at 106, matching a hardcoded
# `hyperbolic_radius(106)` in kernel/engine_router.py. Everything else said
# 107: `core.poincare_disk_metric.MANTISSA_HORIZON_N`, the live dispatch in
# `api/routes/_engine_shared.py`, and Proposition 4 ("k stays within 2^53
# through N=106 exactly; for qubits >= 107, k exceeds 2^53"). Measured
# k_raw/2^53: N=106 -> 0.7854 (below), N=107 -> 1.1107 (above). So N=106 is
# the LAST Rust-native N, and 107 is the first asymptotic one.

import math
import os
import pytest

os.environ.setdefault("TEST_MODE", "true")

from kernel.engine_router import EngineRouter
from kernel.types import EngineType


class TestComputeAmplitudeAsymptoticCrossover:
    """For 107 ≤ N ≤ 1023: compute_amplitude returns (1.0, 0.0, 1.0)."""

    def setup_method(self):
        self.router = EngineRouter()

    def test_n107_asymptotic(self):
        p, x, y, label = self.router.compute_amplitude(107)
        assert p == 1.0
        assert x == 0.0
        assert y == 1.0
        assert label == "asymptotic_crossover"

    def test_n106_is_still_rust_native(self):
        """The N just below the horizon must NOT take the shortcut.

        This is the assertion that would have caught ISS-064: P is 1.0 on
        both sides, so only the engine label distinguishes a real Rust
        computation from the asymptotic constant return.
        """
        p, x, y, label = self.router.compute_amplitude(106)
        assert p == 1.0
        assert label == "rust_native"

    def test_n500_asymptotic(self):
        p, x, y, label = self.router.compute_amplitude(500)
        assert (p, x, y) == (1.0, 0.0, 1.0)
        assert label == "asymptotic_crossover"

    def test_n1023_asymptotic(self):
        p, x, y, label = self.router.compute_amplitude(1023)
        assert (p, x, y) == (1.0, 0.0, 1.0)
        assert label == "asymptotic_crossover"

    def test_all_crossover_values(self):
        """Every N in [107, 1023] returns identical (1.0, 0.0, 1.0)."""
        for n in (107, 200, 500, 800, 1000, 1023):
            p, x, y, label = self.router.compute_amplitude(n)
            assert (p, x, y) == (1.0, 0.0, 1.0), f"N={n}"
            assert label == "asymptotic_crossover"


class TestComputeAmplitudePythonFallback:
    """For N > 1023 (without WASM): Python fallback must work."""

    def setup_method(self):
        self.router = EngineRouter()

    def test_n2000_returns_valid(self):
        """N=2000: WASM may fail → Python fallback returns valid result."""
        p, x, y, label = self.router.compute_amplitude(2000)
        assert 0.0 <= p <= 1.0
        assert math.isfinite(p)
        assert math.isfinite(x)
        assert math.isfinite(y)
        # Either WASM succeeded or Python fallback
        assert label in ("wasm_log_tensor", "python_fallback")

    def test_n5b_returns_valid(self):
        """N=5B: extreme range → valid amplitude."""
        p, x, y, label = self.router.compute_amplitude(5_000_000_000)
        assert 0.0 <= p <= 1.0
        # R(5B) ≈ 0.997 < 0.9999 → wasm_log_tensor (not unlimited)
        assert label in ("wasm_log_tensor", "wasm_unlimited_sovereign", "python_fallback")

    def test_python_fallback_direct(self):
        """Test _python_fallback() directly."""
        p, x, y, label = EngineRouter._python_fallback(100)
        assert 0.0 <= p <= 1.0
        assert label == "python_fallback"
        assert math.isfinite(p)

    def test_python_fallback_large_n(self):
        """Python fallback for N > 1023: θ → 0 → P → 1.0."""
        p, x, y, label = EngineRouter._python_fallback(5000)
        assert p == 1.0  # Mantissa Horizon
        assert label == "python_fallback"


class TestComputeAmplitudeResultInvariants:
    """Mathematical invariants that must hold for ALL N."""

    def setup_method(self):
        self.router = EngineRouter()

    def test_probability_in_unit_interval(self):
        """P ∈ [0, 1] for all tested N values."""
        test_points = [1, 50, 100, 105, 106, 107, 500, 1023, 1024, 5000,
                       1_000_000, 5_000_000_000]
        for n in test_points:
            p, x, y, label = self.router.compute_amplitude(n)
            assert 0.0 <= p <= 1.0, f"N={n}: P={p} out of [0,1]"

    def test_x_squared_plus_y_squared_approx_one(self):
        """X² + Y² ≈ 1.0 (normalization) for all tested N."""
        for n in (1, 50, 100, 106, 107, 500, 1023, 1024, 5000):
            p, x, y, label = self.router.compute_amplitude(n)
            norm = x * x + y * y
            assert abs(norm - 1.0) < 0.01, (
                f"N={n}: X²+Y²={norm} (label={label})")

    def test_asymptotic_probability_is_one(self):
        """For N ≥ 107: P = 1.0 exactly (Mantissa Horizon)."""
        for n in (107, 200, 500, 1023):
            p, x, y, label = self.router.compute_amplitude(n)
            assert p == 1.0, f"N={n}: P={p} ≠ 1.0"

    def test_large_n_probability_near_one(self):
        """For N > 1023: P ≈ 1.0 (within float64 precision)."""
        for n in (1024, 5000, 1_000_000):
            p, x, y, label = self.router.compute_amplitude(n)
            assert p >= 0.99, f"N={n}: P={p} < 0.99"


class TestComputeAmplitudeEngineSelection:
    """Verify that compute_amplitude uses correct engine per regime."""

    def setup_method(self):
        self.router = EngineRouter()

    def test_rust_native_label_for_small_n(self):
        """N < 107: should use Rust Native or Python fallback."""
        p, x, y, label = self.router.compute_amplitude(50)
        assert label in ("rust_native", "python_fallback")

    def test_asymptotic_label_for_mid_n(self):
        """107 ≤ N ≤ 1023: must be asymptotic_crossover."""
        p, x, y, label = self.router.compute_amplitude(500)
        assert label == "asymptotic_crossover"

    def test_wasm_or_fallback_for_large_n(self):
        """N > 1023: WASM or Python fallback."""
        p, x, y, label = self.router.compute_amplitude(5000)
        assert label in ("wasm_log_tensor", "python_fallback")
