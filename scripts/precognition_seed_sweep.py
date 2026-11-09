"""
Precognition-Guided QAP — Extended Seed Sweep
===============================================
50 seeds for φ-Witness vs Baseline on tho30.
"""
import sys
import math
import random
from typing import List

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")
from core.qap_solver import QAPSolver, QAPInstance


# ═══════════════════════════════════════════════════════════════════════════════
# PRECOGNITION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

_PSI = (math.sqrt(5.0) - 1.0) / 2.0  # 0.618033988749895


def phi_fibonacci_positions(n: int, k: int) -> List[int]:
    positions = []
    for i in range(1, k + 1):
        pos = int(i * _PSI * n) % n
        positions.append(pos)
    return positions


def phi_witness_perturb(assignment: List[int], N: int,
                        rng: random.Random) -> List[int]:
    perturbed = assignment[:]
    k = max(N // 3, 4)
    phi_positions = phi_fibonacci_positions(N, k)
    rng.shuffle(phi_positions)
    for idx in range(k):
        a = phi_positions[idx % len(phi_positions)]
        b = (a + phi_positions[(idx + 1) % len(phi_positions)]) % N
        if a != b:
            perturbed[a], perturbed[b] = perturbed[b], perturbed[a]
    return perturbed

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

# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    inst = QAPInstance(flow=THO30_FLOW, distance=THO30_DIST,
                       n=30, name="tho30")

    print("=" * 70)
    print("EXTENDED SEED SWEEP: φ-Witness vs Baseline (50 seeds)")
    print("=" * 70)

    strategies = {
        "baseline": "Baseline (mixed)",
        "phi_witness": "φ-Witness Perturb",
    }

    results = {}

    for strat_key, strat_name in strategies.items():
        print(f"\n{strat_name}:")
        costs = []

        for seed in range(42, 92):  # 50 seeds
            solver = QAPSolver(max_passes=100, seed=seed)

            if strat_key == "phi_witness":
                orig = solver._random_swap_perturb

                import random as _rnd
                def phi_swap(assignment, N, _rng=_rnd.Random(solver.seed)):
                    return phi_witness_perturb(assignment, N, _rng)
                solver._random_swap_perturb = phi_swap

            result = solver.solve(inst)
            costs.append(result.cost)

        best_cost = min(costs)
        avg_cost = sum(costs) / len(costs)
        best_gap = (best_cost - THO30_OPTIMAL) / THO30_OPTIMAL * 100
        avg_gap = (avg_cost - THO30_OPTIMAL) / THO30_OPTIMAL * 100

        results[strat_key] = {
            "best_cost": best_cost,
            "best_gap": best_gap,
            "avg_cost": avg_cost,
            "avg_gap": avg_gap,
            "costs": costs,
        }

        print(f"  Best: {best_cost:.0f} ({best_gap:+.2f}%)")
        print(f"  Avg:  {avg_cost:.0f} ({avg_gap:+.2f}%)")

        # Distribution
        below_6 = sum(1 for c in costs if (
            c - THO30_OPTIMAL) / THO30_OPTIMAL * 100 < 6.0)
        below_7 = sum(1 for c in costs if (
            c - THO30_OPTIMAL) / THO30_OPTIMAL * 100 < 7.0)
        below_8 = sum(1 for c in costs if (
            c - THO30_OPTIMAL) / THO30_OPTIMAL * 100 < 8.0)
        print(
            f"  Seeds <6%: {below_6}/50 | <7%: {below_7}/50 | <8%: {below_8}/50")

    # Summary
    print(f"\n{'=' * 70}")
    print("SUMMARY")
    print(f"{'=' * 70}")

    baseline = results["baseline"]
    phi = results["phi_witness"]

    print(
        f"Baseline:  best={baseline['best_gap']:+.2f}%, avg={baseline['avg_gap']:+.2f}%")
    print(
        f"φ-Witness: best={phi['best_gap']:+.2f}%, avg={phi['avg_gap']:+.2f}%")

    improvement_best = baseline['best_gap'] - phi['best_gap']
    improvement_avg = baseline['avg_gap'] - phi['avg_gap']

    print(f"\nBest improvement: {improvement_best:.2f}%")
    print(f"Avg improvement:  {improvement_avg:.2f}%")


if __name__ == "__main__":
    main()
