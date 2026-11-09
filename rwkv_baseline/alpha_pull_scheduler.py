# -*- coding: utf-8 -*-
"""
AlphaPullScheduler -- soft transition for AdaptiveTrainingController's
alpha decisions (2026-08-05). Same PATTERN as core/plateau_n_annealing_
curriculum.py::AdaptivePullScheduler (react to the real measured shock,
don't trust a fixed step size), adapted to the actual quantity being
interpolated: alpha is already a bounded [0,1] LINEAR blend weight (not an
exponentially-scaled quantity like theta), so this uses linear
interpolation, not log-space -- reusing the pattern, not copying the space.

Motivation (found live this session, ADAPTIVE_TRAINING_CONTROLLER_TZ.md
§8-9): AdaptiveTrainingController's instant 0.15 alpha step, despite being
much gentler than N-Annealing's discrete n_qubits+1 jump, still measurably
destabilized training -- the real 15-epoch run scored WORSE (val_loss=
1.6646) than every fixed alpha tried (best: plain RWKV's effective alpha=0
at 1.6268). This spreads each alpha change over pull_epochs epochs instead
of one, and slows itself down further if the actual val_loss shocks --
mirroring AdaptivePullScheduler exactly, just in linear space.
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AlphaPullScheduler:
    shock_threshold: float = 0.10
    min_step_fraction: float = 1.0 / 8
    max_epochs_in_pull: int = 8

    start_alpha: Optional[float] = field(default=None, init=False)
    target_alpha: Optional[float] = field(default=None, init=False)
    current_blend: float = field(default=0.0, init=False)
    step_size: float = field(default=0.5, init=False)
    pre_pull_val_loss: Optional[float] = field(default=None, init=False)
    epochs_in_pull: int = field(default=0, init=False)
    active: bool = field(default=False, init=False)
    slowdowns_applied: int = field(default=0, init=False)

    def start(self, from_alpha: float, target_alpha: float, pre_pull_val_loss: float,
              initial_pull_epochs: int = 2) -> None:
        self.start_alpha = from_alpha
        self.target_alpha = target_alpha
        self.current_blend = 0.0
        self.step_size = 1.0 / max(1, initial_pull_epochs)
        self.pre_pull_val_loss = pre_pull_val_loss
        self.epochs_in_pull = 0
        self.slowdowns_applied = 0
        self.active = True

    def next_alpha(self) -> float:
        """Call once per epoch, BEFORE training, only while .active is True.
        Returns the alpha to use this epoch (linear interpolation between
        start_alpha and target_alpha). Sets .active=False once blend
        reaches 1.0 (this same call)."""
        self.epochs_in_pull += 1
        if self.epochs_in_pull >= self.max_epochs_in_pull:
            self.current_blend = 1.0
        else:
            self.current_blend = min(1.0, self.current_blend + self.step_size)
        alpha = self.start_alpha + (self.target_alpha - self.start_alpha) * self.current_blend
        if self.current_blend >= 1.0:
            self.active = False
        return alpha

    def report_val_loss(self, val_loss: float) -> None:
        """Call once per epoch, AFTER training + val_loss computed, IFF the
        scheduler was active at the top of this same epoch."""
        if not self.pre_pull_val_loss:
            return
        relative_shock = (val_loss - self.pre_pull_val_loss) / self.pre_pull_val_loss
        if relative_shock > self.shock_threshold:
            self.step_size = max(self.step_size / 2.0, self.min_step_fraction)
            self.slowdowns_applied += 1
