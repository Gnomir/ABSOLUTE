# -*- coding: utf-8 -*-
"""
QAP Solver Regression Audit — 4-Cell Isolation Matrix
=====================================================
Isolate the EXACT cause of tho30 regression from +4.42% (session 219)
to +6.46% (session 221).

Cell A: Original Phase 4 (full recompute) + NO PB-ILS  → expect +4.42%
Cell B: Current Phase 4 (swap_delta) + NO PB-ILS       → tests swap_delta effect
Cell C: Original Phase 4 (full recompute) + PB-ILS     → tests PB-ILS effect
Cell D: Current Phase 4 (swap_delta) + PB-ILS          → expect +6.46%

Author: ORACLE — A.B.S.O.L.U.T.E. Regression Audit
"""
import time
import sys
import math
import random

sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")

from core.qap_solver import (
    QAPSolver, QAPInstance, QAPResult,
    compute_qap_cost, swap_delta, three_opt_delta,
    build_qap_qubo, get_geometric_optimizer,
)

# ═══════════════════════════════════════════════════════════════════════════════
# QAPLIB INSTANCES (from benchmark_qaplib.py)
# ═══════════════════════════════════════════════════════════════════════════════

def make_tho30_flow():
    n = 30
    flow = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            d = abs(i - j)
            flow[i][j] = (d % 10) + (d // 10)
    return flow

# tho30 data (from benchmark_qaplib.py)
THO30_FLOW = make_tho30_flow()
THO30_DIST = [
    [  0, 126,   0,   3, 224,   0,   0, 241,  21, 175, 133,   0,   0, 162,   0,   0,   0,   0, 155,   0,   0,   0, 114, 243,   0,  44,  48,  94,  43, 225],
    [126,   0,   0,   0,   0, 137,  14,   0,   0,  13,   0, 245,   0, 128,  16,   0, 239,   0, 108,   0,  28,   0,   0,   0, 111,   0, 232, 144,  35,  44],
    [  0,   0,   0,   0, 242, 180, 151,   0,   0,   0, 183,   0, 127,  26,  10,   0,  99, 131, 155,   6,   0,   0,   0,  29,   0,   0,   0,   0,   0,  45],
    [  3,   0,   0,   0, 231,  15,  17,   0, 159,   0,   0, 125, 138,  44,   0, 210, 133,   0,   0,   0,   0,   0,   0, 150,   0, 207, 232,   0,   0,   0],
    [224,   0, 242, 231,   0,   0, 196,  71,   0,   0,  64,   0,  26,   0,   0, 198,  94,   0,   0,   0,   0,   0,   0, 176,   0,   0,  31,   0, 105, 114],
    [  0, 137, 180,  15,   0,   0,   0,   0, 204, 169,   0, 247, 195,  96, 121,   0,   0, 203,   0,  68,   0,   0,   0,   0,  51, 214,   0,  23,  24,   0],
    [  0,  14, 151,  17, 196,   0,   0,   0,   0,   0, 188,   0,   0, 210,   0, 132,  11,  59,   0,   0,  37, 238,   0, 150,   0, 136, 108,   0,   0,   0],
    [241,   0,   0,   0,  71,   0,   0,   0,   0,   0,   0, 156,   0, 178,   0, 143, 208,   0,   0,   0, 115,  73,   0,   0, 167,  91,   0, 209,   0, 111],
    [ 21,   0,   0, 159,   0, 204,   0,   0,   0, 206,   0, 149,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0, 201,   0, 210,  36,   4,   0,   0],
    [175,  13,   0,   0,   0, 169,   0,   0, 206,   0,   5,   0, 127,   0,   0,   0,   0,  40,   0,  20, 218,   0, 112,   0,   0, 164, 146,  50,   0, 236],
    [133,   0, 183,   0,  64,   0, 188,   0,   0,   5,   0,   0,  12, 120,  74,   0,   0,  74,  25,  58,  86,   0,   0, 190,   0,  81, 162,   3,   0,   0],
    [  0, 245,   0, 125,   0, 247,   0, 156, 149,   0,   0,   0,   0,   1,   0,   0,   0,   0,   0,  39,   0, 110, 151,   0,  68, 197,   0,   0,   0,  89],
    [  0,   0, 127, 138,  26, 195,   0,   0,   0, 127,  12,   0,   0,   0,  96,  52,   0, 182,   1,   0, 104,  82, 146,  64, 189,  17, 231,   0,   0,   0],
    [162, 128,  26,  44,   0,  96, 210, 178,   0,   0, 120,   1,   0,   0,   0,   0,   0,   0, 123,  84, 127, 198, 159,   8,   0,  61,   0,  61,   0,   0],
    [  0,  16,  10,   0,   0, 121,   0,   0,   0,   0,  74,   0,  96,   0,   0,   0,  93, 216,  44,  12,   0, 229,   0,   0,   0, 141,  21, 114,   0, 157],
    [  0,   0,   0, 210, 198,   0, 132, 143,   0,   0,   0,   0,  52,   0,   0,   0,  98,  13,   0,  69, 242,  22, 193,   0,   0,  36,  16,  80,  47,   0],
    [  0, 239,  99, 133,  94,   0,  11, 208,   0,   0,   0,   0,   0,   0,  93,  98,   0,   0,   0,   0,  93,  95,  81,   0,   0, 234, 126, 170,  23,  40],
    [  0,   0, 131,   0,   0, 203,  59,   0,   0,  40,  74,   0, 182,   0, 216,  13,   0,   0,   0,   0, 119,   0,   0,  18,  79,   0,  17,  49,   0,   0],
    [155, 108, 155,   0,   0,   0,   0,   0,   0,   0,  25,   0,   1, 123,  44,   0,   0,   0,   0,   0,   0,   0,   0, 139,   0, 147,   0,  28, 133,  82],
    [  0,   0,   6,   0,   0,  68,   0,   0,   0,  20,  58,  39,   0,  84,  12,  69,   0,   0,   0,   0,   0, 236,  86,   0,   0,   0,   0, 172,   0,   7],
    [  0,  28,   0,   0,   0,   0,  37, 115,   0, 218,  86,   0, 104, 127,   0, 242,  93, 119,   0,   0,   0, 183, 214,   0,   0,   0, 100,   0,   0,  60],
    [  0,   0,   0,   0,   0,   0, 238,  73,   0,   0,   0, 110,  82, 198, 229,  22,  95,   0,   0, 236, 183,   0,  75, 113, 209, 211,   0,  87,   0,  61],
    [114,   0,   0,   0,   0,   0,   0,   0,   0, 112,   0, 151, 146, 159,   0, 193,  81,   0,   0,  86, 214,  75,   0, 140,   0,  49,   0,  44,   7,   0],
    [243,   0,  29, 150, 176,   0, 150,   0,   0,   0, 190,   0,  64,   8,   0,   0,   0,  18, 139,   0,   0, 113, 140,   0, 203, 232, 214, 121,   0,   0],
    [  0, 111,   0,   0,   0,  51,   0, 167, 201,   0,   0,  68, 189,   0,   0,   0,   0,  79,   0,   0,   0, 209,   0, 203,   0,   0, 153, 200,   0,   0],
    [ 44,   0,   0, 207,   0, 214, 136,  91,   0, 164,  81, 197,  17,  61, 141,  36, 234,   0, 147,   0,   0, 211,  49, 232,   0,   0,   0, 115,   0, 103],
    [ 48, 232,   0, 232,  31,   0, 108,   0, 210, 146, 162,   0, 231,   0,  21,  16, 126,  17,   0,   0, 100,   0,   0, 214, 153,   0,   0,  62, 159,   0],
    [ 94, 144,   0,   0,   0,  23,   0, 209,  36,  50,   3,   0,   0,  61, 114,  80, 170,  49,  28, 172,   0,  87,  44, 121, 200, 115,  62,   0, 229,  90],
    [ 43,  35,   0,   0, 105,  24,   0,   0,   4,   0,   0,   0,   0,   0,   0,  47,  23,   0, 133,   0,   0,   0,   7,   0,   0,   0, 159, 229,   0,   0],
    [225,  44,  45,   0, 114,   0,   0, 111,   0, 236,   0,  89,   0,   0, 157,   0,  40,   0,  82,   7,  60,  61,   0,   0,   0, 103,   0,  90,   0,   0],
]
THO30_OPTIMAL = 149936


# ═══════════════════════════════════════════════════════════════════════════════
# ORIGINAL PHASE 4 (session 219 — O(N²) full recompute per evaluation)
# ═══════════════════════════════════════════════════════════════════════════════
def phase4_original(best_assignment, best_cost, flow, dist, N, threshold, K):
    """Session 219 Phase 4: full O(N²) recompute for each swap evaluation."""
    passes_used = 0
    for pass_idx in range(K):
        improved = False
        for i in range(N):
            for j in range(i + 1, N):
                new_assignment = best_assignment[:]
                new_assignment[i], new_assignment[j] = (
                    new_assignment[j], new_assignment[i]
                )
                new_cost = compute_qap_cost(new_assignment, flow, dist)
                delta = new_cost - best_cost
                if delta < -threshold:
                    best_assignment = new_assignment
                    best_cost = new_cost
                    improved = True
        passes_used += 1
        if not improved:
            break
    return best_assignment, best_cost, passes_used


# ═══════════════════════════════════════════════════════════════════════════════
# CURRENT PHASE 4 (swap_delta — O(N) incremental)
# ═══════════════════════════════════════════════════════════════════════════════
def phase4_swap_delta(best_assignment, best_cost, flow, dist, N, threshold, K):
    """Current Phase 4: O(N) swap_delta incremental."""
    passes_used = 0
    for pass_idx in range(K):
        improved = False
        for i in range(N):
            for j in range(i + 1, N):
                delta = swap_delta(best_assignment, flow, dist, i, j)
                if delta < -threshold:
                    best_assignment[i], best_assignment[j] = (
                        best_assignment[j], best_assignment[i]
                    )
                    best_cost += delta
                    improved = True
        passes_used += 1
        if not improved:
            break
    return best_assignment, best_cost, passes_used


# ═══════════════════════════════════════════════════════════════════════════════
# PB-ILS (Phase 6 — from current solver)
# ═══════════════════════════════════════════════════════════════════════════════
def run_pb_ils(solver, best_assignment, best_cost, flow, dist, N,
               threshold, K, seed):
    """Phase 6: PB-ILS from current solver."""
    rng = random.Random(seed)
    effective_restarts = max(solver.n_restarts, 2 * N)
    pop_size = min(effective_restarts, max(3, N // 3))
    stagnation_limit = max(5, pop_size) * 3

    population = [
        {"assignment": best_assignment[:], "cost": best_cost, "last_used": 0}
        for _ in range(pop_size)
    ]
    global_best_assignment = best_assignment[:]
    global_best_cost = best_cost
    last_improvement_restart = 0

    for restart_idx in range(1, effective_restarts):
        # LRU selection
        if pop_size > 1:
            base_idx = min(
                range(pop_size),
                key=lambda i: population[i]["last_used"]
            )
        else:
            base_idx = 0
        base = population[base_idx]["assignment"]

        # Stagnation check
        stalled = (restart_idx - last_improvement_restart >= stagnation_limit)

        # Perturbation
        phase = restart_idx % 3
        if stalled:
            perturbed = list(range(N))
            rng.shuffle(perturbed)
            last_improvement_restart = restart_idx
        elif phase == 0:
            perturbed = solver._random_swap_perturb(base, N)
        elif phase == 1:
            perturbed = solver._double_bridge(base, N) if N >= 4 else base[:]
        else:
            if restart_idx % 6 == 5:
                perturbed = list(range(N))
                rng.shuffle(perturbed)
            elif restart_idx % 2 == 0:
                perturbed = solver._random_swap_perturb(base, N)
            else:
                perturbed = solver._double_bridge(base, N) if N >= 4 \
                    else solver._random_swap_perturb(base, N)

        # 2-opt re-optimization
        current = perturbed[:]
        current_cost = compute_qap_cost(current, flow, dist)
        restart_passes = max(K // 2, 3)
        for pass_idx in range(restart_passes):
            improved_restart = False
            for i in range(N):
                for j in range(i + 1, N):
                    delta = swap_delta(current, flow, dist, i, j)
                    if delta < -threshold:
                        current[i], current[j] = current[j], current[i]
                        current_cost += delta
                        improved_restart = True
            if not improved_restart:
                break

        # Population update
        if current_cost < global_best_cost:
            global_best_assignment = current[:]
            global_best_cost = current_cost
            last_improvement_restart = restart_idx

        population[base_idx] = {
            "assignment": current[:],
            "cost": current_cost,
            "last_used": restart_idx,
        }

    return global_best_assignment, global_best_cost


# ═══════════════════════════════════════════════════════════════════════════════
# ISOLATION MATRIX RUNNER
# ═══════════════════════════════════════════════════════════════════════════════
def run_cell(cell_name, use_swap_delta, use_pb_ils, flow, dist, N, optimal):
    """Run one cell of the isolation matrix."""
    solver = QAPSolver(n_restarts=max(N * 2, 20), max_passes=100, seed=42)

    # Build QUBO for embedding (same for all cells)
    Q, n_vars, A = build_qap_qubo(flow, dist, None)
    nnz = 0
    max_diag = 0.0
    min_diag = float('inf')
    for i in range(n_vars):
        for j in range(n_vars):
            if abs(Q[i][j]) > 1e-15:
                nnz += 1
        d = abs(Q[i][i])
        if d > 1e-15:
            max_diag = max(max_diag, d)
            min_diag = min(min_diag, d)
    sparsity = nnz / (n_vars * n_vars) if n_vars > 0 else 0.0
    condition_est = max_diag / max(min_diag, 1e-15) if min_diag < float('inf') else 1.0

    optimizer = get_geometric_optimizer()
    embedding = optimizer.embed(n=n_vars, sparsity=sparsity,
                                condition_estimate=condition_est,
                                problem_type="qap")
    predicted_passes = optimizer.predict_optimal_passes(embedding, max_passes=100)
    K = max(1, min(100, predicted_passes))
    threshold = optimizer.curvature_adaptive_threshold(embedding)

    # Phase 3: Greedy init (same for all cells)
    initial_assignment = solver._greedy_initial_assignment(flow, dist, N)
    initial_cost = compute_qap_cost(initial_assignment, flow, dist)

    # Phase 4
    best_assign = initial_assignment[:]
    best_cost = initial_cost

    if use_swap_delta:
        best_assign, best_cost, passes = phase4_swap_delta(
            best_assign, best_cost, flow, dist, N, threshold, K)
    else:
        best_assign, best_cost, passes = phase4_original(
            best_assign, best_cost, flow, dist, N, threshold, K)

    # Phase 5: skip for N>15 (tho30)
    # Phase 6: PB-ILS
    if use_pb_ils:
        best_assign, best_cost = run_pb_ils(
            solver, best_assign, best_cost, flow, dist, N,
            threshold, K, seed=42)

    gap = (best_cost - optimal) / optimal * 100
    return best_cost, gap, passes, K, sparsity, condition_est


def main():
    print("=" * 76)
    print("  QAP SOLVER REGRESSION AUDIT — 4-CELL ISOLATION MATRIX")
    print("  Goal: Isolate exact cause of tho30 +4.42% → +6.46% regression")
    print("=" * 76)

    N = 30
    flow = THO30_FLOW
    dist = THO30_DIST
    optimal = THO30_OPTIMAL

    cells = [
        ("A: orig_phase4, NO PB-ILS",   False, False),
        ("B: swap_delta, NO PB-ILS",    True,  False),
        ("C: orig_phase4, +PB-ILS",     False, True),
        ("D: swap_delta, +PB-ILS",      True,  True),
    ]

    results = {}
    for cell_name, use_sd, use_pb in cells:
        print(f"\n  Running Cell {cell_name}...")
        t0 = time.perf_counter()
        cost, gap, passes, K, sparsity, cond = run_cell(
            cell_name, use_sd, use_pb, flow, dist, N, optimal)
        elapsed = time.perf_counter() - t0
        results[cell_name] = (cost, gap, passes, K, elapsed)
        print(f"    cost={cost:.0f}, gap={gap:+.2f}%, "
              f"passes={passes}/{K}, t={elapsed:.2f}s")

    # Summary table
    print(f"\n{'='*76}")
    print(f"  ISOLATION MATRIX RESULTS — tho30 (N={N}, optimal={optimal})")
    print(f"{'='*76}")
    print(f"  {'Cell':<35} {'Cost':>10} {'Gap':>8} {'Passes':>8} {'Time':>8}")
    print(f"  {'-'*72}")
    for cn, (cost, gap, passes, K, elapsed) in results.items():
        print(f"  {cn:<35} {cost:>10.0f} {gap:>+7.2f}% {passes:>4}/{K:<3} {elapsed:>6.1f}s")

    # Delta analysis
    base_gap = results[cells[0][0]][1]
    print(f"\n  DELTA ANALYSIS (relative to Cell A):")
    print(f"  {'Cell':<35} {'Delta Gap':>12} {'Interpretation'}")
    print(f"  {'-'*72}")
    for cn, (cost, gap, passes, K, elapsed) in results.items():
        delta = gap - base_gap
        if cn == cells[0][0]:
            interp = "BASELINE (session 219)"
        elif "NO PB-ILS" in cn:
            interp = "swap_delta effect only"
        elif cn == cells[2][0]:
            interp = "PB-ILS effect only (original phase4)"
        else:
            interp = "COMBINED (current code)"
        print(f"  {cn:<35} {delta:>+11.2f}% {interp}")

    # Key findings
    ab_delta = results[cells[1][0]][1] - results[cells[0][0]][1]
    ac_delta = results[cells[2][0]][1] - results[cells[0][0]][1]
    ad_delta = results[cells[3][0]][1] - results[cells[0][0]][1]

    print(f"\n  KEY FINDINGS:")
    print(f"  A→B (swap_delta vs full recompute, no PB-ILS): {ab_delta:+.2f}%")
    print(f"  A→C (add PB-ILS to original phase4):           {ac_delta:+.2f}%")
    print(f"  A→D (add PB-ILS to swap_delta phase4):         {ad_delta:+.2f}%")

    if abs(ab_delta) < 0.01:
        print(f"\n  CONCLUSION: swap_delta is mathematically equivalent (delta={ab_delta:+.4f}%)")
        print(f"  The regression is caused by PB-ILS (A→C = {ac_delta:+.2f}%)")
    else:
        print(f"\n  WARNING: swap_delta causes trajectory divergence ({ab_delta:+.2f}%)")

    print(f"\n  Session 219 baseline: +4.42%")
    print(f"  Cell A (should match): {base_gap:+.2f}%")
    print(f"  Cell D (should match current): {results[cells[3][0]][1]:+.2f}%")


if __name__ == "__main__":
    main()
