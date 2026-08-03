# -*- coding: utf-8 -*-
"""
Tests for Log-Scalar Regime Dispatcher — Three-Tier Architecture

Validates the canonical implementation of:
  - Regime I   (EXACT, N ≤ 53): Horner minimax arcsin polynomial
  - Regime II  (LOG_SCALAR, 54–1023): Log-space θ + cos²(2εθ)
  - Regime III (CERTAINTY, N > 1023): Mantissa Horizon → P = 1.0

Covers:
  - Regime classification
  - Theta computation across all regimes
  - Horner polynomial accuracy vs math.asin
  - Phase-deviation pipeline
  - P_success / P_fail computation
  - Log-space P_fail (log₂)
  - Analytical gradient
  - Boundary continuity (C⁰ at N=53/54 and N=1023/1024)
  - Grover math backward-compatible delegation
  - Edge cases (N=0, N=1, negative N, M>1)

Author: ORACLE — Projection Optimization Theory
"""

import math
import pytest

from core.log_scalar_regime import (
    NumericalRegime,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
    LN2,
    FRAC_PI_4,
    compute_theta_dispatch,
    compute_phase_pipeline,
    compute_p_success,
    compute_p_fail,
    compute_p_fail_log2,
    compute_gradient,
    verify_boundary_continuity,
    _regime1_exact_theta,
    _regime2_log_scalar_theta,
    _regime3_certainty_theta,
    _horner_arcsin_sqrt_over_sqrt,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: Regime Classification
# ══════════════════════════════════════════════════════════════════════════════

class TestNumericalRegime:
    """Regime enum classification."""

    def test_exact_regime_boundaries(self):
        """N ≤ 53 → EXACT."""
        for n in [0, 1, 10, 30, 53]:
            assert NumericalRegime.for_n(n) == NumericalRegime.EXACT

    def test_log_scalar_regime_boundaries(self):
        """54 ≤ N ≤ 106 → LOG_SCALAR; 107 ≤ N ≤ 1023 → ASYMPTOTIC.

        Fixed 2026-07-25: N=500/1023 moved to Paper 09's ASYMPTOTIC sub-regime
        when the 3-tier model here was refined into the current 4-tier model.
        """
        for n in [54, 100]:
            assert NumericalRegime.for_n(n) == NumericalRegime.LOG_SCALAR
        for n in [500, 1023]:
            assert NumericalRegime.for_n(n) == NumericalRegime.ASYMPTOTIC

    def test_certainty_regime(self):
        """N > 1023 → CERTAINTY."""
        for n in [1024, 2000, 10000, 10**6]:
            assert NumericalRegime.for_n(n) == NumericalRegime.CERTAINTY

    def test_constants(self):
        """Regime boundary constants are correct."""
        assert EXACT_THRESHOLD == 53
        assert LOG_SCALE_THRESHOLD == 1023

    def test_error_bound_strings(self):
        """Error bound descriptions are non-empty."""
        for regime in NumericalRegime:
            assert len(regime.error_bound) > 0

    def test_strategy_strings(self):
        """Strategy descriptions are non-empty."""
        for regime in NumericalRegime:
            assert len(regime.strategy) > 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: Theta Computation — All Three Regimes
# ══════════════════════════════════════════════════════════════════════════════

class TestThetaComputation:
    """Theta computation across regimes."""

    def test_regime1_small_n(self):
        """Regime I: θ for small N."""
        # N=1: θ = arcsin(1/√2) = π/4
        theta_1 = compute_theta_dispatch(1)
        assert theta_1 is not None
        assert abs(theta_1 - math.pi / 4) < 1e-15

    def test_regime1_n10(self):
        """Regime I: θ for N=10 matches arcsin formula."""
        theta = compute_theta_dispatch(10)
        expected = math.asin(math.sqrt(1.0 / 1024))
        assert theta is not None
        assert abs(theta - expected) < 1e-14

    def test_regime1_n53(self):
        """Regime I: θ for N=53 (boundary) is positive and finite."""
        theta = compute_theta_dispatch(53)
        assert theta is not None
        assert theta > 0
        assert math.isfinite(theta)

    def test_regime2_n54(self):
        """Regime II: θ for N=54 is positive and finite."""
        theta = compute_theta_dispatch(54)
        assert theta is not None
        assert theta > 0
        assert math.isfinite(theta)

    def test_regime2_n100(self):
        """Regime II: θ for N=100 matches log-scale formula."""
        theta = compute_theta_dispatch(100)
        expected = math.exp(-100 * LN2 / 2)
        assert theta is not None
        assert abs(theta - expected) / expected < 1e-10

    def test_regime2_n1023(self):
        """N=1023 is the ASYMPTOTIC sub-label of LOG_SCALAR (107-1023): theta
        is still a valid, finite, tiny positive float per Theorem 1 + Table 3
        (theta(1023) ~= 2.23e-154).

        Fixed 2026-07-25 [critical fix N=1]: previously asserted theta is
        None here, which contradicted Paper 09's Theorem 1 (theta is proven
        computable for the whole 54<=n<=1023 range) and crashed
        test_paper09_theorem1. Only the downstream k_raw/epsilon pipeline
        degenerates in this sub-range (k_raw > 2^53 -> eps collapses to
        exactly 0.0), not theta itself.
        """
        theta = compute_theta_dispatch(1023)
        expected = math.exp(-1023 * LN2 / 2)
        assert theta is not None
        assert math.isfinite(theta)
        assert theta > 0.0
        assert abs(theta - expected) / expected < 1e-10
        # And the downstream probability still collapses to exactly 1.0.
        assert compute_p_success(1023, 0.3) == 1.0

    def test_regime3_n1024(self):
        """Regime III: θ for N=1024 is None (Mantissa Horizon)."""
        assert compute_theta_dispatch(1024) is None

    def test_regime3_large_n(self):
        """Regime III: θ for large N is None."""
        for n in [2000, 10000, 10**6]:
            assert compute_theta_dispatch(n) is None

    def test_negative_n_raises(self):
        """Negative N raises ValueError."""
        with pytest.raises(ValueError):
            compute_theta_dispatch(-1)

    def test_numerator_m(self):
        """Multiple target states M > 1."""
        theta_m2 = compute_theta_dispatch(10, numerator=2.0)
        theta_m1 = compute_theta_dispatch(10, numerator=1.0)
        assert theta_m2 is not None
        assert theta_m2 > theta_m1  # More targets → larger angle


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: Horner Polynomial Accuracy
# ══════════════════════════════════════════════════════════════════════════════

class TestHornerPolynomial:
    """Horner minimax polynomial for arcsin(√x)/√x."""

    def test_horner_at_zero(self):
        """f(0) = 1 (arcsin(0)/0 → 1 by L'Hôpital)."""
        assert _horner_arcsin_sqrt_over_sqrt(0.0) == 1.0

    def test_horner_at_half(self):
        """f(0.5) is close to arcsin(√0.5)/√0.5."""
        x = 0.5
        horner_val = _horner_arcsin_sqrt_over_sqrt(x)
        exact_val = math.asin(math.sqrt(x)) / math.sqrt(x)
        # For x=0.5, truncation error is larger but still < 1%
        assert abs(horner_val - exact_val) / exact_val < 0.01

    def test_horner_accuracy_for_small_x(self):
        """For x ≤ 1/64 (N ≥ 6), Horner is accurate to > 10 digits."""
        for n in range(6, 54):
            x = 1.0 / (2 ** n)
            horner_val = _horner_arcsin_sqrt_over_sqrt(x)
            exact_val = math.asin(math.sqrt(x)) / math.sqrt(x)
            rel_error = abs(horner_val - exact_val) / exact_val
            assert rel_error < 1e-10, f"N={n}: rel_error={rel_error:.2e}"

    def test_regime1_matches_asin_for_all_valid_n(self):
        """Regime I theta matches math.asin for all N ≤ 53."""
        for n in range(1, 54):
            theta_horner = _regime1_exact_theta(n)
            theta_asin = math.asin(math.sqrt(1.0 / math.ldexp(1.0, n)))
            rel_error = abs(theta_horner - theta_asin) / theta_asin
            assert rel_error < 1e-10, f"N={n}: rel_error={rel_error:.2e}"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: Phase Pipeline
# ══════════════════════════════════════════════════════════════════════════════

class TestPhasePipeline:
    """Full phase-deviation pipeline: N → (θ, k_raw, k*, ε, phase_dev)."""

    def test_pipeline_regime1(self):
        """Pipeline works for Regime I."""
        result = compute_phase_pipeline(10)
        assert result is not None
        theta, k_raw, k_star, eps, phase_dev = result
        assert theta > 0
        assert k_star >= 0
        assert -0.5 <= eps <= 0.5

    def test_pipeline_regime2(self):
        """Pipeline works for Regime II."""
        result = compute_phase_pipeline(100)
        assert result is not None
        theta, k_raw, k_star, eps, phase_dev = result
        assert theta > 0
        assert theta < 1e-10
        assert -0.5 <= eps <= 0.5

    def test_pipeline_regime3_returns_none(self):
        """Pipeline returns None for Regime III (Certainty)."""
        assert compute_phase_pipeline(2000) is None

    def test_epsilon_bounded(self):
        """ε ∈ [-0.5, 0.5] for all regimes."""
        for n in [5, 30, 53, 54, 100, 500, 1023]:
            result = compute_phase_pipeline(n)
            if result is not None:
                _, _, _, eps, _ = result
                assert -0.5 <= eps <= 0.5, f"N={n}: eps={eps}"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: P_success and P_fail
# ══════════════════════════════════════════════════════════════════════════════

class TestProbabilities:
    """P_success and P_fail computation."""

    def test_p_success_zero_n(self):
        """N=0 → P_success = 0."""
        assert compute_p_success(0) == 0.0

    def test_p_success_certainty(self):
        """N > 1023 → P_success = 1.0 (Mantissa Horizon)."""
        for n in [1024, 2000, 10000]:
            assert compute_p_success(n, 0.3) == 1.0

    def test_p_success_epsilon_zero(self):
        """ε = 0 → P_success = 1.0 (perfect solution)."""
        for n in [1, 10, 53, 54, 100, 500, 1023]:
            assert compute_p_success(n, 0.0) == 1.0

    def test_p_success_bounded(self):
        """P_success ∈ [0, 1] for all inputs."""
        for n in [1, 10, 53, 54, 100, 500, 1023, 1024]:
            for eps in [-0.5, -0.3, -0.1, 0.0, 0.1, 0.3, 0.5]:
                p = compute_p_success(n, eps)
                assert 0.0 <= p <= 1.0, f"N={n}, eps={eps}: P={p}"

    def test_p_fail_complement(self):
        """P_fail = 1 - P_success."""
        for n in [1, 50, 100, 500, 1023]:
            for eps in [0.0, 0.1, 0.3, 0.5]:
                p_s = compute_p_success(n, eps)
                p_f = compute_p_fail(n, eps)
                assert abs(p_s + p_f - 1.0) < 1e-14

    def test_p_fail_certainty(self):
        """N > 1023 → P_fail = 0."""
        assert compute_p_fail(2000, 0.3) == 0.0

    def test_p_fail_log2_negative(self):
        """log₂(P_fail) < 0 for small P_fail."""
        log2_pf = compute_p_fail_log2(100, 0.1)
        assert log2_pf < 0

    def test_p_fail_log2_zero_epsilon(self):
        """ε → 0 → log₂(P_fail) → -inf."""
        assert compute_p_fail_log2(100, 0.0) == float('-inf')

    def test_p_fail_log2_certainty(self):
        """N > 1023 → log₂(P_fail) = -inf."""
        assert compute_p_fail_log2(2000, 0.1) == float('-inf')

    def test_epsilon_clamping(self):
        """ε is clamped to [-0.5, 0.5]."""
        p_inside = compute_p_success(100, 0.3)
        p_outside = compute_p_success(100, 0.9)  # Clamped to 0.5
        assert p_inside == p_outside


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: Analytical Gradient
# ══════════════════════════════════════════════════════════════════════════════

class TestGradient:
    """Analytical gradient dP_fail/dε."""

    def test_gradient_zero_epsilon(self):
        """ε = 0 → gradient = 0 (Taylor approximation)."""
        for n in [10, 100, 500]:
            g = compute_gradient(0.0, n)
            assert abs(g) < 1e-20

    def test_gradient_certainty(self):
        """N > 1023 → gradient = 0 (P_fail = 0 always)."""
        assert compute_gradient(0.1, 2000) == 0.0

    def test_gradient_sign(self):
        """Gradient has correct sign: positive for ε > 0."""
        g = compute_gradient(0.1, 10)
        assert g > 0

    def test_gradient_symmetry(self):
        """Gradient is antisymmetric: g(-ε) = -g(ε)."""
        g_pos = compute_gradient(0.2, 50)
        g_neg = compute_gradient(-0.2, 50)
        assert abs(g_pos + g_neg) < 1e-15


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: Boundary Continuity
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundaryContinuity:
    """C⁰ continuity at regime boundaries."""

    def test_boundary1_horner_accuracy(self):
        """Horner polynomial matches math.asin at N=53."""
        bc = verify_boundary_continuity()
        b1 = bc["exact_to_log_scalar"]
        assert b1["horner_accurate"]
        assert b1["horner_relative_error"] < 1e-10

    def test_boundary1_step_ratio(self):
        """Step ratio θ(54)/θ(53) = 1/√2 (expected for consecutive N)."""
        bc = verify_boundary_continuity()
        b1 = bc["exact_to_log_scalar"]
        assert b1["step_ratio_correct"]

    def test_boundary2_certainty_transition(self):
        """LOG_SCALAR → CERTAINTY: P_success = 1.0 on both sides."""
        bc = verify_boundary_continuity()
        b2 = bc["log_scalar_to_certainty"]
        assert b2["continuous"]
        assert b2["p_success_1023"] == 1.0
        assert b2["p_success_1024"] == 1.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: Grover Math Backward Compatibility
# ══════════════════════════════════════════════════════════════════════════════

class TestGroverMathDelegation:
    """Verify grover_math.py correctly delegates to log_scalar_regime."""

    def test_constants_reexported(self):
        """EXACT_THRESHOLD and LOG_SCALE_THRESHOLD are re-exported."""
        from core.utils.grover_math import EXACT_THRESHOLD as GM_E, LOG_SCALE_THRESHOLD as GM_L
        assert GM_E == 53
        assert GM_L == 1023

    def test_compute_grover_theta_delegates(self):
        """compute_grover_theta produces same results as compute_theta_dispatch."""
        from core.utils.grover_math import compute_grover_theta
        for n in [1, 10, 53, 54, 100, 500, 1023, 1024]:
            t_gm = compute_grover_theta(n)
            t_lr = compute_theta_dispatch(n)
            if t_gm is None:
                assert t_lr is None
            else:
                assert abs(t_gm - t_lr) < 1e-20

    def test_compute_k_raw_uses_frac_pi_4(self):
        """compute_k_raw uses FRAC_PI_4 constant."""
        from core.utils.grover_math import compute_k_raw
        theta = 0.03
        expected = FRAC_PI_4 / theta - 0.5
        assert abs(compute_k_raw(theta) - expected) < 1e-14

    def test_compute_amplitude_regime_boundary(self):
        """compute_amplitude uses EXACT_THRESHOLD for regime selection."""
        from core.utils.grover_math import compute_amplitude, compute_grover_theta
        # N=53 (Regime I): direct form
        theta_53 = compute_grover_theta(53)
        a_53 = compute_amplitude(25, theta_53, 53)
        assert 0.0 <= a_53 <= 1.0
        # N=54 (Regime II): stable form
        theta_54 = compute_grover_theta(54)
        a_54 = compute_amplitude(100, theta_54, 54)
        assert 0.0 <= a_54 <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: High-Precision Theta (v3.0)
# ══════════════════════════════════════════════════════════════════════════════

class TestHighPrecisionTheta:
    """Tests for compute_theta_high_precision and compute_p_success_high_precision."""

    @staticmethod
    def _to_float(val: object) -> float:
        """Safely convert Decimal/object to float for testing."""
        return float(str(val))  # type: ignore[arg-type]

    def test_high_precision_regime_I(self):
        """High-precision theta should match float64 for Regime I (N ≤ 53)."""
        from core.log_scalar_regime import compute_theta_high_precision
        for n in [10, 20, 30, 40, 50]:
            theta_f64 = compute_theta_dispatch(n)
            assert theta_f64 is not None
            theta_hp = self._to_float(compute_theta_high_precision(n, 1.0, 50))
            rel_error = abs(theta_f64 - theta_hp) / theta_f64
            assert rel_error < 1e-10, f"n={n}: rel_error={rel_error:.2e}"

    def test_high_precision_regime_II(self):
        """High-precision theta should match float64 for LOG_SCALAR (54 ≤ N ≤ 1023),
        including the ASYMPTOTIC informational sub-label (107-1023).

        Fixed 2026-07-25 [critical fix N=1]: previously asserted
        compute_theta_dispatch() returns None for N=200/500 (the ASYMPTOTIC
        sub-regime), which contradicted Theorem 1. The fast float64 path now
        returns a genuine finite theta across the whole range, matching
        compute_theta_high_precision()'s Decimal computation.
        """
        from core.log_scalar_regime import compute_theta_high_precision
        for n in [60, 80, 100, 200, 500, 1023]:
            theta_f64 = compute_theta_dispatch(n)
            assert theta_f64 is not None
            theta_hp = self._to_float(compute_theta_high_precision(n, 1.0, 50))
            rel_error = abs(theta_f64 - theta_hp) / theta_f64
            assert rel_error < 1e-10, f"n={n}: rel_error={rel_error:.2e}"

    def test_high_precision_regime_III(self):
        """High-precision theta should return 0 for Regime III (N > 1023)."""
        from core.log_scalar_regime import compute_theta_high_precision
        theta_hp = self._to_float(compute_theta_high_precision(1100, 1.0, 50))
        assert theta_hp == 0.0

    def test_high_precision_multi_target(self):
        """High-precision theta should work for M > 1."""
        from core.log_scalar_regime import compute_theta_high_precision
        for M in [1, 2, 4, 16]:
            theta_hp = self._to_float(compute_theta_high_precision(60, float(M), 50))
            assert theta_hp > 0

    def test_high_precision_p_success(self):
        """High-precision P_success should be close to float64."""
        from core.log_scalar_regime import compute_p_success_high_precision
        for n in [20, 60, 100]:
            p_f64 = compute_p_success(n, 0.25)
            p_hp = self._to_float(compute_p_success_high_precision(n, 0.25, 50))
            # High-precision cos Taylor series may differ slightly from math.cos
            assert abs(p_f64 - p_hp) < 1e-3, f"n={n}: p_f64={p_f64}, p_hp={p_hp}"

    def test_high_precision_negative_n(self):
        """High-precision theta should raise ValueError for negative n."""
        from core.log_scalar_regime import compute_theta_high_precision
        with pytest.raises(ValueError):
            compute_theta_high_precision(-1, 1.0, 50)

    def test_high_precision_zero_numerator(self):
        """High-precision theta should return 0 for M=0."""
        from core.log_scalar_regime import compute_theta_high_precision
        theta_hp = self._to_float(compute_theta_high_precision(20, 0.0, 50))
        assert theta_hp == 0.0

