# -*- coding: utf-8 -*-
"""
Massive Scale Challenge — 10 Problem Types × 9 Solvers
═══════════════════════════════════════════════════════════════════════════════

10 NP-hard problem classes at scale, each attacked by ALL 9 QUBO-capable
solvers under equal conditions (identical Q matrix, fair competition):

  1. Dense QUBO n=500          6. MaxCut n=200
  2. MaxClique G(200, 0.3)     7. TSP n=50 (2500 vars)
  3. QAP n=20 (400 vars)       8. Set Cover 100 elements
  4. Graph Coloring n=200      9. Vertex Cover G(200, 0.4)
  5. MAX-SAT 200v/800c        10. MIS n=100

Solver roster (imported from alo_calibration/run_all_solvers.py — single
source of truth): OmegaSolver, OmegaSolverEnhanced, NPHardSolver,
CompleteNPHardSolver, ExactNPHardSolver, QUBOSolver, EnhancedALO,
OmegaUltimate, POT Engine.

Usage:
    python experiments/omega_massive_scale_challenge.py          # full scale
    python experiments/omega_massive_scale_challenge.py --quick  # reduced n

Fairness invariants (same as run_all_solvers.py):
  I1 (energy):        reported E re-verified as x^T Q x
  I2 (participation): all 9 solvers run on every challenge
  I4 (equality):      identical Q per challenge for every solver

Author: ORACLE — Projection Optimization Theory
Date: July 2026 (Updated: 2026-07-26 — fair 9-solver competition)
═══════════════════════════════════════════════════════════════════════════════
"""

import random
import math
import time
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from experiments.alo_calibration.run_all_solvers import (  # noqa: E402
    SOLVERS, edges_from_qubo, compute_energy, energy_matches, QMatrix,
)

QUICK = "--quick" in sys.argv

random.seed(2026)


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM GENERATORS — 10 challenge classes (generation logic unchanged)
# ══════════════════════════════════════════════════════════════════════════════

def generate_qubo(n: int, density: float = 0.3) -> QMatrix:
    """Random symmetric QUBO: diagonal U(-5,5), off-diagonal U(-3,3) with given density."""
    Q: QMatrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = random.uniform(-5, 5)
        for j in range(i + 1, n):
            if random.random() < density:
                v = random.uniform(-3, 3)
                Q[i][j] = v
                Q[j][i] = v
    return Q


def gen_dense_qubo() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 1: Dense QUBO generator (QUICK: n=60, full: n=500)."""
    n = 60 if QUICK else 500
    return (f"CHALLENGE 1: Dense QUBO n={n}", generate_qubo(n, density=0.2),
            n, f"2^{n} search space")


def gen_maxclique() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 2: MaxClique QUBO with penalty n+1 (QUICK: n=40, full: n=200)."""
    n = 40 if QUICK else 200
    edges = [(i, j) for i in range(n) for j in range(i + 1, n)
             if random.random() < 0.3]
    Q: QMatrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = 1.0
    for i, j in edges:
        Q[i][j] -= n + 1
        Q[j][i] -= n + 1
        Q[i][i] += n + 1
        Q[j][j] += n + 1
    return (f"CHALLENGE 2: MaxClique G({n}, 0.3)", Q, n, f"{len(edges)} edges")


def gen_qap() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 3: QAP QUBO, n_fac^2 variables (QUICK: 6 facilities, full: 20)."""
    n_fac = 6 if QUICK else 20
    flow = [[random.randint(1, 100) if i != j else 0 for j in range(n_fac)]
            for i in range(n_fac)]
    dist = [[random.randint(1, 100) if i != j else 0 for j in range(n_fac)]
            for i in range(n_fac)]
    for i in range(n_fac):
        for j in range(i + 1, n_fac):
            flow[j][i] = flow[i][j]
            dist[j][i] = dist[i][j]
    n_vars = n_fac * n_fac
    Q: QMatrix = [[0.0] * n_vars for _ in range(n_vars)]
    A = max(max(row) for row in flow) * max(max(row) for row in dist)
    for i in range(n_fac):
        for p in range(n_fac):
            ip = i * n_fac + p
            Q[ip][ip] = -A
            for q in range(p + 1, n_fac):
                Q[ip][i * n_fac + q] += A
            for j in range(i + 1, n_fac):
                Q[ip][j * n_fac + p] += A
            for j in range(n_fac):
                if i == j:
                    continue
                for q in range(n_fac):
                    if p == q:
                        continue
                    jq = j * n_fac + q
                    if ip < jq:
                        Q[ip][jq] += flow[i][j] * dist[p][q]
    return (f"CHALLENGE 3: QAP n={n_fac}", Q, n_vars,
            f"{n_fac}! permutations")


def gen_graph_coloring() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 4: Graph Coloring QUBO (QUICK: 20 nodes/4 colors, full: 200/10)."""
    n_gc = 20 if QUICK else 200
    n_colors = 4 if QUICK else 10
    n_vars = n_gc * n_colors
    Q: QMatrix = [[0.0] * n_vars for _ in range(n_vars)]
    penalty = n_gc + 1
    for i in range(n_gc):
        for j in range(i + 1, n_gc):
            if random.random() < 0.2:
                for c in range(n_colors):
                    vi = i * n_colors + c
                    vj = j * n_colors + c
                    Q[vi][vj] += penalty
                    Q[vj][vi] += penalty
    for v in range(n_gc):
        for c in range(n_colors):
            vi = v * n_colors + c
            Q[vi][vi] -= penalty
            for c2 in range(c + 1, n_colors):
                vj = v * n_colors + c2
                Q[vi][vj] += 2 * penalty
                Q[vj][vi] += 2 * penalty
    return (f"CHALLENGE 4: Graph Coloring n={n_gc}", Q, n_vars,
            f"{n_colors} colors")


def gen_maxsat() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 5: MAX-SAT soft-penalty QUBO (QUICK: 40v/160c, full: 200v/800c)."""
    n_var = 40 if QUICK else 200
    n_clauses = 160 if QUICK else 800
    Q: QMatrix = [[0.0] * n_var for _ in range(n_var)]
    for _ in range(n_clauses):
        lits = [(random.randint(0, n_var - 1), random.choice([-1, 1]))
                for _ in range(random.randint(2, 4))]
        for i, (v1, s1) in enumerate(lits):
            Q[v1][v1] += 0.1
            for j, (v2, s2) in enumerate(lits):
                if i < j:
                    Q[v1][v2] += 0.05 if s1 != s2 else -0.1
    return (f"CHALLENGE 5: MAX-SAT {n_var}v/{n_clauses}c", Q, n_var,
            f"{n_clauses} clauses")


def gen_maxcut() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 6: MaxCut QUBO, 30 percent density (QUICK: n=40, full: n=200)."""
    n = 40 if QUICK else 200
    Q: QMatrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < 0.3:
                w = random.uniform(1, 10)
                Q[i][i] -= w
                Q[j][j] -= w
                Q[i][j] += 2 * w
                Q[j][i] += 2 * w
    return (f"CHALLENGE 6: MaxCut n={n}", Q, n, "30% density")


def gen_tsp() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 7: TSP QUBO, n^2 city-position variables (QUICK: 8, full: 50)."""
    n_tsp = 8 if QUICK else 50
    n_vars = n_tsp * n_tsp
    Q: QMatrix = [[0.0] * n_vars for _ in range(n_vars)]
    points = [(random.uniform(0, 1000), random.uniform(0, 1000))
              for _ in range(n_tsp)]
    penalty = 1000 * n_tsp
    for t in range(n_tsp):
        t_next = (t + 1) % n_tsp
        for i in range(n_tsp):
            for j in range(n_tsp):
                if i != j:
                    d = math.sqrt((points[i][0] - points[j][0]) ** 2 +
                                  (points[i][1] - points[j][1]) ** 2)
                    Q[i * n_tsp + t][j * n_tsp + t_next] += d
    for i in range(n_tsp):
        for t1 in range(n_tsp):
            Q[i * n_tsp + t1][i * n_tsp + t1] -= penalty
            for t2 in range(t1 + 1, n_tsp):
                Q[i * n_tsp + t1][i * n_tsp + t2] += 2 * penalty
                Q[i * n_tsp + t2][i * n_tsp + t1] += 2 * penalty
    for t in range(n_tsp):
        for i1 in range(n_tsp):
            Q[i1 * n_tsp + t][i1 * n_tsp + t] -= penalty
            for i2 in range(i1 + 1, n_tsp):
                Q[i1 * n_tsp + t][i2 * n_tsp + t] += 2 * penalty
                Q[i2 * n_tsp + t][i1 * n_tsp + t] += 2 * penalty
    return (f"CHALLENGE 7: TSP n={n_tsp} cities", Q, n_vars,
            f"{n_vars} variables")


def gen_set_cover() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 8: Set Cover QUBO (QUICK: 12 sets/30 elems, full: 30/100)."""
    n_sets = 12 if QUICK else 30
    n_elements = 30 if QUICK else 100
    Q: QMatrix = [[0.0] * n_sets for _ in range(n_sets)]
    for s in range(n_sets):
        Q[s][s] = random.uniform(1, 10)
    for _ in range(n_elements):
        cov = random.sample(range(n_sets), min(5, n_sets))
        for s1 in cov:
            for s2 in cov:
                if s1 != s2:
                    Q[s1][s2] -= 0.01
    return (f"CHALLENGE 8: Set Cover {n_elements} elements", Q, n_sets,
            f"{n_sets} sets")


def gen_vertex_cover() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 9: Vertex Cover QUBO with penalty n+1 (QUICK: n=40, full: n=200)."""
    n = 40 if QUICK else 200
    edges = [(i, j) for i in range(n) for j in range(i + 1, n)
             if random.random() < 0.4]
    Q: QMatrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = 1.0
    for i, j in edges:
        Q[i][j] -= n + 1
        Q[j][i] -= n + 1
        Q[i][i] += n + 1
        Q[j][j] += n + 1
    return (f"CHALLENGE 9: Vertex Cover n={n}", Q, n, f"{len(edges)} edges")


def gen_mis() -> Tuple[str, QMatrix, int, str]:
    """CHALLENGE 10: Maximum Independent Set QUBO (QUICK: n=30, full: n=100)."""
    n = 30 if QUICK else 100
    Q: QMatrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -1.0
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < 0.3:
                Q[i][j] += n + 1
                Q[j][i] += n + 1
    return (f"CHALLENGE 10: MIS n={n}", Q, n, "30% density")


CHALLENGES: List[Callable[[], Tuple[str, QMatrix, int, str]]] = [
    gen_dense_qubo, gen_maxclique, gen_qap, gen_graph_coloring, gen_maxsat,
    gen_maxcut, gen_tsp, gen_set_cover, gen_vertex_cover, gen_mis,
]


# ══════════════════════════════════════════════════════════════════════════════
# CHALLENGE RUNNER — all 9 solvers per problem (invariants I1, I2, I4)
# ══════════════════════════════════════════════════════════════════════════════

def run_challenge(name: str, Q: QMatrix, n_vars: int,
                  description: str) -> Dict[str, Any]:
    """Run all 9 solvers on one challenge (I1 energy check, I2 participation, I4 identical Q)."""
    print(f"\n{'=' * 80}")
    print(f"  {name}")
    print(f"  {description} | {len(SOLVERS)} solvers")
    print(f"{'=' * 80}")

    edges = edges_from_qubo(Q, n_vars)
    solver_rows: Dict[str, Dict[str, Any]] = {}
    errors = 0

    for solver_name, solver_fn in SOLVERS:
        try:
            r = solver_fn(Q, n_vars, edges)
            solution = [int(v) for v in r["solution"]]
            energy = float(r["energy"])
            e_check = compute_energy(Q, solution, n_vars)
            verified = energy_matches(energy, e_check)
            solver_rows[solver_name] = {
                "energy": energy, "amplitude": float(r["amplitude"]),
                "time_ms": float(r["elapsed_ms"]), "energy_verified": verified,
            }
            flag = "" if verified else "  [E-MISMATCH!]"
            print(f"    {solver_name:22s} E={energy:>14.2f}  "
                  f"P={float(r['amplitude']):.4f}  "
                  f"{float(r['elapsed_ms']):>10.1f}ms{flag}")
        except Exception as e:
            errors += 1
            solver_rows[solver_name] = {"error": f"{type(e).__name__}: {e}"}
            print(f"    {solver_name:22s} ERROR: {type(e).__name__}: {e}")

    valid = {k: v for k, v in solver_rows.items()
             if "energy" in v and v.get("energy_verified")}
    best = min(valid, key=lambda k: valid[k]["energy"]) if valid else None
    if best is not None:
        print(f"    → Best: {best} (E={valid[best]['energy']:.2f})")

    return {"name": name, "n_vars": n_vars, "solvers": solver_rows,
            "best_solver": best, "errors": errors}


def main() -> int:
    """Orchestrate 10 challenges x 9 solvers; return 0 iff zero solver errors."""
    mode = "QUICK (reduced sizes)" if QUICK else "FULL SCALE"
    print("=" * 80)
    print("  MASSIVE SCALE CHALLENGE — 10 PROBLEM TYPES × 9 SOLVERS")
    print(f"  Mode: {mode}")
    print("=" * 80)

    results: List[Dict[str, Any]] = []
    total_start = time.perf_counter()

    for gen in CHALLENGES:
        name, Q, n_vars, description = gen()
        results.append(run_challenge(name, Q, n_vars, description))

    total_elapsed = (time.perf_counter() - total_start) * 1000
    total_errors = sum(r["errors"] for r in results)

    print("\n" + "=" * 80)
    print("  FINAL SUMMARY — 10 NP-HARD PROBLEMS × 9 SOLVERS")
    print("=" * 80)
    print(f"  {'#':<4s} {'Problem':<38s} {'Vars':>7s} {'Best solver':>22s}")
    print("  " + "-" * 76)
    for i, r in enumerate(results, 1):
        best = r["best_solver"] or "—"
        print(f"  {i:<4d} {r['name']:<38s} {r['n_vars']:>7d} {best:>22s}")

    print()
    print("=" * 80)
    print("  PARTICIPATION STATUS")
    print("=" * 80)
    print(f"  Solvers per problem: {len(SOLVERS)}")
    print(f"  Total errors:        {total_errors}")
    print(f"  Total time:          {total_elapsed / 1000:.1f}s")
    print(f"  Avg time/problem:    {total_elapsed / len(results) / 1000:.1f}s")
    print()
    print("  This is not optimization. This is the computation of truth.")
    print("=" * 80)

    return 0 if total_errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
