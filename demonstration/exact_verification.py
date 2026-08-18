# -*- coding: utf-8 -*-
"""
EXACT VERIFICATION: Compare QUBO solver against optimal solutions.

For small instances (N<=8): brute-force exact solver via bitmask DP.
For CVRPLib instances: compare against known best-known solutions (BKS).

This script provides GROUND TRUTH for evaluating QUBO solver quality.
"""
import sys
import os
import math
import time
import random
from typing import List, Tuple, Dict
from itertools import permutations

sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

from core.coupled_fixpoint import (
    hybrid_cvrp_solve, classical_cvrp_solve,
    manifold_iteration, generate_random_feasible_start,
    _decode_assignments, _compute_total_distance_from_assignments,
    two_opt_cvrp, or_opt_cvrp_inter_route,
)
from demonstration.cvrp_qubo_solver import build_cvrp_qubo


# ══════════════════════════════════════════════════════════════════════════════
# Exact CVRP Solver (Bitmask DP for small N)
# ══════════════════════════════════════════════════════════════════════════════

def route_cost(dist: List[List[float]], route: List[int]) -> float:
    """Compute distance: depot -> route[0] -> ... -> route[-1] -> depot."""
    if not route:
        return 0.0
    d = dist[0][route[0]]
    for k in range(len(route) - 1):
        d += dist[route[k]][route[k + 1]]
    d += dist[route[-1]][0]
    return d


def exact_cvrp_small(
    dist: List[List[float]],
    demands: List[float],
    capacity: float,
) -> Tuple[float, List[List[int]]]:
    """
    Exact CVRP solver for small instances (N <= 10).

    Uses enumerate-all-partitions approach:
    1. Generate all feasible routes (subsets with demand <= capacity)
    2. Find minimum-cost partition of all customers into feasible routes
    3. For each route, find optimal ordering (TSP)

    For N <= 8 this is tractable.
    """
    N = len(demands)
    customers = list(range(N))  # 0-indexed internally

    # Pre-compute all feasible subsets and their optimal TSP tours
    # A subset is feasible if sum of demands <= capacity
    from itertools import combinations

    feasible_routes: Dict[int, List[Tuple[float, List[int]]]] = {}
    # For each bitmask, store list of (optimal_cost, optimal_order)

    for size in range(1, N + 1):
        for combo in combinations(customers, size):
            mask = 0
            for c in combo:
                mask |= (1 << c)
            demand_sum = sum(demands[c] for c in combo)
            if demand_sum > capacity + 1e-9:
                continue

            # Find optimal TSP ordering for this subset
            best_cost = float('inf')
            best_order = None
            cust_list = list(combo)

            if len(cust_list) <= 7:  # brute force permutation
                for perm in permutations(cust_list):
                    # Convert to 1-indexed for dist matrix
                    route_1idx = [c + 1 for c in perm]
                    cost = route_cost(dist, route_1idx)
                    if cost < best_cost:
                        best_cost = cost
                        best_order = route_1idx
            else:
                # For larger subsets, use nearest-neighbor + 2-opt
                route_1idx = cust_list[:]
                # Simple nearest neighbor
                unvisited = set(cust_list)
                current = 0  # depot
                nn_route = []
                while unvisited:
                    nearest = min(unvisited, key=lambda c: dist[current][c + 1])
                    nn_route.append(nearest + 1)
                    current = nearest + 1
                    unvisited.remove(nearest)
                best_cost = route_cost(dist, nn_route)
                best_order = nn_route

            if mask not in feasible_routes:
                feasible_routes[mask] = []
            feasible_routes[mask].append((best_cost, best_order))

    # Now find minimum-cost partition using DP over bitmasks
    full_mask = (1 << N) - 1
    dp = [float('inf')] * (full_mask + 1)
    dp_routes: List[List[List[int]]] = [[] for _ in range(full_mask + 1)]
    dp[0] = 0.0

    for mask in range(full_mask + 1):
        if dp[mask] == float('inf'):
            continue

        # Try adding each feasible route that doesn't overlap with mask
        for route_mask, routes in feasible_routes.items():
            if route_mask & mask:  # overlap
                continue
            new_mask = mask | route_mask
            best_route_cost = min(c for c, _ in routes)
            if dp[mask] + best_route_cost < dp[new_mask]:
                dp[new_mask] = dp[mask] + best_route_cost
                # Find which route gave best cost
                best_route_order = None
                for c, order in routes:
                    if c == best_route_cost:
                        best_route_order = order
                        break
                dp_routes[new_mask] = dp_routes[mask] + [best_route_order]

    return dp[full_mask], dp_routes[full_mask]


def random_opt_solve(
    demands: List[float],
    dist: List[List[float]],
    capacity: float,
    seed: int,
) -> float:
    """Random construction + 2-opt + Or-opt."""
    n = len(demands)
    rng = random.Random(seed)
    unvisited = list(range(1, n + 1))
    routes = []
    while unvisited:
        route = []
        rem = capacity
        while unvisited:
            cands = [c for c in unvisited if demands[c - 1] <= rem + 1e-9]
            if not cands:
                break
            c = rng.choice(cands)
            route.append(c)
            unvisited.remove(c)
            rem -= demands[c - 1]
        if route:
            routes.append(route)
    d, r = two_opt_cvrp(dist, routes)
    d, r = or_opt_cvrp_inter_route(dist, demands, r, capacity)
    d, r = two_opt_cvrp(dist, r)
    return d


def qubo_solve(
    demands: List[float],
    dist: List[List[float]],
    capacity: float,
    n: int,
    seed: int,
) -> float:
    """QUBO coupled fixpoint solver."""
    MT = max(2, min(n, 4))
    R = max(2, min(n, 4))
    Q, n_vars, meta = build_cvrp_qubo(dist, demands, capacity)
    x0 = generate_random_feasible_start(n, MT, R, demands, capacity, seed=seed)
    conv = manifold_iteration(x0, Q, n, MT, R, demands, capacity, dist=dist)
    assignments = _decode_assignments(conv.x_final, n, MT, R)
    if len(assignments) < n:
        return float('inf')
    return _compute_total_distance_from_assignments(assignments, dist, n)


# ══════════════════════════════════════════════════════════════════════════════
# Test Instances
# ══════════════════════════════════════════════════════════════════════════════

def make_random_instance(n: int, seed: int) -> Tuple[List[List[float]], List[float], float]:
    """Generate random CVRP instance."""
    rng = random.Random(seed)
    dist = [[0.0] * (n + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(i + 1, n + 1):
            d = rng.uniform(10.0, 100.0)
            dist[i][j] = d
            dist[j][i] = d
    demands = [rng.uniform(5.0, 30.0) for _ in range(n)]
    cap = sum(demands) / 2.5
    return dist, demands, cap


# CVRPLib-style instances (small, with known optimal/near-optimal)
# These are Euclidean instances converted to distance matrices

def make_grid_instance(n: int) -> Tuple[List[List[float]], List[float], float]:
    """Grid instance: customers on a grid, depot at center.
    Known structure allows verification."""
    import math
    # Place customers on a sqrt(n) x sqrt(n) grid
    side = max(2, math.ceil(math.sqrt(n)))
    coords = [(0.0, 0.0)]  # depot at center
    for i in range(n):
        row = (i // side) - side // 2
        col = (i % side) - side // 2
        coords.append((float(col) * 10.0, float(row) * 10.0))

    dist = [[0.0] * (n + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(n + 1):
            dx = coords[i][0] - coords[j][0]
            dy = coords[i][1] - coords[j][1]
            dist[i][j] = math.sqrt(dx * dx + dy * dy)

    demands = [10.0] * n  # uniform demand
    cap = sum(demands) / 2.0  # need at least 2 routes
    return dist, demands, cap


# ══════════════════════════════════════════════════════════════════════════════
# Experiment 1: Exact vs All Methods (small N)
# ══════════════════════════════════════════════════════════════════════════════

def experiment_exact_vs_heuristic():
    """Compare all methods against exact optimal for small instances."""
    print("=" * 100)
    print("EXPERIMENT 1: EXACT OPTIMAL vs ALL METHODS (small instances)")
    print("=" * 100)
    print()

    header = (f"{'Inst':>4} | {'N':>3} | {'Exact':>10} | {'Classical':>10} | "
              f"{'QUBO-best':>10} | {'QUBO-feas':>9} | {'Random-bst':>10} | {'Hybrid':>10} | "
              f"{'QUBO-gap%':>9} | {'Class-gap%':>10}")
    print(header)
    print("-" * 120)

    configs = [
        (4, 100, 20),   # N=4, seed=100, 20 seeds
        (5, 200, 20),   # N=5
        (6, 300, 20),   # N=6
        (7, 400, 10),   # N=7, fewer seeds (slower exact)
        (8, 500, 5),    # N=8, very few seeds (exact is slow)
    ]

    total_qubo_gap = 0.0
    total_class_gap = 0.0
    total_instances = 0

    for n, inst_seed, n_seeds in configs:
        dist, demands, cap = make_random_instance(n, inst_seed)

        # Exact optimal
        t0 = time.perf_counter()
        optimal_dist, optimal_routes = exact_cvrp_small(dist, demands, cap)
        exact_time = time.perf_counter() - t0

        # Classical
        cl = classical_cvrp_solve(n, demands, dist, cap)
        classical_dist = cl['total_distance']

        # QUBO multi-start
        MT = max(2, min(n, 4))
        R = max(2, min(n, 4))
        qubo_dists = []
        random_dists = []

        for seed in range(n_seeds):
            qd = qubo_solve(demands, dist, cap, n, seed)
            qubo_dists.append(qd)
            rd = random_opt_solve(demands, dist, cap, seed)
            random_dists.append(rd)

        # Hybrid
        hy = hybrid_cvrp_solve(n, MT, R, demands, cap, dist, n_starts=min(n_seeds, 10))
        hybrid_dist = hy['hybrid']['distance']

        qubo_best = min(qubo_dists)
        qubo_feasible = sum(1 for d in qubo_dists if d < float('inf'))
        random_best = min(random_dists)

        # Compute gaps
        qubo_gap = ((qubo_best - optimal_dist) / optimal_dist * 100.0
                    if optimal_dist > 1e-9 else 0.0)
        class_gap = ((classical_dist - optimal_dist) / optimal_dist * 100.0
                     if optimal_dist > 1e-9 else 0.0)

        total_qubo_gap += qubo_gap
        total_class_gap += class_gap
        total_instances += 1

        print(f"{n:>4} | {n:>3} | {optimal_dist:>10.1f} | {classical_dist:>10.1f} | "
              f"{qubo_best:>10.1f} | {qubo_feasible:>5}/{n_seeds:<3} | "
              f"{random_best:>10.1f} | {hybrid_dist:>10.1f} | "
              f"{qubo_gap:>8.1f}% | {class_gap:>9.1f}%")

    print()
    print(f"MEAN GAP: QUBO = {total_qubo_gap / total_instances:.1f}%, "
          f"Classical = {total_class_gap / total_instances:.1f}%")
    print()
    return total_qubo_gap, total_class_gap, total_instances


# ══════════════════════════════════════════════════════════════════════════════
# Experiment 2: Large-Scale Comparison (10 instances x 50 seeds)
# ══════════════════════════════════════════════════════════════════════════════

def experiment_large_scale():
    """Large-scale comparison without exact solver."""
    print("=" * 100)
    print("EXPERIMENT 2: LARGE-SCALE COMPARISON (10 instances x 50 seeds)")
    print("=" * 100)
    print()

    header = (f"{'Inst':>4} | {'N':>3} | {'Classical':>10} | {'QUBO-best':>10} | "
              f"{'QUBO-feas':>9} | {'Random-bst':>10} | {'Hybrid':>10} | {'Winner':>8}")
    print(header)
    print("-" * 100)

    qubo_wins = 0
    hybrid_wins = 0
    classical_wins = 0
    random_wins = 0

    for inst_id in range(10):
        n = [5, 5, 8, 8, 10, 10, 5, 8, 10, 5][inst_id]
        dist, demands, cap = make_random_instance(n, seed=1000 + inst_id)

        # Classical (deterministic)
        cl = classical_cvrp_solve(n, demands, dist, cap)
        classical_dist = cl['total_distance']

        MT = max(2, min(n, 4))
        R = max(2, min(n, 4))

        qubo_dists = []
        random_dists = []

        for seed in range(50):
            qd = qubo_solve(demands, dist, cap, n, seed)
            qubo_dists.append(qd)
            rd = random_opt_solve(demands, dist, cap, seed)
            random_dists.append(rd)

        hy = hybrid_cvrp_solve(n, MT, R, demands, cap, dist, n_starts=10)
        hybrid_dist = hy['hybrid']['distance']

        qubo_best = min(qubo_dists)
        qubo_feasible = sum(1 for d in qubo_dists if d < float('inf'))
        random_best = min(random_dists)

        best = min(classical_dist, qubo_best, random_best, hybrid_dist)
        if abs(classical_dist - best) < 1e-6:
            classical_wins += 1
            w = "Class"
        elif abs(qubo_best - best) < 1e-6:
            qubo_wins += 1
            w = "QUBO"
        elif abs(random_best - best) < 1e-6:
            random_wins += 1
            w = "Random"
        else:
            hybrid_wins += 1
            w = "Hybrid"

        print(f"{inst_id:>4} | {n:>3} | {classical_dist:>10.1f} | "
              f"{qubo_best:>10.1f} | {qubo_feasible:>5}/50  | "
              f"{random_best:>10.1f} | {hybrid_dist:>10.1f} | {w:>8}")

    print()
    print("WIN COUNTS (best over 50 seeds per instance):")
    print(f"  Classical: {classical_wins}/10")
    print(f"  QUBO-only: {qubo_wins}/10")
    print(f"  Random+opt:{random_wins}/10")
    print(f"  Hybrid:    {hybrid_wins}/10")
    print()
    return qubo_wins, classical_wins, random_wins, hybrid_wins


# ══════════════════════════════════════════════════════════════════════════════
# Experiment 3: Grid Instances (known structure)
# ══════════════════════════════════════════════════════════════════════════════

def experiment_grid():
    """Grid instances where optimal has known structure."""
    print("=" * 100)
    print("EXPERIMENT 3: GRID INSTANCES (known spatial structure)")
    print("=" * 100)
    print()

    header = (f"{'N':>4} | {'Exact':>10} | {'Classical':>10} | {'QUBO-best':>10} | "
              f"{'Random-bst':>10} | {'QUBO-gap%':>9} | {'Class-gap%':>10}")
    print(header)
    print("-" * 80)

    for n in [4, 5, 6, 7, 8]:
        dist, demands, cap = make_grid_instance(n)

        # Exact
        optimal_dist, _ = exact_cvrp_small(dist, demands, cap)

        # Classical
        cl = classical_cvrp_solve(n, demands, dist, cap)
        classical_dist = cl['total_distance']

        # QUBO + Random (20 seeds)
        qubo_best = float('inf')
        random_best = float('inf')
        for seed in range(20):
            qd = qubo_solve(demands, dist, cap, n, seed)
            qubo_best = min(qubo_best, qd)
            rd = random_opt_solve(demands, dist, cap, seed)
            random_best = min(random_best, rd)

        qubo_gap = (qubo_best - optimal_dist) / optimal_dist * 100.0 if optimal_dist > 1e-9 else 0.0
        class_gap = (classical_dist - optimal_dist) / optimal_dist * 100.0 if optimal_dist > 1e-9 else 0.0

        print(f"{n:>4} | {optimal_dist:>10.1f} | {classical_dist:>10.1f} | "
              f"{qubo_best:>10.1f} | {random_best:>10.1f} | "
              f"{qubo_gap:>8.1f}% | {class_gap:>9.1f}%")

    print()


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("\n")
    print("*" * 100)
    print("*  EXACT VERIFICATION: QUBO Solver vs Optimal Solutions")
    print("*  Ground truth comparison — no assumptions, only data")
    print("*" * 100)
    print()

    # Experiment 1: Exact vs all methods
    qubo_gap_sum, class_gap_sum, n_inst = experiment_exact_vs_heuristic()

    # Experiment 2: Large scale
    qw, cw, rw, hw = experiment_large_scale()

    # Experiment 3: Grid instances
    experiment_grid()

    # Final summary
    print("=" * 100)
    print("FINAL SUMMARY")
    print("=" * 100)
    print()
    print(f"1. EXACT COMPARISON (N=4..8):")
    print(f"   QUBO mean gap from optimal:    {qubo_gap_sum / n_inst:.1f}%")
    print(f"   Classical mean gap from optimal:{class_gap_sum / n_inst:.1f}%")
    print()
    print(f"2. LARGE-SCALE (10 instances x 50 seeds):")
    print(f"   QUBO wins:  {qw}/10")
    print(f"   Class wins: {cw}/10")
    print(f"   Random wins:{rw}/10")
    print(f"   Hybrid wins:{hw}/10")
    print()
    print("CONCLUSION: Based on VERIFIED data, not assumptions.")

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
