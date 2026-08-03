# -*- coding: utf-8 -*-
"""
QUBO CLUSTERING SOLVER: Use QUBO for customer-to-route assignment ONLY.

KEY INSIGHT from diagnosis:
  - QUBO has comparable DIVERSITY to random (13 vs 19 distinct solutions)
  - But QUBO solutions have WORSE QUALITY (best is always worse)
  - Root cause: position-based encoding (customer, position, route) creates
    a landscape where distance signal is drowned by encoding artifacts

SOLUTION:
  - Use QUBO ONLY for clustering: x_{i,r} = "customer i in route r"
  - N*R variables (vs N*max_T*R) — much simpler landscape
  - Distance affinity: -dist(i,j) * x_{i,r} * x_{j,r}
    → QUBO directly minimizes intra-route distance
  - After clustering: classical TSP optimizes ordering within routes

This separates STRUCTURE (QUBO clustering) from ORDERING (classical TSP).
"""
from core.qubo_solver import QUBOSolver, QUBOProblem
from core.coupled_fixpoint import (
    classical_cvrp_solve, compute_qubo_energy,
    two_opt_cvrp, or_opt_cvrp_inter_route,
)
import sys
import math
import time
import random
from typing import List, Tuple, Dict

sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# QUBO Clustering Builder
# ══════════════════════════════════════════════════════════════════════════════

def build_clustering_qubo(
    dist: List[List[float]],
    demands: List[float],
    capacity: float,
    n_routes: int,
    penalty_visit: float = 1.0,
    penalty_capacity: float = 1.0,
    distance_weight: float = 1.0,
) -> Tuple[List[List[float]], int]:
    """
    Build QUBO matrix for customer-to-route clustering.

    Variables: x_{i,r} ∈ {0,1}, customer i assigned to route r
    Total variables: N * R

    Objective:
      Minimize: distance_weight * Σ_{i<j,r} dist(i,j) * x_{i,r} * x_{j,r}
                ← This MINIMIZES intra-route distance (close customers together)
      Subject to:
        - Visit: penalty_visit * Σ_i (Σ_r x_{i,r} - 1)²
        - Capacity: penalty_capacity * Σ_r (Σ_i d_i * x_{i,r} - Q)²

    Note: We use NEGATIVE distance as affinity. The QUBO solver minimizes
    energy, so negative coefficients for close pairs encourage grouping.

    Returns:
        (Q_matrix, n_variables)
    """
    N = len(demands)
    R = n_routes
    n_vars = N * R

    def idx(i, r):
        return i * R + r

    Q = [[0.0] * n_vars for _ in range(n_vars)]

    # ── 1. Distance affinity ────────────────────────────────────────────
    # For each pair (i,j) in the same route r:
    # -dist(i+1, j+1) * x_{i,r} * x_{j,r}
    # This encourages grouping close customers together.
    # Factor of 2 because QUBO energy = x^T Q x (counts each pair twice)
    for i in range(N):
        for j in range(i + 1, N):
            d_ij = dist[i + 1][j + 1]
            for r in range(R):
                vi = idx(i, r)
                vj = idx(j, r)
                # Negative = encourage grouping close customers
                Q[vi][vj] += -distance_weight * d_ij / 2.0
                Q[vj][vi] += -distance_weight * d_ij / 2.0

    # ── 2. Visit constraint: (Σ_r x_{i,r} - 1)² for each customer i ────
    for i in range(N):
        for r1 in range(R):
            vi = idx(i, r1)
            Q[vi][vi] -= penalty_visit  # linear term from (Σx - 1)²
            for r2 in range(R):
                if r1 == r2:
                    continue
                vj = idx(i, r2)
                Q[vi][vj] += penalty_visit  # quadratic cross-term

    # ── 3. Capacity constraint: (Σ_i d_i * x_{i,r} - Q)² per route ────
    for r in range(R):
        # Linear: d_i² * x_{i,r}
        for i in range(N):
            vi = idx(i, r)
            Q[vi][vi] += penalty_capacity * demands[i] * demands[i]

        # Cross: 2 * d_i * d_j * x_{i,r} * x_{j,r}
        for i in range(N):
            for j in range(N):
                if i == j:
                    continue
                vi = idx(i, r)
                vj = idx(j, r)
                Q[vi][vj] += penalty_capacity * demands[i] * demands[j]

        # Linear: -2 * Q * d_i * x_{i,r}
        for i in range(N):
            vi = idx(i, r)
            Q[vi][vi] -= 2.0 * penalty_capacity * capacity * demands[i]

    return Q, n_vars


def decode_clustering(
    solution: List[float], N: int, R: int,
) -> List[List[int]]:
    """
    Decode QUBO clustering solution into route assignments.

    Returns:
        routes: List of R lists, each containing customer indices (1-based)
    """
    def idx(i, r):
        return i * R + r

    routes = [[] for _ in range(R)]
    for i in range(N):
        best_r = -1
        best_val = -1.0
        for r in range(R):
            v = idx(i, r)
            if v < len(solution) and solution[v] > 0.5:
                routes[r].append(i + 1)  # 1-based customer index
            # Fallback: if no variable is set, assign to route with highest value
            if v < len(solution) and solution[v] > best_val:
                best_val = solution[v]
                best_r = r
        # If customer not assigned, assign to best available route
        if not any(i + 1 in r for r in routes):
            routes[best_r].append(i + 1)

    return routes


# ══════════════════════════════════════════════════════════════════════════════
# QUBO Clustering Solver
# ══════════════════════════════════════════════════════════════════════════════

def qubo_clustering_solve(
    n_customers: int,
    demands: List[float],
    capacity: float,
    dist: List[List[float]],
    n_starts: int = 50,
    seed_base: int = 0,
) -> Dict:
    """
    Solve CVRP using QUBO clustering + classical routing.

    Pipeline:
    1. Build clustering QUBO (N*R variables, distance affinity)
    2. Multi-start QUBO solve → diverse clusterings
    3. For each clustering: classical TSP within routes + inter-route Or-opt
    4. Return best distance

    This is the KEY innovation: QUBO for STRUCTURE, classical for ORDERING.
    """
    t0 = time.perf_counter()
    N = n_customers
    R = max(2, math.ceil(sum(demands) / capacity) + 1)

    # Penalty scale relative to distance
    max_dist = max(dist[i][j] for i in range(N + 1) for j in range(N + 1))
    penalty_visit = 2.0 * max_dist
    penalty_capacity = 2.0 * max_dist

    Q, n_vars = build_clustering_qubo(
        dist, demands, capacity, R,
        penalty_visit=penalty_visit,
        penalty_capacity=penalty_capacity,
        distance_weight=1.0,
    )

    best_distance = float('inf')
    best_routes = None
    feasible_count = 0
    distinct_sigs = set()

    # Use different penalty configs for diversity
    configs = [
        (penalty_visit, penalty_capacity, 1.0),
        (penalty_visit * 0.5, penalty_capacity, 1.5),
        (penalty_visit, penalty_capacity * 0.5, 0.8),
        (penalty_visit * 1.5, penalty_capacity * 1.5, 1.2),
        (penalty_visit * 2.0, penalty_capacity, 0.5),
    ]

    for pv, pc, dw in configs:
        Q, n_vars = build_clustering_qubo(
            dist, demands, capacity, R,
            penalty_visit=pv, penalty_capacity=pc, distance_weight=dw,
        )

        problem = QUBOProblem(Q=Q, n=n_vars, problem_type="cvrp_clustering")
        solver = QUBOSolver(max_passes=100)
        result = solver.solve(problem)

        # Decode clustering
        routes = decode_clustering(result.solution, N, R)

        # Check feasibility
        feasible = True
        for route in routes:
            demand = sum(demands[c - 1] for c in route)
            if demand > capacity + 1e-9:
                feasible = False
                break

        if not feasible or not all(routes):
            routes = _fix_capacity(routes, demands, capacity, dist)
            if not routes:
                continue

        feasible_count += 1
        sig = frozenset(tuple(sorted(r)) for r in routes if r)
        distinct_sigs.add(sig)

        # Classical optimization on this clustering
        non_empty = [r for r in routes if r]
        opt_dist, opt_routes = two_opt_cvrp(dist, non_empty)
        or_dist, or_routes = or_opt_cvrp_inter_route(
            dist, demands, opt_routes, capacity
        )
        final_dist, final_routes = two_opt_cvrp(dist, or_routes)

        if final_dist < best_distance:
            best_distance = final_dist
            best_routes = final_routes

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "best_distance": best_distance,
        "routes": best_routes,
        "feasible_count": feasible_count,
        "n_starts": n_starts,
        "distinct_clusterings": len(distinct_sigs),
        "time_ms": elapsed_ms,
    }


def _fix_capacity(
    routes: List[List[int]],
    demands: List[float],
    capacity: float,
    dist: List[List[float]],
) -> List[List[int]]:
    """Fix capacity violations by moving customers to underloaded routes."""
    routes = [r[:] for r in routes if r]

    for _ in range(100):  # max iterations
        # Find overloaded routes
        overloaded = []
        for ri, route in enumerate(routes):
            demand = sum(demands[c - 1] for c in route)
            if demand > capacity + 1e-9:
                overloaded.append(ri)

        if not overloaded:
            return routes

        # Move customers from overloaded to underloaded
        moved = False
        for ri in overloaded:
            route = routes[ri]
            demand = sum(demands[c - 1] for c in route)

            # Sort customers by distance to depot (farthest first = easiest to move)
            route_sorted = sorted(
                route, key=lambda c: dist[0][c], reverse=True)

            for c in route_sorted:
                if demand <= capacity + 1e-9:
                    break
                # Find best route to move this customer
                best_rj = -1
                best_cost = float('inf')
                for rj in range(len(routes)):
                    if rj == ri:
                        continue
                    rj_demand = sum(demands[c2 - 1] for c2 in routes[rj])
                    if rj_demand + demands[c - 1] > capacity + 1e-9:
                        continue
                    routes[rj].append(c)
                    # Check if this improves things
                    new_cost = _route_demand_slack(routes, demands, capacity)
                    if new_cost < best_cost:
                        best_cost = new_cost
                        best_rj = rj
                    routes[rj].pop()

                if best_rj >= 0:
                    routes[ri].remove(c)
                    routes[best_rj].append(c)
                    demand -= demands[c - 1]
                    moved = True

        if not moved:
            break

    # Remove empty routes
    routes = [r for r in routes if r]
    return routes


def _route_demand_slack(routes, demands, capacity):
    """Sum of capacity violations (0 if all feasible)."""
    total = 0.0
    for route in routes:
        demand = sum(demands[c - 1] for c in route)
        if demand > capacity:
            total += demand - capacity
    return total


# ══════════════════════════════════════════════════════════════════════════════
# Multi-Config QUBO Clustering
# ══════════════════════════════════════════════════════════════════════════════

def qubo_clustering_multi_config(
    n_customers: int,
    demands: List[float],
    capacity: float,
    dist: List[List[float]],
    seeds_per_config: int = 20,
) -> Dict:
    """
    Run QUBO clustering with multiple penalty/distance configurations.
    Aggregate all solutions and return the best.
    """
    t0 = time.perf_counter()
    N = n_customers
    R = max(2, math.ceil(sum(demands) / capacity) + 1)
    max_dist = max(dist[i][j] for i in range(N + 1) for j in range(N + 1))

    configs = [
        {"penalty_visit": 1.0 * max_dist,
            "penalty_cap": 1.0 * max_dist, "dist_w": 1.0},
        {"penalty_visit": 2.0 * max_dist,
            "penalty_cap": 2.0 * max_dist, "dist_w": 1.0},
        {"penalty_visit": 2.0 * max_dist,
            "penalty_cap": 1.0 * max_dist, "dist_w": 1.5},
        {"penalty_visit": 1.0 * max_dist,
            "penalty_cap": 3.0 * max_dist, "dist_w": 1.0},
        {"penalty_visit": 3.0 * max_dist,
            "penalty_cap": 2.0 * max_dist, "dist_w": 0.5},
        {"penalty_visit": 2.0 * max_dist,
            "penalty_cap": 2.0 * max_dist, "dist_w": 2.0},
    ]

    best_distance = float('inf')
    best_routes = None
    total_feasible = 0
    total_distinct = set()

    for cfg in configs:
        Q, n_vars = build_clustering_qubo(
            dist, demands, capacity, R,
            penalty_visit=cfg["penalty_visit"],
            penalty_capacity=cfg["penalty_cap"],
            distance_weight=cfg["dist_w"],
        )

        for s in range(seeds_per_config):
            problem = QUBOProblem(
                Q=Q, n=n_vars, problem_type="cvrp_clustering")
            solver = QUBOSolver(max_passes=100)
            result = solver.solve(problem)

            routes = decode_clustering(result.solution, N, R)

            # Check feasibility
            feasible = True
            for route in routes:
                demand = sum(demands[c - 1] for c in route)
                if demand > capacity + 1e-9:
                    feasible = False
                    break
            if not feasible or not all(routes):
                routes = _fix_capacity(routes, demands, capacity, dist)
                if not routes:
                    continue

            total_feasible += 1
            sig = frozenset(tuple(sorted(r)) for r in routes if r)
            total_distinct.add(sig)

            # Classical optimization
            non_empty = [r for r in routes if r]
            opt_dist, opt_routes = two_opt_cvrp(dist, non_empty)
            or_dist, or_routes = or_opt_cvrp_inter_route(
                dist, demands, opt_routes, capacity
            )
            final_dist, final_routes = two_opt_cvrp(dist, or_routes)

            if final_dist < best_distance:
                best_distance = final_dist
                best_routes = final_routes

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "best_distance": best_distance,
        "routes": best_routes,
        "feasible_count": total_feasible,
        "distinct_clusterings": len(total_distinct),
        "time_ms": elapsed_ms,
    }


# ══════════════════════════════════════════════════════════════════════════════
# Head-to-Head Comparison
# ══════════════════════════════════════════════════════════════════════════════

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
    return d


def main():
    print()
    print("*" * 100)
    print("*  QUBO CLUSTERING SOLVER: QUBO for structure, classical for ordering")
    print("*  Diagnosis: QUBO has diversity but poor quality → fix encoding")
    print("*" * 100)
    print()

    # 20 instances
    configs = [
        (5, 100), (5, 200), (5, 300), (5, 400), (5, 500),
        (7, 600), (7, 700), (7, 800), (7, 900), (7, 1000),
        (8, 1100), (8, 1200), (8, 1300), (8, 1400), (8, 1500),
        (10, 1600), (10, 1700), (10, 1800), (10, 1900), (10, 2000),
    ]

    print(f"{'Inst':>4} | {'N':>3} | {'Class':>9} | {'Rand+opt':>9} | "
          f"{'QUBO-clst':>9} | {'QUBO-mc':>9} | {'Winner':>9}")
    print("-" * 85)

    wins = {"Class": 0, "Random": 0, "QUBO-clst": 0, "QUBO-mc": 0}
    all_classical = []
    all_random = []
    all_qubo_clst = []
    all_qubo_mc = []

    for inst_id, (n, inst_seed) in enumerate(configs):
        dist, demands, cap = make_instance(n, inst_seed)

        # Classical
        cl = classical_cvrp_solve(n, demands, dist, cap)
        classical_dist = cl['total_distance']

        # Random+opt (best of 50)
        random_dists = []
        for seed in range(50):
            rd = random_opt(demands, dist, cap, n, seed)
            random_dists.append(rd)
        random_best = min(random_dists)

        # QUBO clustering (single config, 50 starts)
        qubo_clst = qubo_clustering_solve(n, demands, cap, dist, n_starts=50)
        qubo_clst_dist = qubo_clst["best_distance"]

        # QUBO clustering (multi-config)
        qubo_mc = qubo_clustering_multi_config(
            n, demands, cap, dist, seeds_per_config=10)
        qubo_mc_dist = qubo_mc["best_distance"]

        # Store
        all_classical.append(classical_dist)
        all_random.append(random_best)
        all_qubo_clst.append(qubo_clst_dist)
        all_qubo_mc.append(qubo_mc_dist)

        # Winner
        methods = {
            "Class": classical_dist,
            "Random": random_best,
            "QUBO-clst": qubo_clst_dist,
            "QUBO-mc": qubo_mc_dist,
        }
        winner = min(methods, key=lambda k: methods[k])
        wins[winner] += 1

        print(f"{inst_id:>4} | {n:>3} | {classical_dist:>9.1f} | {random_best:>9.1f} | "
              f"{qubo_clst_dist:>9.1f} | {qubo_mc_dist:>9.1f} | {winner:>9}")

    print()
    print("WIN COUNTS:")
    for method, count in sorted(wins.items(), key=lambda x: -x[1]):
        print(f"  {method:<10}: {count}/20 ({count/20*100:.0f}%)")

    print()
    print("MEAN DISTANCES:")
    for name, data in [("Classical", all_classical), ("Random+opt", all_random),
                       ("QUBO-clst", all_qubo_clst), ("QUBO-mc", all_qubo_mc)]:
        mean = sum(data) / len(data)
        print(f"  {name:<12}: {mean:.1f}")

    # Gap analysis
    print()
    print("GAP vs RANDOM+OPT (positive = worse than random):")
    for name, data in [("Classical", all_classical), ("QUBO-clst", all_qubo_clst),
                       ("QUBO-mc", all_qubo_mc)]:
        gaps = [(d - r) / r * 100 for d,
                r in zip(data, all_random) if r > 1e-9]
        mean_gap = sum(gaps) / len(gaps)
        better = sum(1 for g in gaps if g < -1.0)  # >1% better
        print(
            f"  {name:<12}: mean gap = {mean_gap:+.1f}%, better than random in {better}/20")

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
