# -*- coding: utf-8 -*-
"""
Logistics Research — CVRP vs. a Free Industrial-Grade Reference (OR-Tools)
═══════════════════════════════════════════════════════════════════════════════

Motivation: the user asked whether A.B.S.O.L.U.T.E. beats a commercial solver
costing $10,000+/year (Gurobi-class). Gurobi/CPLEX are NOT installed here
(commercial, no license available) — docs/COMPETITIVE_ANALYSIS.md's existing
"Benchmark Results (Literature)" table cites numbers like "~500,000" with no
source/reproduction script, which is not evidence. This script replaces that
with a REAL, reproducible, honestly-reported comparison using Google OR-Tools
(free, Apache 2.0, genuinely industrial-grade — this is the same routing
engine real logistics companies run in production, and a fair stand-in for
what a paid solver would achieve on this problem class).

IMPORTANT — a prior CVRP QUBO generator already exists in this repo
(experiments/exotic_problem_arena.py::gen_cvrp) but it is NOT a fair
comparison target: it only assigns customers to vehicles with a soft,
approximate proximity/capacity penalty and has NO route-sequencing
variables at all — there is no way to decode an actual vehicle tour or
compute a real total distance from its solution. Comparing our "energy"
against OR-Tools' real route distance on that encoding would be comparing
two different problems. This script instead builds a proper two-stage
pipeline that produces a REAL, drivable route with a REAL total distance:

  Stage 1 — Capacity-constrained clustering (QUBO, solved by our arena):
    x[c][v] = 1 iff customer c is assigned to vehicle v.
    Assignment constraint: Σ_v x[c][v] = 1 (standard equality penalty).
    Capacity constraint: Σ_c demand[c]*x[c][v] ≤ cap, encoded EXACTLY via
    binary slack variables (Σ demand*x + slack = cap) — not an approximate
    "if load > 0.8*cap add a penalty" hack. This is the standard, correct
    QUBO inequality-to-equality technique.

  Stage 2 — Per-vehicle routing (TSP QUBO, solved by our arena):
    For each vehicle's assigned customer set (+ depot), solve a TSP via
    core.qubo_solver.build_tsp_qubo / QUBOSolver and decode a real tour.
    Total distance = Σ over vehicles of (depot → customers → depot).

  OR-Tools side: ortools.constraint_solver routing model solves the FULL
  joint clustering+routing problem directly (this is what it's actually
  built for) on the IDENTICAL depot/customer coordinates, demands, vehicle
  count and capacity — giving a real, industrial-grade total distance to
  compare against.

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-30
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import json
import math
import time
import random
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import SOLVERS, edges_from_qubo  # noqa: E402
from core.qubo_ops import compute_energy  # noqa: E402
from core.qubo_solver import QUBOSolver, QUBOProblem, build_tsp_qubo, decode_tsp_solution  # noqa: E402
from core.hard_timeout import run_with_hard_timeout  # noqa: E402

from ortools.constraint_solver import routing_enums_pb2  # noqa: E402
from ortools.constraint_solver import pywrapcp  # noqa: E402

RESULTS_DIR = Path(__file__).parent.parent / "alo_calibration" / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# INSTANCE GENERATION (shared ground truth for both sides)
# ══════════════════════════════════════════════════════════════════════════════

def generate_cvrp_instance(n_customers: int, n_vehicles: int, slack_factor: float = 1.3,
                            seed: int = 2026) -> Dict[str, Any]:
    """
    Depot at index 0, customers at 1..n_customers. Euclidean plane, km-scale.

    Capacity is derived from total demand with a realistic slack_factor
    (1.3x = 30% headroom, typical for real CVRP instances) rather than a
    fixed constant — a hardcoded capacity can accidentally make an instance
    near-infeasible (bin-packing-tight) at some scales and trivially loose
    at others, which would bias the comparison in either direction.
    """
    rng = random.Random(seed)
    coords = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(n_customers + 1)]
    demands = [0] + [rng.randint(5, 20) for _ in range(n_customers)]
    total_demand = sum(demands)
    capacity = max(demands) if not demands[1:] else max(
        max(demands), math.ceil(slack_factor * total_demand / n_vehicles)
    )
    dist = [[math.dist(coords[i], coords[j]) for j in range(n_customers + 1)]
            for i in range(n_customers + 1)]
    return {
        "n_customers": n_customers, "n_vehicles": n_vehicles, "capacity": capacity,
        "coords": coords, "demands": demands, "dist": dist, "total_demand": total_demand,
    }


# ══════════════════════════════════════════════════════════════════════════════
# OR-TOOLS REFERENCE (joint clustering + routing, industrial-grade)
# ══════════════════════════════════════════════════════════════════════════════

def solve_ortools_reference(instance: Dict[str, Any], time_limit_s: int = 20) -> Dict[str, Any]:
    n_customers = instance["n_customers"]
    n_vehicles = instance["n_vehicles"]
    capacity = instance["capacity"]
    dist = instance["dist"]
    demands = instance["demands"]
    n_nodes = n_customers + 1

    manager = pywrapcp.RoutingIndexManager(n_nodes, n_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index, to_index):
        return int(round(dist[manager.IndexToNode(from_index)][manager.IndexToNode(to_index)] * 1000))

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    def demand_callback(from_index):
        return demands[manager.IndexToNode(from_index)]

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index, 0, [capacity] * n_vehicles, True, "Capacity"
    )

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_parameters.time_limit.FromSeconds(time_limit_s)

    t0 = time.perf_counter()
    solution = routing.SolveWithParameters(search_parameters)
    elapsed = time.perf_counter() - t0

    if not solution:
        return {"status": "NO_SOLUTION", "total_distance": float("inf"), "elapsed_s": elapsed}

    total_distance_scaled = 0
    routes = []
    for v in range(n_vehicles):
        index = routing.Start(v)
        route = []
        while not routing.IsEnd(index):
            route.append(manager.IndexToNode(index))
            prev_index = index
            index = solution.Value(routing.NextVar(index))
            total_distance_scaled += routing.GetArcCostForVehicle(prev_index, index, v)
        route.append(manager.IndexToNode(index))
        routes.append(route)

    return {
        "status": "OK", "total_distance": total_distance_scaled / 1000.0,
        "elapsed_s": elapsed, "routes": routes,
    }


# ══════════════════════════════════════════════════════════════════════════════
# OUR PIPELINE — Stage 1: capacity-constrained clustering (exact slack QUBO)
# ══════════════════════════════════════════════════════════════════════════════

def build_clustering_qubo(instance: Dict[str, Any]) -> Tuple[List[List[float]], int, Dict]:
    n_customers = instance["n_customers"]
    n_vehicles = instance["n_vehicles"]
    capacity = instance["capacity"]
    demands = instance["demands"]
    dist = instance["dist"]

    n_bits = max(1, math.ceil(math.log2(capacity + 1)))  # slack bits per vehicle
    n_assign = n_customers * n_vehicles
    n_slack = n_vehicles * n_bits
    n = n_assign + n_slack

    def x_idx(c, v):
        return c * n_vehicles + v

    def s_idx(v, k):
        return n_assign + v * n_bits + k

    Q = [[0.0] * n for _ in range(n)]

    max_dist = max(max(row) for row in dist)
    P_assign = 50.0 * max_dist  # dominates proximity cost
    P_cap = 50.0 * max_dist     # dominates proximity cost

    # Assignment: sum_v x[c,v] = 1  -> P*(sum-1)^2
    for c in range(n_customers):
        for v in range(n_vehicles):
            i = x_idx(c, v)
            Q[i][i] += P_assign * (1 - 2 * 1)
        for v1 in range(n_vehicles):
            for v2 in range(v1 + 1, n_vehicles):
                i, j = x_idx(c, v1), x_idx(c, v2)
                Q[i][j] += P_assign
                Q[j][i] += P_assign

    # Proximity objective: encourage nearby customers on the same vehicle
    # (a cheap proxy for eventual route length, refined for real in Stage 2)
    for v in range(n_vehicles):
        for c1 in range(n_customers):
            for c2 in range(c1 + 1, n_customers):
                i, j = x_idx(c1, v), x_idx(c2, v)
                w = dist[c1 + 1][c2 + 1] * 0.5
                Q[i][j] += w
                Q[j][i] += w

    # Capacity: sum_c demand[c]*x[c,v] + slack_v = capacity  (EXACT inequality)
    for v in range(n_vehicles):
        terms = [(x_idx(c, v), demands[c + 1]) for c in range(n_customers)]
        terms += [(s_idx(v, k), 2 ** k) for k in range(n_bits)]

        # P_cap * (sum(coeff*x) - capacity)^2
        for idx, coeff in terms:
            Q[idx][idx] += P_cap * (coeff * coeff - 2 * capacity * coeff)
        for a in range(len(terms)):
            ia, ca = terms[a]
            for b in range(a + 1, len(terms)):
                ib, cb = terms[b]
                Q[ia][ib] += P_cap * 2 * ca * cb
                Q[ib][ia] += P_cap * 2 * ca * cb

    meta = {"n_bits": n_bits, "n_assign": n_assign, "n_slack": n_slack,
            "x_idx": x_idx, "s_idx": s_idx}
    return Q, n, meta


def decode_clustering(solution: List[int], instance: Dict[str, Any], meta: Dict) -> List[List[int]]:
    """Returns clusters[v] = list of customer indices (1-based, depot excluded)."""
    n_customers = instance["n_customers"]
    n_vehicles = instance["n_vehicles"]
    x_idx = meta["x_idx"]
    clusters: List[List[int]] = [[] for _ in range(n_vehicles)]
    for c in range(n_customers):
        assigned = [v for v in range(n_vehicles) if solution[x_idx(c, v)] > 0.5]
        v = assigned[0] if assigned else min(
            range(n_vehicles),
            key=lambda vv: sum(instance["demands"][cc + 1] for cc in clusters[vv])
        )
        clusters[v].append(c + 1)  # 1-based (customer node index, depot=0)
    return clusters


# ══════════════════════════════════════════════════════════════════════════════
# OUR PIPELINE — Stage 2: per-vehicle TSP (real route + real distance)
# ══════════════════════════════════════════════════════════════════════════════

def solve_vehicle_route(instance: Dict[str, Any], customers: List[int]) -> Tuple[List[int], float]:
    """customers: list of 1-based node indices assigned to this vehicle.
    Returns (route including depot at both ends, total real distance)."""
    if not customers:
        return [0, 0], 0.0

    nodes = [0] + customers  # local index 0 = depot
    n_local = len(nodes)
    sub_dist = [[instance["dist"][nodes[i]][nodes[j]] for j in range(n_local)]
                for i in range(n_local)]

    if n_local <= 2:
        route_local = list(range(n_local))
    else:
        problem = build_tsp_qubo(sub_dist)
        solver = QUBOSolver(max_passes=100, seed=42)
        result = solver.solve(problem)
        route_local = decode_tsp_solution(result.solution, n_local)

    # Real total distance: depot -> ... -> depot
    real_nodes = [nodes[i] for i in route_local]
    if real_nodes[0] != 0:
        depot_pos = real_nodes.index(0)
        real_nodes = real_nodes[depot_pos:] + real_nodes[:depot_pos]
    real_nodes.append(0)

    total = sum(instance["dist"][real_nodes[i]][real_nodes[i + 1]]
                for i in range(len(real_nodes) - 1))
    return real_nodes, total


def _violation(instance: Dict[str, Any], clusters: List[List[int]]) -> float:
    cap = instance["capacity"]
    loads = [sum(instance["demands"][c] for c in cl) for cl in clusters]
    return sum(max(0, load - cap) for load in loads)


def _repair_capacity(instance: Dict[str, Any], clusters: List[List[int]]) -> List[List[int]]:
    """Greedy repair: move the smallest-demand customer out of the most
    overloaded vehicle into the least-loaded one, until feasible or stuck."""
    clusters = [list(cl) for cl in clusters]
    cap = instance["capacity"]
    demands = instance["demands"]

    for _ in range(sum(len(cl) for cl in clusters) * 2):
        loads = [sum(demands[c] for c in cl) for cl in clusters]
        over = [v for v, load in enumerate(loads) if load > cap]
        if not over:
            break
        v_from = max(over, key=lambda v: loads[v])
        if not clusters[v_from]:
            break
        v_to = min(range(len(clusters)), key=lambda v: loads[v])
        c = min(clusters[v_from], key=lambda cc: demands[cc])
        clusters[v_from].remove(c)
        clusters[v_to].append(c)
    return clusters


def _route_load(instance: Dict[str, Any], route: List[int]) -> int:
    return sum(instance["demands"][c] for c in route if c != 0)


def _route_distance(instance: Dict[str, Any], route: List[int]) -> float:
    dist = instance["dist"]
    return sum(dist[route[i]][route[i + 1]] for i in range(len(route) - 1))


def improve_routes_relocate(instance: Dict[str, Any], routes: List[List[int]],
                             max_passes: int = 25) -> Tuple[List[List[int]], float]:
    """
    Standard VRP 'relocate' local-search neighborhood: move one customer to a
    DIFFERENT vehicle's route if doing so reduces total real distance while
    respecting capacity. This is the same class of cross-route move
    OR-Tools' guided local search applies internally — our cluster-first-
    route-second decomposition never considers moving a customer between
    vehicles after the initial (independent) clustering + TSP stages, which
    is the main source of its quality gap. This pass closes part of that
    gap without changing the underlying two-stage architecture.
    """
    dist = instance["dist"]
    cap = instance["capacity"]
    routes = [r[:] for r in routes]

    for _ in range(max_passes):
        improved_this_pass = False
        for v_from in range(len(routes)):
            route = routes[v_from]
            if len(route) <= 2:
                continue
            pos = 1
            while pos < len(route) - 1:
                c = route[pos]
                prev, nxt = route[pos - 1], route[pos + 1]
                removal_gain = dist[prev][c] + dist[c][nxt] - dist[prev][nxt]

                best_delta, best_v_to, best_ins = -1e-9, None, None
                for v_to in range(len(routes)):
                    if v_to == v_from:
                        continue
                    if _route_load(instance, routes[v_to]) + instance["demands"][c] > cap:
                        continue
                    r_to = routes[v_to]
                    for ins in range(1, len(r_to)):
                        a, b = r_to[ins - 1], r_to[ins]
                        insertion_cost = dist[a][c] + dist[c][b] - dist[a][b]
                        delta = insertion_cost - removal_gain
                        if delta < best_delta:
                            best_delta, best_v_to, best_ins = delta, v_to, ins

                if best_v_to is not None:
                    route.pop(pos)
                    routes[best_v_to].insert(best_ins, c)
                    improved_this_pass = True
                    # route shrank in place; re-check the same position index
                else:
                    pos += 1
        if not improved_this_pass:
            break

    total = sum(_route_distance(instance, r) for r in routes)
    return routes, total


def solve_our_pipeline(instance: Dict[str, Any]) -> Dict[str, Any]:
    t0 = time.perf_counter()
    Q, n, meta = build_clustering_qubo(instance)
    edges = edges_from_qubo(Q, n)

    best_clusters, best_violation = None, float("inf")
    best_solver_name = None
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_with_hard_timeout(solver_fn, (Q, n, edges), timeout_s=30.0)
        if status != "OK":
            continue
        clusters = decode_clustering(result["solution"], instance, meta)
        v = _violation(instance, clusters)
        if v < best_violation:
            best_clusters, best_violation, best_solver_name = clusters, v, name

    if best_clusters is None:
        return {"status": "CLUSTERING_FAILED", "total_distance": float("inf")}

    repaired = False
    if best_violation > 0:
        best_clusters = _repair_capacity(instance, best_clusters)
        repaired = True

    routes = []
    for cl in best_clusters:
        route, _ = solve_vehicle_route(instance, cl)
        routes.append(route)
    pre_relocate_distance = sum(_route_distance(instance, r) for r in routes)

    routes, total_distance = improve_routes_relocate(instance, routes)

    elapsed = time.perf_counter() - t0
    loads = [_route_load(instance, r) for r in routes]
    return {
        "status": "OK", "total_distance": total_distance, "elapsed_s": elapsed,
        "pre_relocate_distance": pre_relocate_distance,
        "routes": routes, "clustering_solver": best_solver_name,
        "feasible": all(load <= instance["capacity"] for load in loads),
        "loads": loads, "capacity_repair_applied": repaired,
    }


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def run_scale(n_customers: int, n_vehicles: int, seed: int = 2026) -> Dict[str, Any]:
    instance = generate_cvrp_instance(n_customers, n_vehicles, seed=seed)
    capacity = instance["capacity"]
    print(f"\n{'='*90}\n  CVRP n_customers={n_customers} n_vehicles={n_vehicles} "
          f"capacity={capacity} (total_demand={instance['total_demand']})\n{'='*90}")

    ort = solve_ortools_reference(instance)
    print(f"  OR-Tools (industrial reference): distance={ort['total_distance']:.2f} "
          f"| {ort['elapsed_s']:.2f}s | status={ort['status']}")

    ours = solve_our_pipeline(instance)
    if ours["status"] == "OK":
        gap_pct = (ours["total_distance"] - ort["total_distance"]) / ort["total_distance"] * 100
        print(f"  A.B.S.O.L.U.T.E. (cluster+TSP+relocate): distance={ours['total_distance']:.2f} "
              f"(pre-relocate: {ours['pre_relocate_distance']:.2f}) "
              f"| gap={gap_pct:+.2f}% | feasible={ours['feasible']} "
              f"(repair={ours['capacity_repair_applied']}) | {ours['elapsed_s']:.2f}s "
              f"| clustering_solver={ours['clustering_solver']}")
    else:
        gap_pct = None
        print(f"  A.B.S.O.L.U.T.E.: FAILED ({ours['status']})")

    return {
        "n_customers": n_customers, "n_vehicles": n_vehicles, "capacity": capacity,
        "ortools": ort, "ours": ours, "gap_pct": gap_pct,
    }


def main() -> int:
    results = []
    for n_customers, n_vehicles in [
        (15, 3), (20, 4), (30, 5),
    ]:
        results.append(run_scale(n_customers, n_vehicles))

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"logistics_cvrp_research_{ts}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
