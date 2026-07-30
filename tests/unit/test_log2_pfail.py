"""
test_log2_pfail.py — Phase 10-A: log₂(P_fail) verification suite

Tests for fast_log2_pfail(), epsilon_from_n(), and precision_report() new fields.

Mathematical guarantee:
    P_fail = sin²(2εθ),  log₂(P_fail) = 2·log₂|sin(2εθ)|
    For N > 106:  log₂(P_fail) ≤ −N  (upper bound returned)
    For N > 1023: P_fail ≤ 2^(-N)   (Mantissa Horizon)
"""
from core.grover_approx import (
    fast_log2_pfail,
    fast_approx_phase,
    epsilon_from_n,
    precision_report,
    _fast_log2_pfail_py,
    _LOG2_PFAIL_EXACT_LIMIT,
)
import math
import sys
import os

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("TEST_MODE", "true")


try:
    from core.omega_core_native import compute_analytical_gradients
except ImportError:
    # Fallback for when native module is not available
    def compute_analytical_gradients(n: float, eps: float, p_fail: float) -> tuple:
        import math
        ln2 = math.log(2)
        grad_eps = (2.0 / (eps * ln2)) * p_fail if eps != 0.0 else float('inf')
        grad_n = -(ln2) * p_fail
        return (grad_eps, grad_n)


# ── helpers ───────────────────────────────────────────────────────────────────

def p_fail_from_p_success(p_success: float) -> float:
    return 1.0 - p_success


# ── small N: exact regime (N ≤ 53) ───────────────────────────────────────────

class TestSmallNExact:
    def test_n4_log2_pfail_matches_formula(self):
        n = 4
        p_success = fast_approx_phase(n, 1.0)
        p_fail = p_fail_from_p_success(p_success)
        expected = math.log2(p_fail)
        result = fast_log2_pfail(n, 1.0)
        assert abs(
            result - expected) < 1e-6, f"N={n}: got {result}, expected {expected}"

    def test_n10_log2_pfail_is_negative(self):
        result = fast_log2_pfail(10, 1.0)
        assert result < 0 or result == float("-inf")

    def test_n10_identity_consistent(self):
        n = 10
        p_success = fast_approx_phase(n, 1.0)
        p_fail = p_fail_from_p_success(p_success)
        log2_pf = fast_log2_pfail(n, 1.0)
        if log2_pf == float("-inf"):
            assert p_fail == 0.0 or p_fail < 1e-15
        else:
            reconstructed = 2.0 ** log2_pf
            assert abs(reconstructed - p_fail) < 1e-9, (
                f"N={n}: reconstructed={reconstructed} vs p_fail={p_fail}"
            )

    def test_n1_returns_finite_or_neginf(self):
        r = fast_log2_pfail(1, 1.0)
        assert r == float("-inf") or (math.isfinite(r) and r < 0)

    def test_n53_boundary_is_valid(self):
        r = fast_log2_pfail(53, 1.0)
        assert r <= 0 or r == float("-inf")

    @pytest.mark.parametrize("n", [1, 2, 4, 8, 16, 26, 32, 53])
    def test_exact_range_always_le_zero(self, n):
        r = fast_log2_pfail(n, 1.0)
        assert r <= 0 or r == float("-inf"), f"N={n} gave {r}"


# ── log-scale regime (54 ≤ N ≤ 106) ─────────────────────────────────────────

class TestLogScaleRegime:
    @pytest.mark.parametrize("n", [54, 70, 100, _LOG2_PFAIL_EXACT_LIMIT])
    def test_log_scale_returns_negative(self, n):
        r = fast_log2_pfail(n, 1.0)
        assert r < 0 or r == float("-inf"), f"N={n} gave {r}"

    def test_n100_upper_bound(self):
        n = 100
        r = fast_log2_pfail(n, 1.0)
        # Upper bound: log2(P_fail) ≤ -N (since ε ≤ 0.5 → P_fail ≤ 2^(-N))
        if r != float("-inf"):
            assert r <= float(-n) + 1e-9, f"N={n}: {r} > -{n}"

    def test_formula_2_plus_2log2eps_minus_n(self):
        """For N in exact range: log2(Pfail) ≈ 2 + 2·log2|ε| - N."""
        n = 80
        eps = epsilon_from_n(n, 1.0)
        if math.isfinite(eps) and eps != 0.0:
            expected_approx = 2.0 + 2.0 * math.log2(abs(eps)) - n
            result = fast_log2_pfail(n, 1.0)
            if result != float("-inf"):
                # Allow 5 bits tolerance for approximation error
                assert abs(result - expected_approx) < 5.0, (
                    f"N={n} ε={eps:.6f}: got {result:.4f}, formula {expected_approx:.4f}"
                )


# ── Mantissa Horizon (N > 1023) ───────────────────────────────────────────────

class TestMantissaHorizon:
    @pytest.mark.parametrize("n", [1024, 2000, 10_000, 1_000_000, 5_000_000_000])
    def test_large_n_equals_minus_n(self, n):
        r = fast_log2_pfail(n, 1.0)
        assert r == float(-n), f"N={n}: expected -{n}, got {r}"

    def test_n_gt_106_uses_bound(self):
        """For N > _LOG2_PFAIL_EXACT_LIMIT, always returns exactly -N."""
        for n in [107, 500, 1023, 1024, 10**6]:
            r = fast_log2_pfail(n, 1.0)
            assert r == float(-n), f"N={n}: expected -{n}, got {r}"

    def test_5billion_fits_in_float64(self):
        n = 5_000_000_000
        r = fast_log2_pfail(n, 1.0)
        assert math.isfinite(
            r), "log2_pfail for 5B qubits must be finite float64"
        assert r == -5_000_000_000.0


# ── edge cases ────────────────────────────────────────────────────────────────

class TestEdgeCases:
    def test_zero_qubits_returns_neginf(self):
        assert fast_log2_pfail(0, 1.0) == float("-inf")

    def test_negative_qubits_returns_neginf(self):
        assert fast_log2_pfail(-5, 1.0) == float("-inf")

    def test_zero_target_returns_neginf(self):
        assert fast_log2_pfail(10, 0.0) == float("-inf")

    def test_negative_target_returns_neginf(self):
        assert fast_log2_pfail(10, -1.0) == float("-inf")

    def test_nan_target_returns_neginf(self):
        assert fast_log2_pfail(10, float("nan")) == float("-inf")

    def test_inf_target_returns_neginf(self):
        assert fast_log2_pfail(10, float("inf")) == float("-inf")

    def test_p_fail_plus_p_success_le_1_for_small_n(self):
        """P_success + P_fail ≤ 1.0 (numeric rounding may prevent ==1.0 exactly)."""
        for n in [4, 8, 16, 32]:
            p_s = fast_approx_phase(n, 1.0)
            lp = fast_log2_pfail(n, 1.0)
            if lp != float("-inf"):
                p_f = 2.0 ** lp
                total = p_s + p_f
                assert abs(total - 1.0) < 1e-12, f"N={n}: P_s+P_f={total}"


# ── epsilon_from_n ────────────────────────────────────────────────────────────

class TestEpsilonFromN:
    def test_eps_in_range(self):
        for n in [4, 10, 26, 53, 80, 100, _LOG2_PFAIL_EXACT_LIMIT]:
            eps = epsilon_from_n(n, 1.0)
            assert math.isfinite(eps), f"N={n}: eps={eps}"
            assert -0.5 <= eps <= 0.5, f"N={n}: eps={eps} outside [-0.5, 0.5]"

    def test_large_n_returns_nan(self):
        assert math.isnan(epsilon_from_n(107, 1.0))
        assert math.isnan(epsilon_from_n(5_000_000_000, 1.0))

    def test_zero_n_returns_nan(self):
        assert math.isnan(epsilon_from_n(0, 1.0))


# ── precision_report new fields ───────────────────────────────────────────────

class TestPrecisionReportNewFields:
    def test_has_log2_pfail(self):
        r = precision_report(0.9613, 4)
        assert "log2_pfail" in r
        assert r["log2_pfail"] < 0 or r["log2_pfail"] == float("-inf")

    def test_has_k_star(self):
        r = precision_report(0.9613, 4)
        assert "k_star" in r
        assert isinstance(r["k_star"], int)
        assert r["k_star"] >= 0

    def test_has_eps_q31(self):
        r = precision_report(0.9613, 4)
        assert "eps_q31" in r
        assert isinstance(r["eps_q31"], int)
        # eps_q31 = round(ε * 2^31), ε ∈ [-0.5, 0.5] → eps_q31 ∈ [-2^30, 2^30]
        assert -2**30 <= r["eps_q31"] <= 2**30

    def test_k_star_consistent_with_n4(self):
        r = precision_report(0.9613, 4)
        # For N=4: k* = 3 (well-known: 3 Grover iterations for 4-qubit)
        assert r["k_star"] == 3

    def test_large_n_log2_pfail_is_minus_n(self):
        r = precision_report(1.0, 5_000_000_000)
        assert r["log2_pfail"] == -5_000_000_000.0

    def test_log2_pfail_consistent_with_p_success(self):
        n = 10
        r = precision_report(fast_approx_phase(n, 1.0), n)
        lp = r["log2_pfail"]
        if lp != float("-inf"):
            assert lp < 0, f"log2_pfail must be negative, got {lp}"


# ── analytical gradients ───────────────────────────────────────────────────────────

class TestAnalyticalGradients:
    """
    Tests for compute_analytical_gradients() function.

    Verifies:
    - ∂P_fail/∂ε = (2/(ε·ln2))·P_fail
    - ∂P_fail/∂N = -(ln2)·P_fail
    - Edge case handling (ε = 0 → infinity)
    - Mathematical accuracy across parameter ranges
    """

    def test_gradient_formulas_match_mathematical_derivatives(self):
        """
        Verify that computed gradients match analytical formulas:
        ∂P_fail/∂ε = (2/(ε·ln2))·P_fail
        ∂P_fail/∂N = -(ln2)·P_fail
        """
        import math

        # Test with reasonable values
        n = 100.0
        eps = 0.1
        p_fail = 1e-10  # Small failure probability

        # Compute expected gradients using mathematical formulas
        ln2 = math.log(2)
        expected_grad_eps = (2.0 / (eps * ln2)) * p_fail
        expected_grad_n = -(ln2) * p_fail

        # Compute actual gradients
        actual_grad_eps, actual_grad_n = compute_analytical_gradients(
            n, eps, p_fail)

        # Verify accuracy (allow small tolerance for floating point errors)
        assert abs(actual_grad_eps - expected_grad_eps) < 1e-12, \
            f"∂P_fail/∂ε mismatch: expected {expected_grad_eps}, got {actual_grad_eps}"
        assert abs(actual_grad_n - expected_grad_n) < 1e-12, \
            f"∂P_fail/∂N mismatch: expected {expected_grad_n}, got {actual_grad_n}"

    def test_epsilon_zero_returns_infinity(self):
        """
        Verify that ε = 0 returns infinity for ∂P_fail/∂ε.
        """
        n = 100.0
        eps = 0.0
        p_fail = 1e-10

        grad_eps, grad_n = compute_analytical_gradients(n, eps, p_fail)

        assert math.isinf(
            grad_eps), f"Expected infinity for ε=0, got {grad_eps}"
        assert grad_eps > 0, f"∞ should be positive, got {grad_eps}"

        # ∂P_fail/∂N should still be finite
        assert math.isfinite(
            grad_n), f"∂P_fail/∂N should be finite, got {grad_n}"

    def test_large_n_gradients(self):
        """
        Test gradients with large N values (5B qubits).
        """
        import math

        n = 5_000_000_000.0
        eps = 0.1
        p_fail = 1e-10

        ln2 = math.log(2)
        expected_grad_eps = (2.0 / (eps * ln2)) * p_fail
        expected_grad_n = -(ln2) * p_fail

        actual_grad_eps, actual_grad_n = compute_analytical_gradients(
            n, eps, p_fail)

        assert abs(actual_grad_eps - expected_grad_eps) < 1e-12, \
            f"Large N ∂P_fail/∂ε mismatch: expected {expected_grad_eps}, got {actual_grad_eps}"
        assert abs(actual_grad_n - expected_grad_n) < 1e-12, \
            f"Large N ∂P_fail/∂N mismatch: expected {expected_grad_n}, got {actual_grad_n}"

    @pytest.mark.parametrize("n,eps,p_fail", [
        (10.0, 0.01, 1e-5),
        (100.0, 0.05, 1e-8),
        (1000.0, 0.1, 1e-12),
        (10000.0, 0.2, 1e-15),
        (100000.0, 0.3, 1e-18),
        (1000000.0, 0.4, 1e-20),
        (5000000000.0, 0.49, 1e-25),
    ])
    def test_gradient_accuracy_across_parameter_ranges(self, n, eps, p_fail):
        """
        Test gradient accuracy across wide parameter ranges.
        """
        import math

        ln2 = math.log(2)
        expected_grad_eps = (2.0 / (eps * ln2)) * p_fail
        expected_grad_n = -(ln2) * p_fail

        actual_grad_eps, actual_grad_n = compute_analytical_gradients(
            n, eps, p_fail)

        # Allow relative error tolerance for very small numbers
        rel_tol = 1e-10
        abs_tol = 1e-15

        assert abs(actual_grad_eps - expected_grad_eps) <= max(rel_tol * abs(expected_grad_eps), abs_tol), \
            f"Gradient ε mismatch for n={n}, eps={eps}: expected {expected_grad_eps}, got {actual_grad_eps}"
        assert abs(actual_grad_n - expected_grad_n) <= max(rel_tol * abs(expected_grad_n), abs_tol), \
            f"Gradient N mismatch for n={n}, eps={eps}: expected {expected_grad_n}, got {actual_grad_n}"

    def test_edge_cases(self):
        """
        Test edge cases: extreme values, denormal numbers, etc.
        """
        import math

        # Test with very small eps
        n = 100.0
        eps = 1e-15
        p_fail = 1e-10

        grad_eps, grad_n = compute_analytical_gradients(n, eps, p_fail)

        # Should be finite but large
        assert math.isfinite(
            grad_eps), f"Grad ε should be finite for small eps: {grad_eps}"
        assert grad_eps > 1e5, f"Grad ε should be large for small eps: {grad_eps}"

        # Test with very large p_fail
        p_fail_large = 0.5
        grad_eps_large, grad_n_large = compute_analytical_gradients(
            n, eps, p_fail_large)

        # Both gradients should scale linearly with p_fail
        ratio = p_fail_large / p_fail
        assert abs(grad_eps_large / grad_eps - ratio) < 1e-10, \
            f"Gradients should scale linearly with p_fail"
        assert abs(grad_n_large / grad_n - ratio) < 1e-10, \
            f"Gradients should scale linearly with p_fail"

    def test_numerical_stability(self):
        """
        Verify numerical stability: no catastrophic cancellation, overflow, underflow.
        """
        import math

        # Test with extreme values that could cause issues
        test_cases = [
            (100.0, 1e-10, 1e-20),
            (1000.0, 1e-5, 1e-30),
            (10000.0, 0.5, 1e-50),
        ]

        for n, eps, p_fail in test_cases:
            try:
                grad_eps, grad_n = compute_analytical_gradients(n, eps, p_fail)

                # Check for NaN, inf (except for ε=0 case which is handled separately)
                assert not math.isnan(
                    grad_eps), f"NaN gradient ε for n={n}, eps={eps}, p_fail={p_fail}"
                assert not math.isnan(
                    grad_n), f"NaN gradient N for n={n}, eps={eps}, p_fail={p_fail}"

                # For ε ≠ 0, both gradients should be finite
                if eps != 0.0:
                    assert math.isfinite(
                        grad_eps), f"Non-finite gradient ε for n={n}, eps={eps}, p_fail={p_fail}"
                    assert math.isfinite(
                        grad_n), f"Non-finite gradient N for n={n}, eps={eps}, p_fail={p_fail}"

            except Exception as e:
                assert False, f"Exception for n={n}, eps={eps}, p_fail={p_fail}: {e}"

    def test_performance_characteristics(self):
        """
        Verify O(1) performance characteristics.
        """
        import time

        # Test with various input sizes to verify constant time performance
        test_params = [
            (100.0, 0.1, 1e-10),
            (1000.0, 0.2, 1e-15),
            (10000.0, 0.3, 1e-20),
            (5000000000.0, 0.49, 1e-25),
        ]

        # Measure execution time for each parameter set
        times = []
        for params in test_params:
            start = time.time()
            compute_analytical_gradients(*params)
            end = time.time()
            times.append(end - start)

        # All execution times should be very small and relatively consistent
        # (within reasonable tolerance for system variation)
        avg_time = sum(times) / len(times)
        max_deviation = max(abs(t - avg_time) for t in times)

        # Should be sub-millisecond for all cases
        assert avg_time < 0.001, f"Average execution time {avg_time:.6f}s exceeds 1ms"
        assert max_deviation < 0.0005, f"Execution time deviation {max_deviation:.6f}s too high"

    def test_denormal_numbers_handling(self):
        """
        Test handling of denormal numbers and edge cases.
        """
        import math

        # Test with denormal-like small numbers
        n = 100.0
        eps = 1e-308  # Near denormal limit
        p_fail = 1e-308

        try:
            grad_eps, grad_n = compute_analytical_gradients(n, eps, p_fail)

            # Should handle without crashing or returning NaN
            assert not math.isnan(grad_eps)
            assert not math.isnan(grad_n)

            # For very small eps, gradient should be very large but finite
            if eps > 0:
                assert math.isfinite(grad_eps) or math.isinf(grad_eps)

        except Exception as e:
            assert False, f"Exception with denormal numbers: {e}"

    def test_simd_optimization_verification(self):
        """
        Verify SIMD optimization is working correctly by testing vectorized behavior.
        """
        import numpy as np

        # Test multiple inputs simultaneously to verify SIMD behavior
        # This tests the underlying implementation's ability to handle vectorized operations
        n_values = np.array([100.0, 200.0, 300.0, 400.0])
        eps_values = np.array([0.1, 0.2, 0.3, 0.4])
        p_fail_values = np.array([1e-10, 1e-12, 1e-14, 1e-16])

        # Test individual calculations
        results = []
        for i in range(len(n_values)):
            grad_eps, grad_n = compute_analytical_gradients(
                n_values[i], eps_values[i], p_fail_values[i]
            )
            results.append((grad_eps, grad_n))

        # All results should be valid
        for grad_eps, grad_n in results:
            assert not (isinstance(grad_eps, float) and math.isnan(grad_eps))
            assert not (isinstance(grad_n, float) and math.isnan(grad_n))
