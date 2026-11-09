# -*- coding: utf-8 -*-
"""
AdaptiveTrainingController -- Phase 1 of ADAPTIVE_TRAINING_CONTROLLER_TZ.md
(2026-08-05). Combines HealthScoreCalculator (multi-signal diagnosis) with
a rule-based BlendPolicyController (Health -> new alpha), and optionally
logs every decision to a ScientificObserver.

Two-tier separation (partner's explicit request): HealthScoreCalculator
answers "is something wrong, and what" (WHEN); this controller's policy
answers "how much should alpha move" (HOW MUCH). Kept as two classes
(health_score.py + this file) rather than one, so each can be tested and
reasoned about independently.

Policy is deliberately rule-based, not learned (see TZ §3/H3): a bandit or
RL policy would need far more observations than one 15-epoch run provides
to learn anything real -- building one now would fabricate the appearance
of "self-learning" without the data to back it.
"""
from dataclasses import dataclass, field
from typing import Optional

from health_score import HealthScoreCalculator, HealthSignals
from scientific_observer import ScientificObserver


@dataclass
class AdaptiveTrainingController:
    initial_alpha: float = 1.0
    step: float = 0.15
    min_alpha: float = 0.0
    max_alpha: float = 1.0
    health_low: float = 0.6   # below this -> back off toward plain RWKV
    health_high: float = 0.9  # above this -> lean further into AQUA

    calculator: HealthScoreCalculator = field(default_factory=HealthScoreCalculator)
    observer: Optional[ScientificObserver] = None

    alpha: float = field(init=False)
    _epoch: int = field(default=0, init=False)

    def __post_init__(self):
        self.alpha = self.initial_alpha

    def observe(self, val_loss: float, train_loss: float,
               grad_norm: Optional[float] = None, entropy: Optional[float] = None) -> float:
        """Call once per epoch, in order. Returns the (possibly updated)
        alpha to use for the NEXT epoch."""
        self._epoch += 1
        signals: HealthSignals = self.calculator.observe(val_loss, train_loss, grad_norm, entropy)

        alpha_before = self.alpha
        if signals.is_warmup:
            # Not enough history yet for any signal to mean anything --
            # health=1.0 here is "nothing to judge," not "training is
            # excellent." Fixed 2026-08-05 (TZ §8, defect #1): previously
            # this fell into the health>health_high branch and fired a
            # spurious "increase" on epoch 1 of the real run.
            action = "hold"
            reason = f"warmup -- insufficient history for a real signal (health={signals.health:.3f} uninformative)"
        elif signals.health < self.health_low:
            self.alpha = max(self.min_alpha, self.alpha - self.step)
            action = "decrease"
            reason = (f"health {signals.health:.3f} below threshold {self.health_low} "
                     f"(dominant: {signals.dominant_cause})")
        elif signals.health > self.health_high:
            self.alpha = min(self.max_alpha, self.alpha + self.step)
            action = "increase"
            reason = f"health {signals.health:.3f} above threshold {self.health_high} -- training stable"
        else:
            action = "hold"
            reason = f"health {signals.health:.3f} within normal range [{self.health_low}, {self.health_high}]"

        if self.observer is not None:
            self.observer.record(
                epoch=self._epoch, val_loss=val_loss, train_loss=train_loss,
                grad_norm=grad_norm, entropy=entropy, health=signals.health,
                dominant_cause=signals.dominant_cause, alpha_before=alpha_before,
                alpha_after=self.alpha, action=action, reason=reason,
            )

        return self.alpha
