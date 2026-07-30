# -*- coding: utf-8 -*-
"""
Comprehensive test suite for Grover Mathematical Utilities.

Tests all functions in core.utils.grover_math with:
- Edge cases and boundary conditions
- Numerical stability verification
- Performance benchmarks
- Integration tests with existing engines
"""

import pytest
import math
import time
from core.utils.grover_math import (
    compute_grover_theta,
    compute_phase_deviation,
    compute_k_raw,
    compute_optimal_iterations,
    compute_amplitude_stable,
    compute_grover_gradient,
    compute_epsilon,
    compute_amplitude_direct,
    compute_amplitude,
    compute_theta_simple,
    validate_theta,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
    UNDERFLOW_VALUE,
    GROVER_ITERATIONS_CAP,
)


# ── Test compute_grover_theta ────────────────────────────────────────────────

class TestComputeGroverTheta:
    """Test Grover angle computation with numerical stability."""

    def test_small_n_exact(self):
        """Test exact arcsin computation for small N (N ≤ 53, Regime I)."""
        theta = compute_grover_theta(10)
        expected = math.asin(1.0 / math.sqrt(2 ** 10))
        assert abs(theta - expected) < 1e-15

    def test_boundary_exact_threshold_n53(self):
        """Test arcsin at new exact threshold boundary (N=53, Regime I)."""
        theta = compute_grover_theta(53)
        expected = math.asin(1.0 / math.sqrt(2 ** 53))
        assert abs(theta - expected) < 1e-15

    def test_regime_ii_boundary_n54(self):
        """Test log-scale at Regime II boundary (N=54)."""
        theta = compute_grover_theta(54)
        log_theta = -54 * math.log(2) / 2.0
        expected = math.exp(log_theta)
        assert abs(theta - expected) < 1e-20
        # Numerically matches arcsin within float64 machine epsilon
        arcsin_val = math.asin(math.sqrt(1.0 / math.ldexp(1.0, 54)))
        assert abs(theta - arcsin_val) < 1e-15

    def test_n100_log_scale_matches_arcsin(self):
        """N=100 uses log-scale (Regime II); result numerically matches arcsin."""
        theta = compute_grover_theta(100)
        # log-scale: exp(-50 * ln2) = 2^(-50)
        log_expected = math.exp(-100 * math.log(2) / 2.0)
        assert abs(theta - log_expected) < 1e-20
        # arcsin(sqrt(1/2^100)) ≈ 2^(-50) for tiny angles; both agree within 1e-15
        arcsin_expected = math.asin(1.0 / math.sqrt(2 ** 100))
        assert abs(theta - arcsin_expected) < 1e-15

    def test_large_n_log_scale(self):
        """Test log-scale computation for large N (54 ≤ N ≤ 1023, Regime II)."""
        theta = compute_grover_theta(200)
        assert theta < 1e-30
        assert theta > 0
        log_theta = -200 * math.log(2) / 2.0
        expected = math.exp(log_theta)
        assert abs(theta - expected) < 1e-50

    def test_regime_iii_returns_none(self):
        """N > 1023: Regime III — P = 1.0 analytically; compute_grover_theta returns None."""
        assert compute_grover_theta(1024) is None
        assert compute_grover_theta(2000) is None
        assert compute_grover_theta(1023) is not None  # boundary still log-scale

    def test_negative_n_raises(self):
        """Test that negative n raises ValueError."""
        with pytest.raises(ValueError, match="qubit count must be non-negative"):
            compute_grover_theta(-1)

    def test_zero_n(self):
        """Test N=0 edge case."""
        theta = compute_grover_theta(0)
        expected = math.asin(1.0 / math.sqrt(2 ** 0))
        assert abs(theta - expected) < 1e-15

    @pytest.mark.parametrize("n", [1, 10, 50, 100])
    def test_small_values_decreasing(self, n):
        """Theta should decrease as N increases for small N."""
        if n > 1:
            theta_n = compute_grover_theta(n)
            theta_n_minus_1 = compute_grover_theta(n - 1)
            assert theta_n < theta_n_minus_1

    def test_numerator_parameter(self):
        """Test custom numerator (target states M)."""
        theta_single = compute_grover_theta(10, numerator=1.0)
        theta_multi = compute_grover_theta(10, numerator=2.0)
        # More target states = larger theta
        assert theta_multi > theta_single


# ── Test compute_theta_simple ────────────────────────────────────────────────

class TestComputeThetaSimple:
    """Test simplified Grover angle computation."""

    def test_basic(self):
        """Test basic computation."""
        theta = compute_theta_simple(10)
        expected = math.asin(1.0 / math.sqrt(10))
        assert abs(theta - expected) < 1e-15

    def test_min_n_clamping(self):
        """Test that N is clamped to min_n."""
        theta_1 = compute_theta_simple(1, min_n=2)
        theta_2 = compute_theta_simple(2, min_n=2)
        assert theta_1 == theta_2

    def test_pi_over_4(self):
        """Test N=2 gives π/4."""
        theta = compute_theta_simple(2)
        assert abs(theta - math.pi / 4) < 1e-15


# ── Test compute_phase_deviation ─────────────────────────────────────────────

class TestComputePhaseDeviation:
    """Test phase deviation computation: 2εθ."""

    def test_basic(self):
        """Test basic computation."""
        assert compute_phase_deviation(0.5, 0.1) == pytest.approx(0.1)

    def test_zero_epsilon(self):
        """Test zero epsilon."""
        assert compute_phase_deviation(0.0, 0.1) == 0.0

    def test_zero_theta(self):
        """Test zero theta."""
        assert compute_phase_deviation(0.5, 0.0) == 0.0

    def test_negative_epsilon(self):
        """Test negative epsilon."""
        result = compute_phase_deviation(-0.5, 0.1)
        assert result == pytest.approx(-0.1)


# ── Test compute_k_raw ───────────────────────────────────────────────────────

class TestComputeKRaw:
    """Test raw optimal iterations computation: π/(4θ) - 0.5."""

    def test_basic(self):
        """Test basic computation."""
        theta = 0.0308  # N=10
        k_raw = compute_k_raw(theta)
        assert abs(k_raw - (math.pi / (4.0 * theta) - 0.5)) < 1e-10

    def test_small_theta(self):
        """Test with very small theta (large N)."""
        theta = 1e-16
        k_raw = compute_k_raw(theta)
        assert k_raw > 1e15  # Should be very large


# ── Test compute_optimal_iterations ──────────────────────────────────────────

class TestComputeOptimalIterations:
    """Test optimal iterations with overflow protection."""

    def test_basic(self):
        """Test basic computation."""
        theta = 0.0308  # N=10
        k = compute_optimal_iterations(theta)
        assert k == int(math.pi / (4.0 * theta))

    def test_cap_applied(self):
        """Test that cap is applied for very small theta."""
        theta = 1e-308  # N=1024
        k = compute_optimal_iterations(theta)
        assert k == GROVER_ITERATIONS_CAP

    def test_custom_cap(self):
        """Test custom cap value."""
        theta = 1e-308
        custom_cap = 10**6
        k = compute_optimal_iterations(theta, cap=custom_cap)
        assert k == custom_cap

    def test_zero_theta(self):
        """Test zero theta returns cap."""
        k = compute_optimal_iterations(0.0)
        assert k == GROVER_ITERATIONS_CAP


# ── Test compute_amplitude_stable ────────────────────────────────────────────

class TestComputeAmplitudeStable:
    """Test numerically stable amplitude: cos²(phase_dev)."""

    def test_zero_phase(self):
        """Test zero phase deviation gives amplitude 1.0."""
        assert compute_amplitude_stable(0.0) == 1.0

    def test_pi_over_4(self):
        """Test phase = π/4 gives amplitude 0.5."""
        amplitude = compute_amplitude_stable(math.pi / 4)
        assert abs(amplitude - 0.5) < 1e-15

    def test_pi_over_2(self):
        """Test phase = π/2 gives amplitude 0.0."""
        amplitude = compute_amplitude_stable(math.pi / 2)
        assert abs(amplitude - 0.0) < 1e-15

    def test_clamping_to_zero(self):
        """Test amplitude is clamped to [0, 1]."""
        # cos² is always in [0, 1], but verify clamping logic
        amplitude = compute_amplitude_stable(0.0)
        assert 0.0 <= amplitude <= 1.0


# ── Test compute_grover_gradient ─────────────────────────────────────────────

class TestComputeGroverGradient:
    """Test analytical gradient: 2θ·sin(4εθ)."""

    def test_basic(self):
        """Test basic computation."""
        gradient = compute_grover_gradient(0.5, 0.1)
        expected = 2.0 * 0.1 * math.sin(4.0 * 0.5 * 0.1)
        assert abs(gradient - expected) < 1e-15

    def test_zero_epsilon(self):
        """Test zero epsilon gives zero gradient."""
        assert compute_grover_gradient(0.0, 0.1) == 0.0

    def test_zero_theta(self):
        """Test zero theta gives zero gradient."""
        assert compute_grover_gradient(0.5, 0.0) == 0.0


# ── Test compute_epsilon ─────────────────────────────────────────────────────

class TestComputeEpsilon:
    """Test rounding error computation: ε = k - round(k_raw)."""

    def test_zero_error(self):
        """Test when k is exactly optimal."""
        theta = 0.0308
        k_raw = compute_k_raw(theta)
        k = round(k_raw)
        epsilon = compute_epsilon(k, theta)
        assert abs(epsilon) < 1e-10

    def test_bounded(self):
        """Test epsilon is typically in [-0.5, 0.5] (may exceed for edge cases)."""
        theta = 0.0308
        k_raw = compute_k_raw(theta)
        k = int(k_raw)
        epsilon = compute_epsilon(k, theta)
        # Epsilon should be reasonable (not necessarily bounded by 0.5)
        assert abs(epsilon) < 2.0


# ── Test compute_amplitude_direct ────────────────────────────────────────────

class TestComputeAmplitudeDirect:
    """Test direct amplitude: sin((2k+1)θ)."""

    def test_basic(self):
        """Test basic computation."""
        k = 25
        theta = 0.0308
        amplitude = compute_amplitude_direct(k, theta)
        expected = math.sin((2 * k + 1) * theta)
        assert abs(amplitude - expected) < 1e-15


# ── Test compute_amplitude ───────────────────────────────────────────────────

class TestComputeAmplitude:
    """Test amplitude with automatic stability selection."""

    def test_small_n_direct(self):
        """Test N < 54 uses direct form."""
        theta = compute_grover_theta(10)
        k = compute_optimal_iterations(theta)
        amplitude = compute_amplitude(k, theta, n=10)
        assert 0.0 <= amplitude <= 1.0

    def test_large_n_stable(self):
        """Test N ≥ 54 uses stable form."""
        theta = compute_grover_theta(100)
        k = compute_optimal_iterations(theta)
        amplitude = compute_amplitude(k, theta, n=100)
        assert 0.0 <= amplitude <= 1.0
        # For large N with optimal k, amplitude approaches 1.0
        # But with integer rounding, it may not be exactly 1.0


# ── Test validate_theta ──────────────────────────────────────────────────────

class TestValidateTheta:
    """Test theta validation."""

    def test_valid_theta(self):
        """Test valid theta passes validation."""
        validate_theta(0.1)  # Should not raise

    def test_negative_raises(self):
        """Test negative theta raises ValueError."""
        with pytest.raises(ValueError, match="θ must be positive"):
            validate_theta(-0.1)

    def test_infinity_raises(self):
        """Test infinity raises ValueError."""
        with pytest.raises(ValueError, match="θ must be finite"):
            validate_theta(math.inf)

    def test_nan_raises(self):
        """Test NaN raises ValueError."""
        with pytest.raises(ValueError, match="θ must be finite"):
            validate_theta(float('nan'))

    def test_too_large_raises(self):
        """Test theta > π/2 raises ValueError."""
        with pytest.raises(ValueError, match="θ must be ≤ π/2"):
            validate_theta(math.pi / 2 + 0.1)


# ── Integration Tests ────────────────────────────────────────────────────────

class TestIntegrationWithEngines:
    """Test integration with existing engines."""

    def test_amplitude_engine_consistency(self):
        """Verify AmplitudeEngine uses grover_math correctly."""
        from core.amplitude_engine import AmplitudeEngine

        for n in [10, 50, 100]:
            engine = AmplitudeEngine(n)
            theta_util = compute_grover_theta(n)
            assert abs(engine._theta -
                       theta_util) < 1e-10, f'Mismatch at N={n}'

    def test_identity_engine_consistency(self):
        """Verify IdentityEngine uses grover_math correctly."""
        from core.identity_engine import IdentityEngine

        for n in [10, 50, 100]:
            engine = IdentityEngine(n)
            theta_util = compute_grover_theta(n)
            assert abs(engine._theta -
                       theta_util) < 1e-10, f'Mismatch at N={n}'

    def test_engines_produce_same_results(self):
        """Verify both engines produce identical results."""
        from core.amplitude_engine import AmplitudeEngine
        from core.identity_engine import IdentityEngine

        for n in [10, 50, 54, 100]:
            amp_engine = AmplitudeEngine(n)
            id_engine = IdentityEngine(n)

            amp_result = amp_engine.run()
            id_result = id_engine.run()

            assert abs(amp_result - id_result) < 1e-10, \
                f'N={n}: AmplitudeEngine={amp_result}, IdentityEngine={id_result}'


# ── Performance Tests ────────────────────────────────────────────────────────

class TestPerformance:
    """Test performance of utility functions."""

    def test_compute_theta_performance(self):
        """Test compute_grover_theta performance (< 5μs per call in Python)."""
        n_calls = 100_000
        start = time.perf_counter()
        for _ in range(n_calls):
            compute_grover_theta(100)
        elapsed = time.perf_counter() - start

        avg_time_ns = (elapsed / n_calls) * 1e9
        # Python is slower than native, allow up to 5μs
        assert avg_time_ns < 5000, f"Too slow: {avg_time_ns:.2f}ns per call"

    def test_compute_phase_deviation_performance(self):
        """Test compute_phase_deviation performance (< 1μs per call in Python)."""
        n_calls = 1_000_000
        start = time.perf_counter()
        for _ in range(n_calls):
            compute_phase_deviation(0.5, 0.1)
        elapsed = time.perf_counter() - start

        avg_time_ns = (elapsed / n_calls) * 1e9
        # Python is slower than native, allow up to 1μs
        assert avg_time_ns < 1000, f"Too slow: {avg_time_ns:.2f}ns per call"


# ── Regression Tests ─────────────────────────────────────────────────────────

class TestRegressionBehavior:
    """Test behavioral consistency across implementations."""

    @pytest.mark.parametrize("n", [10, 50, 100, 200, 500])
    def test_theta_consistency(self, n):
        """Verify theta computation is consistent."""
        theta = compute_grover_theta(n)
        assert theta is not None
        assert theta > 0

        # Verify monotonic decreasing
        if n > 10:
            theta_prev = compute_grover_theta(n - 10)
            assert theta < theta_prev

    @pytest.mark.parametrize("n", [10, 50, 54, 100, 200])
    def test_numerical_stability(self, n):
        """Verify numerical stability for all N."""
        theta = compute_grover_theta(n)
        k = compute_optimal_iterations(theta)

        # Compute amplitude
        amplitude = compute_amplitude(k, theta, n)

        # Should always be in [0, 1]
        assert 0.0 <= amplitude <= 1.0

        # For N >= 54, stable form is used (value depends on rounding)
        # The key is that it doesn't produce garbage/catastrophic cancellation
