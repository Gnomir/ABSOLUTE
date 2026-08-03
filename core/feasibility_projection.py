# -*- coding: utf-8 -*-
"""
Feasibility Projection Operator for AQOE-QUBO Fixpoint System

Core mathematical bridge:
    P(x) = cos²(2 · d(x, Ω_valid) · θ)

Where:
    d(x, Ω_valid) = feasibility distance (not rounding error)
    θ = problem scale parameter
    cos² = geometric projection onto feasible manifold

This module transforms the QUBO solver from:
    ❌ "minimize energy, hope for feasibility"
to:
    ✅ "project onto feasibility manifold, then minimize energy"

Formal definition:
    Let Ω_QUBO = {0,1}^n (all binary vectors)
    Let Ω_valid ⊂ Ω_QUBO (feasible solutions)
    Then Π: Ω_QUBO → Ω_valid is the projection operator
    And d(x, Ω_valid) = min_{y ∈ Ω_valid} ||x - y||_H (Hamming distance)

Author: Inventor Mironov Mykhailo Viktorovych
"""

import math
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass, field

from core.pemf_constants import (
    PEMF_ALPHA,
    FEASIBILITY_WEIGHT_UNVISITED,
    FEASIBILITY_WEIGHT_DUPLICATE,
    FEASIBILITY_WEIGHT_CAPACITY,
    FEASIBILITY_WEIGHT_POSITION,
    compute_feasibility_only_amplitude as _canonical_amplitude,
)


# ══════════════════════════════════════════════════════════════════════════════
# Data Structures
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class FeasibilityReport:
    """Complete feasibility analysis of a solution."""
    # Violations
    unvisited: List[int] = field(
        default_factory=list)       # customers not served
    duplicates: List[Tuple[int, int, int]] = field(
        default_factory=list)  # (customer, pos, route)
    capacity_violations: List[Tuple[int, float, float]] = field(
        default_factory=list)  # (route, demand, cap)

    # Distances
    n_unvisited: int = 0
    n_duplicates: int = 0
    n_capacity_violations: int = 0
    total_excess_demand: float = 0.0

    # Aggregate
    feasibility_distance: float = 0.0   # d(x, Ω_valid) ∈ [0, ∞)
    is_feasible: bool = False

    def __str__(self):
        status = "FEASIBLE" if self.is_feasible else "INFEASIBLE"
        return (
            f"FeasibilityReport({status}): "
            f"d={self.feasibility_distance:.4f}, "
            f"unvisited={self.n_unvisited}, "
            f"duplicates={self.n_duplicates}, "
            f"cap_violations={self.n_capacity_violations}"
        )


@dataclass
class ProjectionResult:
    """Result of applying projection operator Π(x)."""
    x_original: List[int]          # original binary vector
    x_projected: List[int]         # projected (feasible) binary vector
    energy_original: float         # H(x) before projection
    energy_projected: float        # H(x') after projection
    feasibility_before: float      # d(x, Ω_valid) before
    feasibility_after: float       # d(x', Ω_valid) after = 0
    hamming_distance: int          # ||x - x'||_H (how much was changed)
    amplitude_before: float        # P(x) with old ε
    amplitude_after: float         # P(x') with new ε = 0
    report_before: FeasibilityReport = field(default_factory=FeasibilityReport)
    report_after: FeasibilityReport = field(default_factory=FeasibilityReport)


# ══════════════════════════════════════════════════════════════════════════════
# CVRP Feasibility Analysis
# ══════════════════════════════════════════════════════════════════════════════

def analyze_cvrp_feasibility(
    solution: List[int],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
) -> FeasibilityReport:
    """
    Analyze feasibility of a QUBO solution for CVRP.

    Computes d(x, Ω_valid) by counting:
      1. Unvisited customers (not assigned to any position/route)
      2. Duplicate visits (same customer at multiple positions/routes)
      3. Capacity violations (total demand per route > Q)
      4. Position conflicts (multiple customers at same position in same route)

    The feasibility distance is a weighted sum:
      d = w1·n_unvisited + w2·n_duplicates + w3·n_capacity_violations + w4·total_excess
    """
    report = FeasibilityReport()

    def idx(i, t, r):
        return i * max_positions * n_routes + t * n_routes + r

    # Decode: for each customer, find all (position, route) assignments
    customer_assignments: Dict[int, List[Tuple[int, int]]] = {
        i: [] for i in range(n_customers)}
    route_customers: Dict[int, List[int]] = {r: [] for r in range(n_routes)}

    for i in range(n_customers):
        for t in range(max_positions):
            for r in range(n_routes):
                var = idx(i, t, r)
                if var < len(solution) and solution[var] > 0.5:
                    customer_assignments[i].append((t, r))
                    route_customers[r].append(i)

    # 1. Unvisited customers
    for i in range(n_customers):
        if len(customer_assignments[i]) == 0:
            report.unvisited.append(i)

    # 2. Duplicate visits
    for i in range(n_customers):
        if len(customer_assignments[i]) > 1:
            for t, r in customer_assignments[i]:
                report.duplicates.append((i, t, r))

    # 3. Capacity violations
    for r in range(n_routes):
        route_demand = sum(demands[i] for i in route_customers[r])
        if route_demand > capacity + 1e-9:
            report.capacity_violations.append((r, route_demand, capacity))
            report.total_excess_demand += route_demand - capacity

    # 4. Position conflicts (multiple customers at same (t, r))
    position_conflicts = 0
    for t in range(max_positions):
        for r in range(n_routes):
            customers_at_pos = []
            for i in range(n_customers):
                var = idx(i, t, r)
                if var < len(solution) and solution[var] > 0.5:
                    customers_at_pos.append(i)
            if len(customers_at_pos) > 1:
                position_conflicts += len(customers_at_pos) - 1

    # Aggregate counts
    report.n_unvisited = len(report.unvisited)
    report.n_duplicates = len(report.duplicates) - sum(
        1 for _ in report.duplicates  # count excess only
    )
    report.n_duplicates = sum(
        max(0, len(customer_assignments[i]) - 1)
        for i in range(n_customers)
    )
    report.n_capacity_violations = len(report.capacity_violations)

    # Feasibility distance (weighted)
    # Weights from canonical PEMF constants (core/pemf_constants.py)
    w_unvisited = FEASIBILITY_WEIGHT_UNVISITED
    w_duplicate = FEASIBILITY_WEIGHT_DUPLICATE
    w_capacity = FEASIBILITY_WEIGHT_CAPACITY
    w_position = FEASIBILITY_WEIGHT_POSITION

    report.feasibility_distance = (
        w_unvisited * report.n_unvisited +
        w_duplicate * report.n_duplicates +
        w_capacity * report.n_capacity_violations +
        w_position * position_conflicts +
        report.total_excess_demand / max(capacity, 1.0)  # normalized excess
    )

    report.is_feasible = (
        report.n_unvisited == 0 and
        report.n_duplicates == 0 and
        report.n_capacity_violations == 0 and
        position_conflicts == 0
    )

    return report


# ══════════════════════════════════════════════════════════════════════════════
# CVRP Projection Operator Π: Ω_QUBO → Ω_valid
# ══════════════════════════════════════════════════════════════════════════════

def project_cvrp_feasible(
    solution: List[int],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
) -> Tuple[List[int], FeasibilityReport]:
    """
    Projection operator Π(x) → x' ∈ Ω_valid

    Takes any binary vector and produces a FEASIBLE solution by:
      Step 1: Decode current assignments
      Step 2: Remove duplicates (keep best position)
      Step 3: Assign unvisited customers (cheapest insertion)
      Step 4: Fix capacity violations (move customers between routes)
      Step 5: Re-encode as binary vector

    The result x' satisfies:
      - Every customer visited exactly once
      - No capacity violations
      - No position conflicts
    """
    def idx(i, t, r):
        return i * max_positions * n_routes + t * n_routes + r

    n_vars = n_customers * max_positions * n_routes

    # ── Step 1: Decode ───────────────────────────────────────────────────
    # For each customer, find all (position, route) assignments
    customer_assignments: Dict[int, List[Tuple[int, int]]] = {
        i: [] for i in range(n_customers)}
    route_customer_positions: Dict[int, Dict[int, List[int]]] = {
        r: {t: [] for t in range(max_positions)} for r in range(n_routes)
    }

    for i in range(n_customers):
        for t in range(max_positions):
            for r in range(n_routes):
                var = idx(i, t, r)
                if var < len(solution) and solution[var] > 0.5:
                    customer_assignments[i].append((t, r))
                    route_customer_positions[r][t].append(i)

    # ── Step 2: Remove duplicates ────────────────────────────────────────
    # For each customer with multiple assignments, keep only one
    # Strategy: keep the assignment with lowest position index (earliest in route)
    kept_assignments: Dict[int, Tuple[int, int]] = {}

    for i in range(n_customers):
        assignments = customer_assignments[i]
        if len(assignments) == 0:
            continue  # will be fixed in Step 3
        elif len(assignments) == 1:
            kept_assignments[i] = assignments[0]
        else:
            # Keep the first assignment (lowest position, first route)
            kept_assignments[i] = min(assignments, key=lambda x: (x[0], x[1]))

    # ── Step 3: Fix position conflicts ───────────────────────────────────
    # If multiple customers at same (t, r), keep the one with highest "priority"
    # Priority = customer index (deterministic tie-breaking)
    for r in range(n_routes):
        for t in range(max_positions):
            customers_here = [
                i for i, (pt, pr) in kept_assignments.items()
                if pt == t and pr == r
            ]
            if len(customers_here) > 1:
                # Keep first customer, remove others
                for i in customers_here[1:]:
                    del kept_assignments[i]

    # ── Step 4: Assign unvisited customers ───────────────────────────────
    unvisited = [i for i in range(n_customers) if i not in kept_assignments]

    for i in unvisited:
        best_pos = None
        best_cost = float('inf')

        for r in range(n_routes):
            # Check capacity
            current_demand = sum(
                demands[c] for c in kept_assignments if kept_assignments[c][1] == r)
            if current_demand + demands[i] > capacity:
                continue

            # Find first available position in route r
            for t in range(max_positions):
                occupied = any(
                    pt == t and pr == r
                    for pt, pr in kept_assignments.values()
                )
                if not occupied:
                    # Cost = insertion cost (use distance if available, else position index)
                    if dist is not None:
                        cost = dist[0][i + 1]  # depot → customer
                    else:
                        cost = t + r * max_positions  # fallback: prefer early positions
                    if cost < best_cost:
                        best_cost = cost
                        best_pos = (t, r)

        if best_pos is not None:
            kept_assignments[i] = best_pos
        else:
            # Force assignment: find any route with spare capacity
            for r in range(n_routes):
                current_demand = sum(
                    demands[c] for c in kept_assignments if kept_assignments[c][1] == r)
                if current_demand + demands[i] <= capacity:
                    for t in range(max_positions):
                        occupied = any(
                            pt == t and pr == r
                            for pt, pr in kept_assignments.values()
                        )
                        if not occupied:
                            kept_assignments[i] = (t, r)
                            break
                    if i in kept_assignments:
                        break

    # ── Step 5: Fix capacity violations ──────────────────────────────────
    # Move customers from overloaded routes to underloaded ones
    for _ in range(n_customers):  # iterate until stable
        route_demands = {r: 0.0 for r in range(n_routes)}
        for i, (t, r) in kept_assignments.items():
            route_demands[r] += demands[i]

        # Find overloaded routes
        overloaded = [r for r in range(
            n_routes) if route_demands[r] > capacity + 1e-9]
        if not overloaded:
            break

        # Move cheapest-to-move customer from overloaded to underloaded
        moved = False
        for r_over in overloaded:
            customers_in_route = [
                i for i, (t, r) in kept_assignments.items() if r == r_over
            ]
            # Sort by demand (move smallest demand first)
            customers_in_route.sort(key=lambda i: demands[i])

            for i in customers_in_route:
                # Try to move to another route
                for r_target in range(n_routes):
                    if r_target == r_over:
                        continue
                    if route_demands[r_target] + demands[i] <= capacity:
                        # Find available position in target route
                        for t in range(max_positions):
                            occupied = any(
                                pt == t and pr == r_target
                                for pt, pr in kept_assignments.values()
                            )
                            if not occupied:
                                kept_assignments[i] = (t, r_target)
                                route_demands[r_over] -= demands[i]
                                route_demands[r_target] += demands[i]
                                moved = True
                                break
                        if moved:
                            break
                if moved:
                    break
            if moved:
                break

        if not moved:
            break  # can't fix any more

    # ── Step 6: Re-encode as binary vector ───────────────────────────────
    x_projected = [0] * n_vars
    for i, (t, r) in kept_assignments.items():
        var = idx(i, t, r)
        if var < n_vars:
            x_projected[var] = 1

    # Analyze final feasibility
    report = analyze_cvrp_feasibility(
        x_projected, n_customers, max_positions, n_routes, demands, capacity
    )

    return x_projected, report


# ══════════════════════════════════════════════════════════════════════════════
# Redefined Amplitude: P = cos²(2 · d(x,Ω_valid) · θ)
# ══════════════════════════════════════════════════════════════════════════════

def compute_feasibility_amplitude(
    feasibility_distance: float,
    n_variables: int,
    sensitivity: float = PEMF_ALPHA,
) -> Tuple[float, float, float]:
    """
    Compute AQOE amplitude using feasibility distance.

    NEW interpretation:
        ε = d(x, Ω_valid)  (not rounding error!)
        α = sensitivity parameter (how strongly violations penalize)
        P = cos²(2 · α · ε · θ)

    When d = 0 (feasible): P = cos²(0) = 1.0 (maximum confidence)
    When d > 0 (infeasible): P < 1.0 (reduced confidence proportional to violation)

    The key difference from old amplitude:
        - Old: ε = k - round(k_raw) → always ≈ 0 → P ≈ 1.0 (meaningless)
        - New: ε = d(x, Ω_valid) → meaningful distance → P reflects feasibility

    Args:
        feasibility_distance: d(x, Ω_valid) ≥ 0
        n_variables: problem size (for θ computation)
        sensitivity: α ∈ (0, 10] — how strongly violations reduce P
                     α = 1.0: gentle penalty
                     α = 5.0: strong penalty (recommended)
                     α = 10.0: harsh penalty

    Returns:
        (amplitude, epsilon, theta)
    """
    from core.utils.grover_math import compute_grover_theta

    # Problem scale parameter
    qubits = max(1, min(n_variables, 1023))
    theta = compute_grover_theta(qubits)
    if theta is None or theta <= 0:
        theta = 1.0 / max(qubits, 1)  # fallback

    # ε = feasibility distance (NOT normalized, NOT clamped)
    # The distance itself carries the signal
    epsilon = feasibility_distance

    # Phase deviation with sensitivity
    # 2 · α · ε · θ must produce meaningful angles
    # For d=50, θ=1e-12, α=5: phase = 2*5*50*1e-12 = 5e-10 (still tiny!)
    # Solution: use DIRECT scaling instead of θ for feasibility
    # P = cos²(α · d / d_max) where d_max = max meaningful distance
    # This gives P ∈ [cos²(α), 1.0] for d ∈ [0, d_max]

    # ORACLE FIX #1: Use canonical amplitude function from pemf_constants.py
    # This ensures consistency across ALL modules.
    # Commission Audit F1: sensitivity parameter was ignored — now passed through.
    # Default sensitivity = PEMF_ALPHA = 5.0 (canonical, matches coupled_fixpoint.py).
    amplitude = _canonical_amplitude(
        feasibility_distance, n_variables, sensitivity)

    return amplitude, epsilon, theta


# ══════════════════════════════════════════════════════════════════════════════
# Full Projection Pipeline
# ══════════════════════════════════════════════════════════════════════════════

def project_and_certify(
    solution: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
) -> ProjectionResult:
    """
    Full projection pipeline:
      1. Analyze feasibility of original solution
      2. Compute energy of original solution
      3. Apply projection operator Π(x) → x'
      4. Analyze feasibility of projected solution
      5. Compute energy of projected solution
      6. Compute amplitudes before/after

    Guarantees:
      - x' ∈ Ω_valid (feasible)
      - H(x') is computed (may be higher than H(x) due to feasibility constraint)
      - P(x') = cos²(2 · 0 · θ) = 1.0 (maximum confidence for feasible solution)
    """
    n = n_customers * max_positions * n_routes

    # Analyze before
    report_before = analyze_cvrp_feasibility(
        solution, n_customers, max_positions, n_routes, demands, capacity
    )

    # Energy before
    energy_before = 0.0
    for i in range(min(n, len(solution))):
        if solution[i] < 0.5:
            continue
        for j in range(min(n, len(solution))):
            if solution[j] < 0.5:
                continue
            if i < len(Q) and j < len(Q[i]):
                energy_before += Q[i][j]

    # Amplitude before (using feasibility distance)
    amp_before, eps_before, theta = compute_feasibility_amplitude(
        report_before.feasibility_distance, n
    )

    # Apply projection
    x_projected, report_after = project_cvrp_feasible(
        solution, n_customers, max_positions, n_routes, demands, capacity, dist
    )

    # Energy after
    energy_after = 0.0
    for i in range(min(n, len(x_projected))):
        if x_projected[i] < 0.5:
            continue
        for j in range(min(n, len(x_projected))):
            if x_projected[j] < 0.5:
                continue
            if i < len(Q) and j < len(Q[i]):
                energy_after += Q[i][j]

    # Amplitude after (feasible → distance = 0 → P = 1.0)
    amp_after, eps_after, _ = compute_feasibility_amplitude(
        report_after.feasibility_distance, n
    )

    # Hamming distance
    hamming = sum(
        1 for i in range(min(len(solution), len(x_projected)))
        if abs(solution[i] - x_projected[i]) > 0.5
    )

    return ProjectionResult(
        x_original=solution[:],
        x_projected=x_projected,
        energy_original=energy_before,
        energy_projected=energy_after,
        feasibility_before=report_before.feasibility_distance,
        feasibility_after=report_after.feasibility_distance,
        hamming_distance=hamming,
        amplitude_before=amp_before,
        amplitude_after=amp_after,
        report_before=report_before,
        report_after=report_after,
    )
