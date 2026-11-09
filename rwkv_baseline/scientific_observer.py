# -*- coding: utf-8 -*-
"""
ScientificObserver -- passive, append-only journal of the Adaptive Training
Controller's decisions (2026-08-05, Phase 1 of ADAPTIVE_TRAINING_
CONTROLLER_TZ.md).

Purpose (partner's own framing): "Чому на 42 000 кроці Sentinel зменшив
вплив AQUA?" -- without a log, adaptive systems become unexplainable after
the fact. This class records every observation and decision, but performs
NO computation that feeds back into training (verified by
tests/test_adaptive_training_controller.py::test_observer_does_not_affect_
training_dynamics -- same seed, with/without an attached observer, must
give numerically identical val_loss trajectories).
"""
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


@dataclass
class ObservationRecord:
    epoch: int
    val_loss: float
    train_loss: float
    grad_norm: Optional[float]
    entropy: Optional[float]
    health: float
    dominant_cause: str
    alpha_before: float
    alpha_after: float
    action: str
    reason: str


@dataclass
class ScientificObserver:
    records: List[ObservationRecord] = field(default_factory=list, init=False)

    def record(self, epoch: int, val_loss: float, train_loss: float,
              grad_norm: Optional[float], entropy: Optional[float],
              health: float, dominant_cause: str,
              alpha_before: float, alpha_after: float,
              action: str, reason: str) -> None:
        self.records.append(ObservationRecord(
            epoch=epoch, val_loss=val_loss, train_loss=train_loss,
            grad_norm=grad_norm, entropy=entropy, health=health,
            dominant_cause=dominant_cause, alpha_before=alpha_before,
            alpha_after=alpha_after, action=action, reason=reason,
        ))

    def explain(self, epoch: int) -> Optional[str]:
        """Human-readable answer to 'why did alpha change at epoch N?'"""
        for r in self.records:
            if r.epoch == epoch:
                if r.action == "hold":
                    return f"epoch {epoch}: alpha held at {r.alpha_after:.3f} (health={r.health:.3f}, no dominant issue)"
                return (f"epoch {epoch}: alpha {r.action} {r.alpha_before:.3f}->{r.alpha_after:.3f} "
                       f"because {r.dominant_cause} was the dominant health penalty "
                       f"(health={r.health:.3f}). {r.reason}")
        return None

    def to_dict(self) -> dict:
        return {"records": [vars(r) for r in self.records]}

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
