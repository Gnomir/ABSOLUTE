"""
Diagnose QUBO encoding: compare classical solution energy vs QUBO solution.
"""
from demonstration.cvrp_qubo_solver import build_cvrp_qubo
from core.coupled_fixpoint import (
    generate_random_feasible_start,
    manifold_iteration,
    classical_cvrp_solve,
    compute_qubo_energy,
    _decode_assignments,
    _compute_total_distance_from_assignments,
)
import sys
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')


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

Q, n_vars, meta = build_cvrp_qubo(DIST, DEMANDS, CAPACITY)

# Classical solution
classical = classical_cvrp_solve(N, DEMANDS, DIST, CAPACITY)
print("Classical routes:", classical['routes'])
print("Classical distance:", classical['total_distance'])

# Decode classical routes into QUBO assignment format
# routes = [[4], [1, 2], [5, 3]] → customer 4 in route 0 pos 0, etc.
assignments_classical = {}
for route_idx, route in enumerate(classical['routes']):
    for pos_idx, cust in enumerate(route):
        # 0-based customer
        assignments_classical[cust - 1] = (pos_idx, route_idx)

print("Classical assignments:", assignments_classical)

# Manually encode classical solution
n_vars = N * MAX_T * R
x_classical = [0] * n_vars
for cust, (pos, route) in assignments_classical.items():
    var_idx = cust * MAX_T * R + pos * R + route
    x_classical[var_idx] = 1

e_classical = compute_qubo_energy(x_classical, Q)
print("QUBO energy of classical solution:", e_classical)

# QUBO solution
x0 = generate_random_feasible_start(N, MAX_T, R, DEMANDS, CAPACITY, seed=42)
conv = manifold_iteration(x0, Q, N, MAX_T, R, DEMANDS, CAPACITY, dist=DIST)
a_qubo = _decode_assignments(conv.x_final, N, MAX_T, R)
d_qubo = _compute_total_distance_from_assignments(a_qubo, DIST, N)
print()
print("QUBO assignments:", a_qubo)
print("QUBO distance:", d_qubo)
print("QUBO energy:", conv.energy_final)

# Compare routes
print()
print("=== Analysis ===")
print(f"Classical: {classical['routes']} → dist={classical['total_distance']}")
qubo_routes = {}
for cust, (pos, route) in a_qubo.items():
    if route not in qubo_routes:
        qubo_routes[route] = []
    qubo_routes[route].append((pos, cust + 1))
qubo_routes_sorted = {r: [c for _, c in sorted(
    stops)] for r, stops in sorted(qubo_routes.items())}
print(f"QUBO:      {list(qubo_routes_sorted.values())} → dist={d_qubo}")
print()
print(
    f"Gap: {d_qubo - classical['total_distance']:.1f} ({(d_qubo/classical['total_distance']-1)*100:.1f}%)")
