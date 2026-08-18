"""
CRITICAL ABLATION: Does QUBO add value beyond random restarts?
Compare: Random+2opt vs QUBO+2opt vs Classical on CVRP-5 (20 seeds)
"""
import sys, random, time
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')
from core.coupled_fixpoint import (
    hybrid_cvrp_solve, generate_random_feasible_start, manifold_iteration,
    _decode_assignments, _compute_total_distance_from_assignments,
    two_opt_cvrp, or_opt_cvrp_inter_route, classical_cvrp_solve,
    compute_qubo_energy
)
from demonstration.cvrp_qubo_solver import build_cvrp_qubo

DIST = [
    [0.0,30.0,50.0,45.0,20.0,40.0],
    [30.0,0.0,25.0,35.0,40.0,30.0],
    [50.0,25.0,0.0,15.0,45.0,20.0],
    [45.0,35.0,15.0,0.0,50.0,25.0],
    [20.0,40.0,45.0,50.0,0.0,35.0],
    [40.0,30.0,20.0,25.0,35.0,0.0],
]
DEMANDS = [15.0, 20.0, 10.0, 25.0, 12.0]
CAP = 40.0; N = 5; MT = 4; R = 4


def random_routes_and_improve(demands, dist, cap, n, seed):
    """Generate random feasible routes, then apply 2-opt + Or-opt."""
    rng = random.Random(seed)
    unvisited = list(range(1, n + 1))
    routes = []
    while unvisited:
        route = []
        rem = cap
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
    d1, r1 = two_opt_cvrp(dist, routes)
    d2, r2 = or_opt_cvrp_inter_route(dist, demands, r1, cap)
    d3, r3 = two_opt_cvrp(dist, r2)
    return d3


def qubo_routes_and_improve(demands, dist, cap, n, seed):
    """Generate routes from QUBO fixpoint, then apply 2-opt + Or-opt."""
    Q, n_vars, meta = build_cvrp_qubo(dist, demands, cap)
    x0 = generate_random_feasible_start(n, MT, R, demands, cap, seed=seed)
    conv = manifold_iteration(x0, Q, n, MT, R, demands, cap, dist=dist)
    assignments = _decode_assignments(conv.x_final, n, MT, R)
    if len(assignments) < n:
        return float('inf')
    route_map = {}
    for cust, (pos, route) in assignments.items():
        if route not in route_map:
            route_map[route] = []
        route_map[route].append((pos, cust + 1))
    routes = [[c for _, c in sorted(stops)] for _, stops in sorted(route_map.items())]
    d1, r1 = two_opt_cvrp(dist, routes)
    d2, r2 = or_opt_cvrp_inter_route(dist, demands, r1, cap)
    d3, r3 = two_opt_cvrp(dist, r2)
    return d3


def main():
    print("=" * 70)
    print("CRITICAL ABLATION EXPERIMENT")
    print("Question: Does QUBO add value beyond random restarts?")
    print("Method: Same 2-opt+Or-opt pipeline, different starting points")
    print("=" * 70)
    print()

    cl = classical_cvrp_solve(N, DEMANDS, DIST, CAP)
    classical_dist = cl['total_distance']

    print(f"Classical (NN+2opt+Or): {classical_dist}")
    print()
    print(f"{'Seed':<6} | {'Random+opt':>12} | {'QUBO+opt':>12} | {'Classical':>10} | {'Best':>8}")
    print("-" * 65)

    random_wins = 0
    qubo_wins = 0
    classical_wins = 0
    ties = 0

    for seed in range(20):
        rd = random_routes_and_improve(DEMANDS, DIST, CAP, N, seed)
        qd = qubo_routes_and_improve(DEMANDS, DIST, CAP, N, seed)
        cd = classical_dist

        best = min(rd, qd, cd)
        if rd == best and qd == best:
            ties += 1
        elif rd == best:
            random_wins += 1
        elif qd == best:
            qubo_wins += 1
        else:
            classical_wins += 1

        winner = "R" if rd == best else ("Q" if qd == best else "C")
        print(f"{seed:<6} | {rd:>12.1f} | {qd:>12.1f} | {cd:>10.1f} | {winner:>8}")

    print()
    print("=" * 70)
    print("RESULTS:")
    print(f"  Random+opt wins:  {random_wins}/20")
    print(f"  QUBO+opt wins:    {qubo_wins}/20")
    print(f"  Classical wins:   {classical_wins}/20")
    print(f"  Ties:             {ties}/20")
    print()

    # Key question: is QUBO starting point better than random?
    qubo_better = sum(1 for s in range(20)
                      if qubo_routes_and_improve(DEMANDS, DIST, CAP, N, s) <
                      random_routes_and_improve(DEMANDS, DIST, CAP, N, s))
    print(f"  QUBO start beats random start (same seed): {qubo_better}/20")
    print()

    if qubo_better > 12:
        print("CONCLUSION: QUBO provides MEANINGFULLY DIVERSE starting points")
        print("  (better than random for same seed)")
    elif qubo_better > 8:
        print("CONCLUSION: QUBO and random are COMPARABLE as starting points")
        print("  (QUBO adds diversity value, but not consistently better)")
    else:
        print("CONCLUSION: RANDOM starting points are EQUALLY GOOD or BETTER")
        print("  (QUBO does NOT add value beyond providing feasible starts)")


if __name__ == "__main__":
    main()
