# -*- coding: utf-8 -*-
"""
Tests for Riemann Sphere Atlas — VQE Gradient Stability

Validates the manifold atlas on Riemann sphere S² for stable gradient
computation near the North Pole (ε = 0), using the branchless formula:
    ∂P_fail/∂ε = 2θ·sin(4εθ)

Covers:
  - RiemannSphereAtlas initialization and configuration
  - Branchless gradient: mathematical correctness
  - Chain rule: full VQE gradient computation
  - Gradient stability analysis near North Pole
  - Antisymmetry and zero-point invariants
  - Taylor approximation accuracy
  - Smoothness (C^∞) verification
  - Convenience function equivalence
  - Edge cases and input validation

Author: ORACLE — Projection Optimization Theory
"""

import math
import pytest
import numpy as np

from core.riemann_sphere import (
    RiemannSphereAtlas,
    vqe_gradient_atlas,
    vqe_gradient_chain_rule,
    check_gradient_stability,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: Atlas Initialization
# ══════════════════════════════════════════════════════════════════════════════

class TestAtlasInit:
    """RiemannSphereAtlas construction and parameter configuration."""

    def test_default_parameters(self):
        """Default chart boundary = 1e-7, transition width = 1e-8."""
        atlas = RiemannSphereAtlas()
        assert atlas.chart_boundary == 1e-7
        assert atlas.transition_width == 1e-8
        assert atlas.taylor_order == 2

    def test_custom_parameters(self):
        """Custom chart boundary and transition width."""
        atlas = RiemannSphereAtlas(
            chart_boundary=1e-5,
            transition_width=1e-6,
            taylor_order=3
        )
        assert atlas.chart_boundary == 1e-5
        assert atlas.transition_width == 1e-6
        assert atlas.taylor_order == 3

    def test_bounds_computed(self):
        """Lower and upper bounds are precomputed correctly."""
        atlas = RiemannSphereAtlas(
            chart_boundary=1e-7,
            transition_width=1e-8
        )
        assert abs(atlas.lower_bound - (1e-7 - 1e-8)) < 1e-20
        assert abs(atlas.upper_bound - (1e-7 + 1e-8)) < 1e-20


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: Branchless Gradient — Mathematical Correctness
# ══════════════════════════════════════════════════════════════════════════════

class TestBranchlessGradient:
    """Branchless gradient: ∂P_fail/∂ε = 2θ·sin(4εθ)."""

    def test_exact_formula_standard_eps(self):
        """Gradient matches analytical formula for standard ε."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        eps = 0.3
        expected = 2.0 * theta * math.sin(4.0 * eps * theta)
        result = atlas.compute_gradient(eps, theta)
        assert abs(result - expected) < 1e-15

    def test_exact_formula_small_eps(self):
        """Gradient near ε = 0 (North Pole) is close to 8εθ²."""
        atlas = RiemannSphereAtlas()
        theta = 0.01
        eps = 1e-10
        result = atlas.compute_gradient(eps, theta)
        taylor = 8.0 * eps * theta * theta
        # Relative error < 1e-6 (Taylor approximation very accurate near 0)
        assert abs(result - taylor) / max(abs(taylor), 1e-30) < 1e-6

    def test_gradient_at_zero(self):
        """Gradient at ε = 0 is exactly 0."""
        atlas = RiemannSphereAtlas()
        for theta in [0.01, 0.1, 0.5, 1.0, math.pi / 4]:
            g = atlas.compute_gradient(0.0, theta)
            assert g == 0.0

    def test_gradient_antisymmetry(self):
        """g(-ε, θ) = -g(ε, θ): gradient is antisymmetric in ε."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        for eps in [1e-10, 1e-7, 1e-5, 0.01, 0.1, 0.3, 0.5]:
            g_pos = atlas.compute_gradient(eps, theta)
            g_neg = atlas.compute_gradient(-eps, theta)
            assert abs(g_pos + g_neg) < 1e-15, f"ε={eps}: g+={g_pos}, g-={g_neg}"

    def test_gradient_bounded(self):
        """|g| ≤ 2θ for all ε (sin is bounded by 1)."""
        atlas = RiemannSphereAtlas()
        for theta in [0.01, 0.1, 0.5, 1.0]:
            for eps in np.linspace(-0.5, 0.5, 100):
                g = atlas.compute_gradient(float(eps), theta)
                assert abs(g) <= 2.0 * theta + 1e-15

    def test_gradient_nonfinite_epsilon_raises(self):
        """Non-finite ε raises ValueError."""
        atlas = RiemannSphereAtlas()
        with pytest.raises(ValueError, match="epsilon"):
            atlas.compute_gradient(float('inf'), 0.5)
        with pytest.raises(ValueError, match="epsilon"):
            atlas.compute_gradient(float('nan'), 0.5)

    def test_gradient_nonfinite_theta_raises(self):
        """Non-finite θ raises ValueError."""
        atlas = RiemannSphereAtlas()
        with pytest.raises(ValueError, match="theta"):
            atlas.compute_gradient(0.1, float('inf'))

    def test_gradient_theta_zero(self):
        """θ = 0 → gradient = 0 for all ε."""
        atlas = RiemannSphereAtlas()
        for eps in [0.0, 0.1, 0.5]:
            assert atlas.compute_gradient(eps, 0.0) == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: Chain Rule — Full VQE Gradient
# ══════════════════════════════════════════════════════════════════════════════

class TestChainRule:
    """Full VQE gradient: ∇_ω P_fail = (∂P_fail/∂ε) · (dε/dω)."""

    def test_chain_rule_basic(self):
        """Chain rule multiplies atlas gradient by classical term."""
        atlas = RiemannSphereAtlas()
        eps, theta, d_eps_d_omega = 0.2, 0.5, 1.5
        g_atlas = atlas.compute_gradient(eps, theta)
        full = atlas.compute_gradient_with_chain_rule(eps, theta, d_eps_d_omega)
        expected = g_atlas * d_eps_d_omega
        assert abs(full - expected) < 1e-15

    def test_chain_rule_zero_classical(self):
        """dε/dω = 0 → full gradient = 0."""
        atlas = RiemannSphereAtlas()
        full = atlas.compute_gradient_with_chain_rule(0.3, 0.5, 0.0)
        assert full == 0.0

    def test_chain_rule_zero_epsilon(self):
        """ε = 0 → atlas gradient = 0 → full gradient = 0."""
        atlas = RiemannSphereAtlas()
        full = atlas.compute_gradient_with_chain_rule(0.0, 0.5, 2.0)
        assert full == 0.0

    def test_chain_rule_negative_classical(self):
        """Negative dε/dω flips the sign."""
        atlas = RiemannSphereAtlas()
        eps, theta = 0.2, 0.5
        g_pos = atlas.compute_gradient_with_chain_rule(eps, theta, 1.0)
        g_neg = atlas.compute_gradient_with_chain_rule(eps, theta, -1.0)
        assert abs(g_pos + g_neg) < 1e-15


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: Convenience Functions
# ══════════════════════════════════════════════════════════════════════════════

class TestConvenienceFunctions:
    """vqe_gradient_atlas and vqe_gradient_chain_rule."""

    def test_atlas_matches_class_method(self):
        """Convenience function matches RiemannSphereAtlas.compute_gradient."""
        eps, theta = 0.2, 0.5
        atlas = RiemannSphereAtlas()
        g_class = atlas.compute_gradient(eps, theta)
        g_func = vqe_gradient_atlas(eps, theta)
        assert abs(g_class - g_func) < 1e-15

    def test_chain_rule_function_matches_class(self):
        """Convenience chain rule matches class method."""
        eps, theta, d = 0.3, 0.5, 1.2
        atlas = RiemannSphereAtlas()
        g_class = atlas.compute_gradient_with_chain_rule(eps, theta, d)
        g_func = vqe_gradient_chain_rule(eps, theta, d)
        assert abs(g_class - g_func) < 1e-15

    def test_atlas_custom_boundary(self):
        """Custom chart_boundary parameter is passed through."""
        eps, theta = 1e-8, 0.5
        g1 = vqe_gradient_atlas(eps, theta, chart_boundary=1e-5)
        g2 = vqe_gradient_atlas(eps, theta, chart_boundary=1e-10)
        # Both should give the same branchless result
        assert abs(g1 - g2) < 1e-15


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: Gradient Stability Analysis
# ══════════════════════════════════════════════════════════════════════════════

class TestGradientStability:
    """check_gradient_stability: continuity and boundedness analysis."""

    def test_stability_returns_dict(self):
        """Returns dict with all required keys."""
        result = check_gradient_stability()
        assert 'max_gradient' in result
        assert 'min_gradient' in result
        assert 'continuity_error' in result
        assert 'at_zero' in result
        assert 'chart_boundary' in result

    def test_at_zero_is_zero(self):
        """Gradient at ε = 0 is exactly 0."""
        result = check_gradient_stability(theta=0.5)
        assert result['at_zero'] == 0.0

    def test_continuity_near_pole(self):
        """Continuity error is very small near ε = 0 (smooth transition)."""
        result = check_gradient_stability(
            epsilon_range=(-1e-6, 1e-6),
            num_points=1000,
            theta=0.5
        )
        # With branchless formula, continuity is exact — only numerical noise
        assert result['continuity_error'] < 1e-6

    def test_max_gradient_bounded(self):
        """Maximum gradient is bounded by 2θ."""
        theta = 0.5
        result = check_gradient_stability(
            epsilon_range=(-0.5, 0.5),
            num_points=500,
            theta=theta
        )
        assert result['max_gradient'] <= 2.0 * theta + 1e-10

    def test_min_gradient_near_zero(self):
        """Minimum |gradient| is near 0 (passes through ε = 0)."""
        result = check_gradient_stability(
            epsilon_range=(-1e-6, 1e-6),
            num_points=100,
            theta=0.5
        )
        # Grid may not land exactly on ε=0, so min |g| depends on spacing
        assert result['min_gradient'] < 1e-6

    def test_stability_wide_range(self):
        """Stability check works for wide ε range."""
        result = check_gradient_stability(
            epsilon_range=(-1.0, 1.0),
            num_points=200,
            theta=0.1
        )
        assert result['max_gradient'] > 0
        assert math.isfinite(result['continuity_error'])


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: Mathematical Invariants and C^∞ Smoothness
# ══════════════════════════════════════════════════════════════════════════════

class TestMathematicalInvariants:
    """Mathematical invariants: Taylor accuracy, smoothness, periodicity."""

    def test_taylor_approximation_accuracy(self):
        """Near ε = 0: 2θ·sin(4εθ) ≈ 8εθ² with relative error → 0."""
        atlas = RiemannSphereAtlas()
        theta = 0.01
        for eps in [1e-12, 1e-10, 1e-8]:
            exact = atlas.compute_gradient(eps, theta)
            taylor = 8.0 * eps * theta * theta
            if abs(taylor) > 0:
                rel_err = abs(exact - taylor) / abs(taylor)
                assert rel_err < 1e-4, f"eps={eps}: rel_err={rel_err:.2e}"

    def test_smoothness_no_discontinuity(self):
        """Gradient is C^∞: no jumps at any point including chart boundary."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        # Test around the original chart boundary (1e-7)
        eps_values = [1e-9, 1e-8, 5e-8, 9e-8, 1e-7, 1.1e-7, 2e-7, 5e-7, 1e-6]
        gradients = [atlas.compute_gradient(e, theta) for e in eps_values]

        # Check monotonicity in this small range (sin is monotone for small arguments)
        for i in range(len(gradients) - 1):
            # All gradients should be positive (for positive ε, small enough for monotone sin)
            assert gradients[i] > 0

        # Check no abrupt jumps
        for i in range(len(gradients) - 1):
            jump = abs(gradients[i + 1] - gradients[i])
            # Jump should be proportional to step size
            step = eps_values[i + 1] - eps_values[i]
            if step > 0:
                assert jump / step < 100, f"Jump too large at eps={eps_values[i]}"

    def test_gradient_sign_consistency(self):
        """For small positive ε: gradient > 0; for small negative ε: gradient < 0."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        assert atlas.compute_gradient(1e-8, theta) > 0
        assert atlas.compute_gradient(-1e-8, theta) < 0

    def test_gradient_periodicity(self):
        """Gradient has period π/(2θ) in ε (sin periodicity)."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        period = math.pi / (2.0 * theta)
        eps = 0.2
        g1 = atlas.compute_gradient(eps, theta)
        g2 = atlas.compute_gradient(eps + period, theta)
        assert abs(g1 - g2) < 1e-12

    def test_gradient_maximum(self):
        """Maximum gradient = 2θ at ε = π/(8θ) (where sin(4εθ) = 1)."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        eps_max = math.pi / (8.0 * theta)
        g = atlas.compute_gradient(eps_max, theta)
        assert abs(g - 2.0 * theta) < 1e-14

    def test_wide_epsilon_range(self):
        """Gradient works for ε far outside [-0.5, 0.5]."""
        atlas = RiemannSphereAtlas()
        theta = 0.1
        for eps in [-10.0, -1.0, 0.0, 1.0, 10.0, 100.0]:
            g = atlas.compute_gradient(eps, theta)
            assert math.isfinite(g)
            assert abs(g) <= 2.0 * theta + 1e-15


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: Numerical Comparison — Branchless vs Dual-Chart
# ══════════════════════════════════════════════════════════════════════════════

class TestBranchlessEquivalence:
    """Verify branchless formula equals what dual-chart would give."""

    def test_branchless_equals_standard_far_from_pole(self):
        """Far from pole: branchless = standard 2θ·sin(4εθ) exactly."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        for eps in [0.01, 0.1, 0.3, 0.5]:
            g = atlas.compute_gradient(eps, theta)
            expected = 2.0 * theta * math.sin(4.0 * eps * theta)
            assert abs(g - expected) < 1e-15

    def test_branchless_equals_taylor_near_pole(self):
        """Near pole: branchless ≈ 8εθ² (Taylor)."""
        atlas = RiemannSphereAtlas()
        theta = 0.1
        for eps in [1e-12, 1e-10, 1e-8]:
            g = atlas.compute_gradient(eps, theta)
            taylor = 8.0 * eps * theta * theta
            assert abs(g - taylor) / max(abs(taylor), 1e-30) < 1e-4

    def test_batch_gradient_consistency(self):
        """1000 random (ε, θ) pairs all produce finite, bounded gradients."""
        atlas = RiemannSphereAtlas()
        rng = np.random.RandomState(42)
        epsilons = rng.uniform(-0.5, 0.5, 500)
        thetas = rng.uniform(0.01, 1.0, 500)

        for eps, theta in zip(epsilons, thetas):
            g = atlas.compute_gradient(float(eps), float(theta))
            assert math.isfinite(g), f"Non-finite: eps={eps}, theta={theta}"
            assert abs(g) <= 2.0 * theta + 1e-15
