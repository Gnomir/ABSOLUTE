"""
Precognition-Guided QAP — Deep Precognition Methods Experiment
===============================================================
Testing 4 advanced Precognition concepts beyond φ-Witness:

1. φ-Witness (already integrated) — baseline φ-structured positions
2. Fractal Depth k — adaptive perturbation strength from fractal_depth(N)
3. φ-Scan Double Bridge — cut points at φ-proportions
4. φ-Depth Adaptive — switch strategy based on coverage_ratio

Also tests COMBINATIONS to find the best overall strategy.
"""
import sys
import math
import random
from typing import List

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")
from core.qap_solver import QAPSolver, QAPInstance


# ═══════════════════════════════════════════════════════════════════════════════
# PRECOGNITION CONCEPTS (from holomisha/server/core/precognition.py)
# ═══════════════════════════════════════════════════════════════════════════════

_PHI = (1.0 + math.sqrt(5.0)) / 2.0     # 1.618...
_PSI = _PHI - 1.0                         # 0.618...
_LOG_1_PLUS_PHI = math.log(1.0 + _PHI)   # 0.9624...


def fractal_depth(n: int) -> int:
    """Optimal analysis depth: floor(ln(N) / ln(1+phi))."""
    if n <= 1:
        return 1
    raw = math.log(max(n, 2)) / _LOG_1_PLUS_PHI
    return max(1, int(raw))


def phi_scan_indices(n: int) -> List[int]:
    """Integer scan positions: int(psi^k * n) for k=1..depth."""
    depth = fractal_depth(n)
    return [min(int(_PSI ** (i + 1) * n), n - 1) for i in range(depth)]


def coverage_ratio(n: int) -> float:
    """Fraction of input space covered at fractal_depth steps."""
    depth = fractal_depth(n)
    return float(1.0 - _PSI ** depth)


def phi_fibonacci_positions(n: int, k: int) -> List[int]:
    """Weyl-equidistributed positions via golden ratio."""
    return [int(i * _PSI * n) % n for i in range(1, k + 1)]


# ═══════════════════════════════════════════════════════════════════════════════
# PERTURBATION STRATEGIES
# ═══════════════════════════════════════════════════════════════════════════════

def phi_witness_perturb(assignment, N, rng):
    """Strategy 1: φ-Witness (already integrated)."""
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


def fractal_depth_perturb(assignment, N, rng):
    """Strategy 2: Use fractal_depth(N) as perturbation count k.

    For N=30: fractal_depth(30) = floor(ln(30)/ln(2.618)) = floor(3.4/0.96) = 3
    This is FEWER swaps than max(N//3, 4) = 10 — more conservative perturbation.
    Hypothesis: fewer but more targeted swaps preserve good structure.
    """
    perturbed = assignment[:]
    k = fractal_depth(N)  # For N=30: k=3
    phi_pos = phi_fibonacci_positions(N, k)
    rng.shuffle(phi_pos)
    for idx in range(k):
        a = phi_pos[idx % len(phi_pos)]
        b = (a + phi_pos[(idx + 1) % len(phi_pos)]) % N
        if a != b:
            perturbed[a], perturbed[b] = perturbed[b], perturbed[a]
    return perturbed


def phi_scan_perturb(assignment, N, rng):
    """Strategy 3: φ-Scan indices — logarithmically spaced positions.

    psi^1*N, psi^2*N, ... are concentrated near 0 (front-loaded).
    This targets early positions more heavily — exploits self-similarity.
    """
    perturbed = assignment[:]
    scan_pos = phi_scan_indices(N)
    if len(scan_pos) < 2:
        scan_pos = [0, N // 2]
    # Extend to k swaps by cycling through scan positions
    k = max(N // 3, 4)
    rng.shuffle(scan_pos)
    for idx in range(k):
        a = scan_pos[idx % len(scan_pos)]
        b = rng.randint(0, N - 1)
        while b == a:
            b = rng.randint(0, N - 1)
        perturbed[a], perturbed[b] = perturbed[b], perturbed[a]
    return perturbed


def phi_geodesic_bridge(assignment, N, rng):
    """Strategy 4: Double bridge with φ-proportional cut points.

    Instead of uniform random cuts, use golden ratio proportions:
    cut1 = int(0.382 * N), cut2 = int(0.618 * N)
    This creates segments at φ-proportions — the natural self-similar split.
    """
    if N < 4:
        return assignment[:]
    c1 = max(1, int((1.0 - _PSI) * N))  # ~38.2%
    c2 = max(c1 + 1, int(_PSI * N))      # ~61.8%
    # Add slight randomness around φ-cut points
    jitter = max(1, N // 10)
    c1 = max(1, min(N - 2, c1 + rng.randint(-jitter, jitter)))
    c2 = max(c1 + 1, min(N - 1, c2 + rng.randint(-jitter, jitter)))
    return (
        assignment[:c1]
        + assignment[c2:]
        + assignment[c1:c2]
    )


def phi_combined_perturb(assignment, N, rng):
    """Strategy 5: Combine φ-Witness swap + φ-Geodesic bridge alternation.

    Uses φ-Witness for swap perturbation AND φ-Geodesic for bridge.
    The best of both worlds — structured swaps + structured bridges.
    """
    if rng.random() < 0.5:
        return phi_witness_perturb(assignment, N, rng)
    else:
        return phi_geodesic_bridge(assignment, N, rng)


def coverage_adaptive_perturb(assignment, N, rng):
    """Strategy 6: Coverage-ratio adaptive.

    Uses coverage_ratio(N) to decide strategy:
    - High coverage (>0.8): use conservative φ-Witness
    - Low coverage: use aggressive random swap (explore more)

    For N=30: coverage = 1 - psi^3 = 1 - 0.236 = 0.764
    """
    cov = coverage_ratio(N)
    if cov > 0.8:
        return phi_witness_perturb(assignment, N, rng)
    else:
        # Low coverage — use more aggressive exploration
        perturbed = assignment[:]
        k = max(N // 3, 4) + 2  # extra swaps
        phi_pos = phi_fibonacci_positions(N, k)
        rng.shuffle(phi_pos)
        for idx in range(k):
            a = phi_pos[idx % len(phi_pos)]
            b = (a + phi_pos[(idx + 1) % len(phi_pos)]) % N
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
# EXPERIMENT
# ═══════════════════════════════════════════════════════════════════════════════

STRATEGIES = {
    "baseline": ("Baseline (mixed)", None),
    "phi_witness": ("φ-Witness (integrated)", phi_witness_perturb),
    "fractal_depth_k": ("Fractal Depth k=3", fractal_depth_perturb),
    "phi_scan": ("φ-Scan Indices", phi_scan_perturb),
    "phi_geodesic_bridge": ("φ-Geodesic Bridge", phi_geodesic_bridge),
    "phi_combined": ("φ-Combined", phi_combined_perturb),
    "coverage_adaptive": ("Coverage Adaptive", coverage_adaptive_perturb),
}


def run_strategy(inst, strat_key, perturb_fn, n_seeds=20):
    """Run n_seeds and return (best_gap, avg_gap, costs)."""
    costs = []
    for seed in range(42, 42 + n_seeds):
        solver = QAPSolver(max_passes=80, seed=seed)

        if perturb_fn is not None:
            import random as _rnd
            def patched(assignment, N, _rng=_rnd.Random(solver.seed), _fn=perturb_fn):
                return _fn(assignment, N, _rng)
            solver._random_swap_perturb = patched
            if strat_key in ("phi_geodesic_bridge", "phi_combined"):
                def patched_bridge(assignment, N, _rng=_rnd.Random(solver.seed), _fn=phi_geodesic_bridge):
                    return _fn(assignment, N, _rng)
                solver._double_bridge = patched_bridge

        result = solver.solve(inst)
        costs.append(result.cost)

    best = min(costs)
    avg = sum(costs) / len(costs)
    best_gap = (best - THO30_OPTIMAL) / THO30_OPTIMAL * 100
    avg_gap = (avg - THO30_OPTIMAL) / THO30_OPTIMAL * 100
    return best_gap, avg_gap, costs


def main():
    print("=" * 80)
    print("DEEP PRECOGNITION METHODS EXPERIMENT")
    print(f"fractal_depth(30) = {fractal_depth(30)}")
    print(f"coverage_ratio(30) = {coverage_ratio(30):.3f}")
    print(f"phi_scan_indices(30) = {phi_scan_indices(30)}")
    print("=" * 80)

    inst = QAPInstance(flow=THO30_FLOW, distance=THO30_DIST,
                       n=30, name="tho30")

    print(f"\n{'Strategy':<30} {'Best':>8} {'Avg':>8} {'<6%':>5} {'<7%':>5}")
    print("-" * 60)

    all_results = {}

    for key, (name, fn) in STRATEGIES.items():
        best_gap, avg_gap, costs = run_strategy(inst, key, fn, n_seeds=20)
        below_6 = sum(1 for c in costs if (
            c - THO30_OPTIMAL) / THO30_OPTIMAL * 100 < 6.0)
        below_7 = sum(1 for c in costs if (
            c - THO30_OPTIMAL) / THO30_OPTIMAL * 100 < 7.0)

        all_results[key] = {
            "best_gap": best_gap,
            "avg_gap": avg_gap,
            "below_6": below_6,
            "below_7": below_7,
        }

        print(
            f"{name:<30} {best_gap:>+7.2f}% {avg_gap:>+7.2f}% {below_6:>4}/20 {below_7:>4}/20")

    # Find winner
    print("\n" + "=" * 80)
    print("RANKING (by best gap):")
    ranked = sorted(all_results.items(), key=lambda x: x[1]["best_gap"])
    for i, (key, res) in enumerate(ranked, 1):
        name = STRATEGIES[key][0]
        delta = all_results["baseline"]["best_gap"] - res["best_gap"]
        print(
            f"  {i}. {name:<30} best={res['best_gap']:+.2f}%  delta={delta:+.2f}%")


if __name__ == "__main__":
    main()
