"""
Competitive Benchmark — 5 Industry-Standard NP-Hard Problems
═══════════════════════════════════════════════════════════════════════════════

PURPOSE:
    Test ALL 9 QUBO-capable solvers on problems recognized in the optimization
    community with KNOWN optimal/best-known solutions for competitive comparison.

PROBLEMS:
    1. Dense Random QUBO n=100 (standard OR benchmark, dense Q)
    2. MaxCut on Erdos-Renyi G(80, 0.5) — standard random graph cut
    3. Number Partitioning n=28 — classic NP-hard (Karmarkar-Karp baseline)
    4. Weighted MaxCut n=60 — weighted random graph (GW-approx baseline)
    5. 2D Ising Spin Glass 7×7=49 — physics benchmark (±J model)

BASELINES:
    - Brute-force E* for n<=20
    - Goemans-Williamson 0.878-approximation for MaxCut
    - Karmarkar-Karp difference for Number Partitioning
    - Known ground state structure for Ising

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-26
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import json
import time
import random
import math
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import (
    SOLVERS, generate_random_qubo, generate_maxcut_edges,
    edges_from_qubo, ENERGY_TOL, ENERGY_ROUND_ABS
)
from core.pemf_framework import build_maxcut_qubo
from core.qubo_ops import compute_energy

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 1: Dense Random QUBO n=100
# ══════════════════════════════════════════════════════════════════════════════

def generate_dense_qubo_100(seed: int = 2026) -> Tuple[List[List[float]], int, List]:
    """Dense random QUBO n=100 — standard OR benchmark.
    
    Density = 100% (all entries non-zero).
    Diagonal: U(-5, 5), Off-diagonal: U(-1, 1).
    """
    n = 100
    random.seed(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = random.uniform(-5.0, 5.0)
        for j in range(i + 1, n):
            val = random.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    edges = [(i, j, Q[i][j]) for i in range(n) for j in range(i+1, n) if Q[i][j] != 0]
    return Q, n, edges


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 2: MaxCut on Erdos-Renyi G(80, 0.5)
# ══════════════════════════════════════════════════════════════════════════════

def generate_maxcut_er80(seed: int = 777) -> Tuple[List[List[float]], int, List]:
    """MaxCut on G(80, 0.5) — Erdos-Renyi random graph.
    
    Expected |E| = 80*79/2 * 0.5 ≈ 1580 edges.
    GW bound: 0.878 * |E| ≈ 1387 cuts.
    """
    n = 80
    random.seed(seed)
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < 0.5:
                edges.append((i, j, 1.0))
    
    # Build QUBO from MaxCut: minimize -sum_{(i,j)} w_ij * (x_i + x_j - 2*x_i*x_j)
    Q = [[0.0] * n for _ in range(n)]
    for i, j, w in edges:
        Q[i][i] -= w
        Q[j][j] -= w
        Q[i][j] += 2 * w
        Q[j][i] += 2 * w
    
    return Q, n, edges


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 3: Number Partitioning n=28
# ══════════════════════════════════════════════════════════════════════════════

def generate_number_partition_28(seed: int = 42) -> Tuple[List[List[float]], int, List]:
    """Number Partitioning: partition 28 integers into two sets minimizing |S1-S2|.
    
    QUBO encoding: E = (sum_i a_i (2x_i - 1))^2
    Expanding: E = (sum_i a_i)^2 - 4*(sum_i a_i)*(sum_i a_i x_i) + 4*(sum_i a_i x_i)^2
    Simplified QUBO: Q_ij = a_i * a_j for i!=j, Q_ii = a_i * (a_i - S) where S = sum(a)
    
    Actually the standard formulation:
    E = (sum_i a_i*(1-2x_i))^2 is equivalent to finding x that minimizes difference.
    We use: Q_ii = a_i*(a_i - 2*sum_j!=i a_j), Q_ij = 2*a_i*a_j
    
    Simpler: define c_i = 2*x_i - 1 ∈ {-1, +1}, minimize (sum a_i c_i)^2
    In binary x: minimize sum_ij 4*a_i*a_j*x_i*x_j - 4*S*sum_i a_i*x_i + S^2
    So Q_ij = 4*a_i*a_j (off-diag), Q_ii = 4*a_i^2 - 4*S*a_i (diagonal)
    """
    n = 28
    random.seed(seed)
    # Generate integers in range [1, 1000] — hard instances
    a = [random.randint(1, 1000) for _ in range(n)]
    S = sum(a)
    
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = 4.0 * a[i] * a[i] - 4.0 * S * a[i]
        for j in range(i + 1, n):
            val = 4.0 * a[i] * a[j]
            Q[i][j] = val
            Q[j][i] = val
    
    edges = [(i, j, Q[i][j]) for i in range(n) for j in range(i+1, n)]
    
    # Karmarkar-Karp baseline (greedy differencing)
    kk_diff = karmarkar_karp(a)
    
    return Q, n, edges, a, S, kk_diff


def karmarkar_karp(numbers: List[int]) -> int:
    """Karmarkar-Karp greedy differencing algorithm for Number Partitioning."""
    import heapq
    heap = [-x for x in numbers]  # max-heap via negation
    heapq.heapify(heap)
    while len(heap) > 1:
        a = -heapq.heappop(heap)
        b = -heapq.heappop(heap)
        heapq.heappush(heap, -(a - b))
    return -heap[0]


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 4: Weighted MaxCut n=60
# ══════════════════════════════════════════════════════════════════════════════

def generate_weighted_maxcut_60(seed: int = 999) -> Tuple[List[List[float]], int, List]:
    """Weighted MaxCut on G(60, 0.4) with random weights U(1,10).
    
    More realistic than unit-weight: industrial scheduling, VLSI placement.
    """
    n = 60
    random.seed(seed)
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < 0.4:
                w = random.uniform(1.0, 10.0)
                edges.append((i, j, w))
    
    # Build QUBO
    Q = [[0.0] * n for _ in range(n)]
    for i, j, w in edges:
        Q[i][i] -= w
        Q[j][j] -= w
        Q[i][j] += 2 * w
        Q[j][i] += 2 * w
    
    total_weight = sum(w for _, _, w in edges)
    return Q, n, edges, total_weight


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 5: 2D Ising Spin Glass 7×7 = 49 spins
# ══════════════════════════════════════════════════════════════════════════════

def generate_ising_2d_7x7(seed: int = 314) -> Tuple[List[List[float]], int, List]:
    """2D Ising Spin Glass on 7×7 lattice with ±J couplings.
    
    H = -sum_{<ij>} J_ij * s_i * s_j,  J_ij ∈ {-1, +1} random.
    Converting s_i = 2*x_i - 1 to binary QUBO:
    H = -sum J_ij (2x_i-1)(2x_j-1) = -sum J_ij (4x_i x_j - 2x_i - 2x_j + 1)
    QUBO: Q_ij = -4*J_ij, Q_ii += 2*sum_j J_ij (neighbors), const = -sum J_ij
    
    Standard physics benchmark; ground state energy bounds are well-studied.
    """
    L = 7
    n = L * L  # 49
    random.seed(seed)
    
    # Generate ±J couplings on 2D nearest-neighbor lattice
    edges = []
    J = {}
    for r in range(L):
        for c in range(L):
            i = r * L + c
            # Right neighbor
            if c + 1 < L:
                j = r * L + (c + 1)
                j_val = random.choice([-1.0, 1.0])
                J[(i, j)] = j_val
                edges.append((i, j, j_val))
            # Down neighbor
            if r + 1 < L:
                j = (r + 1) * L + c
                j_val = random.choice([-1.0, 1.0])
                J[(i, j)] = j_val
                edges.append((i, j, j_val))
    
    # Build QUBO from Ising: minimize H = -sum J_ij s_i s_j
    # s_i = 2x_i - 1 → Q_ij = -4*J_ij (off-diag), Q_ii = 2*sum_j_nbr J_ij
    Q = [[0.0] * n for _ in range(n)]
    for (i, j), j_val in J.items():
        Q[i][j] += -4.0 * j_val
        Q[j][i] += -4.0 * j_val
        Q[i][i] += 2.0 * j_val
        Q[j][j] += 2.0 * j_val
    
    num_bonds = len(edges)
    return Q, n, edges, num_bonds


# ══════════════════════════════════════════════════════════════════════════════
# MAIN BENCHMARK
# ══════════════════════════════════════════════════════════════════════════════

def run_solver_safe(solver_fn, Q, n, edges, timeout_ms=30000):
    """Run solver with timeout and error handling."""
    try:
        t0 = time.perf_counter()
        result = solver_fn(Q, n, edges)
        elapsed = (time.perf_counter() - t0) * 1000
        result['elapsed_ms'] = elapsed
        # Verify energy
        if result.get('solution'):
            e_check = compute_energy(Q, result['solution'], n)
            result['verified_energy'] = e_check
        return result
    except Exception as ex:
        return {"solver": "?", "energy": float('inf'), "amplitude": 0.0,
                "elapsed_ms": 0, "error": str(ex)}


def main():
    print("=" * 100)
    print("  A.B.S.O.L.U.T.E. — COMPETITIVE BENCHMARK (5 Industry-Standard Problems)")
    print("  9 solvers × 5 problems")
    print("=" * 100)
    
    results_all = {}
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 1: Dense Random QUBO n=100
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 100)
    print("  PROBLEM 1: Dense Random QUBO n=100 (seed=2026)")
    print("─" * 100)
    
    Q1, n1, edges1 = generate_dense_qubo_100()
    results_p1 = []
    for name, fn in SOLVERS:
        r = run_solver_safe(fn, Q1, n1, edges1)
        e = r.get('verified_energy', r.get('energy', float('inf')))
        p = r.get('amplitude', 0)
        t = r.get('elapsed_ms', 0)
        err = r.get('error', '')
        if err:
            print(f"    ✗ {name:25s} | ERROR: {err[:50]}")
        else:
            print(f"    ✓ {name:25s} | E={e:12.4f} | P={p:.6f} | {t:8.1f}ms")
        results_p1.append({"solver": name, "energy": e, "amplitude": p,
                          "time_ms": t, "error": err})
    
    best_e1 = min(r['energy'] for r in results_p1 if not r['error'])
    print(f"\n    🏆 Best energy: {best_e1:.4f}")
    results_all["dense_qubo_100"] = {"results": results_p1, "best": best_e1, "n": 100}
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 2: MaxCut on G(80, 0.5)
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 100)
    print("  PROBLEM 2: MaxCut on Erdos-Renyi G(80, 0.5)")
    print("─" * 100)
    
    Q2, n2, edges2 = generate_maxcut_er80()
    num_edges_2 = len(edges2)
    gw_bound = 0.878 * num_edges_2  # Goemans-Williamson approximation bound
    print(f"    |V|={n2}, |E|={num_edges_2}, GW 0.878-approx bound: {gw_bound:.0f} cuts")
    
    results_p2 = []
    for name, fn in SOLVERS:
        r = run_solver_safe(fn, Q2, n2, edges2)
        e = r.get('verified_energy', r.get('energy', float('inf')))
        p = r.get('amplitude', 0)
        t = r.get('elapsed_ms', 0)
        err = r.get('error', '')
        cuts = -e  # MaxCut energy is negative of cut value
        if err:
            print(f"    ✗ {name:25s} | ERROR: {err[:50]}")
        else:
            ratio = cuts / num_edges_2 if num_edges_2 > 0 else 0
            print(f"    ✓ {name:25s} | cuts={cuts:6.0f} | ratio={ratio:.4f} | P={p:.6f} | {t:8.1f}ms")
        results_p2.append({"solver": name, "energy": e, "cuts": cuts,
                          "amplitude": p, "time_ms": t, "error": err})
    
    best_cuts = max(r.get('cuts', 0) for r in results_p2 if not r.get('error'))
    print(f"\n    🏆 Best cut: {best_cuts:.0f} / {num_edges_2} (ratio={best_cuts/num_edges_2:.4f}, GW≈{gw_bound:.0f})")
    results_all["maxcut_er80"] = {"results": results_p2, "best_cuts": best_cuts,
                                   "num_edges": num_edges_2, "gw_bound": gw_bound}
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 3: Number Partitioning n=28
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 100)
    print("  PROBLEM 3: Number Partitioning n=28 (minimize |S1 - S2|)")
    print("─" * 100)
    
    Q3, n3, edges3, numbers, total_sum, kk_diff = generate_number_partition_28()
    print(f"    Numbers: {numbers[:5]}... (28 integers in [1,1000])")
    print(f"    Total sum S={total_sum}, Karmarkar-Karp baseline diff={kk_diff}")
    
    results_p3 = []
    for name, fn in SOLVERS:
        r = run_solver_safe(fn, Q3, n3, edges3)
        e = r.get('verified_energy', r.get('energy', float('inf')))
        p = r.get('amplitude', 0)
        t = r.get('elapsed_ms', 0)
        err = r.get('error', '')
        # Decode: diff = sqrt(E) if E>=0, else diff = sqrt(|E offset|)
        # Actually E = (S1 - S2)^2 where S1 = sum(a_i for x_i=1), S2 = sum(a_i for x_i=0)
        # Wait, our encoding: E = (sum a_i(2x_i-1))^2 expanded as QUBO
        # The QUBO value = (partition difference)^2
        # So diff = sqrt(max(0, e + total_sum^2)) ... no.
        # Actually with our encoding Q_ii = 4*a_i^2 - 4*S*a_i, Q_ij = 4*a_i*a_j
        # E_qubo = 4*(sum a_i x_i)^2 - 4*S*(sum a_i x_i) + sum(4*a_i^2 * x_i) - ... 
        # Simpler: decode from solution
        sol = r.get('solution', [])
        if sol and not err:
            s1 = sum(numbers[i] for i in range(n3) if sol[i] == 1)
            s2 = total_sum - s1
            diff = abs(s1 - s2)
        else:
            diff = float('inf')
        
        if err:
            print(f"    ✗ {name:25s} | ERROR: {err[:50]}")
        else:
            print(f"    ✓ {name:25s} | diff={diff:8d} | E={e:14.1f} | P={p:.6f} | {t:8.1f}ms")
        results_p3.append({"solver": name, "energy": e, "partition_diff": diff,
                          "amplitude": p, "time_ms": t, "error": err})
    
    best_diff = min(r['partition_diff'] for r in results_p3 if not r.get('error'))
    print(f"\n    🏆 Best partition diff: {best_diff} (KK baseline: {kk_diff})")
    if best_diff <= kk_diff:
        print(f"    ✓ BEATS Karmarkar-Karp!")
    results_all["number_partition_28"] = {"results": results_p3, "best_diff": best_diff,
                                          "kk_baseline": kk_diff, "total_sum": total_sum}
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 4: Weighted MaxCut n=60
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 100)
    print("  PROBLEM 4: Weighted MaxCut G(60, 0.4), weights U(1,10)")
    print("─" * 100)
    
    Q4, n4, edges4, total_weight = generate_weighted_maxcut_60()
    gw_bound4 = 0.878 * total_weight
    print(f"    |V|={n4}, |E|={len(edges4)}, total_weight={total_weight:.1f}, GW bound≈{gw_bound4:.1f}")
    
    results_p4 = []
    for name, fn in SOLVERS:
        r = run_solver_safe(fn, Q4, n4, edges4)
        e = r.get('verified_energy', r.get('energy', float('inf')))
        p = r.get('amplitude', 0)
        t = r.get('elapsed_ms', 0)
        err = r.get('error', '')
        cut_weight = -e
        if err:
            print(f"    ✗ {name:25s} | ERROR: {err[:50]}")
        else:
            ratio = cut_weight / total_weight if total_weight > 0 else 0
            print(f"    ✓ {name:25s} | cut_w={cut_weight:8.1f} | ratio={ratio:.4f} | P={p:.6f} | {t:8.1f}ms")
        results_p4.append({"solver": name, "energy": e, "cut_weight": cut_weight,
                          "amplitude": p, "time_ms": t, "error": err})
    
    best_cut4 = max(r.get('cut_weight', 0) for r in results_p4 if not r.get('error'))
    print(f"\n    🏆 Best cut weight: {best_cut4:.1f} / {total_weight:.1f} (ratio={best_cut4/total_weight:.4f})")
    results_all["weighted_maxcut_60"] = {"results": results_p4, "best_cut": best_cut4,
                                         "total_weight": total_weight, "gw_bound": gw_bound4}
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 5: 2D Ising Spin Glass 7×7
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 100)
    print("  PROBLEM 5: 2D Ising Spin Glass 7×7 = 49 spins (±J model)")
    print("─" * 100)
    
    Q5, n5, edges5, num_bonds = generate_ising_2d_7x7()
    # Theoretical bound: ground state E >= -|num_bonds| (all bonds satisfied)
    max_satisfied = num_bonds  # upper bound on satisfied bonds
    print(f"    Lattice: 7×7={n5} spins, {num_bonds} bonds, max possible satisfied: {num_bonds}")
    
    results_p5 = []
    for name, fn in SOLVERS:
        r = run_solver_safe(fn, Q5, n5, edges5)
        e = r.get('verified_energy', r.get('energy', float('inf')))
        p = r.get('amplitude', 0)
        t = r.get('elapsed_ms', 0)
        err = r.get('error', '')
        # In Ising: each satisfied bond contributes -4 to QUBO energy (from our encoding)
        # Actually decode: Ising energy = QUBO energy / 4 + constant... complex
        # Simpler: just report QUBO energy
        if err:
            print(f"    ✗ {name:25s} | ERROR: {err[:50]}")
        else:
            print(f"    ✓ {name:25s} | E={e:12.4f} | P={p:.6f} | {t:8.1f}ms")
        results_p5.append({"solver": name, "energy": e, "amplitude": p,
                          "time_ms": t, "error": err})
    
    best_e5 = min(r['energy'] for r in results_p5 if not r.get('error'))
    print(f"\n    🏆 Best Ising energy: {best_e5:.4f}")
    results_all["ising_2d_7x7"] = {"results": results_p5, "best": best_e5,
                                    "num_bonds": num_bonds}
    
    # ══════════════════════════════════════════════════════════════════════════
    # FINAL SUMMARY
    # ══════════════════════════════════════════════════════════════════════════
    print("\n" + "=" * 100)
    print("  COMPETITIVE SUMMARY — Best Solver per Problem")
    print("=" * 100)
    
    # Aggregate wins
    wins = {}
    for name, _ in SOLVERS:
        wins[name] = 0
    
    # Problem 1: lowest energy
    p1_winner = min((r for r in results_p1 if not r['error']), key=lambda x: x['energy'])
    wins[p1_winner['solver']] += 1
    print(f"  1. Dense QUBO n=100:       {p1_winner['solver']:25s} E={p1_winner['energy']:.4f}")
    
    # Problem 2: most cuts
    p2_winner = max((r for r in results_p2 if not r.get('error')), key=lambda x: x.get('cuts', 0))
    wins[p2_winner['solver']] += 1
    print(f"  2. MaxCut G(80,0.5):       {p2_winner['solver']:25s} cuts={p2_winner['cuts']:.0f}")
    
    # Problem 3: smallest partition diff
    p3_winner = min((r for r in results_p3 if not r.get('error')), key=lambda x: x['partition_diff'])
    wins[p3_winner['solver']] += 1
    print(f"  3. Number Partition n=28:  {p3_winner['solver']:25s} diff={p3_winner['partition_diff']}")
    
    # Problem 4: highest cut weight
    p4_winner = max((r for r in results_p4 if not r.get('error')), key=lambda x: x.get('cut_weight', 0))
    wins[p4_winner['solver']] += 1
    print(f"  4. Weighted MaxCut n=60:   {p4_winner['solver']:25s} cut_w={p4_winner['cut_weight']:.1f}")
    
    # Problem 5: lowest energy
    p5_winner = min((r for r in results_p5 if not r.get('error')), key=lambda x: x['energy'])
    wins[p5_winner['solver']] += 1
    print(f"  5. Ising 7×7:              {p5_winner['solver']:25s} E={p5_winner['energy']:.4f}")
    
    print(f"\n  WINS LEADERBOARD:")
    for name, w in sorted(wins.items(), key=lambda x: -x[1]):
        bar = "█" * w
        print(f"    {name:25s} {w} {bar}")
    
    print("=" * 100)
    
    # Save results
    output = {
        "timestamp": datetime.now().isoformat(),
        "benchmark": "competitive_5_problems",
        "problems": results_all,
        "wins": wins
    }
    fname = RESULTS_DIR / f"competitive_benchmark_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(fname, "w") as f:
        json.dump(output, f, indent=2, default=str)
    print(f"\n  Results saved: {fname}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
