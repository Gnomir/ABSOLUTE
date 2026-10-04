# -*- coding: utf-8 -*-
"""
Tests for core/utils/grover_math.py

Validates:
- Correctness of all mathematical computations
- Numerical stability for edge cases
- Performance meets requirements
- Backwards compatibility with original implementations
"""

import math
import pytest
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
    validate_theta,
)


# ── Tests for compute_grover_theta ────────────────────────────────────────

class TestComputeGroverTheta:
    """Test θ computation across all regimes."""
    
    def test_small_n_exact(self):
        """N ≤ 100: exact computation via arcsin."""
        theta = compute_grover_theta(10)
        expected = math.asin(math.sqrt(1.0 / 1024))
        assert theta == pytest.approx(expected, rel=1e-15)
    
    def test_n_zero(self):
        """N=0: single qubit."""
        theta = compute_grover_theta(0)
        expected = math.asin(math.sqrt(1.0 / 1.0))  # arcsin(1) = π/2
        assert theta == pytest.approx(math.pi / 2, rel=1e-15)
    
    def test_boundary_exact_threshold(self):
        """N=100: boundary between exact and log-scale."""
        theta = compute_grover_theta(100)
        # Should use exact formula
        expected = math.asin(math.sqrt(1.0 / 2**100))
        assert theta == pytest.approx(expected, rel=1e-15)
    
    def test_log_scale_range(self):
        """101 ≤ N ≤ 1023: log-scale computation."""
        theta = compute_grover_theta(500)
        # Should be very small but positive
        assert 0 < theta < 1e-50  # N=500 gives ~1e-76
        assert math.isfinite(theta)
    
    def test_boundary_log_threshold(self):
        """N=1023: upper bound of log-scale."""
        theta = compute_grover_theta(1023)
        assert theta > 0
        assert math.isfinite(theta)
    
    def test_underflow_protection(self):
        """N > 1023: returns None."""
        theta = compute_grover_theta(1024)
        assert theta is None
    
    def test_large_n(self):
        """N=2048: large qubit count."""
        theta = compute_grover_theta(2048)
        assert theta is None
    
    def test_negative_n_raises(self):
        """N < 0: should raise ValueError."""
        with pytest.raises(ValueError, match="non-negative"):
            compute_grover_theta(-1)
    
    def test_multiple_targets(self):
        """Test with M > 1 target states."""
        theta = compute_grover_theta(10, numerator=4)
        expected = math.asin(math.sqrt(4.0 / 1024))
        assert theta == pytest.approx(expected, rel=1e-15)

    def test_multi_target_regime_ii_matches_exact_arc(self):
        """M>1 regression (04.10.2026, audit/findings/K.md, fix ported from
        D:\\CORE aqoe_engine's Г1 2026-10-01): Regime II (54<=N<=1023) used to
        return the small-angle stand-in t=sqrt(M/2^N) instead of the real
        theta=asin(t). Error peaks near M/2^N=0.5 at up to ~10% absolute on
        theta. n=54, M=2**53 puts x exactly at 0.5 -- the documented worst
        case."""
        n, M = 54, 2 ** 53
        theta = compute_grover_theta(n, numerator=M)
        x = M / (2.0 ** n)
        exact = math.asin(math.sqrt(x))
        wrong_old_value = math.sqrt(x)
        assert theta == pytest.approx(exact, rel=1e-12)
        # the old bug would have returned wrong_old_value here instead
        assert abs(theta - wrong_old_value) > 0.07  # ~0.0783 rad gap, confirmed by hand

    def test_multi_target_regime_ii_sweep_against_direct_formula(self):
        """Sweep several (n, M) pairs across Regime II against
        math.asin(math.sqrt(M/2^n)) computed directly (not via log-space,
        unlike the function under test) -- an independent code path for the
        same exact closed-form identity, mirroring D:\\CORE's
        test_multi_target.py methodology at this precision regime."""
        for n, M in [(54, 1), (54, 2 ** 52), (100, 2 ** 99), (500, 1), (1023, 2 ** 1022)]:
            theta = compute_grover_theta(n, numerator=M)
            x = M / (2.0 ** n)
            exact = math.asin(math.sqrt(min(x, 1.0)))
            assert theta == pytest.approx(exact, rel=1e-9, abs=1e-300)

    def test_multi_target_m_equals_1_byte_identical_to_pre_fix(self):
        """Regression guard: the M=1 ladder must stay byte-identical across
        the fix (asin(t)==t to the bit for the tiny t produced when M=1),
        since every current production call site uses M=1 -- this fix must
        never change existing single-target numbers."""
        for n in (54, 100, 500, 1000, 1023):
            theta = compute_grover_theta(n, numerator=1.0)
            t_small_angle_stand_in = math.exp(0.5 * math.log(1.0) - n * 0.5 * math.log(2))
            assert theta == t_small_angle_stand_in  # exact bit-for-bit equality

    def test_multi_target_out_of_domain_numerator_does_not_raise(self):
        """M > 2^n (out-of-domain) must not crash asin() with a domain error
        -- the log_theta<=0 clamp added alongside this fix keeps t<=1."""
        theta = compute_grover_theta(60, numerator=2.0 ** 70)  # M >> 2^n
        assert theta is not None
        assert math.isfinite(theta)
        assert theta == pytest.approx(math.pi / 2, rel=1e-9)

    def test_performance(self):
        """Should compute in < 5μs (relaxed for Python)."""
        start = time.perf_counter()
        for _ in range(10000):
            compute_grover_theta(100)
        elapsed = time.perf_counter() - start
        avg_ns = (elapsed / 10000) * 1e9
        assert avg_ns < 10000  # 10μs generous for Python
    
    def test_ieee754_boundary(self):
        """N=53: just below IEEE 754 limit."""
        theta = compute_grover_theta(53)
        assert theta > 0
        assert math.isfinite(theta)
    
    def test_ieee754_limit(self):
        """N=54: at IEEE 754 precision limit."""
        theta = compute_grover_theta(54)
        assert theta > 0
        assert math.isfinite(theta)


# ── Tests for compute_phase_deviation ─────────────────────────────────────

class TestComputePhaseDeviation:
    """Test 2εθ formula."""
    
    def test_zero_epsilon(self):
        """ε = 0: no phase deviation."""
        result = compute_phase_deviation(0.0, 0.1)
        assert result == 0.0
    
    def test_positive_epsilon(self):
        """ε > 0: positive phase deviation."""
        result = compute_phase_deviation(0.5, 0.1)
        expected = 2.0 * 0.5 * 0.1
        assert result == pytest.approx(expected)
    
    def test_negative_epsilon(self):
        """ε < 0: negative phase deviation."""
        result = compute_phase_deviation(-0.5, 0.1)
        expected = 2.0 * (-0.5) * 0.1
        assert result == pytest.approx(expected)
    
    def test_large_theta(self):
        """Large θ value."""
        result = compute_phase_deviation(0.3, math.pi / 4)
        expected = 2.0 * 0.3 * (math.pi / 4)
        assert result == pytest.approx(expected)
    
    def test_small_theta(self):
        """Very small θ value."""
        result = compute_phase_deviation(0.5, 1e-100)
        expected = 1e-100
        assert result == pytest.approx(expected)


# ── Tests for compute_k_raw ───────────────────────────────────────────────

class TestComputeKRaw:
    """Test π/(4θ) - 0.5 formula."""
    
    def test_typical_theta(self):
        """N=10: typical qubit count."""
        theta = compute_grover_theta(10)
        k_raw = compute_k_raw(theta)
        expected = math.pi / (4 * theta) - 0.5
        assert k_raw == pytest.approx(expected)
        # Should be close to 25
        assert abs(k_raw - 25.0) < 1.0
    
    def test_small_theta(self):
        """Small θ: large k_raw."""
        theta = 0.001
        k_raw = compute_k_raw(theta)
        expected = math.pi / (4 * 0.001) - 0.5
        assert k_raw == pytest.approx(expected)
        assert k_raw > 700
    
    def test_large_theta(self):
        """Large θ: small k_raw."""
        theta = math.pi / 4
        k_raw = compute_k_raw(theta)
        assert k_raw == pytest.approx(0.5)


# ── Tests for compute_optimal_iterations ──────────────────────────────────

class TestComputeOptimalIterations:
    """Test k computation with overflow protection."""
    
    def test_typical_case(self):
        """N=10: typical case."""
        theta = compute_grover_theta(10)
        k = compute_optimal_iterations(theta)
        assert k == 25  # Known value for N=10
    
    def test_small_theta(self):
        """Small θ: iterations capped."""
        theta = 1e-308
        k = compute_optimal_iterations(theta)
        assert k == 10**9  # Cap applied
    
    def test_custom_cap(self):
        """Custom cap value."""
        theta = 0.001
        k = compute_optimal_iterations(theta, cap=1000)
        assert k <= 1000
    
    def test_zero_theta(self):
        """θ = 0: should return cap."""
        k = compute_optimal_iterations(0.0)
        assert k == 10**9
    
    def test_negative_theta(self):
        """θ < 0: should return cap."""
        k = compute_optimal_iterations(-0.1)
        assert k == 10**9


# ── Tests for compute_amplitude_stable ────────────────────────────────────

class TestComputeAmplitudeStable:
    """Test cos²(φ) stable amplitude computation."""
    
    def test_zero_phase(self):
        """φ = 0: cos²(0) = 1."""
        result = compute_amplitude_stable(0.0)
        assert result == pytest.approx(1.0)
    
    def test_pi_over_4(self):
        """φ = π/4: cos²(π/4) = 0.5."""
        result = compute_amplitude_stable(math.pi / 4)
        assert result == pytest.approx(0.5, rel=1e-15)
    
    def test_pi_over_2(self):
        """φ = π/2: cos²(π/2) = 0."""
        result = compute_amplitude_stable(math.pi / 2)
        assert result == pytest.approx(0.0, abs=1e-15)
    
    def test_clamping_negative(self):
        """Result clamped to [0, 1] for extreme values."""
        result = compute_amplitude_stable(10.0)
        assert 0.0 <= result <= 1.0
    
    def test_small_phase(self):
        """φ → 0: amplitude → 1."""
        result = compute_amplitude_stable(1e-10)
        assert result > 0.999999999


# ── Tests for compute_grover_gradient ─────────────────────────────────────

class TestComputeGroverGradient:
    """Test 2θ·sin(4εθ) gradient computation."""
    
    def test_zero_epsilon(self):
        """ε = 0: gradient = 0."""
        result = compute_grover_gradient(0.0, 0.1)
        assert result == pytest.approx(0.0, abs=1e-15)
    
    def test_typical_values(self):
        """Typical ε and θ."""
        result = compute_grover_gradient(0.5, 0.1)
        expected = 2.0 * 0.1 * math.sin(4.0 * 0.5 * 0.1)
        assert result == pytest.approx(expected)
    
    def test_small_theta(self):
        """Small θ: small gradient."""
        result = compute_grover_gradient(0.5, 1e-100)
        assert abs(result) < 1e-99


# ── Tests for compute_epsilon ─────────────────────────────────────────────

class TestComputeEpsilon:
    """Test rounding error computation."""
    
    def test_zero_error(self):
        """k = round(k_raw): ε = 0."""
        theta = compute_grover_theta(10)
        k_raw = compute_k_raw(theta)
        k = round(k_raw)
        epsilon = compute_epsilon(k, theta)
        assert epsilon == pytest.approx(0.0, abs=1e-15)
    
    def test_half_error(self):
        """k = k_raw + 1 gives a raw (k - k_raw) of ~1.0, but compute_epsilon's
        own documented contract is "ε ∈ [-0.5, 0.5]" -- so the result must be
        clamped to the boundary (0.5), not returned as the raw, out-of-range
        arithmetic difference.

        2026-08-12 audit fix: this test previously asserted the OPPOSITE
        (epsilon ~= 1.0, "not 0.5") -- i.e. it enshrined compute_epsilon()
        NOT enforcing its own documented range as correct behavior. That was
        the exact bug (unclamped epsilon feeding compute_amplitude_stable()
        and silently producing P=0.0 instead of P->1.0 for qubits >= ~110)
        found live during the independent audit and fixed centrally in
        compute_epsilon() itself -- see its docstring for the 4-instances-of-
        the-same-bug history. This test now checks the clamp, not the raw
        unclamped subtraction.
        """
        theta = compute_grover_theta(10)
        k_raw = compute_k_raw(theta)
        k = round(k_raw) + 1
        epsilon = compute_epsilon(k, theta)
        assert epsilon == pytest.approx(0.5, abs=1e-9)

    def test_epsilon_stays_in_range_when_iteration_cap_triggers(self):
        """2026-08-12 audit regression test: for qubits large enough that
        compute_optimal_iterations() falls back to GROVER_ITERATIONS_CAP
        (k_raw > 1e17, roughly qubits >= 110), k_raw itself is astronomically
        larger than the capped k. Before the fix, compute_epsilon() returned
        the raw (huge, negative) k - k_raw difference instead of clamping to
        its own documented [-0.5, 0.5] contract, and feeding that into
        compute_amplitude_stable() silently produced P=0.0 instead of the
        mathematically correct P->1.0 (verified live against AmplitudeEngine,
        which has always clamped this manually in its own constructor)."""
        for n in (110, 150, 300, 500, 1000, 1023):
            theta = compute_grover_theta(n)
            assert theta is not None, f"n={n} should still be in the log-scale regime"
            k = compute_optimal_iterations(theta)
            epsilon = compute_epsilon(k, theta)
            assert -0.5 <= epsilon <= 0.5, f"n={n}: epsilon={epsilon} escaped [-0.5, 0.5]"
            phase = compute_phase_deviation(epsilon, theta)
            P = compute_amplitude_stable(phase)
            assert P == pytest.approx(1.0, abs=1e-9), f"n={n}: P={P}, expected ~1.0"

    def test_compute_amplitude_public_api_matches_amplitude_engine(self):
        """compute_amplitude() is the public dispatcher (not just the
        internal compute_epsilon/compute_amplitude_stable pair) -- must not
        regress independently of them."""
        from core.amplitude_engine import AmplitudeEngine
        for n in (107, 200, 1023):
            theta = compute_grover_theta(n)
            k = compute_optimal_iterations(theta)
            via_dispatcher = compute_amplitude(k, theta, n)
            via_engine = AmplitudeEngine(n).run()
            assert via_dispatcher == pytest.approx(via_engine, abs=1e-9)


# ── Tests for compute_amplitude ───────────────────────────────────────────

class TestComputeAmplitude:
    """Test automatic stability selection."""
    
    def test_small_n_direct(self):
        """N < 54: uses direct form."""
        theta = compute_grover_theta(10)
        k = 25
        result = compute_amplitude(k, theta, 10)
        expected = abs(math.sin((2 * k + 1) * theta))
        assert result == pytest.approx(expected, rel=1e-15)
    
    def test_large_n_stable(self):
        """N ≥ 54: uses stable form."""
        theta = compute_grover_theta(60)
        k = compute_optimal_iterations(theta)
        result = compute_amplitude(k, theta, 60)
        # Should be in [0, 1]
        assert 0.0 <= result <= 1.0
        # Should NOT be garbage (NaN or Inf)
        assert math.isfinite(result)
    
    def test_boundary_n54(self):
        """N = 54: uses stable form."""
        theta = compute_grover_theta(54)
        k = compute_optimal_iterations(theta)
        result = compute_amplitude(k, theta, 54)
        assert 0.0 <= result <= 1.0
        assert math.isfinite(result)


# ── Tests for validate_theta ──────────────────────────────────────────────

class TestValidateTheta:
    """Test theta validation."""
    
    def test_valid_theta(self):
        """Valid theta: no exception."""
        validate_theta(0.1, "test")
    
    def test_zero_theta_raises(self):
        """θ = 0: should raise ValueError."""
        with pytest.raises(ValueError, match="positive"):
            validate_theta(0.0, "test")
    
    def test_negative_theta_raises(self):
        """θ < 0: should raise ValueError."""
        with pytest.raises(ValueError, match="positive"):
            validate_theta(-0.1, "test")
    
    def test_inf_theta_raises(self):
        """θ = ∞: should raise ValueError."""
        with pytest.raises(ValueError, match="finite"):
            validate_theta(float('inf'), "test")
    
    def test_nan_theta_raises(self):
        """θ = NaN: should raise ValueError."""
        with pytest.raises(ValueError, match="finite"):
            validate_theta(float('nan'), "test")
    
    def test_too_large_theta_raises(self):
        """θ > π/2: should raise ValueError."""
        with pytest.raises(ValueError, match="≤ π/2"):
            validate_theta(2.0, "test")


# ── Integration Tests ─────────────────────────────────────────────────────

class TestIntegration:
    """Test complete computation pipeline."""
    
    def test_full_pipeline_n10(self):
        """Complete pipeline for N=10."""
        # Step 1: Compute theta
        theta = compute_grover_theta(10)
        assert theta > 0
        
        # Step 2: Compute k
        k = compute_optimal_iterations(theta)
        assert k == 25
        
        # Step 3: Compute amplitude
        amplitude = compute_amplitude(k, theta, 10)
        assert 0.0 <= amplitude <= 1.0
        # For N=10 with optimal k, amplitude should be close to 1
        assert amplitude > 0.99
    
    def test_full_pipeline_n100(self):
        """Complete pipeline for N=100."""
        theta = compute_grover_theta(100)
        assert theta > 0
        
        k = compute_optimal_iterations(theta)
        assert k > 0
        
        amplitude = compute_amplitude(k, theta, 100)
        assert 0.0 <= amplitude <= 1.0
        assert math.isfinite(amplitude)
    
    def test_full_pipeline_n1000(self):
        """Complete pipeline for N=1000 (large)."""
        theta = compute_grover_theta(1000)
        assert theta > 0
        assert theta < 1e-100
        
        k = compute_optimal_iterations(theta)
        assert k == 10**9  # Capped
        
        amplitude = compute_amplitude(k, theta, 1000)
        assert 0.0 <= amplitude <= 1.0
        assert math.isfinite(amplitude)
    
    def test_gradient_computation(self):
        """Complete gradient pipeline."""
        theta = compute_grover_theta(10)
        epsilon = compute_epsilon(25, theta)
        gradient = compute_grover_gradient(epsilon, theta)
        assert math.isfinite(gradient)
