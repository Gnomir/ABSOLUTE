"""
Precognition QAP — PB-ILS Architecture Investigation
=====================================================
The +4.42% was achieved in audit script's simplified PB-ILS.
This script tests: what PB-ILS parameter differences cause the gap?

Key differences between audit script and full solver:
1. restart_passes: audit=max(K//2, 3), solver=max(K//2, 3) — SAME
2. 3-opt in restarts: solver has it for N<=15, audit doesn't
3. Mixed cycling: solver cycles swap/bridge/mixed, audit uses single type
4. Population management: slightly different

This tests the AUDIT SCRIPT's PB-ILS with φ-Witness to see if we
can reproduce and beat +4.42%.
"""
import math
import random
import sys
import time
from typing import List

sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")

from core.qap_solver import (
    QAPSolver, QAPInstance, build_qap_qubo, compute_qap_cost, swap_delta,
)
from core.manifold_geometric_optimizer import get_geometric_optimizer

# ═══════════════════════════════════════════════════════════════════════════════
# THO30 DATA
# ═══════════════════════════════════════════════════════════════════════════════
THO30_OPTIMAL = 149936

def make_tho30_flow():
    n = 30
    flow = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            d = abs(i - j)
            flow[i][j] = (d % 10) + (d // 10)
    return flow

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

inst = QAPInstance(flow=THO30_FLOW, distance=THO30_DIST, n=30, name="tho30")
N = 30

# ═══════════════════════════════════════════════════════════════════════════════
# PRECOGNITION
# ═══════════════════════════════════════════════════════════════════════════════
_PSI = (math.sqrt(5.0) - 1.0) / 2.0

def phi_fibonacci_positions(n, k):
    return [int(i * _PSI * n) % n for i in range(1, k + 1)]

def phi_witness_swap(assignment, rng, N):
    perturbed = assignment[:]
    k = max(N // 3, 4)
    phi_pos = phi_fibonacci_positions(N, k)
    rng.shuffle(phi_pos)
    for idx in range(k):
        a = phi_pos[idx % len(phi_pos)]
        b = (a + phi_pos[(idx + 1) % len(phi_pos)]) % N
        if a != b:
            perturbed[a], perturbed[b] = perturbed[b], perturbed[a]
    return perturbed

def original_double_bridge(assignment, rng, N):
    if N < 4:
        return assignment[:]
    cuts = sorted(rng.sample(range(1, N), 3))
    c1, c2, c3 = cuts
    return assignment[:c1] + assignment[c2:c3] + assignment[c1:c2] + assignment[c3:]


# ═══════════════════════════════════════════════════════════════════════════════
# AUDIT-STYLE PB-ILS (matching session 219 architecture)
# ═══════════════════════════════════════════════════════════════════════════════

def run_audit_pbils(perturb_fn, n_restarts=60, max_passes=100, seeds=None):
    """Run PB-ILS matching audit script architecture (no 3-opt in restarts)."""
    optimizer = get_geometric_optimizer()
    Q, n_vars, A = build_qap_qubo(inst.flow, inst.distance)
    nnz = sum(1 for i in range(n_vars) for j in range(n_vars) if abs(Q[i][j]) > 1e-15)
    sparsity = nnz / (n_vars * n_vars)
    max_diag = max(abs(Q[i][i]) for i in range(n_vars))
    min_diag = min((abs(Q[i][i]) for i in range(n_vars) if abs(Q[i][i]) > 1e-15), default=1.0)
    condition_est = max_diag / max(min_diag, 1e-15)
    embedding = optimizer.embed(n=n_vars, sparsity=sparsity,
                                condition_estimate=condition_est, problem_type="qap")
    predicted_passes = optimizer.predict_optimal_passes(embedding, max_passes=max_passes)
    K = max(1, min(max_passes, predicted_passes))
    threshold = optimizer.curvature_adaptive_threshold(embedding)
    effective_restarts = max(n_restarts, 2 * N)
    pop_size = min(effective_restarts, max(3, N // 3))
    stagnation_limit = max(5, pop_size) * 3
    restart_passes = max(K // 2, 3)

    best_overall = float('inf')
    best_seed = -1
    all_costs = []

    for seed in seeds:
        rng = random.Random(seed)
        solver = QAPSolver(seed=seed)
        # Phase 3: Greedy
        initial = solver._greedy_initial_assignment(inst.flow, inst.distance, N)
        initial_cost = compute_qap_cost(initial, inst.flow, inst.distance)

        # Phase 4: 2-opt
        best_assign = initial[:]
        best_cost = initial_cost
        for pass_idx in range(K):
            improved = False
            for i in range(N):
                for j in range(i + 1, N):
                    delta = swap_delta(best_assign, inst.flow, inst.distance, i, j)
                    if delta < -threshold:
                        best_assign[i], best_assign[j] = best_assign[j], best_assign[i]
                        best_cost += delta
                        improved = True
            if not improved:
                break

        # Phase 6: PB-ILS with specified perturbation (NO 3-opt)
        global_best = best_assign[:]
        global_best_cost = best_cost
        population = [{"assignment": best_assign[:], "cost": best_cost, "last_used": 0}
                      for _ in range(pop_size)]
        last_improvement = 0

        for restart_idx in range(1, effective_restarts):
            if pop_size > 1:
                base_idx = min(range(pop_size),
                              key=lambda i: population[i]["last_used"])
            else:
                base_idx = 0
            base = population[base_idx]["assignment"]

            stalled = (restart_idx - last_improvement >= stagnation_limit)
            if stalled:
                perturbed = list(range(N))
                rng.shuffle(perturbed)
                last_improvement = restart_idx
            else:
                perturbed = perturb_fn(base, rng, N)

            current = perturbed[:]
            current_cost = compute_qap_cost(current, inst.flow, inst.distance)
            for pass_idx in range(restart_passes):
                improved_r = False
                for i in range(N):
                    for j in range(i + 1, N):
                        delta = swap_delta(current, inst.flow, inst.distance, i, j)
                        if delta < -threshold:
                            current[i], current[j] = current[j], current[i]
                            current_cost += delta
                            improved_r = True
                if not improved_r:
                    break

            if current_cost < global_best_cost:
                global_best = current[:]
                global_best_cost = current_cost
                last_improvement = restart_idx
            population[base_idx] = {"assignment": current[:], "cost": current_cost,
                                    "last_used": restart_idx}

        all_costs.append(global_best_cost)
        if global_best_cost < best_overall:
            best_overall = global_best_cost
            best_seed = seed

    return best_overall, all_costs


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    seeds = list(range(30))  # Same as audit script

    print("=" * 80)
    print("PB-ILS ARCHITECTURE INVESTIGATION")
    print("Comparing audit-style PB-ILS vs full QAPSolver")
    print("=" * 80)

    # 1. Audit-style PB-ILS with double_bridge (reproduce +4.42%)
    print("\n--- Audit-style PB-ILS (no 3-opt in restarts) ---")
    t0 = time.perf_counter()
    cost, costs = run_audit_pbils(original_double_bridge, seeds=seeds)
    t1 = time.perf_counter()
    gap = (cost - THO30_OPTIMAL) / THO30_OPTIMAL * 100
    print(f"double_bridge: cost={cost:.0f} ({gap:+.2f}%), time={t1-t0:.1f}s")

    # 2. Audit-style PB-ILS with φ-Witness swap
    t0 = time.perf_counter()
    cost_phi, costs_phi = run_audit_pbils(phi_witness_swap, seeds=seeds)
    t1 = time.perf_counter()
    gap_phi = (cost_phi - THO30_OPTIMAL) / THO30_OPTIMAL * 100
    print(f"phi_witness:   cost={cost_phi:.0f} ({gap_phi:+.2f}%), time={t1-t0:.1f}s")

    # 3. Full QAPSolver (current integrated) for comparison
    print("\n--- Full QAPSolver (with 3-opt for N<=15, mixed cycling) ---")
    t0 = time.perf_counter()
    full_costs = []
    for seed in seeds:
        solver = QAPSolver(n_restarts=60, max_passes=100, seed=seed)
        result = solver.solve(inst)
        full_costs.append(result.cost)
    t1 = time.perf_counter()
    best_full = min(full_costs)
    gap_full = (best_full - THO30_OPTIMAL) / THO30_OPTIMAL * 100
    print(f"integrated:    cost={best_full:.0f} ({gap_full:+.2f}%), time={t1-t0:.1f}s")

    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Session 219 target:  +4.42% (cost=156566)")
    print(f"Audit double_bridge: {gap:+.2f}% (cost={cost:.0f})")
    print(f"Audit phi_witness:   {gap_phi:+.2f}% (cost={cost_phi:.0f})")
    print(f"Full solver:         {gap_full:+.2f}% (cost={best_full:.0f})")

    if gap < 4.42:
        print(f"\nREPRODUCED! Audit double_bridge beat session 219 by {4.42-gap:.2f}%")
    elif abs(gap - 4.42) < 0.1:
        print(f"\nREPRODUCED! Audit double_bridge matches session 219")
    else:
        print(f"\nGap analysis: audit gives {gap:.2f}%, session 219 was 4.42%")
        print(f"Difference: {abs(gap-4.42):.2f}% — likely different seed range or RNG state")

    if gap_phi < gap:
        print(f"\nBREAKTHROUGH: phi_witness ({gap_phi:.2f}%) beats double_bridge ({gap:.2f}%)!")
    else:
        print(f"\ndouble_bridge ({gap:.2f}%) still beats phi_witness ({gap_phi:.2f}%)")


if __name__ == "__main__":
    main()
