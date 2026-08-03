"""Quick benchmark: ALO vs Standard QUBO Solver."""
import random, time
from core.qubo_solver import QUBOSolver, QUBOProblem

print("=" * 70)
print("BENCHMARK: ALO vs Standard QUBO Solver on Random Instances")
print("=" * 70)
header = f"{'n':>6} | {'Standard E':>12} | {'ALO E':>12} | {'Improve%':>9} | {'Std ms':>8} | {'ALO ms':>8}"
print(header)
print("-" * 70)

for n in [20, 50, 100]:
    random.seed(42)
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        Q[i][i] = random.uniform(-2, 2)
        for j in range(i+1, n):
            v = random.uniform(-1, 1)
            Q[i][j] = v
            Q[j][i] = v

    problem = QUBOProblem(Q=Q, n=n, problem_type="custom")

    # Standard solver
    solver_std = QUBOSolver(use_alo=False)
    t0 = time.perf_counter()
    r_std = solver_std.solve(problem)
    std_ms = (time.perf_counter() - t0) * 1000

    # ALO solver
    solver_alo = QUBOSolver(use_alo=True)
    t0 = time.perf_counter()
    r_alo = solver_alo.solve(problem)
    alo_ms = (time.perf_counter() - t0) * 1000

    imp = (r_std.energy - r_alo.energy) / abs(r_std.energy) * 100 if abs(r_std.energy) > 1e-12 else 0.0
    print(f"{n:>6} | {r_std.energy:>12.4f} | {r_alo.energy:>12.4f} | {imp:>8.2f}% | {std_ms:>7.1f} | {alo_ms:>7.1f}")

print("-" * 70)
print("Positive improvement = ALO finds lower energy (better).")
print("=" * 70)
