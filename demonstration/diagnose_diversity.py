# -*- coding: utf-8 -*-
"""
DIAGNOSIS: Why does QUBO lose to Random+opt?

Hypothesis: All QUBO seeds converge to the SAME basin of attraction.
Different seeds → same local optimum → no diversity → can't beat random.

This script measures:
1. How many DISTINCT solutions does QUBO produce across 50 seeds?
2. How many DISTINCT solutions does Random+opt produce?
3. What is the pairwise distance between QUBO solutions (Hamming in assignment space)?
4. Does perturbation break the basin?
"""
from demonstration.cvrp_qubo_solver import build_cvrp_qubo
from core.coupled_fixpoint import (
    manifold_iteration, generate_random_feasible_start,
    _decode_assignments, _compute_total_distance_from_assignments,
    two_opt_cvrp, or_opt_cvrp_inter_route,
)
import sys
import math
import random
import time
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')


def assignments_to_routes(assignments, n):
    """Convert QUBO assignments to route list."""
    route_map = {}
    for cust, (pos, route) in assignments.items():
        if route not in route_map:
            route_map[route] = []
        route_map[route].append((pos, cust + 1))
    return [tuple(sorted([c for _, c in stops])) for _, stops in sorted(route_map.items())]


def solution_signature(routes):
    """Canonical signature: frozenset of route tuples."""
    return frozenset(tuple(sorted(r)) for r in routes)


def route_hamming(routes_a, routes_b):
    """Measure structural difference between two route sets.
    Count customers that are in different routes."""
    # Build customer->route mapping
    map_a = {}
    for ri, r in enumerate(routes_a):
        for c in r:
            map_a[c] = ri
    map_b = {}
    for ri, r in enumerate(routes_b):
        for c in r:
            map_b[c] = ri

    # Count customers in different routes
    all_customers = set(map_a.keys()) | set(map_b.keys())
    if not all_customers:
        return 0.0
    different = sum(1 for c in all_customers
                    if map_a.get(c, -1) != map_b.get(c, -2))
    return different / len(all_customers)


def make_instance(n, seed):
    rng = random.Random(seed)
    dist = [[0.0]*(n+1) for _ in range(n+1)]
    for i in range(n+1):
        for j in range(i+1, n+1):
            d = rng.uniform(10.0, 100.0)
            dist[i][j] = d
            dist[j][i] = d
    demands = [rng.uniform(5.0, 30.0) for _ in range(n)]
    cap = sum(demands) / 2.5
    return dist, demands, cap


def random_opt(demands, dist, cap, n, seed):
    rng = random.Random(seed)
    unvisited = list(range(1, n+1))
    routes = []
    while unvisited:
        route = []
        rem = cap
        while unvisited:
            cands = [c for c in unvisited if demands[c-1] <= rem + 1e-9]
            if not cands:
                break
            c = rng.choice(cands)
            route.append(c)
            unvisited.remove(c)
            rem -= demands[c-1]
        if route:
            routes.append(route)
    d, r = two_opt_cvrp(dist, routes)
    d, r = or_opt_cvrp_inter_route(dist, demands, r, cap)
    d, r = two_opt_cvrp(dist, r)
    return d, r


def main():
    print("=" * 90)
    print("DIAGNOSIS: Why does QUBO lose to Random+opt?")
    print("=" * 90)

    for inst_id, (n, inst_seed) in enumerate([(8, 1100), (10, 1600)]):
        dist, demands, cap = make_instance(n, inst_seed)
        MT = max(2, min(n, 4))
        R = max(2, min(n, 4))

        print(f"\n{'─'*90}")
        print(f"Instance {inst_id}: N={n}, seed={inst_seed}")
        print(f"{'─'*90}")

        # ── QUBO: 50 seeds, same penalty ──
        Q, nv, meta = build_cvrp_qubo(dist, demands, cap)
        qubo_sigs = []
        qubo_dists = []
        qubo_routes_all = []

        for seed in range(50):
            x0 = generate_random_feasible_start(
                n, MT, R, demands, cap, seed=seed)
            conv = manifold_iteration(x0, Q, n, MT, R, demands, cap, dist=dist)
            assignments = _decode_assignments(conv.x_final, n, MT, R)
            if len(assignments) < n:
                qubo_dists.append(float('inf'))
                continue
            d = _compute_total_distance_from_assignments(assignments, dist, n)
            qubo_dists.append(d)
            routes = assignments_to_routes(assignments, n)
            qubo_routes_all.append(routes)
            qubo_sigs.append(solution_signature(routes))

        # Count distinct QUBO solutions
        distinct_qubo = len(set(qubo_sigs))
        qubo_feasible = sum(1 for d in qubo_dists if d < float('inf'))

        print(f"\nQUBO (fixed penalty=2.0):")
        print(f"  Feasible: {qubo_feasible}/50")
        print(f"  DISTINCT solutions: {distinct_qubo}/50")
        if qubo_routes_all:
            # Pairwise Hamming distances
            hams = []
            for i in range(min(20, len(qubo_routes_all))):
                for j in range(i+1, min(20, len(qubo_routes_all))):
                    hams.append(route_hamming(
                        qubo_routes_all[i], qubo_routes_all[j]))
            avg_ham = sum(hams) / len(hams) if hams else 0
            print(
                f"  Avg pairwise Hamming: {avg_ham:.3f} (0=identical, 1=all different)")

        qubo_best = min(qubo_dists) if qubo_dists else float('inf')
        qubo_sorted = sorted(d for d in qubo_dists if d < float('inf'))
        if len(qubo_sorted) >= 5:
            print(f"  Best: {qubo_sorted[0]:.1f}, 5th: {qubo_sorted[4]:.1f}, "
                  f"spread: {qubo_sorted[-1] - qubo_sorted[0]:.1f}")

        # ── QUBO: 50 seeds, 6 penalty configs ──
        penalty_configs = [
            (0.5, 0.5), (1.0, 0.5), (1.0, 1.0), (1.5, 1.0),
            (2.0, 1.0), (3.0, 1.5),
        ]
        all_sigs = set()
        all_dists = []
        all_routes_list = []

        for ps, cr in penalty_configs:
            Q2, _, _ = build_cvrp_qubo(
                dist, demands, cap, penalty_scale=ps, capacity_ratio=cr)
            for seed in range(20):
                x0 = generate_random_feasible_start(
                    n, MT, R, demands, cap, seed=seed)
                conv = manifold_iteration(
                    x0, Q2, n, MT, R, demands, cap, dist=dist)
                assignments = _decode_assignments(conv.x_final, n, MT, R)
                if len(assignments) < n:
                    continue
                d = _compute_total_distance_from_assignments(
                    assignments, dist, n)
                all_dists.append(d)
                routes = assignments_to_routes(assignments, n)
                all_routes_list.append(routes)
                all_sigs.add(solution_signature(routes))

        print(f"\nQUBO (6 penalties x 20 seeds = 120 runs):")
        print(f"  DISTINCT solutions: {len(all_sigs)}")
        if all_routes_list:
            hams2 = []
            for i in range(min(30, len(all_routes_list))):
                for j in range(i+1, min(30, len(all_routes_list))):
                    hams2.append(route_hamming(
                        all_routes_list[i], all_routes_list[j]))
            avg_ham2 = sum(hams2) / len(hams2) if hams2 else 0
            print(f"  Avg pairwise Hamming: {avg_ham2:.3f}")
        multi_best = min(all_dists) if all_dists else float('inf')
        print(f"  Best distance: {multi_best:.1f}")

        # ── Random+opt: 50 seeds ──
        random_sigs = []
        random_dists = []
        random_routes_all = []

        for seed in range(50):
            d, routes = random_opt(demands, dist, cap, n, seed)
            random_dists.append(d)
            random_routes_all.append(routes)
            # Convert to signature
            sig = frozenset(tuple(sorted(r)) for r in routes)
            random_sigs.append(sig)

        distinct_random = len(set(random_sigs))
        random_best = min(random_dists)

        print(f"\nRandom+opt (50 seeds):")
        print(f"  DISTINCT solutions: {distinct_random}/50")
        if random_routes_all:
            hams3 = []
            for i in range(min(20, len(random_routes_all))):
                for j in range(i+1, min(20, len(random_routes_all))):
                    hams3.append(route_hamming(
                        random_routes_all[i], random_routes_all[j]))
            avg_ham3 = sum(hams3) / len(hams3) if hams3 else 0
            print(f"  Avg pairwise Hamming: {avg_ham3:.3f}")
        print(f"  Best: {min(random_dists):.1f}")

        # ── Summary ──
        print(f"\n{'─'*90}")
        print(f"SUMMARY:")
        print(
            f"  QUBO fixed penalty: {distinct_qubo} distinct, best={qubo_best:.1f}")
        print(
            f"  QUBO multi-penalty: {len(all_sigs)} distinct, best={multi_best:.1f}")
        print(
            f"  Random+opt:         {distinct_random} distinct, best={random_best:.1f}")
        print(
            f"  Diversity ratio: QUBO {distinct_qubo} vs Random {distinct_random}")

    print()
    print("=" * 90)
    print("DIAGNOSIS COMPLETE")
    print("=" * 90)


if __name__ == "__main__":
    main()
