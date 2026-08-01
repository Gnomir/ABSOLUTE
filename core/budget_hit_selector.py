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

    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -desirability[i]
    for i in range(n):
        for j in range(i + 1, n):
            penalty = diversity_weight * cosine_similarity(standardized[i], standardized[j]) / 2.0
            Q[i][j] = penalty
            Q[j][i] = penalty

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
