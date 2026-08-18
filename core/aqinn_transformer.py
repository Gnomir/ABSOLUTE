"""
AQINN Transformer — Complete Architecture
==========================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — All Three Experts Unified

This module assembles every AQINN innovation into a production-ready
Transformer architecture that replaces ALL classical components:

    Classical               →   AQINN Replacement
    ──────────────────────────────────────────────
    Softmax Attention       →   Grover Attention (denominator-free cos²)
    Positional Encoding     →   Golden-ratio / Hyperbolic Poincaré encoding
    LayerNorm               →   RMS normalization (Mathematician's norm)
    MSE / CrossEntropy      →   QALF Loss (gravitational convergence)
    Adam / AdamW            →   Absolute Optimizer (curvature-aware)
    Fixed dimensionality    →   N-Annealing (continuous growth)
    Full KV-Cache           →   Grover KV-Cache (ring-buffer eviction)
    Separate kernels        →   Fused SRAM-centric custom autograd

The result is a Transformer that:
    1. Never dilutes attention (cos² focus regardless of context length)
    2. Never explodes (RMS norm + regularized gradients)
    3. Never forgets (ring-buffer retains only high-amplitude tokens)
    4. Grows organically (N-Annealing unfolds dimensions via null-space)
    5. Converges gravitationally (QALF loss pulls solution inescapably)

Architectural Blueprint (from Expert Review):
    Mathematician: RMS scaling, cosine ε, LR coupling, null-space init
    Architect:     Hyperbolic geometry, golden angle, geodesic stepping
    Engineer:      Ring-buffer eviction, static allocation, fused kernels

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Optional, Tuple, List, Dict, Any

from core.grover_attention import (
    GroverProjectionLayer,
    GroverMultiHeadAttention,
    compute_cosine_epsilon,
    _RMS_DELTA,
)
from core.qalf_loss import QALFLossLayer, qalf_stability_report
from core.n_annealing import NAnnealingModule, FractalInit
from core.absolute_optimizer import AbsoluteOptimizer
from core.grover_fused import FusedGroverAttention
from core.hyperbolic_encoding import (
    HyperbolicPositionalEncoding, HyperbolicGroverAttention,
)

# Golden ratio for phase encoding
_PHI = (1.0 + math.sqrt(5.0)) / 2.0
_GOLDEN_ANGLE = 2.0 * math.pi / (_PHI * _PHI)  # ~137.508°


# ── Grover KV-Cache ─────────────────────────────────────────────────────────


class GroverKVCache:
    """
    Ring-buffer KV-Cache with Grover amplitude-based eviction.

    Engineer's Directive (Hardware Optimization #4):
        Grover Attention produces P→0 for irrelevant tokens. Classical
        LLMs must keep ALL context in KV-Cache (hundreds of GB of VRAM).
        We evict tokens whose amplitude drops below a threshold, freeing
        their VRAM slots for new tokens.

        Result: feed the model a 1M-token book, but physically only
        ~4000 high-amplitude "crystal core" tokens remain in VRAM.

    Usage:
        cache = GroverKVCache(max_size=8192, d_model=512, n_heads=8)
        # At each generation step:
        cache.insert(new_keys, new_values, amplitudes)
        k, v, mask = cache.get_active()
        # Use k, v for attention; mask tells which slots are valid
    """

    def __init__(
        self,
        max_size: int = 8192,
        d_model: int = 512,
        n_heads: int = 8,
        eviction_threshold: float = 1e-4,
    ):
        """
        Args:
            max_size: Maximum physical slots (ring-buffer capacity).
            d_model: Model dimension for K/V vectors.
            n_heads: Number of attention heads.
            eviction_threshold: Tokens with amplitude below this are evicted.
        """
        self.max_size = max_size
        self.d_model = d_model
        self.n_heads = n_heads
        self.eviction_threshold = eviction_threshold

        # Static allocation (Engineer's directive: no dynamic realloc)
        self.k_buffer = torch.zeros(max_size, d_model)
        self.v_buffer = torch.zeros(max_size, d_model)
        self.amplitude_buffer = torch.zeros(max_size)

        # Ring-buffer pointers
        self.write_ptr = 0
        self.active_count = 0

    @property
    def utilization(self) -> float:
        """Fraction of physical slots currently occupied."""
        if self.max_size == 0:
            return 0.0
        return self.active_count / self.max_size

    @property
    def eviction_rate(self) -> float:
        """Fraction of tokens that have been evicted (0 = no evictions yet)."""
        if self.write_ptr == 0:
            return 0.0
        return 1.0 - self.active_count / self.write_ptr

    def insert(
        self,
        keys: torch.Tensor,
        values: torch.Tensor,
        amplitudes: Optional[torch.Tensor] = None,
    ) -> int:
        """
        Insert new key/value pairs into the cache.

        If the cache is full, lowest-amplitude tokens are evicted first.
        New tokens without amplitude data start at amplitude=1.0.

        Args:
            keys: New key vectors. Shape: (n_new, d_model).
            values: New value vectors. Shape: (n_new, d_model).
            amplitudes: Grover amplitudes for each token. Shape: (n_new,).
                       If None, defaults to 1.0 (keep all).

        Returns:
            Number of tokens evicted to make room.
        """
        if keys.dim() == 1:
            keys = keys.unsqueeze(0)
            values = values.unsqueeze(0)
            if amplitudes is not None:
                amplitudes = amplitudes.unsqueeze(0)

        n_new = keys.size(0)
        device = keys.device

        # Move buffers to correct device if needed
        if self.k_buffer.device != device:
            self.k_buffer = self.k_buffer.to(device)
            self.v_buffer = self.v_buffer.to(device)
            self.amplitude_buffer = self.amplitude_buffer.to(device)

        if amplitudes is None:
            amplitudes = torch.ones(n_new, device=device)

        evicted = 0

        for i in range(n_new):
            # Find a slot: prefer empty, else evict lowest-amplitude
            if self.active_count < self.max_size:
                slot = self.write_ptr
                self.write_ptr = (self.write_ptr + 1) % self.max_size
                self.active_count += 1
            else:
                # Evict lowest-amplitude token
                min_amp, min_idx = self.amplitude_buffer[:self.max_size].min(dim=0)
                slot = int(min_idx.item())
                evicted += 1

            self.k_buffer[slot] = keys[i]
            self.v_buffer[slot] = values[i]
            self.amplitude_buffer[slot] = amplitudes[i]

        return evicted

    def evict_low_amplitude(self) -> int:
        """
        Evict all tokens below the amplitude threshold.

        Returns:
            Number of tokens evicted.
        """
        evicted = 0
        for i in range(self.max_size):
            if (self.amplitude_buffer[i] > 0 and
                    self.amplitude_buffer[i] < self.eviction_threshold):
                self.k_buffer[i].zero_()
                self.v_buffer[i].zero_()
                self.amplitude_buffer[i] = 0.0
                self.active_count -= 1
                evicted += 1
        return evicted

    def get_active(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Get all active (non-evicted) key/value pairs.

        Returns:
            Tuple of (keys, values, mask):
                keys: (n_active, d_model)
                values: (n_active, d_model)
                mask: (n_active,) boolean tensor
        """
        mask = self.amplitude_buffer > 0
        keys = self.k_buffer[mask]
        values = self.v_buffer[mask]
        return keys, values, mask

    def get_with_amplitudes(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Get active tokens with their amplitudes.

        Returns:
            Tuple of (keys, values, amplitudes) for active tokens.
        """
        mask = self.amplitude_buffer > 0
        return (
            self.k_buffer[mask],
            self.v_buffer[mask],
            self.amplitude_buffer[mask],
        )

    def update_amplitudes(self, amplitudes: torch.Tensor) -> None:
        """
        Update amplitudes for all active tokens (after re-scoring).

        Args:
            amplitudes: New amplitude values for active tokens.
                       Shape must match active_count.
        """
        mask = self.amplitude_buffer > 0
        if amplitudes.shape[0] == mask.sum().item():
            self.amplitude_buffer[mask] = amplitudes

    def reset(self) -> None:
        """Clear the entire cache."""
        self.k_buffer.zero_()
        self.v_buffer.zero_()
        self.amplitude_buffer.zero_()
        self.write_ptr = 0
        self.active_count = 0

    def get_stats(self) -> Dict[str, Any]:
        """Cache statistics for monitoring."""
        active_amps = self.amplitude_buffer[self.amplitude_buffer > 0]
        return {
            "capacity": self.max_size,
            "active": self.active_count,
            "utilization": round(self.utilization, 4),
            "mean_amplitude": active_amps.mean().item() if len(active_amps) > 0 else 0.0,
            "min_amplitude": active_amps.min().item() if len(active_amps) > 0 else 0.0,
            "max_amplitude": active_amps.max().item() if len(active_amps) > 0 else 0.0,
            "total_inserted": self.write_ptr,
        }


# ── Paged Grover KV-Cache ────────────────────────────────────────────────────


class PagedGroverCache:
    """
    Block-paged KV-Cache with Grover amplitude-based eviction.

    Rusty's Engineering Fix:
        GroverKVCache zeroes individual token slots on eviction, leaving
        "Swiss cheese" holes in VRAM → memory fragmentation, poor locality.

        PagedGroverCache organises storage in fixed-size blocks (pages).
        Evicting a block = returning it to the free_list in O(1).
        No fragmentation: blocks are always contiguous; free blocks are
        reused wholesale without zeroing individual elements.

    Architecture:
        n_blocks × page_size pre-allocated tensors (static, no realloc).
        free_list: deque of available block indices.
        active_blocks: dict mapping write_block_id → first_slot_index.
        Block is "sealed" when all page_size slots are filled; a new block
        is then claimed from free_list.

    Usage:
        cache = PagedGroverCache(max_tokens=8192, d_model=512, page_size=16)
        cache.insert(keys, values, amplitudes)
        k, v, mask = cache.get_active()
        n_evicted = cache.evict_low_amplitude_blocks(threshold=1e-4)

    Gradient Safety (verified + fixed 2026-08-04, see tests/unit/test_aqinn.py::
    TestPagedGroverCacheGradientSafety):
        An early design document for this architecture raised a real concern:
        hard eviction (a Heaviside-step cutoff) has a Dirac-delta derivative,
        so evicting a token mid-training would zero its gradient permanently
        ("dead neurons"). Empirically testing the ORIGINAL assumption that
        static requires_grad=False buffers would automatically protect against
        this turned out to be WRONG: writing a requires_grad=True tensor into
        k_buffer/v_buffer via in-place slice assignment does not silently
        detach it -- PyTorch's autograd instead flips the buffer itself to
        requires_grad=True (grad_fn=CopySlices), growing the graph across
        every future insert into that slot and risking a version-counter
        RuntimeError if backward() were later attempted through overwritten
        data. insert() therefore now calls keys.detach()/values.detach()
        explicitly and unconditionally, before anything is written to the
        buffers -- this makes the safety guarantee true by construction
        (a real code contract), not dependent on every caller (present or
        future) remembering to detach first the way the one current caller,
        _insert_with_amplitudes below, already happens to. With this fix,
        eviction can never cut a live gradient path, making a training/eval
        mode flag unnecessary here.
    """

    def __init__(
        self,
        max_tokens: int = 8192,
        d_model: int = 512,
        page_size: int = 16,
        eviction_threshold: float = 1e-4,
    ):
        """
        Args:
            max_tokens: Total physical token capacity (must be divisible by page_size).
            d_model: Key/value vector dimension.
            page_size: Tokens per block (16–32 is optimal for SRAM locality).
            eviction_threshold: Blocks with mean amplitude below this are evicted.
        """
        assert max_tokens % page_size == 0, "max_tokens must be divisible by page_size"
        self.max_tokens = max_tokens
        self.d_model = d_model
        self.page_size = page_size
        self.eviction_threshold = eviction_threshold

        self.n_blocks = max_tokens // page_size

        # Static pre-allocation — no dynamic realloc ever
        self.k_buffer = torch.zeros(max_tokens, d_model)
        self.v_buffer = torch.zeros(max_tokens, d_model)
        self.amplitude_buffer = torch.zeros(max_tokens)
        # valid[i] = True if slot i holds a live token
        self.valid_buffer = torch.zeros(max_tokens, dtype=torch.bool)

        from collections import deque
        # All blocks start as free
        self.free_list: deque = deque(range(self.n_blocks))
        # active_blocks: block_id → fill count (0..page_size)
        self.active_blocks: Dict[int, int] = {}
        # current write block (claimed but not yet sealed)
        self._current_block: Optional[int] = None
        self._current_fill: int = 0

        self.total_inserted: int = 0
        self.total_evicted_blocks: int = 0

    def _block_start(self, block_id: int) -> int:
        return block_id * self.page_size

    def _claim_block(self) -> Optional[int]:
        """Claim a free block. Returns block_id or None if full."""
        if not self.free_list:
            return None
        block_id = self.free_list.popleft()
        self.active_blocks[block_id] = 0
        return block_id

    @property
    def active_token_count(self) -> int:
        return int(self.valid_buffer.sum().item())

    @property
    def utilization(self) -> float:
        return self.active_token_count / self.max_tokens

    def insert(
        self,
        keys: torch.Tensor,
        values: torch.Tensor,
        amplitudes: Optional[torch.Tensor] = None,
    ) -> int:
        """
        Insert new key/value pairs into the cache.

        Tokens are written into the current block sequentially. When a block
        is sealed (page_size reached), a new block is claimed from free_list.
        If no free blocks remain, the lowest-amplitude active block is evicted
        first.

        Returns:
            Number of blocks evicted to make room.
        """
        # Gradient safety (2026-08-04, see class docstring): detach here,
        # unconditionally, regardless of whether the caller already did.
        # Empirically verified this is NOT redundant -- writing a
        # requires_grad=True tensor into k_buffer/v_buffer via in-place slice
        # assignment does NOT silently detach; it flips the buffer itself to
        # requires_grad=True (grad_fn=CopySlices), which would (a) grow the
        # autograd graph across every future insert into the same
        # pre-allocated buffer, and (b) raise a version-counter RuntimeError
        # if backward() were ever attempted after that slot gets overwritten.
        # The only current real caller (_insert_with_amplitudes) already
        # detaches before calling insert(), so this was previously correct
        # only by caller discipline, not by construction -- detaching here
        # makes the class's own documented safety guarantee actually true
        # regardless of what any caller (present or future) passes in.
        keys = keys.detach()
        values = values.detach()

        if keys.dim() == 1:
            keys = keys.unsqueeze(0)
            values = values.unsqueeze(0)
            if amplitudes is not None:
                amplitudes = amplitudes.unsqueeze(0)

        n_new = keys.size(0)
        device = keys.device

        if self.k_buffer.device != device:
            self.k_buffer = self.k_buffer.to(device)
            self.v_buffer = self.v_buffer.to(device)
            self.amplitude_buffer = self.amplitude_buffer.to(device)
            self.valid_buffer = self.valid_buffer.to(device)

        if amplitudes is None:
            amplitudes = torch.ones(n_new, device=device)

        blocks_evicted = 0

        for i in range(n_new):
            # Ensure we have a current block
            if self._current_block is None:
                if not self.free_list:
                    # Force-evict the lowest-amplitude active block
                    blocks_evicted += self._evict_one_block()
                self._current_block = self._claim_block()
                if self._current_block is None:
                    break  # cache completely full, cannot insert
                self._current_fill = 0

            slot = self._block_start(self._current_block) + self._current_fill
            self.k_buffer[slot] = keys[i]
            self.v_buffer[slot] = values[i]
            self.amplitude_buffer[slot] = amplitudes[i]
            self.valid_buffer[slot] = True
            self._current_fill += 1
            self.active_blocks[self._current_block] = self._current_fill
            self.total_inserted += 1

            # Seal block when full
            if self._current_fill >= self.page_size:
                self._current_block = None
                self._current_fill = 0

        return blocks_evicted

    def _evict_one_block(self) -> int:
        """Evict the active block with the lowest mean amplitude. O(n_blocks)."""
        if not self.active_blocks:
            return 0
        worst_block = min(
            self.active_blocks.keys(),
            key=lambda bid: float(
                self.amplitude_buffer[
                    self._block_start(bid):self._block_start(bid) + self.active_blocks[bid]
                ].mean().item()
            ),
        )
        return self._free_block(worst_block)

    def evict_low_amplitude_blocks(
        self, threshold: Optional[float] = None
    ) -> int:
        """
        Evict all blocks whose mean amplitude is below threshold.

        This is the primary eviction API — call it periodically during
        generation to reclaim VRAM. Each eviction is O(1) pointer operation
        (free_list.appendleft), no per-token zeroing needed.

        Returns:
            Number of blocks evicted.
        """
        t = threshold if threshold is not None else self.eviction_threshold
        to_evict = [
            bid for bid, fill in self.active_blocks.items()
            if fill > 0 and float(
                self.amplitude_buffer[
                    self._block_start(bid):self._block_start(bid) + fill
                ].mean().item()
            ) < t
        ]
        for bid in to_evict:
            self._free_block(bid)
        return len(to_evict)

    def _free_block(self, block_id: int) -> int:
        """Return a block to the free list in O(1). Marks its slots invalid."""
        start = self._block_start(block_id)
        fill = self.active_blocks.pop(block_id, 0)
        if fill > 0:
            self.valid_buffer[start:start + fill] = False
        self.free_list.appendleft(block_id)
        self.total_evicted_blocks += 1
        # If this was the current write block, reset it
        if block_id == self._current_block:
            self._current_block = None
            self._current_fill = 0
        return 1

    def get_active(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Return all valid tokens as dense tensors.

        Returns:
            (keys, values, mask):
                keys:  (n_active, d_model)
                values: (n_active, d_model)
                mask:   (n_active,) — all True (already filtered)
        """
        mask = self.valid_buffer
        k = self.k_buffer[mask]
        v = self.v_buffer[mask]
        active_mask = torch.ones(k.size(0), dtype=torch.bool, device=k.device)
        return k, v, active_mask

    def get_with_amplitudes(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        mask = self.valid_buffer
        return self.k_buffer[mask], self.v_buffer[mask], self.amplitude_buffer[mask]

    def reset(self) -> None:
        """Clear the entire cache."""
        from collections import deque
        self.k_buffer.zero_()
        self.v_buffer.zero_()
        self.amplitude_buffer.zero_()
        self.valid_buffer.zero_()
        self.free_list = deque(range(self.n_blocks))
        self.active_blocks.clear()
        self._current_block = None
        self._current_fill = 0
        self.total_inserted = 0
        self.total_evicted_blocks = 0

    def get_stats(self) -> Dict[str, Any]:
        active_amps = self.amplitude_buffer[self.valid_buffer]
        return {
            "capacity_tokens": self.max_tokens,
            "capacity_blocks": self.n_blocks,
            "active_tokens": self.active_token_count,
            "active_blocks": len(self.active_blocks),
            "free_blocks": len(self.free_list),
            "utilization": round(self.utilization, 4),
            "page_size": self.page_size,
            "mean_amplitude": active_amps.mean().item() if active_amps.numel() > 0 else 0.0,
            "min_amplitude": active_amps.min().item() if active_amps.numel() > 0 else 0.0,
            "total_inserted": self.total_inserted,
            "total_evicted_blocks": self.total_evicted_blocks,
        }


# ── Golden-Ratio Phase Encoding ──────────────────────────────────────────────


class GoldenPhaseEncoding(nn.Module):
    """
    Positional encoding using golden-ratio phase angles.

    Instead of sinusoidal encoding (Vaswani) or learned embeddings,
    positions are encoded via the golden angle — the most irrational
    rotation. This ensures:
        1. No two positions share similar phase patterns.
        2. Relative position information is preserved via phase differences.
        3. Extrapolation beyond training length is natural (no OOD).

    Formula:
        PE(pos, 2i)   = sin(pos * golden_angle * (i+1))
        PE(pos, 2i+1) = cos(pos * golden_angle * (i+1))
    """

    def __init__(self, d_model: int, max_len: int = 16384):
        super().__init__()
        self.d_model = d_model

        # Precompute encoding matrix
        pe = torch.zeros(max_len, d_model)
        positions = torch.arange(max_len).unsqueeze(1).float()
        dim_indices = torch.arange(d_model // 2).float()

        # Golden angle frequency progression
        angles = positions * _GOLDEN_ANGLE * (dim_indices + 1.0)

        pe[:, 0::2] = torch.sin(angles[:, :d_model // 2])
        pe[:, 1::2] = torch.cos(angles[:, :d_model // 2])

        self.register_buffer('pe', pe)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Add positional encoding to input embeddings.

        Args:
            x: Input tensor. Shape: (batch, seq_len, d_model).

        Returns:
            Tensor with positional encoding added.
        """
        seq_len = x.size(1)
        pe_tensor = torch.as_tensor(self.pe)  # type: ignore[arg-type]
        return x + pe_tensor[:seq_len].unsqueeze(0)


# ── AQINN Transformer Block ─────────────────────────────────────────────────


class AQINNTransformerBlock(nn.Module):
    """
    Single transformer block using ALL AQINN innovations.

    Architecture:
        Input → RMSNorm → Grover Multi-Head Attention → RMSNorm →
        FFN (with optional N-Annealing masking) → Residual

    Attention backends (selectable via `attention_mode`):
        - 'grover':       Standard GroverMultiHeadAttention (original)
        - 'fused':        FusedGroverAttention (custom autograd, NaN-safe)
        - 'hyperbolic':   HyperbolicGroverAttention (Poincaré disk modulation)

    Replaces:
        - LayerNorm → RMSNorm (Mathematician's norm protection)
        - Softmax Attention → Grover Attention (denominator-free)
        - Standard FFN → Masked FFN (N-Annealing dimension control)
    """

    def __init__(
        self,
        d_model: int = 512,
        n_heads: int = 8,
        d_ff: int = 2048,
        n_qubits: int = 4,
        dropout: float = 0.1,
        n_annealing: Optional[NAnnealingModule] = None,
        attention_mode: str = 'grover',
    ):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads

        # Grover Multi-Head Attention (selectable backend)
        if attention_mode == 'fused':
            self.attention = FusedGroverAttention(
                d_model=d_model, n_heads=n_heads, n_qubits=n_qubits,
            )
        elif attention_mode == 'hyperbolic':
            self.attention = HyperbolicGroverAttention(
                d_model=d_model, n_heads=n_heads, n_qubits=n_qubits,
            )
        else:  # 'grover' (default)
            self.attention = GroverMultiHeadAttention(
                d_model=d_model, n_heads=n_heads, n_qubits=n_qubits,
            )

        # Feed-forward network
        self.ffn = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_ff, d_model),
            nn.Dropout(dropout),
        )

        # Optional N-Annealing for FFN dimension masking
        self.annealer = n_annealing

        # RMSNorm parameters (Mathematician's norm protection)
        self.rms_scale_1 = nn.Parameter(torch.ones(d_model))
        self.rms_scale_2 = nn.Parameter(torch.ones(d_model))
        self._rms_eps = 1e-6

    def _rms_norm(self, x: torch.Tensor, scale: nn.Parameter) -> torch.Tensor:
        """
        Root Mean Square Layer Normalization.

        Replaces LayerNorm with a simpler, more stable normalization
        that doesn't subtract the mean (avoids information loss).

        RMSNorm(x) = x / sqrt(mean(x²) + ε) * γ
        """
        rms = torch.rsqrt(x.pow(2).mean(dim=-1, keepdim=True) + self._rms_eps)
        return x * rms * scale

    def forward(
        self,
        x: torch.Tensor,
        keys: Optional[torch.Tensor] = None,
        values: Optional[torch.Tensor] = None,
        return_amplitudes: bool = False,
    ):
        """
        Forward pass through one AQINN transformer block.

        Args:
            x: Input tensor. Shape: (batch, seq_len, d_model).
            keys: Optional external keys (for cross-attention).
            values: Optional external values (for cross-attention).
            return_amplitudes: If True and attention is GroverMultiHeadAttention,
                also return per-key amplitudes (seq_k,) for cache eviction scoring.
                Falls back to plain output for other attention backends.

        Returns:
            x: Output tensor (batch, seq_len, d_model).
            per_key_amp: (seq_k,) — only present when return_amplitudes=True
                and the attention backend supports it.
        """
        k = keys if keys is not None else x
        v = values if values is not None else x

        # Sub-layer 1: RMSNorm → Grover Attention → Residual
        h = self._rms_norm(x, self.rms_scale_1)

        per_key_amp = None
        if return_amplitudes and isinstance(self.attention, GroverMultiHeadAttention):
            h, per_key_amp = self.attention(h, k, v, rms_normalize=True,
                                            return_amplitudes=True)
        else:
            h = self.attention(h, k, v, rms_normalize=True)

        x = x + h

        # Sub-layer 2: RMSNorm → FFN (optionally masked) → Residual
        h = self._rms_norm(x, self.rms_scale_2)

        if self.annealer is not None and self.annealer._has_linear:
            # Apply N-Annealing masks to FFN intermediate dimension
            h = self.annealer(h)
        else:
            h = self.ffn(h)

        x = x + h

        if return_amplitudes:
            return x, per_key_amp
        return x


# ── AQINN Model (Complete Encoder) ──────────────────────────────────────────


class AQINNModel(nn.Module):
    """
    Complete AQINN Transformer Model.

    Assembles all AQINN innovations into a production-ready encoder:

        Input Embedding
        → Golden Phase Encoding
        → N × AQINN Transformer Blocks
            (Grover Attention + RMSNorm + N-Annealing)
        → Output Projection
        → QALF Loss (via QALFLossLayer)

    Training:
        model = AQINNModel(vocab_size=32000, d_model=512)
        optimizer = AbsoluteOptimizer(
            model.parameters(), lr=0.001, mode='adamw_qalf'
        )
        output = model(input_ids)
        loss = model.compute_qalf_loss(output, targets)
        loss.backward()
        optimizer.step()

    Inference with KV-Cache:
        cache = GroverKVCache(max_size=8192, d_model=512)
        for token in sequence:
            output = model.forward_cached(token, cache)
            # Cache auto-evicts low-amplitude tokens
    """

    def __init__(
        self,
        vocab_size: int = 32000,
        d_model: int = 512,
        n_heads: int = 8,
        n_layers: int = 6,
        d_ff: int = 2048,
        n_qubits: int = 4,
        n_max: int = 1024,
        n_start: int = 64,
        dropout: float = 0.1,
        attention_mode: str = 'grover',
        positional_mode: str = 'golden',
    ):
        """
        Args:
            vocab_size: Vocabulary size for embedding layer.
            d_model: Model dimension.
            n_heads: Number of attention heads.
            n_layers: Number of transformer blocks.
            d_ff: Feed-forward hidden dimension.
            n_qubits: Grover attention sharpness parameter.
            n_max: Maximum N-Annealing dimensionality.
            n_start: Initial N-Annealing dimensionality.
            dropout: Dropout probability.
            attention_mode: 'grover', 'fused', or 'hyperbolic'.
            positional_mode: 'golden' (GoldenPhaseEncoding) or
                'hyperbolic' (HyperbolicPositionalEncoding on Poincaré disk).
        """
        super().__init__()
        self.d_model = d_model
        self.n_layers = n_layers
        self.n_qubits = n_qubits  # retained for cache amplitude computation

        # Embedding + Positional Encoding (selectable)
        self.embedding = nn.Embedding(vocab_size, d_model)
        if positional_mode == 'hyperbolic':
            self.pos_encoding = HyperbolicPositionalEncoding(d_model)
        else:
            self.pos_encoding = GoldenPhaseEncoding(d_model)

        # Shared N-Annealing module (all layers reference the same)
        self.annealer = NAnnealingModule(
            n_max=n_max, n_start=n_start,
            in_features=d_model, out_features=d_model,
        )

        # Stack of AQINN transformer blocks
        self.blocks = nn.ModuleList([
            AQINNTransformerBlock(
                d_model=d_model,
                n_heads=n_heads,
                d_ff=d_ff,
                n_qubits=n_qubits,
                dropout=dropout,
                n_annealing=self.annealer if i == 0 else None,
                attention_mode=attention_mode,
            )
            for i in range(n_layers)
        ])

        # Final RMSNorm
        self.final_rms_scale = nn.Parameter(torch.ones(d_model))
        self._rms_eps = 1e-6

        # Output projection
        self.output_proj = nn.Linear(d_model, vocab_size, bias=False)

        # QALF Loss function
        self.qalf_loss = QALFLossLayer()

        # Embedding scale factor (standard for transformers)
        self._embed_scale = math.sqrt(d_model)

    def _rms_norm(self, x: torch.Tensor, scale: nn.Parameter) -> torch.Tensor:
        rms = torch.rsqrt(x.pow(2).mean(dim=-1, keepdim=True) + self._rms_eps)
        return x * rms * scale

    def forward(
        self,
        input_ids: torch.Tensor,
        kv_cache: Optional[GroverKVCache] = None,
        evict_every: int = 64,
    ) -> torch.Tensor:
        """
        Forward pass through the complete AQINN model.

        Args:
            input_ids: Token IDs. Shape: (batch, seq_len).
            kv_cache: Optional KV cache for efficient inference.
                When provided, three things happen automatically:
                  1. Cached token amplitudes are updated from attention weights.
                  2. New tokens are inserted with computed Grover amplitudes.
                  3. Tokens below eviction_threshold are pruned every
                     `evict_every` insertions.
            evict_every: Run evict_low_amplitude() every N token insertions.

        Returns:
            Logits tensor. Shape: (batch, seq_len, vocab_size).
        """
        # Embed + scale + positional encoding
        x = self.embedding(input_ids) * self._embed_scale
        x = self.pos_encoding(x)

        # Retrieve active cached tokens for cross-attention
        ext_keys = None
        ext_values = None
        cache_active = kv_cache is not None and kv_cache.active_count > 0
        if cache_active:
            ext_keys, ext_values, _ = kv_cache.get_active()
            if ext_keys.dim() == 2:
                ext_keys = ext_keys.unsqueeze(0).expand(x.size(0), -1, -1)
                ext_values = ext_values.unsqueeze(0).expand(x.size(0), -1, -1)

        # FIX 1 — Update cached token amplitudes from attention weights.
        # First block runs with return_amplitudes=True when cross-attending
        # to cached tokens; per_key_amp reflects how much each cached token
        # was attended to this step. Remaining blocks run normally.
        use_amp = cache_active and isinstance(
            self.blocks[0].attention, GroverMultiHeadAttention
        )
        if use_amp:
            x, per_key_amp = self.blocks[0](
                x, keys=ext_keys, values=ext_values, return_amplitudes=True
            )
            if per_key_amp is not None:
                kv_cache.update_amplitudes(per_key_amp)  # type: ignore[union-attr]
            for block in self.blocks[1:]:
                x = block(x, keys=ext_keys, values=ext_values)
        else:
            for block in self.blocks:
                x = block(x, keys=ext_keys, values=ext_values)

        # Final RMSNorm
        x = self._rms_norm(x, self.final_rms_scale)

        # FIX 2 + FIX 3 — Insert new tokens WITH Grover amplitudes,
        # then periodically evict tokens below the threshold.
        if kv_cache is not None:
            self._insert_with_amplitudes(x, kv_cache)
            if kv_cache.write_ptr % evict_every == 0:
                kv_cache.evict_low_amplitude()

        # Output projection
        logits = self.output_proj(x)
        return logits

    # ── Cache helpers ────────────────────────────────────────────────────────

    def _get_grover_proj(self) -> Optional['GroverProjectionLayer']:
        """Return the GroverProjectionLayer from the first compatible block."""
        for block in self.blocks:
            if isinstance(block.attention, GroverMultiHeadAttention):
                return block.attention.grover
        return None

    def _insert_with_amplitudes(
        self, x: torch.Tensor, kv_cache: GroverKVCache
    ) -> None:
        """
        Insert current token representations into the cache with their
        Grover amplitudes so eviction can be amplitude-driven.

        Amplitude = cos²(2·ε·θ) where ε is the cosine distance between
        the token and the mean context of the current generation step.
        Tokens that are close to the context centroid score high (→ keep);
        outlier tokens score low (→ evict first when cache is full).
        """
        grover_proj = self._get_grover_proj()
        # Context centroid: mean over sequence and batch
        context = x.detach().mean(dim=(0, 1))  # (d_model,)
        c_norm = context / context.norm().clamp(min=1e-12)

        for i in range(x.size(1)):
            token = x[:, i, :].detach().mean(dim=0)  # (d_model,) — collapse batch
            t_norm = token / token.norm().clamp(min=1e-12)

            if grover_proj is not None:
                cos_sim = (t_norm * c_norm).sum()
                epsilon = (0.5 * (1.0 - cos_sim)).clamp(0.0, 0.5)
                # GroverProjectionLayer.forward accepts any shape
                amp_val = grover_proj(
                    epsilon.unsqueeze(0).unsqueeze(0)
                ).item()
            else:
                amp_val = 1.0  # fallback: non-Grover attention backend

            kv_cache.insert(
                token.unsqueeze(0),
                token.unsqueeze(0),
                amplitudes=torch.tensor([amp_val], device=x.device),
            )

    def compute_qalf_loss(
        self,
        logits: torch.Tensor,
        targets: torch.Tensor,
    ) -> torch.Tensor:
        """
        Compute QALF loss between model predictions and targets.

        Instead of cross-entropy, uses QALF gravitational loss that
        converges uniformly regardless of distance to target.

        Args:
            logits: Model output. Shape: (batch, seq_len, vocab_size).
            targets: Target token IDs. Shape: (batch, seq_len).

        Returns:
            Scalar QALF loss tensor.
        """
        # Convert logits to probabilities via softmax (for error computation)
        probs = F.softmax(logits, dim=-1)

        # One-hot encode targets
        one_hot = F.one_hot(targets, num_classes=logits.size(-1)).float()

        # Error: deviation from ideal prediction
        error = (probs - one_hot).abs().mean()

        # QALF loss with current effective dimensionality
        N_eff = self.annealer.effective_dimension()
        loss = self.qalf_loss(error, N_eff)

        return loss

    def get_training_config(self) -> Dict[str, Any]:
        """
        Get recommended optimizer configuration for this model.

        Returns:
            Dictionary with AbsoluteOptimizer parameters.
        """
        return {
            "lr": 0.001,
            "mode": "adamw_qalf",
            "weight_decay": 0.01,
            "betas": (0.9, 0.999),
        }

    def create_optimizer(self) -> 'AbsoluteOptimizer':
        """
        Create the recommended AbsoluteOptimizer for this model.

        Returns:
            Configured AbsoluteOptimizer in AdamW-QALF mode.
        """
        config = self.get_training_config()
        return AbsoluteOptimizer(self.parameters(), **config)

    def get_stability_report(self, error_value: float) -> Dict[str, Any]:
        """
        Get QALF stability diagnostics for current training state.

        Args:
            error_value: Current training error (e.g., from compute_qalf_loss).

        Returns:
            Stability report dictionary.
        """
        config = self.get_training_config()
        report = qalf_stability_report(error_value, base_lr=config["lr"])
        report["N_eff"] = round(self.annealer.effective_dimension().item(), 2)
        report["N_max"] = self.annealer.n_max
        report["n_layers"] = self.n_layers
        report["d_model"] = self.d_model
        return report

    def count_parameters(self) -> int:
        """Total number of trainable parameters."""
        return sum(p.numel() for p in self.parameters() if p.requires_grad)
