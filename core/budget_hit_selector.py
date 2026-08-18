# -*- coding: utf-8 -*-
"""Budget-constrained diverse hit subset selection (K-of-N).

Given N screened hits and a synthesis/testing budget of K compounds, selects
the K-subset that maximizes combined desirability (binding strength + drug-
likeness − toxicity risk) while penalizing structural redundancy — so the K
picks are not K near-duplicates of the same scaffold. Standard practice in
medicinal chemistry (diversity-based compound selection, e.g. MaxMin/sphere
exclusion), reformulated here as a QUBO rather than a greedy heuristic.

Reuses two already-validated building blocks instead of new machinery:
  - core.compound_similarity — cosine similarity over standardized descriptors
    (proven properties: self-similarity/symmetry/boundedness/triangle inequality)
  - core.cardinality_swap_solver — CardinalitySwapSolver, structurally
    guaranteed Σx=K feasibility, empirically matched OR-Tools CP-SAT exactly
    on real portfolio-selection instances (session 221)

QUBO: minimize  Σ_i (-desirability_i)·x_i + diversity_weight·Σ_{i<j} sim_ij·x_i·x_j
subject to Σ x_i = K.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from core.compound_similarity import _extract_features, _standardize, cosine_similarity
from core.cardinality_swap_solver import CardinalitySwapSolver, certify_cardinality_selection
from core.theta_lut import fast_asin

_RISK_ORDINAL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}

# θ-score Stage 1 pre-filter (2026-08-18). Reduces N (the QUBO variable
# count) BEFORE building the O(N^2) similarity matrix and running the
# O(n_restarts * sa_rounds * N) simulated-annealing search in
# CardinalitySwapSolver -- both scale with N, so narrowing N first helps
# both. The pairwise-matrix cost alone was already fixed 2026-08-11
# (vectorized BLAS matmul, see _pairwise_cosine_matrix); the larger
# remaining cost at n=10_000 is the SA search itself (live-measured ~6.6s
# on the dev host, ~31s in the deployed Docker container -- see
# tests/unit/test_budget_hit_selector.py::TestPerformanceAtScale's own
# comments, which are the accurate, up-to-date account; the historical
# "20.6s / 5+ minutes" story in this module's own top docstring predates
# that 2026-08-11 fix and describes a bottleneck that no longer exists).
#
# theta = arcsin(sqrt(desirability)) is a strictly monotonic transform (see
# docs/solvers/AMPLITUDE_SELECTOR_WRAP_EXPERIMENT_2026-08-18.md part 3 /
# the dissertation's Твердження 4.1), so ranking by theta is mathematically
# identical to ranking by desirability itself -- computed via the project's
# O(1) LUT (core/theta_lut.py::fast_asin) for consistency with the rest of
# the theta-score mechanism, not because the transform changes the order.
_PREFILTER_THRESHOLD = 500        # below this, prefiltering has no real benefit
_PREFILTER_POOL_MULTIPLIER = 20   # keep >= 20x k_select candidates: enough
                                   # headroom for genuine diversity selection,
                                   # not just the top-k_select most desirable
_PREFILTER_POOL_MIN = 500


def _theta_prefilter_indices(desirability: List[float], k_select: int) -> List[int]:
    """Indices (ascending) of the pool to keep for the expensive diversity
    step, ranked by theta-score. Returns ALL indices unchanged when n is
    already at/below the threshold or the computed pool would not actually
    shrink anything -- a strict no-op for every case this module's existing
    tests already cover (all well under _PREFILTER_THRESHOLD)."""
    n = len(desirability)
    pool_size = max(_PREFILTER_POOL_MIN, k_select * _PREFILTER_POOL_MULTIPLIER)
    if n <= _PREFILTER_THRESHOLD or pool_size >= n:
        return list(range(n))

    ranked = sorted(
        range(n),
        key=lambda i: -fast_asin(max(0.0, min(1.0, desirability[i])) ** 0.5),
    )
    return sorted(ranked[:pool_size])


@dataclass
class BudgetSelectionResult:
    selected_indices: List[int]   # positions in the original `hits` list
    energy: float
    is_feasible: bool             # structurally guaranteed True by the solver
    elapsed_ms: float
    mean_pairwise_similarity: float  # diagnostic: lower = more diverse picks
    n_considered: int = 0          # len(hits) before any theta-score pre-filter
    n_after_prefilter: int = 0     # pool size actually passed to the solver
                                    # (== n_considered when no pre-filter applied)
    certificate: Optional[dict] = None  # set only when certify=True (opt-in,
                                    # extra O(k*(n-k)) exhaustive polish pass
                                    # -- see certify_cardinality_selection)


def _risk_score(hit: Dict) -> float:
    herg = _RISK_ORDINAL.get(hit.get("herg_risk"), 1)
    cyp3a4 = _RISK_ORDINAL.get(hit.get("cyp3a4_risk"), 1)
    return float(herg + cyp3a4)


def _normalize(values: List[float], invert: bool) -> List[float]:
    """Min-max normalize to [0, 1]. invert=True maps the MINIMUM value to 1.0
    (used for objectives where lower is better: binding energy, toxicity risk)."""
    lo, hi = min(values), max(values)
    if hi - lo < 1e-12:
        return [1.0] * len(values)
    if invert:
        return [(hi - v) / (hi - lo) for v in values]
    return [(v - lo) / (hi - lo) for v in values]


def _desirability(hits: List[Dict]) -> List[float]:
    """Scalar desirability in [0, 1]: mean of normalized (binding, QED, -risk)."""
    binding = [float(h.get("binding_energy_kcal_mol", 0.0)) for h in hits]
    qed = [float(h.get("qed_score", 0.0)) for h in hits]
    risk = [_risk_score(h) for h in hits]

    norm_binding = _normalize(binding, invert=True)   # more negative = better
    norm_qed = _normalize(qed, invert=False)          # higher = better
    norm_risk = _normalize(risk, invert=True)         # lower = better

    return [(b + q + r) / 3.0 for b, q, r in zip(norm_binding, norm_qed, norm_risk)]


def _pairwise_cosine_matrix(standardized: List[List[float]]) -> np.ndarray:
    """Vectorized equivalent of calling core.compound_similarity.cosine_similarity
    for every (i, j) pair -- same semantics (clamp to [-1, 1], zero-norm rows
    forced to similarity 0.0), but O(n^2) in BLAS instead of O(n^2) Python
    function calls. That distinction matters here: this module calls the
    pairwise metric for ALL N*(N-1)/2 pairs (diversity-penalized selection),
    not the single-query-vs-N-candidates search core/compound_similarity.py
    was itself validated for. Historical note (2026-08-11): before this
    function existed, the equivalent pure-Python double loop measured
    n=5000 hits at 20.6s wall time (688ms of that in the actual solver),
    projecting to ~5+ minutes at n=10_000 (this module's own documented
    request cap) -- that bottleneck no longer exists; THIS function
    (vectorized BLAS matmul) builds the full n=10_000 matrix in well under
    10s (see tests/unit/test_budget_hit_selector.py::
    test_matrix_build_alone_is_fast). The remaining, larger cost at
    n=10_000 is now the simulated-annealing search in select_budget_subset
    (live-measured ~6.6s dev host / ~31s deployed Docker container,
    unrelated to this function) -- mitigated further by the theta-score
    Stage 1 pre-filter (_theta_prefilter_indices, 2026-08-18), which
    shrinks N for both this matrix build and the SA search before either
    runs."""
    X = np.asarray(standardized, dtype=np.float64)
    norms = np.linalg.norm(X, axis=1)
    zero_mask = norms < 1e-12
    safe_norms = np.where(zero_mask, 1.0, norms)
    X_normed = X / safe_norms[:, None]
    sim = X_normed @ X_normed.T
    np.clip(sim, -1.0, 1.0, out=sim)
    sim[zero_mask, :] = 0.0
    sim[:, zero_mask] = 0.0
    return sim


def select_budget_subset(
    hits: List[Dict],
    k_select: int,
    diversity_weight: float = 1.0,
    n_restarts: int = 10,
    sa_rounds: int = 400,
    seed: int = 42,
    certify: bool = False,
) -> BudgetSelectionResult:
    """Pick exactly `k_select` hits out of `hits` maximizing desirability
    while penalizing pairwise structural similarity (diversity).

    certify (2026-08-19, opt-in): when True, runs an additional formal
    verification pass (core.cardinality_swap_solver.certify_cardinality_selection,
    POT axiomatic framework) on the solver's result and attaches it as
    `certificate`. Costs an extra O(k_select * (n_after_prefilter - k_select))
    exhaustive polish pass -- off by default since select_budget_subset is
    typically called on the hot path of an API request."""
    n_considered = len(hits)
    if not (0 <= k_select <= n_considered):
        raise ValueError(f"k_select={k_select} out of range for n={n_considered} hits")
    if n_considered == 0 or k_select == 0:
        return BudgetSelectionResult([], 0.0, True, 0.0, 0.0, n_considered, n_considered)

    desirability_full = _desirability(hits)

    # θ-score Stage 1 pre-filter: narrow to a smaller high-desirability pool
    # before the expensive O(n^2) similarity matrix / SA search below. A
    # no-op (kept_indices == range(n_considered)) for n_considered at/below
    # _PREFILTER_THRESHOLD, which covers every existing small-N test case.
    kept_indices = _theta_prefilter_indices(desirability_full, k_select)
    hits_pool = [hits[i] for i in kept_indices]
    desirability = [desirability_full[i] for i in kept_indices]
    n = len(hits_pool)

    standardized = _standardize([_extract_features(h) for h in hits_pool])

    sim_matrix = _pairwise_cosine_matrix(standardized) * (diversity_weight / 2.0)
    np.fill_diagonal(sim_matrix, [-d for d in desirability])
    Q = sim_matrix.tolist()

    solver = CardinalitySwapSolver(n_restarts=n_restarts, sa_rounds=sa_rounds, seed=seed)
    result = solver.solve(Q, n, k_select)

    final_solution = result.solution
    final_energy = result.energy
    certificate = None
    if certify:
        certificate = certify_cardinality_selection(Q, n, k_select, result.solution)
        # The certification pass runs an EXHAUSTIVE (not sampled) polish --
        # if it found a genuine improvement the sampled production path
        # missed, use it as the real answer rather than discard it.
        if certificate["improved"]:
            final_solution = certificate["solution"]
            final_energy = certificate["energy_after"]

    selected_local = sorted(i for i, bit in enumerate(final_solution) if bit == 1)
    pairs = [(a, b) for idx, a in enumerate(selected_local) for b in selected_local[idx + 1:]]
    mean_sim = (
        sum(cosine_similarity(standardized[a], standardized[b]) for a, b in pairs) / len(pairs)
        if pairs else 0.0
    )
    # Map back to indices in the ORIGINAL `hits` list the caller passed in --
    # kept_indices[local_i] recovers the pre-prefilter position.
    selected = sorted(kept_indices[i] for i in selected_local)

    return BudgetSelectionResult(
        selected_indices=selected,
        energy=final_energy,
        is_feasible=result.is_feasible,
        elapsed_ms=result.elapsed_ms,
        mean_pairwise_similarity=round(mean_sim, 6),
        n_considered=n_considered,
        n_after_prefilter=n,
        certificate=certificate,
    )
