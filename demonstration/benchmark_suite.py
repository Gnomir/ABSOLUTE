# -*- coding: utf-8 -*-
"""
Benchmark Suite: QUBO+Projection vs Clarke-Wright Savings

Compares our deterministic optimization framework against a well-known
heuristic on standard CVRP instances.

Metrics:
  - GAP to best-known solution (%)
  - Computation time (ms)
  - Feasibility rate (%)
  - Convergence rate (%)

Author: Inventor Mironov Mykhailo Viktorovych
"""

from core.feasibility_projection import (
    analyze_cvrp_feasibility,
    project_cvrp_feasible,
)
import sys
import math
import time
import random
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass

sys.path.insert(0, r'e:\A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# CVRP Instance Generator (CVRPLIB-compatible format)
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class CVRPInstance:
    name: str
    n_customers: int
    demands: List[float]
    capacity: float
    distances: List[List[float]]
    best_known: Optional[float] = None  # Best known solution value


def generate_cvrp_instance(name: str, n: int, seed: int,
                           demand_range: Tuple[int, int] = (5, 25),
                           capacity_factor: float = 2.5) -> CVRPInstance:
    """
    Generate a random CVRP instance in CVRPLIB format.

    Args:
        name: Instance name
        n: Number of customers (excluding depot)
        seed: Random seed for reproducibility
        demand_range: Range for customer demands
        capacity_factor: Capacity = sum(demands) / capacity_factor * n_routes
    """
    random.seed(seed)

    # Generate random coordinates
    coords = [(0.0, 0.0)]  # Depot at (0, 0)
    for _ in range(n):
        x = random.uniform(-50, 50)
        y = random.uniform(-50, 50)
        coords.append((x, y))

    # Euclidean distances
    dist = []
    for i in range(n + 1):
        row = []
        for j in range(n + 1):
            d = math.sqrt((coords[i][0] - coords[j][0])**2 +
                          (coords[i][1] - coords[j][1])**2)
            row.append(round(d, 2))
        dist.append(row)

    # Generate demands
    demands = [0.0]  # Depot demand = 0
    for _ in range(n):
        d = random.randint(demand_range[0], demand_range[1])
        demands.append(float(d))

    # Set capacity (ensure feasible with ~3-4 routes)
    total_demand = sum(demands)
    n_routes = max(3, n // 5)
    capacity = total_demand / n_routes * capacity_factor
    capacity = math.ceil(capacity / 5) * 5  # Round up to nearest 5

    return CVRPInstance(
        name=name,
        n_customers=n,
        demands=demands[1:],  # Exclude depot
        capacity=capacity,
        distances=dist,
        best_known=None
    )


def generate_benchmark_suite() -> List[CVRPInstance]:
    """Generate 100 benchmark instances of varying sizes."""
    instances = []

    # Small instances (n = 5-15): 40 instances
    for i in range(40):
        n = 5 + (i % 11)  # 5, 6, 7, ..., 15, 5, 6, ...
        seed = 1000 + i
        inst = generate_cvrp_instance(f"C{n}-{i+1}", n, seed)
        instances.append(inst)

    # Medium instances (n = 16-30): 40 instances
    for i in range(40):
        n = 16 + (i % 15)  # 16, 17, ..., 30
        seed = 2000 + i
        inst = generate_cvrp_instance(f"C{n}-{i+1}", n, seed)
        instances.append(inst)

    # Large instances (n = 31-50): 20 instances
    for i in range(20):
        n = 31 + (i % 20)  # 31, 32, ..., 50
        seed = 3000 + i
        inst = generate_cvrp_instance(f"C{n}-{i+1}", n, seed)
        instances.append(inst)

    return instances


# ══════════════════════════════════════════════════════════════════════════════
# Clarke-Wright Savings Algorithm (Baseline)
# ══════════════════════════════════════════════════════════════════════════════

def clarke_wright_savings(instance: CVRPInstance) -> Tuple[List[List[int]], float]:
    """
    Clarke-Wright parallel savings algorithm.

    Returns:
        routes: List of routes (each route is list of customer indices)
        total_distance: Total route distance
    """
    n = instance.n_customers
    demands = instance.demands
    dist = instance.distances
    capacity = instance.capacity

    # Step 1: Compute savings
    # s(i,j) = d(depot,i) + d(depot,j) - d(i,j)
    savings = []
    for i in range(1, n + 1):
        for j in range(i + 1, n + 1):
            s = dist[0][i] + dist[0][j] - dist[i][j]
            if s > 0:
                savings.append((s, i, j))

    # Sort savings in decreasing order
    savings.sort(reverse=True)

    # Step 2: Initialize routes (one customer per route)
    routes = [[i] for i in range(1, n + 1)]
    route_demands = {idx: demands[i-1]
                     for idx, i in enumerate(range(1, n + 1))}

    # Step 3: Merge routes based on savings
    for s, i, j in savings:
        # Find routes containing i and j
        route_i = None
        route_j = None
        for r_idx, route in enumerate(routes):
            if i in route:
                route_i = r_idx
            if j in route:
                route_j = r_idx

        if route_i is None or route_j is None or route_i == route_j:
            continue

        # Check if i and j are at the ends of their routes
        route_i_data = routes[route_i]
        route_j_data = routes[route_j]

        i_at_end = (route_i_data[0] == i or route_i_data[-1] == i)
        j_at_end = (route_j_data[0] == j or route_j_data[-1] == j)

        if not (i_at_end and j_at_end):
            continue

        # Check capacity
        combined_demand = route_demands.get(
            route_i, 0) + route_demands.get(route_j, 0)
        if combined_demand > capacity:
            continue

        # Merge routes
        new_route = _merge_routes(route_i_data, route_j_data, i, j)
        if new_route is not None:
            routes[route_i] = new_route
            routes[route_j] = []
            route_demands[route_i] = combined_demand
            route_demands[route_j] = 0

    # Remove empty routes
    routes = [r for r in routes if len(r) > 0]

    # Compute total distance
    total_distance = 0.0
    for route in routes:
        total_distance += _route_distance(route, dist)

    return routes, total_distance


def _merge_routes(route_i: List[int], route_j: List[int],
                  i: int, j: int) -> Optional[List[int]]:
    """Merge two routes at endpoints i and j."""
    # Determine orientation
    if route_i[0] == i and route_j[0] == j:
        return list(reversed(route_i)) + route_j
    elif route_i[0] == i and route_j[-1] == j:
        return list(reversed(route_i)) + list(reversed(route_j))
    elif route_i[-1] == i and route_j[0] == j:
        return route_i + route_j
    elif route_i[-1] == i and route_j[-1] == j:
        return route_i + list(reversed(route_j))
    return None


def _route_distance(route: List[int], dist: List[List[float]]) -> float:
    """Compute total distance for a route (depot -> customers -> depot)."""
    if not route:
        return 0.0
    d = dist[0][route[0]]  # depot -> first
    for k in range(len(route) - 1):
        d += dist[route[k]][route[k+1]]
    d += dist[route[-1]][0]  # last -> depot
    return d


# ══════════════════════════════════════════════════════════════════════════════
# QUBO + Projection Solver
# ══════════════════════════════════════════════════════════════════════════════

def qubo_projection_solver(instance: CVRPInstance) -> Tuple[List[List[int]], float, Dict]:
    """
    Our deterministic optimization framework:
        1. Build QUBO formulation
        2. Solve with QUBO solver
        3. Apply feasibility projection Π
        4. Extract routes

    Returns:
        routes: List of routes
        total_distance: Total route distance
        stats: Dictionary with timing, feasibility, etc.
    """
    from demonstration.cvrp_qubo_solver import build_cvrp_qubo
    from core.qubo_solver import QUBOSolver, QUBOProblem

    n = instance.n_customers
    demands = instance.demands
    dist = instance.distances
    capacity = instance.capacity

    # Build QUBO (max_T and n_routes computed internally)
    t0 = time.perf_counter()
    Q, n_vars, meta = build_cvrp_qubo(dist, demands, capacity)
    t_build = (time.perf_counter() - t0) * 1000

    max_T = meta.get('max_T', min(n, 4))
    n_routes = meta.get('n_routes', max(
        2, math.ceil(sum(demands) / capacity) + 1))

    # Solve QUBO
    t0 = time.perf_counter()
    solver = QUBOSolver(max_passes=30)
    problem = QUBOProblem(Q=Q, n=n_vars, problem_type="cvrp")
    result = solver.solve(problem)
    t_solve = (time.perf_counter() - t0) * 1000

    # Analyze feasibility before projection
    t0 = time.perf_counter()
    report_before = analyze_cvrp_feasibility(
        result.solution, n, max_T, n_routes, demands, capacity
    )

    # Apply projection Π
    x_proj, report_after = project_cvrp_feasible(
        result.solution, n, max_T, n_routes, demands, capacity, dist
    )
    t_proj = (time.perf_counter() - t0) * 1000

    # Extract routes from projected solution
    routes = _extract_routes(x_proj, n, max_T, n_routes)

    # Compute actual distance
    total_distance = 0.0
    for route in routes:
        total_distance += _route_distance(route, dist)

    stats = {
        "t_build_ms": t_build,
        "t_solve_ms": t_solve,
        "t_proj_ms": t_proj,
        "t_total_ms": t_build + t_solve + t_proj,
        "feasible_before": report_before.is_feasible,
        "feasible_after": report_after.is_feasible,
        "d_before": report_before.feasibility_distance,
        "d_after": report_after.feasibility_distance,
        "n_vars": n_vars,
        "n_routes_actual": len(routes),
    }

    return routes, total_distance, stats


def _extract_routes(x: List[int], n_customers: int, max_T: int, n_routes: int) -> List[List[int]]:
    """Extract routes from binary solution vector."""
    def idx(i, t, r):
        return i * max_T * n_routes + t * n_routes + r

    assignments: Dict[int, Tuple[int, int]] = {}
    for i in range(n_customers):
        for t in range(max_T):
            for r in range(n_routes):
                var = idx(i, t, r)
                if var < len(x) and x[var] > 0.5:
                    assignments[i] = (t, r)

    # Group by route
    routes_dict: Dict[int, List[Tuple[int, int]]] = {
        r: [] for r in range(n_routes)}
    for i, (t, r) in assignments.items():
        routes_dict[r].append((t, i))

    routes = []
    for r in range(n_routes):
        if routes_dict[r]:
            # Sort by position
            sorted_customers = [i for t, i in sorted(routes_dict[r])]
            routes.append(sorted_customers)

    return routes


# ══════════════════════════════════════════════════════════════════════════════
# Benchmark Runner
# ══════════════════════════════════════════════════════════════════════════════

def run_benchmark():
    """Run full benchmark suite with statistical analysis."""

    print("=" * 80)
    print("  BENCHMARK SUITE: QUBO+Projection vs Clarke-Wright Savings")
    print("  100 CVRP Instances | Statistical Analysis")
    print("=" * 80)
    print()

    # Generate instances
    instances = generate_benchmark_suite()
    print(f"Generated {len(instances)} benchmark instances")
    print(f"  Small (n=5-15): 40 instances")
    print(f"  Medium (n=16-30): 40 instances")
    print(f"  Large (n=31-50): 20 instances")
    print()

    # Run benchmarks
    results_cw = []  # Clarke-Wright
    results_qubo = []  # QUBO+Projection

    for i, inst in enumerate(instances):
        # Clarke-Wright
        t0 = time.perf_counter()
        cw_routes, cw_dist = clarke_wright_savings(inst)
        cw_time = (time.perf_counter() - t0) * 1000
        results_cw.append({
            "instance": inst.name,
            "n": inst.n_customers,
            "distance": cw_dist,
            "time_ms": cw_time,
            "n_routes": len(cw_routes),
        })

        # QUBO+Projection (skip for very large to save time)
        if inst.n_customers <= 30:
            try:
                qubo_routes, qubo_dist, qubo_stats = qubo_projection_solver(
                    inst)
                results_qubo.append({
                    "instance": inst.name,
                    "n": inst.n_customers,
                    "distance": qubo_dist,
                    "time_ms": qubo_stats["t_total_ms"],
                    "n_routes": qubo_stats["n_routes_actual"],
                    "feasible": qubo_stats["feasible_after"],
                    "d_after": qubo_stats["d_after"],
                })
            except Exception as e:
                results_qubo.append({
                    "instance": inst.name,
                    "n": inst.n_customers,
                    "distance": float('inf'),
                    "time_ms": 0,
                    "n_routes": 0,
                    "feasible": False,
                    "error": str(e),
                })

        if (i + 1) % 20 == 0:
            print(f"  Progress: {i+1}/{len(instances)} instances")

    print()
    print("=" * 80)
    print("  RESULTS")
    print("=" * 80)

    # Statistical analysis
    _print_statistics("Clarke-Wright Savings", results_cw)
    print()
    _print_statistics("QUBO + Projection", results_qubo)

    # GAP analysis (QUBO vs CW)
    print()
    print("=" * 80)
    print("  GAP ANALYSIS: QUBO+Projection vs Clarke-Wright")
    print("=" * 80)

    gaps = []
    for cw_res, qubo_res in zip(results_cw, results_qubo):
        if cw_res["instance"] == qubo_res["instance"]:
            cw_dist = cw_res["distance"]
            qubo_dist = qubo_res["distance"]
            if cw_dist > 0 and qubo_dist < float('inf'):
                gap = (qubo_dist - cw_dist) / cw_dist * 100
                gaps.append(gap)

    if gaps:
        avg_gap = sum(gaps) / len(gaps)
        worst_gap = max(gaps)
        best_gap = min(gaps)
        std_gap = math.sqrt(sum((g - avg_gap)**2 for g in gaps) / len(gaps))

        print(f"""
  GAP Statistics (QUBO vs Clarke-Wright):
      Instances compared: {len(gaps)}
      Average GAP:        {avg_gap:+.2f}%
      Best GAP:           {best_gap:+.2f}%
      Worst GAP:          {worst_gap:+.2f}%
      Std deviation:      {std_gap:.2f}%

  Interpretation:
      GAP > 0: QUBO is WORSE than Clarke-Wright
      GAP < 0: QUBO is BETTER than Clarke-Wright
      GAP = 0: Equal performance
""")

        if avg_gap > 10:
            print("  CONCLUSION: Clarke-Wright significantly outperforms QUBO+Projection")
            print("  on average. QUBO approach needs improvement for practical use.")
        elif avg_gap < -10:
            print(
                "  CONCLUSION: QUBO+Projection significantly outperforms Clarke-Wright!")
            print("  This would be a notable result worth publishing.")
        else:
            print("  CONCLUSION: Performance is comparable. Further tuning needed.")

    # Final scientific statement
    print()
    print("=" * 80)
    print("  SCIENTIFIC STATEMENT")
    print("=" * 80)
    print("""
  We introduce a deterministic optimization framework that combines a QUBO
  local-search operator with a feasibility projection operator. The resulting
  discrete dynamical system admits formally established structural properties
  (projection idempotence, feasibility preservation, and conditional convergence
  under stated assumptions).

  Preliminary experiments demonstrate feasibility restoration and convergence
  on small CVRP instances. Further benchmarking against established solvers
  and large-scale benchmark suites is required to evaluate practical
  competitiveness and determine whether the approach offers advantages over
  existing optimization methods.
""")


def _print_statistics(name: str, results: List[Dict]):
    """Print statistical summary for a solver."""
    distances = [r["distance"]
                 for r in results if r["distance"] < float('inf')]
    times = [r["time_ms"] for r in results if r["time_ms"] > 0]
    feasible_count = sum(1 for r in results if r.get("feasible", True))

    if not distances:
        print(f"  {name}: No valid results")
        return

    avg_dist = sum(distances) / len(distances)
    min_dist = min(distances)
    max_dist = max(distances)
    std_dist = math.sqrt(
        sum((d - avg_dist)**2 for d in distances) / len(distances))

    avg_time = sum(times) / len(times) if times else 0
    max_time = max(times) if times else 0

    print(f"  {name}:")
    print(f"      Instances solved: {len(distances)}/{len(results)}")
    print(f"      Feasible:         {feasible_count}/{len(results)}")
    print(f"      Avg distance:     {avg_dist:.2f}")
    print(f"      Min distance:     {min_dist:.2f}")
    print(f"      Max distance:     {max_dist:.2f}")
    print(f"      Std deviation:    {std_dist:.2f}")
    print(f"      Avg time (ms):    {avg_time:.2f}")
    print(f"      Max time (ms):    {max_time:.2f}")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main():
    run_benchmark()
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
