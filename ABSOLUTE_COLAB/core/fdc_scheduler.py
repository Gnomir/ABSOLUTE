"""
Fractal Depth Curriculum (FDC) — Principled N-Annealing Scheduler
=================================================================
AMT Paper §6 (PATENT/Docs/amt/amt_paper.tex) — Definition 3, eq. (17)-(18).

Fractal depth (golden-ratio self-similarity):
    d(N) = ln(N) / ln(1 + phi),     phi = (1 + sqrt(5)) / 2

FDC target schedule at training progress p in [0, 1]:
    N*(p) = exp(p * d_max * ln(1 + phi))      => N*(0) = 1, N*(1) = N_max
    (algebraically N*(p) = N_max ** p — exponential growth, derived,
     not ad hoc; vs cosine bell N_max * (1 - cos(pi*p)) / 2)

4-phase AMT schedule (paper §5):
    Phase 0  WARM_START   p in [0.00, 0.05): tau = 0.5, delta_S = 0.3
    Phase 1  EXPLORATION  p in [0.05, 0.30): tau linear 0.5 -> 1.0
    Phase 2  EXPLOITATION p in [0.30, 0.80): tau = 1.0, N annealed via FDC
    Phase 3  CONVERGENCE  p in [0.80, 1.00]: N frozen at N_max,
                                             tau cosine 1.0 -> 2.5

Implementation choices (documented for the ETAP-3 paper revision):
    * N is annealed over phases 0-2 (progress rescaled p' = p / 0.8) so
      that N reaches N_max exactly when Phase 3 freezes it.
    * delta_S ramps 0.3 -> 0.5 linearly during Phase 1 and holds at 0.5
      (the paper specifies only the Phase-0 value 0.3).

NOTE (paper erratum, found in Session 191): Remark 2 of the current
draft states d(100) ~ 4.23 and d(10^6) ~ 11.3; the formula actually
gives d(100) = 4.785 and d(10^6) = 14.357 (ln(1+phi) = 0.962424).
This module is the ground truth.

Pure mathematics: stdlib `math` only. No numpy, no torch.

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026 (Session 191)
Classification: ULTRA-SECRET
"""

import math
from dataclasses import dataclass
from enum import IntEnum
from typing import Dict

PHI = (1.0 + math.sqrt(5.0)) / 2.0          # 1.6180339887...
LN_1_PLUS_PHI = math.log(1.0 + PHI)          # 0.9624236501...

# Phase boundaries (fractions of total training steps)
PHASE_BOUNDS = (0.05, 0.30, 0.80)

# tau schedule constants (paper §5)
TAU_WARM = 0.5
TAU_MAIN = 1.0
TAU_FINAL = 2.5

# delta_S (AQUA quorum filter threshold) constants
DELTA_S_WARM = 0.3
DELTA_S_MAIN = 0.5


class AMTPhase(IntEnum):
    WARM_START = 0
    EXPLORATION = 1
    EXPLOITATION = 2
    CONVERGENCE = 3


# ---------------------------------------------------------------------------
# Core formulas
# ---------------------------------------------------------------------------

def fractal_depth(N: float) -> float:
    """d(N) = ln(N) / ln(1 + phi)   (Definition 3, eq. 17). Requires N > 0."""
    if N <= 0:
        raise ValueError("N must be > 0")
    return math.log(N) / LN_1_PLUS_PHI


def fdc_target_N(p: float, N_max: float) -> float:
    """
    N*(p) = exp(p * d(N_max) * ln(1+phi))   (eq. 18).
    Guarantees N*(0) = 1 and N*(1) = N_max. p is clamped to [0, 1].
    """
    if N_max < 1:
        raise ValueError("N_max must be >= 1")
    p = min(max(p, 0.0), 1.0)
    d_max = fractal_depth(N_max) if N_max > 1 else 0.0
    return math.exp(p * d_max * LN_1_PLUS_PHI)


def cosine_target_N(p: float, N_max: float) -> float:
    """Standard cosine baseline: N(p) = N_max * (1 - cos(pi*p)) / 2."""
    p = min(max(p, 0.0), 1.0)
    return N_max * (1.0 - math.cos(math.pi * p)) / 2.0


# ---------------------------------------------------------------------------
# Phase machinery
# ---------------------------------------------------------------------------

def phase_of(p: float) -> AMTPhase:
    """AMT phase at training progress p in [0, 1]."""
    p = min(max(p, 0.0), 1.0)
    if p < PHASE_BOUNDS[0]:
        return AMTPhase.WARM_START
    if p < PHASE_BOUNDS[1]:
        return AMTPhase.EXPLORATION
    if p < PHASE_BOUNDS[2]:
        return AMTPhase.EXPLOITATION
    return AMTPhase.CONVERGENCE


def tau_schedule(p: float) -> float:
    """
    Direct temperature tau (doctrine convention: tau UP = sharper):
    0.5 (warm) -> linear to 1.0 (exploration) -> 1.0 (exploitation)
    -> cosine 1.0 -> 2.5 (convergence).
    """
    p = min(max(p, 0.0), 1.0)
    phase = phase_of(p)
    if phase is AMTPhase.WARM_START:
        return TAU_WARM
    if phase is AMTPhase.EXPLORATION:
        frac = (p - PHASE_BOUNDS[0]) / (PHASE_BOUNDS[1] - PHASE_BOUNDS[0])
        return TAU_WARM + frac * (TAU_MAIN - TAU_WARM)
    if phase is AMTPhase.EXPLOITATION:
        return TAU_MAIN
    frac = (p - PHASE_BOUNDS[2]) / (1.0 - PHASE_BOUNDS[2])
    return TAU_MAIN + (TAU_FINAL - TAU_MAIN) * (1.0 - math.cos(math.pi * frac)) / 2.0


def delta_s_schedule(p: float) -> float:
    """AQUA gradient-filter threshold: 0.3 warm, ramp to 0.5, hold."""
    p = min(max(p, 0.0), 1.0)
    phase = phase_of(p)
    if phase is AMTPhase.WARM_START:
        return DELTA_S_WARM
    if phase is AMTPhase.EXPLORATION:
        frac = (p - PHASE_BOUNDS[0]) / (PHASE_BOUNDS[1] - PHASE_BOUNDS[0])
        return DELTA_S_WARM + frac * (DELTA_S_MAIN - DELTA_S_WARM)
    return DELTA_S_MAIN


def n_schedule(p: float, N_max: float) -> float:
    """
    N annealed via FDC over phases 0-2 (p rescaled by the Phase-3
    boundary) and FROZEN at N_max during convergence (paper §5, item 4).
    """
    p = min(max(p, 0.0), 1.0)
    if p >= PHASE_BOUNDS[2]:
        return float(N_max)
    return fdc_target_N(p / PHASE_BOUNDS[2], N_max)


# ---------------------------------------------------------------------------
# Scheduler object
# ---------------------------------------------------------------------------

@dataclass
class FDCState:
    step: int
    progress: float
    phase: AMTPhase
    N: float
    tau: float
    delta_S: float
    depth: float


class FDCScheduler:
    """
    Fractal Depth Curriculum scheduler for AMT training.

    >>> sched = FDCScheduler(N_max=1024, total_steps=1000)
    >>> st = sched.state(0)        # N=1, tau=0.5, WARM_START
    >>> st = sched.state(1000)     # N=1024 (frozen), tau=2.5, CONVERGENCE
    """

    def __init__(self, N_max: float, total_steps: int):
        if total_steps < 1:
            raise ValueError("total_steps must be >= 1")
        self.N_max = float(N_max)
        self.total_steps = int(total_steps)

    def progress(self, step: int) -> float:
        return min(max(step / self.total_steps, 0.0), 1.0)

    def state(self, step: int) -> FDCState:
        p = self.progress(step)
        N = n_schedule(p, self.N_max)
        return FDCState(
            step=step,
            progress=p,
            phase=phase_of(p),
            N=N,
            tau=tau_schedule(p),
            delta_S=delta_s_schedule(p),
            depth=fractal_depth(N),
        )

    def as_dict(self, step: int) -> Dict[str, float]:
        st = self.state(step)
        return {
            "step": st.step,
            "progress": st.progress,
            "phase": int(st.phase),
            "N": st.N,
            "tau": st.tau,
            "delta_S": st.delta_S,
            "depth": st.depth,
        }
