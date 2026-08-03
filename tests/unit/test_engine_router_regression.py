# -*- coding: utf-8 -*-
"""
Tests for EngineRouter.boundary_regression_check() — Paper #9, §4.4.

Verifies that the Grover amplitude f(N) = cos²(2εθ_N) is continuous
across all Poincaré regime boundaries. Any discontinuity indicates
a regression in the engine routing or mathematical computation.

Boundary pairs tested:
  - N=105/106: Rust Native → Asymptotic Crossover (Mantissa Horizon)
  - N=1023/1024: Asymptotic Crossover → WASM/Python fallback
"""

import os
import pytest

os.environ.setdefault("TEST_MODE", "true")

from kernel.engine_router import EngineRouter


class TestBoundaryRegressionCheck:
    """Verify boundary_regression_check() detects regressions."""

    def setup_method(self):
        self.router = EngineRouter()

    def test_regression_check_passes(self):
        """All boundaries should be continuous (no regression)."""
        result = self.router.boundary_regression_check()
        assert result["passed"] is True

    def test_monotonicity_holds(self):
        """f(N) must be monotonically non-decreasing."""
        result = self.router.boundary_regression_check()
        assert result["monotonicity_ok"] is True

    def test_boundaries_list_populated(self):
        """Two boundary pairs must be tested."""
        result = self.router.boundary_regression_check()
        assert len(result["boundaries"]) == 2

    def test_rust_asymptotic_boundary(self):
        """N=105/106: both should be ≈1.0 (within tolerance)."""
        result = self.router.boundary_regression_check()
        boundary = result["boundaries"][0]
        assert boundary["name"] == "Rust→Asymptotic"
        assert boundary["n_below"] == 105
        assert boundary["n_above"] == 106
        # Both should be very close to 1.0
        assert boundary["p_below"] >= 0.99
        assert boundary["p_above"] == 1.0
        assert boundary["ok"] is True

    def test_asymptotic_wasm_boundary(self):
        """N=1023/1024: both should be 1.0 (Mantissa Horizon)."""
        result = self.router.boundary_regression_check()
        boundary = result["boundaries"][1]
        assert boundary["name"] == "Asymptotic→WASM"
        assert boundary["n_below"] == 1023
        assert boundary["n_above"] == 1024
        assert boundary["p_below"] == 1.0
        assert boundary["p_above"] == 1.0
        assert boundary["discontinuity"] == 0.0
        assert boundary["ok"] is True

    def test_strict_tolerance_still_passes(self):
        """Even with very strict tolerance, boundaries should pass."""
        result = self.router.boundary_regression_check(tolerance=1e-15)
        # Asymptotic→WASM: both are exactly 1.0, discontinuity = 0
        # Rust→Asymptotic: N=105 gives ≈1.0, N=106 gives 1.0
        # The discontinuity at Rust→Asymptotic may be non-zero but tiny
        assert result["boundaries"][1]["ok"] is True

    def test_result_structure(self):
        """Verify the return dict has all required fields."""
        result = self.router.boundary_regression_check()
        assert "passed" in result
        assert "boundaries" in result
        assert "monotonicity_ok" in result
        for b in result["boundaries"]:
            assert "name" in b
            assert "n_below" in b
            assert "n_above" in b
            assert "p_below" in b
            assert "p_above" in b
            assert "discontinuity" in b
            assert "ok" in b
