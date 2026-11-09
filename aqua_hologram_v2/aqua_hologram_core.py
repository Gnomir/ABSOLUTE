# -*- coding: utf-8 -*-
"""
AQUA-Hologram v2 — isolated development copy.

Self-contained extraction of the REAL O(1) stateful mechanism
(core/grover_attention.py::AQUAHologram, core/holographic_aqua_model.py) --
no import from core/, so nothing here can break anything core/ or
aqinn_transformer.py depends on, and nothing in core/ can silently change
this file's behavior out from under it. See README.md for why this
isolation matters and what was found before this copy was made.

This is the mechanism that ACTUALLY achieves the fixed-size, O(1)-memory
state the AQUA-Hologram paper describes -- verified 2026-08-05: for
d_model=128, H is [batch, 128, 128] float32 = 65536 bytes = 64 KB exactly,
matching the paper's claim. hyperbolic_encoding.py (what critics were shown)
does NOT implement this; it computes a dense T×T hyperbolic-distance matrix
instead (O(T^2), confirmed empirically: 40GB at seq_len=100,000).

Known, real, unresolved limitation (verified live, 2026-08-05, via
ABSOLUTE_COLAB/benchmarks/hologram_recall_benchmark.py): associative recall
degrades sharply as the number of stored KV pairs grows past the state's
effective capacity --
    5 pairs   -> 100%
    10 pairs  -> 100%   (the number the paper cites)
    40 pairs  ->  65%
    100 pairs ->  11%
This is a real, reproducible capacity/forgetting limit of the gamma-decay
superposition write (H_new = gamma*H_prev + psi_k^T @ v) -- not the
Cauchy-heavy-tails mechanism critics guessed at (this class doesn't use
Cauchy or hyperbolic distance at all), but the same general failure mode
they predicted in principle. NOT yet fixed here -- flagged for whoever
picks this up next.
"""
import math
from typing import Optional, Tuple

import torch
import torch.nn as nn


class AQUAHologram(nn.Module):
    """
    AQUA-Hologram: KV-Cache elimination via Holographic Superposition.
    Compresses sequence history into a fixed-size d_model x d_model state
    tensor -- genuinely O(1) memory in sequence length (verified above).
    """

    def __init__(self, d_model: int = 512, n_qubits: int = 4, gamma: float = 0.99):
        super().__init__()
        self.d_model = d_model
        self.gamma = gamma

        # Topological parameters
        self.omega_hyp = nn.Parameter(torch.tensor(0.1))
        self.omega_sph = nn.Parameter(torch.tensor(0.1))

        # Grover angle theta (same formula as core/grover_attention.py's
        # AQUAHologram -- NOT core/grover_attention.py::_compute_theta,
        # which decays like 2^(-n/2); this one is pi/(4*sqrt(n)), the
        # "old" formula. Kept identical to the original for this copy's
        # baseline fidelity -- not silently "corrected" to the other
        # formula, since that would change behavior no one asked to change.
        self.theta_N = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))

    def _aqua_phase_map(self, x: torch.Tensor, tau: float = 0.5) -> torch.Tensor:
        """Mixed-geometry phase mapping -- this IS the factorizable
        phi(u)/psi(v) kernel Dr. Axiom said an O(1) state would require
        (see README.md); it just isn't the Cauchy/hyperbolic-distance
        mechanism he was shown."""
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
            q, k, v: [batch, seq_len, d_model]
            H_prev: previous state hologram [batch, d_model, d_model]
            tau: quantum temperature

        Returns:
            out: [batch, seq_len, d_model]
            H_new: updated state hologram [batch, d_model, d_model]
        """
        batch_size = q.size(0)
        if H_prev is None:
            H_prev = torch.zeros(batch_size, self.d_model, self.d_model,
                                 device=q.device, dtype=q.dtype)
        elif H_prev.size(0) > batch_size:
            H_prev = H_prev[:batch_size]
        elif H_prev.size(0) < batch_size:
            pad = torch.zeros(
                batch_size - H_prev.size(0), self.d_model, self.d_model,
                device=H_prev.device, dtype=H_prev.dtype,
            )
            H_prev = torch.cat([H_prev, pad], dim=0)

        psi_q = self._aqua_phase_map(q, tau)
        psi_k = self._aqua_phase_map(k, tau)

        # Holographic write: accumulate outer products into the state matrix
        update = torch.matmul(psi_k.transpose(-2, -1), v)
        H_new = self.gamma * H_prev + update

        # Holographic read: query the state matrix
        out = torch.matmul(psi_q, H_new)

        return out, H_new


class HolographicAQUAAttention(nn.Module):
    """Recurrent attention layer wrapping AQUAHologram (zero KV-cache)."""

    def __init__(self, d_model: int = 128, n_qubits: int = 4, gamma: float = 0.99):
        super().__init__()
        self.d_model = d_model
        self.q_proj = nn.Linear(d_model, d_model, bias=False)
        self.k_proj = nn.Linear(d_model, d_model, bias=False)
        self.v_proj = nn.Linear(d_model, d_model, bias=False)
        self.o_proj = nn.Linear(d_model, d_model, bias=False)
        self.hologram = AQUAHologram(d_model=d_model, n_qubits=n_qubits, gamma=gamma)

    def forward(
        self, x: torch.Tensor, H_prev: Optional[torch.Tensor] = None, tau: float = 0.5,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        q = self.q_proj(x)
        k = self.k_proj(x)
        v = self.v_proj(x)
        out, H_new = self.hologram(q, k, v, H_prev=H_prev, tau=tau)
        out = self.o_proj(out)
        return out, H_new


def hyperbolic_write_weights(
    seq_len: int, log_scale: float = 10.0,
    device: Optional[torch.device] = None, dtype: torch.dtype = torch.float32,
) -> torch.Tensor:
    """
    Per-token write weight for a chunk of seq_len tokens, based on the SAME
    radial formula already used and tested in core/hyperbolic_encoding.py::
    HyperbolicPositionalEncoding (r(pos) = tanh(log2(pos+2)/log_scale)) --
    reused here, not reinvented, so this stays consistent with the one
    hyperbolic formula already validated in this codebase.

    "Age" is defined within the chunk: the LAST token (most recently seen)
    has age=0, the FIRST token has age=seq_len-1 -- matching this project's
    own stated intent ("recent tokens near center, old tokens compressed").
    weight = 1 - r(age): recent -> ~1 (full write), old -> ~0 (fading write).
    """
    ages = torch.arange(seq_len - 1, -1, -1, device=device, dtype=dtype)
    r = torch.tanh(torch.log2(ages + 2.0) / log_scale)
    return (1.0 - r).clamp(min=1e-6)


class HyperbolicDecayHologram(nn.Module):
    """
    Conceptual synthesis (2026-08-05) of the critics' Round-2/3 architectural
    directive with the REAL O(1) mechanism and REAL hyperbolic formula they
    were never shown together. See README.md "Синтез" section for the full
    reasoning; summary:

    ADOPTED from critics (their underlying principle, not their literal code):
      - Architect's Directive 3: "Використовуйте гіперболічний радіус r як
        коефіцієнт стиснення матриці стану (Linear Attention). Чим ближче
        токен до межі (r→1), тим менший його слід у поточному просторі" --
        implemented as a position-dependent write weight on AQUAHologram's
        existing outer-product accumulation, using the ALREADY-VALIDATED
        r(pos) formula from HyperbolicPositionalEncoding (not a new one).
      - Rusty's linear-attention-with-decay pseudocode (state = state*decay
        + K^T*V) -- this is what AQUAHologram already does with a CONSTANT
        gamma; here gamma is replaced by a position-aware per-token weight.

    DELIBERATELY NOT ADOPTED (see README.md for why each doesn't apply):
      - Poincare -> Lorentz hyperboloid model switch (moot: no T x T
        pairwise distance step exists here to begin with)
      - Fixing mobius_add via Ungar's formula (not needed: only the scalar
        r(pos) is used, never mobius_add)
      - Taylor-approximating cos^2(2*eps*theta) (out of scope by standing
        rule -- see core/nano_aqua_model_critique_experiment.py's verdict;
        this class doesn't touch that formula, uses AQUAHologram's own
        cosine phase map)

    HONEST SCOPE: this does NOT "fix" hologram_recall_benchmark.py's
    gamma=1.0 stress test (100%->11% at 10->100 pairs) -- that benchmark
    deliberately disables all forgetting to measure raw superposition
    capacity, which is an information-theoretic limit of a fixed-size
    matrix, not an implementation bug decay can paper over. What this DOES
    target: reliably recalling RECENT items as total stream volume grows
    without bound -- the actual infinite-context use case -- at the
    explicit, intentional cost of old items fading. Verify with the
    "recency-biased recall" test in tests/, not the original benchmark.
    """

    def __init__(self, d_model: int = 128, n_qubits: int = 4,
                 log_scale: float = 10.0, gamma: float = 1.0):
        super().__init__()
        self.d_model = d_model
        self.log_scale = log_scale
        self.gamma = gamma  # cross-call (H_prev) decay -- kept independent
                            # of the within-chunk hyperbolic write weight
        self.hologram = AQUAHologram(d_model=d_model, n_qubits=n_qubits, gamma=gamma)

    def forward(
        self,
        q: torch.Tensor,
        k: torch.Tensor,
        v: torch.Tensor,
        H_prev: Optional[torch.Tensor] = None,
        tau: float = 0.5,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        batch_size, seq_len, _ = k.shape
        weights = hyperbolic_write_weights(
            seq_len, self.log_scale, device=k.device, dtype=k.dtype,
        )
        # Weight the VALUE side of the write -- recent tokens' values enter
        # the state at full strength, old tokens' values fade toward zero
        # before being folded into the outer-product accumulation. Cheaper
        # and just as correct as weighting psi_k (both scale the same outer
        # product; weighting v avoids re-deriving AQUAHologram's internal
        # phase map here).
        v_weighted = v * weights.view(1, seq_len, 1)
        return self.hologram(q, k, v_weighted, H_prev=H_prev, tau=tau)
