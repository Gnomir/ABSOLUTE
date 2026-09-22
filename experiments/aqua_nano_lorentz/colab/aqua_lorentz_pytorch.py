"""ISOLATED EXPERIMENT — PyTorch/CUDA port of the Rust AquaNanoModelV2
(experiments/aqua_nano_lorentz/src/lib.rs), Part 21 (22.09.2026).

WHY THIS FILE EXISTS: the Rust crate trains via blocked Gauss-Seidel
coordinate descent (perturb_field_v2_chunked/gs_core) -- for every chunk of
weights it runs a full forward pass over the WHOLE batch per +lr/-lr
candidate, in parallel across CPU cores (Rayon). That is a CPU-cache-shaped
algorithm: the parallelism is "many independent full-batch evaluations",
not "one big matmul", so it does not map onto a GPU's SIMT model without a
fundamentally different optimizer. Real gradient descent (autograd + Adam)
is the natural way to get a GPU benefit from the same forward architecture,
so that is the deliberate, documented difference here -- everything about
the FORWARD pass (Lorentz inner product, dynamic beta, Taylor-cutoff
sparsemax, per-token spherical L2 renormalization to radius sqrt(D_HEAD),
linear readout head) is reproduced exactly from lib.rs's
AquaNanoModelV2::forward_single_molecule (lines 739-851), so this is a fair
"same architecture, different optimizer, device-portable" comparison, not a
silent replacement of the thing being studied. See RESULTS.md Part 21 for
the real, live-measured verdict (both a CPU run in this repo's venv and,
where a partner runs it, a Colab GPU run).

Device-agnostic by construction (`device` argument on every entry point) --
the SAME script runs on a Colab GPU runtime (`device='cuda'`) or on this
project's CPU-only venv / Colab's CPU-only runtime (`device='cpu'`), which
is exactly the "prepare for Colab GPU, still able to run online on CPU"
requirement (partner, 22.09.2026).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import torch
import torch.nn as nn

D_HEAD = 64            # must match lib.rs's D_HEAD -- not a free parameter
TAYLOR_CUTOFF = -1.595  # must match lib.rs's TAYLOR_CUTOFF exactly


def resolve_device(prefer: str = "auto") -> torch.device:
    """'auto' picks CUDA when available (Colab GPU runtime), else CPU
    (this project's local venv, or a Colab CPU-only runtime when no GPU
    quota is available -- the explicit fallback the partner asked for)."""
    if prefer == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    return torch.device(prefer)


class LorentzNanoAttention(nn.Module):
    """Faithful PyTorch reproduction of AquaNanoModelV2 (lib.rs 690-852).

    Input: (batch, seq_len, D_HEAD) hyperboloid-embedded tokens (see
    prepare_b3db_multitoken.py / prepare_tox21_data.py -- x[...,0] is the
    computed hyperboloid time-coordinate x_0 = sqrt(1 + sum(x_1..)^2)).
    Output: (batch, num_labels) raw logits (apply sigmoid / BCEWithLogits
    outside, matching calc_bce_loss_masked's convention in lib.rs).
    """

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

        # Rust: (rand_f32() - 0.5) * 0.1 -> uniform(-0.05, 0.05). b_out starts at 0.
        for w in (self.w_q.weight, self.w_k.weight, self.w_v.weight, self.w_out.weight):
            nn.init.uniform_(w, -0.05, 0.05)
        nn.init.zeros_(self.w_out.bias)

        # Minkowski metric diag(-1, +1, ..., +1) -- lorentz_dot(q,k) =
        # -q[0]*k[0] + sum_{i>=1} q[i]*k[i] (lib.rs lines 739-744).
        metric = torch.ones(D_HEAD)
        metric[0] = -1.0
        self.register_buffer("metric", metric)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        q = self.w_q(x)  # (B, S, D)
        k = self.w_k(x)
        v = self.w_v(x)

        # inner[b,i,j] = sum_d q[b,i,d] * metric[d] * k[b,j,d]
        inner = torch.einsum("bid,d,bjd->bij", q, self.metric, k)
        inner_safe = torch.clamp(-inner, min=1.0)
        dist = torch.acosh(inner_safe)  # (B, S, S)

        q0_safe = torch.clamp(q[..., 0], min=1.0)  # (B, S)
        beta_i = self.beta_base + self.gamma * torch.acosh(q0_safe)  # (B, S)
        score = -beta_i.unsqueeze(-1) * dist  # (B, S, S), row i = query i

        max_score = score.max(dim=-1, keepdim=True).values
        y = score - max_score
        y2 = y * y
        taylor_val = (1.0 + y + y2 / 2.0 + (y2 * y) / 6.0).clamp(min=0.0)
        taylor_val = torch.where(y >= self.taylor_cutoff, taylor_val, torch.zeros_like(taylor_val))
        sum_exp = taylor_val.sum(dim=-1, keepdim=True)
        uniform_fallback = torch.full_like(taylor_val, 1.0 / self.seq_len)
        weight = torch.where(sum_exp > 0, taylor_val / sum_exp.clamp(min=1e-12), uniform_fallback)

        attn_out = torch.einsum("bij,bjd->bid", weight, v)  # (B, S, D)

        # Per-token spherical L2 renormalization to radius sqrt(D_HEAD).
        norm = torch.sqrt((attn_out ** 2).sum(dim=-1, keepdim=True) + 1e-6)
        attn_out = attn_out / norm * math.sqrt(D_HEAD)

        pooled = attn_out.mean(dim=1)  # (B, D) -- lib.rs averages over seq_len
        return self.w_out(pooled)  # (B, num_labels)

    def l2_penalty(self) -> torch.Tensor:
        """mean(w^2) pooled across w_q/w_k/w_v/w_out -- matches lib.rs's
        calc_l2_penalty(skip_qk=false) exactly (b_out excluded there too)."""
        parts = [self.w_q.weight, self.w_k.weight, self.w_v.weight, self.w_out.weight]
        flat = torch.cat([p.flatten() for p in parts])
        return (flat ** 2).mean()


@dataclass
class TrainResult:
    history: list        # [(epoch, train_bce, holdout_bce, holdout_auc), ...]
    best_epoch: int
    best_holdout_auc: float
    best_state_dict: dict
    final_state_dict: dict
    elapsed_seconds: float


def _roc_auc(logits: torch.Tensor, targets: torch.Tensor) -> float:
    """Same rank-based AUC as run_part14_b3db_binary.py's _roc_auc -- no
    sklearn dependency required (Colab has it, but keep this file
    self-contained so it also runs in a minimal environment)."""
    scores = logits.detach().flatten().cpu().tolist()
    labels = targets.detach().flatten().cpu().tolist()
    pairs = sorted(zip(scores, labels))
    n = len(pairs)
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for r in range(i, j + 1):
            ranks[r] = avg_rank
        i = j + 1
    n_pos = sum(1 for _, y in pairs if y == 1.0)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.5
    sum_ranks_pos = sum(r for r, (_, y) in zip(ranks, pairs) if y == 1.0)
    return (sum_ranks_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def train(
    model: LorentzNanoAttention,
    train_x: torch.Tensor, train_y: torch.Tensor,
    holdout_x: torch.Tensor, holdout_y: torch.Tensor,
    epochs: int = 60, lr: float = 1e-3, l2_lambda: float = 0.05,
    device: Optional[torch.device] = None, log_every: int = 10,
) -> TrainResult:
    """Full-batch Adam training (the GPU-natural counterpart of lib.rs's
    epoch loop) with per-epoch holdout tracking and best-epoch snapshotting
    -- same evaluation discipline as run_readout_head_training_gs_tracked
    (Part 19's fix for the "final-epoch overfits" trap, RESULTS.md Part 19)."""
    import time

    device = device or resolve_device()
    model = model.to(device)
    train_x, train_y = train_x.to(device), train_y.to(device)
    holdout_x, holdout_y = holdout_x.to(device), holdout_y.to(device)

    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    bce = nn.BCEWithLogitsLoss()

    history = []
    best_auc = -1.0
    best_epoch = 0
    best_state = None
    t0 = time.time()

    for epoch in range(1, epochs + 1):
        model.train()
        optimizer.zero_grad()
        logits = model(train_x)
        loss = bce(logits, train_y) + l2_lambda * model.l2_penalty()
        loss.backward()
        optimizer.step()

        model.eval()
        with torch.no_grad():
            train_logits = model(train_x)
            train_bce = nn.functional.binary_cross_entropy_with_logits(train_logits, train_y).item()
            hold_logits = model(holdout_x)
            hold_bce = nn.functional.binary_cross_entropy_with_logits(hold_logits, holdout_y).item()
            hold_auc = _roc_auc(hold_logits, holdout_y)

        history.append((epoch, train_bce, hold_bce, hold_auc))
        if hold_auc > best_auc:
            best_auc = hold_auc
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}

        if epoch == 1 or epoch % log_every == 0:
            print(f"Epoch {epoch:03d} | train_bce={train_bce:.5f} | "
                  f"holdout_bce={hold_bce:.5f} | holdout_auc={hold_auc:.4f}", flush=True)

    elapsed = time.time() - t0
    final_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    return TrainResult(history, best_epoch, best_auc, best_state, final_state, elapsed)


@torch.no_grad()
def evaluate(model: LorentzNanoAttention, x: torch.Tensor, y: torch.Tensor):
    model.eval()
    logits = model(x)
    probs = torch.sigmoid(logits)
    preds = (probs >= 0.5).float()
    acc = (preds == y).float().mean().item()
    auc = _roc_auc(logits, y)
    bce = nn.functional.binary_cross_entropy_with_logits(logits, y).item()
    return {"accuracy": acc, "roc_auc": auc, "bce": bce}
