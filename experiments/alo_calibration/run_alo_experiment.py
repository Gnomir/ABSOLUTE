# -*- coding: utf-8 -*-
"""
ALO Enhanced Calibration Experiment
====================================

Runs Enhanced ALO on various NP-hard problem instances and logs:
  - Energy convergence traces
  - Amplitude landscape evolution
  - Multi-start diversity metrics
  - Perturbation effectiveness
  - Comparison with baseline ALO

Output: experiments/alo_calibration/results/

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-11
"""

import os
import sys
import json
import time
import random
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

# Project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.alo_enhanced import EnhancedAmplitudeLandscape, EnhancedLandscapeConfig
from core.amplitude_landscape import AmplitudeLandscape, LandscapeConfig

# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(RESULTS_DIR / "experiment.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM GENERATORS
# ══════════════════════════════════════════════════════════════════════════════

def generate_qubo_random(n: int, seed: int = 42) -> List[List[float]]:
    """Generate random symmetric QUBO matrix."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            val = rng.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    return Q


def generate_qubo_maxcut(n: int, edge_prob: float = 0.5, seed: int = 42) -> List[List[float]]:
    """Generate MaxCut QUBO: minimize -Σ_{(i,j)∈E} (x_i - x_j)²."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < edge_prob:
                Q[i][i] += 1.0
                Q[j][j] += 1.0
                Q[i][j] -= 2.0
                Q[j][i] -= 2.0
    return Q


def generate_qubo_mis(n: int, edge_prob: float = 0.3, seed: int = 42) -> List[List[float]]:
    """Generate Maximum Independent Set QUBO: minimize -Σ x_i + M·Σ_{(i,j)∈E} x_i·x_j."""
    rng = random.Random(seed)
    penalty = n + 1  # Large penalty for constraint violation
    Q = [[0.0] * n for _ in range(n)]
    # Linear terms: -1 for each variable (maximize number of selected)
    for i in range(n):
        Q[i][i] = -1.0
    # Quadratic penalty for edges
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < edge_prob:
                Q[i][j] += penalty
                Q[j][i] += penalty
    return Q


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_single_experiment(
    Q: List[List[float]],
    n: int,
    problem_name: str,
    run_id: int,
    use_enhanced: bool = True,
) -> Dict[str, Any]:
    """Run single ALO experiment and return detailed results."""
    t0 = time.perf_counter()

    if use_enhanced:
        config = EnhancedLandscapeConfig(
            n_starts=3,  # OPTIMIZED: 3 instead of 5
            momentum_coefficient=0.9,
            adaptive_step=True,
            coarse_iterations=100,  # OPTIMIZED: 100 instead of 150
            fine_passes=10,  # OPTIMIZED: 10 instead of 15
            parallel=True,
            max_workers=3,
        )
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        result = landscape.solve()
        
        return {
            "problem": problem_name,
            "run_id": run_id,
            "solver": "enhanced_alo",
            "n_variables": n,
            "energy": result.energy,
            "amplitude": result.amplitude,
            "regime": result.regime,
            "certificate": result.certificate,
            "iterations": result.iterations_used,
            "elapsed_ms": result.elapsed_ms,
            "n_starts": result.n_starts_used,
            "best_start_idx": result.best_start_idx,
            "perturbations": result.perturbations_used,
            "n_effective_dim": result.effective_dimensionality,
            "amplitude_history": result.amplitude_history[:20],  # First 20 for trace
            "energy_history": result.energy_history[:20],
            "solution_sum": sum(result.solution),
            "solution_density": sum(result.solution) / n if n > 0 else 0,
        }
    else:
        config = LandscapeConfig(
            coarse_iterations=150,
            fine_passes=15,
        )
        landscape = AmplitudeLandscape(Q, n, config)
        result = landscape.solve()
        
        return {
            "problem": problem_name,
            "run_id": run_id,
            "solver": "baseline_alo",
            "n_variables": n,
            "energy": result.energy,
            "amplitude": result.amplitude,
            "regime": result.regime,
            "certificate": result.certificate,
            "iterations": result.iterations_used,
            "elapsed_ms": result.elapsed_ms,
            "n_effective_dim": result.effective_dimensionality,
            "solution_sum": sum(result.solution),
            "solution_density": sum(result.solution) / n if n > 0 else 0,
        }


def run_calibration_suite(n_runs: int = 3) -> Dict[str, Any]:
    """Run full calibration suite across problem types and sizes."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suite_results = {
        "timestamp": timestamp,
        "n_runs_per_config": n_runs,
        "experiments": [],
        "summary": {},
    }

    # Problem configurations
    problems = [
        ("random_qubo_small", lambda: generate_qubo_random(20, seed=42)),
        ("random_qubo_medium", lambda: generate_qubo_random(50, seed=42)),
        ("random_qubo_large", lambda: generate_qubo_random(100, seed=42)),
        ("maxcut_small", lambda: generate_qubo_maxcut(20, 0.5, seed=42)),
        ("maxcut_medium", lambda: generate_qubo_maxcut(50, 0.5, seed=42)),
        ("maxcut_large", lambda: generate_qubo_maxcut(100, 0.5, seed=42)),
        ("mis_small", lambda: generate_qubo_mis(20, 0.3, seed=42)),
        ("mis_medium", lambda: generate_qubo_mis(50, 0.3, seed=42)),
        ("mis_large", lambda: generate_qubo_mis(100, 0.3, seed=42)),
    ]

    total_experiments = len(problems) * n_runs * 2  # 2 solvers
    current_exp = 0

    logger.info(f"Starting calibration suite: {len(problems)} problems × {n_runs} runs × 2 solvers = {total_experiments} experiments")

    for problem_name, gen_fn in problems:
        Q = gen_fn()
        n = len(Q)

        problem_results = {
            "problem_name": problem_name,
            "n_variables": n,
            "enhanced_runs": [],
            "baseline_runs": [],
        }

        for run_id in range(n_runs):
            # Enhanced ALO
            current_exp += 1
            logger.info(f"[{current_exp}/{total_experiments}] {problem_name} run={run_id} solver=enhanced")
            result = run_single_experiment(Q, n, problem_name, run_id, use_enhanced=True)
            problem_results["enhanced_runs"].append(result)

            # Baseline ALO
            current_exp += 1
            logger.info(f"[{current_exp}/{total_experiments}] {problem_name} run={run_id} solver=baseline")
            result = run_single_experiment(Q, n, problem_name, run_id, use_enhanced=False)
            problem_results["baseline_runs"].append(result)

        # Compute comparison metrics
        enhanced_energies = [r["energy"] for r in problem_results["enhanced_runs"]]
        baseline_energies = [r["energy"] for r in problem_results["baseline_runs"]]
        enhanced_times = [r["elapsed_ms"] for r in problem_results["enhanced_runs"]]
        baseline_times = [r["elapsed_ms"] for r in problem_results["baseline_runs"]]

        avg_enhanced_energy = sum(enhanced_energies) / len(enhanced_energies)
        avg_baseline_energy = sum(baseline_energies) / len(baseline_energies)
        avg_enhanced_time = sum(enhanced_times) / len(enhanced_times)
        avg_baseline_time = sum(baseline_times) / len(baseline_times)

        improvement_pct = 0.0
        if abs(avg_baseline_energy) > 1e-12:
            improvement_pct = (avg_baseline_energy - avg_enhanced_energy) / abs(avg_baseline_energy) * 100

        problem_results["comparison"] = {
            "avg_enhanced_energy": avg_enhanced_energy,
            "avg_baseline_energy": avg_baseline_energy,
            "energy_improvement_pct": improvement_pct,
            "avg_enhanced_time_ms": avg_enhanced_time,
            "avg_baseline_time_ms": avg_baseline_time,
            "time_ratio": avg_enhanced_time / avg_baseline_time if avg_baseline_time > 0 else float('inf'),
        }

        suite_results["experiments"].append(problem_results)
        
        logger.info(
            f"  {problem_name}: enhanced={avg_enhanced_energy:.4f} vs baseline={avg_baseline_energy:.4f} "
            f"(improvement={improvement_pct:.2f}%)"
        )

    # Overall summary
    all_improvements = [e["comparison"]["energy_improvement_pct"] 
                       for e in suite_results["experiments"]]
    all_time_ratios = [e["comparison"]["time_ratio"] 
                      for e in suite_results["experiments"]]

    suite_results["summary"] = {
        "total_problems": len(problems),
        "total_experiments": total_experiments,
        "avg_improvement_pct": sum(all_improvements) / len(all_improvements) if all_improvements else 0,
        "max_improvement_pct": max(all_improvements) if all_improvements else 0,
        "min_improvement_pct": min(all_improvements) if all_improvements else 0,
        "avg_time_ratio": sum(all_time_ratios) / len(all_time_ratios) if all_time_ratios else 0,
        "enhanced_faster_count": sum(1 for r in all_time_ratios if r < 1.0),
    }

    return suite_results


def save_results(results: Dict[str, Any], filename: str = None) -> Path:
    """Save results to JSON file."""
    if filename is None:
        filename = f"calibration_{results['timestamp']}.json"
    
    filepath = RESULTS_DIR / filename
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Results saved to: {filepath}")
    return filepath


def generate_calibration_journal(results: Dict[str, Any]) -> str:
    """Generate human-readable calibration journal."""
    lines = []
    lines.append("=" * 80)
    lines.append("  A.B.S.O.L.U.T.E. — ENHANCED ALO CALIBRATION JOURNAL")
    lines.append(f"  Timestamp: {results['timestamp']}")
    lines.append(f"  Runs per config: {results['n_runs_per_config']}")
    lines.append("=" * 80)
    lines.append("")

    for exp in results["experiments"]:
        name = exp["problem_name"]
        n = exp["n_variables"]
        comp = exp["comparison"]

        lines.append(f"  PROBLEM: {name} (n={n})")
        lines.append(f"  {'─' * 60}")
        lines.append(f"    Enhanced ALO:  E = {comp['avg_enhanced_energy']:.6f}  (avg {comp['avg_enhanced_time_ms']:.2f}ms)")
        lines.append(f"    Baseline ALO:  E = {comp['avg_baseline_energy']:.6f}  (avg {comp['avg_baseline_time_ms']:.2f}ms)")
        lines.append(f"    Improvement:   {comp['energy_improvement_pct']:+.2f}%")
        lines.append(f"    Time ratio:    {comp['time_ratio']:.2f}x")
        lines.append("")

    summary = results["summary"]
    lines.append("=" * 80)
    lines.append("  OVERALL SUMMARY")
    lines.append("=" * 80)
    lines.append(f"    Problems tested:      {summary['total_problems']}")
    lines.append(f"    Total experiments:    {summary['total_experiments']}")
    lines.append(f"    Avg improvement:      {summary['avg_improvement_pct']:+.2f}%")
    lines.append(f"    Max improvement:      {summary['max_improvement_pct']:+.2f}%")
    lines.append(f"    Min improvement:      {summary['min_improvement_pct']:+.2f}%")
    lines.append(f"    Avg time ratio:       {summary['avg_time_ratio']:.2f}x")
    lines.append(f"    Enhanced faster:      {summary['enhanced_faster_count']}/{summary['total_problems']}")
    lines.append("=" * 80)

    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="ALO Enhanced Calibration Experiment")
    parser.add_argument("--runs", type=int, default=3, help="Number of runs per configuration")
    parser.add_argument("--quick", action="store_true", help="Quick mode (1 run)")
    args = parser.parse_args()

    n_runs = 1 if args.quick else args.runs

    print("=" * 80)
    print("  A.B.S.O.L.U.T.E. — ENHANCED ALO CALIBRATION EXPERIMENT")
    print(f"  Mode: {'QUICK' if args.quick else 'FULL'} ({n_runs} runs per config)")
    print("=" * 80)
    print()

    results = run_calibration_suite(n_runs=n_runs)

    # Save JSON results
    json_path = save_results(results)

    # Generate and save journal
    journal = generate_calibration_journal(results)
    journal_path = RESULTS_DIR / f"journal_{results['timestamp']}.txt"
    with open(journal_path, "w", encoding="utf-8") as f:
        f.write(journal)
    logger.info(f"Journal saved to: {journal_path}")

    # Print journal
    print()
    print(journal)
    print()
    print(f"Results: {json_path}")
    print(f"Journal: {journal_path}")
