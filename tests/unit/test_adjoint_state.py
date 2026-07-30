"""Tests for AdjointStateMethod — real linear interpolation (F1.1.2)."""

import math
import numpy as np
import pytest
from core.adjoint_state import AdjointStateMethod


class TestFractalAnchors:
    def test_default_sqrt_n_anchors(self):
        asm = AdjointStateMethod()
        anchors = asm.compute_fractal_anchors(100)
        assert len(anchors) == 10  # √100

    def test_anchors_evenly_distributed(self):
        asm = AdjointStateMethod()
        anchors = asm.compute_fractal_anchors(100)
        assert anchors[0] == 0
        assert all(0 <= a < 100 for a in anchors)

    def test_custom_num_anchors(self):
        asm = AdjointStateMethod(num_anchors=4)
        anchors = asm.compute_fractal_anchors(100)
        assert len(anchors) == 4

    def test_single_anchor(self):
        asm = AdjointStateMethod(num_anchors=1)
        anchors = asm.compute_fractal_anchors(50)
        assert len(anchors) == 1


class TestInterpolateGradient:
    def _make(self, dim):
        return np.zeros(dim)

    def test_single_anchor_fills_all(self):
        asm = AdjointStateMethod()
        g = self._make(10)
        result = asm._interpolate_gradient(g, {5: 3.0}, 10)
        assert np.all(result == 3.0)

    def test_two_anchors_linear_between(self):
        asm = AdjointStateMethod()
        g = self._make(5)
        # anchors at 0 (value 0.0) and 4 (value 4.0)
        result = asm._interpolate_gradient(g, {0: 0.0, 4: 4.0}, 5)
        expected = [0.0, 1.0, 2.0, 3.0, 4.0]
        np.testing.assert_allclose(result, expected, atol=1e-10)

    def test_extrapolation_before_first_anchor(self):
        asm = AdjointStateMethod()
        g = self._make(10)
        result = asm._interpolate_gradient(g, {5: 7.0, 9: 9.0}, 10)
        # Indices 0-4 should equal anchor at 5
        np.testing.assert_allclose(result[:5], 7.0, atol=1e-10)

    def test_extrapolation_after_last_anchor(self):
        asm = AdjointStateMethod()
        g = self._make(10)
        result = asm._interpolate_gradient(g, {0: 1.0, 5: 6.0}, 10)
        # Indices 5-9 should equal anchor at 5
        np.testing.assert_allclose(result[5:], 6.0, atol=1e-10)

    def test_empty_anchors_returns_zeros(self):
        asm = AdjointStateMethod()
        g = self._make(5)
        result = asm._interpolate_gradient(g, {}, 5)
        np.testing.assert_array_equal(result, np.zeros(5))

    def test_anchor_at_each_end(self):
        asm = AdjointStateMethod()
        g = self._make(6)
        result = asm._interpolate_gradient(g, {0: 0.0, 5: 5.0}, 6)
        np.testing.assert_allclose(result, [0.0, 1.0, 2.0, 3.0, 4.0, 5.0], atol=1e-10)

    def test_three_anchors(self):
        asm = AdjointStateMethod()
        g = self._make(11)
        # anchors: 0→0, 5→10, 10→0
        result = asm._interpolate_gradient(g, {0: 0.0, 5: 10.0, 10: 0.0}, 11)
        np.testing.assert_allclose(result[0], 0.0, atol=1e-10)
        np.testing.assert_allclose(result[5], 10.0, atol=1e-10)
        np.testing.assert_allclose(result[10], 0.0, atol=1e-10)
        # midpoint between 0 and 5
        np.testing.assert_allclose(result[2], 4.0, atol=1e-10)
        # midpoint between 5 and 10
        np.testing.assert_allclose(result[7], 6.0, atol=1e-10)

    def test_all_points_nonzero_after_interpolation(self):
        """Before the fix, only anchor points were non-zero."""
        asm = AdjointStateMethod()
        g = self._make(100)
        anchors = {0: 1.0, 50: 2.0, 99: 3.0}
        result = asm._interpolate_gradient(g, anchors, 100)
        # No point should be zero (all between 1.0 and 3.0)
        assert np.all(result > 0.0)


class TestComputeGradients:
    def test_linear_objective_gradient_correct(self):
        """f(x) = sum(x) → gradient is all-ones vector."""
        asm = AdjointStateMethod()
        params = np.zeros(100)
        grads = asm.compute_gradients(lambda p: float(np.sum(p)), params)
        # All gradients should be ≈ 1.0 after interpolation
        np.testing.assert_allclose(grads, np.ones(100), atol=1e-5)

    def test_quadratic_objective_gradient_shape(self):
        """f(x) = sum(x²) → gradient ≈ 2x at each point."""
        asm = AdjointStateMethod()
        params = np.ones(64)
        grads = asm.compute_gradients(lambda p: float(np.sum(p ** 2)), params)
        assert grads.shape == (64,)
        # All values should be close to 2.0
        np.testing.assert_allclose(grads, np.full(64, 2.0), atol=0.1)

    def test_returns_ndarray(self):
        asm = AdjointStateMethod()
        params = np.ones(25)
        grads = asm.compute_gradients(lambda p: float(np.sum(p)), params)
        assert isinstance(grads, np.ndarray)
        assert grads.shape == (25,)

    def test_no_zero_interior_points(self):
        """Before the fix, non-anchor points stayed at zero — verify this is fixed."""
        asm = AdjointStateMethod()
        params = np.ones(81)  # √81 = 9 anchors
        grads = asm.compute_gradients(lambda p: float(np.sum(p)), params)
        # f(x)=sum(x) → gradient should be ~1.0 everywhere, not zero
        zero_interior = np.sum(grads == 0.0)
        assert zero_interior == 0, f"{zero_interior} points have zero gradient (interpolation broken)"

    def test_small_dimension(self):
        asm = AdjointStateMethod()
        params = np.array([1.0, 2.0, 3.0])
        grads = asm.compute_gradients(lambda p: float(np.sum(p)), params)
        assert grads.shape == (3,)

    def test_single_param(self):
        asm = AdjointStateMethod()
        params = np.array([5.0])
        grads = asm.compute_gradients(lambda p: float(p[0] ** 2), params)
        np.testing.assert_allclose(grads[0], 10.0, atol=1e-4)


class TestEfficiencyMetrics:
    def test_savings_percent(self):
        asm = AdjointStateMethod()
        metrics = asm.get_efficiency_metrics(10000)
        assert metrics["num_anchors"] == 100  # √10000
        assert metrics["full_gradients_needed"] == 10000
        assert metrics["computation_savings_percent"] == pytest.approx(99.0, abs=0.1)

    def test_complexity_string(self):
        asm = AdjointStateMethod()
        metrics = asm.get_efficiency_metrics(100)
        assert "O(√100)" in metrics["complexity"]
        assert "O(100)" in metrics["complexity"]
