# -*- coding: utf-8 -*-
"""
TrainingHealthSentinel -- autonomous, in-process training corrector
(2026-08-05, partner's explicit request: "інтегрувати сентінел, який буде
коригувати навчання в самому процесі, не залежно" -- a sentinel that
corrects training DURING the process itself, independently).

Context: two real, honest attempts to improve RWKV with our own AQUA
mechanisms both UNDERPERFORMED plain RWKV (AQUAGatedRWKV: val_loss=1.6309
vs plain 1.6268; AQUAPhaseKeyRWKV: 1.6400, worse still -- see rwkv_baseline/
README.md). Rather than hand-pick a fixed blend of "how much AQUA to use"
(which would just be another guessed hyperparameter, the same mistake the
fixed pull_epochs=2 made for N-Annealing before AdaptivePullScheduler),
this sentinel autonomously adjusts a blend weight `alpha` in [0,1] between
plain RWKV behavior (alpha=0) and the full AQUA-modified behavior (alpha=1)
based on the ACTUAL measured val_loss trend during training -- no external
reference trajectory, no hand-tuned schedule, purely self-referential
(comparable in spirit to core/plateau_n_annealing_curriculum.py::
AdaptivePullScheduler's "react to the real signal, don't trust a fixed
plan" principle).

Independence, concretely: the sentinel never compares against another run's
known val_loss (that would be "cheating" -- not independent). It only looks
at ITS OWN val_loss history, epoch over epoch, and asks: is the AQUA
modification's blend level correlated with degrading improvement lately? If
recent improvement has stalled/reversed relative to the established trend,
back off toward plain RWKV (alpha down). If improvement is keeping pace or
accelerating, lean further into the AQUA modification (alpha up).
"""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TrainingHealthSentinel:
    initial_alpha: float = 0.5
    window: int = 3
    step: float = 0.15
    min_alpha: float = 0.0
    max_alpha: float = 1.0
    # a degrade is flagged when this epoch's improvement is more than
    # `margin` WORSE than the recent average improvement (both as relative
    # fractions of val_loss, not raw deltas, so the threshold is scale-free
    # across different loss magnitudes)
    margin: float = 0.02

    alpha: float = field(init=False)
    val_losses: List[float] = field(default_factory=list, init=False)
    alpha_history: List[float] = field(default_factory=list, init=False)
    action_history: List[str] = field(default_factory=list, init=False)

    def __post_init__(self):
        self.alpha = self.initial_alpha

    def _relative_improvement(self, prev: float, curr: float) -> float:
        if prev == 0:
            return 0.0
        return (prev - curr) / prev

    def observe(self, val_loss: float) -> float:
        """Call once per epoch, in order, with that epoch's real val_loss.
        Returns the (possibly updated) alpha to use for the NEXT epoch."""
        self.val_losses.append(val_loss)

        if len(self.val_losses) < self.window + 2:
            # not enough history yet to compare a trend -- hold steady
            self.alpha_history.append(self.alpha)
            self.action_history.append("hold(warmup)")
            return self.alpha

        # relative improvement for each of the last (window+1) epoch-pairs
        recent = self.val_losses[-(self.window + 2):]
        improvements = [
            self._relative_improvement(recent[i - 1], recent[i])
            for i in range(1, len(recent))
        ]
        latest = improvements[-1]
        trend = sum(improvements[:-1]) / len(improvements[:-1])

        if latest < trend - self.margin:
            # this epoch improved notably less than the recent trend (or
            # got worse) -- back off toward plain RWKV
            self.alpha = max(self.min_alpha, self.alpha - self.step)
            self.action_history.append("decrease")
        elif latest > trend + self.margin:
            # improving faster than the recent trend -- lean further into
            # the AQUA modification
            self.alpha = min(self.max_alpha, self.alpha + self.step)
            self.action_history.append("increase")
        else:
            self.action_history.append("hold")

        self.alpha_history.append(self.alpha)
        return self.alpha

    def state_report(self) -> dict:
        return {
            "alpha": self.alpha,
            "epochs_observed": len(self.val_losses),
            "alpha_history": list(self.alpha_history),
            "action_history": list(self.action_history),
        }
