"""ISOLATED EXPERIMENT -- Part 34 (24.09.2026), architecture variant.

WHY THIS FILE EXISTS: the seq_len sweep (Parts 30-33, K-414..K-417)
empirically confirmed the BBB-screener ceiling is NOT the descriptor
source -- it's architectural. `LorentzNanoAttention` (aqua_lorentz_pytorch.py)
pools its per-token attention output with a plain `mean(dim=1)` (line 114
of that file) -- every token contributes equally to the final prediction
regardless of how informative it is. The descriptor-selection method used
throughout this series (select_by_correlation()) ranks descriptors by
|correlation with label| and assigns the STRONGEST ones to the first
tokens -- so at seq_len=11, tokens 4-11 are systematically weaker than
tokens 1-3, and uniform mean-pooling forces the model to average in that
weaker signal instead of being able to down-weight it. This is the
textbook "attention pooling / CLS-style learned pooling" fix (Set
Transformer's PMA, BERT's [CLS] pooling -- well-established public
concept, not a from-scratch invention; see e.g. Lee et al. 2019, "Set
Transformer": https://arxiv.org/abs/1810.00825): replace the fixed
uniform average with a single learned query vector that attends over the
per-token outputs and produces a WEIGHTED combination, so the model can
itself decide how much each token should count.

This file does NOT modify aqua_lorentz_pytorch.py -- that file is
deliberately kept a "faithful reproduction" of the Rust lib.rs model
(its own docstring's stated purpose); this is a genuinely new variant,
not a port, so it lives in its own file. `LorentzNanoAttentionPooled`
is byte-for-byte identical to `LorentzNanoAttention` up to and including
the per-token spherical L2 renormalization -- only the final pooling
step changes. `train()`/`evaluate()`/`resolve_device()` from
aqua_lorentz_pytorch.py are reused unmodified (both are generic over any
`nn.Module` exposing `forward(x)` + `l2_penalty()`).
"""
from __future__ import annotations

import math

import torch
import torch.nn as nn

from aqua_lorentz_pytorch import D_HEAD, TAYLOR_CUTOFF


class LorentzNanoAttentionPooled(nn.Module):
    """Same Lorentz attention block as LorentzNanoAttention, but the final
    per-token -> single-vector reduction is a LEARNED attention-pooling
    (one trainable query vector, softmax over seq_len) instead of a fixed
    uniform mean -- lets the model down-weight less-informative tokens
    instead of being forced to average them in equally."""

    def __init__(self, seq_len: int, num_labels: int = 1,
                 beta_base: float = 1.0, gamma: float = 0.5,
                 taylor_cutoff: float = TAYLOR_CUTOFF):
        super().__init__()
        self.seq_len = seq_len
        self.beta_base = beta_base
        self.gamma = gamma
        self.taylor_cutoff = taylor_cutoff

        self.w_q = nn.Linear(D_HEAD, D_HEAD, bias=False)
        self.w_k = nn.Linear(D_HEAD, D_HEAD, bias=False)
        self.w_v = nn.Linear(D_HEAD, D_HEAD, bias=False)
        self.w_out = nn.Linear(D_HEAD, num_labels, bias=True)
        self.pool_query = nn.Parameter(torch.empty(D_HEAD).uniform_(-0.05, 0.05))

        for w in (self.w_q.weight, self.w_k.weight, self.w_v.weight, self.w_out.weight):
            nn.init.uniform_(w, -0.05, 0.05)
        nn.init.zeros_(self.w_out.bias)

        metric = torch.ones(D_HEAD)
        metric[0] = -1.0
        self.register_buffer("metric", metric)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        q = self.w_q(x)  # (B, S, D)
        k = self.w_k(x)
        v = self.w_v(x)

        inner = torch.einsum("bid,d,bjd->bij", q, self.metric, k)
        inner_safe = torch.clamp(-inner, min=1.0)
        dist = torch.acosh(inner_safe)  # (B, S, S)

        q0_safe = torch.clamp(q[..., 0], min=1.0)
        beta_i = self.beta_base + self.gamma * torch.acosh(q0_safe)
        score = -beta_i.unsqueeze(-1) * dist

        max_score = score.max(dim=-1, keepdim=True).values
        y = score - max_score
        y2 = y * y
        taylor_val = (1.0 + y + y2 / 2.0 + (y2 * y) / 6.0).clamp(min=0.0)
        taylor_val = torch.where(y >= self.taylor_cutoff, taylor_val, torch.zeros_like(taylor_val))
        sum_exp = taylor_val.sum(dim=-1, keepdim=True)
        uniform_fallback = torch.full_like(taylor_val, 1.0 / self.seq_len)
        weight = torch.where(sum_exp > 0, taylor_val / sum_exp.clamp(min=1e-12), uniform_fallback)

        attn_out = torch.einsum("bij,bjd->bid", weight, v)  # (B, S, D)

        norm = torch.sqrt((attn_out ** 2).sum(dim=-1, keepdim=True) + 1e-6)
        attn_out = attn_out / norm * math.sqrt(D_HEAD)

        # Learned attention pooling instead of mean(dim=1): a single query
        # vector scores each token's output, softmax over seq_len, weighted
        # sum -- the model learns which tokens to trust.
        pool_scores = torch.einsum("bid,d->bi", attn_out, self.pool_query) / math.sqrt(D_HEAD)
        pool_weights = torch.softmax(pool_scores, dim=1)  # (B, S)
        pooled = torch.einsum("bi,bid->bd", pool_weights, attn_out)  # (B, D)

        return self.w_out(pooled)  # (B, num_labels)

    def l2_penalty(self) -> torch.Tensor:
        parts = [self.w_q.weight, self.w_k.weight, self.w_v.weight,
                 self.w_out.weight, self.pool_query]
        flat = torch.cat([p.flatten() for p in parts])
        return (flat ** 2).mean()
