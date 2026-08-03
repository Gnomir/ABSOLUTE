"""
SCALING EXPERIMENT: More data points for O(N^alpha) estimation
Test N = 3, 5, 8, 10, 12, 15, 20, 25, 30
"""
import sys, time
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')
from core.coupled_fixpoint import (
    manifold_iteration, generate_random_feasible_start,
    compute_qubo_energy
)
from demonstration.cvrp_qubo_solver import build_cvrp_qubo
import random

def make_instance(n):
    rng = random.Random(42 + n)
    dist = [[0.0]*(n+1) for _ in range(n+1)]
    for i in range(n+1):
        for j in range(i+1, n+1):
            d = rng.uniform(10.0, 100.0)
            dist[i][j] = d
            dist[j][i] = d
    demands = [rng.uniform(5.0, 30.0) for _ in range(n)]
    cap = sum(demands) / 2.5
    return dist, demands, cap

def run_scaling(n):
    dist, demands, cap = make_instance(n)
    MT = max(2, min(n, 4))
    R = max(2, min(n, 4))
    
    Q, n_vars, meta = build_cvrp_qubo(dist, demands, cap)
    x0 = generate_random_feasible_start(n, MT, R, demands, cap, seed=42)
    
    t0 = time.perf_counter()
    conv = manifold_iteration(x0, Q, n, MT, R, demands, cap, dist=dist, max_iterations=20)
    elapsed = (time.perf_counter() - t0) * 1000
    
    report = analyze_feasibility(conv.x_final, n, MT, R, demands, cap)
    return elapsed, n_vars, report.is_feasible, conv.n_iterations

def analyze_feasibility(x, n, mt, r, demands, cap):
    from core.feasibility_projection import analyze_cvrp_feasibility
    return analyze_cvrp_feasibility(x, n, mt, r, demands, cap)

print("=" * 70)
print("SCALING EXPERIMENT: Extended to N=30")
print("=" * 70)
print()
print(f"{'N':>4} | {'Vars':>6} | {'Time(ms)':>10} | {'Feasible':>8} | {'Iters':>6}")
print("-" * 50)

results = []
for n in [3, 5, 8, 10, 12, 15, 20, 25, 30]:
    try:
        t, v, feas, iters = run_scaling(n)
        results.append((n, v, t, feas, iters))
        print(f"{n:>4} | {v:>6} | {t:>10.1f} | {'YES' if feas else 'NO':>8} | {iters:>6}")
    except Exception as e:
        print(f"{n:>4} | ERROR: {e}")

# Estimate scaling exponent
if len(results) >= 3:
    import math
    log_n = [math.log(r[0]) for r in results]
    log_t = [math.log(r[2]) for r in results if r[2] > 0.01]
    log_n = [math.log(r[0]) for r in results if r[2] > 0.01]
    
    if len(log_n) >= 2:
        n_pts = len(log_n)
        sum_x = sum(log_n)
        sum_y = sum(log_t)
        sum_xy = sum(x*y for x,y in zip(log_n, log_t))
        sum_x2 = sum(x*x for x in log_n)
        
        denom = n_pts * sum_x2 - sum_x**2
        if abs(denom) > 1e-10:
            alpha = (n_pts * sum_xy - sum_x * sum_y) / denom
            print()
            print(f"Scaling exponent: T ~ O(N^{alpha:.2f})")
            print(f"  (based on {n_pts} data points)")
