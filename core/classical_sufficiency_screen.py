# -*- coding: utf-8 -*-
"""Classical Sufficiency Screen — how much cheap classical search does this
QUBO instance actually need?

WHAT THIS IS
    A measurement, not an index. It runs N independent randomised 1-opt
    descents on the caller's own matrix and reports what they found: the best
    energy, how often the descents landed on it, how many distinct local optima
    they hit, how deceptive the landscape was, and how many restarts a 99%
    confidence of re-finding that basin would take — with the measured cost of
    one restart on the current machine, so the answer is a wall-clock number.

WHY A MEASUREMENT AND NOT AN INDEX
    `core/entanglement_necessity_oracle.py` computes an index (ENI) from the
    matrix alone and emits a verdict ("quantum_beneficial"). ISS-087/ISS-088
    measured that index against observed difficulty over 238 instances with the
    global optimum known by exhaustive enumeration:

      * ENI's correlation with observed hardness is |rho| <= 0.18 pooled and
        0.164 within-family; the sign flips between problem sizes.
      * Of twelve candidate predictors, NO quantity computable from Q alone
        survived a within-family + leave-one-family-out check. Two survivors
        (distinct local optima, deceptiveness) are themselves measurements of
        local search.

    The conclusion was that there is no shortcut: to know whether classical
    search suffices, run classical search. This module is that conclusion
    turned into a tool. Full study, tables and caveats:
    `experiments/eni_validation/README.md`.

WHAT THIS IS NOT
    * Not a statement that `best_energy` is the global optimum. It is the best
      value these restarts found. `optimum_confidence` says how much the
      evidence supports it and nothing stronger.
    * Not a quantum-advantage verdict. It does not estimate what any quantum
      device would do, and it emits no "needs quantum" classification.
    * Not a hardness measure for branch & bound or for commercial exact
      solvers. It measures the sufficiency of randomised 1-opt local search.
      ISS-088 measured the two to behave differently on the same instances.

Dependencies: numpy only. Never imports from api/ or any domain module
(`docs/ARCHITECTURE.md` core independence contract).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import numpy as np

__all__ = [
    "SufficiencyReport",
    "screen_qubo",
    "DEFAULT_RESTARTS",
    "DISCLAIMER",
    "DISCLAIMER_ID",
    "CONFIDENCE_CODES",
    "NOTE_CODES",
]

DEFAULT_RESTARTS = 300

DISCLAIMER = (
    "Measures the sufficiency of randomised 1-opt local search on the matrix "
    "supplied. best_energy is the best value these restarts found, not a "
    "proven global optimum. Not a quantum-advantage assessment and not a "
    "hardness measure for branch-and-bound or commercial exact solvers."
)

# Identity of the English prose above. A client that renders the disclaimer in
# another language keys its translation on this id and falls back to the raw
# English when it does not recognise it, so an untranslated edit degrades to
# "shown in English" instead of "silently shows the old meaning".
# tests/unit/test_classical_sufficiency_screen.py pins a checksum of DISCLAIMER
# to this id: editing the text without bumping both is what the test catches.
DISCLAIMER_ID = "sufficiency-screen-v1"

# Machine-readable identity of each conditional sentence the screen emits.
# The sentences themselves are English prose; a UI in another language cannot
# translate them by matching on their words without re-encoding the condition
# that produced them -- a second hand-maintained copy of a rule, which is the
# defect class session 246 catalogued (ISS-064, ISS-071). The code travels with
# the sentence instead, so the condition stays in exactly one place: here.
CONFIDENCE_CODES = (
    "enumerated",   # n <= 2: the restarts enumerate the whole space
    "converged",    # >=50% of restarts agreed, across few distinct optima
    "partial",      # >=5% of restarts reached the best value
    "sparse",       # <5% reached it -- the warning label
)

NOTE_CODES = (
    "space_enumerated",     # n <= 2
    "single_basin",         # every restart ended at the same value
    "distinct_at_ceiling",  # distinct optima == restarts: a LOWER bound
    "hit_once",             # best value reached exactly once
)

# Tolerance for calling two energies the same basin value. Relative to the
# energy scale, so it survives badly scaled matrices.
_REL_TOL = 1e-9


@dataclass
class SufficiencyReport:
    """Everything the screen measured. No verdict field, by design."""

    n_vars: int
    restarts: int

    # --- what was found
    best_energy: float
    best_solution: List[int]
    hit_fraction: float            # share of restarts that reached best_energy
    distinct_local_optima: int
    deceptiveness: float           # (mean local optimum - best) / scale

    # --- what it would cost to rely on local search
    expected_restarts: float       # 1 / hit_fraction
    restarts_for_99pct: int        # restarts for a 99% chance of the basin
    ms_per_restart: float
    projected_ms_for_99pct: float

    # --- how much to trust best_energy
    optimum_confidence: str        # "weak" | "moderate" | "strong"
    confidence_basis: str
    confidence_code: str           # one of CONFIDENCE_CODES

    elapsed_ms: float
    hits: int                      # restarts that reached best_energy
    disclaimer: str = DISCLAIMER
    disclaimer_id: str = DISCLAIMER_ID
    notes: List[str] = field(default_factory=list)
    note_codes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d["best_solution"] = list(self.best_solution)
        d["notes"] = list(self.notes)
        d["note_codes"] = list(self.note_codes)
        return d

    def summary(self) -> str:
        """One human-readable line, the form a client would be shown."""
        return (
            f"best {self.best_energy:.6f} · reached by "
            f"{self.hit_fraction * 100:.1f}% of {self.restarts} restarts · "
            f"{self.distinct_local_optima} distinct local optima · "
            f"~{self.restarts_for_99pct} restarts for 99% "
            f"(~{self.projected_ms_for_99pct:.1f} ms here) · "
            f"optimum confidence: {self.optimum_confidence}"
        )


def _as_matrix(Q: Sequence[Sequence[float]], n: Optional[int]) -> np.ndarray:
    Qa = np.asarray(Q, dtype=np.float64)
    if Qa.ndim != 2 or Qa.shape[0] != Qa.shape[1]:
        raise ValueError(f"Q must be a square 2-D matrix, got shape {Qa.shape}")
    if n is not None and n != Qa.shape[0]:
        raise ValueError(f"n={n} does not match Q of shape {Qa.shape}")
    if not np.all(np.isfinite(Qa)):
        raise ValueError("Q contains NaN or infinity")
    return Qa


def _descend(Qa: np.ndarray, S: np.ndarray, h: np.ndarray,
             x: np.ndarray, max_flips: int) -> float:
    """Steepest-descent 1-opt to a local optimum, in place on x.

    The flip gain of variable i is
        delta_i = (1 - 2 x_i) * (Q_ii + sum_{j != i} (Q_ij + Q_ji) x_j)
    which is exactly the change in x^T Q x when x_i flips, so the incremental
    update is exact rather than an approximation of the full re-evaluation.
    """
    Sx = S @ x
    for _ in range(max_flips):
        delta = (1.0 - 2.0 * x) * (h + Sx)
        i = int(np.argmin(delta))
        if delta[i] >= -1e-12:
            break
        x[i] = 1.0 - x[i]
        Sx += S[:, i] * (1.0 if x[i] > 0.5 else -1.0)
    return float(x @ Qa @ x)


def screen_qubo(Q: Sequence[Sequence[float]],
                n: Optional[int] = None,
                restarts: int = DEFAULT_RESTARTS,
                seed: int = 0,
                max_flips_per_restart: Optional[int] = None) -> SufficiencyReport:
    """Run the screen on a QUBO matrix and report what local search needed.

    Args:
        Q: n x n QUBO cost matrix. Minimisation of x^T Q x over x in {0,1}^n.
        n: optional size check; must equal len(Q) if given.
        restarts: independent randomised descents. 300 is the studied default.
        seed: fixes the restarts, so the report is reproducible.
        max_flips_per_restart: safety bound on one descent; defaults to 20*n.

    Returns:
        SufficiencyReport. Carries no verdict and no quantum classification.
    """
    t0 = time.perf_counter()
    Qa = _as_matrix(Q, n)
    nv = Qa.shape[0]
    if nv == 0:
        raise ValueError("Q is empty")
    if restarts < 1:
        raise ValueError(f"restarts must be >= 1, got {restarts}")
    cap = max_flips_per_restart if max_flips_per_restart is not None else 20 * nv

    S = Qa + Qa.T
    np.fill_diagonal(S, 0.0)
    h = np.diag(Qa).astype(np.float64).copy()

    rng = np.random.default_rng(seed)
    energies = np.empty(restarts, dtype=np.float64)
    best_energy = math.inf
    best_solution: np.ndarray = np.zeros(nv, dtype=np.float64)

    for k in range(restarts):
        x = rng.integers(0, 2, size=nv).astype(np.float64)
        e = _descend(Qa, S, h, x, cap)
        energies[k] = e
        if e < best_energy:
            best_energy = e
            best_solution = x.copy()

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    scale = max(abs(best_energy), 1.0)
    tol = _REL_TOL * scale

    hits = int(np.count_nonzero(energies - best_energy <= tol))
    hit_fraction = hits / restarts
    distinct = int(len({round(e / scale, 12) for e in energies.tolist()}))
    deceptiveness = float(energies.mean() - best_energy) / scale

    expected_restarts = 1.0 / hit_fraction          # hits >= 1 always
    if hit_fraction >= 1.0:
        restarts_for_99 = 1
    else:
        restarts_for_99 = int(math.ceil(
            math.log(0.01) / math.log(1.0 - hit_fraction)))
    ms_per_restart = elapsed_ms / restarts

    confidence, basis, confidence_code = _assess_confidence(
        hits, restarts, distinct, nv)

    # Each note carries its code at the same index: `notes[i]` is the English
    # sentence and `note_codes[i]` is what produced it. They are appended in
    # pairs so the two lists cannot drift apart; the test suite pins both the
    # pairing and the closed set of codes.
    notes: List[str] = []
    note_codes: List[str] = []
    if nv <= 2:
        note_codes.append("space_enumerated")
        notes.append(
            f"n={nv}: the search space has {2 ** nv} points, so the restarts "
            f"enumerate it and best_energy is the exact optimum.")
    if hits == restarts and distinct == 1:
        note_codes.append("single_basin")
        notes.append(
            "every restart reached the same value: either a unimodal "
            "landscape or a basin that dominates the random-start measure.")
    if distinct == restarts and restarts > 1:
        note_codes.append("distinct_at_ceiling")
        notes.append(
            f"every one of the {restarts} restarts ended in a different local "
            f"optimum, so distinct_local_optima is at its resolution ceiling "
            f"and is a LOWER bound: the landscape holds at least this many "
            f"basins and probably far more. Measured at n>=40 with alpha<=1 in "
            f"experiments/eni_validation/calibrate_confidence.py, this regime "
            f"is where the screen misses a proven planted optimum 61% of the "
            f"time, which is why optimum_confidence reads 'weak' here.")
    if hits == 1:
        note_codes.append("hit_once")
        notes.append(
            "best_energy was reached exactly once, so hit_fraction is at the "
            "resolution floor of this restart count; expected_restarts and "
            "restarts_for_99pct are lower bounds, and a larger `restarts` "
            "would sharpen them.")

    return SufficiencyReport(
        n_vars=nv,
        restarts=restarts,
        best_energy=best_energy,
        best_solution=[int(v) for v in np.round(best_solution)],
        hit_fraction=hit_fraction,
        distinct_local_optima=distinct,
        deceptiveness=deceptiveness,
        expected_restarts=expected_restarts,
        restarts_for_99pct=restarts_for_99,
        ms_per_restart=ms_per_restart,
        projected_ms_for_99pct=ms_per_restart * restarts_for_99,
        optimum_confidence=confidence,
        confidence_basis=basis,
        confidence_code=confidence_code,
        elapsed_ms=elapsed_ms,
        hits=hits,
        notes=notes,
        note_codes=note_codes,
    )


def _assess_confidence(hits: int, restarts: int, distinct: int,
                       nv: int) -> tuple:
    """How much the restarts support best_energy being the global optimum.

    Deliberately conservative and stated in terms of what was observed, not
    as a probability — the restarts give no bound on a basin they never
    entered, so no honest probability is available here.

    Calibrated in experiments/eni_validation/calibrate_confidence.py against
    planted instances whose optimum is proven by construction (n up to 160,
    alpha 0.25..2.0, 112 instances, 47 genuine failures):

        strong    absent in that set; 10/10 correct on the n=20 random set
        moderate  35/35 = 100% found the optimum
        weak      30/77 = 39% found it

    The property that matters is the warning direction: all 47 failures were
    labelled 'weak', none was ever labelled 'strong'. 'strong' remains
    untested in the failure regime — it never appeared there, which is the
    wanted behaviour but leaves its error rate unbounded.
    """
    if nv <= 2:
        return ("strong",
                f"n={nv}: {2 ** nv} candidate points, enumerated by the "
                f"restarts",
                "enumerated")
    frac = hits / restarts
    if frac >= 0.5 and distinct <= max(2, nv // 8):
        return ("strong",
                f"{hits}/{restarts} independent restarts converged to the "
                f"same value across only {distinct} distinct local optima",
                "converged")
    if frac >= 0.05:
        return ("moderate",
                f"{hits}/{restarts} restarts reached it, among {distinct} "
                f"distinct local optima",
                "partial")
    ceiling = " (at the resolution ceiling)" if distinct >= restarts else ""
    return ("weak",
            f"only {hits}/{restarts} restarts reached it, among {distinct} "
            f"distinct local optima{ceiling}; a deeper basin may not have been "
            f"sampled. Calibrated: on planted instances where the optimum is "
            f"known by construction, 'weak' found it in 30/77 cases, while "
            f"every one of the 47 misses was labelled 'weak' and never "
            f"'strong'",
            "sparse")
