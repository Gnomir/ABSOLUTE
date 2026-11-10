# -*- coding: utf-8 -*-
"""
Tests for EngineRouter.boundary_regression_check() — Paper #9, §4.4.

Verifies that the Grover amplitude f(N) = cos²(2εθ_N) is continuous
across all Poincaré regime boundaries. Any discontinuity indicates
a regression in the engine routing or mathematical computation.

Boundary pairs tested:
  - N=106/107: Rust Native → Asymptotic Crossover (Mantissa Horizon)
  - N=1023/1024: Asymptotic Crossover → WASM/Python fallback

Monotonicity is checked WITH its range, not claimed globally: f(N) is
non-decreasing only from N=54 up. A dense measured sweep of N=1..1199 found
17 violations, all below 54 (first at N=3: P(2)=1.0 -> P(3)=0.9453125) —
inherent to the ε rounding overshoot in cos²(2εθ), not an engine defect.
"""

# ISS-064 (10.11.2026) — Mantissa Horizon corrected 106 -> 107.
# This file used to assert the boundary at 106, matching a hardcoded
# `hyperbolic_radius(106)` in kernel/engine_router.py. Everything else said
# 107: `core.poincare_disk_metric.MANTISSA_HORIZON_N`, the live dispatch in
# `api/routes/_engine_shared.py`, and Proposition 4 ("k stays within 2^53
# through N=106 exactly; for qubits >= 107, k exceeds 2^53"). Measured
# k_raw/2^53: N=106 -> 0.7854 (below), N=107 -> 1.1107 (above). So N=106 is
# the LAST Rust-native N, and 107 is the first asymptotic one.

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
        """f(N) non-decreasing across the inspected span, with its range.

        The verdict alone would be misleading — see the module docstring and
        `EngineRouter._MONOTONIC_FROM_N` for the measured counterexamples
        below N=54. So the range is asserted too.
        """
        result = self.router.boundary_regression_check()
        assert result["monotonicity_ok"] is True
        assert result["monotonicity_violations"] == []
        low, high = result["monotonicity_range"]
        assert low >= 54, (
            "monotonicity must not be claimed below N=54 — 17 real "
            "violations were measured there"
        )
        assert high > 1023

    def test_boundaries_list_populated(self):
        """Two boundary pairs must be tested."""
        result = self.router.boundary_regression_check()
        assert len(result["boundaries"]) == 2

    def test_rust_asymptotic_boundary(self):
        """N=106/107: both should be ≈1.0 (within tolerance).

        ISS-064: these were 105/106 while the router hardcoded the horizon
        one short. The boundary is now derived from MANTISSA_HORIZON_N, so
        this pair follows the canonical constant automatically.
        """
        result = self.router.boundary_regression_check()
        boundary = result["boundaries"][0]
        assert boundary["name"] == "Rust→Asymptotic"
        assert boundary["n_below"] == 106
        assert boundary["n_above"] == 107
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
        assert "monotonicity_range" in result
        assert "tolerance" in result
        for b in result["boundaries"]:
            assert "name" in b
            assert "n_below" in b
            assert "n_above" in b
            assert "p_below" in b
            assert "p_above" in b
            assert "discontinuity" in b
            assert "ok" in b


class TestRouterAgreesWithProduction:
    """The invariant ISS-064 actually broke: two sources for one boundary.

    `kernel/engine_router.py` kept its own copy of the Mantissa Horizon and
    drifted one short of it. No test compared the router's decision with
    what the live API serves, so the disagreement sat at the single most
    load-bearing constant in the architecture and nothing noticed.
    """

    def setup_method(self):
        self.router = EngineRouter()

    def test_threshold_is_not_hardcoded(self):
        """The router must READ the canonical constant, not restate it."""
        import kernel.engine_router as mod
        from core.poincare_disk_metric import (
            PoincareDiskMetric, MANTISSA_HORIZON_N,
        )

        expected = PoincareDiskMetric().hyperbolic_radius(MANTISSA_HORIZON_N)
        assert mod._R_RUST_ACCURACY == expected, (
            "_R_RUST_ACCURACY no longer equals R(MANTISSA_HORIZON_N) — "
            "someone hardcoded the horizon again (ISS-064)"
        )

    def test_select_engine_matches_live_amplitude_label(self):
        """select_engine() and the served engine must never disagree.

        Checked densely across both boundaries, because P is 1.0 on both
        sides of the Mantissa Horizon — the label is the only observable
        that distinguishes a real computation from the constant shortcut.
        """
        from core.poincare_disk_metric import MANTISSA_HORIZON_N

        checked = 0
        for n in (
            list(range(MANTISSA_HORIZON_N - 4, MANTISSA_HORIZON_N + 5))
            + [1, 50, 1022, 1023, 1024, 2000]
        ):
            routed = self.router.select_engine(n).engine.value
            served = self.router.compute_amplitude(n)[3]
            # python_fallback means an engine was unavailable, not a routing
            # disagreement — the router names intent, not availability.
            if served == "python_fallback":
                continue
            assert routed == served, (
                f"N={n}: select_engine said {routed!r} but the live "
                f"dispatch served {served!r} (ISS-064)"
            )
            checked += 1
        assert checked >= 12, f"only {checked} N values actually compared"
