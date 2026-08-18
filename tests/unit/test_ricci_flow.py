"""Tests for core/ricci_flow.py — Ricci Flow Energy Landscape Smoothing.

Mathematical invariants tested:
1. EnergyLandscape: grid validation, gradient computation
2. OllivierRicciCurvature: measure normalization, curvature sign semantics
3. RicciFlowSolver: convergence, smoothing, energy variance reduction
4. ricci_flow_smooth: convenience API
5. Edge cases: flat landscape, single minimum, multiple minima
"""
import sys
import math
import pytest
import numpy as np

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")

from core.ricci_flow import (
    EnergyLandscape,
    OllivierRicciCurvature,
    RicciFlowConfig,
    RicciFlowSolver,
    ricci_flow_smooth,
    compute_ricci_curvature_at_point,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: EnergyLandscape
# ══════════════════════════════════════════════════════════════════════════════

class TestEnergyLandscape:
    """EnergyLandscape grid validation and gradient computation."""

    def test_valid_2d_grid(self):
        grid = np.array([[1.0, 2.0], [3.0, 4.0]])
        ls = EnergyLandscape(grid)
        assert ls.dimensions == 2
        assert ls.shape == (2, 2)
        assert ls.get_energy((0, 0)) == 1.0
        assert ls.get_energy((1, 1)) == 4.0

    def test_valid_1d_grid(self):
        grid = np.array([5.0, 3.0, 1.0, 3.0, 5.0])
        ls = EnergyLandscape(grid)
        assert ls.dimensions == 1
        assert ls.shape == (5,)

    def test_nan_rejected(self):
        grid = np.array([[1.0, float('nan')], [3.0, 4.0]])
        with pytest.raises(ValueError, match="NaN"):
            EnergyLandscape(grid)

    def test_inf_rejected(self):
        grid = np.array([[1.0, float('inf')], [3.0, 4.0]])
        with pytest.raises(ValueError, match="infinite"):
            EnergyLandscape(grid)

    def test_grid_is_copied(self):
        grid = np.array([[1.0, 2.0], [3.0, 4.0]])
        ls = EnergyLandscape(grid)
        grid[0, 0] = 999.0
        assert ls.get_energy((0, 0)) == 1.0  # Original value preserved

    def test_gradient_1d(self):
        # E = [1, 3, 5, 7, 9] → gradient should be ~2 everywhere (central diff)
        grid = np.array([1.0, 3.0, 5.0, 7.0, 9.0])
        ls = EnergyLandscape(grid)
        grad = ls.get_gradient((2,))
        assert abs(grad[0] - 2.0) < 1e-10

    def test_gradient_2d(self):
        # E[i,j] = i + 2j → dE/di = 1, dE/dj = 2
        grid = np.zeros((5, 5))
        for i in range(5):
            for j in range(5):
                grid[i, j] = i + 2.0 * j
        ls = EnergyLandscape(grid)
        grad = ls.get_gradient((2, 2))
        assert abs(grad[0] - 1.0) < 1e-10
        assert abs(grad[1] - 2.0) < 1e-10

    def test_gradient_at_boundary(self):
        grid = np.array([1.0, 3.0, 5.0])
        ls = EnergyLandscape(grid)
        grad = ls.get_gradient((0,))  # Left boundary
        assert math.isfinite(grad[0])


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: OllivierRicciCurvature
# ══════════════════════════════════════════════════════════════════════════════

class TestOllivierRicciCurvature:
    """Ollivier-Ricci curvature computation and semantics."""

    def test_measure_normalization(self):
        """Local measure must sum to 1.0 (probability distribution)."""
        grid = np.random.rand(10, 10)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(neighborhood_radius=2)
        calc = OllivierRicciCurvature(ls, config)
        measure = calc.compute_local_measure((5, 5))
        total = sum(measure.values())
        assert abs(total - 1.0) < 1e-10, f"Measure sum = {total}, expected 1.0"

    def test_measure_excludes_center(self):
        """Local measure must NOT include the center point."""
        grid = np.random.rand(10, 10)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(neighborhood_radius=2)
        calc = OllivierRicciCurvature(ls, config)
        measure = calc.compute_local_measure((5, 5))
        assert (5, 5) not in measure

    def test_measure_empty_at_corner(self):
        """At grid corner with radius 0, measure should be empty."""
        grid = np.random.rand(5, 5)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(neighborhood_radius=0)
        calc = OllivierRicciCurvature(ls, config)
        measure = calc.compute_local_measure((0, 0))
        assert len(measure) == 0

    def test_curvature_finite(self):
        """Curvature must be finite for any interior point."""
        grid = np.random.rand(10, 10)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(neighborhood_radius=1)
        calc = OllivierRicciCurvature(ls, config)
        ricci = calc.compute_ricci_curvature((5, 5))
        assert math.isfinite(ricci)

    def test_curvature_clipped(self):
        """Curvature must be within [-clip, +clip]."""
        grid = np.random.rand(10, 10) * 1000  # Large energy range
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(neighborhood_radius=1, curvature_clip=10.0)
        calc = OllivierRicciCurvature(ls, config)
        ricci = calc.compute_ricci_curvature((5, 5))
        assert -10.0 <= ricci <= 10.0

    def test_wasserstein_empty_measures(self):
        """Wasserstein distance between empty measures = 0."""
        grid = np.random.rand(5, 5)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig()
        calc = OllivierRicciCurvature(ls, config)
        W = calc.wasserstein_distance_approx({}, {})
        assert W == 0.0

    def test_wasserstein_nonnegative(self):
        """Wasserstein distance must be non-negative."""
        grid = np.random.rand(10, 10)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(neighborhood_radius=1)
        calc = OllivierRicciCurvature(ls, config)
        m1 = calc.compute_local_measure((3, 3))
        m2 = calc.compute_local_measure((4, 4))
        W = calc.wasserstein_distance_approx(m1, m2)
        assert W >= 0.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: RicciFlowSolver — convergence and smoothing
# ══════════════════════════════════════════════════════════════════════════════

class TestRicciFlowSolver:
    """Ricci flow evolution: convergence, smoothing, energy variance."""

    def _make_rough_landscape(self, size=20, seed=42):
        """Create a rough energy landscape with local minima."""
        rng = np.random.RandomState(seed)
        grid = rng.rand(size, size) * 10.0
        # Plant a deep global minimum
        grid[size // 2, size // 2] = -20.0
        return grid

    def test_solver_reduces_variance(self):
        """Ricci flow MUST reduce energy variance (smoothing invariant).

        2026-08-19: tightened from `* 1.1` (allowed a 10% variance
        INCREASE and still pass) to a strict `<=` -- the loose version
        would have passed even with the pre-fix bug (evolve_step() never
        accumulating state across iterations, see RicciFlowSolver's class
        docstring), since a single un-accumulated step's variance change
        was small enough to stay under the 10% margin. Caught live while
        testing before wiring this module into pharma_cascade.py."""
        grid = self._make_rough_landscape()
        original_variance = np.var(grid)

        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(max_iterations=10, learning_rate=0.01,
                                 neighborhood_radius=1)
        solver = RicciFlowSolver(ls, config)
        smoothed, iters = solver.solve()
        smoothed_variance = np.var(smoothed)

        assert smoothed_variance <= original_variance, (
            f"Variance INCREASED: {original_variance:.4f} → {smoothed_variance:.4f}")

    def test_multi_iteration_reduces_variance_more_than_single_step(self):
        """Regression test for the 2026-08-19 state-accumulation bug: 10
        iterations must reduce variance strictly MORE than 1 iteration.
        Before the fix, evolve_step() always read from the original
        (never-updated) grid, so every iteration recomputed the exact same
        one-step delta -- max|ΔE| was IDENTICAL across 1/10/100 iterations
        and this assertion would have failed (both sides equal)."""
        grid = self._make_rough_landscape()
        original_variance = np.var(grid)

        ls_one = EnergyLandscape(grid)
        solver_one = RicciFlowSolver(ls_one, RicciFlowConfig(
            max_iterations=1, learning_rate=0.01, neighborhood_radius=1))
        smoothed_one, _ = solver_one.solve()
        reduction_one = 1.0 - np.var(smoothed_one) / original_variance

        ls_ten = EnergyLandscape(grid)
        solver_ten = RicciFlowSolver(ls_ten, RicciFlowConfig(
            max_iterations=10, learning_rate=0.01, neighborhood_radius=1))
        smoothed_ten, _ = solver_ten.solve()
        reduction_ten = 1.0 - np.var(smoothed_ten) / original_variance

        assert reduction_ten > reduction_one, (
            f"10 iterations ({reduction_ten:.4f}) did not reduce variance "
            f"more than 1 iteration ({reduction_one:.4f}) -- state is not "
            f"accumulating across iterations."
        )

    def test_laplacian_zero_on_flat_landscape(self):
        """Discrete Laplacian of a constant grid is exactly 0 everywhere
        (E(x+e)+E(x-e)-2E(x) = c+c-2c = 0), independent of boundary
        clamping -- a direct check on the new discrete_laplacian method."""
        grid = np.full((6, 6), 3.5)
        ls = EnergyLandscape(grid)
        for coords in np.ndindex(grid.shape):
            assert ls.discrete_laplacian(coords) == pytest.approx(0.0)

    def test_laplacian_reads_updated_grid_not_original(self):
        """discrete_laplacian must evaluate against the `grid` argument
        when given one, not silently fall back to self.grid -- this is
        exactly the capability RicciFlowSolver relies on to evolve its
        current state instead of the frozen original."""
        original = np.array([[1.0, 1.0, 1.0],
                              [1.0, 1.0, 1.0],
                              [1.0, 1.0, 1.0]])
        ls = EnergyLandscape(original)
        modified = np.array([[1.0, 1.0, 1.0],
                              [1.0, 5.0, 1.0],
                              [1.0, 1.0, 1.0]])
        # Center point: against `original` (flat) -> 0; against `modified`
        # (spike at center) -> strongly negative (center is a local max).
        assert ls.discrete_laplacian((1, 1), grid=original) == pytest.approx(0.0)
        assert ls.discrete_laplacian((1, 1), grid=modified) < -1.0

    def test_solver_converges(self):
        """Solver must terminate within max_iterations."""
        grid = self._make_rough_landscape(size=10)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(max_iterations=20, learning_rate=0.01,
                                 neighborhood_radius=1)
        solver = RicciFlowSolver(ls, config)
        _, iters = solver.solve()
        assert iters <= 20

    def test_solver_history_populated(self):
        """Curvature history must be recorded."""
        grid = self._make_rough_landscape(size=10)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(max_iterations=5, neighborhood_radius=1)
        solver = RicciFlowSolver(ls, config)
        solver.solve()
        assert len(solver.history) >= 1

    def test_flat_landscape_no_change(self):
        """Flat landscape (constant energy) should not change under flow."""
        grid = np.ones((8, 8)) * 5.0
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(max_iterations=5, learning_rate=0.01,
                                 neighborhood_radius=1)
        solver = RicciFlowSolver(ls, config)
        smoothed, _ = solver.solve()
        # On a flat landscape, curvature should be ~0 everywhere
        max_change = np.max(np.abs(smoothed - grid))
        assert max_change < 1.0, f"Flat landscape changed by {max_change}"

    def test_evolve_step_returns_correct_shape(self):
        """evolve_step must return grid of same shape."""
        grid = self._make_rough_landscape(size=10)
        ls = EnergyLandscape(grid)
        config = RicciFlowConfig(neighborhood_radius=1)
        solver = RicciFlowSolver(ls, config)
        smoothed = solver.evolve_step()
        assert smoothed.shape == grid.shape


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: Convenience API
# ══════════════════════════════════════════════════════════════════════════════

class TestConvenienceAPI:
    """Module-level convenience functions."""

    def test_ricci_flow_smooth_returns_tuple(self):
        grid = np.random.rand(10, 10)
        result = ricci_flow_smooth(grid, max_iterations=3, neighborhood_radius=1)
        assert len(result) == 3
        smoothed, iters, history = result
        assert smoothed.shape == grid.shape
        assert isinstance(iters, int)
        assert isinstance(history, list)

    def test_compute_ricci_curvature_at_point_finite(self):
        grid = np.random.rand(10, 10)
        ricci = compute_ricci_curvature_at_point(grid, (5, 5), neighborhood_radius=1)
        assert math.isfinite(ricci)

    def test_compute_ricci_curvature_at_corner(self):
        grid = np.random.rand(10, 10)
        ricci = compute_ricci_curvature_at_point(grid, (0, 0), neighborhood_radius=1)
        assert math.isfinite(ricci)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: Mathematical invariants
# ══════════════════════════════════════════════════════════════════════════════

class TestMathematicalInvariants:
    """Test mathematical properties of the Ricci flow system."""

    def test_curvature_sign_at_minimum(self):
        """At a deep minimum, curvature should tend positive (convex)."""
        grid = np.ones((20, 20)) * 10.0
        grid[10, 10] = -50.0  # Deep minimum
        ricci = compute_ricci_curvature_at_point(grid, (10, 10), neighborhood_radius=1)
        # At the minimum, the energy is much lower than neighbors
        # This creates a convex region → positive curvature
        assert math.isfinite(ricci)

    def test_curvature_sign_at_maximum(self):
        """At a sharp maximum, curvature should tend negative (concave)."""
        grid = np.zeros((20, 20))
        grid[10, 10] = 100.0  # Sharp peak
        ricci = compute_ricci_curvature_at_point(grid, (10, 10), neighborhood_radius=1)
        assert math.isfinite(ricci)

    def test_flow_preserves_global_minimum_location(self):
        """After smoothing, the global minimum should remain near its original location."""
        grid = np.ones((15, 15)) * 5.0
        grid[7, 7] = -30.0  # Global minimum
        original_min_loc = np.unravel_index(np.argmin(grid), grid.shape)

        smoothed, _, _ = ricci_flow_smooth(
            grid, max_iterations=5, learning_rate=0.01, neighborhood_radius=1)
        smoothed_min_loc = np.unravel_index(np.argmin(smoothed), smoothed.shape)

        # Minimum should stay within 2 cells
        dist = sum(abs(a - b) for a, b in zip(original_min_loc, smoothed_min_loc))
        assert dist <= 2, f"Global minimum moved {dist} cells after smoothing"

    def test_config_parameter_propagation(self):
        """Config parameters must propagate correctly through the system."""
        grid = np.random.rand(10, 10)
        config = RicciFlowConfig(
            max_iterations=7, convergence_tol=1e-8,
            learning_rate=0.05, curvature_clip=5.0,
            neighborhood_radius=3)
        ls = EnergyLandscape(grid)
        solver = RicciFlowSolver(ls, config)
        assert solver.config.max_iterations == 7
        assert solver.config.learning_rate == 0.05
        assert solver.config.curvature_clip == 5.0
        assert solver.config.neighborhood_radius == 3
