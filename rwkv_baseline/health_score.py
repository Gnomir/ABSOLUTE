# -*- coding: utf-8 -*-
"""
HealthScoreCalculator -- multi-signal training health assessment
(2026-08-05, Phase 1 of ADAPTIVE_TRAINING_CONTROLLER_TZ.md).

Motivation: TrainingHealthSentinel (v1) reacts to val_loss trend alone --
a single noisy signal. This combines 4 independently-motivated signals into
one composite Health score in [0,1] (1=healthy, 0=severe problem), each
expressed as a bounded penalty so no single signal can dominate by scale
alone, and each penalty is individually inspectable (ScientificObserver
logs which one dominated a given decision -- H2 in the TZ).

Signals chosen (see TZ §5 for what was deliberately excluded and why --
GPU utilization, token efficiency, etc. don't have a real, honest signal
on this CPU-only, single-process, char-LM setup):

1. val_loss_trend_penalty  -- is validation improvement keeping pace with
   its own recent trend? (same core idea as TrainingHealthSentinel v1,
   reformulated as a bounded penalty here)
2. overfitting_penalty     -- is the (val_loss - train_loss) gap growing?
3. grad_instability_penalty -- is the gradient norm's coefficient of
   variation elevated, or did it just spike (explosion proxy)?
4. entropy_anomaly_penalty -- did prediction entropy move MUCH more than
   its own recent trend in either direction (proxy for mode
   collapse/instability, not the normal gradual entropy decline of a
   converging LM, which is expected and NOT penalized)?

All four are self-referential (compared against the run's OWN recent
history, never an external reference run) -- consistent with the
"незалежність" requirement from the original sentinel request.

Fixed 2026-08-05 (real design defects found by reading ScientificObserver's
journal from the first live 15-epoch run, ADAPTIVE_TRAINING_CONTROLLER_TZ.md
§8, defects #1/#2 -- the AlphaPullScheduler follow-up experiment proved the
problem was never the transition mechanics, it was the controller's
DECISIONS, which trace back to these two signal-quality issues):

- `is_warmup`: during the val_loss-trend warmup window, every penalty is
  genuinely 0 (no computable signal yet) -- but that made health=1.0, which
  AdaptiveTrainingController's threshold logic read as "training is
  excellent," firing a spurious "increase" action on epoch 1 of the real
  run. `is_warmup=True` lets the controller distinguish "nothing to judge
  yet" from "genuinely healthy" -- see adaptive_training_controller.py.
- `overfitting_warmup_epochs`: the overfitting penalty used to fire from
  epoch 2 onward. Early in ANY LM's training, train_loss drops faster than
  val_loss -- a widening gap in epochs 2-4 is normal, not a real overfitting
  signal, and the real run showed it dominating almost every early epoch.
  Given its own, longer warmup so it only judges gap GROWTH after the
  normal early-training divergence has had time to stabilize.
"""
import statistics
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class HealthSignals:
    val_loss_trend_penalty: float
    overfitting_penalty: float
    grad_instability_penalty: float
    entropy_anomaly_penalty: float
    health: float
    dominant_cause: str
    is_warmup: bool = False


@dataclass
class HealthScoreCalculator:
    window: int = 3
    val_loss_margin: float = 0.02       # relative-improvement scale for penalty 1
    gap_margin: float = 0.05            # relative gap-growth scale for penalty 2
    overfitting_warmup_epochs: int = 5  # epochs of normal early train/val divergence to ignore
    grad_cv_norm: float = 0.5           # coefficient-of-variation scale for penalty 3
    grad_explosion_multiple: float = 3.0  # latest/recent-mean ratio flagged as explosion
    entropy_anomaly_norm: float = 0.3   # scale for entropy-trend-deviation penalty

    val_losses: List[float] = field(default_factory=list, init=False)
    train_losses: List[float] = field(default_factory=list, init=False)
    grad_norms: List[float] = field(default_factory=list, init=False)
    entropies: List[float] = field(default_factory=list, init=False)

    def _rel_improvement(self, prev: float, curr: float) -> float:
        if prev == 0:
            return 0.0
        return (prev - curr) / prev

    def _val_loss_trend_penalty(self) -> float:
        if len(self.val_losses) < self.window + 2:
            return 0.0
        recent = self.val_losses[-(self.window + 2):]
        improvements = [self._rel_improvement(recent[i - 1], recent[i]) for i in range(1, len(recent))]
        latest = improvements[-1]
        trend = sum(improvements[:-1]) / len(improvements[:-1])
        deficit = trend - latest  # positive = worse than trend
        return max(0.0, min(1.0, deficit / self.val_loss_margin))

    def _overfitting_penalty(self) -> float:
        # Dedicated, longer warmup (not just "2 observations are
        # mechanically enough to compute a delta") -- train_loss dropping
        # faster than val_loss for the first several epochs is NORMAL LM
        # training behavior, not a real overfitting signal. Judging gap
        # growth before this settles produced false positives in the real
        # run (ADAPTIVE_TRAINING_CONTROLLER_TZ.md §8, defect #2).
        if len(self.val_losses) < self.overfitting_warmup_epochs or len(self.train_losses) < self.overfitting_warmup_epochs:
            return 0.0
        gaps = [v - t for v, t in zip(self.val_losses, self.train_losses)]
        recent = gaps[-(self.window + 1):]
        latest_growth = recent[-1] - recent[-2]
        baseline = max(abs(self.val_losses[-1]), 1e-6)
        relative_growth = latest_growth / baseline
        return max(0.0, min(1.0, relative_growth / self.gap_margin))

    def _grad_instability_penalty(self) -> float:
        if len(self.grad_norms) < self.window + 1:
            return 0.0
        recent = self.grad_norms[-(self.window + 1):-1]
        latest = self.grad_norms[-1]
        mean_recent = sum(recent) / len(recent)
        if mean_recent <= 1e-12:
            return 0.0
        std_recent = statistics.pstdev(recent) if len(recent) > 1 else 0.0
        cv = std_recent / mean_recent
        cv_penalty = max(0.0, min(1.0, cv / self.grad_cv_norm))
        explosion_penalty = 1.0 if latest > self.grad_explosion_multiple * mean_recent else 0.0
        return max(cv_penalty, explosion_penalty)

    def _entropy_anomaly_penalty(self) -> float:
        if len(self.entropies) < self.window + 2:
            return 0.0
        recent = self.entropies[-(self.window + 2):]
        deltas = [recent[i] - recent[i - 1] for i in range(1, len(recent))]
        latest = deltas[-1]
        trend = sum(deltas[:-1]) / len(deltas[:-1])
        deviation = abs(latest - trend)
        scale = max(abs(trend), 1e-3)
        return max(0.0, min(1.0, (deviation / scale) * self.entropy_anomaly_norm))

    def observe(self, val_loss: float, train_loss: float,
               grad_norm: Optional[float] = None, entropy: Optional[float] = None) -> HealthSignals:
        """Call once per epoch, in order, with that epoch's real metrics."""
        self.val_losses.append(val_loss)
        self.train_losses.append(train_loss)
        if grad_norm is not None:
            self.grad_norms.append(grad_norm)
        if entropy is not None:
            self.entropies.append(entropy)

        p1 = self._val_loss_trend_penalty()
        p2 = self._overfitting_penalty()
        p3 = self._grad_instability_penalty() if grad_norm is not None else 0.0
        p4 = self._entropy_anomaly_penalty() if entropy is not None else 0.0

        penalties = {
            "val_loss_trend": p1, "overfitting": p2,
            "grad_instability": p3, "entropy_anomaly": p4,
        }
        health = 1.0 - (sum(penalties.values()) / len(penalties))
        dominant = max(penalties, key=penalties.get) if max(penalties.values()) > 0 else "none"
        is_warmup = len(self.val_losses) < self.window + 2

        return HealthSignals(
            val_loss_trend_penalty=p1, overfitting_penalty=p2,
            grad_instability_penalty=p3, entropy_anomaly_penalty=p4,
            health=health, dominant_cause=dominant, is_warmup=is_warmup,
        )
