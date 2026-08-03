"""
Precognition-Guided QAP Solver — Experiment v2
================================================
Uses the ACTUAL QAPSolver from core/qap_solver.py but replaces
Phase 6 perturbation with φ-fractal Precognition strategies.

This ensures the QUBO build, manifold embed, and greedy init are
identical to the production solver.
"""

import math
import random
import sys
import time
from typing import List, Optional, Tuple, Dict, Any

sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")

from core.qap_solver import QAPSolver, QAPInstance, QAPResult
from core.qap_solver import compute_qap_cost, swap_delta

# ═══════════════════════════════════════════════════════════════════════════════
# PRECOGNITION ENGINE (from HoloMisha)
# ═══════════════════════════════════════════════════════════════════════════════

_PHI: float = (1.0 + math.sqrt(5.0)) / 2.0
_PSI: float = _PHI - 1.0
_LOG_1_PLUS_PHI: float = math.log(1.0 + _PHI)


def fractal_depth(n: int) -> int:
    if n <= 1:
        return 1
    return max(1, int(math.log(max(n, 2)) / _LOG_1_PLUS_PHI))


def phi_fibonacci_positions(n: int, k: int) -> List[int]:
    """Generate k positions in [0, n) using φ-Fibonacci decomposition."""
    positions = []
    for i in range(1, k + 1):
        pos = int(i * _PSI * n) % n
        positions.append(pos)
    return positions


def phi_golden_cuts(n: int) -> Tuple[int, int, int]:
    """Three cut points at φ-proportions for double bridge."""
    if n < 4:
        return (1, 2, 3)
    c1 = max(1, int(_PSI * _PSI * n))
    c2 = max(2, int(_PSI * n))
    c3 = max(3, min(n - 1, int(_PSI ** 3 * n) + c2))
    cuts = sorted([c1, c2, c3])
    return (cuts[0], cuts[1], cuts[2])


# ═══════════════════════════════════════════════════════════════════════════════
# PRECOGNITION-GUIDED PERTURBATION FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════════

def phi_witness_perturb(assignment: List[int], N: int,
                        rng: random.Random) -> List[int]:
    """Strategy A: φ-Witness Position Perturbation."""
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


def phi_geodesic_double_bridge(assignment: List[int], N: int,
                               rng: random.Random) -> List[int]:
    """Strategy B: φ-Geodesic Double Bridge."""
    if N < 4:
        return assignment[:]
    c1_base, c2_base, c3_base = phi_golden_cuts(N)
    jitter = lambda c: max(1, min(N - 1, c + rng.randint(-2, 2)))
    c1, c2, c3 = sorted(set([jitter(c1_base), jitter(c2_base), jitter(c3_base)]))
    if c1 == c2 or c2 == c3 or c1 == c3:
        cuts = sorted(rng.sample(range(1, N), 3))
        c1, c2, c3 = cuts
    return (
        assignment[:c1]
        + assignment[c2:c3]
        + assignment[c1:c2]
        + assignment[c3:]
    )


def phi_combined_perturb(assignment: List[int], N: int,
                         rng: random.Random, restart_idx: int,
                         total_restarts: int) -> List[int]:
    """Strategy C: Combined φ-Precognition."""
    phase = restart_idx / max(1, total_restarts)
    if phase < _PSI * _PSI:  # 38.2%: exploration
        return phi_geodesic_double_bridge(assignment, N, rng)
    elif phase < _PSI:  # 61.8%: exploitation
        return phi_witness_perturb(assignment, N, rng)
    else:  # refinement
        if N < 4:
            return assignment[:]
        c1_base, c2_base, c3_base = phi_golden_cuts(N)
        jitter_range = max(3, int(N * _PSI ** 2))
        jitter = lambda c: max(1, min(N - 1, c + rng.randint(-jitter_range, jitter_range)))
        cuts = sorted(set([jitter(c1_base), jitter(c2_base), jitter(c3_base)]))
        if len(cuts) < 3 or cuts[0] == cuts[1] or cuts[1] == cuts[2]:
            cuts = sorted(rng.sample(range(1, N), 3))
        c1, c2, c3 = cuts
        return (
            assignment[:c1]
            + assignment[c2:c3]
            + assignment[c1:c2]
            + assignment[c3:]
        )


# ═══════════════════════════════════════════════════════════════════════════════
# MONKEY-PATCH QAPSolver TO USE PRECOGNITION PERTURBATION
# ═══════════════════════════════════════════════════════════════════════════════

def patch_solver_for_phi_witness(solver: QAPSolver):
    """Replace _random_swap_perturb with φ-witness perturbation."""
    original_method = solver._random_swap_perturb
    def phi_swap_perturb(assignment, N):
        return phi_witness_perturb(assignment, N, solver._rng)
    solver._random_swap_perturb = phi_swap_perturb
    return original_method


def patch_solver_for_phi_geodesic(solver: QAPSolver):
    """Replace _double_bridge with φ-geodesic double bridge."""
    original_method = solver._double_bridge
    def phi_bridge(assignment, N):
        return phi_geodesic_double_bridge(assignment, N, solver._rng)
    solver._double_bridge = phi_bridge
    return original_method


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


# ═══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT RUNNER
# ═══════════════════════════════════════════════════════════════════════════════

def run_strategy(name: str, strategy: str, seeds: List[int],
                 n_restarts: int = 60, max_passes: int = 100) -> Dict:
    """Run a strategy across multiple seeds."""
    inst = QAPInstance(flow=THO30_FLOW, distance=THO30_DIST, n=30, name="tho30")
    
    costs = []
    best_cost = float('inf')
    best_seed = -1
    
    for seed in seeds:
        solver = QAPSolver(n_restarts=n_restarts, max_passes=max_passes, seed=seed)
        
        # Apply perturbation strategy
        if strategy == 'phi_witness':
            orig = patch_solver_for_phi_witness(solver)
        elif strategy == 'phi_geodesic':
            orig = patch_solver_for_phi_geodesic(solver)
        # 'baseline' uses default (no patching)
        
        result = solver.solve(inst)
        cost = result.cost
        costs.append(cost)
        
        if cost < best_cost:
            best_cost = cost
            best_seed = seed
        
        gap = (cost - THO30_OPTIMAL) / THO30_OPTIMAL * 100
        print(f"  seed={seed}: cost={cost:.0f}, gap={gap:+.2f}%")
    
    best_gap = (best_cost - THO30_OPTIMAL) / THO30_OPTIMAL * 100
    avg_cost = sum(costs) / len(costs)
    avg_gap = (avg_cost - THO30_OPTIMAL) / THO30_OPTIMAL * 100
    
    return {
        "name": name,
        "strategy": strategy,
        "best_cost": best_cost,
        "best_seed": best_seed,
        "best_gap": best_gap,
        "avg_cost": avg_cost,
        "avg_gap": avg_gap,
        "costs": costs,
    }


def main():
    print("=" * 70)
    print("PRECOGNITION-GUIDED QAP SOLVER — EXPERIMENT v2")
    print("=" * 70)
    print(f"Instance: tho30 (N=30, optimal={THO30_OPTIMAL})")
    print(f"φ = {_PHI:.15f}, ψ = {_PSI:.15f}")
    print(f"fractal_depth(30!) = {fractal_depth(math.factorial(30))}")
    print()
    
    seeds = list(range(42, 52))  # 10 seeds
    
    strategies = [
        ("Baseline (mixed)", "baseline"),
        ("φ-Witness Perturb", "phi_witness"),
        ("φ-Geodesic Bridge", "phi_geodesic"),
    ]
    
    results = []
    
    for name, strategy in strategies:
        print(f"\n{'─' * 70}")
        print(f"Strategy: {name}")
        print(f"{'─' * 70}")
        
        result = run_strategy(name, strategy, seeds)
        results.append(result)
        
        print(f"\n  BEST: seed={result['best_seed']}, "
              f"cost={result['best_cost']:.0f}, "
              f"gap={result['best_gap']:+.2f}%")
        print(f"  AVG:  cost={result['avg_cost']:.0f}, "
              f"gap={result['avg_gap']:+.2f}%")
    
    # Summary
    print(f"\n\n{'=' * 70}")
    print("SUMMARY COMPARISON")
    print(f"{'=' * 70}")
    print(f"{'Strategy':<25} {'Best Gap':>10} {'Avg Gap':>10} {'Best Seed':>10}")
    print(f"{'─' * 55}")
    
    for r in sorted(results, key=lambda x: x['best_gap']):
        print(f"{r['name']:<25} {r['best_gap']:+.2f}%    {r['avg_gap']:+.2f}%    seed={r['best_seed']}")
    
    # Winner analysis
    baseline = next(r for r in results if r['strategy'] == 'baseline')
    winner = min(results, key=lambda x: x['best_gap'])
    
    print(f"\n{'═' * 70}")
    if winner['strategy'] != 'baseline':
        improvement = baseline['best_gap'] - winner['best_gap']
        print(f"WINNER: {winner['name']} — {winner['best_gap']:+.2f}%")
        print(f"  vs Baseline: {baseline['best_gap']:+.2f}%")
        print(f"  Improvement: {improvement:.2f}%")
    else:
        print(f"BASELINE WINS: {baseline['best_gap']:+.2f}%")
    print(f"{'═' * 70}")


if __name__ == "__main__":
    main()
