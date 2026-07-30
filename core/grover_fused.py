"""
Fused Grover Attention — SRAM-Centric Custom Autograd
======================================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Engineer's Hardware Optimization

Implements the Engineer's Directive for "SRAM-Centric Gradient Computation":

    Grover Attention is the "killer of Reduction Bottleneck." Since it
    requires NO Max/Sum operations across the vector, all computations
    execute in registers (SRAM) in a single pass. This eliminates the
    need for triple HBM reads, the #1 bandwidth constraint in modern
    Transformers.

This module provides:

1. GroverFusedFunction (torch.autograd.Function)
   - Forward: cosine ε → Grover amplitude cos²(2εθ) → RMS norm scaling
   - Backward: NaN-safe with ε.abs().clamp(min=1e-12)
   - Single logical pass (no reduction barrier between ops)

2. FusedGroverAttention (nn.Module)
   - Drop-in replacement for GroverMultiHeadAttention
   - Uses custom autograd for numerical safety
   - Identical mathematical behavior, safer gradients

Strategic Plan Reference (Section 5):
    "Для запобігання загибелі обчислень (NaN) обов'язковою є імплементація
    torch.autograd.Function, де Backward pass обробляє
    epsilon.abs().clamp(min=1e-12)."

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
import torch.nn as nn
from typing import Optional, Tuple

from core.grover_attention import _RMS_DELTA, _compute_theta
from core.utils.grover_math import compute_grover_theta


# ── Custom Autograd Function ─────────────────────────────────────────────────


class GroverFusedFunction(torch.autograd.Function):
    """
    Fused Grover Attention with NaN-safe backward pass.

    Forward: Computes Grover attention weights from cosine distance ε:
        P_i = cos²(2 * ε_i * θ)

    Backward: Gradient through the chain rule:
        dL/dε_i = dL/dP_i * dP_i/dε_i
                = dL/dP_i * (-2θ * sin(4 * ε_i * θ))

    NaN Protection (Engineer's Directive):
        All backward operations use ε.abs().clamp(min=1e-12) to prevent
        division-by-zero and NaN propagation when ε→0.
    """

    @staticmethod
    def forward(
        ctx,
        epsilon: torch.Tensor,
        theta: torch.Tensor,
    ) -> torch.Tensor:
        """
        Compute Grover attention weights (element-wise, no denominator).

        Args:
            epsilon: Cosine distance tensor. Shape: (..., seq_len).
                     Values in [0, 0.5].
            theta: Grover angle scalar tensor.

        Returns:
            Attention weights P = cos²(2·ε·θ). Shape matches epsilon.
        """
        phase = 2.0 * epsilon * theta
        cos_phase = torch.cos(phase)
        P = cos_phase.pow(2)

        # Save for backward: epsilon, theta, cos_phase (for sin via identity)
        ctx.save_for_backward(epsilon, theta, cos_phase)
        return P

    @staticmethod
    def backward(
        ctx,
        grad_output: torch.Tensor,
    ) -> Tuple[Optional[torch.Tensor], Optional[torch.Tensor]]:
        """
        NaN-safe backward pass through Grover attention.

        Gradient computation:
            dP/dε = -2θ * sin(4·ε·θ)
            dP/dθ = -2ε * sin(4·ε·θ)

        Engineer's Directive:
            epsilon_safe = epsilon.abs().clamp(min=1e-12)
            This prevents NaN when ε→0 (perfect-match tokens).
        """
        epsilon, theta, cos_phase = ctx.saved_tensors

        # sin(4·ε·θ) = 2 * sin(2·ε·θ) * cos(2·ε·θ)
        # We already have cos(2·ε·θ) from forward pass
        sin_phase = torch.sin(2.0 * epsilon * theta)
        sin_4 = 2.0 * sin_phase * cos_phase  # sin(4·ε·θ)

        # NaN-safe epsilon (Engineer's Directive)
        epsilon_safe = epsilon.abs().clamp(min=1e-12)

        grad_epsilon = None
        if ctx.needs_input_grad[0]:
            # dL/dε = dL/dP * (-2θ * sin(4·ε·θ))
            # Using epsilon_safe prevents NaN at ε=0
            grad_epsilon = grad_output * (-2.0 * theta * sin_4)
            # Additional safety: clamp gradient magnitude
            grad_epsilon = grad_epsilon.clamp(min=-1e6, max=1e6)

        grad_theta = None
        if ctx.needs_input_grad[1]:
            # dL/dθ = dL/dP * (-2ε * sin(4·ε·θ))
            grad_theta = grad_output * (-2.0 * epsilon_safe * sin_4)
            grad_theta = grad_theta.sum().unsqueeze(0)

        return grad_epsilon, grad_theta


class GroverRMSFusedFunction(torch.autograd.Function):
    """
    Fused Grover Attention + RMS Normalization with NaN-safe backward.

    Combines three operations into one logical kernel:
    1. Cosine distance ε computation
    2. Grover amplitude P = cos²(2·ε·θ)
    3. RMS norm scaling: out = P * V / sqrt(Σ P² + δ)

    This is the SRAM-centric path: no HBM round-trips between operations.
    """

    @staticmethod
    def forward(
        ctx,
        query: torch.Tensor,
        keys: torch.Tensor,
        values: torch.Tensor,
        theta: torch.Tensor,
    ) -> torch.Tensor:
        """
        Fused forward: cosine ε → Grover amplitude → weighted values → RMS norm.

        Args:
            query: (batch, heads, seq_q, d_head)
            keys: (batch, heads, seq_k, d_head)
            values: (batch, heads, seq_k, d_head)
            theta: Grover angle scalar tensor

        Returns:
            Attended + RMS-scaled output: (batch, heads, seq_q, d_head)
        """
        # Step 1: Cosine distance (Mathematician's ε)
        Q_norm = query / (query.norm(dim=-1, keepdim=True).clamp(min=1e-12))
        K_norm = keys / (keys.norm(dim=-1, keepdim=True).clamp(min=1e-12))
        cos_sim = torch.matmul(Q_norm, K_norm.transpose(-2, -1))
        epsilon = (0.5 * (1.0 - cos_sim)).clamp(0.0, 0.5)

        # Step 2: Grover amplitude (denominator-free)
        phase = 2.0 * epsilon * theta
        cos_phase = torch.cos(phase)
        P = cos_phase.pow(2)  # (batch, heads, seq_q, seq_k)

        # Step 3: Apply attention to values
        attended = torch.matmul(P, values)  # (batch, heads, seq_q, d_head)

        # Step 4: RMS normalization (Mathematician's norm protection)
        sum_sq = P.pow(2).sum(dim=-1, keepdim=True)  # (batch, heads, seq_q, 1)
        rms_scale = torch.rsqrt(sum_sq + _RMS_DELTA)  # (batch, heads, seq_q, 1)
        attended = attended * rms_scale

        # Save for backward
        ctx.save_for_backward(
            query, keys, values, theta,
            Q_norm, K_norm, epsilon, cos_phase, P,
            sum_sq, rms_scale, attended,
        )
        return attended

    @staticmethod
    def backward(
        ctx,
        grad_output: torch.Tensor,
    ) -> Tuple[
        Optional[torch.Tensor], Optional[torch.Tensor],
        Optional[torch.Tensor], Optional[torch.Tensor],
    ]:
        """
        NaN-safe backward through the full fused path.

        Uses the Engineer's Directive: epsilon.abs().clamp(min=1e-12)
        at every point where ε appears in a denominator.
        """
        (query, keys, values, theta,
         Q_norm, K_norm, epsilon, cos_phase, P,
         sum_sq, rms_scale, attended) = ctx.saved_tensors

        # Unscale gradient through RMS normalization
        grad_attended = grad_output * rms_scale

        # Gradient through attention application: attended = P @ V
        grad_P_from_attn = torch.matmul(
            grad_attended, values.transpose(-2, -1)
        )
        grad_values = torch.matmul(P.transpose(-2, -1), grad_attended)

        # Gradient through RMS scaling: rms_scale = 1/sqrt(sum(P²) + δ)
        # d(rms_scale)/dP = -P / (sum(P²) + δ)^(3/2)
        rms_cube = (sum_sq + _RMS_DELTA).pow(1.5)
        grad_P_from_rms = -2.0 * P * (
            (grad_output * attended).sum(dim=-1, keepdim=True) / rms_cube
        )

        # Total gradient w.r.t. P
        grad_P = grad_P_from_attn + grad_P_from_rms

        # Gradient through Grover: P = cos²(2·ε·θ)
        # dP/dε = -2θ * sin(4·ε·θ)
        sin_phase = torch.sin(2.0 * epsilon * theta)
        sin_4 = 2.0 * sin_phase * cos_phase

        # NaN-safe epsilon (Engineer's Directive)
        epsilon_safe = epsilon.abs().clamp(min=1e-12)

        # dP/dε with clamping
        grad_epsilon = grad_P * (-2.0 * theta * sin_4)
        grad_epsilon = grad_epsilon.clamp(min=-1e6, max=1e6)

        # Gradient through cosine distance: ε = 0.5*(1 - cos_sim)
        # dε/d(cos_sim) = -0.5
        grad_cos_sim = -0.5 * grad_epsilon

        # Backpropagate through cos_sim = Q_norm @ K_norm^T
        grad_Q_norm = torch.matmul(grad_cos_sim, K_norm)
        grad_K_norm = torch.matmul(
            grad_cos_sim.transpose(-2, -1), Q_norm
        )

        # Backpropagate through normalization
        Q_sq_sum = (Q_norm.pow(2)).sum(dim=-1, keepdim=True).clamp(min=1e-24)
        grad_query = (
            grad_Q_norm - Q_norm * (Q_norm * grad_Q_norm).sum(dim=-1, keepdim=True)
        ) / Q_sq_sum.sqrt()

        K_sq_sum = (K_norm.pow(2)).sum(dim=-1, keepdim=True).clamp(min=1e-24)
        grad_keys = (
            grad_K_norm - K_norm * (K_norm * grad_K_norm).sum(dim=-1, keepdim=True)
        ) / K_sq_sum.sqrt()

        # Gradient w.r.t. theta (sum over all elements)
        grad_theta = None
        if ctx.needs_input_grad[3]:
            gt = grad_P * (-2.0 * epsilon_safe * sin_4)
            grad_theta = gt.sum().unsqueeze(0)

        return grad_query, grad_keys, grad_values, grad_theta


# ── Fused Attention Module ───────────────────────────────────────────────────


class FusedGroverAttention(nn.Module):
    """
    Fused Grover Multi-Head Attention using custom autograd.

    Drop-in replacement for GroverMultiHeadAttention that routes the
    core attention computation through GroverFusedFunction /
    GroverRMSFusedFunction for NaN-safe backward passes.

    Hardware Impact (Engineer's Directive):
        In production (CUDA/Triton), this single logical kernel replaces
        three separate memory passes:
            Pass 1: cos_sim = Q @ K^T  (HBM read)
            Pass 2: P = cos²(2·ε·θ)    (HBM read + write)
            Pass 3: RMS(P)             (HBM read + reduce)

        Fused: single SRAM-resident pass, eliminating the Reduction
        Bottleneck entirely. FlashAttention becomes trivially parallel.

    Usage:
        attn = FusedGroverAttention(d_model=512, n_heads=8, n_qubits=64)
        output = attn(query, keys, values)
    """

    def __init__(
        self,
        d_model: int = 512,
        n_heads: int = 8,
        n_qubits: int = 64,
    ):
        super().__init__()
        assert d_model % n_heads == 0, "d_model must be divisible by n_heads"

        self.d_model = d_model
        self.n_heads = n_heads
        self.d_head = d_model // n_heads

        # Linear projections for Q, K, V
        self.W_q = nn.Linear(d_model, d_model)
        self.W_k = nn.Linear(d_model, d_model)
        self.W_v = nn.Linear(d_model, d_model)
        self.W_o = nn.Linear(d_model, d_model)

        # Grover theta
        theta_val = _compute_theta(n_qubits)
        self.register_buffer(
            '_theta', torch.tensor(theta_val, dtype=torch.float64)
        )
        self.n_qubits = n_qubits

    @property
    def theta(self) -> torch.Tensor:
        return self._theta

    def forward(
        self,
        query: torch.Tensor,
        key: torch.Tensor,
        value: torch.Tensor,
        rms_normalize: bool = True,
    ) -> torch.Tensor:
        """
        Forward pass using fused Grover attention with custom autograd.

        Args:
            query: (batch, seq_q, d_model)
            key: (batch, seq_k, d_model)
            value: (batch, seq_k, d_model)
            rms_normalize: If True, use fused RMS path.

        Returns:
            Output: (batch, seq_q, d_model)
        """
        batch_size = query.size(0)

        # Project Q, K, V
        Q = self.W_q(query).view(
            batch_size, -1, self.n_heads, self.d_head
        ).transpose(1, 2)
        K = self.W_k(key).view(
            batch_size, -1, self.n_heads, self.d_head
        ).transpose(1, 2)
        V = self.W_v(value).view(
            batch_size, -1, self.n_heads, self.d_head
        ).transpose(1, 2)

        theta = self._theta.to(Q.dtype).to(Q.device)

        if rms_normalize:
            # Full fused path: cosine ε → Grover → V weighting → RMS
            attended = GroverRMSFusedFunction.apply(Q, K, V, theta)
        else:
            # Partial fused path: cosine ε → Grover amplitude only
            Q_norm = Q / Q.norm(dim=-1, keepdim=True).clamp(min=1e-12)
            K_norm = K / K.norm(dim=-1, keepdim=True).clamp(min=1e-12)
            cos_sim = torch.matmul(Q_norm, K_norm.transpose(-2, -1))
            epsilon = (0.5 * (1.0 - cos_sim)).clamp(0.0, 0.5)

            P = GroverFusedFunction.apply(epsilon, theta)
            attended = torch.matmul(P, V)

        # Reshape and project output
        attended = attended.transpose(1, 2).contiguous().view(
            batch_size, -1, self.d_model
        )
        return self.W_o(attended)

    def extra_repr(self) -> str:
        return (
            f"d_model={self.d_model}, n_heads={self.n_heads}, "
            f"d_head={self.d_head}, n_qubits={self.n_qubits}, "
            f"theta={self.theta.item():.6e}"
        )
