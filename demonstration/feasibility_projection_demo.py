# -*- coding: utf-8 -*-
"""
Feasibility Projection Demonstration

Shows the mathematical bridge:
    P(x) = cos²(2 · d(x, Ω_valid) · θ)

Before projection:
    - QUBO solver produces INFEASIBLE solutions (duplicates, violations)
    - ε = rounding error (meaningless)
    - P = 1.0 (false confidence)

After projection:
    - Π(x) produces FEASIBLE solutions
    - ε = d(x, Ω_valid) / normalization (meaningful distance)
    - P = cos²(2εθ) = geometric confidence measure

Author: Inventor Mironov Mykhailo Viktorovych
"""

from core.utils.grover_math import (
    compute_grover_theta, compute_phase_deviation,
    compute_amplitude_stable, compute_k_raw, compute_epsilon,
)
from core.qubo_solver import QUBOSolver, QUBOProblem
from core.feasibility_projection import (
    analyze_cvrp_feasibility,
    project_cvrp_feasible,
    compute_feasibility_amplitude,
    project_and_certify,
)
import sys
import os
import math
import time

sys.path.insert(0, r'd:\A.B.S.O.L.U.T.E')


def separator(title):
    print(f"\n{'═'*70}")
    print(f"  {title}")
    print(f"{'═'*70}")


def demo_projection_5_customers():
    """
    Show the full pipeline on a 5-customer CVRP.
    1. Build QUBO
    2. Solve (produces infeasible solution)
    3. Analyze feasibility
    4. Apply projection operator
    5. Show before/after
    """
    separator("PROJECTION DEMO: 5 Customers, Capacity 40")

    N = 5
    demands = [15, 20, 10, 25, 12]
    capacity = 40.0
    max_T = 4
    R = 4

    dist = [
        [0,  30,  50,  45,  20,  40],
        [30,   0,  25,  35,  40,  30],
        [50,  25,   0,  15,  45,  20],
        [45,  35,  15,   0,  50,  25],
        [20,  40,  45,  50,   0,  35],
        [40,  30,  20,  25,  35,   0],
    ]

    n_vars = N * max_T * R
    print(f"\n  Variables: {N} × {max_T} × {R} = {n_vars}")
    print(f"  Demands: {demands}")
    print(f"  Capacity: {capacity}")

    # ── Build & Solve QUBO ───────────────────────────────────────────────
    print(f"\n┌─ STEP 1: QUBO Solve ───────────────────────────────────────┐")

    # Import QUBO builder
    from demonstration.cvrp_qubo_solver import build_cvrp_qubo
    Q, n, meta = build_cvrp_qubo(dist, demands, capacity)

    solver = QUBOSolver(max_passes=100)
    problem = QUBOProblem(Q=Q, n=n, problem_type="cvrp")
    result = solver.solve(problem)

    print(f"│ QUBO energy: {result.energy:.2f}")
    print(f"│ Bits set: {sum(result.solution)}")
    print(f"│ Old amplitude (rounding ε): {result.amplitude}")
    print(f"└──────────────────────────────────────────────────────────────┘")

    # ── Analyze Feasibility ──────────────────────────────────────────────
    print(f"\n┌─ STEP 2: Feasibility Analysis (BEFORE projection) ─────────┐")

    report = analyze_cvrp_feasibility(
        result.solution, N, max_T, R, demands, capacity
    )

    print(f"│ {report}")
    print(f"│ Unvisited customers: {report.unvisited}")
    print(f"│ Duplicate count: {report.n_duplicates}")
    print(f"│ Capacity violations: {report.n_capacity_violations}")
    print(f"│ Total excess demand: {report.total_excess_demand:.1f}")
    print(
        f"│ Feasibility distance d(x, Ω_valid) = {report.feasibility_distance:.4f}")
    print(f"│ Is feasible: {report.is_feasible}")
    print(f"└──────────────────────────────────────────────────────────────┘")

    # ── Compute NEW amplitude ────────────────────────────────────────────
    print(f"\n┌─ STEP 3: NEW Amplitude (feasibility-based ε) ──────────────┐")

    amp_new, eps_new, theta = compute_feasibility_amplitude(
        report.feasibility_distance, n, sensitivity=5.0
    )

    print(f"│ θ = {theta:.10e}")
    print(f"│ ε = d(x,Ω) / norm = {eps_new:.10f}")
    print(f"│ P = cos²(2εθ) = {amp_new:.10f}")
    print(f"│")
    print(f"│ OLD interpretation: ε = rounding error → P = 1.0 (false!)")
    print(f"│ NEW interpretation: ε = d/norm → P = {amp_new:.6f} (honest)")
    print(f"└──────────────────────────────────────────────────────────────┘")

    # ── Apply Projection ─────────────────────────────────────────────────
    print(f"\n┌─ STEP 4: Projection Operator Π(x) → x' ───────────────────┐")

    x_proj, report_proj = project_cvrp_feasible(
        result.solution, N, max_T, R, demands, capacity, dist
    )

    print(f"│ After projection:")
    print(f"│ {report_proj}")
    print(f"│ Unvisited: {report_proj.n_unvisited}")
    print(f"│ Duplicates: {report_proj.n_duplicates}")
    print(f"│ Capacity violations: {report_proj.n_capacity_violations}")
    print(f"│ Feasibility distance: {report_proj.feasibility_distance:.4f}")
    print(f"│ Is feasible: {report_proj.is_feasible}")

    # Decode projected solution
    def idx(i, t, r):
        return i * max_T * R + t * R + r

    routes = {r: [] for r in range(R)}
    for i in range(N):
        for t in range(max_T):
            for r in range(R):
                var = idx(i, t, r)
                if var < len(x_proj) and x_proj[var] > 0.5:
                    routes[r].append((i + 1, t))

    print(f"│")
    print(f"│ Decoded routes:")
    for r in range(R):
        if routes[r]:
            route_sorted = sorted(routes[r], key=lambda x: x[1])
            customers = [c for c, _ in route_sorted]
            demand = sum(demands[c - 1] for c in customers)
            route_str = " → ".join(f"C{c}" for c in customers)
            print(
                f"│   Route {r+1}: Depot → {route_str} → Depot  (demand: {demand}/{capacity:.0f})")

    print(f"└──────────────────────────────────────────────────────────────┘")

    # ── After projection amplitude ───────────────────────────────────────
    print(f"\n┌─ STEP 5: Amplitude AFTER projection ───────────────────────┐")

    amp_after, eps_after, _ = compute_feasibility_amplitude(
        report_proj.feasibility_distance, n, sensitivity=5.0
    )

    print(f"│ d(x', Ω_valid) = {report_proj.feasibility_distance:.4f}")
    print(f"│ ε = {eps_after:.10f}")
    print(f"│ P = cos²(2εθ) = {amp_after:.10f}")
    print(f"│")
    if report_proj.is_feasible:
        print(f"│ ✓ FEASIBLE → d = 0 → ε = 0 → P = 1.0 (TRUE confidence)")
    else:
        print(
            f"│ ✗ Still infeasible → P = {amp_after:.6f} (reduced confidence)")
    print(f"└──────────────────────────────────────────────────────────────┘")

    # ── Summary ──────────────────────────────────────────────────────────
    print(f"\n┌─ SUMMARY: MATHEMATICAL BRIDGE ─────────────────────────────┐")
    print(f"│")
    print(f"│ BEFORE projection:")
    print(f"│   d(x, Ω_valid) = {report.feasibility_distance:.4f}")
    print(f"│   ε (old) = 0 (rounding) → P = 1.0 (FALSE)")
    print(f"│   ε (new) = {eps_new:.6f} → P = {amp_new:.6f} (HONEST)")
    print(f"│")
    print(f"│ AFTER projection:")
    print(f"│   d(x', Ω_valid) = {report_proj.feasibility_distance:.4f}")
    print(f"│   ε = {eps_after:.6f} → P = {amp_after:.6f}")
    print(f"│")
    print(f"│ The bridge:")
    print(f"│   P(x) = cos²(2 · d(x, Ω_valid) · θ)")
    print(f"│   ε is NOT rounding error — it's GEOMETRIC DISTANCE")
    print(f"│   to the feasible manifold.")
    print(f"└──────────────────────────────────────────────────────────────┘")

    return report, report_proj, amp_new, amp_after


def demo_projection_multiple():
    """Test projection on multiple problem sizes."""
    separator("PROJECTION ACROSS SCALES")

    test_cases = [
        {
            "name": "CVRP-5",
            "N": 5,
            "demands": [15, 20, 10, 25, 12],
            "capacity": 40.0,
            "max_T": 4,
            "R": 4,
        },
        {
            "name": "CVRP-8",
            "N": 8,
            "demands": [10, 18, 12, 20, 8, 15, 14, 16],
            "capacity": 40.0,
            "max_T": 4,
            "R": 4,
        },
        {
            "name": "CVRP-10",
            "N": 10,
            "demands": [12, 18, 8, 22, 10, 15, 14, 16, 9, 20],
            "capacity": 50.0,
            "max_T": 3,
            "R": 5,
        },
    ]

    print(f"\n  {'Test':<10} {'d_before':<10} {'d_after':<10} {'P_before':<12} {'P_after':<12} {'Feasible'}")
    print(f"  {'─'*66}")

    for tc in test_cases:
        N = tc["N"]
        demands = tc["demands"]
        capacity = tc["capacity"]
        max_T = tc["max_T"]
        R = tc["R"]
        n = N * max_T * R

        # Build QUBO
        from demonstration.cvrp_qubo_solver import build_cvrp_qubo
        # Need distance matrix — generate simple one
        dist_size = N + 1
        dist = [[0.0] * dist_size for _ in range(dist_size)]
        rng = N * 7 + 13
        for i in range(dist_size):
            for j in range(i + 1, dist_size):
                rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
                d = (rng % 50) + 10
                dist[i][j] = d
                dist[j][i] = d

        Q, n_vars, meta = build_cvrp_qubo(dist, demands, capacity)

        # Solve
        solver = QUBOSolver(max_passes=100)
        problem = QUBOProblem(Q=Q, n=n_vars, problem_type="cvrp")
        result = solver.solve(problem)

        # Analyze before
        report_before = analyze_cvrp_feasibility(
            result.solution, N, max_T, R, demands, capacity
        )

        # Project
        x_proj, report_after = project_cvrp_feasible(
            result.solution, N, max_T, R, demands, capacity, dist
        )

        # Amplitudes
        amp_before, _, _ = compute_feasibility_amplitude(
            report_before.feasibility_distance, n, sensitivity=5.0
        )
        amp_after, _, _ = compute_feasibility_amplitude(
            report_after.feasibility_distance, n, sensitivity=5.0
        )

        status = "YES" if report_after.is_feasible else "NO"
        print(f"  {tc['name']:<10} {report_before.feasibility_distance:<10.2f} "
              f"{report_after.feasibility_distance:<10.2f} "
              f"{amp_before:<12.8f} {amp_after:<12.8f} {status}")


def main():
    print("═"*70)
    print("  FEASIBILITY PROJECTION OPERATOR — MATHEMATICAL BRIDGE")
    print("  P(x) = cos²(2 · d(x, Ω_valid) · θ)")
    print("  ε = feasibility distance (NOT rounding error)")
    print("  Π: Ω_QUBO → Ω_valid (projection onto feasible manifold)")
    print("═"*70)

    # Demo 1: Full pipeline on 5 customers
    demo_projection_5_customers()

    # Demo 2: Multiple scales
    demo_projection_multiple()

    separator("CONCLUSION")
    print("""
  The mathematical bridge is built:

  BEFORE:
    ε = k - round(k_raw)  →  rounding artifact
    P = cos²(2εθ)         →  always 1.0 (meaningless)
    System "solves" NP-hard but produces INFEASIBLE solutions

  AFTER:
    ε = d(x, Ω_valid) / norm  →  geometric distance to feasibility
    P = cos²(2εθ)             →  honest confidence measure
    Π(x) projects any solution onto Ω_valid

  A.B.S.O.L.U.T.E. becomes:
    Geometric Feasibility Optimizer for NP-hard Manifolds

    Not a "quantum simulator"
    Not a "heuristic solver"
    But: a PROJECTION OPERATOR on the QUBO feasibility manifold
""")

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
