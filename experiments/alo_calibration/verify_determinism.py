"""
Determinism Verification: Run each solver TWICE on identical input (seed=42),
compare energy and solution bitwise. Proves 100% reproducibility.
"""
import sys
import random
import json
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Session 221: NPHardSolver and POT Engine retired from this roster
# (0/49 category wins each, 2026-07-29 sweep) — see
# experiments/alo_calibration/run_all_solvers.py module docstring for the
# full evidence trail. Source files untouched — both remain load-bearing
# elsewhere (aqoe-cli, POT axiomatic theory docs).
from core.omega_solver import OmegaSolver, OmegaConfig
from core.omega_solver_enhanced import OmegaSolverEnhanced
from core.alo_enhanced import EnhancedAmplitudeLandscape, EnhancedLandscapeConfig
from core.np_hard_complete import CompleteNPHardSolver
from core.exact_solver import ExactNPHardSolver
from core.qubo_solver import QUBOSolver, QUBOProblem
from core.omega_ultimate import OmegaUltimate

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


def generate_qubo(n: int, seed: int):
    random.seed(seed)
    Q = [[random.uniform(-1, 1) for _ in range(n)] for _ in range(n)]
    Q = [[0.5 * (Q[i][j] + Q[j][i]) for j in range(n)] for i in range(n)]
    return Q


def run_solver(name, Q, n, edges=None):
    """Run a solver and return (energy, solution)."""
    if name == "OmegaSolver":
        solver = OmegaSolver()
        config = OmegaConfig(greedy_restarts=5, refinement_passes=50, manifold_passes=20)
        r = solver.solve_qubo(Q, n, config)
        return r.energy, list(r.solution)
    elif name == "OmegaSolverEnhanced":
        solver = OmegaSolverEnhanced()
        r = solver.solve_qubo(Q, n)
        return r.energy, list(r.solution)
    elif name == "CompleteNPHardSolver":
        r = CompleteNPHardSolver().solve_qubo(Q, n)
        return r.energy, list(r.solution)
    elif name == "ExactNPHardSolver":
        r = ExactNPHardSolver().solve_exact(Q, n, max_time_ms=5000)
        return r.energy, list(r.solution)
    elif name == "QUBOSolver":
        solver = QUBOSolver(max_passes=50, seed=42)
        r = solver.solve(QUBOProblem(Q=Q, n=n, problem_type="custom"))
        return r.energy, list(r.solution)
    elif name == "EnhancedALO":
        config = EnhancedLandscapeConfig(n_starts=3, parallel=True, coarse_iterations=100)
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        r = landscape.solve()
        return r.energy, list(r.solution)
    elif name == "OmegaUltimate":
        r = OmegaUltimate().solve(Q, n)
        return r.energy, list(r.solution)
    return None, None


def main():
    print("=" * 90)
    print("  DETERMINISM VERIFICATION: Two identical runs (seed=42, n=20)")
    print("=" * 90)

    n = 20
    seed = 42
    Q = generate_qubo(n, seed)

    # Generate edges for POT
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            if Q[i][j] != 0:
                edges.append((i, j, abs(Q[i][j])))

    solvers = [
        "OmegaSolver", "OmegaSolverEnhanced",
        "CompleteNPHardSolver", "ExactNPHardSolver", "QUBOSolver",
        "EnhancedALO", "OmegaUltimate"
    ]

    results = {}
    all_deterministic = True

    for name in solvers:
        e1, s1 = run_solver(name, Q, n, edges)
        e2, s2 = run_solver(name, Q, n, edges)

        energy_match = (e1 == e2)
        solution_match = (s1 == s2)
        deterministic = energy_match and solution_match

        if not deterministic:
            all_deterministic = False

        results[name] = {
            "run1_energy": e1,
            "run2_energy": e2,
            "energy_match": energy_match,
            "solution_match": solution_match,
            "deterministic": deterministic,
            "run1_solution": s1,
            "run2_solution": s2,
        }

        status = "PASS" if deterministic else "FAIL"
        print(f"  [{status}] {name:25s} E1={e1:.10f}  E2={e2:.10f}  "
              f"E_match={energy_match}  Sol_match={solution_match}")

    print()
    print("=" * 90)
    verdict = "ALL 7 SOLVERS ARE 100% DETERMINISTIC" if all_deterministic else "SOME SOLVERS ARE NON-DETERMINISTIC"
    print(f"  VERDICT: {verdict}")
    print("=" * 90)

    # Save results
    output = {
        "timestamp": datetime.now().isoformat(),
        "test": "determinism_verification",
        "n": n,
        "seed": seed,
        "all_deterministic": all_deterministic,
        "solvers": {k: {kk: vv for kk, vv in v.items()
                        if kk not in ("run1_solution", "run2_solution")}
                    for k, v in results.items()}
    }
    fname = RESULTS_DIR / f"determinism_verification_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(fname, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\n  Results saved: {fname}")


if __name__ == "__main__":
    main()
