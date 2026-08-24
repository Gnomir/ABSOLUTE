# -*- coding: utf-8 -*-
"""
Spectral Gap / Cheeger Inequality Probe — Real QUBO Instances

Not production code. Exploratory probe for the "realistic" direction chosen
in docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md (item #4 of the
partner's theoretical-paradigms register). See the plan at
C:/Users/Lenovo/.claude/plans/jazzy-watching-corbato.md, Phase 1.2/1.3.

Question being tested (falsifiable, not assumed true):
  1. For a REAL QUBO's off-diagonal structure treated as a weighted graph,
     does the standard spectral-gap / Cheeger-inequality relationship
     (lambda_1 >= h^2/4 Riemannian form, or lambda_1 >= h^2/(2*d_max)
     discrete-graph form) actually hold -- computed exactly, not estimated?
  2. Does lambda_1 (algebraic connectivity of the QUBO's graph Laplacian)
     predict anything about how fast CardinalitySwapSolver actually
     converges on that same instance?

This deliberately does NOT touch or "fix" the three divergent in-repo
"spectral_gap" formulas found in core/amplitude_manifold.py and
core/amplitude_certifier.py -- this script computes an independent,
textbook-exact quantity from scratch to check whether ANY of those
formulas' underlying premise is even the right one to chase.
"""

import sys
import os
import time
import itertools
from typing import List, Tuple

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from experiments.alo_calibration.qoblib_2026_benchmark import generate_portfolio_qubo
from core.cardinality_swap_solver import solve_cardinality_qubo


def build_weighted_graph(Q: np.ndarray) -> np.ndarray:
    """Symmetrized |off-diagonal| weight matrix W (non-negative, required for a valid graph Laplacian)."""
    n = Q.shape[0]
    W = np.abs(Q - np.diag(np.diag(Q)))
    W = (W + W.T) / 2.0
    np.fill_diagonal(W, 0.0)
    return W


def graph_laplacian_lambda1(W: np.ndarray) -> Tuple[float, np.ndarray]:
    """Exact algebraic connectivity (second-smallest eigenvalue of L = D - W)."""
    D = np.diag(W.sum(axis=1))
    L = D - W
    eigvals = np.linalg.eigvalsh(L)  # ascending, exact for dense small n
    eigvals_sorted = np.sort(eigvals)
    lambda1 = eigvals_sorted[1] if len(eigvals_sorted) > 1 else 0.0
    return float(lambda1), eigvals_sorted


def exact_cheeger_constant(W: np.ndarray) -> float:
    """
    Exact (brute-force) Cheeger constant h = min_S cut(S) / min(|S|, |S_complement|)
    over ALL non-trivial subsets S. Only tractable for small n (<=~18-20).
    """
    n = W.shape[0]
    vol_total_deg = W.sum()  # not used directly; using vertex-count normalization (unweighted-size Cheeger)
    best_h = float("inf")
    for r in range(1, n // 2 + 1):
        for S in itertools.combinations(range(n), r):
            S_set = set(S)
            cut = 0.0
            for i in S_set:
                for j in range(n):
                    if j not in S_set:
                        cut += W[i, j]
            denom = min(len(S_set), n - len(S_set))
            h = cut / denom if denom > 0 else float("inf")
            if h < best_h:
                best_h = h
    return best_h


def max_weighted_degree(W: np.ndarray) -> float:
    return float(W.sum(axis=1).max())


def run_instance(n_assets: int, risk_aversion: float, seed: int) -> dict:
    Q, n, meta = generate_portfolio_qubo(n_assets, k_select=max(2, n_assets // 3),
                                          risk_aversion=risk_aversion, seed=seed)
    W = build_weighted_graph(Q)

    t0 = time.perf_counter()
    lambda1, eigvals = graph_laplacian_lambda1(W)
    t_lambda1 = time.perf_counter() - t0

    t0 = time.perf_counter()
    h = exact_cheeger_constant(W)
    t_cheeger = time.perf_counter() - t0

    d_max = max_weighted_degree(W)

    riemannian_bound = (h ** 2) / 4.0
    discrete_bound = (h ** 2) / (2.0 * d_max) if d_max > 0 else float("inf")

    # Convergence proxy: best energy reached at increasing SA round budgets,
    # relative to a long "reference" run.
    k_select = meta["k_select"]
    ref = solve_cardinality_qubo(Q.tolist(), n, k_select, n_restarts=8, sa_rounds=3000, seed=seed)
    ref_energy = ref.energy

    budgets = [25, 50, 100, 200, 400]
    rounds_to_within_1pct = None
    for budget in budgets:
        r = solve_cardinality_qubo(Q.tolist(), n, k_select, n_restarts=4, sa_rounds=budget, seed=seed)
        # energies here are typically negative (minimization); relative gap:
        denom = abs(ref_energy) if abs(ref_energy) > 1e-9 else 1.0
        rel_gap = abs(r.energy - ref_energy) / denom
        if rel_gap <= 0.01 and rounds_to_within_1pct is None:
            rounds_to_within_1pct = budget

    return {
        "n_assets": n_assets,
        "risk_aversion": risk_aversion,
        "lambda1": lambda1,
        "cheeger_h": h,
        "d_max": d_max,
        "riemannian_bound_h2_over_4": riemannian_bound,
        "discrete_bound_h2_over_2dmax": discrete_bound,
        "riemannian_holds": lambda1 >= riemannian_bound - 1e-9,
        "discrete_holds": lambda1 >= discrete_bound - 1e-9,
        "t_lambda1_s": t_lambda1,
        "t_cheeger_s": t_cheeger,
        "ref_energy": ref_energy,
        "rounds_to_within_1pct": rounds_to_within_1pct,
    }


def main():
    print("=" * 100)
    print("SPECTRAL GAP / CHEEGER PROBE -- real Portfolio QUBO instances (generate_portfolio_qubo)")
    print("=" * 100)

    configs = [
        (8, 0.2, 1),
        (8, 0.8, 1),
        (10, 0.2, 2),
        (10, 0.8, 2),
        (12, 0.2, 3),
        (12, 0.8, 3),
        (14, 0.5, 4),
    ]

    results = []
    for n_assets, risk_aversion, seed in configs:
        print(f"\n--- n_assets={n_assets} risk_aversion={risk_aversion} seed={seed} ---")
        res = run_instance(n_assets, risk_aversion, seed)
        results.append(res)
        for k, v in res.items():
            print(f"  {k:32s} = {v}")

    print("\n" + "=" * 100)
    print("SUMMARY")
    print("=" * 100)
    header = f"{'n':>4} {'risk':>5} {'lambda1':>12} {'Cheeger h':>12} {'Riemann h2/4':>14} {'holds?':>7} {'discrete h2/2dmax':>18} {'holds?':>7} {'rounds@1%':>10}"
    print(header)
    for res in results:
        print(f"{res['n_assets']:>4} {res['risk_aversion']:>5} {res['lambda1']:>12.6f} "
              f"{res['cheeger_h']:>12.6f} {res['riemannian_bound_h2_over_4']:>14.6f} "
              f"{str(res['riemannian_holds']):>7} {res['discrete_bound_h2_over_2dmax']:>18.6f} "
              f"{str(res['discrete_holds']):>7} {str(res['rounds_to_within_1pct']):>10}")

    n_riemann_holds = sum(1 for r in results if r["riemannian_holds"])
    n_discrete_holds = sum(1 for r in results if r["discrete_holds"])
    print(f"\nRiemannian bound (h^2/4) held for {n_riemann_holds}/{len(results)} instances")
    print(f"Discrete bound (h^2/(2*d_max)) held for {n_discrete_holds}/{len(results)} instances")


if __name__ == "__main__":
    main()
