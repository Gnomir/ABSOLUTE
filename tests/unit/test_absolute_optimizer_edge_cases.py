"""
Edge case tests for Absolute Optimizer.
Tests boundary conditions and error handling.
"""

import pytest
import torch


class TestAbsoluteOptimizerEdgeCases:
    """Edge cases for AbsoluteOptimizer."""

    def test_import(self):
        """Test that absolute_optimizer can be imported."""
        from core.absolute_optimizer import AbsoluteOptimizer
        assert AbsoluteOptimizer is not None

    def test_instantiation(self):
        """Test basic instantiation."""
        from core.absolute_optimizer import AbsoluteOptimizer
        model = torch.nn.Linear(10, 10)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.01)
        assert optimizer is not None

    def test_zero_lr(self):
        """Test with zero learning rate."""
        from core.absolute_optimizer import AbsoluteOptimizer
        model = torch.nn.Linear(10, 10)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.0)
        assert optimizer is not None

    def test_very_small_lr(self):
        """Test with very small learning rate."""
        from core.absolute_optimizer import AbsoluteOptimizer
        model = torch.nn.Linear(10, 10)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=1e-10)
        assert optimizer is not None

    def test_very_large_lr(self):
        """Test with very large learning rate."""
        from core.absolute_optimizer import AbsoluteOptimizer
        model = torch.nn.Linear(10, 10)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=1000.0)
        assert optimizer is not None

    def test_zero_gradient(self):
        """Test with zero gradient."""
        from core.absolute_optimizer import AbsoluteOptimizer
        model = torch.nn.Linear(10, 10)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.01)
        
        # Create zero gradient
        for param in model.parameters():
            param.grad = torch.zeros_like(param)
        
        optimizer.step()

    def test_large_gradient(self):
        """Test with large gradient."""
        from core.absolute_optimizer import AbsoluteOptimizer
        model = torch.nn.Linear(10, 10)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.01)
        
        # Create large gradient
        for param in model.parameters():
            param.grad = torch.ones_like(param) * 1000
        
        optimizer.step()


class TestCurvatureComputation:
    """Edge cases for curvature computation."""

    def test_zero_epsilon_curvature(self):
        """Test curvature at epsilon = 0."""
        from core.absolute_optimizer import _compute_curvature
        eps = torch.tensor([0.0])
        kappa = _compute_curvature(eps)
        assert not torch.isnan(kappa).any()

    def test_small_epsilon_curvature(self):
        """Test curvature at small epsilon."""
        from core.absolute_optimizer import _compute_curvature
        eps = torch.tensor([1e-8])
        kappa = _compute_curvature(eps)
        assert not torch.isnan(kappa).any()

    def test_large_epsilon_curvature(self):
        """Test curvature at large epsilon."""
        from core.absolute_optimizer import _compute_curvature
        eps = torch.tensor([1.0])
        kappa = _compute_curvature(eps)
        assert not torch.isnan(kappa).any()
