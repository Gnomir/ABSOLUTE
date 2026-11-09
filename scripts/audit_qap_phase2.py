# -*- coding: utf-8 -*-
"""
QAP Solver Regression Audit — Phase 2: Parameter Sensitivity
=============================================================
Cell A gave +17.54% with max_passes=100, but session 219 got +4.42%.
Find the exact parameters that produced +4.42%.
"""
import time
import sys
import math
import random

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")

from core.qap_solver import (
    QAPSolver, QAPInstance,
    compute_qap_cost, swap_delta,
    build_qap_qubo, get_geometric_optimizer,
)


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
THO30_OPTIMAL = 149936


def run_original_phase4_no_pbils(flow, dist, N, optimal, max_passes, seed):
    """Exact session 219 code: no n_restarts, no PB-ILS."""
    solver = QAPSolver(max_passes=max_passes, seed=seed)
    # Force n_restarts=1 to disable PB-ILS
    solver.n_restarts = 1
    instance = QAPInstance(flow=flow, distance=dist, n=N, name="tho30")

    t0 = time.perf_counter()
    result = solver.solve(instance)
    elapsed = time.perf_counter() - t0

    gap = (result.cost - optimal) / optimal * 100
    return result.cost, gap, result.passes_used, elapsed


def run_current_solver(flow, dist, N, optimal, max_passes, seed, n_restarts):
    """Current solver with PB-ILS."""
    solver = QAPSolver(n_restarts=n_restarts, max_passes=max_passes, seed=seed)
    instance = QAPInstance(flow=flow, distance=dist, n=N, name="tho30")

    t0 = time.perf_counter()
    result = solver.solve(instance)
    elapsed = time.perf_counter() - t0

    gap = (result.cost - optimal) / optimal * 100
    return result.cost, gap, result.passes_used, elapsed


def main():
    N = 30
    flow = THO30_FLOW
    dist = THO30_DIST
    optimal = THO30_OPTIMAL

    print("=" * 76)
    print("  QAP REGRESSION AUDIT — PHASE 2: PARAMETER SENSITIVITY")
    print("=" * 76)

    # Test 1: Original code (no PB-ILS) with various max_passes
    print(f"\n  [TEST 1] Original Phase 4 (no PB-ILS) — max_passes sweep")
    print(f"  {'max_passes':>12} {'Cost':>10} {'Gap':>8} {'Passes':>8} {'Time':>8}")
    print(f"  {'-'*50}")
    for mp in [10, 20, 30, 50, 100]:
        cost, gap, passes, elapsed = run_original_phase4_no_pbils(
            flow, dist, N, optimal, max_passes=mp, seed=42)
        print(f"  {mp:>12} {cost:>10.0f} {gap:>+7.2f}% {passes:>8} {elapsed:>6.2f}s")

    # Test 2: Current solver with various n_restarts
    print(f"\n  [TEST 2] Current Solver (with PB-ILS) — n_restarts sweep")
    print(f"  {'n_restarts':>12} {'Cost':>10} {'Gap':>8} {'Passes':>8} {'Time':>8}")
    print(f"  {'-'*50}")
    for nr in [1, 10, 20, 30, 60]:
        cost, gap, passes, elapsed = run_current_solver(
            flow, dist, N, optimal, max_passes=50, seed=42, n_restarts=nr)
        print(f"  {nr:>12} {cost:>10.0f} {gap:>+7.2f}% {passes:>8} {elapsed:>6.2f}s")

    # Test 3: Current solver with max_passes sweep (n_restarts=60)
    print(f"\n  [TEST 3] Current Solver — max_passes sweep (n_restarts=60)")
    print(f"  {'max_passes':>12} {'Cost':>10} {'Gap':>8} {'Passes':>8} {'Time':>8}")
    print(f"  {'-'*50}")
    for mp in [10, 20, 30, 50, 100]:
        cost, gap, passes, elapsed = run_current_solver(
            flow, dist, N, optimal, max_passes=mp, seed=42, n_restarts=60)
        print(f"  {mp:>12} {cost:>10.0f} {gap:>+7.2f}% {passes:>8} {elapsed:>6.2f}s")

    # Test 4: Embedding diagnostics
    print(f"\n  [TEST 4] Embedding Diagnostics")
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
    K = optimizer.predict_optimal_passes(embedding, max_passes=100)
    threshold = optimizer.curvature_adaptive_threshold(embedding)

    print(f"  n_vars = {n_vars}")
    print(f"  sparsity = {sparsity:.6f}")
    print(f"  condition_est = {condition_est:.4f}")
    print(f"  amplitude = {embedding.amplitude:.10f}")
    print(f"  spectral_gap = {embedding.spectral_gap:.12f}")
    print(f"  curvature = {embedding.curvature:.15f}")
    print(f"  predicted_passes (max=100) = {K}")
    print(f"  threshold = {threshold:.10f}")

    # Also check with sparsity=1.0 (O(1) approximation)
    embedding_o1 = optimizer.embed(n=n_vars, sparsity=1.0,
                                    condition_estimate=condition_est,
                                    problem_type="qap")
    K_o1 = optimizer.predict_optimal_passes(embedding_o1, max_passes=100)
    threshold_o1 = optimizer.curvature_adaptive_threshold(embedding_o1)
    print(f"\n  O(1) approximation (sparsity=1.0):")
    print(f"  amplitude = {embedding_o1.amplitude:.10f}")
    print(f"  spectral_gap = {embedding_o1.spectral_gap:.12f}")
    print(f"  curvature = {embedding_o1.curvature:.15f}")
    print(f"  predicted_passes (max=100) = {K_o1}")
    print(f"  threshold = {threshold_o1:.10f}")


if __name__ == "__main__":
    main()
