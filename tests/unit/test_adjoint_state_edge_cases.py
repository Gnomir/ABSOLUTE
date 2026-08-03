"""
Edge case tests for Adjoint State module.
Tests boundary conditions and error handling.
"""

import pytest
import numpy as np


class TestAdjointStateEdgeCases:
    """Edge cases for AdjointStateMethod."""

    def test_import(self):
        """Test that adjoint_state can be imported."""
        from core.adjoint_state import AdjointStateMethod
        assert AdjointStateMethod is not None

    def test_instantiation(self):
        """Test basic instantiation."""
        from core.adjoint_state import AdjointStateMethod
        state = AdjointStateMethod()
        assert state is not None

    def test_zero_dimension_anchors(self):
        """Test anchor computation with zero dimension."""
        from core.adjoint_state import AdjointStateMethod
        state = AdjointStateMethod()
        anchors = state.compute_fractal_anchors(0)
        assert isinstance(anchors, list)

    def test_large_dimension_anchors(self):
        """Test anchor computation with large dimension."""
        from core.adjoint_state import AdjointStateMethod
        state = AdjointStateMethod()
        anchors = state.compute_fractal_anchors(10000)
        assert isinstance(anchors, list)
        assert len(anchors) > 0

    def test_single_dimension_anchors(self):
        """Test anchor computation with dimension = 1."""
        from core.adjoint_state import AdjointStateMethod
        state = AdjointStateMethod()
        anchors = state.compute_fractal_anchors(1)
        assert isinstance(anchors, list)

    def test_gradient_computation(self):
        """Test gradient computation."""
        from core.adjoint_state import AdjointStateMethod
        state = AdjointStateMethod()
        
        def objective(x):
            return np.sum(x ** 2)
        
        params = np.array([1.0, 2.0, 3.0])
        gradients = state.compute_gradients(objective, params)
        assert gradients.shape == params.shape

    def test_efficiency_metrics(self):
        """Test efficiency metrics computation."""
        from core.adjoint_state import AdjointStateMethod
        state = AdjointStateMethod()
        metrics = state.get_efficiency_metrics(100)
        assert 'dimension' in metrics
        assert 'num_anchors' in metrics
        assert 'computation_savings_percent' in metrics
