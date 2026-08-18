# -*- coding: utf-8 -*-
"""
Plateau-triggered N-Annealing curriculum controller.

Motivation (2026-08-04, partner's own proposal, explicitly framed as a
hypothesis to test, not a proven method): a discrete, externally-driven
alternative to the continuous gradient-learned N in AQUALongContextTrainer
(ABSOLUTE_COLAB/core/aqua_lm_trainer.py). The idea, in the partner's words:
train quietly, detect a real breakthrough in validation loss, let the model
consolidate what it just learned for a few epochs, THEN grow the model's
attention resolution ("add 1 qubit") and see if it keeps progressing; if
growth stalls, grow again.

This module implements only the CURRICULUM/state-machine logic (when to
grow, when to hold). It does not touch model weights directly -- the caller
is expected to call GroverProjectionLayer.set_n_qubits()/NanoAQUAModel.
set_n_qubits() (core/grover_attention.py, core/nano_aqua_model.py) when this
controller's state_report() says an expansion just happened. Those two
methods are what makes "N" actually reach the model's real attention
computation -- see their docstrings; without them, changing a curriculum's
own N-tracking variable would be purely decorative.

Breakthrough definition (a deliberate, documented choice, not a magic
number): a relative validation-loss drop that is a statistical OUTLIER
relative to the recent rolling trend, not simply any improving epoch (which
would fire almost every epoch and make "breakthrough" meaningless):

    delta_e = (val_loss[e-1] - val_loss[e]) / val_loss[e-1]
    breakthrough(e) := delta_e > mean(delta[e-K:e]) + z * std(delta[e-K:e])

with K=5 (rolling window) and z=1.5 (outlier strictness) as documented,
overridable defaults.
"""
from dataclasses import dataclass, field
from enum import Enum
from statistics import mean, pstdev
from typing import List, Optional


@dataclass
class AdaptivePullScheduler:
    """
    Reactive, adaptive version of the fixed pull_epochs=2 soft-pull used by
    scripts/train_aqua_plateau_curriculum.py / ABSOLUTE_COLAB/benchmarks/
    aqua_plateau_curriculum_gpu.py.

    Motivation (2026-08-04, partner's own follow-up after a real GPU run):
    a fixed pull_epochs=2 softened the CPU-measured shock down to +1.0% (see
    docs/reports/AQUA_TRAINING_JOURNAL.md's "Повторний прогін з м'яким pull"
    section), but the SAME fixed schedule produced a +42.6% shock on a real
    Tesla T4 run where the model had already converged much further before
    the first expansion (val_loss=1.7834 vs the CPU run's 2.2477 at the same
    epoch 11). The two runs' shock severity did not scale with anything this
    module could see in advance -- there is no validated formula mapping
    "how converged is the model" to "how many epochs the pull needs". Rather
    than guess one, this scheduler REACTS to the actual measured disruption:
    it starts at the same pace as before (step_size = 1/pull_epochs) but,
    after seeing the real post-step val_loss, halves its own pace whenever
    the relative val_loss increase versus the pre-pull baseline exceeds
    shock_threshold -- repeatedly, if needed, down to min_step_fraction.
    max_epochs_in_pull is a hard cap (not a target) so a pathological case
    can't consume the whole remaining epoch budget on one expansion; it
    forces blend=1.0 once reached, accepting whatever shock remains.

    Usage (one instance per curriculum session, reused across all
    expansions -- call start() again on each new expansion):
        scheduler = AdaptivePullScheduler()
        ...
        was_active = scheduler.active
        if scheduler.active:
            blend = scheduler.next_blend()
            model.pull_n_qubits_toward(scheduler.target_n_qubits, blend)
        # ... train the epoch, compute val_loss ...
        if was_active:
            scheduler.report_val_loss(val_loss)
        if curriculum.just_expanded:
            scheduler.start(curriculum.current_n_qubits, pre_pull_val_loss=val_loss,
                             initial_pull_epochs=2)
    """

    shock_threshold: float = 0.10
    min_step_fraction: float = 1.0 / 8
    max_epochs_in_pull: int = 8

    target_n_qubits: Optional[int] = field(default=None, init=False)
    current_blend: float = field(default=0.0, init=False)
    step_size: float = field(default=0.5, init=False)
    pre_pull_val_loss: Optional[float] = field(default=None, init=False)
    epochs_in_pull: int = field(default=0, init=False)
    active: bool = field(default=False, init=False)
    slowdowns_applied: int = field(default=0, init=False)

    def start(self, target_n_qubits: int, pre_pull_val_loss: float,
              initial_pull_epochs: int = 2) -> None:
        self.target_n_qubits = target_n_qubits
        self.current_blend = 0.0
        self.step_size = 1.0 / max(1, initial_pull_epochs)
        self.pre_pull_val_loss = pre_pull_val_loss
        self.epochs_in_pull = 0
        self.slowdowns_applied = 0
        self.active = True

    def next_blend(self) -> float:
        """Call once per epoch, BEFORE training, only while .active is True.
        Returns the blend to pass to model.pull_n_qubits_toward() this
        epoch. Sets .active = False once blend reaches 1.0 (this same
        call)."""
        self.epochs_in_pull += 1
        if self.epochs_in_pull >= self.max_epochs_in_pull:
            self.current_blend = 1.0
        else:
            self.current_blend = min(1.0, self.current_blend + self.step_size)
        if self.current_blend >= 1.0:
            self.active = False
        return self.current_blend

    def report_val_loss(self, val_loss: float) -> None:
        """Call once per epoch, AFTER training + val_loss is computed, IFF
        the scheduler was active at the top of this same epoch (i.e.
        next_blend() was called this epoch). Detects a shock relative to the
        pre-pull baseline and halves the pace for subsequent steps if so."""
        if not self.pre_pull_val_loss:
            return
        relative_shock = (val_loss - self.pre_pull_val_loss) / self.pre_pull_val_loss
        if relative_shock > self.shock_threshold:
            self.step_size = max(self.step_size / 2.0, self.min_step_fraction)
            self.slowdowns_applied += 1

    def to_state_dict(self) -> dict:
        return {
            "shock_threshold": self.shock_threshold,
            "min_step_fraction": self.min_step_fraction,
            "max_epochs_in_pull": self.max_epochs_in_pull,
            "target_n_qubits": self.target_n_qubits,
            "current_blend": self.current_blend,
            "step_size": self.step_size,
            "pre_pull_val_loss": self.pre_pull_val_loss,
            "epochs_in_pull": self.epochs_in_pull,
            "active": self.active,
            "slowdowns_applied": self.slowdowns_applied,
        }

    @classmethod
    def from_state_dict(cls, state: dict) -> "AdaptivePullScheduler":
        sched = cls(
            shock_threshold=state["shock_threshold"],
            min_step_fraction=state["min_step_fraction"],
            max_epochs_in_pull=state["max_epochs_in_pull"],
        )
        sched.target_n_qubits = state["target_n_qubits"]
        sched.current_blend = state["current_blend"]
        sched.step_size = state["step_size"]
        sched.pre_pull_val_loss = state["pre_pull_val_loss"]
        sched.epochs_in_pull = state["epochs_in_pull"]
        sched.active = state["active"]
        sched.slowdowns_applied = state["slowdowns_applied"]
        return sched


class CurriculumPhase(str, Enum):
    QUIET = "quiet"
    CONSOLIDATING = "consolidating"
    OBSERVING_EXPANSION = "observing_expansion"


@dataclass
class EpochRecord:
    epoch: int
    val_loss: float
    delta: Optional[float]
    is_breakthrough: bool
    phase_before: CurriculumPhase
    phase_after: CurriculumPhase
    n_qubits: int
    expanded_this_epoch: bool


@dataclass
class PlateauTriggeredCurriculum:
    """
    Stateful controller: call record_epoch(val_loss) once per epoch, in
    order. Read .just_expanded / .current_n_qubits / .phase after each call
    to know whether the caller should invoke set_n_qubits() on the real
    model before the next epoch.
    """

    initial_n_qubits: int
    consolidation_epochs: int = 3
    observation_epochs: int = 3
    quiet_epochs_default: int = 10
    rolling_window: int = 5
    breakthrough_z: float = 1.5
    expansion_step: int = 1

    # -- internal state (not constructor args) --
    _val_losses: List[float] = field(default_factory=list, init=False)
    _deltas: List[float] = field(default_factory=list, init=False)
    _phase: CurriculumPhase = field(default=CurriculumPhase.QUIET, init=False)
    _n_qubits: int = field(default=0, init=False)
    _phase_epoch_counter: int = field(default=0, init=False)
    _any_breakthrough_ever: bool = field(default=False, init=False)
    _just_expanded: bool = field(default=False, init=False)
    history: List[EpochRecord] = field(default_factory=list, init=False)

    def __post_init__(self):
        self._n_qubits = self.initial_n_qubits

    @property
    def current_n_qubits(self) -> int:
        return self._n_qubits

    @property
    def phase(self) -> CurriculumPhase:
        return self._phase

    @property
    def just_expanded(self) -> bool:
        """True only immediately after the most recent record_epoch() call
        that triggered an expansion -- tells the caller to push the new
        n_qubits into the real model before the next epoch's forward pass."""
        return self._just_expanded

    def _compute_delta(self) -> Optional[float]:
        if len(self._val_losses) < 2:
            return None
        prev, curr = self._val_losses[-2], self._val_losses[-1]
        if prev == 0:
            return None
        return (prev - curr) / prev

    def _is_breakthrough(self, delta: Optional[float]) -> bool:
        if delta is None:
            return False
        window = self._deltas[-(self.rolling_window + 1):-1]
        if len(window) < self.rolling_window:
            return False  # not enough history yet for a meaningful z-score
        window_mean = mean(window)
        window_std = pstdev(window)
        threshold = window_mean + self.breakthrough_z * window_std
        return delta > threshold

    def _expand(self) -> None:
        self._n_qubits += self.expansion_step
        self._just_expanded = True

    def record_epoch(self, val_loss: float) -> EpochRecord:
        """Advance the curriculum by one epoch. Must be called exactly once
        per epoch, in epoch order, with that epoch's real validation loss."""
        self._just_expanded = False
        epoch = len(self._val_losses) + 1
        phase_before = self._phase

        self._val_losses.append(val_loss)
        delta = self._compute_delta()
        if delta is not None:
            self._deltas.append(delta)
        breakthrough = self._is_breakthrough(delta)
        if breakthrough:
            self._any_breakthrough_ever = True

        if self._phase == CurriculumPhase.QUIET:
            if breakthrough:
                self._phase = CurriculumPhase.CONSOLIDATING
                self._phase_epoch_counter = 0
            elif epoch > self.quiet_epochs_default:
                # Strictly greater-than, not >=: gives quiet_epochs_default
                # epochs a real chance to produce a natural breakthrough
                # (checked in the `if breakthrough` branch above, which
                # always takes priority within the same epoch) before this
                # fallback forces one -- verified against the partner's own
                # example (natural breakthrough at epoch 11 with
                # quiet_epochs_default=10) during this module's own tests;
                # an earlier `>=` draft fired the fallback at epoch 10 and
                # pre-empted that epoch 11 breakthrough by one epoch.
                # No breakthrough ever detected within the quiet window --
                # don't idle for the rest of the epoch budget; expand anyway.
                self._expand()
                self._phase = CurriculumPhase.OBSERVING_EXPANSION
                self._phase_epoch_counter = 0

        elif self._phase == CurriculumPhase.CONSOLIDATING:
            self._phase_epoch_counter += 1
            if self._phase_epoch_counter >= self.consolidation_epochs:
                self._expand()
                self._phase = CurriculumPhase.OBSERVING_EXPANSION
                self._phase_epoch_counter = 0

        elif self._phase == CurriculumPhase.OBSERVING_EXPANSION:
            if breakthrough:
                self._phase = CurriculumPhase.CONSOLIDATING
                self._phase_epoch_counter = 0
            else:
                self._phase_epoch_counter += 1
                if self._phase_epoch_counter >= self.observation_epochs:
                    self._expand()
                    self._phase_epoch_counter = 0
                    # stays in OBSERVING_EXPANSION -- next window watches
                    # for a breakthrough off the new N

        record = EpochRecord(
            epoch=epoch, val_loss=val_loss, delta=delta,
            is_breakthrough=breakthrough, phase_before=phase_before,
            phase_after=self._phase, n_qubits=self._n_qubits,
            expanded_this_epoch=self._just_expanded,
        )
        self.history.append(record)
        return record

    def state_report(self) -> dict:
        last = self.history[-1] if self.history else None
        return {
            "epoch": last.epoch if last else 0,
            "phase": self._phase.value,
            "n_qubits": self._n_qubits,
            "val_loss": last.val_loss if last else None,
            "delta": last.delta if last else None,
            "just_expanded": self._just_expanded,
            "any_breakthrough_ever": self._any_breakthrough_ever,
            "total_expansions": sum(1 for r in self.history if r.expanded_this_epoch),
        }

    def to_state_dict(self) -> dict:
        """Explicit, checkpoint-safe serialization (2026-08-04, added for
        Colab GPU runs -- Colab sessions can be cut mid-run when the GPU
        quota is exhausted, per ABSOLUTE_COLAB/COLAB_INSTRUCTIONS.md's own
        documented incident; resuming needs the curriculum's phase/counters
        restored exactly, not just the model weights). Plain dict of
        JSON/torch.save-safe primitives, not a raw pickle of self, so it
        survives minor code changes to this class between save and resume."""
        return {
            "initial_n_qubits": self.initial_n_qubits,
            "consolidation_epochs": self.consolidation_epochs,
            "observation_epochs": self.observation_epochs,
            "quiet_epochs_default": self.quiet_epochs_default,
            "rolling_window": self.rolling_window,
            "breakthrough_z": self.breakthrough_z,
            "expansion_step": self.expansion_step,
            "val_losses": list(self._val_losses),
            "deltas": list(self._deltas),
            "phase": self._phase.value,
            "n_qubits": self._n_qubits,
            "phase_epoch_counter": self._phase_epoch_counter,
            "any_breakthrough_ever": self._any_breakthrough_ever,
            "history": [vars(r) | {"phase_before": r.phase_before.value,
                                    "phase_after": r.phase_after.value}
                        for r in self.history],
        }

    @classmethod
    def from_state_dict(cls, state: dict) -> "PlateauTriggeredCurriculum":
        curr = cls(
            initial_n_qubits=state["initial_n_qubits"],
            consolidation_epochs=state["consolidation_epochs"],
            observation_epochs=state["observation_epochs"],
            quiet_epochs_default=state["quiet_epochs_default"],
            rolling_window=state["rolling_window"],
            breakthrough_z=state["breakthrough_z"],
            expansion_step=state["expansion_step"],
        )
        curr._val_losses = list(state["val_losses"])
        curr._deltas = list(state["deltas"])
        curr._phase = CurriculumPhase(state["phase"])
        curr._n_qubits = state["n_qubits"]
        curr._phase_epoch_counter = state["phase_epoch_counter"]
        curr._any_breakthrough_ever = state["any_breakthrough_ever"]
        curr.history = [
            EpochRecord(
                epoch=h["epoch"], val_loss=h["val_loss"], delta=h["delta"],
                is_breakthrough=h["is_breakthrough"],
                phase_before=CurriculumPhase(h["phase_before"]),
                phase_after=CurriculumPhase(h["phase_after"]),
                n_qubits=h["n_qubits"],
                expanded_this_epoch=h["expanded_this_epoch"],
            )
            for h in state["history"]
        ]
        return curr
