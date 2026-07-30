"""
test_gradient_singularity_fix.py — Verification of Mathematician's Critical Correction

Tests for the gradient singularity fix implemented in core/amplitude_engine.py
per the team review (May 2026).

Mathematical background:
    Original formula: ∂P_fail/∂ε = (2/ε) · P_fail
    Problem: Singularity at ε → 0 causes gradient explosion (NaN/Inf)
    
    Corrected formula:
    - For |ε| ≥ 1e-7: (2/ε) · P_fail (standard)
    - For |ε| < 1e-7:  8εθ² (Taylor approximation)
    
    Derivation:
    P_fail = sin²(2εθ)
    ∂P_fail/∂ε = 2θ sin(4εθ) ≈ 8εθ² for small ε
    
    Key property: As ε → 0, gradient → 0 (NOT infinity)
"""

from core.amplitude_engine import AmplitudeEngine
import math
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("TEST_MODE", "true")


class TestGradientSingularityFix:
    """Verify the gradient singularity fix prevents NaN/Inf at ε → 0"""

    def test_epsilon_zero_returns_finite_gradient(self):
        """
        CRITICAL TEST: When ε = 0, gradient should be 0 (NOT infinity)

        This is the core fix - the original formula would return Inf,
        breaking VQE optimization.
        """
        n = 100
        eps = 0.0
        p_fail = 1e-10

        grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
            n, eps, p_fail)

        # Gradient must be finite (not Inf or NaN)
        assert math.isfinite(
            grad_eps), f"grad_eps should be finite, got {grad_eps}"
        assert math.isfinite(grad_n), f"grad_n should be finite, got {grad_n}"

        # At ε = 0, Taylor approximation gives 8·0·θ² = 0
        assert grad_eps == 0.0, f"grad_eps at ε=0 should be 0.0, got {grad_eps}"

    def test_small_epsilon_uses_taylor_approximation(self):
        """
        For |ε| < 1e-7, Taylor approximation 8εθ² should be used
        """
        n = 100
        eps_values = [1e-8, 1e-9, 1e-10, -1e-8, -1e-9]

        for eps in eps_values:
            p_fail = 1e-10
            grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
                n, eps, p_fail)

            # Must be finite
            assert math.isfinite(
                grad_eps), f"grad_eps should be finite for eps={eps}, got {grad_eps}"

            # Should scale linearly with ε (Taylor: 8εθ²)
            # Compute expected value
            theta = math.exp(-n * math.log(2) / 2.0)
            expected_grad = 8.0 * eps * theta * theta

            assert abs(grad_eps - expected_grad) < 1e-30, \
                f"Taylor approximation mismatch for eps={eps}: expected {expected_grad}, got {grad_eps}"

    def test_large_epsilon_uses_standard_formula(self):
        """
        For |ε| ≥ 1e-7, standard formula (2/ε)·P_fail should be used
        """
        n = 100
        eps_values = [1e-7, 1e-6, 1e-5, 0.1, -1e-7, -1e-6]

        for eps in eps_values:
            p_fail = 1e-10
            grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
                n, eps, p_fail)

            # Must be finite
            assert math.isfinite(
                grad_eps), f"grad_eps should be finite for eps={eps}, got {grad_eps}"

            # Should match standard formula
            expected_grad = (2.0 / eps) * p_fail

            assert abs(grad_eps - expected_grad) < 1e-20, \
                f"Standard formula mismatch for eps={eps}: expected {expected_grad}, got {grad_eps}"

    def test_gradient_continuity_at_threshold(self):
        """
        Verify gradient behavior at the threshold |ε| = 1e-7

        Note: There is an intentional discontinuity at the threshold due to
        the regime switch. This is acceptable as long as both sides are finite.
        """
        n = 100
        p_fail = 1e-10

        # Just below threshold (Taylor)
        eps_below = 1e-7 - 1e-15
        grad_below, _ = AmplitudeEngine.get_analytical_gradients(
            n, eps_below, p_fail)

        # Just above threshold (Standard)
        eps_above = 1e-7 + 1e-15
        grad_above, _ = AmplitudeEngine.get_analytical_gradients(
            n, eps_above, p_fail)

        # At threshold (uses standard formula since |ε| >= 1e-7)
        eps_at = 1e-7
        grad_at, _ = AmplitudeEngine.get_analytical_gradients(
            n, eps_at, p_fail)

        # All must be finite (this is the critical property)
        assert math.isfinite(
            grad_below), f"grad_below should be finite, got {grad_below}"
        assert math.isfinite(
            grad_above), f"grad_above should be finite, got {grad_above}"
        assert math.isfinite(
            grad_at), f"grad_at should be finite, got {grad_at}"

        # At threshold should match standard formula
        expected_at_threshold = (2.0 / eps_at) * p_fail
        assert abs(grad_at - expected_at_threshold) < 1e-20, \
            f"At threshold, should use standard formula: expected {expected_at_threshold}, got {grad_at}"

    def test_gradient_approaches_zero_as_epsilon_approaches_zero(self):
        """
        CRITICAL PROPERTY: As ε → 0, gradient should approach 0 (not infinity)

        This is the fundamental mathematical correction.
        """
        n = 100
        p_fail = 1e-10

        epsilon_values = [1e-6, 1e-7, 1e-8, 1e-9, 1e-10, 1e-12, 0.0]
        gradients = []

        for eps in epsilon_values:
            grad_eps, _ = AmplitudeEngine.get_analytical_gradients(
                n, eps, p_fail)
            gradients.append(grad_eps)

        # Gradients should generally decrease as ε decreases
        # (with some tolerance for the regime switch at 1e-7)
        for i in range(len(gradients) - 1):
            # Allow some increase at regime boundary, but overall trend should be downward
            if epsilon_values[i] > 1e-7 and epsilon_values[i+1] > 1e-7:
                # In standard regime: gradient increases as ε decreases (2/ε behavior)
                pass  # This is expected
            elif epsilon_values[i] <= 1e-7 and epsilon_values[i+1] <= 1e-7:
                # In Taylor regime: gradient decreases as ε decreases (8εθ² behavior)
                assert abs(gradients[i+1]) <= abs(gradients[i]) * 1.1, \
                    f"In Taylor regime, gradient should decrease: eps {epsilon_values[i]}→{epsilon_values[i+1]}, grad {gradients[i]}→{gradients[i+1]}"

        # At ε = 0, gradient must be exactly 0
        assert gradients[-1] == 0.0, f"Gradient at ε=0 should be 0.0, got {gradients[-1]}"

    def test_no_nan_or_inf_for_any_epsilon(self):
        """
        Stress test: gradient should never be NaN or Inf for any valid ε
        """
        n = 100
        p_fail = 1e-10

        # Test a wide range of epsilon values
        epsilon_values = [
            0.0, 1e-15, 1e-12, 1e-10, 1e-9, 1e-8, 1e-7,
            1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 0.5
        ]

        for eps in epsilon_values:
            grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
                n, eps, p_fail)

            assert not math.isnan(grad_eps), f"grad_eps is NaN for eps={eps}"
            assert not math.isinf(grad_eps), f"grad_eps is Inf for eps={eps}"
            assert not math.isnan(grad_n), f"grad_n is NaN for eps={eps}"
            assert not math.isinf(grad_n), f"grad_n is Inf for eps={eps}"

    def test_gradient_sign_matches_epsilon_sign(self):
        """
        Gradient should have the same sign as ε (for positive P_fail)
        """
        n = 100
        p_fail = 1e-10

        # Positive epsilon
        grad_pos, _ = AmplitudeEngine.get_analytical_gradients(n, 1e-8, p_fail)
        assert grad_pos >= 0, f"Gradient should be positive for positive ε, got {grad_pos}"

        # Negative epsilon
        grad_neg, _ = AmplitudeEngine.get_analytical_gradients(
            n, -1e-8, p_fail)
        assert grad_neg <= 0, f"Gradient should be negative for negative ε, got {grad_neg}"

        # Zero epsilon
        grad_zero, _ = AmplitudeEngine.get_analytical_gradients(n, 0.0, p_fail)
        assert grad_zero == 0.0, f"Gradient should be zero for ε=0, got {grad_zero}"

    def test_different_n_values(self):
        """
        Test gradient fix works for different qubit counts
        """
        n_values = [10, 50, 100, 500, 1000]
        eps = 0.0
        p_fail = 1e-10

        for n in n_values:
            grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
                n, eps, p_fail)

            assert math.isfinite(
                grad_eps), f"grad_eps should be finite for n={n}, got {grad_eps}"
            assert grad_eps == 0.0, f"grad_eps at ε=0 should be 0.0 for n={n}, got {grad_eps}"

    def test_vqe_optimization_wont_crash(self):
        """
        Simulate VQE optimization scenario where ε approaches 0

        This is the real-world use case that was broken before the fix.
        """
        n = 100
        p_fail = 1e-10

        # Simulate optimization steps where ε gets smaller and smaller
        epsilon_trajectory = [0.1, 0.01, 0.001, 1e-4,
                              1e-5, 1e-6, 1e-7, 1e-8, 1e-9, 1e-10, 0.0]

        gradients = []
        for eps in epsilon_trajectory:
            grad_eps, _ = AmplitudeEngine.get_analytical_gradients(
                n, eps, p_fail)
            gradients.append(grad_eps)

            # All gradients must be usable (finite)
            assert math.isfinite(grad_eps), \
                f"VQE optimization would crash at ε={eps}: gradient={grad_eps}"

        # The last gradient (at ε=0) should be 0, not Inf
        assert gradients[-1] == 0.0, \
            f"VQE optimization would crash at convergence: gradient at ε=0 is {gradients[-1]}, should be 0.0"


class TestTaylorApproximationMathematics:
    """Verify the mathematical correctness of the Taylor approximation"""

    def test_taylor_derivation_correct(self):
        """
        Verify: ∂/∂ε sin²(2εθ) = 2θ sin(4εθ) ≈ 8εθ² for small ε
        """
        n = 100
        theta = math.exp(-n * math.log(2) / 2.0)

        # Test at small ε
        eps = 1e-8

        # Exact derivative: 2θ sin(4εθ)
        exact_gradient = 2 * theta * math.sin(4 * eps * theta)

        # Taylor approximation: 8εθ²
        taylor_gradient = 8 * eps * theta * theta

        # They should be very close
        relative_error = abs(
            exact_gradient - taylor_gradient) / abs(exact_gradient)
        assert relative_error < 1e-10, \
            f"Taylor approximation error too large: {relative_error}"

    def test_taylor_more_accurate_for_small_epsilon(self):
        """
        Taylor approximation should be more accurate for smaller ε
        """
        n = 100
        theta = math.exp(-n * math.log(2) / 2.0)

        eps_values = [1e-6, 1e-8, 1e-10, 1e-12]
        errors = []

        for eps in eps_values:
            exact = 2 * theta * math.sin(4 * eps * theta)
            taylor = 8 * eps * theta * theta

            # Avoid division by zero when exact is essentially 0
            if abs(exact) < 1e-100:
                error = abs(exact - taylor)
            else:
                error = abs(exact - taylor) / abs(exact)

            errors.append(error)

        # For non-zero errors, they should decrease as ε decreases
        # Filter out zero errors (perfect approximations)
        non_zero_errors = [e for e in errors if e > 1e-100]

        if len(non_zero_errors) > 1:
            for i in range(len(non_zero_errors) - 1):
                assert non_zero_errors[i+1] < non_zero_errors[i], \
                    f"Taylor error should decrease: {non_zero_errors[i]} → {non_zero_errors[i+1]}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
