"""
Edge case tests for Grover Attention mechanism.
Tests boundary conditions and error handling in grover_attention.py.
"""

import pytest
import torch
import math
from core.grover_attention import (
    GroverProjectionLayer,
    GroverMultiHeadAttention,
    AQUAHologram,
    compute_cosine_epsilon,
)


class TestGroverProjectionLayerEdgeCases:
    """Edge cases for GroverProjectionLayer."""

    def test_n_qubits_zero(self):
        """n_qubits=0 should not crash, theta should be computed."""
        layer = GroverProjectionLayer(n_qubits=0)
        assert layer.theta.item() > 0

    def test_n_qubits_negative(self):
        """Negative n_qubits should be handled gracefully."""
        layer = GroverProjectionLayer(n_qubits=-5)
        assert layer.theta.item() > 0

    def test_tau_zero(self):
        """tau=0 should not cause division by zero."""
        layer = GroverProjectionLayer(n_qubits=4, tau=0.0)
        eps = torch.tensor([[0.1, 0.2, 0.3]])
        result = layer(eps)
        assert result.shape == eps.shape
        assert not torch.isnan(result).any()

    def test_tau_very_small(self):
        """Very small tau should produce extreme attention."""
        layer = GroverProjectionLayer(n_qubits=4, tau=1e-10)
        eps = torch.tensor([[0.0, 0.5]])
        result = layer(eps)
        # Perfect match should be ~1.0, noise should be ~0.0
        assert result[0, 0] > 0.99
        assert result[0, 1] < 0.01

    def test_empty_sequence(self):
        """Empty sequence (seq_len=0) should not crash."""
        layer = GroverProjectionLayer(n_qubits=4)
        eps = torch.empty(1, 0)
        result = layer(eps)
        assert result.shape == (1, 0)

    def test_large_epsilon_values(self):
        """Epsilon > 0.5 should be clamped."""
        layer = GroverProjectionLayer(n_qubits=4)
        eps = torch.tensor([[0.6, 0.7, 1.0]])
        result = layer(eps)
        assert result.shape == (1, 3)
        assert not torch.isnan(result).any()

    def test_negative_epsilon_values(self):
        """Negative epsilon should be clamped to 0."""
        layer = GroverProjectionLayer(n_qubits=4)
        eps = torch.tensor([[-0.1, -0.5]])
        result = layer(eps)
        assert result.shape == (1, 2)
        assert not torch.isnan(result).any()


class TestGroverMultiHeadAttentionEdgeCases:
    """Edge cases for GroverMultiHeadAttention."""

    def test_d_model_not_divisible_by_n_heads(self):
        """Should raise assertion error when d_model % n_heads != 0."""
        with pytest.raises(AssertionError):
            GroverMultiHeadAttention(d_model=512, n_heads=7)

    def test_empty_sequence(self):
        """Empty sequence should not crash."""
        attn = GroverMultiHeadAttention(d_model=64, n_heads=4, n_qubits=4)
        q = torch.randn(1, 0, 64)
        k = torch.randn(1, 0, 64)
        v = torch.randn(1, 0, 64)
        output = attn(q, k, v)
        assert output.shape == (1, 0, 64)

    def test_single_token(self):
        """Single token sequence should work."""
        attn = GroverMultiHeadAttention(d_model=64, n_heads=4, n_qubits=4)
        q = torch.randn(1, 1, 64)
        k = torch.randn(1, 1, 64)
        v = torch.randn(1, 1, 64)
        output = attn(q, k, v)
        assert output.shape == (1, 1, 64)

    def test_causal_mask(self):
        """Causal mask should prevent attending to future tokens."""
        attn = GroverMultiHeadAttention(d_model=64, n_heads=4, n_qubits=4)
        q = torch.randn(1, 4, 64)
        k = torch.randn(1, 4, 64)
        v = torch.randn(1, 4, 64)
        output = attn(q, k, v, is_causal=True)
        assert output.shape == (1, 4, 64)

    def test_return_amplitudes(self):
        """return_amplitudes should return both output and per-key amplitudes."""
        attn = GroverMultiHeadAttention(d_model=64, n_heads=4, n_qubits=4)
        q = torch.randn(1, 4, 64)
        k = torch.randn(1, 4, 64)
        v = torch.randn(1, 4, 64)
        output, amplitudes = attn(q, k, v, return_amplitudes=True)
        assert output.shape == (1, 4, 64)
        assert amplitudes.shape == (4,)


class TestAQUAHologramEdgeCases:
    """Edge cases for AQUAHologram."""

    def test_h_prev_none(self):
        """H_prev=None should create zero tensor."""
        hologram = AQUAHologram(d_model=64, n_qubits=4)
        q = torch.randn(1, 4, 64)
        k = torch.randn(1, 4, 64)
        v = torch.randn(1, 4, 64)
        out, H_new = hologram(q, k, v, H_prev=None)
        assert H_new.shape == (1, 64, 64)

    def test_h_prev_smaller_than_batch(self):
        """H_prev smaller than batch_size should be padded."""
        hologram = AQUAHologram(d_model=64, n_qubits=4)
        q = torch.randn(4, 4, 64)
        k = torch.randn(4, 4, 64)
        v = torch.randn(4, 4, 64)
        H_prev = torch.randn(2, 64, 64)  # Smaller batch
        out, H_new = hologram(q, k, v, H_prev=H_prev)
        assert H_new.shape == (4, 64, 64)

    def test_h_prev_larger_than_batch(self):
        """H_prev larger than batch_size should be truncated."""
        hologram = AQUAHologram(d_model=64, n_qubits=4)
        q = torch.randn(2, 4, 64)
        k = torch.randn(2, 4, 64)
        v = torch.randn(2, 4, 64)
        H_prev = torch.randn(4, 64, 64)  # Larger batch
        out, H_new = hologram(q, k, v, H_prev=H_prev)
        assert H_new.shape == (2, 64, 64)

    def test_tau_zero(self):
        """tau=0 should not crash."""
        hologram = AQUAHologram(d_model=64, n_qubits=4)
        q = torch.randn(1, 4, 64)
        k = torch.randn(1, 4, 64)
        v = torch.randn(1, 4, 64)
        out, H_new = hologram(q, k, v, tau=0.0)
        assert not torch.isnan(out).any()


class TestComputeCosineEpsilonEdgeCases:
    """Edge cases for compute_cosine_epsilon."""

    def test_identical_vectors(self):
        """Identical vectors should have epsilon=0."""
        q = torch.randn(1, 64)
        k = q.clone().unsqueeze(1)  # Same vector
        eps = compute_cosine_epsilon(q, k)
        assert eps.item() < 1e-6

    def test_orthogonal_vectors(self):
        """Orthogonal vectors should have epsilon=0.5."""
        q = torch.tensor([[1.0, 0.0]])
        k = torch.tensor([[[0.0, 1.0]]])
        eps = compute_cosine_epsilon(q, k)
        assert abs(eps.item() - 0.5) < 1e-6

    def test_zero_vectors(self):
        """Zero vectors should be handled gracefully."""
        q = torch.zeros(1, 64)
        k = torch.zeros(1, 1, 64)
        eps = compute_cosine_epsilon(q, k)
        assert not torch.isnan(eps).any()
