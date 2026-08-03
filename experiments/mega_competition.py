"""
MEGA COMPETITION — 9 Solvers x 42 Problems = 378 Solver Runs
=============================================================================

All 9 QUBO-capable solvers compete on 42 diverse problems across 11 categories.
Time limit: 30s per solver per problem (hard cutoff).
Results: JSON + leaderboard table.

Categories:
  1. Random QUBO (6 problems): n=10,20,30,50,75,100
  2. MaxCut Sparse (6 problems): various n and densities
  3. MaxCut Weighted (3 problems): weighted edges
  4. Number Partitioning (3 problems): n=20,28,40
  5. Ising 2D (4 problems): 5x5,6x6,7x7,8x8
  6. Ising 3D (2 problems): 3x3x3,4x4x4
  7. MIS (4 problems): n=50,80,120,200
  8. 3-SAT (4 problems): n=30,40,50,75
  9. TSP (3 problems): n=8,10,12
  10. Portfolio (4 problems): various n/K
  11. Network Design (3 problems): n=8,10,15

Total: 42 problems x 9 solvers = 378 runs.

Author: ORACLE — Projection Optimization Theory
Date: August 2026
=============================================================================
"""

import sys
import json
import time
import random
import math
import concurrent.futures
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Tuple, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import (
    SOLVERS, edges_from_qubo, generate_random_qubo
)
from core.qubo_ops import compute_energy

RESULTS_DIR = Path(__file__).parent / "alo_calibration" / "results"
RESULTS_DIR.mkdir(exist_ok=True)

TIME_LIMIT_S = 30.0


# =============================================================================
# PROBLEM GENERATORS
# =============================================================================

def gen_maxcut(n: int, density: float, seed: int = 42) -> Tuple[List[List[float]], int]:
    """MaxCut QUBO on G(n, density)."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                Q[i][i] -= 1.0
                Q[j][j] -= 1.0
                Q[i][j] += 2.0
                Q[j][i] += 2.0
    return Q, n


def gen_weighted_maxcut(n: int, density: float, seed: int = 42) -> Tuple[List[List[float]], int]:
    """Weighted MaxCut on G(n, density) with weights U(1,10)."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                w = rng.uniform(1.0, 10.0)
                Q[i][i] -= w
                Q[j][j] -= w
                Q[i][j] += 2.0 * w
                Q[j][i] += 2.0 * w
    return Q, n


def gen_number_partition(n: int, seed: int = 42) -> Tuple[List[List[float]], int]:
    """Number Partitioning QUBO: minimize (S1-S2)^2."""
    rng = random.Random(seed)
    a = [rng.randint(1, 1000) for _ in range(n)]
    S = sum(a)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = 4.0 * a[i] * a[i] - 4.0 * S * a[i]
        for j in range(i + 1, n):
            val = 4.0 * a[i] * a[j]
            Q[i][j] = val
            Q[j][i] = val
    return Q, n


def gen_ising_2d(L: int, seed: int = 42) -> Tuple[List[List[float]], int]:
    """2D Ising Spin Glass on LxL lattice."""
    n = L * L
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for r in range(L):
        for c in range(L):
            i = r * L + c
            for dr, dc in [(1, 0), (0, 1)]:
                nr_, nc_ = r + dr, c + dc
                if nr_ < L and nc_ < L:
                    j = nr_ * L + nc_
                    j_val = rng.choice([-1.0, 1.0])
                    Q[i][j] += -4.0 * j_val
                    Q[j][i] += -4.0 * j_val
                    Q[i][i] += 2.0 * j_val
                    Q[j][j] += 2.0 * j_val
    return Q, n


def gen_ising_3d(L: int, seed: int = 42) -> Tuple[List[List[float]], int]:
    """3D Ising Spin Glass on LxLxL lattice."""
    n = L * L * L
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for x in range(L):
        for y in range(L):
            for z in range(L):
                i = x * L * L + y * L + z
                for dx, dy, dz in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
                    nx_, ny_, nz_ = x + dx, y + dy, z + dz
                    if nx_ < L and ny_ < L and nz_ < L:
                        j = nx_ * L * L + ny_ * L + nz_
                        j_val = rng.choice([-1.0, 1.0])
                        Q[i][j] += -4.0 * j_val
                        Q[j][i] += -4.0 * j_val
                        Q[i][i] += 2.0 * j_val
                        Q[j][j] += 2.0 * j_val
    return Q, n


def gen_mis(n: int, density: float, seed: int = 42) -> Tuple[List[List[float]], int]:
    """MIS QUBO: Q[i,i]=-1, Q[i,j]=2 for edges."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -1.0
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                Q[i][j] = 2.0
                Q[j][i] = 2.0
    return Q, n


def gen_3sat(n_vars: int, ratio: float = 4.26, seed: int = 42) -> Tuple[List[List[float]], int]:
    """3-SAT at phase transition as QUBO."""
    rng = random.Random(seed)
    n_clauses = int(n_vars * ratio)
    Q = [[0.0] * n_vars for _ in range(n_vars)]
    for _ in range(n_clauses):
        vars_c = rng.sample(range(n_vars), 3)
        signs = [rng.choice([True, False]) for _ in range(3)]
        for var, pos in zip(vars_c, signs):
            Q[var][var] += -1.0 if pos else 1.0
        for a in range(3):
            for b in range(a + 1, 3):
                va, pa = vars_c[a], signs[a]
                vb, pb = vars_c[b], signs[b]
                if va == vb:
                    continue
                sign = 1.0 if (pa == pb) else -1.0
                Q[va][vb] += sign * 0.5
                Q[vb][va] += sign * 0.5
    return Q, n_vars


def gen_tsp(n_cities: int, seed: int = 42) -> Tuple[List[List[float]], int]:
    """TSP QUBO encoding (n_cities^2 variables)."""
    N = n_cities
    n = N * N
    rng = random.Random(seed)
    coords = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(N)]
    dist = [[0.0] * N for _ in range(N)]
    for i in range(N):
        for j in range(N):
            dx = coords[i][0] - coords[j][0]
            dy = coords[i][1] - coords[j][1]
            dist[i][j] = math.sqrt(dx * dx + dy * dy)
    penalty = 1000.0
    Q = [[0.0] * n for _ in range(n)]
    for i in range(N):
        for j in range(N):
            if i != j:
                for t in range(N):
                    t_next = (t + 1) % N
                    idx_it = i * N + t
                    idx_jt = j * N + t_next
                    Q[idx_it][idx_jt] += dist[i][j] / 2
                    Q[idx_jt][idx_it] += dist[i][j] / 2
    for i in range(N):
        for t in range(N):
            Q[i * N + t][i * N + t] -= penalty
        for t1 in range(N):
            for t2 in range(t1 + 1, N):
                Q[i * N + t1][i * N + t2] += penalty
                Q[i * N + t2][i * N + t1] += penalty
    for t in range(N):
        for i in range(N):
            Q[i * N + t][i * N + t] -= penalty
        for i1 in range(N):
            for i2 in range(i1 + 1, N):
                Q[i1 * N + t][i2 * N + t] += penalty
                Q[i2 * N + t][i1 * N + t] += penalty
    return Q, n


def gen_portfolio(n_assets: int, k_select: int, seed: int = 42) -> Tuple[List[List[float]], int]:
    """Portfolio optimization QUBO."""
    rng = random.Random(seed)
    mu = [rng.uniform(0.03, 0.15) for _ in range(n_assets)]
    # Simple covariance
    Q = [[0.0] * n_assets for _ in range(n_assets)]
    risk = 0.5
    for i in range(n_assets):
        Q[i][i] += -mu[i] + risk * rng.uniform(0.01, 0.05)
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            cov = risk * rng.uniform(-0.01, 0.02)
            Q[i][j] += cov
            Q[j][i] += cov
    # Cardinality constraint
    P = float(n_assets) * max(abs(m) for m in mu)
    for i in range(n_assets):
        Q[i][i] += P * (1 - 2 * k_select)
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            Q[i][j] += P
            Q[j][i] += P
    return Q, n_assets


def gen_network(n_nodes: int, seed: int = 42) -> Tuple[List[List[float]], int]:
    """Network design QUBO (budget-constrained)."""
    rng = random.Random(seed)
    n_edges = n_nodes * (n_nodes - 1) // 2
    costs = [rng.uniform(1.0, 10.0) for _ in range(n_edges)]
    budget = 2 * n_nodes
    P_budget = 3.0 * sum(costs) / max(budget, 1)
    Q = [[0.0] * n_edges for _ in range(n_edges)]
    for e in range(n_edges):
        Q[e][e] = costs[e] + P_budget * (1 - 2 * budget)
    for e1 in range(n_edges):
        for e2 in range(e1 + 1, n_edges):
            Q[e1][e2] += P_budget
            Q[e2][e1] += P_budget
    return Q, n_edges


# =============================================================================
# PROBLEM SUITE (42 problems)
# =============================================================================

def build_problem_suite() -> List[Tuple[str, str, List[List[float]], int]]:
    """Build all 42 problems. Returns [(name, category, Q, n), ...]"""
    problems = []

    # Category 1: Random QUBO (6)
    for n_val, seed in [(10, 42), (20, 42), (30, 42), (50, 42), (75, 42), (100, 42)]:
        q_mat = generate_random_qubo(n_val, seed)
        problems.append((f"RandomQUBO_n{n_val}", "Random QUBO", q_mat, n_val))

    # Category 2: MaxCut Sparse (6)
    for n_val, dens, seed in [(30, 0.4, 42), (50, 0.3, 42), (80, 0.5, 777),
                               (100, 0.15, 42), (150, 0.08, 42), (200, 0.05, 2024)]:
        q_mat, nv = gen_maxcut(n_val, dens, seed)
        problems.append((f"MaxCut_n{n_val}_d{dens}", "MaxCut", q_mat, nv))

    # Category 3: Weighted MaxCut (3)
    for n_val, dens, seed in [(40, 0.4, 99), (60, 0.4, 999), (80, 0.3, 42)]:
        q_mat, nv = gen_weighted_maxcut(n_val, dens, seed)
        problems.append((f"WMaxCut_n{n_val}_d{dens}", "Weighted MaxCut", q_mat, nv))

    # Category 4: Number Partitioning (3)
    for n_val, seed in [(20, 42), (28, 42), (40, 42)]:
        q_mat, nv = gen_number_partition(n_val, seed)
        problems.append((f"NumPart_n{n_val}", "Number Partition", q_mat, nv))

    # Category 5: Ising 2D (4)
    for l_size, seed in [(5, 314), (6, 314), (7, 314), (8, 314)]:
        q_mat, nv = gen_ising_2d(l_size, seed)
        problems.append((f"Ising2D_{l_size}x{l_size}", "Ising 2D", q_mat, nv))

    # Category 6: Ising 3D (2)
    for l_size, seed in [(3, 271), (4, 271)]:
        q_mat, nv = gen_ising_3d(l_size, seed)
        problems.append((f"Ising3D_{l_size}x{l_size}x{l_size}", "Ising 3D", q_mat, nv))

    # Category 7: MIS (4)
    for n_val, dens, seed in [(50, 0.1, 42), (80, 0.08, 42), (120, 0.05, 2026), (200, 0.03, 42)]:
        q_mat, nv = gen_mis(n_val, dens, seed)
        problems.append((f"MIS_n{n_val}_d{dens}", "MIS", q_mat, nv))

    # Category 8: 3-SAT (4)
    for n_val, seed in [(30, 1337), (40, 1337), (50, 1337), (75, 1337)]:
        q_mat, nv = gen_3sat(n_val, 4.26, seed)
        problems.append((f"3SAT_n{n_val}", "3-SAT", q_mat, nv))

    # Category 9: TSP (3)
    for n_cities, seed in [(8, 42), (10, 42), (12, 42)]:
        q_mat, nv = gen_tsp(n_cities, seed)
        problems.append((f"TSP_n{n_cities}", "TSP", q_mat, nv))

    # Category 10: Portfolio (4)
    for n_assets, k, seed in [(30, 8, 42), (50, 10, 42), (80, 15, 42), (100, 20, 2026)]:
        q_mat, nv = gen_portfolio(n_assets, k, seed)
        problems.append((f"Portfolio_n{n_assets}_K{k}", "Portfolio", q_mat, nv))

    # Category 11: Network Design (3)
    for n_nodes, seed in [(8, 42), (10, 42), (15, 42)]:
        q_mat, nv = gen_network(n_nodes, seed)
        problems.append((f"Network_n{n_nodes}", "Network", q_mat, nv))

    return problems


# =============================================================================
# RUNNER
# =============================================================================

def run_solver_safe(solver_fn, Q, n, edges, time_limit=TIME_LIMIT_S):
    """Run solver with hard timeout via ThreadPoolExecutor."""
    t0 = time.perf_counter()
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = executor.submit(solver_fn, Q, n, edges)
    try:
        result = future.result(timeout=time_limit)
    except concurrent.futures.TimeoutError:
        executor.shutdown(wait=False, cancel_futures=True)
        elapsed = time.perf_counter() - t0
        return {
            "energy": float("inf"),
            "elapsed_s": elapsed,
            "solution": [],
            "status": "TIMEOUT",
        }
    except Exception as ex:
        executor.shutdown(wait=False, cancel_futures=True)
        return {
            "energy": float("inf"),
            "elapsed_s": 0,
            "solution": [],
            "status": f"ERROR:{type(ex).__name__}",
        }
    executor.shutdown(wait=False)
    elapsed = time.perf_counter() - t0
    sol = result.get("solution", [])
    if sol:
        e_check = compute_energy(Q, sol, n)
    else:
        e_check = float("inf")
    return {
        "energy": e_check,
        "elapsed_s": elapsed,
        "solution": sol,
        "amplitude": result.get("amplitude", 1.0),
        "status": "OK",
    }


def main():
    print("=" * 100)
    print("  A.B.S.O.L.U.T.E. MEGA COMPETITION")
    print("  9 Solvers x 42 Problems = 378 Runs")
    print(f"  Time limit: {TIME_LIMIT_S}s per solver per problem")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 100)

    # Build problems
    print("\n  Building problem suite...")
    problems = build_problem_suite()
    print(f"  {len(problems)} problems ready.\n")

    # Track results
    wins = {name: 0 for name, _ in SOLVERS}
    total_energy = {name: 0.0 for name, _ in SOLVERS}
    total_time = {name: 0.0 for name, _ in SOLVERS}
    errors = {name: 0 for name, _ in SOLVERS}
    results_all = []

    # Category tracking
    cat_wins: Dict[str, Dict[str, int]] = {}

    for idx, (prob_name, category, Q, n) in enumerate(problems, 1):
        edges = edges_from_qubo(Q, n)
        print(f"  [{idx:2d}/{len(problems)}] {prob_name:30s} (n={n:4d}, cat={category})")

        best_energy = float("inf")
        best_solver = ""
        prob_results = []

        for solver_name, solver_fn in SOLVERS:
            r = run_solver_safe(solver_fn, Q, n, edges)
            e = float(r["energy"])
            t = float(r["elapsed_s"])
            status = str(r["status"])

            if status == "OK" and e < best_energy:
                best_energy = e
                best_solver = solver_name

            if status == "OK":
                total_energy[solver_name] += e
                total_time[solver_name] += t
            else:
                errors[solver_name] += 1

            prob_results.append({
                "solver": solver_name,
                "energy": e if e != float("inf") else None,
                "time_s": round(t, 4),
                "status": status,
            })

        # Award win
        if best_solver:
            wins[best_solver] += 1
            if category not in cat_wins:
                cat_wins[category] = {name: 0 for name, _ in SOLVERS}
            cat_wins[category][best_solver] += 1

        # Print result line
        if best_solver:
            print(f"         -> Champion: {best_solver:25s} E={best_energy:.4f}")
        else:
            print(f"         -> No valid result")

        results_all.append({
            "problem": prob_name,
            "category": category,
            "n": n,
            "champion": best_solver,
            "best_energy": best_energy if best_energy != float("inf") else None,
            "results": prob_results,
        })

    # ==========================================================================
    # LEADERBOARD
    # ==========================================================================
    print("\n" + "=" * 100)
    print("  FINAL LEADERBOARD")
    print("=" * 100)
    print(f"\n  {'Rank':<5} {'Solver':<28} {'Wins':<6} {'Errors':<8} {'Avg Time (s)':<14}")
    print("  " + "-" * 70)

    ranked = sorted(wins.items(), key=lambda x: -x[1])
    for rank, (solver_name, w) in enumerate(ranked, 1):
        n_ok = len(problems) - errors[solver_name]
        avg_t = total_time[solver_name] / max(n_ok, 1)
        bar = "#" * w
        print(f"  {rank:<5} {solver_name:<28} {w:<6} {errors[solver_name]:<8} {avg_t:<14.3f} {bar}")

    # Category champions
    print(f"\n  {'='*100}")
    print("  CATEGORY CHAMPIONS")
    print(f"  {'='*100}")
    for cat, solver_wins in sorted(cat_wins.items()):
        champ = max(solver_wins.items(), key=lambda x: x[1])
        n_probs_in_cat = sum(1 for _, c, _, _ in problems if c == cat)
        print(f"  {cat:<20s}: {champ[0]:<28s} ({champ[1]}/{n_probs_in_cat} wins)")

    # Save JSON
    output = {
        "timestamp": datetime.now().isoformat(),
        "benchmark": "mega_competition_42_problems",
        "n_problems": len(problems),
        "n_solvers": len(SOLVERS),
        "time_limit_s": TIME_LIMIT_S,
        "leaderboard": ranked,
        "category_champions": {
            cat: max(sw.items(), key=lambda x: x[1])[0]
            for cat, sw in cat_wins.items()
        },
        "problems": results_all,
    }
    fname = RESULTS_DIR / f"mega_competition_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str, ensure_ascii=False)

    print(f"\n  Results saved: {fname}")
    print("=" * 100)
    print("  COMPETITION COMPLETE")
    print("=" * 100)


if __name__ == "__main__":
    main()
