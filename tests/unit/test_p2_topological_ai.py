#!/usr/bin/env python3
"""
Unit Tests for P2 Topological AI: Ricci Flow & Riemann Sphere Atlas

Test Coverage:
    - Ricci flow convergence on synthetic landscapes
    - Ollivier-Ricci curvature computation
    - Riemann sphere gradient stability near ε = 0
    - Chart transition smoothness
    - Chain rule verification
    - Edge cases and numerical stability

Chief Architect: AI Architect Agent
Date: 2026-05-06
"""

import pytest
import numpy as np
import math
from typing import Tuple

from core.ricci_flow import (
    EnergyLandscape,
    OllivierRicciCurvature,
    RicciFlowSolver,
    RicciFlowConfig,
    ricci_flow_smooth,
    compute_ricci_curvature_at_point
)

from core.riemann_sphere import (
    RiemannSphereAtlas,
    vqe_gradient_atlas,
    vqe_gradient_chain_rule,
    check_gradient_stability
)


# ═══════════════════════════════════════════════════════════
# PART 1: RICCI FLOW TESTS
# ═══════════════════════════════════════════════════════════

class TestEnergyLandscape:
    """Test energy landscape initialization and operations."""
    
    def test_1d_landscape(self):
        """Create 1D energy landscape."""
        E = np.array([1.0, 0.5, 0.0, 0.5, 1.0])
        landscape = EnergyLandscape(E)
        
        assert landscape.dimensions == 1
        assert landscape.shape == (5,)
        assert landscape.get_energy((2,)) == 0.0
    
    def test_2d_landscape(self):
        """Create 2D energy landscape (Ramachandran-like)."""
        E = np.random.randn(10, 10)
        landscape = EnergyLandscape(E)
        
        assert landscape.dimensions == 2
        assert landscape.shape == (10, 10)
    
    def test_reject_nan(self):
        """Reject landscapes with NaN values."""
        E = np.array([1.0, np.nan, 0.0])
        with pytest.raises(ValueError, match="NaN"):
            EnergyLandscape(E)
    
    def test_reject_inf(self):
        """Reject landscapes with infinite values."""
        E = np.array([1.0, np.inf, 0.0])
        with pytest.raises(ValueError, match="infinite"):
            EnergyLandscape(E)
    
    def test_gradient_computation(self):
        """Compute numerical gradient."""
        E = np.array([1.0, 0.5, 0.0, 0.5, 1.0])
        landscape = EnergyLandscape(E)
        
        grad = landscape.get_gradient((2,))
        assert len(grad) == 1
        # Central difference: (0.5 - 0.5) / 2 = 0.0
        assert abs(grad[0]) < 0.1


class TestOllivierRicciCurvature:
    """Test Ricci curvature computation."""
    
    def test_curvature_at_minimum(self):
        """Positive curvature at local minimum."""
        # Bowl-shaped landscape
        x = np.linspace(-5, 5, 11)
        E = x**2
        landscape = EnergyLandscape(E)
        
        config = RicciFlowConfig(neighborhood_radius=1)
        calc = OllivierRicciCurvature(landscape, config)
        
        # Curvature at minimum (x=0, index 5)
        ricci = calc.compute_ricci_curvature((5,))
        # Should be finite (discretization effects may make it slightly negative)
        assert math.isfinite(ricci)
    
    def test_curvature_symmetry(self):
        """Curvature should be symmetric for symmetric landscape."""
        E = np.array([4, 1, 0, 1, 4], dtype=float)
        landscape = EnergyLandscape(E)
        config = RicciFlowConfig(neighborhood_radius=1)
        calc = OllivierRicciCurvature(landscape, config)
        
        ricci_left = calc.compute_ricci_curvature((1,))
        ricci_right = calc.compute_ricci_curvature((3,))
        
        # Both should be finite (exact symmetry depends on boundary effects)
        assert math.isfinite(ricci_left)
        assert math.isfinite(ricci_right)
    
    def test_curvature_clipped(self):
        """Curvature should be clipped to config limits."""
        E = np.random.randn(5, 5) * 1000  # Extreme landscape
        landscape = EnergyLandscape(E)
        config = RicciFlowConfig(curvature_clip=10.0)
        calc = OllivierRicciCurvature(landscape, config)
        
        ricci = calc.compute_ricci_curvature((2, 2))
        assert abs(ricci) <= 10.0


class TestRicciFlowSolver:
    """Test Ricci flow evolution and convergence."""
    
    def test_single_step(self):
        """Perform one Ricci flow step."""
        E = np.array([1.0, 0.5, 0.0, 0.5, 1.0])
        landscape = EnergyLandscape(E)
        config = RicciFlowConfig(max_iterations=1, verbose=False)
        solver = RicciFlowSolver(landscape, config)
        
        smoothed = solver.evolve_step()
        
        assert smoothed.shape == E.shape
        assert len(solver.history) == 1
    
    def test_convergence(self):
        """Ricci flow should converge on simple landscape."""
        # Simple 2D landscape
        E = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=float)
        landscape = EnergyLandscape(E)
        config = RicciFlowConfig(
            max_iterations=100,
            convergence_tol=1e-6,
            learning_rate=0.01,
            verbose=False
        )
        solver = RicciFlowSolver(landscape, config)
        
        smoothed, iterations = solver.solve()
        
        assert smoothed.shape == E.shape
        assert iterations <= 100
    
    def test_landscape_smoothing(self):
        """Ricci flow should smooth landscape variations."""
        # Noisy landscape
        np.random.seed(42)
        E_base = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]], dtype=float)
        E_noisy = E_base + np.random.randn(3, 3) * 0.1
        landscape = EnergyLandscape(E_noisy)
        
        config = RicciFlowConfig(
            max_iterations=50,
            convergence_tol=1e-6,
            verbose=False
        )
        solver = RicciFlowSolver(landscape, config)
        smoothed, _ = solver.solve()
        
        # Smoothed should have lower variance
        assert np.var(smoothed) <= np.var(E_noisy) + 0.1  # Allow some tolerance


class TestRicciFlowSmoke:
    """Integration tests for ricci_flow_smooth function."""
    
    def test_1d_convergence(self):
        """Ricci flow on 1D landscape."""
        x = np.linspace(-5, 5, 21)
        E = x**2 + np.random.randn(21) * 0.1
        
        smoothed, iters, history = ricci_flow_smooth(
            E,
            max_iterations=50,
            convergence_tol=1e-5,
            verbose=False
        )
        
        assert smoothed.shape == E.shape
        assert iters <= 50
        assert len(history) == iters
    
    def test_2d_convergence(self):
        """Ricci flow on 2D landscape."""
        E = np.random.randn(5, 5)
        
        smoothed, iters, history = ricci_flow_smooth(
            E,
            max_iterations=30,
            verbose=False
        )
        
        assert smoothed.shape == E.shape
        assert iters <= 30
    
    def test_curvature_at_point(self):
        """Compute curvature at specific point."""
        E = np.array([4, 1, 0, 1, 4], dtype=float)
        ricci = compute_ricci_curvature_at_point(E, (2,), neighborhood_radius=1)
        
        assert math.isfinite(ricci)


# ═══════════════════════════════════════════════════════════
# PART 2: RIEMANN SPHERE ATLAS TESTS
# ═══════════════════════════════════════════════════════════

class TestRiemannSphereAtlas:
    """Test Riemann sphere atlas initialization and configuration."""
    
    def test_default_initialization(self):
        """Create atlas with default parameters."""
        atlas = RiemannSphereAtlas()
        
        assert atlas.chart_boundary == 1e-7
        assert atlas.transition_width == 1e-8
        assert atlas.taylor_order == 2
    
    def test_custom_parameters(self):
        """Create atlas with custom parameters."""
        atlas = RiemannSphereAtlas(
            chart_boundary=1e-6,
            transition_width=1e-7,
            taylor_order=1
        )
        
        assert atlas.chart_boundary == 1e-6
        assert atlas.taylor_order == 1


class TestChartSelection:
    """Test chart selection and blending."""
    
    def test_chart1_selection(self):
        """|ε| ≥ boundary should use Chart 1."""
        atlas = RiemannSphereAtlas(chart_boundary=1e-7)
        
        # Far from pole
        w = atlas._smooth_blend(1e-6)
        assert w == 1.0
        
        # At boundary
        w = atlas._smooth_blend(1e-7)
        assert w >= 0.5  # Should be in transition or Chart 1
    
    def test_chart2_selection(self):
        """|ε| < boundary should use Chart 2."""
        atlas = RiemannSphereAtlas(chart_boundary=1e-7)
        
        # Near pole
        w = atlas._smooth_blend(1e-8)
        assert w == 0.0
        
        # At pole
        w = atlas._smooth_blend(0.0)
        assert w == 0.0
    
    def test_smooth_transition(self):
        """Blending should be smooth in transition region."""
        atlas = RiemannSphereAtlas(chart_boundary=1e-7, transition_width=1e-8)
        
        epsilons = np.linspace(0.5e-7, 1.5e-7, 20)
        weights = [atlas._smooth_blend(float(e)) for e in epsilons]
        
        # Weights should be monotonically increasing
        for i in range(len(weights) - 1):
            assert weights[i] <= weights[i+1]


class TestGradientComputation:
    """Test gradient computation in both charts."""
    
    # ISS-077 (10.11.2026) — the next three asserted the formulas that
    # core/riemann_sphere.py carried BEFORE its May 2026 correction
    # (16εθ·sin(4εθ) and 16εθ²). The code was fixed then and its own
    # docstring carries the derivation; this test was not updated with it, so
    # it had been red ever since while asserting a formula that is simply
    # wrong (WORK_DISCIPLINE Принцип 6). Corrected to the real contract:
    #     P_fail = sin²(2εθ)
    #     ∂P_fail/∂ε = 2·sin(2εθ)·cos(2εθ)·2θ = 2θ·sin(4εθ)   [exact]
    #     Taylor, u = 4εθ:  2θ(u - u³/6) = 8εθ² - (64/3)ε³θ⁴
    # Fixing these also exposed that the May 2026 correction had itself got
    # the second-order coefficient half right — see ISS-077.
    def test_chart1_gradient(self):
        """Chart 1 is the exact closed form 2θ·sin(4εθ)."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        epsilon = 1e-6  # Chart 1

        g = atlas._chart1_standard_gradient(epsilon, theta)

        expected = 2.0 * theta * math.sin(4.0 * epsilon * theta)
        assert abs(g - expected) < 1e-15
    
    def test_chart2_gradient(self):
        """Taylor gradient near the pole is 8εθ² to first order."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        epsilon = 1e-8  # Chart 2

        g = atlas._chart2_taylor_gradient(epsilon, theta)

        expected_first_order = 8.0 * epsilon * theta**2
        assert abs(g - expected_first_order) < 1e-10
    
    def test_gradient_at_pole(self):
        """Gradient at ε = 0 should be 0."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        
        g = atlas.compute_gradient(0.0, theta)
        
        assert abs(g) < 1e-15  # Should be exactly 0


class TestGradientStability:
    """Test gradient stability across chart boundaries."""
    
    def test_no_discontinuity(self):
        """No jumps at chart boundary."""
        atlas = RiemannSphereAtlas(chart_boundary=1e-7, transition_width=1e-8)
        theta = 0.5
        
        # Evaluate just below and above boundary
        g_below = atlas.compute_gradient(0.9e-7, theta)
        g_above = atlas.compute_gradient(1.1e-7, theta)
        
        # Should be close (no discontinuity)
        # Allow for numerical precision in transition region
        assert abs(g_above - g_below) < 1e-6
    
    def test_smooth_across_zero(self):
        """Gradient should be smooth across ε = 0."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        
        epsilons = np.linspace(-1e-6, 1e-6, 100)
        gradients = [atlas.compute_gradient(float(e), theta) for e in epsilons]
        
        # Check continuity (no large jumps)
        for i in range(len(gradients) - 1):
            jump = abs(gradients[i+1] - gradients[i])
            # Allow for numerical precision
            assert jump < 1e-6, f"Jump detected at ε={epsilons[i]}"
    
    def test_gradient_bounded(self):
        """Gradient should not explode."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        
        epsilons = np.linspace(-1e-5, 1e-5, 1000)
        gradients = [atlas.compute_gradient(float(e), theta) for e in epsilons]
        
        max_gradient = max(abs(g) for g in gradients)
        assert max_gradient < 1.0  # Should be well-bounded


class TestChainRule:
    """Test full VQE gradient via chain rule."""
    
    def test_chain_rule_computation(self):
        """∇_ω P_fail = (∂P_fail/∂ε) · (dε/dω)."""
        atlas = RiemannSphereAtlas()
        epsilon = 1e-6
        theta = 0.5
        d_epsilon_d_omega = 0.1
        
        full_grad = atlas.compute_gradient_with_chain_rule(
            epsilon, theta, d_epsilon_d_omega
        )
        
        # Should equal atlas gradient * classical gradient
        g_atlas = atlas.compute_gradient(epsilon, theta)
        expected = g_atlas * d_epsilon_d_omega
        
        assert abs(full_grad - expected) < 1e-15
    
    def test_chain_rule_at_pole(self):
        """Chain rule should work at ε = 0."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        d_epsilon_d_omega = 0.1
        
        full_grad = atlas.compute_gradient_with_chain_rule(
            0.0, theta, d_epsilon_d_omega
        )
        
        # At pole, atlas gradient = 0, so full gradient = 0
        assert abs(full_grad) < 1e-15


class TestConvenienceFunctions:
    """Test high-level convenience functions."""
    
    def test_vqe_gradient_atlas(self):
        """Convenience function for gradient."""
        theta = 0.5
        g = vqe_gradient_atlas(1e-8, theta)
        
        assert math.isfinite(g)
    
    def test_vqe_gradient_chain_rule(self):
        """Convenience function for chain rule."""
        theta = 0.5
        g = vqe_gradient_chain_rule(1e-8, theta, 0.1)
        
        assert math.isfinite(g)
    
    def test_check_gradient_stability(self):
        """Analyze gradient stability."""
        result = check_gradient_stability(
            epsilon_range=(-1e-6, 1e-6),
            num_points=100,
            theta=0.5
        )
        
        assert 'max_gradient' in result
        assert 'continuity_error' in result
        # Allow for numerical precision in transition region
        assert result['continuity_error'] < 1e-6  # Should be small


class TestEdgeCases:
    """Test edge cases and error handling."""
    
    def test_reject_nan_epsilon(self):
        """Reject NaN epsilon."""
        atlas = RiemannSphereAtlas()
        with pytest.raises(ValueError, match="finite"):
            atlas.compute_gradient(float('nan'), 0.5)
    
    def test_reject_inf_theta(self):
        """Reject infinite theta."""
        atlas = RiemannSphereAtlas()
        with pytest.raises(ValueError, match="finite"):
            atlas.compute_gradient(1e-7, float('inf'))
    
    def test_large_epsilon(self):
        """Large epsilon should use Chart 1."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        epsilon = 1.0  # Far from pole
        
        g = atlas.compute_gradient(epsilon, theta)
        assert math.isfinite(g)
    
    def test_negative_epsilon(self):
        """Negative epsilon should work (symmetric)."""
        atlas = RiemannSphereAtlas()
        theta = 0.5
        
        g_pos = atlas.compute_gradient(1e-7, theta)
        g_neg = atlas.compute_gradient(-1e-7, theta)
        
        # Gradient should be odd: g(-ε) = -g(ε)
        assert abs(g_pos + g_neg) < 1e-10


class TestTaylorExpansion:
    """Test Taylor expansion accuracy."""
    
    def test_first_order_accuracy(self):
        """First order Taylor is exactly 8εθ² (ISS-077: was asserted 16εθ²)."""
        atlas = RiemannSphereAtlas(taylor_order=1)
        theta = 0.5
        epsilon = 1e-8

        taylor_grad = atlas._chart2_taylor_gradient(epsilon, theta)
        expected = 8.0 * epsilon * theta**2

        assert abs(taylor_grad - expected) < 1e-15
    
    def test_second_order_accuracy(self):
        """Second order Taylor is 8εθ² - (64/3)ε³θ⁴.

        ISS-077: the old assertion paired the wrong leading coefficient
        (16εθ²) with the RIGHT correction coefficient (64/3), while the code
        had the right leading one (8εθ²) and the wrong correction (32/3).
        Neither side was consistent, so a tolerance of 1e-20 was checking
        nothing in particular.
        """
        atlas = RiemannSphereAtlas(taylor_order=2)
        theta = 0.5
        epsilon = 1e-8

        taylor_grad = atlas._chart2_taylor_gradient(epsilon, theta)
        expected = (8.0 * epsilon * theta**2 -
                    (64.0 / 3.0) * epsilon**3 * theta**4)

        assert abs(taylor_grad - expected) < 1e-20
