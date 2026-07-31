"""
Tests for optimized QALF Loss in qalf_loss.py.
Verifies that optimizations preserve correctness.
"""

import pytest
import torch
import math


class TestQALFLossOptimization:
    """Tests for QALF Loss optimizations."""

    def test_log2_m_caching(self):
        """Test that log2(M) is computed correctly."""
        from core.qalf_loss import _LOG2_M_DEFAULT

        # Test default value
        assert _LOG2_M_DEFAULT == 0.0  # log2(1) = 0

        # Test custom values
        assert abs(math.log2(2.0) - 1.0) < 1e-10
        assert abs(math.log2(4.0) - 2.0) < 1e-10
        assert abs(math.log2(0.5) - (-1.0)) < 1e-10

    def test_forward_pass_correctness(self):
        """Test that forward pass produces correct results."""
        from core.qalf_loss import QALFLoss

        epsilon = torch.tensor([0.1, 0.2, 0.3])
        N = torch.tensor([10.0, 20.0, 30.0])
        M = 2.0

        loss = QALFLoss.apply(epsilon, N, M)

        # Verify formula: L = 2 + 2*log2|eps| + log2(M) - N
        expected = 2.0 + 2.0 * torch.log2(epsilon.abs()) + math.log2(M) - N
        assert torch.allclose(loss, expected, atol=1e-6)

    def test_backward_pass_correctness(self):
        """Test that backward pass produces correct gradients."""
        from core.qalf_loss import QALFLoss

        epsilon = torch.tensor([0.1, 0.2, 0.3], requires_grad=True)
        N = torch.tensor([10.0, 20.0, 30.0], requires_grad=True)

        loss = QALFLoss.apply(epsilon, N)
        loss.sum().backward()

        # Gradients should exist
        assert epsilon.grad is not None
        assert N.grad is not None

        # N gradient should be -1
        assert torch.allclose(N.grad, torch.full_like(N.grad, -1.0))

    def test_epsilon_clamping(self):
        """Test that epsilon is properly clamped to prevent singularity."""
        from core.qalf_loss import QALFLoss

        # Very small epsilon should be clamped
        epsilon = torch.tensor([1e-15, 1e-16, 0.0])
        N = torch.tensor([10.0, 20.0, 30.0])

        loss = QALFLoss.apply(epsilon, N)

        # Should not produce NaN or Inf
        assert not torch.isnan(loss).any()
        assert not torch.isinf(loss).any()

    def test_m_zero_handling(self):
        """Test that M=0 is handled gracefully."""
        from core.qalf_loss import QALFLoss, _LOG2_M_DEFAULT

        epsilon = torch.tensor([0.1])
        N = torch.tensor([10.0])
        M = 0.0

        loss = QALFLoss.apply(epsilon, N, M)

        # Should use default log2(M) value
        expected = 2.0 + 2.0 * torch.log2(epsilon.abs()) + _LOG2_M_DEFAULT - N
        assert torch.allclose(loss, expected, atol=1e-6)

    def test_batch_processing(self):
        """Test that batch processing works correctly."""
        from core.qalf_loss import QALFLoss

        batch_size = 32
        epsilon = torch.randn(batch_size)
        N = torch.randn(batch_size)

        loss = QALFLoss.apply(epsilon, N)

        assert loss.shape == (batch_size,)
        assert not torch.isnan(loss).any()
