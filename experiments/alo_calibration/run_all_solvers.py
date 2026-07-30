"""
All Solvers Benchmark — Fair 7-Solver QUBO Competition
═══════════════════════════════════════════════════════════════════════════════

Compares the 7 QUBO-capable solvers in the A.B.S.O.L.U.T.E. arsenal that have
a genuine, independent chance of winning a head-to-head energy comparison.
Every solver receives the IDENTICAL Q matrix (equal conditions), and every
reported energy is independently re-verified as E = xᵀQx (fairness invariant).

CATEGORY 1: General NP-Hard Solvers
  1. OmegaSolver          (6-phase, manifold-guided)
  2. OmegaSolverEnhanced  (7-phase hybrid)
  3. CompleteNPHardSolver (40+ problem classes, OmegaUltimate delegate)
  4. ExactNPHardSolver    (Branch & Bound, optimality proof)

CATEGORY 2: Specialized QUBO Solvers
  5. QUBOSolver           (amplitude-guided 1-opt/2-opt)
  6. EnhancedALO v2.1     (parallel multi-start)

CATEGORY 3: Ensemble
  7. OmegaUltimate        (ensemble of solvers)

RETIRED FROM THIS ARENA (session 221 audit — see
experiments/alo_calibration/penalty_stress_arena.py and
CLAUDE.md session 221 for the full evidence trail). Their SOURCE FILES are
NOT deleted — both remain load-bearing in production and are kept exactly
as-is; only their entry in this head-to-head energy competition is retired:
  - NPHardSolver: core/np_hard_solver.py is a thin unified-interface facade
    that internally delegates to EnhancedAmplitudeLandscape (the same
    engine EnhancedALO wraps directly, with a lighter default config) — it
    is structurally dominated by EnhancedALO in this arena and never won a
    single category in the 49-category ultimate_solver_arena.py sweep
    (2026-07-29). It stays in core/ because aqoe-cli/aqoe_cli/main.py's
    `solve` command depends on it directly.
  - POT Engine: was never designed to compete for lowest energy in the
    first place — its own docstring targets C2 fixed-point convergence
    (Theorem T2), not global optimality, with an expected ~67% brute-force
    hit rate on random instances. Entering it into a "lowest energy wins"
    bake-off was an apples-to-oranges comparison. Empirically it also
    failed catastrophically at scale: Stress A tie-break (penalty_stress_
    arena.py) found only 2/5 true-optimum champions vs. 8/9 for every other
    solver, and it timed out at 188s/242s against a declared 60s cap on
    n=1000/n=500 sparse problems (qoblib_2026_20260727_164820.json). The
    underlying axiomatic framework (core/pot_axiomatic.py, pot_framework.py,
    pot_adaptive.py, pot_complexity.py, pot_tightness.py) is untouched —
    it is a documented theoretical contribution (Projection Optimization
    Theory, dissertation material), not a discarded solver.

NOTE: Domain-specific solvers (QAPSolver, MaxSATSolver, MaxCliqueSolver)
accept QAPInstance/MaxSATInstance/GraphInstance — not raw QUBO matrices —
and therefore compete in their own domains (see omega_np_hard_challenge_v2.py).

Fairness invariants:
  I1 (energy):        reported E == compute_energy(Q, x, n) within τ
                      (τ = 5e-7 absolute + 1e-9 relative; core solvers
                      report round(energy, 6), half-ulp = 5e-7)
  I2 (participation): all 7 wrappers run without errors
  I3 (determinism):   fixed seeds → reproducible energies
  I4 (equality):      all solvers receive the identical Q matrix

All 7 wrappers share the uniform signature (Q, n, edges) so the runner
invokes every solver identically.

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-11 (Updated: 2026-07-30 — retired NPHardSolver + POT Engine
from this arena after session 221 stress-test audit; see CLAUDE.md)
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import json
import time
import random
from pathlib import Path
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.omega_solver import OmegaSolver, OmegaConfig
from core.omega_solver_enhanced import OmegaSolverEnhanced
from core.alo_enhanced import EnhancedAmplitudeLandscape, EnhancedLandscapeConfig
from core.np_hard_complete import CompleteNPHardSolver
from core.exact_solver import ExactNPHardSolver
from core.qubo_solver import QUBOSolver, QUBOProblem
from core.omega_ultimate import OmegaUltimate
from core.pemf_framework import build_maxcut_qubo
from core.qubo_ops import compute_energy
from experiments.alo_calibration.extended_metrics import (
    ExtendedResult, ProblemMeta, measure_solver, mark_champions,
    format_extended_table, results_to_json,
)

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)

ENERGY_TOL = 1e-9        # relative component of τ for invariant I1
ENERGY_ROUND_ABS = 5e-7  # absolute component: core solvers return
                         # round(best_energy, 6) → half-ulp = 0.5 * 1e-6


def energy_matches(reported: float, e_check: float) -> bool:
    """Invariant I1: |reported − xᵀQx| ≤ 5e-7 + 1e-9·max(1, |xᵀQx|).

    The absolute term covers the documented round(energy, 6) applied by
    OmegaSolver / OmegaSolverEnhanced / EnhancedALO / OmegaUltimate /
    QUBOSolver; the relative term covers float accumulation order.
    """
    return abs(reported - e_check) <= \
        ENERGY_ROUND_ABS + ENERGY_TOL * max(1.0, abs(e_check))

QMatrix = List[List[float]]
Edge = Tuple[int, int, float]
SolverWrapper = Callable[[QMatrix, int, List[Edge]], Dict[str, Any]]


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM GENERATORS
# ══════════════════════════════════════════════════════════════════════════════

def generate_random_qubo(n: int, seed: int = 42) -> QMatrix:
    """Random symmetric QUBO: diagonal U(-2,2), off-diagonal U(-1,1)."""
    random.seed(seed)
    Q: QMatrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = random.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            val = random.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    return Q


def generate_maxcut_edges(n: int, edge_prob: float = 0.5,
                          seed: int = 42) -> List[Edge]:
    """Random G(n, p) edge list with unit weights."""
    random.seed(seed)
    edges: List[Edge] = []
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < edge_prob:
                edges.append((i, j, 1.0))
    return edges


def edges_from_qubo(Q, n: int) -> List[Edge]:
    """Derive weighted edge list from non-zero off-diagonal entries of Q.

    Supports both dense (List[List[float]]) and SparseQMatrix.
    For SparseQMatrix: O(nnz/2) — iterates adj directly.
    For dense: O(n²/2) — scans upper triangle.
    """
    if hasattr(Q, 'adj'):
        # SparseQMatrix path: iterate adjacency, take upper-triangle only
        return [(i, j, q_ij) for i in range(n)
                for j, q_ij in Q.adj[i].items() if j > i]
    return [(i, j, Q[i][j]) for i in range(n)
            for j in range(i + 1, n) if Q[i][j] != 0.0]


# ══════════════════════════════════════════════════════════════════════════════
# SOLVER WRAPPERS — uniform signature (Q, n, edges); all return
# {"solver", "energy", "amplitude", "elapsed_ms", "solution", ...}
# ══════════════════════════════════════════════════════════════════════════════

def solve_omega(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """1. OmegaSolver — 6-phase, manifold-guided."""
    solver = OmegaSolver()
    config = OmegaConfig(greedy_restarts=5, refinement_passes=50, manifold_passes=20)
    t0 = time.perf_counter()
    result = solver.solve_qubo(Q, n, config)
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "OmegaSolver", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution)}


def solve_omega_enhanced(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """2. OmegaSolverEnhanced — 7-phase hybrid."""
    solver = OmegaSolverEnhanced()
    t0 = time.perf_counter()
    result = solver.solve_qubo(Q, n)
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "OmegaSolverEnhanced", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution)}


def solve_complete_nphard(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """3. CompleteNPHardSolver — 40+ classes; public solve_qubo entry."""
    solver = CompleteNPHardSolver()
    t0 = time.perf_counter()
    result = solver.solve_qubo(Q, n)
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "CompleteNPHardSolver", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution)}


def solve_exact(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """4. ExactNPHardSolver — Branch & Bound with 5 s fairness cap."""
    solver = ExactNPHardSolver()
    t0 = time.perf_counter()
    result = solver.solve_exact(Q, n, max_time_ms=5000)
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "ExactNPHardSolver", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution), "optimal": result.is_optimal}


def solve_qubo_specialized(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """5. QUBOSolver — amplitude-guided refinement on QUBOProblem."""
    solver = QUBOSolver(max_passes=50, seed=42)
    problem = QUBOProblem(Q=Q, n=n, problem_type="custom")
    t0 = time.perf_counter()
    result = solver.solve(problem)
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "QUBOSolver", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution)}


def solve_alo(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """6. EnhancedALO v2.1 — parallel multi-start landscape."""
    config = EnhancedLandscapeConfig(n_starts=3, parallel=True, coarse_iterations=100)
    landscape = EnhancedAmplitudeLandscape(Q, n, config)
    t0 = time.perf_counter()
    result = landscape.solve()
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "EnhancedALO", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution)}


def solve_ultimate(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """7. OmegaUltimate — ensemble of solvers."""
    solver = OmegaUltimate()
    t0 = time.perf_counter()
    result = solver.solve(Q, n)
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "OmegaUltimate", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution), "best_solver": result.best_solver}


# Competition roster — 7 solvers (I2). NPHardSolver and POT Engine were
# retired from this head-to-head arena in session 221 (see module docstring
# for the full evidence trail) — their source files are untouched.
SOLVERS: List[Tuple[str, SolverWrapper]] = [
    ("OmegaSolver",          solve_omega),
    ("OmegaSolverEnhanced",  solve_omega_enhanced),
    ("CompleteNPHardSolver", solve_complete_nphard),
    ("ExactNPHardSolver",    solve_exact),
    ("QUBOSolver",           solve_qubo_specialized),
    ("EnhancedALO",          solve_alo),
    ("OmegaUltimate",        solve_ultimate),
]


# ══════════════════════════════════════════════════════════════════════════════
# BENCHMARK RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_benchmark() -> int:
    """Run the fair 9-solver competition on 4 problems; return process exit code (0 = all OK)."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # MaxCut problems use a REAL MaxCut QUBO built from the same edge list
    # (previous version reused generate_random_qubo — duplicated domain).
    def make_maxcut(n: int) -> Tuple[QMatrix, List[Edge]]:
        """Build a MaxCut QUBO and its edge list for size n."""
        edges = generate_maxcut_edges(n)
        return build_maxcut_qubo(n, edges), edges

    problems: List[Tuple[str, Callable[[], Tuple[QMatrix, Optional[List[Edge]]]]]] = [
        ("random_qubo_20", lambda: (generate_random_qubo(20), None)),
        ("random_qubo_50", lambda: (generate_random_qubo(50), None)),
        ("maxcut_20",      lambda: make_maxcut(20)),
        ("maxcut_50",      lambda: make_maxcut(50)),
    ]

    print("=" * 150)
    print("  A.B.S.O.L.U.T.E. — ALL SOLVERS BENCHMARK (FAIR 7-SOLVER COMPETITION) — EXTENDED METRICS")
    print(f"  {len(problems)} problems x {len(SOLVERS)} solvers")
    print("=" * 150)
    print()
    print("  CATEGORIES:")
    print("    1. General NP-Hard: OmegaSolver, OmegaSolverEnhanced,")
    print("                        CompleteNPHardSolver, ExactNPHardSolver")
    print("    2. Specialized QUBO: QUBOSolver, EnhancedALO")
    print("    3. Ensemble: OmegaUltimate")
    print()

    results: Dict[str, Any] = {
        "timestamp": timestamp, "n_solvers": len(SOLVERS), "problems": []}
    error_count = 0
    all_extended: Dict[str, List[ExtendedResult]] = {}

    for prob_name, gen_fn in problems:
        print(f"\n  ═══ {prob_name} ═══")

        Q, maybe_edges = gen_fn()
        n = len(Q)
        # POT projection system driven by the same Q (invariant I4)
        edges = maybe_edges if maybe_edges is not None else edges_from_qubo(Q, n)

        # Determine problem type for meta
        ptype = "MaxCut" if "maxcut" in prob_name else "Random QUBO"
        meta = ProblemMeta(
            problem_type=ptype, n_vars=n, n_constraints=0,
            known_optimum=None, description=prob_name
        )

        prob_results: Dict[str, Any] = {"name": prob_name, "n": n, "solvers": {}}
        extended_results: List[ExtendedResult] = []

        for solver_name, solver_fn in SOLVERS:
            # Extended measurement
            ext = measure_solver(
                solver_fn, Q, n, edges,
                solver_name=solver_name,
                problem_name=prob_name,
                problem_meta=meta,
            )

            if not ext.error:
                # Invariant I1: reported energy must equal x^T Q x
                e_check = compute_energy(Q, ext.solution, n)
                verified = energy_matches(ext.energy, e_check)
                ext.is_valid = verified

                prob_results["solvers"][solver_name] = {
                    "solver": solver_name,
                    "energy": ext.energy,
                    "amplitude": ext.amplitude,
                    "elapsed_ms": ext.time_ms,
                    "energy_verified": verified,
                    "solution_sum": sum(ext.solution),
                    "memory_peak_bytes": ext.memory_peak_bytes,
                    "iterations": ext.iterations,
                    "energy_consumed_joules": ext.energy_consumed_joules,
                }
            else:
                error_count += 1
                prob_results["solvers"][solver_name] = {
                    "solver": solver_name, "error": ext.error}

            extended_results.append(ext)

        # Mark champions
        mark_champions(extended_results)

        # Print extended table
        print(format_extended_table(extended_results, meta, title=prob_name))

        # Find best (lowest verified energy) for legacy output
        solvers_map: Dict[str, Dict[str, Any]] = prob_results["solvers"]
        valid = {name: data for name, data in solvers_map.items()
                 if "energy" in data and data.get("energy_verified")}
        if valid:
            best = min(valid, key=lambda name: float(valid[name]["energy"]))
            prob_results["best_solver"] = best
            print(f"    \u2192 Best: {best}")
        print()

        results["problems"].append(prob_results)
        all_extended[prob_name] = extended_results

    results["total_errors"] = error_count

    # Save results (legacy + extended)
    json_path = RESULTS_DIR / f"all_solvers_{timestamp}.json"
    extended_json = {
        "timestamp": timestamp,
        "benchmark": "all_solvers_fair_competition",
        "n_solvers": len(SOLVERS),
        "problems_extended": {
            pname: results_to_json(elist, ProblemMeta(
                problem_type="MaxCut" if "maxcut" in pname else "Random QUBO",
                n_vars=elist[0].n_vars if elist else 0,
            ))
            for pname, elist in all_extended.items()
        },
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({**results, "extended": extended_json}, f, indent=2, ensure_ascii=False)

    print("=" * 150)
    print(f"  Participation: {len(SOLVERS)} solvers | errors: {error_count}")
    print(f"  Results saved to: {json_path}")
    print("=" * 150)

    return 0 if error_count == 0 else 1


if __name__ == "__main__":
    sys.exit(run_benchmark())
