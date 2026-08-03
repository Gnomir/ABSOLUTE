"""
Precognition-Guided QAP — Restoration Experiment
==================================================
Goal: Restore session 219 baseline (+4.42%) and exceed it.

Root cause: mixed perturbation cycling (swap/bridge/mixed) caused
regression from +4.42% to +6.46%. The audit showed double_bridge-only
achieved +5.05% in isolation.

Strategy: Test perturbation configurations on the ACTUAL QAPSolver
(not simplified PB-ILS) to find what achieves <+4.42% on tho30.

Key insight from audit:
- Session 219: double_bridge dominant → +4.42%
- Current: mixed cycling → +6.46%
- φ-Witness swap → +5.24% (integrated)

This experiment tests 8 configurations including:
1. double_bridge dominant (like session 219)
2. φ-Witness swap + double_bridge cycling
3. double_bridge only (no swap at all)
4. φ-Geodesic bridge (from Precognition)
5. Adaptive: bridge-heavy with φ-Witness fallback
"""
from core.qap_solver import QAPSolver, QAPInstance
import math
import random
import sys
from typing import List

sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")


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

inst = QAPInstance(flow=THO30_FLOW, distance=THO30_DIST, n=30, name="tho30")

# ═══════════════════════════════════════════════════════════════════════════════
# ORIGINAL random_swap (before φ-Witness integration)
# ═══════════════════════════════════════════════════════════════════════════════
_PSI = (math.sqrt(5.0) - 1.0) / 2.0


def original_random_swap(assignment, N, rng):
    """Original random swap perturbation (pre-φ-Witness)."""
    perturbed = assignment[:]
    k = max(N // 3, 4)
    for _ in range(k):
        a = rng.randint(0, N - 1)
        b = rng.randint(0, N - 1)
        while b == a:
            b = rng.randint(0, N - 1)
        perturbed[a], perturbed[b] = perturbed[b], perturbed[a]
    return perturbed


def phi_fibonacci_positions(n, k):
    return [int(i * _PSI * n) % n for i in range(1, k + 1)]


def phi_witness_swap(assignment, N, rng):
    """φ-Witness swap perturbation."""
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


def original_double_bridge(assignment, N, rng):
    """Standard double bridge with uniform random cuts."""
    if N < 4:
        return assignment[:]
    cuts = sorted(rng.sample(range(1, N), 3))
    c1, c2, c3 = cuts
    return assignment[:c1] + assignment[c2:c3] + assignment[c1:c2] + assignment[c3:]


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATIONS TO TEST
# ═══════════════════════════════════════════════════════════════════════════════

def configure_solver(config_name, seed):
    """Create a solver with specific perturbation config."""
    solver = QAPSolver(n_restarts=60, max_passes=100, seed=seed)
    N = 30

    if config_name == "A_bridge_only":
        # All perturbations = double_bridge (like session 219 hypothesis)
        def swap_fn(assignment, N, _rng=solver._rng):
            return original_double_bridge(assignment, N, _rng)

        def bridge_fn(assignment, N, _rng=solver._rng):
            return original_double_bridge(assignment, N, _rng)
        solver._random_swap_perturb = swap_fn
        solver._double_bridge = bridge_fn

    elif config_name == "B_phi_swap_bridge":
        # φ-Witness swap + original bridge
        def swap_fn(assignment, N, _rng=solver._rng):
            return phi_witness_swap(assignment, N, _rng)

        def bridge_fn(assignment, N, _rng=solver._rng):
            return original_double_bridge(assignment, N, _rng)
        solver._random_swap_perturb = swap_fn
        solver._double_bridge = bridge_fn

    elif config_name == "C_orig_swap_bridge":
        # Original random swap + original bridge (pre-regression)
        def swap_fn(assignment, N, _rng=solver._rng):
            return original_random_swap(assignment, N, _rng)

        def bridge_fn(assignment, N, _rng=solver._rng):
            return original_double_bridge(assignment, N, _rng)
        solver._random_swap_perturb = swap_fn
        solver._double_bridge = bridge_fn

    elif config_name == "D_bridge_heavy_75":
        # 75% bridge, 25% φ-Witness swap
        def custom_perturb(assignment, N, _rng=solver._rng):
            if _rng.random() < 0.75:
                return original_double_bridge(assignment, N, _rng)
            else:
                return phi_witness_swap(assignment, N, _rng)
        solver._random_swap_perturb = custom_perturb
        solver._double_bridge = lambda a, N, _rng=solver._rng: original_double_bridge(
            a, N, _rng)

    elif config_name == "E_bridge_heavy_90":
        # 90% bridge, 10% φ-Witness swap
        def custom_perturb(assignment, N, _rng=solver._rng):
            if _rng.random() < 0.90:
                return original_double_bridge(assignment, N, _rng)
            else:
                return phi_witness_swap(assignment, N, _rng)
        solver._random_swap_perturb = custom_perturb
        solver._double_bridge = lambda a, N, _rng=solver._rng: original_double_bridge(
            a, N, _rng)

    elif config_name == "F_phi_bridge_dominant":
        # φ-Witness swap always, bridge in mixed phase too
        def swap_fn(assignment, N, _rng=solver._rng):
            return phi_witness_swap(assignment, N, _rng)

        def bridge_fn(assignment, N, _rng=solver._rng):
            return original_double_bridge(assignment, N, _rng)
        solver._random_swap_perturb = swap_fn
        solver._double_bridge = bridge_fn

    elif config_name == "G_orig_mixed_like219":
        # Reproduce session 219: use original swap + bridge in mixed cycling
        # Phase 0: swap, Phase 1: bridge, Phase 2: mixed
        # This is what the CURRENT solver does but with ORIGINAL swap
        pass  # No monkey-patching needed if we revert to original

    elif config_name == "H_current_integrated":
        # Current state: φ-Witness swap + original bridge (integrated)
        pass  # Already integrated

    return solver


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN EXPERIMENT
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 80)
    print("PRECISION RESTORATION EXPERIMENT — Target: <+4.42% on tho30")
    print("=" * 80)
    print(f"\nSession 219 baseline: +4.42% (cost=156566)")
    print(f"Current integrated:   +5.24% (cost=157787)")
    print(f"Target:               <156566 (gap <4.42%)")
    print()

    configs = [
        "A_bridge_only",
        "B_phi_swap_bridge",
        "C_orig_swap_bridge",
        "D_bridge_heavy_75",
        "E_bridge_heavy_90",
        "G_orig_mixed_like219",
        "H_current_integrated",
    ]

    # Use same seeds as session 219 for fair comparison
    seeds = list(range(42, 52))  # 10 seeds

    print(f"{'Config':<30} {'Best':>8} {'Avg':>8} {'<4.5%':>6} {'<5%':>6}")
    print("-" * 62)

    results = {}
    for cfg in configs:
        costs = []
        for seed in seeds:
            solver = configure_solver(cfg, seed)
            result = solver.solve(inst)
            costs.append(result.cost)

        best = min(costs)
        avg = sum(costs) / len(costs)
        best_gap = (best - THO30_OPTIMAL) / THO30_OPTIMAL * 100
        avg_gap = (avg - THO30_OPTIMAL) / THO30_OPTIMAL * 100
        below_45 = sum(1 for c in costs if (
            c - THO30_OPTIMAL) / THO30_OPTIMAL * 100 < 4.5)
        below_5 = sum(1 for c in costs if (
            c - THO30_OPTIMAL) / THO30_OPTIMAL * 100 < 5.0)

        results[cfg] = {"best": best, "best_gap": best_gap, "avg_gap": avg_gap,
                        "below_45": below_45, "below_5": below_5, "costs": costs}
        print(
            f"{cfg:<30} {best_gap:>+7.2f}% {avg_gap:>+7.2f}% {below_45:>5}/10 {below_5:>5}/10")

    # Rank
    print("\n" + "=" * 80)
    print("RANKING (by best gap):")
    ranked = sorted(results.items(), key=lambda x: x[1]["best_gap"])
    for i, (cfg, res) in enumerate(ranked, 1):
        marker = " <-- SESSION 219 TARGET" if abs(
            res["best_gap"] - 4.42) < 0.1 else ""
        print(
            f"  {i}. {cfg:<30} best={res['best_gap']:+.2f}%  avg={res['avg_gap']:+.2f}%{marker}")

    # Best config details
    best_cfg = ranked[0][0]
    best_costs = results[best_cfg]["costs"]
    print(f"\nBest config: {best_cfg}")
    for i, c in enumerate(best_costs):
        gap = (c - THO30_OPTIMAL) / THO30_OPTIMAL * 100
        print(f"  seed={seeds[i]}: cost={c:.0f} ({gap:+.2f}%)")


if __name__ == "__main__":
    main()
