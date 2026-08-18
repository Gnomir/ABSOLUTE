"""
Penalty Tuning Experiment: Find optimal penalty factor for QUBO CVRP.

Tests different penalty factors and measures solution quality.
"""
from demonstration.cvrp_qubo_solver import build_cvrp_qubo
from core.coupled_fixpoint import (
    build_cvrp_qubo_tuned,
    generate_random_feasible_start,
    manifold_iteration,
    _decode_assignments,
    _compute_total_distance_from_assignments,
    classical_cvrp_solve,
)
import sys
import time
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')


# CVRP-5 instance
DIST = [
    [0.0, 30.0, 50.0, 45.0, 20.0, 40.0],
    [30.0, 0.0, 25.0, 35.0, 40.0, 30.0],
    [50.0, 25.0, 0.0, 15.0, 45.0, 20.0],
    [45.0, 35.0, 15.0, 0.0, 50.0, 25.0],
    [20.0, 40.0, 45.0, 50.0, 0.0, 35.0],
    [40.0, 30.0, 20.0, 25.0, 35.0, 0.0],
]
DEMANDS = [15.0, 20.0, 10.0, 25.0, 12.0]
CAPACITY = 40.0
N = 5
MAX_T = 4
R = 4


def test_penalty_factor(factor, n_starts=10):
    """Test a specific penalty factor and return best distance."""
    Q, n_vars, meta = build_cvrp_qubo_tuned(
        DIST, DEMANDS, CAPACITY, penalty_factor=factor)

    best_dist = float('inf')
    feasible_count = 0

    for s in range(n_starts):
        x0 = generate_random_feasible_start(
            N, MAX_T, R, DEMANDS, CAPACITY, seed=42 + s)
        conv = manifold_iteration(
            x0, Q, N, MAX_T, R, DEMANDS, CAPACITY, dist=DIST)

        assignments = _decode_assignments(conv.x_final, N, MAX_T, R)
        if len(assignments) == N:
            d = _compute_total_distance_from_assignments(assignments, DIST, N)
            feasible_count += 1
            best_dist = min(best_dist, d)

    return best_dist, feasible_count, n_starts


def main():
    print("=" * 70)
    print("PENALTY TUNING EXPERIMENT")
    print("=" * 70)
    print()
    print("Instance: CVRP-5")
    print(f"Classical optimal: ~255 (from NN+2-opt+Or-opt)")
    print()

    # Get classical baseline
    classical = classical_cvrp_solve(N, DEMANDS, DIST, CAPACITY)
    print(f"Classical result: {classical['total_distance']:.1f}")
    print()

    # Test original penalty
    print("Testing penalty factors...")
    print(f"{'Factor':<10} | {'Best Dist':>10} | {'Feasible':>10} | {'Ratio':>6}")
    print("-" * 55)

    # Original (fixed penalty)
    Q_orig, _, _ = build_cvrp_qubo(DIST, DEMANDS, CAPACITY)
    best_orig = float('inf')
    feas_orig = 0
    for s in range(10):
        x0 = generate_random_feasible_start(
            N, MAX_T, R, DEMANDS, CAPACITY, seed=42 + s)
        conv = manifold_iteration(
            x0, Q_orig, N, MAX_T, R, DEMANDS, CAPACITY, dist=DIST)
        assignments = _decode_assignments(conv.x_final, N, MAX_T, R)
        if len(assignments) == N:
            d = _compute_total_distance_from_assignments(assignments, DIST, N)
            feas_orig += 1
            best_orig = min(best_orig, d)

    ratio_orig = best_orig / \
        classical['total_distance'] if classical['total_distance'] > 0 else float(
            'inf')
    print(f"{'Original':<10} | {best_orig:>10.1f} | {feas_orig:>5}/10   | {ratio_orig:>6.3f}")

    # Test tuned penalties
    results = []
    for factor in [1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0]:
        best_dist, feas, total = test_penalty_factor(factor, n_starts=10)
        ratio = best_dist / \
            classical['total_distance'] if best_dist < float(
                'inf') else float('inf')
        print(
            f"{factor:<10.1f} | {best_dist:>10.1f} | {feas:>5}/{total}   | {ratio:>6.3f}")
        results.append((factor, best_dist, feas, ratio))

    print()
    print("Analysis:")

    # Find best factor
    best_factor = min(results, key=lambda x: x[1] if x[1] < float(
        'inf') else float('inf'))
    print(f"  Best penalty factor: {best_factor[0]:.1f}")
    print(f"  Best distance: {best_factor[1]:.1f}")
    print(f"  Ratio to classical: {best_factor[3]:.3f}")

    if best_factor[3] < 1.05:
        print("  Conclusion: TUNING HELPS — within 5% of classical!")
    elif best_factor[3] < 1.10:
        print("  Conclusion: TUNING HELPS — within 10% of classical")
    else:
        print("  Conclusion: Penalty tuning alone is insufficient")
        print("  Recommendation: Need better QUBO formulation or hybrid approach")


if __name__ == "__main__":
    main()
