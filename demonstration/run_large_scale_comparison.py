"""
LARGE-SCALE COMPARISON: 10 random instances, 50 seeds each
Methods: QUBO-only, Hybrid, Classical, Random+opt
"""
import sys, random, math
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')
from core.coupled_fixpoint import (
    hybrid_cvrp_solve, classical_cvrp_solve,
    manifold_iteration, generate_random_feasible_start,
    _decode_assignments, _compute_total_distance_from_assignments,
    two_opt_cvrp, or_opt_cvrp_inter_route
)
from demonstration.cvrp_qubo_solver import build_cvrp_qubo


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
        route = []; rem = cap
        while unvisited:
            cands = [c for c in unvisited if demands[c-1] <= rem + 1e-9]
            if not cands: break
            c = rng.choice(cands)
            route.append(c); unvisited.remove(c); rem -= demands[c-1]
        if route: routes.append(route)
    d, r = two_opt_cvrp(dist, routes)
    d, r = or_opt_cvrp_inter_route(dist, demands, r, cap)
    d, r = two_opt_cvrp(dist, r)
    return d


def qubo_only(demands, dist, cap, n, seed):
    MT = max(2, min(n, 4))
    R = max(2, min(n, 4))
    Q, n_vars, meta = build_cvrp_qubo(dist, demands, cap)
    x0 = generate_random_feasible_start(n, MT, R, demands, cap, seed=seed)
    conv = manifold_iteration(x0, Q, n, MT, R, demands, cap, dist=dist)
    assignments = _decode_assignments(conv.x_final, n, MT, R)
    if len(assignments) < n:
        return float('inf')
    return _compute_total_distance_from_assignments(assignments, dist, n)


def run_instance(inst_id, n, n_seeds=50):
    dist, demands, cap = make_instance(n, seed=1000 + inst_id)
    
    # Classical (deterministic)
    cl = classical_cvrp_solve(n, demands, dist, cap)
    classical_dist = cl['total_distance']
    
    # Aggregate over seeds
    qubo_dists = []
    random_dists = []
    hybrid_dists = []
    
    MT = max(2, min(n, 4))
    R = max(2, min(n, 4))
    
    for seed in range(n_seeds):
        # QUBO-only
        qd = qubo_only(demands, dist, cap, n, seed)
        qubo_dists.append(qd)
        
        # Random+opt
        rd = random_opt(demands, dist, cap, n, seed)
        random_dists.append(rd)
    
    # Hybrid (uses multi-start internally)
    hy = hybrid_cvrp_solve(n, MT, R, demands, cap, dist, n_starts=min(n_seeds, 10))
    hybrid_dist = hy['hybrid']['distance']
    
    qubo_best = min(qubo_dists)
    qubo_avg = sum(qubo_dists) / len(qubo_dists)
    qubo_feasible = sum(1 for d in qubo_dists if d < float('inf'))
    random_best = min(random_dists)
    random_avg = sum(random_dists) / len(random_dists)
    
    return {
        'n': n, 'classical': classical_dist,
        'qubo_best': qubo_best, 'qubo_avg': qubo_avg, 'qubo_feasible': qubo_feasible,
        'random_best': random_best, 'random_avg': random_avg,
        'hybrid': hybrid_dist, 'n_seeds': n_seeds
    }


def main():
    print("=" * 90)
    print("LARGE-SCALE COMPARISON: 10 instances x 50 seeds")
    print("=" * 90)
    print()
    header = (f"{'Inst':>4} | {'N':>3} | {'Classical':>10} | {'QUBO-best':>10} | "
              f"{'QUBO-feas':>9} | {'Random-bst':>10} | {'Hybrid':>10} | {'Winner':>8}")
    print(header)
    print("-" * 90)
    
    qubo_wins = 0; hybrid_wins = 0; classical_wins = 0; random_wins = 0
    
    for inst_id in range(10):
        n = [5, 5, 8, 8, 10, 10, 5, 8, 10, 5][inst_id]
        r = run_instance(inst_id, n)
        
        best = min(r['classical'], r['qubo_best'], r['random_best'], r['hybrid'])
        if r['classical'] == best: classical_wins += 1; w = "Class"
        elif r['qubo_best'] == best: qubo_wins += 1; w = "QUBO"
        elif r['random_best'] == best: random_wins += 1; w = "Random"
        else: hybrid_wins += 1; w = "Hybrid"
        
        print(f"{inst_id:>4} | {r['n']:>3} | {r['classical']:>10.1f} | "
              f"{r['qubo_best']:>10.1f} | {r['qubo_feasible']:>5}/{r['n_seeds']:<3} | "
              f"{r['random_best']:>10.1f} | {r['hybrid']:>10.1f} | {w:>8}")
    
    print()
    print("=" * 90)
    print("WIN COUNTS (best over 50 seeds per instance):")
    print(f"  Classical: {classical_wins}/10")
    print(f"  QUBO-only: {qubo_wins}/10")
    print(f"  Random+opt:{random_wins}/10")
    print(f"  Hybrid:    {hybrid_wins}/10")
    print()
    print("KEY FINDING: If Random+opt beats QUBO, then QUBO adds NO value")


if __name__ == "__main__":
    main()
