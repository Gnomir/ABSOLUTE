# -*- coding: utf-8 -*-
"""
Solver Benchmark — Omega vs Enhanced ALO vs NPHardSolver
═══════════════════════════════════════════════════════════════════════════════

Compares all three solvers on identical problem instances:
  1. OmegaSolver (6-phase, manifold-guided)
  2. Enhanced ALO v2.1 (parallel multi-start)
  3. NPHardSolver (unified interface)

Metrics: energy, amplitude, time, solution quality

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-11
═══════════════════════════════════════════════════════════════════════════════
"""

import os
import sys
import json
import time
import random
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.omega_solver import OmegaSolver, OmegaConfig
from core.alo_enhanced import EnhancedAmplitudeLandscape, EnhancedLandscapeConfig
from core.np_hard_solver import NPHardSolver
from core.omega_ultimate import OmegaUltimate

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM GENERATORS
# ══════════════════════════════════════════════════════════════════════════════

def generate_random_qubo(n, seed=42):
    random.seed(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = random.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            val = random.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    return Q

def generate_maxcut_qubo(n, edge_prob=0.5, seed=42):
    random.seed(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < edge_prob:
                Q[i][i] -= 1.0
                Q[j][j] -= 1.0
                Q[i][j] += 2.0
                Q[j][i] += 2.0
    return Q

def generate_mis_qubo(n, edge_prob=0.3, seed=42):
    random.seed(seed)
    penalty = n + 1
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -1.0
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < edge_prob:
                Q[i][j] += penalty
                Q[j][i] += penalty
    return Q


# ══════════════════════════════════════════════════════════════════════════════
# SOLVERS
# ══════════════════════════════════════════════════════════════════════════════

def solve_omega(Q, n):
    solver = OmegaSolver()
    config = OmegaConfig(
        greedy_restarts=5,
        refinement_passes=50,
        manifold_passes=20,
        use_manifold_phase3=True,
    )
    t0 = time.perf_counter()
    result = solver.solve_qubo(Q, n, config)
    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "solver": "OmegaSolver",
        "energy": result.energy,
        "amplitude": result.amplitude,
        "certificate": result.certificate,
        "elapsed_ms": elapsed,
        "solution_sum": sum(result.solution),
        "regime": result.regime,
    }

def solve_alo(Q, n):
    config = EnhancedLandscapeConfig(
        n_starts=3,
        momentum_coefficient=0.9,
        adaptive_step=True,
        coarse_iterations=100,
        fine_passes=10,
        parallel=True,
        max_workers=3,
    )
    landscape = EnhancedAmplitudeLandscape(Q, n, config)
    t0 = time.perf_counter()
    result = landscape.solve()
    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "solver": "EnhancedALO",
        "energy": result.energy,
        "amplitude": result.amplitude,
        "certificate": result.certificate,
        "elapsed_ms": elapsed,
        "solution_sum": sum(result.solution),
        "regime": result.regime,
    }

def solve_nphard(Q, n):
    solver = NPHardSolver()
    t0 = time.perf_counter()
    result = solver.solve_qubo(Q, n)
    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "solver": "NPHardSolver",
        "energy": result.energy,
        "amplitude": result.amplitude,
        "certificate": result.certificate,
        "elapsed_ms": elapsed,
        "solution_sum": sum(result.solution),
        "regime": result.regime,
    }

def solve_ultimate(Q, n):
    solver = OmegaUltimate()
    t0 = time.perf_counter()
    result = solver.solve(Q, n)
    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "solver": "OmegaUltimate",
        "energy": result.energy,
        "amplitude": result.amplitude,
        "certificate": result.certificate,
        "elapsed_ms": elapsed,
        "solution_sum": sum(result.solution),
        "regime": result.regime,
        "best_solver": result.best_solver,
        "n_solvers": result.n_solvers_used,
    }


# ══════════════════════════════════════════════════════════════════════════════
# BENCHMARK RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_benchmark():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    problems = [
        ("random_qubo_20", lambda: generate_random_qubo(20)),
        ("random_qubo_50", lambda: generate_random_qubo(50)),
        ("random_qubo_100", lambda: generate_random_qubo(100)),
        ("maxcut_20", lambda: generate_maxcut_qubo(20)),
        ("maxcut_50", lambda: generate_maxcut_qubo(50)),
        ("maxcut_100", lambda: generate_maxcut_qubo(100)),
        ("mis_20", lambda: generate_mis_qubo(20)),
        ("mis_50", lambda: generate_mis_qubo(50)),
        ("mis_100", lambda: generate_mis_qubo(100)),
    ]

    results = {"timestamp": timestamp, "problems": []}

    print("=" * 100)
    print("  A.B.S.O.L.U.T.E. — SOLVER BENCHMARK")
    print(f"  {len(problems)} problems × 4 solvers")
    print("=" * 100)
    print()

    for prob_name, gen_fn in problems:
        Q = gen_fn()
        n = len(Q)

        print(f"  {prob_name} (n={n})")

        prob_results = {"name": prob_name, "n": n, "solvers": {}}

        # OmegaSolver
        try:
            r = solve_omega(Q, n)
            prob_results["solvers"]["OmegaSolver"] = r
            print(f"    OmegaSolver:    E={r['energy']:>10.4f}  P={r['amplitude']:.6f}  {r['elapsed_ms']:>8.1f}ms")
        except Exception as e:
            print(f"    OmegaSolver:    ERROR: {e}")
            prob_results["solvers"]["OmegaSolver"] = {"error": str(e)}

        # Enhanced ALO
        try:
            r = solve_alo(Q, n)
            prob_results["solvers"]["EnhancedALO"] = r
            print(f"    EnhancedALO:    E={r['energy']:>10.4f}  P={r['amplitude']:.6f}  {r['elapsed_ms']:>8.1f}ms")
        except Exception as e:
            print(f"    EnhancedALO:    ERROR: {e}")
            prob_results["solvers"]["EnhancedALO"] = {"error": str(e)}

        # NPHardSolver
        try:
            r = solve_nphard(Q, n)
            prob_results["solvers"]["NPHardSolver"] = r
            print(f"    NPHardSolver:   E={r['energy']:>10.4f}  P={r['amplitude']:.6f}  {r['elapsed_ms']:>8.1f}ms")
        except Exception as e:
            print(f"    NPHardSolver:   ERROR: {e}")
            prob_results["solvers"]["NPHardSolver"] = {"error": str(e)}

        # OmegaUltimate
        try:
            r = solve_ultimate(Q, n)
            prob_results["solvers"]["OmegaUltimate"] = r
            print(f"    OmegaUltimate:  E={r['energy']:>10.4f}  P={r['amplitude']:.6f}  {r['elapsed_ms']:>8.1f}ms  (best={r.get('best_solver', '?')})")
        except Exception as e:
            print(f"    OmegaUltimate:  ERROR: {e}")
            prob_results["solvers"]["OmegaUltimate"] = {"error": str(e)}

        # Find best
        valid = {k: v for k, v in prob_results["solvers"].items() if "energy" in v}
        if valid:
            best_solver = min(valid, key=lambda k: valid[k]["energy"])
            prob_results["best_solver"] = best_solver
            print(f"    → Best: {best_solver}")
        print()

        results["problems"].append(prob_results)

    # Save results
    json_path = RESULTS_DIR / f"benchmark_{timestamp}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print("=" * 90)
    print(f"  Results saved to: {json_path}")
    print("=" * 90)

    return results


if __name__ == "__main__":
    run_benchmark()
