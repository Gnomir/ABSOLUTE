"""
Tests for vectorized fractal initialization in n_annealing.py.
Verifies that vectorized operations produce correct results.
"""

import pytest
import torch
import math


class TestFractalInitVectorized:
    """Tests for vectorized FractalInit.project_from_parent."""

    def test_1d_vectorized(self):
        """Test 1D vectorized projection produces correct shape."""
        from core.n_annealing import FractalInit
        parent = torch.randn(10)
        result = FractalInit.project_from_parent(parent, n_new_dims=5)
        assert result.shape == (5,)

    def test_2d_vectorized(self):
        """Test 2D vectorized projection produces correct shape."""
        from core.n_annealing import FractalInit
        parent = torch.randn(10, 8)
        result = FractalInit.project_from_parent(parent, n_new_dims=5)
        assert result.shape == (5, 8)

    def test_1d_values_deterministic(self):
        """Test 1D vectorized projection is deterministic."""
        from core.n_annealing import FractalInit
        parent = torch.randn(10)
        result1 = FractalInit.project_from_parent(parent, n_new_dims=5)
        result2 = FractalInit.project_from_parent(parent, n_new_dims=5)
        assert torch.allclose(result1, result2)

    def test_2d_values_deterministic(self):
        """Test 2D vectorized projection is deterministic."""
        from core.n_annealing import FractalInit
        parent = torch.randn(10, 8)
        result1 = FractalInit.project_from_parent(parent, n_new_dims=5)
        result2 = FractalInit.project_from_parent(parent, n_new_dims=5)
        assert torch.allclose(result1, result2)

    def test_golden_ratio_distribution(self):
        """Test that indices follow golden ratio distribution."""
        from core.n_annealing import FractalInit, _PHI
        parent = torch.randn(100)
        result = FractalInit.project_from_parent(parent, n_new_dims=10)
        
        # Check that result is not all zeros (valid computation)
        assert result.abs().sum() > 0
        
        # Check that values are close to parent values (golden ratio projection)
        for i in range(10):
            src_idx = int((i * _PHI) % 100)
            # Allow for perturbation factor of 0.01
            assert abs(result[i].item() - parent[src_idx].item()) < 0.1

    def test_perturbation_magnitude(self):
        """Test that perturbation is within expected bounds."""
        from core.n_annealing import FractalInit
        parent = torch.ones(10)  # All ones for easy verification
        result = FractalInit.project_from_parent(parent, n_new_dims=5)
        
        # Perturbation should be ±1% of parent value
        for i in range(5):
            assert 0.99 <= result[i].item() <= 1.01

    def test_higher_dim_fallback(self):
        """Test higher-dim fallback to scaled random."""
        from core.n_annealing import FractalInit
        parent = torch.randn(2, 3, 4)  # 3D tensor
        result = FractalInit.project_from_parent(parent, n_new_dims=2)
        assert result.shape == (2, 3, 4)
        # Should have similar statistics to parent
        assert abs(result.std().item() - parent.std().item()) < 0.5
