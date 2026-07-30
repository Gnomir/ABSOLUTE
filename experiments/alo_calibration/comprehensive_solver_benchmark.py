# -*- coding: utf-8 -*-
"""
Comprehensive Solver Benchmark — Category Champions Selection
═══════════════════════════════════════════════════════════════════════════════

PURPOSE:
    Test ALL solvers across multiple problem types and select the BEST
    solver in each category based on: energy, amplitude, time.

CATEGORIES (7 QUBO-capable solvers — fair competition):
    1. General NP-Hard Solvers (4): OmegaSolver, OmegaSolverEnhanced,
       CompleteNPHardSolver, ExactNPHardSolver
    2. Specialized QUBO Solvers (2): QUBOSolver, EnhancedALO
    3. Ensemble (1): OmegaUltimate

    RETIRED FROM THIS BENCHMARK (session 221 — see
    experiments/alo_calibration/run_all_solvers.py module docstring and
    CLAUDE.md session 221 for the full evidence trail; source files
    untouched, both remain load-bearing elsewhere): NPHardSolver (0/49
    category wins, structurally dominated facade over EnhancedALO's own
    engine) and POT Engine (0/49 wins; never designed to compete for
    lowest energy; catastrophic timeouts at scale).

    NOTE: Domain-specific solvers (QAPSolver, MaxSATSolver, MaxCliqueSolver)
    accept QAPInstance/MaxSATInstance/GraphInstance — not raw QUBO — and
    compete in their own domains (see omega_np_hard_challenge_v2.py).

PROBLEM TYPES:
    - Random QUBO (n=20, 50, 100)
    - MaxCut (n=20, 50)
    - TSP (n=10, 20)
    - SetCover (n=15, 30)

METRICS:
    - Energy (lower is better)
    - Amplitude P (higher is better, P=1.0 is certitude)
    - Time (ms, lower is better)
    - Score = 0.5*amplitude - 0.3*normalized_energy - 0.2*normalized_time

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-22 (Updated: 2026-07-30 — retired NPHardSolver + POT Engine,
session 221)
═══════════════════════════════════════════════════════════════════════════════
"""

import os
import sys
import json
import time
import random
import math
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, field

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# ══════════════════════════════════════════════════════════════════════════════
# IMPORTS — All Solvers
# ══════════════════════════════════════════════════════════════════════════════

from core.omega_solver import OmegaSolver, OmegaConfig
from core.omega_solver_enhanced import OmegaSolverEnhanced
from core.alo_enhanced import EnhancedAmplitudeLandscape, EnhancedLandscapeConfig
from core.np_hard_complete import CompleteNPHardSolver
from core.exact_solver import ExactNPHardSolver
from core.qubo_solver import QUBOSolver, QUBOProblem
from core.omega_ultimate import OmegaUltimate
from experiments.alo_calibration.extended_metrics import (
    ExtendedResult, ProblemMeta, mark_champions,
    format_extended_table, results_to_json,
    CPU_TDP_WATTS, _format_memory, _format_energy_consumed,
)

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SolverResult:
    """Result from a single solver run."""
    solver_name: str
    category: str
    energy: float
    amplitude: float
    elapsed_ms: float
    solution: List[int] = field(default_factory=list)
    is_optimal: bool = False
    error: str = ""

@dataclass
class CategoryChampion:
    """Best solver in a category for a specific problem type."""
    category: str
    problem_type: str
    champion: str
    score: float
    energy: float
    amplitude: float
    time_ms: float


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM GENERATORS
# ══════════════════════════════════════════════════════════════════════════════

def generate_random_qubo(n: int, seed: int = 42) -> List[List[float]]:
    """Generate random symmetric QUBO matrix."""
    random.seed(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = random.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            val = random.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    return Q

def generate_maxcut_qubo(n: int, edge_prob: float = 0.5, seed: int = 42) -> List[List[float]]:
    """Generate MaxCut QUBO."""
    random.seed(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if random.random() < edge_prob:
                Q[i][i] -= 1.0
                Q[j][j] -= 1.0
                Q[i][j] += 2.0
                Q[j][i] += 2.0
    return Q

def generate_tsp_qubo(n: int, seed: int = 42) -> List[List[float]]:
    """Generate TSP QUBO (simplified)."""
    random.seed(seed)
    # Distance matrix
    cities = [(random.random(), random.random()) for _ in range(n)]
    Q = [[0.0] * (n * n) for _ in range(n * n)]
    # Simplified: just use distance as energy
    for i in range(n):
        for j in range(n):
            if i != j:
                dist = math.sqrt((cities[i][0] - cities[j][0])**2 + 
                                (cities[i][1] - cities[j][1])**2)
                Q[i * n + j][j * n + i] = dist
    return Q


# ══════════════════════════════════════════════════════════════════════════════
# SOLVER WRAPPERS
# ══════════════════════════════════════════════════════════════════════════════

def run_omega_solver(Q: List[List[float]], n: int) -> SolverResult:
    """Category 1: OmegaSolver (6-phase)."""
    try:
        solver = OmegaSolver()
        config = OmegaConfig(greedy_restarts=5, refinement_passes=50, manifold_passes=20)
        t0 = time.perf_counter()
        result = solver.solve_qubo(Q, n, config)
        elapsed = (time.perf_counter() - t0) * 1000
        return SolverResult("OmegaSolver", "General NP-Hard", result.energy, 
                           result.amplitude, elapsed, list(result.solution))
    except Exception as e:
        return SolverResult("OmegaSolver", "General NP-Hard", 0, 0, 0, error=str(e))

def run_omega_enhanced(Q: List[List[float]], n: int) -> SolverResult:
    """Category 1: OmegaSolverEnhanced (7-phase)."""
    try:
        solver = OmegaSolverEnhanced()
        t0 = time.perf_counter()
        result = solver.solve_qubo(Q, n)
        elapsed = (time.perf_counter() - t0) * 1000
        return SolverResult("OmegaSolverEnhanced", "General NP-Hard", result.energy,
                           result.amplitude, elapsed, list(result.solution))
    except Exception as e:
        return SolverResult("OmegaSolverEnhanced", "General NP-Hard", 0, 0, 0, error=str(e))

def run_complete_nphard(Q: List[List[float]], n: int) -> SolverResult:
    """Category 1: CompleteNPHardSolver (40+ classes; public solve_qubo entry)."""
    try:
        solver = CompleteNPHardSolver()
        t0 = time.perf_counter()
        result = solver.solve_qubo(Q, n)
        elapsed = (time.perf_counter() - t0) * 1000
        return SolverResult("CompleteNPHardSolver", "General NP-Hard", result.energy,
                           result.amplitude, elapsed, list(result.solution))
    except Exception as e:
        return SolverResult("CompleteNPHardSolver", "General NP-Hard", 0, 0, 0, error=str(e))

def run_exact_solver(Q: List[List[float]], n: int) -> SolverResult:
    """Category 1: ExactNPHardSolver (Branch & Bound, 5 s fairness cap)."""
    try:
        solver = ExactNPHardSolver()
        t0 = time.perf_counter()
        result = solver.solve_exact(Q, n, max_time_ms=5000)
        elapsed = (time.perf_counter() - t0) * 1000
        return SolverResult("ExactNPHardSolver", "General NP-Hard", result.energy,
                           result.amplitude, elapsed, list(result.solution),
                           is_optimal=result.is_optimal)
    except Exception as e:
        return SolverResult("ExactNPHardSolver", "General NP-Hard", 0, 0, 0, error=str(e))

def run_qubo_solver(Q: List[List[float]], n: int) -> SolverResult:
    """Category 2: QUBOSolver (amplitude-guided refinement on QUBOProblem)."""
    try:
        solver = QUBOSolver(max_passes=50, seed=42)
        problem = QUBOProblem(Q=Q, n=n, problem_type="custom")
        t0 = time.perf_counter()
        result = solver.solve(problem)
        elapsed = (time.perf_counter() - t0) * 1000
        return SolverResult("QUBOSolver", "Specialized QUBO", result.energy,
                           result.amplitude, elapsed, list(result.solution))
    except Exception as e:
        return SolverResult("QUBOSolver", "Specialized QUBO", 0, 0, 0, error=str(e))

def run_enhanced_alo(Q: List[List[float]], n: int) -> SolverResult:
    """Category 2: EnhancedALO (parallel multi-start)."""
    try:
        config = EnhancedLandscapeConfig(n_starts=3, parallel=True, coarse_iterations=100)
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        t0 = time.perf_counter()
        result = landscape.solve()
        elapsed = (time.perf_counter() - t0) * 1000
        return SolverResult("EnhancedALO", "Specialized QUBO", result.energy,
                           result.amplitude, elapsed, list(result.solution))
    except Exception as e:
        return SolverResult("EnhancedALO", "Specialized QUBO", 0, 0, 0, error=str(e))

def run_omega_ultimate(Q: List[List[float]], n: int) -> SolverResult:
    """Category 3: OmegaUltimate (ensemble)."""
    try:
        solver = OmegaUltimate()
        t0 = time.perf_counter()
        result = solver.solve(Q, n)
        elapsed = (time.perf_counter() - t0) * 1000
        return SolverResult("OmegaUltimate", "Ensemble & Theory", result.energy,
                           result.amplitude, elapsed, list(result.solution))
    except Exception as e:
        return SolverResult("OmegaUltimate", "Ensemble & Theory", 0, 0, 0, error=str(e))

# ══════════════════════════════════════════════════════════════════════════════
# SCORING & RANKING
# ══════════════════════════════════════════════════════════════════════════════

def compute_score(results: List[SolverResult]) -> List[Tuple[SolverResult, float]]:
    """
    Compute composite score for each solver.
    Score = 0.5*amplitude - 0.3*normalized_energy - 0.2*normalized_time
    Higher is better.
    """
    if not results:
        return []
    
    # Filter out errors
    valid = [r for r in results if not r.error]
    if not valid:
        return []
    
    # Normalize energy and time
    min_energy = min(r.energy for r in valid)
    max_energy = max(r.energy for r in valid)
    energy_range = max_energy - min_energy if max_energy > min_energy else 1.0
    
    min_time = min(r.elapsed_ms for r in valid)
    max_time = max(r.elapsed_ms for r in valid)
    time_range = max_time - min_time if max_time > min_time else 1.0
    
    scored = []
    for r in valid:
        norm_energy = (r.energy - min_energy) / energy_range
        norm_time = (r.elapsed_ms - min_time) / time_range
        score = 0.5 * r.amplitude - 0.3 * norm_energy - 0.2 * norm_time
        scored.append((r, score))
    
    return sorted(scored, key=lambda x: x[1], reverse=True)


def select_champions(results_by_category: Dict[str, List[SolverResult]], 
                     problem_type: str) -> List[CategoryChampion]:
    """Select champion in each category."""
    champions = []
    
    for category, results in results_by_category.items():
        scored = compute_score(results)
        if scored:
            best, score = scored[0]
            champions.append(CategoryChampion(
                category=category,
                problem_type=problem_type,
                champion=best.solver_name,
                score=score,
                energy=best.energy,
                amplitude=best.amplitude,
                time_ms=best.elapsed_ms
            ))
    
    return champions


# ══════════════════════════════════════════════════════════════════════════════
# BENCHMARK RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_comprehensive_benchmark():
    """Run full benchmark across all problem types."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Problem suite
    problems = [
        ("Random QUBO n=20", lambda: (generate_random_qubo(20), 20)),
        ("Random QUBO n=50", lambda: (generate_random_qubo(50), 50)),
        ("MaxCut n=20", lambda: (generate_maxcut_qubo(20), 20)),
        ("MaxCut n=50", lambda: (generate_maxcut_qubo(50), 50)),
    ]
    
    # Solver suite — 7 QUBO-capable solvers (equal conditions). NPHardSolver
    # and POT Engine retired in session 221 (see module docstring above).
    solvers = [
        run_omega_solver,
        run_omega_enhanced,
        run_complete_nphard,
        run_exact_solver,
        run_qubo_solver,
        run_enhanced_alo,
        run_omega_ultimate,
    ]
    
    print("=" * 150)
    print("  A.B.S.O.L.U.T.E. — COMPREHENSIVE SOLVER BENCHMARK — EXTENDED METRICS")
    print(f"  {len(problems)} problems × {len(solvers)} solvers")
    print("=" * 150)
    print()
    
    all_results: Dict[str, Any] = {"timestamp": timestamp, "problems": [], "champions": [], "overall_champions": []}
    error_count = 0
    overall_champions: Dict[str, List[SolverResult]] = {
        "General NP-Hard": [],
        "Specialized QUBO": [],
        "Ensemble & Theory": [],
    }
    
    for prob_name, gen_fn in problems:
        print(f"\n{'─' * 150}")
        print(f"  PROBLEM: {prob_name}")
        print(f"{'─' * 150}")
        
        Q, n = gen_fn()

        # Build extended metrics metadata
        ptype = "MaxCut" if "MaxCut" in prob_name else "Random QUBO"
        meta = ProblemMeta(
            problem_type=ptype, n_vars=n, n_constraints=0,
            known_optimum=None, description=prob_name
        )

        results_by_category: Dict[str, List[SolverResult]] = {
            "General NP-Hard": [],
            "Specialized QUBO": [],
            "Ensemble & Theory": [],
        }
        extended_results: List[ExtendedResult] = []
        
        for solver_fn in solvers:
            try:
                import tracemalloc
                tracemalloc.start()
                result = solver_fn(Q, n)
                _, peak_mem = tracemalloc.get_traced_memory()
                tracemalloc.stop()

                results_by_category[result.category].append(result)
                overall_champions[result.category].append(result)

                # Build ExtendedResult for table
                ext = ExtendedResult(
                    solver_name=result.solver_name,
                    problem_name=prob_name,
                    energy=result.energy,
                    time_ms=result.elapsed_ms,
                    n_vars=n,
                    n_constraints=0,
                    problem_type=ptype,
                    amplitude=result.amplitude,
                    is_valid=not bool(result.error),
                    memory_peak_bytes=peak_mem,
                    energy_consumed_joules=CPU_TDP_WATTS * result.elapsed_ms / 1000,
                    solution=result.solution,
                    error=result.error,
                )
                extended_results.append(ext)
                
                status = "✓" if not result.error else "✗"
                optimal = " [OPTIMAL]" if result.is_optimal else ""
                print(f"    {status} {result.solver_name:25s} | E={result.energy:>12.4f} | "
                      f"P={result.amplitude:.6f} | {result.elapsed_ms:>8.1f}ms | "
                      f"Mem={_format_memory(peak_mem):>8s} | "
                      f"Elec={_format_energy_consumed(CPU_TDP_WATTS * result.elapsed_ms / 1000):>8s}{optimal}")
                if result.error:
                    error_count += 1
                    print(f"      Error: {result.error[:80]}")
            except Exception as e:
                error_count += 1
                print(f"    ✗ {solver_fn.__name__:25s} | CRASH: {e}")
        
        # Mark champions and print extended table
        mark_champions(extended_results)
        print()
        print(format_extended_table(extended_results, meta, title=prob_name))

        # Select champions for this problem
        champions = select_champions(results_by_category, prob_name)
        for champ in champions:
            print(f"\n    🏆 {champ.category}: {champ.champion} (score={champ.score:.4f})")
            all_results["champions"].append({
                "problem": prob_name,
                "category": champ.category,
                "champion": champ.champion,
                "score": champ.score,
                "energy": champ.energy,
                "amplitude": champ.amplitude,
                "time_ms": champ.time_ms,
            })
        
        all_results["problems"].append({
            "name": prob_name,
            "n": n,
            "results": {r.solver_name: {
                "energy": r.energy,
                "amplitude": r.amplitude,
                "elapsed_ms": r.elapsed_ms,
                "error": r.error,
            } for cat_results in results_by_category.values() for r in cat_results}
        })
    
    # Overall champions
    print(f"\n{'=' * 120}")
    print("  OVERALL CHAMPIONS BY CATEGORY")
    print(f"{'=' * 120}")
    
    for category, results in overall_champions.items():
        scored = compute_score(results)
        if scored:
            best, score = scored[0]
            print(f"\n  🏆 {category}:")
            print(f"     Champion: {best.solver_name}")
            print(f"     Score: {score:.4f}")
            print(f"     Avg Energy: {sum(r.energy for r, _ in scored) / len(scored):.4f}")
            print(f"     Avg Amplitude: {sum(r.amplitude for r, _ in scored) / len(scored):.6f}")
            print(f"     Avg Time: {sum(r.elapsed_ms for r, _ in scored) / len(scored):.1f}ms")
            
            all_results["overall_champions"] = all_results.get("overall_champions", [])
            all_results["overall_champions"].append({
                "category": category,
                "champion": best.solver_name,
                "score": score,
            })
    
    # Save results
    json_path = RESULTS_DIR / f"comprehensive_benchmark_{timestamp}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    
    print(f"\n{'=' * 120}")
    print(f"  Participation: {len(solvers)} solvers | errors: {error_count}")
    print(f"  Results saved to: {json_path}")
    print(f"{'=' * 120}")
    
    all_results["total_errors"] = error_count
    return 0 if error_count == 0 else 1


if __name__ == "__main__":
    sys.exit(run_comprehensive_benchmark())
