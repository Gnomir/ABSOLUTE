# -*- coding: utf-8 -*-
"""
Isolated language model wrapper around aqua_hologram_core's attention
mechanisms -- lets a training script switch between the baseline
AQUAHologram (constant gamma decay) and the new HyperbolicDecayHologram
(position-aware decay) via a single `variant` flag, for a real, honest
side-by-side comparison. No core/ dependency -- see README.md for why.
"""
from typing import Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

from aqua_hologram_core import AQUAHologram, HyperbolicDecayHologram

_RMS_DELTA = 1e-8  # same convention/value as core/grover_attention.py::_RMS_DELTA


class HolographicLMLayer(nn.Module):
    """
    2026-08-05: rms_normalize added after discovering -- live, via a direct
    comparison against the ORIGINAL core/holographic_aqua_model.py on
    identical seed/input -- that AQUAHologram's raw output is badly
    unnormalized at initialization: |logits| reached ~160-180 on a random
    batch, loss started at ~150 instead of the expected ln(65)~4.2 for a
    65-class char-LM. This is a PRE-EXISTING instability in the real,
    already-shipped HolographicAQUAModel, not something this new work
    introduced -- confirmed by reproducing the same magnitude on the
    unmodified original class. Same general failure class critics flagged
    for hyperbolic_encoding.py (no output normalization -> unbounded
    magnitude), independently rediscovered here via live training, not
    guessed. Standard RMS-normalize (no learnable gain, matches core/
    grover_attention.py's _RMS_DELTA convention) applied to the hologram's
    read output before o_proj -- kept OFF by default so `variant="baseline"`
    with rms_normalize=False still reproduces the original bit-for-bit
    (see tests), and can be toggled on to compare honestly.
    """

    def __init__(self, d_model: int, n_qubits: int, gamma: float,
                 variant: str = "baseline", rms_normalize: bool = False):
        super().__init__()
        assert variant in ("baseline", "hyperbolic_decay")
        self.rms_normalize = rms_normalize
        self.q_proj = nn.Linear(d_model, d_model, bias=False)
        self.k_proj = nn.Linear(d_model, d_model, bias=False)
        self.v_proj = nn.Linear(d_model, d_model, bias=False)
        self.o_proj = nn.Linear(d_model, d_model, bias=False)
        if variant == "baseline":
            self.hologram = AQUAHologram(d_model=d_model, n_qubits=n_qubits, gamma=gamma)
        else:
            self.hologram = HyperbolicDecayHologram(d_model=d_model, n_qubits=n_qubits, gamma=gamma)

    def forward(self, x: torch.Tensor, H_prev: Optional[torch.Tensor] = None, tau: float = 0.5):
        q = self.q_proj(x)
        k = self.k_proj(x)
        v = self.v_proj(x)
        out, H_new = self.hologram(q, k, v, H_prev=H_prev, tau=tau)
        if self.rms_normalize:
            mean_sq = out.pow(2).mean(dim=-1, keepdim=True)
            out = out * torch.rsqrt(mean_sq + _RMS_DELTA)
        return self.o_proj(out), H_new


class HolographicLM(nn.Module):
    """Same overall shape as core/holographic_aqua_model.py::HolographicAQUAModel,
    generalized to select the attention variant per-instance."""

    def __init__(self, vocab_size: int, d_model: int = 128, num_layers: int = 3,
                 n_qubits: int = 52, gamma: float = 0.99, variant: str = "baseline",
                 rms_normalize: bool = False):
        super().__init__()
        self.d_model = d_model
        self.token_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(2048, d_model)
        self.layers = nn.ModuleList([
            nn.ModuleDict({
                "attn": HolographicLMLayer(d_model, n_qubits, gamma, variant, rms_normalize),
                "ffn": nn.Sequential(
                    nn.Linear(d_model, d_model * 4), nn.GELU(), nn.Linear(d_model * 4, d_model)
                ),
                "ln1": nn.LayerNorm(d_model),
                "ln2": nn.LayerNorm(d_model),
            }) for _ in range(num_layers)
        ])
        self.lm_head = nn.Linear(d_model, vocab_size, bias=False)
        self.lm_head.weight = self.token_emb.weight
        self.apply(self._init_weights)

    def _init_weights(self, module):
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, idx: torch.Tensor, targets: Optional[torch.Tensor] = None):
        bsz, seq_len = idx.size()
        pos = torch.arange(seq_len, device=idx.device)
        x = self.token_emb(idx) + self.pos_emb(pos)

        for layer in self.layers:
            attn_out, _ = layer["attn"](layer["ln1"](x))
            x = x + attn_out
            x = x + layer["ffn"](layer["ln2"](x))

        logits = self.lm_head(x)
        loss = None
        if targets is not None:
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1))
        return logits, loss
