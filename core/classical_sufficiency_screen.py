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
    "DISCLAIMER_EXACT",
    "DISCLAIMER_EXACT_ID",
    "CONFIDENCE_CODES",
    "NOTE_CODES",
    "EXACT_MAX_VARS",
    "EXACT_MAX_VARS_HARD_CAP",
    "TREEWIDTH_EXACT_LIMIT",
]

DEFAULT_RESTARTS = 300

# --- the exact route (ISS-101) -------------------------------------------
# Below this size the screen does not sample at all for its headline answer:
# it enumerates the whole space and returns a PROVEN optimum. Selling a restart
# budget for a provable answer was the defect; the boundary used to sit at
# n <= 2, which is where enumeration is free for the implementation rather than
# where it is cheap for the caller (the ISS-085 class).
#
# Measured 11.11.2026 on the project laptop (AC power, Windows plan
# "Збалансована", blocked einsum over 2^16-row chunks):
#   n=20 -> 0.797 s | 21 -> 1.86 s | 22 -> 4.05 s | 23 -> 8.6 s | 24 -> 15.0 s
# The default sits at the ~1 s interactive budget; the hard cap at the last
# size that still fits a normal HTTP timeout with room to spare.
#
# arXiv 2610.35126 (2026-10) §12 names "n <= 30" as the enumeration shortcut.
# That is 2^30 candidate rows -- a different budget on different hardware, so
# it is deliberately NOT adopted as our number (RULES П6).
EXACT_MAX_VARS = 20
EXACT_MAX_VARS_HARD_CAP = 22

# An elimination ordering proves treewidth <= bound, and exact tensor
# contraction then costs ~2^bound. At or below this bound an exact route exists
# even when the instance is far too large to enumerate, so the screen says so
# instead of presenting sampling as the only option. Threshold from the same
# §12 ("treewidth estimate at most 25"). The screen does not implement the
# contraction -- it reports that the route exists.
TREEWIDTH_EXACT_LIMIT = 25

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

# The same statement for the exact route. The sampled disclaimer above says
# best_energy is "not a proven global optimum", which is FALSE once the whole
# space has been enumerated -- and the browser showed the two side by side:
# the page read "ДОВЕДЕНИЙ ОПТИМУМ -18.000000" with a line underneath denying
# exactly that (ISS-101, found at readiness level 4, invisible to every unit
# test). The limits of the service are part of the implementation, not a
# footer (docs/WORK_DISCIPLINE.md Принцип 4), so the exact path carries its
# own text and its own id -- a client keyed on the id renders the matching
# translation and never the opposite claim.
DISCLAIMER_EXACT = (
    "Enumerated the whole search space of the matrix supplied: best_energy is "
    "a proven global optimum for this instance. The restart figures describe "
    "how often randomised 1-opt local search reaches it on its own. Not a "
    "quantum-advantage assessment and not a hardness measure for "
    "branch-and-bound or commercial exact solvers."
)
DISCLAIMER_EXACT_ID = "sufficiency-screen-exact-v1"

# Machine-readable identity of each conditional sentence the screen emits.
# The sentences themselves are English prose; a UI in another language cannot
# translate them by matching on their words without re-encoding the condition
# that produced them -- a second hand-maintained copy of a rule, which is the
# defect class session 246 catalogued (ISS-064, ISS-071). The code travels with
# the sentence instead, so the condition stays in exactly one place: here.
CONFIDENCE_CODES = (
    "enumerated",        # n <= 2: the restarts enumerate the whole space
    "exact_enumerated",  # 3 <= n <= EXACT_MAX_VARS: proven by enumeration
    "converged",         # >=50% of restarts agreed, across few distinct optima
    "partial",           # >=5% of restarts reached the best value
    "sparse",            # <5% reached it -- the warning label
)

NOTE_CODES = (
    "space_enumerated",         # n <= 2
    "exact_enumerated",         # the optimum is proven, not just best-found
    "local_search_missed_exact",  # no restart reached the proven optimum
    "exact_route_treewidth",    # too big to enumerate, but exactly contractible
    "single_basin",             # every restart ended at the same value
    "distinct_at_ceiling",      # distinct optima == restarts: a LOWER bound
    "hit_once",                 # best value reached exactly once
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
    #
    # These three keep their definition on every path: they describe the
    # SAMPLING. When the optimum is proven by enumeration, best_energy is that
    # optimum and these numbers answer a different, still useful question --
    # how often randomised descent reaches it. They are None exactly when no
    # restart reached best_energy, because then no budget is projectable and a
    # number here would be fabricated (RULES П6).
    expected_restarts: Optional[float]   # 1 / hit_fraction
    restarts_for_99pct: Optional[int]    # restarts for a 99% chance of it
    ms_per_restart: float
    projected_ms_for_99pct: Optional[float]

    # --- how much to trust best_energy
    optimum_confidence: str        # "weak" | "moderate" | "strong"
    confidence_basis: str
    confidence_code: str           # one of CONFIDENCE_CODES

    elapsed_ms: float
    hits: int                      # restarts that reached best_energy

    # --- the exact route (ISS-101)
    # is_exact says best_energy is a PROVEN optimum, not the best value found.
    # exact_ms is the measured cost of that proof on this machine.
    # treewidth_upper_bound is proven by an elimination ordering (so it is a
    # real upper bound, not an estimate); None when it was not computed.
    is_exact: bool = False
    exact_ms: Optional[float] = None
    treewidth_upper_bound: Optional[int] = None
    # Wall time of the restarts alone. Published because elapsed_ms now also
    # contains the exact proof, so without this field a client could no longer
    # check ms_per_restart == sampling_ms / restarts for itself -- and a number
    # nobody can re-derive is the kind that drifts (RULES П3).
    sampling_ms: float = 0.0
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
        head = (
            f"PROVEN optimum {self.best_energy:.6f}"
            if self.is_exact else f"best {self.best_energy:.6f}"
        )
        if self.restarts_for_99pct is None:
            budget = "no restart budget projectable (0 restarts reached it)"
        else:
            budget = (
                f"~{self.restarts_for_99pct} restarts for 99% "
                f"(~{self.projected_ms_for_99pct:.1f} ms here)"
            )
        return (
            f"{head} · reached by "
            f"{self.hit_fraction * 100:.1f}% of {self.restarts} restarts · "
            f"{self.distinct_local_optima} distinct local optima · "
            f"{budget} · optimum confidence: {self.optimum_confidence}"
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


def _flip_deltas(h: np.ndarray, Sx: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Exact change in x^T Q x for flipping EACH variable, vectorised.

        delta_i = (1 - 2 x_i) * (Q_ii + sum_{j != i} (Q_ij + Q_ji) x_j)

    with h = diag(Q), S = Q + Q^T with a zeroed diagonal, Sx = S @ x. This is
    the same identity as `core/qubo_ops.flip_delta`, which computes it one
    index at a time in plain Python for the sparse solver paths.

    Two formulations of one identity exist here for a measured reason -- the
    vectorised form is what makes 300 descents interactive -- and ISS-071 is
    the standing lesson about what happens when copies of a QUBO delta drift
    apart unchecked: four of seven solvers reported energies BELOW the global
    optimum. So the agreement is pinned by a test rather than assumed:
    tests/unit/test_exact_route_before_restarts.py
    ::test_the_vectorised_flip_delta_still_agrees_with_qubo_ops.
    This helper is the only copy inside this module -- the descent and anything
    else that needs a flip gain calls it instead of re-deriving the expression.
    """
    return (1.0 - 2.0 * x) * (h + Sx)


def _descend(Qa: np.ndarray, S: np.ndarray, h: np.ndarray,
             x: np.ndarray, max_flips: int) -> float:
    """Steepest-descent 1-opt to a local optimum, in place on x."""
    Sx = S @ x
    for _ in range(max_flips):
        delta = _flip_deltas(h, Sx, x)
        i = int(np.argmin(delta))
        if delta[i] >= -1e-12:
            break
        x[i] = 1.0 - x[i]
        Sx += S[:, i] * (1.0 if x[i] > 0.5 else -1.0)
    return float(x @ Qa @ x)


def _enumerate_exact(Qa: np.ndarray, block_bits: int = 16) -> tuple:
    """Complete enumeration of {0,1}^n. Returns (energy, x) -- a PROVEN optimum.

    Evaluates candidates in blocks so the cost is one BLAS call per block
    instead of 2^n Python iterations: for a block of row vectors X,
    E = ((X @ Q) * X).sum(axis=1) is exactly x^T Q x per row. The returned
    energy is recomputed as float(x @ Qa @ x) for the winning x, so the number
    reported is the number that solution actually produces -- the rule ISS-071
    was written for.

    Cost is O(2^n * n^2) flops and O(2^block_bits * n) memory, which is why the
    caller must gate it on EXACT_MAX_VARS.
    """
    n = Qa.shape[0]
    total = 1 << n
    bits = np.arange(n, dtype=np.uint64)
    step = min(total, 1 << block_bits)
    best_e = math.inf
    best_idx = 0
    for start in range(0, total, step):
        idx = np.arange(start, min(start + step, total), dtype=np.uint64)
        X = ((idx[:, None] >> bits[None, :]) & np.uint64(1)).astype(np.float64)
        E = ((X @ Qa) * X).sum(axis=1)
        k = int(np.argmin(E))
        if E[k] < best_e:
            best_e = float(E[k])
            best_idx = int(idx[k])
    x = np.array([(best_idx >> i) & 1 for i in range(n)], dtype=np.float64)
    return float(x @ Qa @ x), x


def _treewidth_upper_bound(S: np.ndarray) -> int:
    """Upper bound on the interaction graph's treewidth, by min-degree
    elimination.

    ANY elimination ordering proves `treewidth <= max clique formed during
    elimination`, so this is a genuine upper bound and never an estimate that
    could be optimistic -- which is what makes it safe to tell a caller "an
    exact contraction route exists". The min-degree heuristic is used because
    it is O(n^3) with no dependency beyond numpy; a better ordering would only
    lower the bound, never invalidate it.
    """
    n = S.shape[0]
    adj = [set(np.nonzero(S[i])[0].tolist()) - {i} for i in range(n)]
    alive = set(range(n))
    bound = 0
    while alive:
        v = min(alive, key=lambda u: len(adj[u] & alive))
        nb = adj[v] & alive
        bound = max(bound, len(nb))
        for a in nb:                      # eliminating v makes nb a clique
            adj[a] |= nb - {a}
        alive.discard(v)
    return int(bound)


def screen_qubo(Q: Sequence[Sequence[float]],
                n: Optional[int] = None,
                restarts: int = DEFAULT_RESTARTS,
                seed: int = 0,
                max_flips_per_restart: Optional[int] = None,
                exact_max_vars: Optional[int] = None) -> SufficiencyReport:
    """Run the screen on a QUBO matrix and report what local search needed.

    Args:
        Q: n x n QUBO cost matrix. Minimisation of x^T Q x over x in {0,1}^n.
        n: optional size check; must equal len(Q) if given.
        restarts: independent randomised descents. 300 is the studied default.
        seed: fixes the restarts, so the report is reproducible.
        max_flips_per_restart: safety bound on one descent; defaults to 20*n.
        exact_max_vars: size up to which the whole space is enumerated and
            best_energy is a PROVEN optimum. Defaults to EXACT_MAX_VARS; 0
            disables the exact route; may not exceed EXACT_MAX_VARS_HARD_CAP.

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
    ex_max = EXACT_MAX_VARS if exact_max_vars is None else int(exact_max_vars)
    if ex_max < 0 or ex_max > EXACT_MAX_VARS_HARD_CAP:
        raise ValueError(
            f"exact_max_vars must be in [0, {EXACT_MAX_VARS_HARD_CAP}], got "
            f"{ex_max}: beyond the cap a single call stops fitting an "
            f"interactive budget (measured cost is in EXACT_MAX_VARS' comment)")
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

    sampling_ms = (time.perf_counter() - t0) * 1000.0
    ms_per_restart = sampling_ms / restarts

    # --- the exact route, before any budget is projected (ISS-101).
    # Taken for 3 <= nv <= ex_max; nv <= 2 keeps its original wording, where
    # the restarts themselves cover the whole space.
    is_exact = False
    exact_ms: Optional[float] = None
    sampled_best = best_energy
    if 2 < nv <= ex_max:
        t_ex = time.perf_counter()
        e_ex, x_ex = _enumerate_exact(Qa)
        exact_ms = (time.perf_counter() - t_ex) * 1000.0
        is_exact = True
        if e_ex < best_energy:
            best_energy = e_ex
            best_solution = x_ex
    elif nv <= 2:
        is_exact = True

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    scale = max(abs(best_energy), 1.0)
    tol = _REL_TOL * scale

    # hit_fraction keeps its definition -- "share of restarts that reached
    # best_energy" -- on both paths. When best_energy is the proven optimum it
    # can legitimately be 0, which is itself the finding: local search did not
    # get there.
    hits = int(np.count_nonzero(energies - best_energy <= tol))
    hit_fraction = hits / restarts
    distinct = int(len({round(e / scale, 12) for e in energies.tolist()}))
    deceptiveness = float(energies.mean() - best_energy) / scale

    expected_restarts: Optional[float]
    restarts_for_99: Optional[int]
    projected_ms: Optional[float]
    if hits == 0:
        expected_restarts = None
        restarts_for_99 = None
        projected_ms = None
    else:
        expected_restarts = 1.0 / hit_fraction
        if hit_fraction >= 1.0:
            restarts_for_99 = 1
        else:
            restarts_for_99 = int(math.ceil(
                math.log(0.01) / math.log(1.0 - hit_fraction)))
        projected_ms = ms_per_restart * restarts_for_99

    # Treewidth is only interesting when enumeration is out of reach: it is the
    # other exact route the caller should know about before buying restarts.
    treewidth_bound: Optional[int] = None
    if not is_exact:
        treewidth_bound = _treewidth_upper_bound(S)

    confidence, basis, confidence_code = _assess_confidence(
        hits, restarts, distinct, nv, is_exact, best_energy)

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
    if is_exact and nv > 2:
        note_codes.append("exact_enumerated")
        notes.append(
            f"n={nv}: all {2 ** nv} candidate assignments were evaluated in "
            f"{exact_ms:.1f} ms, so best_energy is a PROVEN global optimum, "
            f"not a best value found. You do not need a restart budget for "
            f"this instance; the restart figures below describe only how often "
            f"randomised 1-opt descent reaches that optimum on its own "
            f"({hits}/{restarts}).")
    if is_exact and hits == 0:
        note_codes.append("local_search_missed_exact")
        notes.append(
            f"none of the {restarts} restarts reached the proven optimum "
            f"(their best was {sampled_best:.6f} against {best_energy:.6f}), "
            f"so no restart budget is projectable and expected_restarts, "
            f"restarts_for_99pct and projected_ms_for_99pct are null rather "
            f"than a fabricated number. On an instance of this shape local "
            f"search is the wrong tool, and here the exact route already "
            f"answered it.")
    if treewidth_bound is not None and treewidth_bound <= TREEWIDTH_EXACT_LIMIT:
        note_codes.append("exact_route_treewidth")
        notes.append(
            f"this instance is too large to enumerate, but an elimination "
            f"ordering proves its interaction graph has treewidth <= "
            f"{treewidth_bound}, so an exact tensor contraction costs about "
            f"2^{treewidth_bound} and would give a proven optimum instead of a "
            f"sampled one. This screen does not implement that route: it "
            f"measures local search. Before paying for restarts, check an "
            f"exact contraction or a branch-and-cut solver.")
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
        projected_ms_for_99pct=projected_ms,
        optimum_confidence=confidence,
        confidence_basis=basis,
        confidence_code=confidence_code,
        elapsed_ms=elapsed_ms,
        hits=hits,
        disclaimer=DISCLAIMER_EXACT if is_exact else DISCLAIMER,
        disclaimer_id=DISCLAIMER_EXACT_ID if is_exact else DISCLAIMER_ID,
        is_exact=is_exact,
        exact_ms=exact_ms,
        treewidth_upper_bound=treewidth_bound,
        sampling_ms=sampling_ms,
        notes=notes,
        note_codes=note_codes,
    )


def _assess_confidence(hits: int, restarts: int, distinct: int,
                       nv: int, is_exact: bool = False,
                       best_energy: float = 0.0) -> tuple:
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
    if is_exact:
        # Not "strong evidence" -- a proof. The calibrated error rates below
        # describe sampled labels and do not apply here: there is no basin this
        # answer could have missed.
        return ("strong",
                f"all {2 ** nv} candidate assignments were evaluated: "
                f"{best_energy:.6f} is the proven global optimum, not the best "
                f"value found",
                "exact_enumerated")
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
