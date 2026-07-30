# -*- coding: utf-8 -*-
"""
Medicine/Pharma Research — Compound Portfolio Selection vs. a Free
Industrial-Grade Reference (OR-Tools CP-SAT)
═══════════════════════════════════════════════════════════════════════════════

Real pharma scenario: from N candidate compounds (virtual-screening hits with
a predicted binding affinity, kcal/mol, lower = better binding — matching the
convention already used in api/routes/pharma_discovery.py) a lab can only
afford to synthesize and wet-lab-test K of them. Testing near-duplicate
compounds wastes budget on redundant information, so the objective also
penalizes structural similarity between simultaneously-selected compounds
(a Tanimoto-style similarity matrix) — this is mathematically IDENTICAL in
structure to Markowitz portfolio selection (binding affinity ~ return,
similarity ~ covariance/risk), which is exactly why
core/cardinality_swap_solver.py (already proven to beat all 9 arena solvers
on the real QOBLIB 2026 Portfolio benchmark, session 221) applies directly.

Gurobi/CPLEX are not installed (commercial, no license). This uses Google
OR-Tools CP-SAT — free, Apache 2.0, genuinely industrial-grade — as the
reference. The quadratic (similarity) term is linearized via the standard
z_ij = x_i AND x_j auxiliary-variable technique (the same linearization
Gurobi/CPLEX apply internally for MIQP), so this is an apples-to-apples
comparison, not a strawman.

Ground truth: for the smallest scale, brute force over C(n,k) confirms the
TRUE global optimum independently of either solver.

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
from typing import Dict, List, Tuple, Any

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import SOLVERS, edges_from_qubo  # noqa: E402
from core.qubo_ops import compute_energy  # noqa: E402
from core.hard_timeout import run_with_hard_timeout  # noqa: E402
from core.cardinality_swap_solver import CardinalitySwapSolver  # noqa: E402

from ortools.sat.python import cp_model  # noqa: E402

RESULTS_DIR = Path(__file__).parent.parent / "alo_calibration" / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# INSTANCE GENERATION
# ══════════════════════════════════════════════════════════════════════════════

def generate_compound_portfolio(n_compounds: int, k_select: int,
                                 risk_aversion: float = 0.4,
                                 seed: int = 2026) -> Tuple[np.ndarray, int, Dict]:
    """
    binding_affinity: kcal/mol, realistic range [-12, -4] (more negative = better).
    similarity: symmetric [0,1] Tanimoto-style redundancy score between compounds.

    Objective (minimize): -Σ|affinity_i|*x_i + risk_aversion * Σ_i<j sim_ij*x_i*x_j
    (selecting two highly similar compounds is penalized, same math shape as
    Markowitz covariance risk).
    Constraint: Σx_i = k_select (budget for exactly K syntheses/assays).
    """
    rng = np.random.RandomState(seed)
    affinity = rng.uniform(4.0, 12.0, n_compounds)  # magnitude of binding (kcal/mol)

    # Similarity: cluster structure (some compounds are near-duplicates —
    # realistic for a virtual-screening hit list drawn from related scaffolds)
    n_scaffolds = max(2, n_compounds // 8)
    scaffold_id = rng.randint(0, n_scaffolds, n_compounds)
    sim = np.zeros((n_compounds, n_compounds))
    for i in range(n_compounds):
        for j in range(i + 1, n_compounds):
            base = 0.75 if scaffold_id[i] == scaffold_id[j] else 0.15
            sim[i, j] = sim[j, i] = min(1.0, max(0.0, base + rng.uniform(-0.1, 0.1)))

    max_aff = float(affinity.max())
    max_sim_row = float(max(sim[i].sum() for i in range(n_compounds)))
    P = float(n_compounds) * (max_aff + risk_aversion * max_sim_row)  # same adaptive formula

    Q = np.zeros((n_compounds, n_compounds))
    for i in range(n_compounds):
        Q[i, i] += -affinity[i]
    for i in range(n_compounds):
        for j in range(i + 1, n_compounds):
            Q[i, j] += risk_aversion * sim[i, j]
            Q[j, i] += risk_aversion * sim[i, j]
    for i in range(n_compounds):
        Q[i, i] += P * (1 - 2 * k_select)
    for i in range(n_compounds):
        for j in range(i + 1, n_compounds):
            Q[i, j] += P
            Q[j, i] += P

    meta = {
        "n_compounds": n_compounds, "k_select": k_select, "risk_aversion": risk_aversion,
        "affinity": affinity.tolist(), "similarity": sim.tolist(), "penalty": P,
    }
    return Q, n_compounds, meta


def true_objective(selection: List[int], meta: Dict) -> float:
    aff = np.array(meta["affinity"])
    sim = np.array(meta["similarity"])
    x = np.zeros(meta["n_compounds"])
    x[selection] = 1.0
    return -float(aff @ x) + meta["risk_aversion"] * float(x @ sim @ x) / 2.0
    # /2.0 because sim@x@x double-counts each i<j pair (sim symmetric, both sim[i,j] and sim[j,i])


def brute_force_optimum(meta: Dict) -> Tuple[List[int], float]:
    n, k = meta["n_compounds"], meta["k_select"]
    best_combo, best_obj = None, float("inf")
    for combo in itertools.combinations(range(n), k):
        obj = true_objective(list(combo), meta)
        if obj < best_obj:
            best_obj, best_combo = obj, list(combo)
    return best_combo, best_obj


# ══════════════════════════════════════════════════════════════════════════════
# OR-TOOLS CP-SAT REFERENCE (quadratic risk term linearized — same technique
# Gurobi/CPLEX use internally for MIQP; not a strawman)
# ══════════════════════════════════════════════════════════════════════════════

def solve_ortools_portfolio(meta: Dict, time_limit_s: float = 30.0) -> Dict[str, Any]:
    n, k = meta["n_compounds"], meta["k_select"]
    affinity = meta["affinity"]
    sim = meta["similarity"]
    risk_aversion = meta["risk_aversion"]
    scale = 1000  # CP-SAT objective must be integer; scale floats

    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x{i}") for i in range(n)]
    model.Add(sum(x) == k)

    pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if sim[i][j] > 1e-9]
    z = {}
    for (i, j) in pairs:
        zij = model.NewBoolVar(f"z{i}_{j}")
        model.Add(zij <= x[i])
        model.Add(zij <= x[j])
        model.Add(zij >= x[i] + x[j] - 1)
        z[(i, j)] = zij

    obj_terms = [-int(round(affinity[i] * scale)) * x[i] for i in range(n)]
    obj_terms += [int(round(risk_aversion * sim[i][j] * scale)) * z[(i, j)] for (i, j) in pairs]
    model.Minimize(sum(obj_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.num_search_workers = 8

    t0 = time.perf_counter()
    status = solver.Solve(model)
    elapsed = time.perf_counter() - t0

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"status": "NO_SOLUTION", "elapsed_s": elapsed}

    selection = [i for i in range(n) if solver.Value(x[i]) == 1]
    obj = true_objective(selection, meta)
    return {
        "status": "OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE",
        "selection": selection, "true_objective": obj, "elapsed_s": elapsed,
    }


# ══════════════════════════════════════════════════════════════════════════════
# OUR SOLVERS
# ══════════════════════════════════════════════════════════════════════════════

def solve_ours_cardinality_swap(Q: np.ndarray, n: int, meta: Dict,
                                 n_restarts: int = 40, sa_rounds: int = 4000) -> Dict[str, Any]:
    Q_list = Q.tolist()
    t0 = time.perf_counter()
    solver = CardinalitySwapSolver(n_restarts=n_restarts, sa_rounds=sa_rounds,
                                    initial_temp=2.0, cooling=0.995, seed=42)
    result = solver.solve(Q_list, n, k_select=meta["k_select"])
    elapsed = time.perf_counter() - t0
    selection = [i for i, v in enumerate(result.solution) if v == 1]
    obj = true_objective(selection, meta)
    return {"status": "OK", "selection": selection, "true_objective": obj,
            "elapsed_s": elapsed, "feasible": len(selection) == meta["k_select"]}


def solve_ours_best_of_arena(Q: np.ndarray, n: int, meta: Dict) -> Dict[str, Any]:
    Q_list = Q.tolist()
    edges = edges_from_qubo(Q_list, n)
    best_obj, best_name, best_sel = float("inf"), None, None
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_with_hard_timeout(solver_fn, (Q_list, n, edges), timeout_s=30.0)
        if status != "OK":
            continue
        selection = [i for i, v in enumerate(result["solution"]) if v == 1]
        if len(selection) != meta["k_select"]:
            continue  # infeasible cardinality — penalty-based solver missed the constraint
        obj = true_objective(selection, meta)
        if obj < best_obj:
            best_obj, best_name, best_sel = obj, name, selection
    if best_name is None:
        return {"status": "ALL_INFEASIBLE"}
    return {"status": "OK", "selection": best_sel, "true_objective": best_obj,
            "best_solver": best_name}


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def run_scale(n_compounds: int, k_select: int, verify_brute_force: bool = False,
              seed: int = 2026) -> Dict[str, Any]:
    print(f"\n{'='*90}\n  Compound Portfolio n={n_compounds} K={k_select}\n{'='*90}")
    Q, n, meta = generate_compound_portfolio(n_compounds, k_select, seed=seed)

    row: Dict[str, Any] = {"n_compounds": n_compounds, "k_select": k_select}

    if verify_brute_force:
        combo, true_opt = brute_force_optimum(meta)
        print(f"  Brute-force TRUE optimum: obj={true_opt:.6f} selection={sorted(combo)}")
        row["brute_force_optimum"] = true_opt

    ort = solve_ortools_portfolio(meta)
    print(f"  OR-Tools CP-SAT: status={ort['status']} obj={ort.get('true_objective', float('nan')):.6f} "
          f"| {ort['elapsed_s']:.2f}s")
    row["ortools"] = ort

    css = solve_ours_cardinality_swap(Q, n, meta)
    gap_css = (css["true_objective"] - ort["true_objective"]) if ort["status"] != "NO_SOLUTION" else None
    print(f"  CardinalitySwapSolver: obj={css['true_objective']:.6f} "
          f"(vs OR-Tools: {gap_css:+.6f}) feasible={css['feasible']} | {css['elapsed_s']:.2f}s")
    row["cardinality_swap"] = css

    arena = solve_ours_best_of_arena(Q, n, meta)
    if arena["status"] == "OK":
        print(f"  Best of 7-solver arena ({arena['best_solver']}): obj={arena['true_objective']:.6f}")
    else:
        print(f"  Best of 7-solver arena: {arena['status']}")
    row["arena"] = arena

    return row


def main() -> int:
    results = []
    # Small scale with brute-force ground truth (rigorous correctness check)
    results.append(run_scale(18, 5, verify_brute_force=True))
    # Realistic pharma-library scales
    results.append(run_scale(50, 10))
    results.append(run_scale(100, 20))

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"pharma_portfolio_research_{ts}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
