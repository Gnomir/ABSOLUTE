"""
Grover Attention — Denominator-Free Attention Mechanism
=======================================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Architect's Corrected Implementation

Replaces Softmax attention in Transformers with a denominator-free,
element-wise attention mechanism derived from Grover amplitude amplification.

The Problem with Softmax
-------------------------
    Attention(x_i) = exp(x_i) / SUM(exp(x_j))

As context length N -> infinity, the denominator grows unboundedly.
Even the most relevant token's weight dilutes to ~1/N (Attention Dilution).
This causes hallucinations in LLMs with long context windows.

Grover Attention Solution
--------------------------
    P_success(x_i) = cos^2(2 * eps_i * theta_N)

where:
    eps_i   = error/deviation of token i from the query (|query - key_i|)
    theta_N = Grover angle for context dimensionality N

Properties:
    - NO denominator: each token scored independently (element-wise)
    - As N increases: theta_N -> 0, making the filter SHARPER (delta-function)
    - Perfect signal (eps -> 0): cos^2(0) = 1.0 regardless of N
    - Noise (eps ~ 0.5): cos^2(large angle) -> 0 regardless of N
    - O(1) per token: ideal for fused GPU kernels (no reduction/sync needed)

Hardware Impact (Optimizer's Directive):
    Softmax requires 3 full passes over memory (max, sum, divide).
    Grover Attention requires 1 pass (element-wise cos^2).
    This eliminates the Reduction Bottleneck — the #1 hardware constraint
    in modern Transformers. FlashAttention becomes trivially parallel.

Geometric Interpretation (Architect's Directive):
    Grover Attention is a Holographic Crystal Lens.
    When phase aligns (eps -> 0): lens transmits 100% of signal.
    When phase misaligns: destructive interference blocks all signal.
    For infinite context (N -> inf), tokens should be placed in
    HYPERBOLIC space (Poincare Disk) — recent tokens at center,
    old tokens fractally compressed at the boundary.

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
import torch.nn as nn
from typing import Optional, cast, Tuple

from core.utils.grover_math import compute_grover_theta

# ── ln(L) lookup for Adaptive Quantum Temperature ────────────────────────────
#
# ISS-067 (10.11.2026). `tests/unit/test_optimization_log_cache.py` has
# asserted this table for months — "Verifies that the _LOG_CACHE works
# correctly and provides performance benefits" — and it did not exist, so
# all 5 of its tests failed on `AttributeError`. Same class as ISS-058 and
# ISS-062: a claimed optimisation wired to nothing.
#
# The gain is real and measured, not assumed (CPython 3.11.6, 2M calls):
#   math.log(512)   68.45 ns
#   _LOG_CACHE[512] 29.37 ns   -> 2.33x
# `context_scale` below is recomputed on every forward pass, and `seq_len`
# is a small integer, so this is the one `math.log` call in the file whose
# argument is cacheable (the others take floats).
#
# Range 2..1024: ln(1) = 0 contributes nothing to `context_scale` and is
# already short-circuited by the `seq_len > 1` guard, and above 1024 the
# dict would grow without bound for no benefit — the fallback handles it.
_LOG_CACHE = {n: math.log(n) for n in range(2, 1025)}


def _ln(n: int) -> float:
    """ln(n) from the table when possible, `math.log` otherwise."""
    cached = _LOG_CACHE.get(n)
    return cached if cached is not None else math.log(n)

# RMS normalization delta (Mathematician's norm-protection constant)
_RMS_DELTA = 1e-8


def compute_cosine_epsilon(
    query: torch.Tensor,
    keys: torch.Tensor,
) -> torch.Tensor:
    """
    Compute cosine distance ε between query and key vectors.

    Mathematician's Correction (Round 2): In QKV-space, ε is NOT an
    abstract error — it is the cosine distance:

        ε_ij = 0.5 * (1 - (q_i · k_j) / (|q_i| * |k_j|))

    This maps perfectly aligned vectors to ε=0 and orthogonal vectors
    to ε=0.5, preserving the natural Grover epsilon range [0, 0.5].

    Args:
        query: (..., d_model) tensor.
        keys:  (..., seq_len, d_model) tensor.

    Returns:
        Cosine distance tensor in [0, 1], shape (..., seq_len).
    """
    # Normalize to unit vectors
    q_norm = query / (query.norm(dim=-1, keepdim=True).clamp(min=1e-12))
    k_norm = keys / (keys.norm(dim=-1, keepdim=True).clamp(min=1e-12))

    # Broadcast: query (..., 1, d) · keys (..., seq, d)
    if q_norm.dim() < k_norm.dim():
        q_norm = q_norm.unsqueeze(-2)
    cos_sim = (q_norm * k_norm).sum(dim=-1)  # cosine similarity
    return 0.5 * (1.0 - cos_sim)             # cosine distance in [0, 1]


def _compute_theta(n_qubits: int) -> float:
    """
    Compute Grover angle theta for attention dimensionality.

    Uses centralized grover_math for N <= 1023, falls back to
    log-scale approximation for larger N.

    Args:
        n_qubits: Context dimensionality parameter.

    Returns:
        theta > 0 (never None — large N uses approximation).
    """
    theta = compute_grover_theta(n_qubits)
    if theta is not None and theta > 0.0:
        return theta
    # Large N (> 1023): log-scale approximation theta ~ 2^(-N/2)
    # In practice, theta is so small that cos^2(2*eps*theta) ~ 1.0 for eps ~ 0
    # and ~ 0 for eps ~ 0.5, creating an extreme delta-function filter.
    log_theta = -n_qubits * math.log(2) / 2.0
    if log_theta < -700:  # Prevent underflow to 0
        return 1e-308
    return math.exp(log_theta)


@torch.jit.script
def _compute_grover_oracle_jit(
    epsilon: torch.Tensor,
    inv_tau: torch.Tensor,
    theta: torch.Tensor,
    phase_offset: Optional[torch.Tensor] = None,
) -> torch.Tensor:
    """
    Highly optimized JIT-compiled Grover oracle (Log-Scalar Driver).
    Computes cos^2(2 * eps * inv_tau * theta) directly in a fused C++ kernel.
    """
    # Quantum Temperature: scale epsilon (multiply, never divide — Rusty's rule)
    eps_tau = epsilon * inv_tau
    # P_success = cos^2(2 * eps_τ * theta)
    raw_phase = 2.0 * eps_tau * theta
    if phase_offset is not None:
        raw_phase = raw_phase + phase_offset
    # Clamping phase to [0, pi/2] prevents cosine oscillation at high inv_tau (strict modes)
    phase = raw_phase.clamp(0.0, 1.5707963267948966)
    return torch.cos(phase).pow(2.0)



class GroverProjectionLayer(nn.Module):
    """
    Denominator-free attention layer using Grover amplitude amplification.

    Replaces Softmax in Transformer attention heads. Each token is scored
    independently — no reduction operation, no synchronization barrier.

    Usage:
        layer = GroverProjectionLayer(n_qubits=64)
        # Score attention: eps = |query - key| per token
        attention_weights = layer(eps_tensor)
        # attention_weights are in [0, 1], no normalization needed
    """

    def __init__(
        self,
        n_qubits: int = 64,
        theta_override: Optional[float] = None,
        learnable_theta: bool = False,
        tau: float = 1.0,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
    ):
        """
        Args:
            n_qubits: Context dimensionality parameter. Higher = sharper filter.
            theta_override: Manual theta value (bypasses computation).
            learnable_theta: If True, theta becomes a learnable parameter.
            tau: Quantum Temperature — controls attention entropy (Rev.3).
                 τ=1.0  exact Grover focus (default, backward compat).
                 τ>1.0  wider aperture: creative/associative mode.
                 τ<1.0  narrower aperture: strict factual/logical mode.
                 Implemented as multiply-by-inv_tau (never divide in hot loop).
            learnable_tau: If True, temperature becomes a learnable parameter.
            learnable_eta: If True, enables dynamic phase correction (Adaptive Tau)
                           based on context length.
        """
        super().__init__()
        if n_qubits < 0:
            # n_qubits is a dimensionality count — a negative value has no
            # physical meaning. Take the magnitude rather than letting the
            # raw ValueError from compute_grover_theta() propagate out of
            # construction.
            n_qubits = abs(n_qubits)
        self.n_qubits = n_qubits
        self.tau = tau

        if theta_override is not None:
            base_theta = theta_override
        else:
            base_theta = _compute_theta(n_qubits)

        if learnable_theta:
            # Log-parameterization ensures theta > 0 always
            self.log_theta = nn.Parameter(
                torch.tensor(math.log(max(base_theta, 1e-300)))
            )
        else:
            self.register_buffer(
                '_theta', torch.tensor(base_theta, dtype=torch.float64)
            )

        # Pre-computed inverse temperature (Rusty: multiply not divide in kernel)
        inv_tau = 1.0 / max(tau, 1e-12)
        
        self._learnable = learnable_theta
        self._learnable_tau = learnable_tau
        self._learnable_eta = learnable_eta

        if learnable_tau:
            self.log_inv_tau = nn.Parameter(
                torch.tensor(math.log(max(inv_tau, 1e-300)))
            )
        else:
            self.register_buffer('_inv_tau', torch.tensor(inv_tau, dtype=torch.float64))

        if learnable_eta:
            # Initialize eta to 0.0 (no scaling initially)
            self.eta = nn.Parameter(torch.tensor(0.0))
        else:
            self.register_buffer('_eta', torch.tensor(0.0))

    @property
    def theta(self) -> torch.Tensor:
        """Current Grover angle theta."""
        if self._learnable:
            return self.log_theta.exp()
        return cast(torch.Tensor, self._theta)

    @property
    def current_inv_tau(self) -> torch.Tensor:
        """Current inverse temperature."""
        if self._learnable_tau:
            return self.log_inv_tau.exp()
        return cast(torch.Tensor, self._inv_tau)

    @property
    def current_eta(self) -> torch.Tensor:
        """Current context-scaling phase coefficient (Adaptive Tau)."""
        if self._learnable_eta:
            return self.eta
        return cast(torch.Tensor, self._eta)

    def set_n_qubits(self, new_n_qubits: int) -> None:
        """
        Update the dimensionality parameter after construction, recomputing
        theta to match.

        2026-08-04: added for plateau-triggered N-Annealing curricula, where
        a controller EXTERNALLY (discretely, not via gradient descent) grows
        a model's attention resolution between epochs. Without this, n_qubits
        was fixed for the module's lifetime -- theta is computed once in
        __init__ and never revisited, so any external "N" a training loop
        tracked separately (e.g. a trainer's own learned N parameter) had no
        way to actually reach this layer's real computation; changing it
        would have been decorative only.

        Only valid for the non-learnable-theta path (the default, and the
        one this curriculum use case targets) -- if learnable_theta=True,
        theta is already a gradient-optimized nn.Parameter and an external
        discrete override would fight the optimizer; raise instead of
        silently doing something confusing.
        """
        if self._learnable:
            raise RuntimeError(
                "set_n_qubits() is not valid when learnable_theta=True -- "
                "theta is a gradient-learned parameter in that mode; use a "
                "non-learnable GroverProjectionLayer for externally-driven "
                "(curriculum) dimensionality control."
            )
        if new_n_qubits < 0:
            new_n_qubits = abs(new_n_qubits)
        self.n_qubits = new_n_qubits
        new_theta = _compute_theta(new_n_qubits)
        self._theta = torch.tensor(
            new_theta, dtype=self._theta.dtype, device=self._theta.device
        )

    def pull_theta_toward(self, target_n_qubits: int, blend: float) -> None:
        """
        Softly interpolate theta toward the value implied by target_n_qubits,
        without jumping there instantly.

        2026-08-04: added after a real, measured CPU experiment (20 epochs,
        plateau-triggered curriculum vs a fixed-N control -- see
        docs/reports/AQUA_TRAINING_JOURNAL.md's "Plateau-Triggered N-Annealing
        Curriculum" section) showed instant set_n_qubits() jumps cause a sharp,
        real one-epoch loss regression every time (+6.2%, +3.4%, ... measured,
        not estimated) -- the rest of the network (FFN, embeddings) is
        co-adapted to the OLD attention landscape and has to re-adapt from
        scratch after each abrupt jump. ABSOLUTE_COLAB/benchmarks/
        nlp_aqua_benchmark.py already solves exactly this for its own
        (different) dynamic-growth mechanism via a soft auxiliary pull toward
        a new log_theta target over 2 epochs -- this mirrors that same,
        already-validated idea for the non-learnable-theta path used here:
        interpolate in LOG-theta space (theta decays exponentially in
        n_qubits, so log-space blending is the natural choice, matching the
        reference script's own choice) rather than blending raw theta or
        jumping straight to the integer n_qubits.

        Args:
            target_n_qubits: the eventual n_qubits value being pulled toward.
            blend: interpolation fraction in [0, 1]. 0 = stay at current
                theta. 1 = fully arrived (equivalent to calling
                set_n_qubits(target_n_qubits) directly). Call once per epoch
                during a caller-managed pull window with increasing blend
                (e.g. 1/pull_epochs, 2/pull_epochs, ..., 1.0).
        """
        if self._learnable:
            raise RuntimeError(
                "pull_theta_toward() is not valid when learnable_theta=True "
                "-- same restriction as set_n_qubits(), see its docstring."
            )
        blend = max(0.0, min(1.0, blend))
        current_theta = float(self._theta)
        target_theta = _compute_theta(target_n_qubits)
        log_blended = (
            (1.0 - blend) * math.log(max(current_theta, 1e-300))
            + blend * math.log(max(target_theta, 1e-300))
        )
        self._theta = torch.tensor(
            math.exp(log_blended), dtype=self._theta.dtype, device=self._theta.device
        )
        if blend >= 1.0:
            self.n_qubits = target_n_qubits

    def forward(
        self,
        epsilon: torch.Tensor,
        seq_len: Optional[int] = None,
        inv_tau_override: Optional[torch.Tensor] = None,
        phase_offset: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """
        Compute Grover attention weights with Quantum Temperature and Adaptive Phase.

        Args:
            epsilon: Error/deviation tensor. Shape: (batch, seq_len) or (batch, heads, seq_len).
                     Values represent |query - key| deviation per token.
                     eps = 0 means perfect match, eps = 0.5 means maximum noise.
            seq_len: Optional context length for Adaptive Tau scaling.
            inv_tau_override: Optional dynamic inv_tau tensor override.
            phase_offset: Optional mixed geometry phase offset tensor.

        Returns:
            Attention weights in [0, 1]. Shape matches input.
        """
        theta = self.theta.to(epsilon.dtype).to(epsilon.device)
        
        if inv_tau_override is not None:
            inv_tau = inv_tau_override
        else:
            base_inv_tau = self.current_inv_tau.to(epsilon.dtype).to(epsilon.device)
            eta = self.current_eta.to(epsilon.dtype).to(epsilon.device)

            # Adaptive Quantum Temperature (Phase Correction)
            if seq_len is not None and seq_len > 1:
                # tau_eff = tau_base / (1 + eta * ln(L))
                # Since we use inv_tau: inv_tau_eff = inv_tau_base * (1 + eta * ln(L))
                # ISS-067: table lookup, not a fresh libm call per forward
                context_scale = 1.0 + eta * _ln(seq_len)
                inv_tau = base_inv_tau * context_scale
            else:
                inv_tau = base_inv_tau

        # Fallback to JIT-compiled log-scalar driver for O(1) performance
        return _compute_grover_oracle_jit(epsilon, inv_tau, theta, phase_offset=phase_offset)

    def compute_attention_weights(
        self,
        query: torch.Tensor,
        keys: torch.Tensor,
        use_cosine_distance: bool = True,
    ) -> torch.Tensor:
        """
        Compute pairwise attention between a query vector and key vectors.

        This replaces Q @ K^T / sqrt(d) in standard attention.
        Instead of a dot-product + softmax, we use cosine distance
        through the Grover projection.

        Mathematician's Correction: ε in QKV-space is the cosine distance:
            ε_ij = 0.5 * (1 - (q_i · k_j) / (|q_i| * |k_j|))

        Args:
            query: Query tensor. Shape: (batch, d_model) or (batch, heads, d_model).
            keys: Key tensor. Shape: (batch, seq_len, d_model) or
                  (batch, heads, seq_len, d_model).
            use_cosine_distance: If True (default), uses cosine distance for ε.
                If False, uses mean absolute deviation (legacy behavior).

        Returns:
            Attention weights. Shape: (batch, seq_len) or (batch, heads, seq_len).
            Each weight in [0, 1], NO softmax normalization applied.
        """
        if use_cosine_distance:
            # Mathematician's cosine distance — geometrically correct for QKV
            epsilon = compute_cosine_epsilon(query, keys)
        else:
            # Legacy: mean absolute deviation
            if keys.dim() == query.dim() + 1:
                query = query.unsqueeze(1)
            epsilon = (query - keys).abs().mean(dim=-1)

        # Clamp to [0, 0.5] — the natural Grover epsilon range
        epsilon = epsilon.clamp(0.0, 0.5)
        # Pass seq_len for Adaptive Tau scaling
        return self.forward(epsilon, seq_len=keys.size(-2))

    def apply_attention(
        self,
        query: torch.Tensor,
        keys: torch.Tensor,
        values: torch.Tensor,
        rms_normalize: bool = True,
        normalization: Optional[str] = None,
        use_cosine_distance: bool = True,
    ) -> torch.Tensor:
        """
        Full attention: compute weights and apply to values.

        Replaces the standard: softmax(Q @ K^T / sqrt(d)) @ V

        Mathematician's Norm Protection:
            Without normalization, if K tokens have ε→0 (perfect match),
            the output tensor norm grows K-fold per layer → NaN overflow.
            We apply Analytical RMS Scaling:

                V_out = (1 / sqrt(Σ P_j² + δ)) * Σ P_j * v_j

            This is an O(seq) SRAM-local reduction (not a softmax
            denominator competition) — it preserves the Grover laser
            focus while preventing tensor norm explosion.

        Args:
            query: (batch, d_model) or (batch, heads, d_model)
            keys: (batch, seq_len, d_model) or (batch, heads, seq_len, d_model)
            values: (batch, seq_len, d_model) or (batch, heads, seq_len, d_model)
            rms_normalize: If True (default), apply RMS norm scaling to
                prevent tensor norm explosion across layers.
            normalization: Optional normalization strategy ("rms", "row", or "none").
                If set, overrides rms_normalize.
            use_cosine_distance: If True (default), use cosine distance for ε.

        Returns:
            Attended values. Shape matches query broadcast with values.
        """
        weights = self.compute_attention_weights(
            query, keys, use_cosine_distance=use_cosine_distance
        )
        # weights: (batch, seq_len) -> (batch, seq_len, 1) for matmul
        if weights.dim() < values.dim():
            weights = weights.unsqueeze(-1)

        norm_strategy = "rms" if rms_normalize else "none"
        if normalization is not None:
            norm_strategy = normalization.lower()

        if norm_strategy == "row":
            seq_dim = -2 if weights.dim() > 2 else -1
            weights = weights / weights.sum(dim=seq_dim, keepdim=True).clamp_min(1e-12)

        attended = weights * values

        if norm_strategy == "rms":
            # Analytical RMS Scaling (Mathematician's norm protection)
            # rms_scale = 1 / sqrt(Σ P_j² + δ), reduced over the sequence axis.
            # `weights` here is already unsqueezed to (..., seq_len, 1) — reduce
            # over dim=-2 directly on that tensor. The previous implementation
            # squeezed first and then summed over a dim computed from the
            # PRE-squeeze rank, which after squeezing pointed at the batch axis
            # instead of the sequence axis — reducing over a size-1 axis is a
            # no-op, so rms_scale silently collapsed to ~1/sqrt(P_j²+δ) per
            # token (no real cross-sequence normalization at all).
            sum_sq = weights.pow(2).sum(dim=-2, keepdim=True)
            rms_scale = torch.rsqrt(sum_sq + _RMS_DELTA)
            attended = attended * rms_scale

        return attended

    def extra_repr(self) -> str:
        theta_val = self.theta.item() if not self._learnable else self.theta.item()
        return (
            f"n_qubits={self.n_qubits}, "
            f"theta={theta_val:.6e}, "
            f"learnable={self._learnable}"
        )


class GroverMultiHeadAttention(nn.Module):
    """
    Multi-head attention using Grover Projection (no Softmax).

    Drop-in replacement for nn.MultiheadAttention with denominator-free
    attention. Each head independently computes Grover attention.

    Usage:
        attn = GroverMultiHeadAttention(d_model=512, n_heads=8, n_qubits=64)
        output = attn(query, keys, values)
    """

    def __init__(
        self,
        d_model: int = 512,
        n_heads: int = 8,
        n_qubits: int = 4,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
        omega_hyp: float = 0.0,
        omega_sph: float = 0.0,
        gamma: float = 0.0,
    ):
        """
        Args:
            d_model: Model dimension.
            n_heads: Number of attention heads.
            n_qubits: Grover dimensionality — controls attention selectivity.
                Lower values → larger θ → sharper discrimination between
                relevant (ε→0) and irrelevant (ε→0.5) tokens.
                Default 4: P(ε=0.5) ≈ 0.937 vs P(ε=0) = 1.0 (meaningful gap).
                Previous default 64 gave P(ε=0.5) ≈ 1.0 (uniform attention).
        """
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

        # Grover projection with learnable theta — network adapts θ during training.
        # Initialized from n_qubits, log-parameterized to ensure θ > 0 always.
        self.grover = GroverProjectionLayer(
            n_qubits=n_qubits, 
            learnable_theta=True,
            learnable_tau=learnable_tau,
            learnable_eta=learnable_eta,
        )

        # Register mixed geometry and adaptive temperature parameters
        self.register_buffer('omega_hyp', torch.tensor(omega_hyp, dtype=torch.float32))
        self.register_buffer('omega_sph', torch.tensor(omega_sph, dtype=torch.float32))
        self.register_buffer('gamma', torch.tensor(gamma, dtype=torch.float32))

    def forward(
        self,
        query: torch.Tensor,
        key: torch.Tensor,
        value: torch.Tensor,
        attn_mask: Optional[torch.Tensor] = None,
        is_causal: bool = False,
        rms_normalize: bool = True,
        normalization: Optional[str] = None,
        return_amplitudes: bool = False,
    ):
        """
        Forward pass: Grover multi-head attention.

        Includes optional RMS normalization (Mathematician's norm protection)
        to prevent tensor norm explosion when many tokens have ε→0.

        Args:
            query: (batch, seq_q, d_model)
            key: (batch, seq_k, d_model)
            value: (batch, seq_k, d_model)
            attn_mask: Optional boolean mask (True for positions to ignore).
            is_causal: If True, applies an autoregressive causal mask.
            rms_normalize: If True, apply RMS scaling to output.
            normalization: Optional normalization strategy ("rms", "row", or "none").
                If set, overrides rms_normalize.
            return_amplitudes: If True, also return per-key Grover amplitudes.

        Returns:
            output: (batch, seq_q, d_model)
            per_key_amp: (seq_k,) — only when return_amplitudes=True.
        """
        batch_size = query.size(0)
        seq_q = query.size(1)
        seq_k = key.size(1)

        # Project Q, K, V
        Q = self.W_q(query).view(batch_size, -1, self.n_heads,
                                 self.d_head).transpose(1, 2)
        K = self.W_k(key).view(batch_size, -1, self.n_heads,
                               self.d_head).transpose(1, 2)
        V = self.W_v(value).view(batch_size, -1, self.n_heads,
                                 self.d_head).transpose(1, 2)
        # Q: (batch, heads, seq_q, d_head), K/V: (batch, heads, seq_k, d_head)

        # Compute Grover attention using COSINE DISTANCE (Mathematician's ε)
        Q_norm = Q / Q.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        K_norm = K / K.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        cos_sim = torch.matmul(Q_norm, K_norm.transpose(-2, -1))
        epsilon = (0.5 * (1.0 - cos_sim)).clamp(0.0, 0.5)

        # Compute Mixed Geometry Phase Offset
        total_phase_offset = 0.0
        has_offset = False
        if self.omega_hyp != 0.0 or self.omega_sph != 0.0:
            q_norm = Q.norm(dim=-1, keepdim=True)
            k_norm = K.norm(dim=-1, keepdim=True)
            
            if self.omega_hyp != 0.0:
                # phase_hyp: (batch, heads, seq_q, seq_k)
                phase_hyp = self.omega_hyp * (q_norm - k_norm.transpose(-2, -1))
                total_phase_offset = total_phase_offset + phase_hyp
                has_offset = True
                
            if self.omega_sph != 0.0:
                # dist_sq: (batch, heads, seq_q, seq_k)
                dist_sq = (Q.unsqueeze(-2) - K.unsqueeze(-3)).pow(2).sum(dim=-1)
                dist = torch.sqrt(dist_sq + 1e-12)
                phase_sph = self.omega_sph * torch.remainder(dist, math.pi)
                total_phase_offset = total_phase_offset + phase_sph
                has_offset = True

        # Adaptive Quantum Temperature
        if self.gamma != 0.0:
            eps_var = epsilon.var(dim=-1, keepdim=True)
            base_inv_tau = self.grover.current_inv_tau.to(epsilon.dtype).to(epsilon.device)
            inv_tau = base_inv_tau * torch.exp(self.gamma * eps_var)
        else:
            inv_tau = None

        # Grover attention weights: (batch, heads, seq_q, seq_k)
        attn_weights = self.grover(
            epsilon, 
            seq_len=seq_k, 
            inv_tau_override=inv_tau, 
            phase_offset=total_phase_offset if has_offset else None
        )

        # Apply Causal / Explicit Masks (Zero-projection instead of Softmax -inf)
        if is_causal:
            causal_mask = torch.triu(torch.ones(seq_q, seq_k, device=query.device, dtype=torch.bool), diagonal=1)
            attn_weights = attn_weights.masked_fill(causal_mask.unsqueeze(0).unsqueeze(0), 0.0)
        if attn_mask is not None:
            # attn_mask expected to be broadcastable to (batch, heads, seq_q, seq_k)
            attn_weights = attn_weights.masked_fill(attn_mask, 0.0)

        # Determine normalization strategy
        norm_strategy = "rms" if rms_normalize else "none"
        if normalization is not None:
            norm_strategy = normalization.lower()

        if norm_strategy == "row":
            attn_weights = attn_weights / attn_weights.sum(dim=-1, keepdim=True).clamp_min(1e-12)

        # Apply attention to values
        attended = torch.matmul(attn_weights, V)

        if norm_strategy == "rms":
            # Analytical RMS Scaling: prevent norm explosion across layers
            # rms_scale = 1/sqrt(Σ P_j² + δ) per (batch, head, query_pos)
            sum_sq = attn_weights.pow(2).sum(dim=-1, keepdim=True)
            rms_scale = torch.rsqrt(sum_sq + _RMS_DELTA)
            attended = attended * rms_scale

        # Reshape and project output
        attended = attended.transpose(1, 2).contiguous().view(
            batch_size, -1, self.d_model)
        output = self.W_o(attended)

        if return_amplitudes:
            # Average attention received by each key position across
            # batch, heads, and query positions → (seq_k,).
            # Detached: amplitude scoring must not affect training gradients.
            per_key_amp = attn_weights.detach().mean(dim=(0, 1, 2))
            return output, per_key_amp
        return output



class AQUAHologram(nn.Module):
    """
    AQUA-Hologram: KV-Cache elimination via Holographic Superposition (AQUA v2.1).
    Compresses sequence history into a fixed-size d_model x d_model state tensor.
    """
    def __init__(self, d_model: int = 512, n_qubits: int = 4, gamma: float = 0.99):
        super().__init__()
        self.d_model = d_model
        self.gamma = gamma

        # Topological parameters
        self.omega_hyp = nn.Parameter(torch.tensor(0.1))
        self.omega_sph = nn.Parameter(torch.tensor(0.1))

        # Compute Grover angle theta
        self.theta_N = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))

    def _aqua_phase_map(self, x: torch.Tensor, tau: float = 0.5) -> torch.Tensor:
        """
        Apply mixed geometry Phase Mapping to inputs.
        """
        x_norm = torch.norm(x, p=2, dim=-1, keepdim=True)
        phase_hyp = self.omega_hyp * x_norm
        phase_sph = self.omega_sph * torch.remainder(x_norm + 1e-12, math.pi)
        return torch.cos(x * tau * self.theta_N + phase_hyp + phase_sph)

    def forward(
        self,
        q: torch.Tensor,
        k: torch.Tensor,
        v: torch.Tensor,
        H_prev: Optional[torch.Tensor] = None,
        tau: float = 0.5,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Args:
            q, k, v: Tensors of shape [batch, seq_len, d_model]
            H_prev: Optional previous state hologram of shape [batch, d_model, d_model]
            tau: Quantum temperature

        Returns:
            out: output tensor [batch, seq_len, d_model]
            H_new: updated state hologram [batch, d_model, d_model]
        """
        batch_size = q.size(0)
        if H_prev is None:
            H_prev = torch.zeros(batch_size, self.d_model, self.d_model, device=q.device, dtype=q.dtype)
        elif H_prev.size(0) > batch_size:
            # Batch shrank (e.g. last partial batch of an epoch) — slice down.
            H_prev = H_prev[:batch_size]
        elif H_prev.size(0) < batch_size:
            # Batch grew — pad the missing rows with a fresh (zero) hologram
            # state rather than leaving H_prev under-sized, which previously
            # crashed `self.gamma * H_prev + update` with a shape mismatch.
            pad = torch.zeros(
                batch_size - H_prev.size(0), self.d_model, self.d_model,
                device=H_prev.device, dtype=H_prev.dtype,
            )
            H_prev = torch.cat([H_prev, pad], dim=0)

        psi_q = self._aqua_phase_map(q, tau)
        psi_k = self._aqua_phase_map(k, tau)

        # Holographic Write: accumulate outer products into state matrix
        # psi_k: [batch, seq_len, d_model] -> transpose: [batch, d_model, seq_len]
        # v: [batch, seq_len, d_model]
        # update: [batch, d_model, d_model]
        update = torch.matmul(psi_k.transpose(-2, -1), v)
        H_new = self.gamma * H_prev + update

        # Holographic Read: query state matrix
        # psi_q: [batch, seq_len, d_model]
        # H_new: [batch, d_model, d_model]
        # out: [batch, seq_len, d_model]
        out = torch.matmul(psi_q, H_new)

        return out, H_new

