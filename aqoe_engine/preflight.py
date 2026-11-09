# -*- coding: utf-8 -*-
"""
preflight.py — background pre-flight probe (Native-Core feedback signal).

The Zero-Trust Closed-Loop manifesto asks the frozen kernel, before each compute
series, to run a load probe and emit *recommended constraints* if the hardware
looks degraded — WITHOUT ever touching the mathematical invariants. This module
implements the honest, in-repo version of that probe.

What actually matters for safety
--------------------------------
The manifesto's real goal is: *never let data corrupted by a hardware anomaly
reach the AQOE signature / ledger.* The strongest, directly-testable signal for
that is **result determinism under load**: the analytical kernel is a pure O(1)
function, so for a fixed dimensionality ``n`` the probability ``P`` MUST be
byte-identical on every repetition. Any deviation is, by definition, a hardware
/ runtime anomaly (silent bit-flip, a non-deterministic math lib, a bad build) —
so a determinism mismatch is a *critical* pre-flight failure that blocks
execution ("відсікання до виконання").

Timing jitter (e.g. thermal throttling, bus/I/O pressure) is a *softer* signal:
it does not corrupt results, it only degrades throughput, so it produces an
operational recommendation to shrink the batch — never a change to the math.

HONESTY: this is a lightweight statistical probe, not a full hardware
diagnostic. It cannot read CPU temperature or SSD IOPS registers from portable
pure Python; it infers *symptoms* (result non-determinism, timing variance) and
reports measured numbers with their provenance. It never claims to detect a
cause it did not measure.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import statistics
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .golden import evaluate_amplitude

# Reference dimensionalities spanning every regime: EXACT / Golden / Mantissa
# Horizon / Certainty, so the probe exercises the whole dispatch surface.
DEFAULT_REFERENCE_DIMENSIONS: Tuple[int, ...] = (
    1, 7, 53, 54, 106, 107, 500, 1024, 10 ** 6,
)

DEFAULT_ITERATIONS = 5
# The batch size the kernel is measured at (see benchmark_results.json).
DEFAULT_BATCH_SIZE = 10_000
_BATCH_FLOOR = 64
# On sustained jitter the governor is advised to shrink the batch by this
# factor (operational knob only — never touches the amplitude math).
_THROTTLE_BACKOFF_DIVISOR = 4
# stdev/mean above which we flag throughput jitter (soft signal only).
JITTER_ALERT_RATIO = 0.5


@dataclass(frozen=True)
class ConstraintAdvice:
    """Operational (never mathematical) recommendations to the AI governor."""

    max_batch_size: int
    throttle_recommended: bool
    flags: List[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "max_batch_size": self.max_batch_size,
            "throttle_recommended": self.throttle_recommended,
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class PreflightReport:
    """Outcome of one pre-flight probe."""

    safe_to_execute: bool
    deterministic: bool
    anomaly_flags: List[str]
    advice: ConstraintAdvice
    metrics: Dict[str, float]

    def as_dict(self) -> dict:
        return {
            "safe_to_execute": self.safe_to_execute,
            "deterministic": self.deterministic,
            "anomaly_flags": list(self.anomaly_flags),
            "advice": self.advice.as_dict(),
            "metrics": dict(self.metrics),
        }


def _check_determinism(
    compute: Callable[[int], float],
    dimensions: Sequence[int],
    iterations: int,
) -> List[int]:
    """Return dimensions whose value changed across repetitions (should be none)."""
    unstable: List[int] = []
    for n in dimensions:
        seen = {compute(n) for _ in range(iterations)}
        if len(seen) != 1:
            unstable.append(n)
    return unstable


def run_preflight(
    dimensions: Sequence[int] = DEFAULT_REFERENCE_DIMENSIONS,
    *,
    compute: Optional[Callable[[int], float]] = None,
    iterations: int = DEFAULT_ITERATIONS,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> PreflightReport:
    """Probe the machine: result determinism (hard gate) + timing jitter (soft).

    Args:
        dimensions: reference ``n`` values exercised across all regimes.
        compute: the amplitude function under test; defaults to the frozen
            ``golden.evaluate_amplitude``. Injectable so the determinism gate is
            unit-testable against a deliberately non-deterministic function.
        iterations: repetitions per dimension.
        batch_size: nominal batch size to recommend throttling from.
    """
    fn = compute if compute is not None else evaluate_amplitude
    iterations = max(1, int(iterations))
    anomaly_flags: List[str] = []

    # ── Hard gate: determinism under load ──────────────────────────────────
    unstable = _check_determinism(fn, dimensions, iterations)
    deterministic = not unstable
    if not deterministic:
        anomaly_flags.append(
            "non_deterministic_results:" + ",".join(str(n) for n in unstable)
        )

    # ── Soft signal: wall-clock timing jitter ──────────────────────────────
    samples: List[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        for n in dimensions:
            fn(n)
        samples.append(time.perf_counter() - t0)
    mean = statistics.fmean(samples)
    jitter = (statistics.pstdev(samples) / mean) if mean > 0 else 0.0
    throttle = jitter > JITTER_ALERT_RATIO
    if throttle:
        anomaly_flags.append("timing_jitter")

    # ── Advice: operational only; never alters the amplitude math ───────────
    advised_batch = batch_size
    if throttle and deterministic:
        advised_batch = max(_BATCH_FLOOR, batch_size // _THROTTLE_BACKOFF_DIVISOR)
    advice = ConstraintAdvice(
        max_batch_size=advised_batch,
        throttle_recommended=throttle,
        flags=list(anomaly_flags),
    )

    return PreflightReport(
        # A non-deterministic kernel is never safe to execute against, regardless
        # of timing; jitter alone is safe (results are still correct, just slower).
        safe_to_execute=deterministic,
        deterministic=deterministic,
        anomaly_flags=anomaly_flags,
        advice=advice,
        metrics={
            "iterations": float(iterations),
            "mean_loop_seconds": mean,
            "jitter_ratio": jitter,
            "reference_dimensions": float(len(list(dimensions))),
        },
    )


__all__ = [
    "DEFAULT_REFERENCE_DIMENSIONS",
    "DEFAULT_ITERATIONS",
    "DEFAULT_BATCH_SIZE",
    "JITTER_ALERT_RATIO",
    "ConstraintAdvice",
    "PreflightReport",
    "run_preflight",
]
