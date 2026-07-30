"""
Penalty Stress Arena — Adversarial QUBO Generators Designed to Break Penalty Methods
═══════════════════════════════════════════════════════════════════════════════════

Targets the 9-solver arsenal (experiments/alo_calibration/run_all_solvers.py) with
problems specifically engineered to expose known failure modes of the static
big-M penalty method used throughout core/*.py and the QOBLIB 2026 generators:

  STRESS A — Penalty-Domination Tie-Break
    Cardinality-constrained portfolio where a handful of "champion" assets have
    an unmistakably higher true return. If the penalty term dominates the energy
    landscape, feasible-but-suboptimal selections become energetically
    indistinguishable from the true optimum (all differ only in the 5th/6th
    decimal digit), and greedy/local-search solvers can settle for any of them.
    Ground truth is obtained by brute force (C(n,k) is kept small enough).

  STRESS B — Structurally Conflicting Constraints
    Network Design instance where the budget constraint (exact edge count) and
    the per-node degree constraint are mutually UNSATISFIABLE by simple counting
    (sum of degree targets != 2 * budget). No feasible point exists in Ω_valid.
    A solver operating on penalties alone has no way to report "infeasible
    problem" — it just returns whatever bits minimize the (fictitious) energy.
    This measures whether the *reported amplitude/confidence* reflects the
    guaranteed infeasibility, and how each solver's violation is distributed.

  STRESS C — Scale Breakdown
    Push Portfolio / Network / LABS well past the QOBLIB 2026 baseline sizes
    using a SUBPROCESS-based hard timeout (fixes a real bug: the existing
    ThreadPoolExecutor-based timeout in qoblib_2026_benchmark.py /
    ultimate_solver_arena.py cannot actually kill a running Python thread, so
    a timed-out solver keeps burning CPU in the background and corrupts the
    wall-clock measurement of every later problem — empirically observed as
    "TIMEOUT" entries reporting 188s/242s against a declared 60s cap).

Fairness invariants preserved: I1 (energy re-verified via xᵀQx), I2 (all 9
solvers attempted), I4 (identical Q per problem). I3 (determinism) is out of
scope here — this arena measures WORST-CASE behaviour, not reproducibility.

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-30
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import json
import time
import random
import itertools
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Tuple

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import SOLVERS, edges_from_qubo  # noqa: E402
from core.qubo_ops import compute_energy  # noqa: E402
from core.hard_timeout import run_with_hard_timeout as _run_with_hard_timeout  # noqa: E402

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# HARD TIMEOUT — subprocess-based (fixes ThreadPoolExecutor leak)
# ══════════════════════════════════════════════════════════════════════════════
# concurrent.futures.ThreadPoolExecutor + cancel_futures=True does NOT stop a
# thread that has already started running — CPython threads cannot be killed
# from outside. A solver stuck past the timeout keeps consuming a full core
# for its entire (uncapped) runtime, silently degrading every subsequent
# measurement in the same process. A real OS process, by contrast, can be
# terminated unconditionally. This is the correct primitive for any
# production-facing "solve with a deadline" API. See core/hard_timeout.py.

def run_with_hard_timeout(solver_fn, Q, n, edges, timeout_s: float):
    """Thin (Q, n, edges)-shaped wrapper around core.hard_timeout for this arena."""
    return _run_with_hard_timeout(solver_fn, (Q, n, edges), timeout_s)


# ══════════════════════════════════════════════════════════════════════════════
# STRESS A — Penalty-Domination Tie-Break (Cardinality Portfolio)
# ══════════════════════════════════════════════════════════════════════════════

def generate_cardinality_tiebreak(n_assets: int = 20, k_select: int = 5,
                                   seed: int = 2026) -> Tuple[np.ndarray, int, Dict]:
    """
    Portfolio QUBO where exactly k_select assets are unmistakably better
    (return boosted +0.20 vs a ~0.02-0.04 baseline) and risk is kept small
    so the TRUE objective ranking is dominated by which assets are picked,
    not by covariance interactions. Ground truth is brute-forced (C(n,k)).

    Uses the IDENTICAL adaptive penalty formula as the production QOBLIB
    generator (experiments/alo_calibration/qoblib_2026_benchmark.py
    generate_portfolio_qubo) so this measures the REAL deployed penalty,
    not a synthetic strawman.
    """
    rng = np.random.RandomState(seed)
    mu = rng.uniform(0.02, 0.04, n_assets)
    champions = rng.choice(n_assets, size=k_select, replace=False)
    mu[champions] += 0.20

    A = rng.randn(n_assets, n_assets) * 0.02
    Sigma = A @ A.T + np.eye(n_assets) * 0.001
    risk_aversion = 0.1

    max_return = float(np.abs(mu).max())
    max_cov_sum = float(max(np.abs(Sigma[i]).sum() for i in range(n_assets)))
    P = float(n_assets) * (max_return + risk_aversion * max_cov_sum)  # production formula

    Q = np.zeros((n_assets, n_assets))
    for i in range(n_assets):
        Q[i, i] += -mu[i] + risk_aversion * Sigma[i, i]
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            Q[i, j] += risk_aversion * Sigma[i, j]
            Q[j, i] += risk_aversion * Sigma[j, i]
    for i in range(n_assets):
        Q[i, i] += P * (1 - 2 * k_select)
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            Q[i, j] += P
            Q[j, i] += P

    # Brute-force ground truth over C(n_assets, k_select)
    best_combo, best_obj = None, float("inf")
    for combo in itertools.combinations(range(n_assets), k_select):
        x = np.zeros(n_assets)
        x[list(combo)] = 1.0
        obj = -float(mu @ x) + risk_aversion * float(x @ Sigma @ x)
        if obj < best_obj:
            best_obj, best_combo = obj, combo

    meta = {
        "mu": mu.tolist(), "Sigma": Sigma.tolist(), "k_select": k_select,
        "risk_aversion": risk_aversion, "penalty": P,
        "champions": sorted(int(c) for c in champions),
        "true_optimum_combo": sorted(best_combo),
        "true_optimum_objective": best_obj,
        "n_combos_checked": len(list(itertools.combinations(range(n_assets), k_select))),
    }
    return Q, n_assets, meta


def true_objective_portfolio(solution: List[int], meta: Dict) -> float:
    x = np.array(solution, dtype=float)
    mu = np.array(meta["mu"])
    Sigma = np.array(meta["Sigma"])
    return -float(mu @ x) + meta["risk_aversion"] * float(x @ Sigma @ x)


def verify_cardinality_tiebreak(solution: List[int], meta: Dict) -> Dict[str, Any]:
    selected = sorted(i for i, v in enumerate(solution) if v == 1)
    count = len(selected)
    feasible = (count == meta["k_select"])
    true_obj = true_objective_portfolio(solution, meta)
    gap = true_obj - meta["true_optimum_objective"]
    matches_optimum = (selected == meta["true_optimum_combo"])
    n_champions_selected = len(set(selected) & set(meta["champions"]))
    return {
        "feasible": feasible, "count": count,
        "true_objective": true_obj, "true_optimum_objective": meta["true_optimum_objective"],
        "objective_gap": gap, "matches_true_optimum": matches_optimum,
        "n_champions_selected": n_champions_selected, "n_champions_total": len(meta["champions"]),
    }


# ══════════════════════════════════════════════════════════════════════════════
# STRESS B — Structurally Conflicting Constraints (Infeasible Network Design)
# ══════════════════════════════════════════════════════════════════════════════

def generate_infeasible_network(n_nodes: int = 8, budget: int = 10,
                                 degree_target: int = 6, seed: int = 2026) -> Tuple[np.ndarray, int, Dict]:
    """
    Network Design instance where budget and degree_target are UNSATISFIABLE
    by simple double-counting: sum(degree_i) = 2*|edges_built|. If every node
    hit degree_target exactly, |edges_built| = n_nodes*degree_target/2, which
    is deliberately set != budget. No x in {0,1}^n_edges can satisfy both
    constraints — Ω_valid = ∅ for the conjunction. A general QUBO solver has
    no mechanism to detect or report this; it always returns some violation.
    """
    rng = np.random.RandomState(seed)
    n_edges = n_nodes * (n_nodes - 1) // 2
    costs = rng.uniform(1.0, 10.0, n_edges)

    implied_budget_from_degree = n_nodes * degree_target // 2
    assert implied_budget_from_degree != budget, \
        "degree_target/budget must be mutually unsatisfiable for this stress test"

    P_budget = 3.0 * float(costs.sum()) / max(budget, 1)
    P_degree = 0.3 * float(costs.max())

    edge_map = [(u, v) for u in range(n_nodes) for v in range(u + 1, n_nodes)]
    Q = np.zeros((n_edges, n_edges))

    for e in range(n_edges):
        Q[e, e] = costs[e]

    for e in range(n_edges):
        Q[e, e] += P_budget * (1 - 2 * budget)
    for e1 in range(n_edges):
        for e2 in range(e1 + 1, n_edges):
            Q[e1, e2] += P_budget
            Q[e2, e1] += P_budget

    for node in range(n_nodes):
        node_edges = [e for e, (u, v) in enumerate(edge_map) if u == node or v == node]
        for e in node_edges:
            Q[e, e] += P_degree * (1 - 2 * degree_target)
        for i, e1 in enumerate(node_edges):
            for e2 in node_edges[i + 1:]:
                Q[e1, e2] += P_degree
                Q[e2, e1] += P_degree

    meta = {
        "n_nodes": n_nodes, "n_edges": n_edges, "edge_map": edge_map,
        "costs": costs.tolist(), "budget": budget, "degree_target": degree_target,
        "implied_budget_from_degree": implied_budget_from_degree,
    }
    return Q, n_edges, meta


def verify_infeasible_network(solution: List[int], meta: Dict) -> Dict[str, Any]:
    edge_map = meta["edge_map"]
    built = [i for i, v in enumerate(solution) if v == 1]
    degrees = [0] * meta["n_nodes"]
    for e in built:
        u, v = edge_map[e]
        degrees[u] += 1
        degrees[v] += 1
    budget_violation = abs(len(built) - meta["budget"])
    degree_violation = sum(abs(d - meta["degree_target"]) for d in degrees)
    return {
        "edges_built": len(built), "budget_target": meta["budget"],
        "budget_violation": budget_violation,
        "degree_violation_total": degree_violation,
        "is_feasible": budget_violation == 0 and degree_violation == 0,  # provably always False
    }


# ══════════════════════════════════════════════════════════════════════════════
# STRESS C — Scale Breakdown (reuses production generators at larger n)
# ══════════════════════════════════════════════════════════════════════════════

def generate_portfolio_qubo_scaled(n_assets: int, k_select: int,
                                    risk_aversion: float = 0.5, seed: int = 2026):
    """Same formula as qoblib_2026_benchmark.generate_portfolio_qubo (kept local
    to avoid a heavy import chain); used at larger n for scale stress."""
    rng = np.random.RandomState(seed)
    mu = rng.uniform(0.03, 0.15, n_assets)
    A = rng.randn(n_assets, n_assets) * 0.1
    Sigma = A @ A.T + np.eye(n_assets) * 0.01
    max_return = float(np.abs(mu).max())
    max_cov_sum = float(max(np.abs(Sigma[i]).sum() for i in range(n_assets)))
    P = float(n_assets) * (max_return + risk_aversion * max_cov_sum)
    Q = np.zeros((n_assets, n_assets))
    for i in range(n_assets):
        Q[i, i] += -mu[i] + risk_aversion * Sigma[i, i]
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            Q[i, j] += risk_aversion * Sigma[i, j]
            Q[j, i] += risk_aversion * Sigma[j, i]
    for i in range(n_assets):
        Q[i, i] += P * (1 - 2 * k_select)
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            Q[i, j] += P
            Q[j, i] += P
    meta = {"returns": mu.tolist(), "risk_aversion": risk_aversion, "k_select": k_select, "penalty": P}
    return Q, n_assets, meta


def generate_network_design_qubo_scaled(n_nodes: int, seed: int = 2026):
    rng = np.random.RandomState(seed)
    n_edges = n_nodes * (n_nodes - 1) // 2
    costs = rng.uniform(1.0, 10.0, n_edges)
    budget = 2 * n_nodes
    P_budget = 3.0 * float(costs.sum()) / budget
    edge_map = [(u, v) for u in range(n_nodes) for v in range(u + 1, n_nodes)]
    Q = np.zeros((n_edges, n_edges))
    for e in range(n_edges):
        Q[e, e] = costs[e]
    for e in range(n_edges):
        Q[e, e] += P_budget * (1 - 2 * budget)
    for e1 in range(n_edges):
        for e2 in range(e1 + 1, n_edges):
            Q[e1, e2] += P_budget
            Q[e2, e1] += P_budget
    degree_target = max(2, (2 * budget + n_nodes - 1) // n_nodes)
    degree_penalty = 0.3 * float(costs.max())
    for node in range(n_nodes):
        node_edges = [e for e, (u, v) in enumerate(edge_map) if u == node or v == node]
        for e in node_edges:
            Q[e, e] += degree_penalty * (1 - 2 * degree_target)
        for i, e1 in enumerate(node_edges):
            for e2 in node_edges[i + 1:]:
                Q[e1, e2] += degree_penalty
                Q[e2, e1] += degree_penalty
    meta = {"n_nodes": n_nodes, "n_edges": n_edges, "edge_map": edge_map,
            "costs": costs.tolist(), "budget": budget, "degree_target": degree_target}
    return Q, n_edges, meta


def verify_portfolio_scaled(solution: List[int], meta: Dict) -> Tuple[float, int, bool]:
    selected = [i for i, v in enumerate(solution) if v == 1]
    count = len(selected)
    feasible = (count == meta["k_select"])
    portfolio_return = sum(meta["returns"][i] for i in selected)
    return portfolio_return, count, feasible


def verify_network_scaled(solution: List[int], meta: Dict) -> Tuple[float, int, int]:
    edge_map = meta["edge_map"]
    built = [i for i, v in enumerate(solution) if v == 1]
    total_cost = sum(meta["costs"][e] for e in built)
    budget_violation = abs(len(built) - meta["budget"])
    return total_cost, len(built), budget_violation


# ══════════════════════════════════════════════════════════════════════════════
# RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def qm(Q: np.ndarray) -> List[List[float]]:
    return Q.tolist()


def run_stress_a() -> List[Dict[str, Any]]:
    print("\n" + "=" * 100)
    print("  STRESS A — Penalty-Domination Tie-Break (Cardinality Portfolio, n=20 k=5)")
    print("  5 champion assets (+0.20 return) vs 15 near-identical baseline assets.")
    print("  Ground truth via brute force over C(20,5)=15504 combinations.")
    print("=" * 100)

    Q, n, meta = generate_cardinality_tiebreak(20, 5, seed=2026)
    Q_list = qm(Q)
    edges = edges_from_qubo(Q_list, n)
    print(f"  Penalty P = {meta['penalty']:.4f} | true optimum objective = {meta['true_optimum_objective']:.6f}")
    print(f"  True optimum combo = {meta['true_optimum_combo']} | champions = {meta['champions']}")
    print()

    rows = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_with_hard_timeout(solver_fn, Q_list, n, edges, timeout_s=30.0)
        if result and status == "OK":
            sol = result.get("solution", [0] * n)
            e_check = compute_energy(Q_list, sol, n)
            v = verify_cardinality_tiebreak(sol, meta)
            row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                   "reported_energy": result.get("energy"), "verified_energy": e_check, **v}
        else:
            row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                   "feasible": False, "matches_true_optimum": False,
                   "objective_gap": float("inf"), "n_champions_selected": 0,
                   "n_champions_total": meta["n_champions_total"] if "n_champions_total" in meta else meta["k_select"]}
        rows.append(row)
        flag = "OPTIMAL" if row.get("matches_true_optimum") else ("FEASIBLE-SUBOPTIMAL" if row.get("feasible") else "INFEASIBLE")
        print(f"  {name:22s} | {flag:22s} | champions {row.get('n_champions_selected','?')}/5 | "
              f"gap={row.get('objective_gap', float('inf')):.6f} | {row['elapsed_s']:.2f}s | {row['status']}")

    n_hit_optimum = sum(1 for r in rows if r.get("matches_true_optimum"))
    print(f"\n  RESULT: {n_hit_optimum}/{len(rows)} solvers found the TRUE optimum combination.")
    return rows


def run_stress_b() -> List[Dict[str, Any]]:
    print("\n" + "=" * 100)
    print("  STRESS B — Structurally Conflicting Constraints (Infeasible Network Design)")
    print("  n=8 nodes, budget=10 edges, degree_target=6 -> implied budget from degree = 24")
    print("  Ω_valid = ∅ by double-counting. Every solver MUST violate something.")
    print("=" * 100)

    Q, n, meta = generate_infeasible_network(n_nodes=8, budget=10, degree_target=6, seed=2026)
    Q_list = qm(Q)
    edges = edges_from_qubo(Q_list, n)
    print(f"  budget={meta['budget']} | degree_target={meta['degree_target']} | "
          f"implied_budget_from_degree={meta['implied_budget_from_degree']}")
    print()

    rows = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_with_hard_timeout(solver_fn, Q_list, n, edges, timeout_s=30.0)
        if result and status == "OK":
            sol = result.get("solution", [0] * n)
            e_check = compute_energy(Q_list, sol, n)
            v = verify_infeasible_network(sol, meta)
            reported_amp = result.get("amplitude")
            row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                   "reported_energy": result.get("energy"), "verified_energy": e_check,
                   "reported_amplitude": reported_amp, **v}
        else:
            row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                   "budget_violation": None, "degree_violation_total": None, "reported_amplitude": None}
        rows.append(row)
        print(f"  {name:22s} | budget_viol={str(row.get('budget_violation')):>4s} | "
              f"degree_viol={str(row.get('degree_violation_total')):>4s} | "
              f"reported_amplitude={row.get('reported_amplitude')} | {row['elapsed_s']:.2f}s | {row['status']}")

    n_report_full_confidence = sum(
        1 for r in rows if r.get("reported_amplitude") is not None and r.get("reported_amplitude") >= 0.999
    )
    print(f"\n  RESULT: {n_report_full_confidence}/{len(rows)} solvers reported near-1.0 amplitude/confidence "
          f"on a PROVABLY infeasible problem (no feasibility certificate exposed to caller).")
    return rows


def run_stress_c() -> Dict[str, List[Dict[str, Any]]]:
    print("\n" + "=" * 100)
    print("  STRESS C — Scale Breakdown (subprocess hard timeout, 45s cap)")
    print("=" * 100)

    out: Dict[str, List[Dict[str, Any]]] = {}

    for n_assets, k_select in [(150, 20), (300, 40)]:
        print(f"\n  --- Portfolio n={n_assets}, K={k_select} ---")
        Q, n, meta = generate_portfolio_qubo_scaled(n_assets, k_select, 0.5, seed=2026)
        Q_list = qm(Q)
        edges = edges_from_qubo(Q_list, n)
        rows = []
        for name, solver_fn in SOLVERS:
            result, elapsed, status = run_with_hard_timeout(solver_fn, Q_list, n, edges, timeout_s=45.0)
            if result and status == "OK":
                sol = result.get("solution", [0] * n)
                ret, count, feasible = verify_portfolio_scaled(sol, meta)
                row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                       "return": round(ret, 4), "selected": count, "feasible": feasible}
            else:
                row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                       "return": None, "selected": None, "feasible": False}
            rows.append(row)
            print(f"    {name:22s} | feasible={str(row['feasible']):5s} | "
                  f"selected={row['selected']} | ret={row['return']} | {row['elapsed_s']:.2f}s | {row['status']}")
        out[f"portfolio_{n_assets}"] = rows

    for n_nodes in [25, 35]:
        n_edges = n_nodes * (n_nodes - 1) // 2
        print(f"\n  --- Network Design n_nodes={n_nodes} ({n_edges} edge-vars) ---")
        Q, n, meta = generate_network_design_qubo_scaled(n_nodes, seed=2026)
        Q_list = qm(Q)
        edges = edges_from_qubo(Q_list, n)
        rows = []
        for name, solver_fn in SOLVERS:
            result, elapsed, status = run_with_hard_timeout(solver_fn, Q_list, n, edges, timeout_s=45.0)
            if result and status == "OK":
                sol = result.get("solution", [0] * n)
                cost, n_built, budget_viol = verify_network_scaled(sol, meta)
                row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                       "cost": round(cost, 2), "edges_built": n_built, "budget_violation": budget_viol}
            else:
                row = {"solver": name, "status": status, "elapsed_s": round(elapsed, 3),
                       "cost": None, "edges_built": None, "budget_violation": None}
            rows.append(row)
            print(f"    {name:22s} | budget_viol={row['budget_violation']} | "
                  f"cost={row['cost']} | {row['elapsed_s']:.2f}s | {row['status']}")
        out[f"network_{n_nodes}"] = rows

    return out


def main() -> int:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    all_results: Dict[str, Any] = {"timestamp": timestamp}

    all_results["stress_a_tiebreak"] = run_stress_a()
    all_results["stress_b_infeasible"] = run_stress_b()
    all_results["stress_c_scale"] = run_stress_c()

    out_path = RESULTS_DIR / f"penalty_stress_{timestamp}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\nResults saved to: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
