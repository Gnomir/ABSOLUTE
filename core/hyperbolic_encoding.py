"""
Hyperbolic Positional Encoding — Poincaré Disk Transformer
===========================================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Architect's Geometric Directive

Implements the Architect's Directive from the Strategic Plan (Section 3):
    "For infinite context (N → ∞), tokens should be placed in HYPERBOLIC
    space (Poincaré Disk) — recent tokens at center, old tokens fractally
    compressed at the boundary."

The Poincaré Disk Model
------------------------
    The Poincaré disk D = {z ∈ ℂ : |z| < 1} is a model of hyperbolic
    geometry where distances grow exponentially near the boundary |z|→1.
    This naturally models "information compression" — recent tokens live
    near the center (high resolution), while old tokens are compressed
    near the boundary (exponentially packed).

Key Operations:
    1. Möbius Addition: a ⊕ b = (a + b) / (1 + a*·b)
       The natural addition in hyperbolic space. Preserves disk boundary.

    2. Hyperbolic Distance: d(a,b) = arcosh(1 + 2|a-b|²/((1-|a|²)(1-|b|²)))
       Exponentially growing distance near the boundary.

    3. Positional Embedding:
       Recent tokens: r ≈ 0 (center of disk, maximum resolution)
       Old tokens: r ≈ tanh(log₂(age+1)/C) (exponentially compressed)

    4. Möbius Barycenter: Weighted combination of hyperbolic positions
       using Möbius gyromidpoint formula.

Strategic Plan References:
    - Section 3: "гіперболічного позиційного кодування"
    - Section 5: "Динамічне витіснення KV-Cache"
    - Architect: "фрак­тально стискати історію токенів біля країв диска"

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
import torch.nn as nn
from typing import Optional, Tuple, List


# Golden ratio and golden angle (Architect's Fibonacci directive)
_PHI = (1.0 + math.sqrt(5.0)) / 2.0
_GOLDEN_ANGLE = 2.0 * math.pi / (_PHI * _PHI)  # ~137.508°


# ── Möbius Operations ───────────────────────────────────────────────────────


def mobius_add(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    """
    Möbius addition in the Poincaré disk.

    Formula: a ⊕ b = (a + b) / (1 + ⟨a, b⟩)

    where ⟨a, b⟩ is the Euclidean inner product. This is the natural
    addition operation in hyperbolic space that preserves the disk
    boundary (|a ⊕ b| < 1 whenever |a| < 1 and |b| < 1).

    Args:
        a: First tensor. Shape: (..., d)
        b: Second tensor. Shape: (..., d)

    Returns:
        Möbius sum. Shape: (..., d)
    """
    inner = (a * b).sum(dim=-1, keepdim=True)
    denom = (1.0 + inner).clamp(min=1e-12)
    return (a + b) / denom


def mobius_scalar_mult(r: torch.Tensor, a: torch.Tensor) -> torch.Tensor:
    """
    Möbius scalar multiplication in the Poincaré disk.

    Formula: r ⊗ a = tanh(r · arctanh(|a|)) · a / |a|

    This is the natural scalar multiplication that respects hyperbolic
    geometry. As |a| → 1 (near boundary), scaling becomes exponentially
    harder — reflecting the compressed nature of hyperbolic space.

    Args:
        r: Scalar tensor. Shape: (...)
        a: Vector tensor. Shape: (..., d)

    Returns:
        Scaled vector in hyperbolic space. Shape: (..., d)
    """
    a_norm = a.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    # arctanh(|a|) is only defined for |a| < 1
    a_safe = a_norm.clamp(max=1.0 - 1e-7)
    atanh_a = torch.atanh(a_safe)

    if r.dim() < a.dim():
        r = r.unsqueeze(-1)

    scaled_tanh = torch.tanh(r * atanh_a)
    return scaled_tanh * (a / a_norm)


def hyperbolic_distance(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    """
    Hyperbolic distance in the Poincaré disk.

    Formula: d(a,b) = arcosh(1 + 2|a-b|² / ((1-|a|²)(1-|b|²)))

    This distance grows exponentially near the boundary, naturally
    modeling the "information compression" of old context tokens.

    Args:
        a: First point. Shape: (..., d)
        b: Second point. Shape: (..., d)

    Returns:
        Hyperbolic distance tensor. Shape: (...)
    """
    diff = a - b
    diff_sq = (diff * diff).sum(dim=-1)
    a_sq = (a * a).sum(dim=-1)
    b_sq = (b * b).sum(dim=-1)

    denom = (1.0 - a_sq).clamp(min=1e-12) * (1.0 - b_sq).clamp(min=1e-12)
    arg = (1.0 + 2.0 * diff_sq / denom).clamp(min=1.0 + 1e-12)
    return torch.acosh(arg)


def mobius_barycenter(
    points: torch.Tensor,
    weights: torch.Tensor,
) -> torch.Tensor:
    """
    Compute the Möbius barycenter (weighted average in hyperbolic space).

    Uses the gyromidpoint formula:
        centroid = ⊕_i (w_i ⊗ p_i) / Σ w_i

    This is the hyperbolic analog of the Euclidean weighted average.
    Points near the boundary (|p|→1) are naturally de-weighted due to
    the exponential distance growth.

    Architect's Directive:
        For KV-Cache attention, the barycenter combines multiple cached
        token positions into a single hyperbolic reference point.

    Args:
        points: Tensor of points. Shape: (n, d)
        weights: Tensor of weights. Shape: (n,)

    Returns:
        Barycenter point. Shape: (d,)
    """
    # Möbius scalar multiply each point by its weight
    weighted_sum = torch.zeros_like(points[0])
    for i in range(points.shape[0]):
        wp = mobius_scalar_mult(weights[i], points[i])
        weighted_sum = mobius_add(weighted_sum, wp)

    # Normalize by total weight (Möbius scalar division)
    total_w = weights.sum().clamp(min=1e-12)
    return mobius_scalar_mult(1.0 / total_w, weighted_sum)


# ── Hyperbolic Positional Encoding ──────────────────────────────────────────


class HyperbolicPositionalEncoding(nn.Module):
    """
    Positional encoding on the Poincaré disk for infinite context.

    Replaces sinusoidal/golden-angle positional encoding with hyperbolic
    coordinates. Each position maps to a point on the Poincaré disk:

        - Recent tokens: near the center (r ≈ 0, high resolution)
        - Old tokens: near the boundary (r → 1, exponentially compressed)

    The radial coordinate uses the logarithmic compression:
        r(pos) = tanh(log₂(pos + 2) / C)

    where C is a scaling constant. The angular coordinate uses the
    golden angle for maximum information separation.

    For each position, the encoding is:
        PE(pos) = [r·cos(θ), r·sin(θ)] ⊕ rotation_matrix(d_model)

    where the rotation expands the 2D hyperbolic coordinate to d_model
    dimensions via a learned projection.

    Properties:
        - Exponentially compresses old context (infinite context length)
        - Golden angle ensures no two positions share similar phases
        - Möbius operations preserve hyperbolic geometry
        - Compatible with Grover Attention (cosine ε in hyperbolic space)
    """

    def __init__(
        self,
        d_model: int,
        max_len: int = 16384,
        log_scale: float = 10.0,
    ):
        """
        Args:
            d_model: Model dimension (must be even).
            max_len: Maximum sequence length for precomputation.
            log_scale: Compression scale C for log mapping.
        """
        super().__init__()
        self.d_model = d_model
        self.log_scale = log_scale

        # Precompute hyperbolic coordinates
        pe = torch.zeros(max_len, d_model)
        positions = torch.arange(max_len).float()

        # Radial coordinate: r(pos) = tanh(log₂(pos + 2) / C)
        r = torch.tanh(torch.log2(positions + 2.0) / log_scale)

        # Angular coordinate: golden angle progression
        angles = positions * _GOLDEN_ANGLE

        # 2D hyperbolic coordinates (on Poincaré disk)
        x_hyper = r * torch.cos(angles)  # (max_len,)
        y_hyper = r * torch.sin(angles)  # (max_len,)

        # Expand to d_model dimensions via sinusoidal modulation
        # This creates a rich encoding from the 2D hyperbolic base
        dim_indices = torch.arange(d_model // 2).float()
        freq_x = 1.0 / (10000.0 ** (2.0 * dim_indices / d_model))
        freq_y = 1.0 / (10000.0 ** (2.0 * dim_indices / d_model + 0.5))

        # Modulate hyperbolic coordinates with frequency bands
        pe[:, 0::2] = x_hyper.unsqueeze(1) * torch.sin(
            positions.unsqueeze(1) * freq_x.unsqueeze(0)
        )
        pe[:, 1::2] = y_hyper.unsqueeze(1) * torch.cos(
            positions.unsqueeze(1) * freq_y.unsqueeze(0)
        )

        self.register_buffer('pe', pe)
        self.register_buffer('r_coords', r)

        # Learned projection to refine the encoding
        self.proj = nn.Linear(d_model, d_model, bias=False)
        nn.init.eye_(self.proj.weight)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Add hyperbolic positional encoding to input embeddings.

        Args:
            x: Input tensor. Shape: (batch, seq_len, d_model).

        Returns:
            Tensor with hyperbolic positional encoding added.
        """
        seq_len = x.size(1)
        pe = self.pe[:seq_len].unsqueeze(0)  # (1, seq_len, d_model)
        return x + self.proj(pe)

    def get_hyperbolic_coords(self, positions: torch.Tensor) -> torch.Tensor:
        """
        Get the 2D hyperbolic coordinates for given positions.

        Args:
            positions: Integer position tensor. Shape: (...)

        Returns:
            Hyperbolic (x, y) coordinates. Shape: (..., 2)
        """
        r = torch.tanh(torch.log2(positions.float() + 2.0) / self.log_scale)
        angles = positions.float() * _GOLDEN_ANGLE
        return torch.stack([r * torch.cos(angles), r * torch.sin(angles)], dim=-1)

    def hyperbolic_distance_matrix(
        self, seq_len: int
    ) -> torch.Tensor:
        """
        Compute pairwise hyperbolic distance matrix.

        Args:
            seq_len: Sequence length.

        Returns:
            Distance matrix. Shape: (seq_len, seq_len)
        """
        coords = self.get_hyperbolic_coords(torch.arange(seq_len))
        # Expand for pairwise computation
        a = coords.unsqueeze(0)  # (1, seq, 2)
        b = coords.unsqueeze(1)  # (seq, 1, 2)
        return hyperbolic_distance(a, b)


# ── Hyperbolic Grover Attention ─────────────────────────────────────────────


class HyperbolicGroverAttention(nn.Module):
    """
    Grover Attention with hyperbolic distance modulation.

    Combines Grover's denominator-free attention mechanism with
    hyperbolic distance from the Poincaré disk. The attention score
    is modulated by the hyperbolic distance between query and key
    positions:

        ε_hyper = ε_grover * (1 + λ · d_hyperbolic(q_pos, k_pos))

    where λ is a learnable scaling factor. This means:
        - Tokens at similar hyperbolic radii: normal Grover attention
        - Tokens at very different radii: exponentially suppressed
        - Old tokens (near boundary) are naturally de-prioritized

    This is the key mechanism for infinite context: as the context
    grows, old tokens compress toward the disk boundary and their
    hyperbolic distance from recent tokens grows exponentially,
    naturally implementing the "eviction" described in the strategic
    plan without any explicit threshold.
    """

    def __init__(
        self,
        d_model: int = 512,
        n_heads: int = 8,
        n_qubits: int = 64,
        hyperbolic_lambda_init: float = 0.1,
    ):
        super().__init__()
        assert d_model % n_heads == 0

        self.d_model = d_model
        self.n_heads = n_heads
        self.d_head = d_model // n_heads

        # Q, K, V projections
        self.W_q = nn.Linear(d_model, d_model)
        self.W_k = nn.Linear(d_model, d_model)
        self.W_v = nn.Linear(d_model, d_model)
        self.W_o = nn.Linear(d_model, d_model)

        # Grover theta
        from core.grover_attention import _compute_theta
        theta_val = _compute_theta(n_qubits)
        self.register_buffer(
            '_theta', torch.tensor(theta_val, dtype=torch.float64)
        )

        # Learnable hyperbolic modulation strength
        self.log_lambda = nn.Parameter(
            torch.tensor(math.log(max(hyperbolic_lambda_init, 1e-10)))
        )

        # Position encoder for hyperbolic coordinates
        self.pos_enc = HyperbolicPositionalEncoding(d_model)

    @property
    def hyper_lambda(self) -> torch.Tensor:
        """Current hyperbolic modulation strength (always positive)."""
        return self.log_lambda.exp()

    def forward(
        self,
        query: torch.Tensor,
        key: torch.Tensor,
        value: torch.Tensor,
        rms_normalize: bool = True,
    ) -> torch.Tensor:
        """
        Forward pass: Hyperbolic-modulated Grover attention.

        Args:
            query: (batch, seq_q, d_model)
            key: (batch, seq_k, d_model)
            value: (batch, seq_k, d_model)
            rms_normalize: Apply RMS scaling to prevent norm explosion.

        Returns:
            Output: (batch, seq_q, d_model)
        """
        from core.grover_attention import _RMS_DELTA

        batch_size = query.size(0)
        seq_q = query.size(1)
        seq_k = key.size(1)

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

        # Cosine distance (Grover ε)
        Q_norm = Q / Q.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        K_norm = K / K.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        cos_sim = torch.matmul(Q_norm, K_norm.transpose(-2, -1))
        epsilon = (0.5 * (1.0 - cos_sim)).clamp(0.0, 0.5)

        # Hyperbolic distance modulation
        lam = self.hyper_lambda
        q_pos = torch.arange(seq_q, device=query.device)
        k_pos = torch.arange(seq_k, device=key.device)

        q_coords = self.pos_enc.get_hyperbolic_coords(q_pos)  # (seq_q, 2)
        k_coords = self.pos_enc.get_hyperbolic_coords(k_pos)  # (seq_k, 2)

        # Pairwise hyperbolic distance: (seq_q, seq_k)
        d_hyper = hyperbolic_distance(
            q_coords.unsqueeze(0), k_coords.unsqueeze(1)
        )

        # Modulate epsilon: ε' = ε * (1 + λ·d_hyper)
        # Broadcast: (1, 1, seq_q, seq_k) * (seq_q, seq_k)
        d_mod = (1.0 + lam * d_hyper).unsqueeze(0).unsqueeze(0)
        epsilon_mod = (epsilon * d_mod).clamp(0.0, 0.5)

        # Grover attention: P = cos²(2·ε'·θ)
        theta = self._theta.to(Q.dtype).to(Q.device)
        phase = 2.0 * epsilon_mod * theta
        P = torch.cos(phase).pow(2)

        # Apply attention to values
        attended = torch.matmul(P, V)

        if rms_normalize:
            sum_sq = P.pow(2).sum(dim=-1, keepdim=True)
            rms_scale = torch.rsqrt(sum_sq + _RMS_DELTA)
            attended = attended * rms_scale

        # Reshape and output projection
        attended = attended.transpose(1, 2).contiguous().view(
            batch_size, -1, self.d_model
        )
        return self.W_o(attended)
