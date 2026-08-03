"""
AQINN Trainer — Production Training Harness
============================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Strategic Plan Phase 6

Complete training orchestration that binds all AQINN innovations:

    AQINNTrainer orchestrates:
    ├── AQINNModel (Grover/Fused/Hyperbolic Attention)
    ├── N-Annealing scheduling (periodic dimension growth)
    ├── QALF stability monitoring (regime detection)
    ├── GeodesicOptimizer (curvature-aware stepping)
    ├── GroverKVCache (inference-time context management)
    └── Metric tracking (loss, N_eff, curvature, geo_factor)

Strategic Plan Reference (Section 6):
    "Фаза 1: Емпірична верифікація — Створення прототипу з QALF-loss
    та регуляризованим Якобіаном. Валідація 'гравітаційного колапсу'
    на малих архітектурах."

Usage:
    trainer = AQINNTrainer(
        model=AQINNModel(vocab_size=32000, d_model=512),
        optimizer_mode='geodesic',
        annealing_schedule=[(100, 128), (500, 256), (1000, 512)],
    )
    trainer.train(dataloader, n_epochs=10)
    text = trainer.generate(seed_ids=[1, 2, 3], max_len=100)

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
import torch.nn as nn
from typing import Optional, List, Dict, Any, Tuple, Callable, Iterable
from dataclasses import dataclass, field

from core.aqinn_transformer import AQINNModel, GroverKVCache
from core.qalf_loss import qalf_stability_report
from core.n_annealing import NAnnealingModule
from core.absolute_optimizer import AbsoluteOptimizer
from core.geodesic_optimizer import GeodesicOptimizer


# ── Configuration ────────────────────────────────────────────────────────────


@dataclass
class AQINNTrainConfig:
    """Configuration for AQINN training sessions."""
    # Optimizer
    optimizer_mode: str = 'adamw_qalf'  # 'curvature', 'adamw_qalf', 'geodesic'
    lr: float = 0.001
    weight_decay: float = 0.01
    betas: Tuple[float, float] = (0.9, 0.999)

    # N-Annealing schedule: (step_threshold, target_n_eff)
    annealing_schedule: List[Tuple[int, int]] = field(default_factory=list)

    # Stability monitoring
    stability_check_interval: int = 50
    danger_regime_action: str = 'reduce_lr'  # 'reduce_lr', 'warn', 'ignore'
    lr_reduction_factor: float = 0.5

    # Training
    max_steps: int = 10000
    grad_clip_norm: float = 1.0
    log_interval: int = 10

    # Generation
    generation_max_len: int = 256
    generation_temperature: float = 1.0
    generation_top_k: int = 0  # 0 = no filtering


# ── Training Metrics ─────────────────────────────────────────────────────────


@dataclass
class TrainStepMetrics:
    """Metrics from a single training step."""
    step: int
    loss: float
    n_eff: float
    regime: str
    geo_factor: float = 1.0
    kappa: float = 0.0
    grad_norm: float = 0.0
    is_finite: bool = True


@dataclass
class TrainEpochMetrics:
    """Aggregated metrics for one epoch."""
    epoch: int
    mean_loss: float
    min_loss: float
    max_loss: float
    n_eff_start: float
    n_eff_end: float
    n_steps: int
    n_nonfinite: int = 0


# ── Trainer ──────────────────────────────────────────────────────────────────


class AQINNTrainer:
    """
    Complete AQINN training harness.

    Orchestrates all AQINN components into a production training loop:

    For each training step:
        1. Forward pass through AQINNModel
        2. QALF loss computation
        3. Backward pass with gradient clipping
        4. Optimizer step (geodesic/curvature/AdamW-QALF)
        5. N-Annealing schedule check
        6. Stability monitoring
        7. Metric logging

    The trainer automatically:
    - Creates the appropriate optimizer based on config
    - Manages N-Annealing dimension growth via the schedule
    - Detects dangerous training regimes (Lipschitz violations)
    - Tracks curvature estimates from geodesic optimizer
    - Provides autoregressive generation for evaluation
    """

    def __init__(
        self,
        model: AQINNModel,
        config: Optional[AQINNTrainConfig] = None,
    ):
        """
        Args:
            model: AQINNModel instance.
            config: Training configuration. Uses defaults if None.
        """
        self.model = model
        self.config = config or AQINNTrainConfig()

        # Create optimizer
        self.optimizer = self._create_optimizer()

        # Training state
        self.global_step = 0
        self.epoch = 0
        self.history: List[TrainStepMetrics] = []
        self.epoch_history: List[TrainEpochMetrics] = []

        # Annealing schedule index
        self._anneal_idx = 0

    def _create_optimizer(self) -> torch.optim.Optimizer:
        """Create the appropriate optimizer based on config."""
        mode = self.config.optimizer_mode

        if mode == 'geodesic':
            return GeodesicOptimizer(
                self.model.parameters(),
                lr=self.config.lr,
                betas=self.config.betas,
                weight_decay=self.config.weight_decay,
            )
        elif mode in ('adamw_qalf', 'curvature'):
            return AbsoluteOptimizer(
                self.model.parameters(),
                lr=self.config.lr,
                mode=mode,
                betas=self.config.betas,
                weight_decay=self.config.weight_decay,
            )
        else:
            # Fallback to standard AdamW
            return torch.optim.AdamW(
                self.model.parameters(),
                lr=self.config.lr,
                betas=self.config.betas,
                weight_decay=self.config.weight_decay,
            )

    def train_step(
        self,
        input_ids: torch.Tensor,
        targets: torch.Tensor,
    ) -> TrainStepMetrics:
        """
        Execute one training step.

        Args:
            input_ids: Input token IDs. Shape: (batch, seq_len).
            targets: Target token IDs. Shape: (batch, seq_len).

        Returns:
            Metrics from this training step.
        """
        self.model.train()

        # Forward
        logits = self.model(input_ids)
        loss = self.model.compute_qalf_loss(logits, targets)

        # Backward
        self.optimizer.zero_grad()
        loss.backward()

        # Gradient clipping
        if self.config.grad_clip_norm > 0:
            grad_norm = torch.nn.utils.clip_grad_norm_(
                self.model.parameters(), self.config.grad_clip_norm
            )
        else:
            grad_norm = torch.tensor(0.0)

        # Step
        self.optimizer.step()

        self.global_step += 1

        # Collect metrics
        loss_val = loss.item()
        n_eff = self.model.annealer.effective_dimension().item()
        is_finite = math.isfinite(loss_val)

        # Stability check
        regime = "safe"
        if self.global_step % self.config.stability_check_interval == 0:
            report = self.model.get_stability_report(loss_val)
            regime = report.get("regime", "safe")
            if regime == "gravitational_well":
                self._handle_danger_regime()

        # Geodesic stats
        geo_factor = 1.0
        kappa = 0.0
        if isinstance(self.optimizer, GeodesicOptimizer):
            stats = self.optimizer.get_geodesic_stats()
            geo_factor = stats.get("mean_geo_factor", 1.0)
            kappa = stats.get("mean_kappa", 0.0)

        metrics = TrainStepMetrics(
            step=self.global_step,
            loss=loss_val,
            n_eff=n_eff,
            regime=regime,
            geo_factor=geo_factor,
            kappa=kappa,
            grad_norm=grad_norm.item() if hasattr(grad_norm, 'item') else float(grad_norm),
            is_finite=is_finite,
        )
        self.history.append(metrics)

        # N-Annealing schedule check
        self._check_annealing_schedule()

        return metrics

    def _handle_danger_regime(self) -> None:
        """Handle dangerous training regime (Lipschitz violation)."""
        action = self.config.danger_regime_action
        if action == 'reduce_lr':
            for group in self.optimizer.param_groups:
                group['lr'] *= self.config.lr_reduction_factor
        # 'warn' and 'ignore' do nothing to the optimizer

    def _check_annealing_schedule(self) -> None:
        """Check if it's time to grow dimensions via N-Annealing."""
        schedule = self.config.annealing_schedule
        if not schedule or self._anneal_idx >= len(schedule):
            return

        step_threshold, target_n = schedule[self._anneal_idx]
        if self.global_step >= step_threshold:
            self.model.annealer.anneal_step(
                target_n_eff=target_n, lr=0.5
            )
            self._anneal_idx += 1

    def train_epoch(
        self,
        dataloader: Iterable[Tuple[torch.Tensor, torch.Tensor]],
    ) -> TrainEpochMetrics:
        """
        Train for one epoch.

        Args:
            dataloader: Iterable yielding (input_ids, targets) tuples.

        Returns:
            Aggregated epoch metrics.
        """
        self.epoch += 1
        losses = []
        n_nonfinite = 0
        n_eff_start = self.model.annealer.effective_dimension().item()

        for input_ids, targets in dataloader:
            metrics = self.train_step(input_ids, targets)
            losses.append(metrics.loss)
            if not metrics.is_finite:
                n_nonfinite += 1

            if self.global_step >= self.config.max_steps:
                break

        n_eff_end = self.model.annealer.effective_dimension().item()

        epoch_metrics = TrainEpochMetrics(
            epoch=self.epoch,
            mean_loss=sum(losses) / max(len(losses), 1),
            min_loss=min(losses) if losses else float('inf'),
            max_loss=max(losses) if losses else float('inf'),
            n_eff_start=n_eff_start,
            n_eff_end=n_eff_end,
            n_steps=len(losses),
            n_nonfinite=n_nonfinite,
        )
        self.epoch_history.append(epoch_metrics)
        return epoch_metrics

    def train(
        self,
        dataloader: Iterable[Tuple[torch.Tensor, torch.Tensor]],
        n_epochs: int = 10,
        verbose: bool = True,
    ) -> List[TrainEpochMetrics]:
        """
        Train for multiple epochs.

        Args:
            dataloader: Training data iterable.
            n_epochs: Number of epochs to train.
            verbose: Print progress every log_interval steps.

        Returns:
            List of epoch metrics.
        """
        all_epochs = []
        for epoch_idx in range(n_epochs):
            epoch_metrics = self.train_epoch(dataloader)
            all_epochs.append(epoch_metrics)

            if verbose:
                print(
                    f"Epoch {epoch_metrics.epoch}: "
                    f"loss={epoch_metrics.mean_loss:.4f} "
                    f"N_eff={epoch_metrics.n_eff_start:.1f}→"
                    f"{epoch_metrics.n_eff_end:.1f} "
                    f"steps={epoch_metrics.n_steps} "
                    f"nonfinite={epoch_metrics.n_nonfinite}"
                )

            if self.global_step >= self.config.max_steps:
                break

        return all_epochs

    def generate(
        self,
        seed_ids: List[int],
        max_len: int = 0,
        temperature: float = 0.0,
        top_k: int = -1,
    ) -> List[int]:
        """
        Autoregressive text generation with hyperbolic KV-Cache.

        Generates tokens one at a time, maintaining a GroverKVCache
        for efficient context management. Old tokens are automatically
        evicted based on their Grover amplitude.

        Args:
            seed_ids: Initial token IDs to seed generation.
            max_len: Maximum tokens to generate (0 = use config).
            temperature: Sampling temperature (0 = greedy).
            top_k: Top-k filtering (0 = no filtering).

        Returns:
            List of generated token IDs.
        """
        if max_len <= 0:
            max_len = self.config.generation_max_len
        if temperature <= 0:
            temperature = self.config.generation_temperature
        if top_k < 0:
            top_k = self.config.generation_top_k

        self.model.eval()

        # Initialize KV-Cache
        cache = GroverKVCache(
            max_size=max(256, len(seed_ids) + max_len),
            d_model=self.model.d_model,
        )

        generated = list(seed_ids)

        with torch.no_grad():
            # Process seed sequence
            input_tensor = torch.tensor([seed_ids], dtype=torch.long)
            logits = self.model(input_tensor, kv_cache=cache)

            for _ in range(max_len):
                # Get logits for last position
                next_logits = logits[0, -1, :]

                # Temperature scaling
                if temperature > 0:
                    next_logits = next_logits / temperature

                # Top-k filtering
                if top_k > 0:
                    topk_vals, topk_idx = torch.topk(next_logits, top_k)
                    mask = torch.ones_like(next_logits) * float('-inf')
                    mask[topk_idx] = 0
                    next_logits = next_logits + mask

                # Sample or greedy
                if temperature == 0:
                    next_token = next_logits.argmax().item()
                else:
                    probs = torch.softmax(next_logits, dim=-1)
                    next_token = torch.multinomial(probs, 1).item()

                generated.append(next_token)

                # Feed next token through model with KV-Cache
                next_input = torch.tensor([[next_token]], dtype=torch.long)
                logits = self.model(next_input, kv_cache=cache)

        return generated

    def get_training_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive training summary.

        Returns:
            Dictionary with all training statistics.
        """
        summary = {
            "global_step": self.global_step,
            "epoch": self.epoch,
            "total_steps_recorded": len(self.history),
            "n_eff": self.model.annealer.effective_dimension().item(),
            "n_max": self.model.annealer.n_max,
            "params": self.model.count_parameters(),
            "optimizer_mode": self.config.optimizer_mode,
        }

        if self.history:
            recent = self.history[-min(100, len(self.history)):]
            summary["recent_mean_loss"] = (
                sum(m.loss for m in recent) / len(recent)
            )
            summary["recent_min_loss"] = min(m.loss for m in recent)
            summary["regime_counts"] = {}
            for m in recent:
                regime = m.regime
                summary["regime_counts"][regime] = (
                    summary["regime_counts"].get(regime, 0) + 1
                )

        if isinstance(self.optimizer, GeodesicOptimizer):
            summary["geodesic_stats"] = self.optimizer.get_geodesic_stats()

        return summary
