# -*- coding: utf-8 -*-
"""
CRITICAL DIAGNOSTIC: Run the EXACT session 219 algorithm (commit 212a6d3)
with the ONLY change being curvature → amplitude_sensitivity (field rename).

This determines whether the +4.42% baseline is reproducible with current
infrastructure or whether it was from uncommitted code.
"""
from core.qap_solver import (
    build_qap_qubo, compute_qap_cost, QAPInstance,
)
from core.manifold_geometric_optimizer import (
    get_geometric_optimizer,
)
import sys
import time
import math
sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")


# ── tho30 data ──────────────────────────────────────────────────────

def make_tho30_flow():
    n = 30
    flow = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            d = abs(i - j)
            flow[i][j] = (d % 10) + (d // 10)
    return flow


THO30_DIST = [
    [0, 126,   0,   3, 224,   0,   0, 241,  21, 175, 133,   0,   0, 162,   0,
        0,   0,   0, 155,   0,   0,   0, 114, 243,   0,  44,  48,  94,  43, 225],
    [126,   0,   0,   0,   0, 137,  14,   0,   0,  13,   0, 245,   0, 128,  16,
        0, 239,   0, 108,   0,  28,   0,   0,   0, 111,   0, 232, 144,  35,  44],
    [0,   0,   0,   0, 242, 180, 151,   0,   0,   0, 183,   0, 127,  26,  10,
        0,  99, 131, 155,   6,   0,   0,   0,  29,   0,   0,   0,   0,   0,  45],
    [3,   0,   0,   0, 231,  15,  17,   0, 159,   0,   0, 125, 138,  44,   0,
        210, 133,   0,   0,   0,   0,   0,   0, 150,   0, 207, 232,   0,   0,   0],
    [224,   0, 242, 231,   0,   0, 196,  71,   0,   0,  64,   0,  26,   0,   0,
        198,  94,   0,   0,   0,   0,   0,   0, 176,   0,   0,  31,   0, 105, 114],
    [0, 137, 180,  15,   0,   0,   0,   0, 204, 169,   0, 247, 195,  96, 121,
        0,   0, 203,   0,  68,   0,   0,   0,   0,  51, 214,   0,  23,  24,   0],
    [0,  14, 151,  17, 196,   0,   0,   0,   0,   0, 188,   0,   0, 210,   0,
        132,  11,  59,   0,   0,  37, 238,   0, 150,   0, 136, 108,   0,   0,   0],
    [241,   0,   0,   0,  71,   0,   0,   0,   0,   0,   0, 156,   0, 178,   0,
        143, 208,   0,   0,   0, 115,  73,   0,   0, 167,  91,   0, 209,   0, 111],
    [21,   0,   0, 159,   0, 204,   0,   0,   0, 206,   0, 149,   0,   0,   0,
        0,   0,   0,   0,   0,   0,   0,   0, 201,   0, 210,  36,   4,   0,   0],
    [175,  13,   0,   0,   0, 169,   0,   0, 206,   0,   5,   0, 127,   0,   0,
        0,   0,  40,   0,  20, 218,   0, 112,   0,   0, 164, 146,  50,   0, 236],
    [133,   0, 183,   0,  64,   0, 188,   0,   0,   5,   0,   0,  12, 120,  74,
        0,   0,  74,  25,  58,  86,   0,   0, 190,   0,  81, 162,   3,   0,   0],
    [0, 245,   0, 125,   0, 247,   0, 156, 149,   0,   0,   0,   0,   1,   0,
        0,   0,   0,   0,  39,   0, 110, 151,   0,  68, 197,   0,   0,   0,  89],
    [0,   0, 127, 138,  26, 195,   0,   0,   0, 127,  12,   0,   0,   0,  96,
        52,   0, 182,   1,   0, 104,  82, 146,  64, 189,  17, 231,   0,   0,   0],
    [162, 128,  26,  44,   0,  96, 210, 178,   0,   0, 120,   1,   0,   0,   0,
        0,   0,   0, 123,  84, 127, 198, 159,   8,   0,  61,   0,  61,   0,   0],
    [0,  16,  10,   0,   0, 121,   0,   0,   0,   0,  74,   0,  96,   0,   0,
        0,  93, 216,  44,  12,   0, 229,   0,   0,   0, 141,  21, 114,   0, 157],
    [0,   0,   0, 210, 198,   0, 132, 143,   0,   0,   0,   0,  52,   0,   0,
        0,  98,  13,   0,  69, 242,  22, 193,   0,   0,  36,  16,  80,  47,   0],
    [0, 239,  99, 133,  94,   0,  11, 208,   0,   0,   0,   0,   0,   0,  93,
        98,   0,   0,   0,   0,  93,  95,  81,   0,   0, 234, 126, 170,  23,  40],
    [0,   0, 131,   0,   0, 203,  59,   0,   0,  40,  74,   0, 182,   0, 216,
        13,   0,   0,   0,   0, 119,   0,   0,  18,  79,   0,  17,  49,   0,   0],
    [155, 108, 155,   0,   0,   0,   0,   0,   0,   0,  25,   0,   1, 123,  44,
        0,   0,   0,   0,   0,   0,   0,   0, 139,   0, 147,   0,  28, 133,  82],
    [0,   0,   6,   0,   0,  68,   0,   0,   0,  20,  58,  39,   0,  84,  12,
        69,   0,   0,   0,   0,   0, 236,  86,   0,   0,   0,   0, 172,   0,   7],
    [0,  28,   0,   0,   0,   0,  37, 115,   0, 218,  86,   0, 104, 127,   0,
        242,  93, 119,   0,   0,   0, 183, 214,   0,   0,   0, 100,   0,   0,  60],
    [0,   0,   0,   0,   0,   0, 238,  73,   0,   0,   0, 110,  82, 198, 229,
        22,  95,   0,   0, 236, 183,   0,  75, 113, 209, 211,   0,  87,   0,  61],
    [114,   0,   0,   0,   0,   0,   0,   0,   0, 112,   0, 151, 146, 159,   0,
        193,  81,   0,   0,  86, 214,  75,   0, 140,   0,  49,   0,  44,   7,   0],
    [243,   0,  29, 150, 176,   0, 150,   0,   0,   0, 190,   0,  64,   8,   0,
        0,   0,  18, 139,   0,   0, 113, 140,   0, 203, 232, 214, 121,   0,   0],
    [0, 111,   0,   0,   0,  51,   0, 167, 201,   0,   0,  68, 189,   0,   0,
        0,   0,  79,   0,   0,   0, 209,   0, 203,   0,   0, 153, 200,   0,   0],
    [44,   0,   0, 207,   0, 214, 136,  91,   0, 164,  81, 197,  17,  61, 141,
        36, 234,   0, 147,   0,   0, 211,  49, 232,   0,   0,   0, 115,   0, 103],
    [48, 232,   0, 232,  31,   0, 108,   0, 210, 146, 162,   0, 231,   0,  21,
        16, 126,  17,   0,   0, 100,   0,   0, 214, 153,   0,   0,  62, 159,   0],
    [94, 144,   0,   0,   0,  23,   0, 209,  36,  50,   3,   0,   0,  61, 114,
        80, 170,  49,  28, 172,   0,  87,  44, 121, 200, 115,  62,   0, 229,  90],
    [43,  35,   0,   0, 105,  24,   0,   0,   4,   0,   0,   0,   0,   0,   0,
        47,  23,   0, 133,   0,   0,   0,   7,   0,   0,   0, 159, 229,   0,   0],
    [225,  44,  45,   0, 114,   0,   0, 111,   0, 236,   0,  89,   0,   0, 157,
        0,  40,   0,  82,   7,  60,  61,   0,   0,   0, 103,   0,  90,   0,   0],
]
THO30_OPTIMAL = 149936

# ── EXACT session 219 algorithm (patched for field rename) ──────────


def solve_s219(flow, dist, max_passes=100, seed=42):
    """Exact session 219 solve() — no PB-ILS, full O(N²) recompute."""
    N = len(flow)
    optimizer = get_geometric_optimizer()

    # Phase 1: QUBO
    Q, n_vars, A = build_qap_qubo(flow, dist)

    # Phase 2: Embed (REAL sparsity from QUBO)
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
    condition_est = max_diag / \
        max(min_diag, 1e-15) if min_diag < float('inf') else 1.0

    embedding = optimizer.embed(
        n=n_vars, sparsity=sparsity,
        condition_estimate=condition_est, problem_type="qap",
    )

    # Phase 3: Greedy initial (most-connected-first)
    assignment = [-1] * N
    used = set()
    total_flow = [sum(abs(flow[i][j]) for j in range(N)) for i in range(N)]
    facility_order = sorted(range(N), key=lambda i: -total_flow[i])
    for fac in facility_order:
        best_loc = -1
        best_marginal = float('inf')
        for loc in range(N):
            if loc in used:
                continue
            marginal = 0.0
            for other_fac in range(N):
                if assignment[other_fac] < 0:
                    continue
                other_loc = assignment[other_fac]
                marginal += (flow[fac][other_fac] * dist[loc][other_loc]
                             + flow[other_fac][fac] * dist[other_loc][loc])
            if marginal < best_marginal:
                best_marginal = marginal
                best_loc = loc
        assignment[fac] = best_loc
        used.add(best_loc)
    remaining = [p for p in range(N) if p not in used]
    for i in range(N):
        if assignment[i] < 0 and remaining:
            assignment[i] = remaining.pop(0)

    initial_cost = compute_qap_cost(assignment, flow, dist)

    # Phase 4: Full O(N²) recompute 2-opt (EXACT session 219 code)
    best_assignment = assignment[:]
    best_cost = initial_cost

    predicted_passes = optimizer.predict_optimal_passes(
        embedding, max_passes=max_passes)
    K = max(1, min(max_passes, predicted_passes))
    threshold = optimizer.curvature_adaptive_threshold(embedding)

    print(f"  S219 params: K={K}, threshold={threshold:.2e}, "
          f"predicted_passes={predicted_passes}")
    print(f"  Embedding: amplitude={embedding.amplitude:.6f}, "
          f"spectral_gap={embedding.spectral_gap:.6e}, "
          f"amplitude_sensitivity={embedding.amplitude_sensitivity:.6e}")

    passes_used = 0
    for pass_idx in range(K):
        improved = False
        for i in range(N):
            for j in range(i + 1, N):
                # EXACT session 219: full copy + full recompute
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

    # Phase 5: 3-opt for N<=15 (EXACT session 219)
    if N <= 15 and passes_used < K:
        for _ in range(min(3, K - passes_used)):
            improved_3opt = False
            for i in range(N):
                for j in range(i + 1, N):
                    for k in range(j + 1, N):
                        new_assignment = best_assignment[:]
                        new_assignment[i], new_assignment[j], new_assignment[k] = (
                            best_assignment[j], best_assignment[k],
                            best_assignment[i]
                        )
                        new_cost = compute_qap_cost(new_assignment, flow, dist)
                        delta = new_cost - best_cost
                        if delta < -threshold:
                            best_assignment = new_assignment
                            best_cost = new_cost
                            improved_3opt = True
            passes_used += 1
            if not improved_3opt:
                break

    # NO Phase 6 (session 219 had no PB-ILS)
    return best_assignment, best_cost, initial_cost, passes_used, K


# ── Run ──────────────────────────────────────────────────────────────
flow = make_tho30_flow()
print("=" * 70)
print("SESSION 219 EXACT REPRODUCTION (patched for field rename only)")
print("=" * 70)

t0 = time.perf_counter()
assign, cost, init_cost, passes, K = solve_s219(flow, THO30_DIST)
elapsed = time.perf_counter() - t0

gap = (cost - THO30_OPTIMAL) / THO30_OPTIMAL * 100
print(f"\nResult: cost={cost:.0f}, optimal={THO30_OPTIMAL}")
print(f"Gap: {gap:+.2f}%")
print(f"Passes: {passes}/{K}")
print(f"Initial cost: {init_cost:.0f}")
print(f"Time: {elapsed:.3f}s")
print(f"\nExpected (session 219): +4.42%")
print(f"Actual (this run):      {gap:+.2f}%")
if abs(gap - 4.42) < 0.5:
    print(">>> MATCH! The +4.42% baseline IS reproducible.")
else:
    print(f">>> MISMATCH! Delta = {gap - 4.42:+.2f}% from baseline.")
    print(">>> The +4.42% was NOT from this code version.")
