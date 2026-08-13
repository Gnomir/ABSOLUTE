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
from typing import Dict, List

import numpy as np

from core.compound_similarity import _extract_features, _standardize, cosine_similarity
from core.cardinality_swap_solver import CardinalitySwapSolver

_RISK_ORDINAL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


@dataclass
class BudgetSelectionResult:
    selected_indices: List[int]   # positions in the original `hits` list
    energy: float
    is_feasible: bool             # structurally guaranteed True by the solver
    elapsed_ms: float
    mean_pairwise_similarity: float  # diagnostic: lower = more diverse picks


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
    was itself validated for -- empirically measured 2026-08-11:
    n=5000 hits took 20.6s wall time (688ms of that in the actual solver),
    dominated by this pure-Python double loop; n=10_000 (this module's own
    documented request cap, BudgetSelectRequest.hits max_length) projected
    to ~5+ minutes on a single request, blocking the async event loop for
    the whole gunicorn worker (select_budget is `async def` calling this
    synchronously, no executor offload)."""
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
) -> BudgetSelectionResult:
    """Pick exactly `k_select` hits out of `hits` maximizing desirability
    while penalizing pairwise structural similarity (diversity)."""
    n = len(hits)
    if not (0 <= k_select <= n):
        raise ValueError(f"k_select={k_select} out of range for n={n} hits")
    if n == 0 or k_select == 0:
        return BudgetSelectionResult([], 0.0, True, 0.0, 0.0)

    desirability = _desirability(hits)
    standardized = _standardize([_extract_features(h) for h in hits])

    sim_matrix = _pairwise_cosine_matrix(standardized) * (diversity_weight / 2.0)
    np.fill_diagonal(sim_matrix, [-d for d in desirability])
    Q = sim_matrix.tolist()

    solver = CardinalitySwapSolver(n_restarts=n_restarts, sa_rounds=sa_rounds, seed=seed)
    result = solver.solve(Q, n, k_select)

    selected = sorted(i for i, bit in enumerate(result.solution) if bit == 1)
    pairs = [(a, b) for idx, a in enumerate(selected) for b in selected[idx + 1:]]
    mean_sim = (
        sum(cosine_similarity(standardized[a], standardized[b]) for a, b in pairs) / len(pairs)
        if pairs else 0.0
    )

    return BudgetSelectionResult(
        selected_indices=selected,
        energy=result.energy,
        is_feasible=result.is_feasible,
        elapsed_ms=result.elapsed_ms,
        mean_pairwise_similarity=round(mean_sim, 6),
    )
