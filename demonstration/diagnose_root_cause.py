"""
ROOT CAUSE DIAGNOSIS: Why does QUBO-only lose to Random+opt?
Hypothesis: QUBO energy landscape doesn't guide search toward better distances
"""
import sys, random
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')
from core.coupled_fixpoint import (
    manifold_iteration, generate_random_feasible_start,
    compute_qubo_energy, _decode_assignments,
    _compute_total_distance_from_assignments,
    two_opt_cvrp, or_opt_cvrp_inter_route
)
from demonstration.cvrp_qubo_solver import build_cvrp_qubo

# Use CVRP-5 instance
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

Q, n_vars, meta = build_cvrp_qubo(DIST, DEMANDS, CAP)

print("=" * 80)
print("ROOT CAUSE DIAGNOSIS")
print("=" * 80)
print()
print(f"Penalty A = {meta['penalty_A']:.0f}")
print(f"Penalty B = {meta['penalty_B']:.0f}")
print(f"Penalty C = {meta['penalty_C']:.0f}")
print(f"Max distance = {max(max(row) for row in DIST):.1f}")
print(f"Ratio penalty/distance = {meta['penalty_A'] / max(max(row) for row in DIST):.0f}x")
print()

# Collect 200 feasible solutions from different seeds
# For each: record QUBO energy AND actual distance
print("Collecting feasible solutions from 200 seeds...")
data = []
for seed in range(200):
    x0 = generate_random_feasible_start(N, MT, R, DEMANDS, CAP, seed=seed)
    conv = manifold_iteration(x0, Q, N, MT, R, DEMANDS, CAP, dist=DIST)
    
    assignments = _decode_assignments(conv.x_final, N, MT, R)
    if len(assignments) < N:
        continue
    
    dist_val = _compute_total_distance_from_assignments(assignments, DIST, N)
    energy = compute_qubo_energy(conv.x_final, Q)
    data.append((energy, dist_val, seed))

print(f"Found {len(data)} feasible solutions out of 200 seeds")
print()

# Sort by distance
data.sort(key=lambda x: x[1])

print(f"{'Rank':>5} | {'Distance':>10} | {'QUBO Energy':>15} | {'Seed':>5}")
print("-" * 50)
for i, (e, d, s) in enumerate(data[:20]):
    print(f"{i+1:>5} | {d:>10.1f} | {e:>15.0f} | {s:>5}")
print("...")
for i, (e, d, s) in enumerate(data[-5:]):
    print(f"{len(data)-4+i:>5} | {d:>10.1f} | {e:>15.0f} | {s:>5}")

print()

# KEY TEST: Does lower QUBO energy correlate with lower distance?
# If yes: QUBO search is working. If no: QUBO landscape is misleading.
energies = [x[0] for x in data]
distances = [x[1] for x in data]

# Pearson correlation
n = len(data)
mean_e = sum(energies) / n
mean_d = sum(distances) / n
cov = sum((e - mean_e) * (d - mean_d) for e, d in zip(energies, distances))
std_e = (sum((e - mean_e)**2 for e in energies)) ** 0.5
std_d = (sum((d - mean_d)**2 for d in distances)) ** 0.5
corr = cov / (std_e * std_d) if std_e > 0 and std_d > 0 else 0

print(f"Pearson correlation(energy, distance) = {corr:.4f}")
print()

if corr > 0.5:
    print("STRONG positive correlation: lower energy → lower distance")
    print("  → QUBO landscape IS guiding correctly")
    print("  → Problem is in SEARCH DIVERSITY (not enough seeds)")
elif corr > 0.1:
    print("WEAK positive correlation")
    print("  → QUBO landscape partially guides")
    print("  → Problem is mixed: landscape + search diversity")
elif corr > -0.1:
    print("NO correlation")
    print("  → QUBO energy does NOT predict distance")
    print("  → ROOT CAUSE: QUBO landscape is FLAT for feasible solutions")
else:
    print("NEGATIVE correlation: lower energy → HIGHER distance!")
    print("  → ROOT CAUSE: QUBO landscape is MISLEADING")
    print("  → The search is attracted to WORSE solutions")

print()

# Additional: what's the energy range vs distance range?
e_range = max(energies) - min(energies)
d_range = max(distances) - min(distances)
print(f"Energy range: {e_range:.0f} (min={min(energies):.0f}, max={max(energies):.0f})")
print(f"Distance range: {d_range:.1f} (min={min(distances):.1f}, max={max(distances):.1f})")
print()

# Check: for the BEST distance solutions, what's their QUBO rank?
best_5_dist = sorted(data, key=lambda x: x[1])[:5]
best_5_energy_ranks = sorted(range(n), key=lambda i: energies[i])
for e, d, s in best_5_dist:
    rank = best_5_energy_ranks.index(data.index((e, d, s))) + 1 if (e,d,s) in data else -1
    print(f"  Distance={d:.1f} (seed={s}): energy rank = {rank}/{n}")
