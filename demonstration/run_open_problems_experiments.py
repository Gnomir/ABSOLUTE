# -*- coding: utf-8 -*-
"""
Open Problems Experimental Validation — Phase 1

Runs all 4 open problem experiments on CVRP-5, CVRP-8, CVRP-10
and generates a consolidated report with real data.

Author: Inventor Mironov Mykhailo Viktorovych
"""

from demonstration.cvrp_qubo_solver import build_cvrp_qubo
from core.feasibility_projection import analyze_cvrp_feasibility
from core.coupled_fixpoint import (
    # Core
    compute_qubo_energy,
    manifold_iteration,
    manifold_local_search,
    # Problem 1: Basin
    generate_random_feasible_start,
    map_basin_of_attraction,
    analyze_basin_structure,
    # Problem 2: Move Completeness
    manifold_local_search_extended,
    check_move_completeness,
    # Problem 3: Scaling
    generate_random_cvrp_instance,
    scaling_analysis,
    format_scaling_report,
    # Problem 4: Optimality
    compute_lp_lower_bound,
    compute_optimality_gap,
    format_optimality_report,
)
import sys
import os
import time
import json

sys.path.insert(0, r'd:\A.B.S.O.L.U.T.E')


def separator(title):
    print(f"\n{'='*78}")
    print(f"  {title}")
    print(f"{'='*78}\n")


# ── Instance definitions ──────────────────────────────────────────────────────

INSTANCES = {
    "CVRP-5": {
        "N": 5,
        "max_T": 4,
        "R": 4,
        "demands": [15.0, 20.0, 10.0, 25.0, 12.0],
        "capacity": 40.0,
        "dist": [
            [0, 30, 50, 45, 20, 40],
            [30, 0, 25, 35, 40, 30],
            [50, 25, 0, 15, 45, 20],
            [45, 35, 15, 0, 50, 25],
            [20, 40, 45, 50, 0, 35],
            [40, 30, 20, 25, 35, 0],
        ],
    },
    "CVRP-8": {
        "N": 8,
        "max_T": 4,
        "R": 4,
        "demands": [10.0, 18.0, 12.0, 20.0, 8.0, 15.0, 14.0, 16.0],
        "capacity": 40.0,
        "dist": [
            [0, 40, 60, 50, 30, 55, 35, 50, 45],
            [40, 0, 25, 35, 50, 30, 45, 40, 55],
            [60, 25, 0, 20, 55, 35, 40, 30, 35],
            [50, 35, 20, 0, 50, 25, 45, 35, 30],
            [30, 50, 55, 50, 0, 60, 20, 45, 50],
            [55, 30, 35, 25, 60, 0, 50, 30, 25],
            [35, 45, 40, 45, 20, 50, 0, 40, 45],
            [50, 40, 30, 35, 45, 30, 40, 0, 25],
            [45, 55, 35, 30, 50, 25, 45, 25, 0],
        ],
    },
    "CVRP-10": {
        "N": 10,
        "max_T": 3,
        "R": 5,
        "demands": [12.0, 18.0, 8.0, 22.0, 10.0, 15.0, 14.0, 16.0, 9.0, 20.0],
        "capacity": 50.0,
        "dist": [
            [0, 35, 55, 40, 25, 50, 30, 45, 38, 42, 48],
            [35, 0, 20, 30, 45, 25, 40, 35, 28, 32, 50],
            [55, 20, 0, 15, 50, 30, 35, 25, 42, 38, 22],
            [40, 30, 15, 0, 45, 20, 40, 30, 35, 28, 18],
            [25, 45, 50, 45, 0, 55, 15, 40, 18, 22, 48],
            [50, 25, 30, 20, 55, 0, 48, 25, 45, 35, 28],
            [30, 40, 35, 40, 15, 48, 0, 38, 20, 25, 42],
            [45, 35, 25, 30, 40, 25, 38, 0, 32, 28, 30],
            [38, 28, 42, 35, 18, 45, 20, 32, 0, 15, 40],
            [42, 32, 38, 28, 22, 35, 25, 28, 15, 0, 35],
            [48, 50, 22, 18, 48, 28, 42, 30, 40, 35, 0],
        ],
    },
}


def build_Q(instance):
    """Build QUBO matrix for an instance."""
    Q, n, meta = build_cvrp_qubo(
        instance["dist"], instance["demands"], instance["capacity"]
    )
    return Q


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT 1: Basin of Attraction
# ══════════════════════════════════════════════════════════════════════════════

def experiment_basin():
    separator("EXPERIMENT 1: BASIN OF ATTRACTION")
    print("Question: Which x₀ → which x*?")
    print("Method: 50 random feasible starts → manifold_iteration → cluster by energy\n")

    results = {}
    for name, inst in INSTANCES.items():
        print(f"  Running {name} (50 starts)...")
        Q = build_Q(inst)
        t0 = time.perf_counter()
        basin = map_basin_of_attraction(
            inst["N"], inst["max_T"], inst["R"],
            inst["demands"], inst["capacity"],
            Q, n_starts=50, seed_base=42, dist=inst["dist"]
        )
        elapsed = time.perf_counter() - t0

        print(f"  {name}: {basin['n_distinct_fixed_points']} distinct fixed points "
              f"in {elapsed:.1f}s")
        print(
            f"    Energy range: [{basin['energy_range'][0]:.2f}, {basin['energy_range'][1]:.2f}]")
        print(f"    Energy std:   {basin['energy_std']:.4f}")

        for rank, fp in enumerate(basin["fixed_points"][:5]):
            avg_iters = sum(fp["convergence_iters"]) / \
                len(fp["convergence_iters"])
            print(f"    #{rank+1}: E={fp['energy']:.2f}, basin={fp['basin_size']} "
                  f"({fp['basin_fraction']:.0%}), avg_iters={avg_iters:.1f}")

        print(f"\n{analyze_basin_structure(basin)}\n")
        results[name] = basin

    return results


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT 2: Move Completeness
# ══════════════════════════════════════════════════════════════════════════════

def experiment_completeness():
    separator("EXPERIMENT 2: MOVE COMPLETENESS")
    print("Question: Does {relocate, exchange} span all Ω_valid?")
    print("Method: Compare basic L_Ω vs extended L_Ω^+ (with 2-opt, Or-opt)\n")

    results = {}
    for name, inst in INSTANCES.items():
        print(f"  Running {name} (20 trials)...")
        Q = build_Q(inst)
        t0 = time.perf_counter()
        comp = check_move_completeness(
            inst["N"], inst["max_T"], inst["R"],
            inst["demands"], inst["capacity"],
            Q, n_trials=20, seed_base=42, dist=inst["dist"]
        )
        elapsed = time.perf_counter() - t0

        print(f"  {name}: {comp['completeness_verdict']} in {elapsed:.1f}s")
        print(f"    Basic mean:    {comp['basic_mean']:.2f}")
        print(f"    Extended mean: {comp['extended_mean']:.2f}")
        print(
            f"    Improvement:   {comp['improvement_fraction']:.0%} of trials improved")
        print(f"    Max gain:      {comp['max_improvement']:.2f}")
        print()

        results[name] = comp

    return results


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT 3: Scaling
# ══════════════════════════════════════════════════════════════════════════════

def experiment_scaling():
    separator("EXPERIMENT 3: SCALING ANALYSIS")
    print("Question: Does this work for CVRP-N with N > 10?")
    print("Method: Generate random instances N=5,10,15,20, measure time/quality\n")

    t0 = time.perf_counter()
    result = scaling_analysis(
        instance_sizes=[5, 8, 10, 15, 20],
        n_starts=5,
        seed_base=42
    )
    elapsed = time.perf_counter() - t0

    print(format_scaling_report(result))
    print(f"\n  Total experiment time: {elapsed:.1f}s")

    return result


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT 4: Optimality Gap
# ══════════════════════════════════════════════════════════════════════════════

def experiment_optimality():
    separator("EXPERIMENT 4: GLOBAL OPTIMALITY BOUND")
    print("Question: H(x*) - H_opt = ?")
    print("Method: LP relaxation lower bound + multi-start best\n")

    results = {}
    for name, inst in INSTANCES.items():
        print(f"  Running {name} (20 multi-start)...")
        Q = build_Q(inst)
        n_vars = inst["N"] * inst["max_T"] * inst["R"]

        # Get a solution first
        x0 = generate_random_feasible_start(
            inst["N"], inst["max_T"], inst["R"],
            inst["demands"], inst["capacity"], seed=42
        )
        conv = manifold_iteration(
            x0, Q, inst["N"], inst["max_T"], inst["R"],
            inst["demands"], inst["capacity"], dist=inst["dist"]
        )

        t0 = time.perf_counter()
        gap = compute_optimality_gap(
            inst["N"], inst["max_T"], inst["R"],
            inst["demands"], inst["capacity"],
            Q, conv.x_final, dist=inst["dist"],
            n_multi_start=20, seed_base=100
        )
        elapsed = time.perf_counter() - t0

        print(f"  {name} in {elapsed:.1f}s:")
        print(format_optimality_report(gap))
        print()

        results[name] = gap

    return results


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 78)
    print("  OPEN PROBLEMS EXPERIMENTAL VALIDATION — PHASE 1")
    print("  QUBO Coupled Fixpoint System — Commission Review Data")
    print("=" * 78)

    total_t0 = time.perf_counter()

    # Run all experiments
    basin_results = experiment_basin()
    comp_results = experiment_completeness()
    scaling_results = experiment_scaling()
    opt_results = experiment_optimality()

    total_time = time.perf_counter() - total_t0

    # ── Summary ────────────────────────────────────────────────────────────
    separator("FINAL SUMMARY")

    print(f"  Total experiment time: {total_time:.1f}s")
    print()

    # Basin summary
    print("  PROBLEM 1 — Basin of Attraction:")
    for name, basin in basin_results.items():
        n_fp = basin["n_distinct_fixed_points"]
        dominant = basin["fixed_points"][0]["basin_fraction"]
        print(f"    {name}: {n_fp} fixed points, dominant basin = {dominant:.0%}")
    print()

    # Completeness summary
    print("  PROBLEM 2 — Move Completeness:")
    for name, comp in comp_results.items():
        verdict = comp["completeness_verdict"]
        impr = comp["improvement_fraction"]
        print(f"    {name}: {verdict}, extended improved {impr:.0%} of trials")
    print()

    # Scaling summary
    print("  PROBLEM 3 — Scaling:")
    alpha = scaling_results["scaling_exponent"]
    print(f"    Scaling exponent: T ~ O(N^{alpha:.2f})")
    print()

    # Optimality summary
    print("  PROBLEM 4 — Optimality Bound:")
    for name, gap in opt_results.items():
        rel = gap["relative_gap_pct"]
        n_sol = gap["n_distinct_solutions"]
        print(f"    {name}: gap = {rel:.2f}%, {n_sol} distinct solutions found")
    print()

    print("=" * 78)
    print("  EXPERIMENTS COMPLETE — Data ready for commission review")
    print("=" * 78)

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
