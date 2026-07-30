"""
AQUA-LM Minimal Training Harness
==================================
Phase 7 foundation (тз.txt Rev.3 §5): AQUA-LM training pipeline.

Go/No-Go criterion: Loss convergence on synthetic task.
Prerequisite for ICLR submission and AQUA-LM-50M training.

All 4 AQINN training components integrated:
    1. FusedAQUAv3        — single-pass fused attention (1 HBM pass)
    2. QALFLossLayer      — regularized loss with quadratic topological penalty
    3. NAnnealingModule   — continuous dimension growth via learnable masks
    4. AbsoluteOptimizer  — curvature-aware gradient descent on pseudosphere

Task: Next-value prediction on noisy sine wave.
    Input:  x[0..T-1] → float sequence in [-1, 1]  (batch, seq, 1)
    Target: x[1..T]   → shifted sequence             (batch, seq, 1)
    Loss:   QALF(ε = |pred - target|, N_eff) + λ·N_eff²

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
"""

import math
import torch
import torch.nn as nn
import torch.nn.functional as F
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.aqua_triton_kernel import FusedAQUAv3
from core.qalf_loss import QALFLossLayer
from core.n_annealing import NAnnealingModule
from core.absolute_optimizer import AbsoluteOptimizer


# ── Configuration ─────────────────────────────────────────────────────────────


@dataclass
class AQUATrainingConfig:
    """Training configuration for the AQUA-LM harness."""

    # Model architecture
    d_model: int = 64
    n_heads: int = 4
    n_qubits: int = 64
    tau: float = 1.0                # Quantum Temperature (1.0 = standard Grover)

    # N-Annealing
    n_max: int = 128                # Maximum dimensionality (static allocation)
    n_start: int = 16               # Initial active dimensions
    topological_lambda: float = 0.01  # Quadratic penalty: N* = 1/(2·0.01) = 50

    # Training
    seq_len: int = 32
    batch_size: int = 8
    n_epochs: int = 50
    base_lr: float = 1e-3

    # Sine wave task
    freq: float = 0.25              # Cycles per step
    noise: float = 0.05             # Gaussian noise amplitude

    # Random seed for reproducibility
    seed: Optional[int] = 42


# ── Model ─────────────────────────────────────────────────────────────────────


class AQUAMiniPredictor(nn.Module):
    """
    Minimal AQUA-based sequence predictor.

    Architecture:
        Input proj (1 → d_model)
        → FusedAQUAv3 self-attention  [L2-norm + cos²(2εθ) + RMS scale]
        → LayerNorm + residual
        → NAnnealingModule FFN        [continuous dimension masks]
        → LayerNorm + residual
        → Output proj (d_model → 1)

    All gradients flow through QALF epsilon and N_eff simultaneously.
    """

    def __init__(self, config: AQUATrainingConfig):
        super().__init__()
        self.config = config

        self.input_proj = nn.Linear(1, config.d_model)

        self.aqua = FusedAQUAv3(
            d_model=config.d_model,
            n_heads=config.n_heads,
            n_qubits=config.n_qubits,
            tau=config.tau,
        )

        # N-Annealing FFN: continuous dimension growth
        self.n_annealing = NAnnealingModule(
            n_max=config.n_max,
            n_start=config.n_start,
            in_features=config.d_model,
            out_features=config.d_model,
        )

        self.norm1 = nn.LayerNorm(config.d_model)
        self.norm2 = nn.LayerNorm(config.d_model)
        self.output_proj = nn.Linear(config.d_model, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: (batch, seq_len, 1) — input sequence values.

        Returns:
            (batch, seq_len, 1) — predicted next values.
        """
        h = self.input_proj(x)          # (B, S, d_model)

        # AQUA self-attention + residual
        h = self.norm1(h + self.aqua(h))

        # N-Annealing FFN + residual
        B, S, D = h.shape
        h_flat = h.reshape(B * S, D)
        h_ann = self.n_annealing(h_flat)             # (B*S, d_model)
        h_ann = h_ann.reshape(B, S, D)
        h = self.norm2(h + h_ann)

        return self.output_proj(h)      # (B, S, 1)

    def n_eff(self) -> float:
        """Current effective dimensionality N_eff = Σm_i."""
        return self.n_annealing.effective_dimension().item()

    def annealing_stage(self) -> dict:
        """N-Annealing stage info for monitoring."""
        return self.n_annealing.get_annealing_stage()


# ── Data Generation ───────────────────────────────────────────────────────────


def generate_sine_batch(
    batch_size: int,
    seq_len: int,
    freq: float = 0.25,
    noise: float = 0.05,
    seed: Optional[int] = None,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """
    Generate a batch of sine wave sequences for next-value prediction.

    Returns:
        x: Input sequences.  Shape (batch, seq_len, 1). Values in [-1-noise, 1+noise].
        y: Target sequences. Shape (batch, seq_len, 1). Shifted by 1 step.
    """
    if seed is not None:
        g = torch.Generator()
        g.manual_seed(seed)
    else:
        g = None

    # Time indices: (batch, seq_len + 1)
    t = torch.arange(seq_len + 1, dtype=torch.float32).unsqueeze(0).expand(batch_size, -1)

    # Random phase offset per sample
    phase = torch.rand(batch_size, 1, generator=g) * 2.0 * math.pi

    # Sine wave
    seq = torch.sin(2.0 * math.pi * freq * t + phase)  # (B, S+1)

    if noise > 0:
        noise_tensor = torch.randn(batch_size, seq_len + 1, generator=g) * noise
        seq = seq + noise_tensor

    # Input: positions [0..T-1], Target: positions [1..T]
    x = seq[:, :seq_len].unsqueeze(-1)   # (B, S, 1)
    y = seq[:, 1:].unsqueeze(-1)          # (B, S, 1)
    return x, y


# ── Training Records ─────────────────────────────────────────────────────────


@dataclass
class TrainingRecord:
    """Per-epoch training statistics."""
    epoch: int
    loss: float       # QALF loss value
    n_eff: float      # Effective dimensionality N_eff
    rmse: float       # Root-mean-square error (task performance)


@dataclass
class TrainingReport:
    """Full training run report from AQUATrainingHarness.train()."""

    config: AQUATrainingConfig
    records: List[TrainingRecord] = field(default_factory=list)

    @property
    def initial_loss(self) -> float:
        return self.records[0].loss if self.records else float("nan")

    @property
    def final_loss(self) -> float:
        return self.records[-1].loss if self.records else float("nan")

    @property
    def initial_rmse(self) -> float:
        return self.records[0].rmse if self.records else float("nan")

    @property
    def final_rmse(self) -> float:
        return self.records[-1].rmse if self.records else float("nan")

    @property
    def initial_n_eff(self) -> float:
        return self.records[0].n_eff if self.records else 0.0

    @property
    def final_n_eff(self) -> float:
        return self.records[-1].n_eff if self.records else 0.0

    @property
    def loss_improved(self) -> bool:
        """True if QALF loss decreased (became more negative / smaller)."""
        if len(self.records) < 2:
            return False
        return self.final_loss < self.initial_loss

    @property
    def rmse_improved(self) -> bool:
        """True if prediction RMSE decreased by ≥20% over training."""
        if len(self.records) < 2:
            return False
        return self.final_rmse < self.initial_rmse * 0.8

    @property
    def n_eff_grew(self) -> bool:
        """True if N_eff increased by ≥0.5 (N-Annealing active)."""
        return self.final_n_eff > self.initial_n_eff + 0.5

    @property
    def converged(self) -> bool:
        """Go/No-Go: RMSE improved by ≥20% AND N-Annealing active."""
        return self.rmse_improved and self.n_eff_grew

    def summary(self) -> Dict:
        return {
            "epochs": len(self.records),
            "initial_loss": round(self.initial_loss, 4),
            "final_loss": round(self.final_loss, 4),
            "initial_rmse": round(self.initial_rmse, 4),
            "final_rmse": round(self.final_rmse, 4),
            "rmse_reduction_pct": round(
                (1.0 - self.final_rmse / max(self.initial_rmse, 1e-9)) * 100, 1
            ),
            "initial_n_eff": round(self.initial_n_eff, 2),
            "final_n_eff": round(self.final_n_eff, 2),
            "n_eff_grew": self.n_eff_grew,
            "loss_improved": self.loss_improved,
            "converged": self.converged,
            "go_nogo": "GO" if self.converged else "TRAINING",
        }


# ── Harness ───────────────────────────────────────────────────────────────────


class AQUATrainingHarness:
    """
    Complete AQUA-LM training harness.

    Integrates all 4 AQINN components:
        - FusedAQUAv3 (inside AQUAMiniPredictor)
        - QALFLossLayer (loss with quadratic topological penalty)
        - NAnnealingModule (inside AQUAMiniPredictor, N_eff tracking)
        - AbsoluteOptimizer (curvature-aware gradient descent)

    Usage:
        harness = AQUATrainingHarness()
        report = harness.train()
        print(report.summary())
        # {"converged": True, "rmse_reduction_pct": 35.2, "n_eff_grew": True, ...}
    """

    def __init__(self, config: Optional[AQUATrainingConfig] = None):
        if config is None:
            config = AQUATrainingConfig()
        self.config = config

        if config.seed is not None:
            torch.manual_seed(config.seed)

        self.model = AQUAMiniPredictor(config)

        self.loss_fn = QALFLossLayer(
            topological_lambda=config.topological_lambda
        )

        self.optimizer = AbsoluteOptimizer(
            self.model.parameters(),
            lr=config.base_lr,
            mode="adamw_qalf",
        )

    def step(
        self,
        x: torch.Tensor,
        y: torch.Tensor,
    ) -> Tuple[float, float]:
        """
        Single training step.

        Args:
            x: Input batch. Shape: (batch, seq_len, 1).
            y: Target batch. Shape: (batch, seq_len, 1).

        Returns:
            (qalf_loss, rmse)
        """
        self.model.train()
        self.optimizer.zero_grad()

        # Forward
        pred = self.model(x)                                # (B, S, 1)

        # QALF loss: ε = |pred - target|
        epsilon = (pred - y).abs()                          # (B, S, 1)
        n_eff = self.model.n_annealing.effective_dimension()

        loss = self.loss_fn(epsilon, n_eff).mean()

        # Backward
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
        self.optimizer.step()

        with torch.no_grad():
            rmse = ((pred - y) ** 2).mean().sqrt().item()

        return loss.item(), rmse

    def evaluate(
        self,
        x: torch.Tensor,
        y: torch.Tensor,
    ) -> Tuple[float, float]:
        """Evaluation pass (no gradients)."""
        self.model.eval()
        with torch.no_grad():
            pred = self.model(x)
            epsilon = (pred - y).abs()
            n_eff = self.model.n_annealing.effective_dimension()
            loss = self.loss_fn(epsilon, n_eff).mean()
            rmse = ((pred - y) ** 2).mean().sqrt().item()
        return loss.item(), rmse

    def train(self) -> TrainingReport:
        """
        Run full training loop.

        Returns:
            TrainingReport with per-epoch statistics and Go/No-Go verdict.
        """
        report = TrainingReport(config=self.config)

        for epoch in range(self.config.n_epochs):
            x, y = generate_sine_batch(
                batch_size=self.config.batch_size,
                seq_len=self.config.seq_len,
                freq=self.config.freq,
                noise=self.config.noise,
                seed=self.config.seed + epoch if self.config.seed is not None else None,
            )
            loss_val, rmse_val = self.step(x, y)

            report.records.append(TrainingRecord(
                epoch=epoch,
                loss=loss_val,
                n_eff=self.model.n_eff(),
                rmse=rmse_val,
            ))

        return report
