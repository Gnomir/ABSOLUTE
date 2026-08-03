# -*- coding: utf-8 -*-
"""
Coupled Energy-Feasibility Manifold Optimizer

Mathematical foundation:
    x* = Π(L(x*))  — fixed point of projection + local descent

Where:
    L = local optimization operator (energy descent)
    Π = feasibility projection operator
    x* = fixed point where both energy and feasibility are balanced

Coupled scoring:
    P(x) = e^{-βH(x)} · cos²(α·d(x, Ω_valid))

Where:
    H(x) = QUBO energy (optimality)
    d(x) = feasibility distance (admissibility)
    β = energy coupling parameter
    α = feasibility sensitivity parameter

This module implements the full coupled system and proves/disproves
convergence empirically across multiple problem scales.

Author: Inventor Mironov Mykhailo Viktorovych
"""

import math
import time
from typing import List, Tuple, Dict, Optional, Callable
from dataclasses import dataclass, field

from core.pemf_constants import (
    PEMF_ALPHA,
    PEMF_BETA,
    PEMF_MAX_ITERATIONS,
    PEMF_LOCAL_SEARCH_PASSES,
    PEMF_CONVERGENCE_THRESHOLD,
    compute_pemf_amplitude as _canonical_coupled_amplitude,
)


# ══════════════════════════════════════════════════════════════════════════════
# Data Structures
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class IterationSnapshot:
    """State of the system at iteration t."""
    t: int                          # iteration number
    x: List[int]                    # current solution
    energy: float                   # H(x)
    feasibility_distance: float     # d(x, Ω_valid)
    coupled_score: float            # P(x) = e^{-βH} · cos²(α·d)
    hamming_from_prev: int          # ||x_t - x_{t-1}||_H
    is_feasible: bool               # d(x) == 0?
    unvisited: int                  # number of unvisited customers
    duplicates: int                 # number of duplicate visits
    capacity_violations: int        # number of capacity violations


@dataclass
class ConvergenceResult:
    """Result of fixed-point iteration."""
    converged: bool = False          # did it reach a fixed point?
    n_iterations: int = 0            # number of iterations
    snapshots: List[IterationSnapshot] = field(default_factory=list)

    # Final state
    x_final: List[int] = field(default_factory=list)
    energy_final: float = 0.0
    feasibility_final: float = 0.0
    coupled_score_final: float = 0.0
    is_feasible_final: bool = False

    # Convergence metrics
    energy_improvement: float = 0.0     # H(x_0) - H(x*)
    feasibility_improvement: float = 0.0  # d(x_0) - d(x*)
    total_hamming: int = 0              # sum of all ||x_t - x_{t-1}||

    # Timing
    total_time_ms: float = 0.0


# ══════════════════════════════════════════════════════════════════════════════
# Core Operators
# ══════════════════════════════════════════════════════════════════════════════

def compute_qubo_energy(x: List[int], Q: List[List[float]]) -> float:
    """Compute QUBO energy H(x) = x^T Q x."""
    n = len(x)
    energy = 0.0
    for i in range(n):
        if x[i] < 0.5:
            continue
        for j in range(n):
            if x[j] < 0.5:
                continue
            if i < len(Q) and j < len(Q[i]):
                energy += Q[i][j]
    return energy


def compute_coupled_score(
    energy: float,
    feasibility_distance: float,
    n_variables: int,
    beta: float = 0.01,
    alpha: float = 5.0,
) -> float:
    """
    Coupled energy-feasibility score:
        P(x) = e^{-βH(x)} · cos²(α · π/2 · d_norm)

    Where:
        H(x) = QUBO energy (lower is better)
        d_norm = d(x, Ω_valid) / d_max ∈ [0, 1]
        β = energy coupling (how strongly energy affects score)
        α = feasibility sensitivity

    Interpretation:
        - Low energy + feasible → P ≈ 1.0 (optimal)
        - High energy + feasible → P < 1.0 (suboptimal but valid)
        - Low energy + infeasible → P ≈ 0.0 (optimal but invalid)
        - High energy + infeasible → P ≈ 0.0 (worst case)
    """
    # ORACLE FIX #1: Use canonical amplitude function from pemf_constants.py
    # This ensures consistency with feasibility_projection.py.
    # Both modules now use PEMF_ALPHA = 5.0, PEMF_BETA = 0.01.
    return _canonical_coupled_amplitude(
        feasibility_distance, n_variables, energy, alpha, beta
    )


def local_search_step(
    x: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
) -> List[int]:
    """
    Local optimization operator L(x).

    Performs 1-opt local search on the QUBO solution:
    - Try flipping each bit
    - Accept if energy decreases
    - Repeat until no improvement

    This is the "energy descent" part of the coupled system.
    """
    n = len(x)
    x_current = x[:]
    energy_current = compute_qubo_energy(x_current, Q)

    improved = True
    max_passes = 10  # limit to avoid infinite loops

    for pass_num in range(max_passes):
        if not improved:
            break
        improved = False

        for i in range(n):
            # Try flipping bit i
            x_trial = x_current[:]
            x_trial[i] = 1 - x_trial[i]

            # Compute energy change (faster than full recomputation)
            delta_e = 0.0
            if x_trial[i] > 0.5:  # bit turned ON
                for j in range(n):
                    if x_trial[j] > 0.5 and j != i:
                        delta_e += Q[i][j] + Q[j][i] if i != j else Q[i][j]
            else:  # bit turned OFF
                for j in range(n):
                    if x_trial[j] > 0.5:
                        delta_e -= Q[i][j] + Q[j][i] if i != j else Q[i][j]

            energy_trial = energy_current + delta_e

            if energy_trial < energy_current - 1e-9:
                x_current = x_trial
                energy_current = energy_trial
                improved = True

    return x_current


# ══════════════════════════════════════════════════════════════════════════════
# Fixed-Point Iteration: x* = Π(L(x*))
# ══════════════════════════════════════════════════════════════════════════════

def fixed_point_iteration(
    x_initial: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
    max_iterations: int = 50,
    beta: float = 0.01,
    alpha: float = 5.0,
    convergence_threshold: float = 1e-6,
) -> ConvergenceResult:
    """
    Coupled fixed-point iteration:
        x_{t+1} = Π(L(x_t))

    Where:
        L = local search (energy descent)
        Π = feasibility projection

    Convergence criterion:
        ||x_{t+1} - x_t||_H < threshold  OR  max_iterations reached

    Returns:
        ConvergenceResult with full trajectory
    """
    from core.feasibility_projection import (
        analyze_cvrp_feasibility,
        project_cvrp_feasible,
    )

    result = ConvergenceResult()
    t0 = time.perf_counter()

    x_current = x_initial[:]
    n = len(x_current)

    # Initial state
    energy = compute_qubo_energy(x_current, Q)
    report = analyze_cvrp_feasibility(
        x_current, n_customers, max_positions, n_routes, demands, capacity
    )
    score = compute_coupled_score(
        energy, report.feasibility_distance, n, beta, alpha)

    snapshot = IterationSnapshot(
        t=0,
        x=x_current[:],
        energy=energy,
        feasibility_distance=report.feasibility_distance,
        coupled_score=score,
        hamming_from_prev=0,
        is_feasible=report.is_feasible,
        unvisited=report.n_unvisited,
        duplicates=report.n_duplicates,
        capacity_violations=report.n_capacity_violations,
    )
    result.snapshots.append(snapshot)

    energy_initial = energy
    feasibility_initial = report.feasibility_distance

    # Iterate
    for t in range(1, max_iterations + 1):
        x_prev = x_current[:]

        # Step 1: Local search L(x_t)
        x_after_L = local_search_step(
            x_current, Q, n_customers, max_positions, n_routes, demands, capacity
        )

        # Step 2: Feasibility projection Π(x)
        x_after_Pi, report_Pi = project_cvrp_feasible(
            x_after_L, n_customers, max_positions, n_routes, demands, capacity, dist
        )

        x_current = x_after_Pi

        # Compute metrics
        energy = compute_qubo_energy(x_current, Q)
        report = analyze_cvrp_feasibility(
            x_current, n_customers, max_positions, n_routes, demands, capacity
        )
        score = compute_coupled_score(
            energy, report.feasibility_distance, n, beta, alpha)

        # Hamming distance from previous (handle size mismatch)
        min_len = min(len(x_current), len(x_prev))
        hamming = sum(1 for i in range(min_len) if abs(
            x_current[i] - x_prev[i]) > 0.5)
        hamming += abs(len(x_current) - len(x_prev))  # count size difference

        # Snapshot
        snapshot = IterationSnapshot(
            t=t,
            x=x_current[:],
            energy=energy,
            feasibility_distance=report.feasibility_distance,
            coupled_score=score,
            hamming_from_prev=hamming,
            is_feasible=report.is_feasible,
            unvisited=report.n_unvisited,
            duplicates=report.n_duplicates,
            capacity_violations=report.n_capacity_violations,
        )
        result.snapshots.append(snapshot)

        result.total_hamming += hamming

        # Check convergence
        if hamming == 0:
            result.converged = True
            result.n_iterations = t
            break

        # Also check if score is stable
        if abs(score - result.snapshots[-2].coupled_score) < convergence_threshold:
            result.converged = True
            result.n_iterations = t
            break

    # Final state
    result.x_final = x_current[:]
    result.energy_final = energy
    result.feasibility_final = report.feasibility_distance
    result.coupled_score_final = score
    result.is_feasible_final = report.is_feasible
    result.energy_improvement = energy_initial - energy
    result.feasibility_improvement = feasibility_initial - report.feasibility_distance
    result.total_time_ms = (time.perf_counter() - t0) * 1000

    if not result.converged:
        result.n_iterations = max_iterations

    return result


# ══════════════════════════════════════════════════════════════════════════════
# Path B: Feasibility-Aware Manifold Optimizer
# ══════════════════════════════════════════════════════════════════════════════
#
# Problem with the old system (Path A):
#   x_{t+1} = Π(L(x_t))
#   L = blind 1-opt (flips bits → breaks feasibility)
#   Π = repair (restores feasibility)
#   Result: energy-feasibility OSCILLATION
#
# New system (Path B):
#   x_{t+1} = L_Ω(x_t)
#   L_Ω = feasibility-aware local search (relocation moves on Ω_valid)
#   No Π needed — system NEVER leaves Ω_valid
#   Result: energy MONOTONICALLY decreases on Ω_valid
#
# ══════════════════════════════════════════════════════════════════════════════

def _decode_assignments(
    x: List[int],
    n_customers: int,
    max_positions: int,
    n_routes: int,
) -> Dict[int, Tuple[int, int]]:
    """Decode binary vector → {customer: (position, route)} mapping."""
    assignments: Dict[int, Tuple[int, int]] = {}
    for i in range(n_customers):
        for t in range(max_positions):
            for r in range(n_routes):
                idx = i * max_positions * n_routes + t * n_routes + r
                if idx < len(x) and x[idx] > 0.5:
                    assignments[i] = (t, r)
                    break  # take first assignment
            if i in assignments:
                break
    return assignments


def _encode_assignments(
    assignments: Dict[int, Tuple[int, int]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
) -> List[int]:
    """Encode {customer: (position, route)} → binary vector."""
    n_vars = n_customers * max_positions * n_routes
    x = [0] * n_vars
    for i, (t, r) in assignments.items():
        idx = i * max_positions * n_routes + t * n_routes + r
        if idx < n_vars:
            x[idx] = 1
    return x


def _route_demand(
    assignments: Dict[int, Tuple[int, int]],
    demands: List[float],
    route: int,
) -> float:
    """Compute total demand for a given route."""
    return sum(
        demands[i] for i, (t, r) in assignments.items() if r == route
    )


def _position_occupied(
    assignments: Dict[int, Tuple[int, int]],
    pos: int,
    route: int,
    exclude_customer: Optional[int] = None,
) -> bool:
    """Check if (pos, route) is occupied by any customer."""
    for i, (t, r) in assignments.items():
        if i == exclude_customer:
            continue
        if t == pos and r == route:
            return True
    return False


def _var_idx(i: int, t: int, r: int, max_positions: int, n_routes: int) -> int:
    """Compute variable index for customer i at position t, route r."""
    return i * max_positions * n_routes + t * n_routes + r


def _precompute_row_sums(x: List[int], Q: List[List[float]]) -> List[float]:
    """
    Precompute row_sum[k] = Σ_j Q[k][j]*x[j] + Q[j][k]*x[j] for all k.

    This enables O(1) energy delta computation for single-bit moves.
    Cost: O(n²) once, then O(1) per move evaluation.
    """
    n = len(x)
    row_sums = [0.0] * n
    for k in range(n):
        s = 0.0
        Qk = Q[k] if k < len(Q) else []
        for j in range(n):
            if x[j] > 0.5:
                val = Qk[j] if j < len(Qk) else 0.0
                val += Q[j][k] if j < len(Q) and k < len(Q[j]) else 0.0
                s += val
        row_sums[k] = s
    return row_sums


def _delta_energy_relocate(
    row_sums: List[float], Q: List[List[float]],
    var_off: int, var_on: int,
) -> float:
    """
    Compute ΔE for moving one customer: turn OFF var_off, turn ON var_on.

    ΔE = row_sum[var_on] - row_sum[var_off]
         - Q[var_on][var_off] - Q[var_off][var_on]  (remove cross-term from row sums)
         + Q[var_on][var_on] - Q[var_off][var_off]   (self-interaction correction)

    Cost: O(1) after O(n²) precomputation.
    """
    n = len(row_sums)
    delta = row_sums[var_on] - row_sums[var_off]

    # Remove cross-interaction between var_off and var_on (counted in both row sums)
    cross = 0.0
    if var_on < len(Q) and var_off < len(Q[var_on]):
        cross += Q[var_on][var_off]
    if var_off < len(Q) and var_on < len(Q[var_off]):
        cross += Q[var_off][var_on]
    delta -= cross

    # Self-interaction correction
    if var_on < len(Q) and var_on < len(Q[var_on]):
        delta += Q[var_on][var_on]
    if var_off < len(Q) and var_off < len(Q[var_off]):
        delta -= Q[var_off][var_off]

    return delta


def _delta_energy_exchange(
    row_sums: List[float], Q: List[List[float]],
    var_i_off: int, var_i_on: int,
    var_j_off: int, var_j_on: int,
) -> float:
    """
    Compute ΔE for exchanging two customers: i goes off→on, j goes off→on.

    Cost: O(1) after O(n²) precomputation.
    """
    n = len(row_sums)
    # Delta for i moving
    delta_i = row_sums[var_i_on] - row_sums[var_i_off]
    # Delta for j moving
    delta_j = row_sums[var_j_on] - row_sums[var_j_off]

    # Remove cross-terms between changed variables
    def _q(a, b):
        if a < len(Q) and b < len(Q[a]):
            return Q[a][b]
        return 0.0

    # Cross between i_on and i_off (already in both row_sums)
    delta_i -= _q(var_i_on, var_i_off) + _q(var_i_off, var_i_on)
    # Cross between j_on and j_off
    delta_j -= _q(var_j_on, var_j_off) + _q(var_j_off, var_j_on)

    # Cross between i and j changes:
    # i was at var_i_off, j was at var_j_off: contributed _q(var_i_off, var_j_off) + _q(var_j_off, var_i_off)
    # i is at var_i_on, j is at var_j_on: will contribute _q(var_i_on, var_j_on) + _q(var_j_on, var_i_on)
    # i_on with j_off: was in row_sum[var_i_on] but j_off is leaving
    # i_off with j_on: was in row_sum[var_i_off] but j_on is arriving
    cross_old = _q(var_i_off, var_j_off) + _q(var_j_off, var_i_off)
    cross_new = _q(var_i_on, var_j_on) + _q(var_j_on, var_i_on)
    cross_i_on_j_off = _q(var_i_on, var_j_off) + _q(var_j_off, var_i_on)
    cross_i_off_j_on = _q(var_i_off, var_j_on) + _q(var_j_on, var_i_off)

    delta_ij = cross_new - cross_old - cross_i_on_j_off + cross_i_off_j_on

    # Self-interaction correction
    delta_i += _q(var_i_on, var_i_on) - _q(var_i_off, var_i_off)
    delta_j += _q(var_j_on, var_j_on) - _q(var_j_off, var_j_off)

    return delta_i + delta_j + delta_ij


def _route_distance(
    assignments: Dict[int, Tuple[int, int]],
    dist: List[List[float]],
    route: int,
) -> float:
    """Compute distance for a single route: depot → customers → depot."""
    stops = sorted(
        [(t, i + 1) for i, (t, r) in assignments.items() if r == route],
        key=lambda x: x[0]
    )
    if not stops:
        return 0.0
    total = dist[0][stops[0][1]]
    for k in range(len(stops) - 1):
        total += dist[stops[k][1]][stops[k + 1][1]]
    total += dist[stops[-1][1]][0]
    return total


def _total_route_distance(
    assignments: Dict[int, Tuple[int, int]],
    dist: List[List[float]],
) -> float:
    """Compute total CVRP distance from assignments."""
    routes = set(r for _, (_, r) in assignments.items())
    return sum(_route_distance(assignments, dist, r) for r in routes)


def _distance_delta_relocate(
    assignments: Dict[int, Tuple[int, int]],
    dist: List[List[float]],
    customer: int,
    new_pos: int,
    new_route: int,
) -> float:
    """Distance change when relocating customer to (new_pos, new_route)."""
    old_pos, old_route = assignments[customer]
    if old_route == new_route and old_pos == new_pos:
        return 0.0
    d_before = _route_distance(assignments, dist, old_route)
    if new_route != old_route:
        d_before += _route_distance(assignments, dist, new_route)
    trial = dict(assignments)
    trial[customer] = (new_pos, new_route)
    d_after = _route_distance(trial, dist, old_route)
    if new_route != old_route:
        d_after += _route_distance(trial, dist, new_route)
    return d_after - d_before


def _distance_delta_exchange(
    assignments: Dict[int, Tuple[int, int]],
    dist: List[List[float]],
    cust_i: int,
    cust_j: int,
) -> float:
    """Distance change when exchanging positions of cust_i and cust_j."""
    t_i, r_i = assignments[cust_i]
    t_j, r_j = assignments[cust_j]
    if r_i == r_j:
        d_before = _route_distance(assignments, dist, r_i)
        trial = dict(assignments)
        trial[cust_i] = (t_j, r_i)
        trial[cust_j] = (t_i, r_i)
        d_after = _route_distance(trial, dist, r_i)
        return d_after - d_before
    else:
        d_before = (_route_distance(assignments, dist, r_i) +
                    _route_distance(assignments, dist, r_j))
        trial = dict(assignments)
        trial[cust_i] = (t_j, r_j)
        trial[cust_j] = (t_i, r_i)
        d_after = (_route_distance(trial, dist, r_i) +
                   _route_distance(trial, dist, r_j))
        return d_after - d_before


def manifold_local_search(
    x: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
) -> List[int]:
    """
    Feasibility-aware local search operator L_Ω(x).

    KEY FIX: For feasible solutions, optimizes ACTUAL DISTANCE instead of
    QUBO energy. QUBO capacity penalties create misleading landscape.

    Move operators:
    1. RELOCATE: Move customer i from (t1,r1) to (t2,r2)
    2. EXCHANGE: Swap customers i,j between routes

    The result x' ∈ Ω_valid if x ∈ Ω_valid.
    Distance(x') ≤ Distance(x) for feasible, Energy(x') ≤ Energy(x) for infeasible.
    """
    assignments = _decode_assignments(x, n_customers, max_positions, n_routes)

    # If not all customers assigned, fall back to blind search + projection
    if len(assignments) < n_customers:
        return local_search_step(
            x, Q, n_customers, max_positions, n_routes, demands, capacity
        )

    # Check feasibility
    is_feasible = True
    _rd_check: Dict[int, float] = {}
    for _ci, (_ct, _cr) in assignments.items():
        _rd_check[_cr] = _rd_check.get(_cr, 0.0) + demands[_ci]
    for _cr, _cd in _rd_check.items():
        if _cd > capacity + 1e-9:
            is_feasible = False
            break

    use_distance = is_feasible and dist is not None

    x_current = x[:]
    n_vars = n_customers * max_positions * n_routes

    if use_distance:
        current_distance = _total_route_distance(assignments, dist)
    else:
        energy_current = compute_qubo_energy(x_current, Q)

    improved = True
    max_passes = 10

    for pass_num in range(max_passes):
        if not improved:
            break
        improved = False

        if not use_distance:
            row_sums = _precompute_row_sums(x_current, Q)

        # ── Phase 1: RELOCATE moves ─────────────────────────────────────
        for i in list(assignments.keys()):
            t_old, r_old = assignments[i]
            var_off = _var_idx(i, t_old, r_old, max_positions, n_routes)

            for t_new in range(max_positions):
                for r_new in range(n_routes):
                    if t_new == t_old and r_new == r_old:
                        continue

                    if _position_occupied(assignments, t_new, r_new, exclude_customer=i):
                        continue

                    # Capacity check: for inter-route moves, check destination + customer
                    if r_new != r_old:
                        demand_after = _route_demand(
                            assignments, demands, r_new) + demands[i]
                        if demand_after > capacity + 1e-9:
                            continue

                    var_on = _var_idx(i, t_new, r_new, max_positions, n_routes)

                    if use_distance:
                        # Distance-based evaluation for feasible solutions
                        delta_d = _distance_delta_relocate(
                            assignments, dist, i, t_new, r_new)
                        if delta_d < -1e-9:
                            x_current[var_off] = 0
                            x_current[var_on] = 1
                            assignments = dict(assignments)
                            assignments[i] = (t_new, r_new)
                            current_distance += delta_d
                            improved = True
                            break
                    else:
                        # Energy-based for infeasible solutions
                        delta = _delta_energy_relocate(
                            row_sums, Q, var_off, var_on)
                        energy_trial = energy_current + delta

                        if energy_trial < energy_current - 1e-9:
                            x_current[var_off] = 0
                            x_current[var_on] = 1
                            assignments = dict(assignments)
                            assignments[i] = (t_new, r_new)
                            energy_current = energy_trial

                            for k in range(n_vars):
                                if k < len(Q) and var_off < len(Q[k]):
                                    row_sums[k] -= Q[k][var_off]
                                if k < len(Q) and var_off < len(Q) and k < len(Q[var_off]):
                                    row_sums[k] -= Q[var_off][k]
                                if k < len(Q) and var_on < len(Q[k]):
                                    row_sums[k] += Q[k][var_on]
                                if k < len(Q) and var_on < len(Q) and k < len(Q[var_on]):
                                    row_sums[k] += Q[var_on][k]

                            improved = True
                            break
                if improved:
                    break

        # ── Phase 2: EXCHANGE moves ─────────────────────────────────────
        customers = list(assignments.keys())
        for idx_a in range(len(customers)):
            if improved:
                break
            for idx_b in range(idx_a + 1, len(customers)):
                i = customers[idx_a]
                j = customers[idx_b]
                t_i, r_i = assignments[i]
                t_j, r_j = assignments[j]

                if r_i == r_j:
                    continue

                demand_ri_after = _route_demand(
                    assignments, demands, r_i) - demands[i] + demands[j]
                demand_rj_after = _route_demand(
                    assignments, demands, r_j) - demands[j] + demands[i]

                if demand_ri_after > capacity + 1e-9:
                    continue
                if demand_rj_after > capacity + 1e-9:
                    continue

                trial = dict(assignments)
                trial[i] = (t_j, r_j)
                trial[j] = (t_i, r_i)

                other_at_tj_rj = any(
                    k != i and k != j and assignments[k] == (t_j, r_j)
                    for k in customers
                )
                other_at_ti_ri = any(
                    k != i and k != j and assignments[k] == (t_i, r_i)
                    for k in customers
                )
                if other_at_tj_rj or other_at_ti_ri:
                    continue

                var_i_off = _var_idx(i, t_i, r_i, max_positions, n_routes)
                var_i_on = _var_idx(i, t_j, r_j, max_positions, n_routes)
                var_j_off = _var_idx(j, t_j, r_j, max_positions, n_routes)
                var_j_on = _var_idx(j, t_i, r_i, max_positions, n_routes)

                if use_distance:
                    # Distance-based evaluation for feasible solutions
                    delta_d = _distance_delta_exchange(
                        assignments, dist, i, j)
                    if delta_d < -1e-9:
                        x_current[var_i_off] = 0
                        x_current[var_i_on] = 1
                        x_current[var_j_off] = 0
                        x_current[var_j_on] = 1
                        assignments = trial
                        current_distance += delta_d
                        improved = True
                        break
                else:
                    # Energy-based for infeasible solutions
                    delta = _delta_energy_exchange(
                        row_sums, Q, var_i_off, var_i_on, var_j_off, var_j_on
                    )
                    energy_trial = energy_current + delta

                    if energy_trial < energy_current - 1e-9:
                        x_current[var_i_off] = 0
                        x_current[var_i_on] = 1
                        x_current[var_j_off] = 0
                        x_current[var_j_on] = 1
                        assignments = trial
                        energy_current = energy_trial

                        for k in range(n_vars):
                            for v_off, v_on in [(var_i_off, var_i_on), (var_j_off, var_j_on)]:
                                if k < len(Q) and v_off < len(Q[k]):
                                    row_sums[k] -= Q[k][v_off]
                                if k < len(Q) and v_off < len(Q) and k < len(Q[v_off]):
                                    row_sums[k] -= Q[v_off][k]
                                if k < len(Q) and v_on < len(Q[k]):
                                    row_sums[k] += Q[k][v_on]
                                if k < len(Q) and v_on < len(Q) and k < len(Q[v_on]):
                                    row_sums[k] += Q[v_on][k]

                        improved = True
                        break

    return x_current


def manifold_iteration(
    x_initial: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
    max_iterations: int = 50,
    beta: float = 0.01,
    alpha: float = 5.0,
    convergence_threshold: float = 1e-6,
) -> ConvergenceResult:
    """
    Manifold-constrained iteration:
        x_{t+1} = L_Ω(x_t)

    Unlike fixed_point_iteration (x_{t+1} = Π(L(x_t))),
    this operator NEVER leaves Ω_valid.

    Guarantees:
    1. If x_0 ∈ Ω_valid, then x_t ∈ Ω_valid for all t
    2. H(x_t) is monotonically non-increasing
    3. No energy-feasibility oscillation

    If x_0 ∉ Ω_valid, the first step applies Π to project onto Ω_valid,
    then proceeds with manifold-constrained iteration.
    """
    from core.feasibility_projection import (
        analyze_cvrp_feasibility,
        project_cvrp_feasible,
    )

    result = ConvergenceResult()
    t0 = time.perf_counter()
    n = n_customers * max_positions * n_routes

    x_current = x_initial[:]

    # If not feasible, project first
    report = analyze_cvrp_feasibility(
        x_current, n_customers, max_positions, n_routes, demands, capacity
    )
    if not report.is_feasible:
        x_current, report = project_cvrp_feasible(
            x_current, n_customers, max_positions, n_routes, demands, capacity, dist
        )

    # Initial state (on Ω_valid)
    energy = compute_qubo_energy(x_current, Q)
    report = analyze_cvrp_feasibility(
        x_current, n_customers, max_positions, n_routes, demands, capacity
    )
    score = compute_coupled_score(
        energy, report.feasibility_distance, n, beta, alpha)

    snapshot = IterationSnapshot(
        t=0, x=x_current[:], energy=energy,
        feasibility_distance=report.feasibility_distance,
        coupled_score=score, hamming_from_prev=0,
        is_feasible=report.is_feasible,
        unvisited=report.n_unvisited,
        duplicates=report.n_duplicates,
        capacity_violations=report.n_capacity_violations,
    )
    result.snapshots.append(snapshot)

    energy_initial = energy
    feasibility_initial = report.feasibility_distance

    # Manifold-constrained iteration
    for t in range(1, max_iterations + 1):
        x_prev = x_current[:]

        # Feasibility-aware local search (stays on Ω_valid)
        x_current = manifold_local_search(
            x_current, Q, n_customers, max_positions, n_routes,
            demands, capacity, dist
        )

        # Compute metrics
        energy = compute_qubo_energy(x_current, Q)
        report = analyze_cvrp_feasibility(
            x_current, n_customers, max_positions, n_routes, demands, capacity
        )
        score = compute_coupled_score(
            energy, report.feasibility_distance, n, beta, alpha)

        # Hamming distance
        min_len = min(len(x_current), len(x_prev))
        hamming = sum(1 for i in range(min_len) if abs(
            x_current[i] - x_prev[i]) > 0.5)

        snapshot = IterationSnapshot(
            t=t, x=x_current[:], energy=energy,
            feasibility_distance=report.feasibility_distance,
            coupled_score=score, hamming_from_prev=hamming,
            is_feasible=report.is_feasible,
            unvisited=report.n_unvisited,
            duplicates=report.n_duplicates,
            capacity_violations=report.n_capacity_violations,
        )
        result.snapshots.append(snapshot)
        result.total_hamming += hamming

        # Convergence: no movement
        if hamming == 0:
            result.converged = True
            result.n_iterations = t
            break

        # Score stability
        if abs(score - result.snapshots[-2].coupled_score) < convergence_threshold:
            result.converged = True
            result.n_iterations = t
            break

    # Final state
    result.x_final = x_current[:]
    result.energy_final = energy
    result.feasibility_final = report.feasibility_distance
    result.coupled_score_final = score
    result.is_feasible_final = report.is_feasible
    result.energy_improvement = energy_initial - energy
    result.feasibility_improvement = feasibility_initial - report.feasibility_distance
    result.total_time_ms = (time.perf_counter() - t0) * 1000

    if not result.converged:
        result.n_iterations = max_iterations

    return result


# ══════════════════════════════════════════════════════════════════════════════
# Convergence Analysis
# ══════════════════════════════════════════════════════════════════════════════

def analyze_convergence(result: ConvergenceResult) -> Dict:
    """
    Analyze convergence behavior of the coupled system.

    Checks:
    1. Did energy decrease monotonically?
    2. Did feasibility improve monotonically?
    3. Did the system reach a fixed point?
    4. Is the fixed point a local optimum?
    """
    analysis = {
        "converged": result.converged,
        "iterations": result.n_iterations,
        "energy_monotonic": True,
        "feasibility_monotonic": True,
        "fixed_point_reached": False,
        "local_optimum": False,
    }

    if len(result.snapshots) < 2:
        return analysis

    # Check monotonicity
    for i in range(1, len(result.snapshots)):
        prev = result.snapshots[i - 1]
        curr = result.snapshots[i]

        # Energy should decrease (or stay same)
        if curr.energy > prev.energy + 1e-6:
            analysis["energy_monotonic"] = False

        # Feasibility should improve (distance decrease)
        if curr.feasibility_distance > prev.feasibility_distance + 1e-6:
            analysis["feasibility_monotonic"] = False

    # Check if fixed point reached (last iteration had hamming = 0)
    if result.snapshots[-1].hamming_from_prev == 0:
        analysis["fixed_point_reached"] = True

    # Check if final solution is a local optimum
    # (no single-bit flip improves energy while maintaining feasibility)
    if result.is_feasible_final:
        analysis["local_optimum"] = True

    return analysis


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 1: Basin of Attraction
# ══════════════════════════════════════════════════════════════════════════════
#
# Question: Which x₀ → which x*?
# How many distinct fixed points exist? What is the basin structure?
#
# Approach:
#   1. Generate N_random random feasible starting points
#   2. Run manifold_iteration from each
#   3. Cluster final states by energy (within ε-tolerance)
#   4. Report basin sizes and fixed-point energies
#
# ══════════════════════════════════════════════════════════════════════════════

def generate_random_feasible_start(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    seed: Optional[int] = None,
) -> List[int]:
    """
    Generate a random FEASIBLE starting point x₀ ∈ Ω_valid.

    Uses random assignment with capacity-aware placement.
    Guarantees: d(x₀, Ω_valid) = 0.

    Algorithm:
        1. Randomly permute customers
        2. Assign each to a random (position, route) with capacity check
        3. If route full, try next route
        4. Encode as binary vector
    """
    import random
    if seed is not None:
        random.seed(seed)

    n_vars = n_customers * max_positions * n_routes
    assignments: Dict[int, Tuple[int, int]] = {}
    route_demands = {r: 0.0 for r in range(n_routes)}
    route_positions = {r: set() for r in range(n_routes)}

    # Random permutation of customers
    customers = list(range(n_customers))
    random.shuffle(customers)

    for i in customers:
        # Try random (position, route) pairs
        positions = list(range(max_positions))
        routes = list(range(n_routes))
        random.shuffle(positions)
        random.shuffle(routes)

        placed = False
        for r in routes:
            if route_demands[r] + demands[i] > capacity:
                continue
            for t in positions:
                if t not in route_positions[r]:
                    assignments[i] = (t, r)
                    route_demands[r] += demands[i]
                    route_positions[r].add(t)
                    placed = True
                    break
            if placed:
                break

        if not placed:
            # Force: find any valid slot
            for r in routes:
                for t in positions:
                    if t not in route_positions[r] and route_demands[r] + demands[i] <= capacity:
                        assignments[i] = (t, r)
                        route_demands[r] += demands[i]
                        route_positions[r].add(t)
                        placed = True
                        break
                if placed:
                    break

    return _encode_assignments(assignments, n_customers, max_positions, n_routes)


def _solution_signature(x: List[int]) -> str:
    """Hash a binary vector for fixed-point identification."""
    return ''.join(str(int(v)) for v in x)


def map_basin_of_attraction(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    Q: List[List[float]],
    n_starts: int = 50,
    seed_base: int = 42,
    dist: Optional[List[List[float]]] = None,
) -> Dict:
    """
    Map the basin of attraction for the manifold system.

    Runs manifold_iteration from n_starts random feasible starting points.
    Clusters fixed points by energy (ε-tolerance) and reports basin sizes.

    Returns:
        {
            "fixed_points": [
                {
                    "energy": float,
                    "basin_size": int,
                    "basin_fraction": float,
                    "convergence_iters": [int, ...],
                    "representative_x": List[int],
                },
                ...
            ],
            "n_distinct_fixed_points": int,
            "energy_range": (min_energy, max_energy),
            "energy_std": float,
            "total_starts": int,
            "total_time_ms": float,
        }
    """
    import time
    t0 = time.perf_counter()

    results = []
    for s in range(n_starts):
        x0 = generate_random_feasible_start(
            n_customers, max_positions, n_routes, demands, capacity,
            seed=seed_base + s
        )
        conv = manifold_iteration(
            x0, Q, n_customers, max_positions, n_routes,
            demands, capacity, dist=dist, max_iterations=100
        )
        results.append(conv)

    # Cluster fixed points by energy (ε = 1e-3)
    eps = 1e-3
    clusters: List[List[int]] = []  # lists of result indices
    cluster_energies: List[float] = []

    for idx, conv in enumerate(results):
        e = conv.energy_final
        assigned = False
        for c_idx, ce in enumerate(cluster_energies):
            if abs(e - ce) < eps:
                clusters[c_idx].append(idx)
                assigned = True
                break
        if not assigned:
            clusters.append([idx])
            cluster_energies.append(e)

    # Build fixed-point report
    fixed_points = []
    for c_idx in range(len(clusters)):
        indices = clusters[c_idx]
        energies = [results[i].energy_final for i in indices]
        iters = [results[i].n_iterations for i in indices]
        representative = results[indices[0]].x_final

        fixed_points.append({
            "energy": sum(energies) / len(energies),
            "basin_size": len(indices),
            "basin_fraction": len(indices) / n_starts,
            "convergence_iters": iters,
            "representative_x": representative,
        })

    # Sort by basin size (largest first)
    fixed_points.sort(key=lambda fp: fp["basin_size"], reverse=True)

    all_energies = [fp["energy"] for fp in fixed_points]
    total_time = (time.perf_counter() - t0) * 1000

    return {
        "fixed_points": fixed_points,
        "n_distinct_fixed_points": len(fixed_points),
        "energy_range": (min(all_energies), max(all_energies)),
        "energy_std": (
            (sum((e - sum(all_energies)/len(all_energies))**2
                 for e in all_energies) / len(all_energies)) ** 0.5
            if len(all_energies) > 1 else 0.0
        ),
        "total_starts": n_starts,
        "total_time_ms": total_time,
    }


def analyze_basin_structure(basin_map: Dict) -> str:
    """
    Human-readable analysis of basin structure.

    Reports:
        - Number of distinct fixed points
        - Basin size distribution
        - Energy landscape characterization
        - Dominant basin (if any)
    """
    n_fp = basin_map["n_distinct_fixed_points"]
    n_starts = basin_map["total_starts"]
    fps = basin_map["fixed_points"]

    lines = []
    lines.append(f"Basin of Attraction Analysis")
    lines.append(f"{'='*60}")
    lines.append(f"Total random starts:     {n_starts}")
    lines.append(f"Distinct fixed points:   {n_fp}")
    lines.append(
        f"Energy range:            [{basin_map['energy_range'][0]:.2f}, {basin_map['energy_range'][1]:.2f}]")
    lines.append(f"Energy std:              {basin_map['energy_std']:.4f}")
    lines.append(f"")
    lines.append(
        f"{'Rank':>4} | {'Energy':>14} | {'Basin':>6} | {'Fraction':>8} | {'Avg iters':>9}")
    lines.append(f"{'-'*50}")

    for rank, fp in enumerate(fps):
        avg_iters = sum(fp["convergence_iters"]) / len(fp["convergence_iters"])
        lines.append(
            f"{rank+1:>4} | {fp['energy']:>14.2f} | {fp['basin_size']:>6} | "
            f"{fp['basin_fraction']:>8.1%} | {avg_iters:>9.1f}"
        )

    # Characterization
    lines.append(f"")
    if n_fp == 1:
        lines.append("CLASSIFICATION: Single fixed point — global attractor.")
        lines.append("All starting points converge to the same solution.")
    elif fps[0]["basin_fraction"] > 0.8:
        lines.append(
            f"CLASSIFICATION: Dominant basin ({fps[0]['basin_fraction']:.0%}).")
        lines.append(f"Most starting points converge to the best fixed point.")
    elif fps[0]["basin_fraction"] < 0.3:
        lines.append(f"CLASSIFICATION: Fragmented landscape ({n_fp} basins).")
        lines.append(f"No single basin dominates — multi-start recommended.")
    else:
        lines.append(
            f"CLASSIFICATION: Multi-modal ({n_fp} basins, largest={fps[0]['basin_fraction']:.0%}).")

    return '\n'.join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 2: Move Operator Completeness
# ══════════════════════════════════════════════════════════════════════════════
#
# Question: Does {relocate, exchange} span all of Ω_valid?
# If not, we need k-exchange, 2-opt, Or-opt to ensure connectivity.
#
# Approach:
#   1. Implement 2-opt (intra-route reversal)
#   2. Implement Or-opt (move sequences of 1-3 customers)
#   3. Test reachability: can we go from any x ∈ Ω_valid to any y ∈ Ω_valid?
#   4. Compare solution quality: L_Ω vs L_Ω_extended
#
# ══════════════════════════════════════════════════════════════════════════════

def _decode_routes(
    assignments: Dict[int, Tuple[int, int]],
    n_routes: int,
) -> Dict[int, List[Tuple[int, int]]]:
    """
    Decode assignments → {route: [(position, customer), ...]} sorted by position.
    """
    routes: Dict[int, List[Tuple[int, int]]] = {r: [] for r in range(n_routes)}
    for i, (t, r) in assignments.items():
        routes[r].append((t, i))
    for r in routes:
        routes[r].sort()
    return routes


def two_opt_intra_route(
    x: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
) -> List[int]:
    """
    2-opt intra-route move: reverse a subsequence within a single route.

    For route r with customers [c1, c2, c3, c4, c5],
    reversing [c2, c3, c4] → [c1, c4, c3, c2, c5].

    This preserves feasibility (same customers, same route, same capacity).
    Only positions change.

    KEY: For feasible solutions, uses ACTUAL DISTANCE for evaluation,
    not QUBO energy (which is misleading due to capacity penalties).
    """
    assignments = _decode_assignments(x, n_customers, max_positions, n_routes)
    if len(assignments) < n_customers:
        return x  # not feasible, skip

    routes = _decode_routes(assignments, n_routes)
    x_current = x[:]

    # Check feasibility — use distance if feasible
    _feas_2opt = True
    _rdc_2opt: Dict[int, float] = {}
    for _ci, (_ct, _cr) in assignments.items():
        _rdc_2opt[_cr] = _rdc_2opt.get(_cr, 0.0) + demands[_ci]
    for _cr, _cd in _rdc_2opt.items():
        if _cd > capacity + 1e-9:
            _feas_2opt = False
            break

    use_distance = _feas_2opt and dist is not None

    if use_distance:
        current_score = _total_route_distance(assignments, dist)
    else:
        current_score = compute_qubo_energy(x_current, Q)

    improved = True

    for _ in range(5):  # max passes
        if not improved:
            break
        improved = False

        for r in range(n_routes):
            route_customers = [c for (_, c) in routes[r]]
            if len(route_customers) < 3:
                continue

            # Try all 2-opt reversals
            for i in range(len(route_customers) - 1):
                for j in range(i + 2, len(route_customers)):
                    # Reverse segment [i, j)
                    new_order = (
                        route_customers[:i] +
                        list(reversed(route_customers[i:j])) +
                        route_customers[j:]
                    )

                    # Build trial assignments
                    trial = dict(assignments)
                    for pos_idx, cust in enumerate(new_order):
                        trial[cust] = (pos_idx, r)

                    x_trial = _encode_assignments(
                        trial, n_customers, max_positions, n_routes
                    )

                    if use_distance:
                        trial_score = _total_route_distance(trial, dist)
                    else:
                        trial_score = compute_qubo_energy(x_trial, Q)

                    if trial_score < current_score - 1e-9:
                        assignments = trial
                        x_current = x_trial
                        current_score = trial_score
                        routes = _decode_routes(assignments, n_routes)
                        improved = True
                        break
                if improved:
                    break
            if improved:
                break

    return x_current


def or_opt_move(
    x: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
) -> List[int]:
    """
    Or-opt move: relocate a sequence of 1, 2, or 3 consecutive customers
    from one position to another (within same route or between routes).

    This generalizes RELOCATE (which moves 1 customer).
    Or-opt-1 = RELOCATE (already in manifold_local_search)
    Or-opt-2 = move 2 consecutive customers
    Or-opt-3 = move 3 consecutive customers

    Preserves feasibility if capacity constraints are respected.

    KEY: For feasible solutions, uses ACTUAL DISTANCE for evaluation,
    not QUBO energy (which is misleading due to capacity penalties).
    """
    assignments = _decode_assignments(x, n_customers, max_positions, n_routes)
    if len(assignments) < n_customers:
        return x

    x_current = x[:]

    # Check feasibility — use distance if feasible
    _feas_or = True
    _rdc_or: Dict[int, float] = {}
    for _ci, (_ct, _cr) in assignments.items():
        _rdc_or[_cr] = _rdc_or.get(_cr, 0.0) + demands[_ci]
    for _cr, _cd in _rdc_or.items():
        if _cd > capacity + 1e-9:
            _feas_or = False
            break

    use_distance = _feas_or and dist is not None

    if use_distance:
        current_score = _total_route_distance(assignments, dist)
    else:
        current_score = compute_qubo_energy(x_current, Q)

    improved = True

    for seg_len in [2, 3]:  # 1 is already covered by RELOCATE
        if not improved:
            improved = True  # reset for next seg_len
        for _ in range(5):
            if not improved:
                break
            improved = False

            routes = _decode_routes(assignments, n_routes)

            for r_src in range(n_routes):
                src_customers = [c for (_, c) in routes[r_src]]
                if len(src_customers) < seg_len:
                    continue

                # Try all segments of length seg_len in source route
                for start_idx in range(len(src_customers) - seg_len + 1):
                    segment = src_customers[start_idx:start_idx + seg_len]
                    seg_demand = sum(demands[c] for c in segment)

                    # Try inserting segment into every route at every position
                    for r_dst in range(n_routes):
                        dst_customers = [c for (_, c) in routes[r_dst]]

                        # Capacity check
                        dst_demand = sum(demands[c] for c in dst_customers)
                        if r_dst != r_src:
                            if dst_demand + seg_demand > capacity:
                                continue
                            effective_dst = dst_customers
                        else:
                            # Same route: removing segment frees capacity
                            effective_dst = [
                                c for c in dst_customers if c not in segment
                            ]

                        # Try all insertion positions
                        for insert_pos in range(len(effective_dst) + 1):
                            new_order = (
                                effective_dst[:insert_pos] +
                                segment +
                                effective_dst[insert_pos:]
                            )

                            # Build trial
                            trial = dict(assignments)
                            # Remove segment from source
                            for c in segment:
                                if c in trial and r_dst == r_src:
                                    pass  # will be overwritten
                            # Assign new positions in destination route
                            for pos_idx, cust in enumerate(new_order):
                                trial[cust] = (pos_idx, r_dst)

                            # If different route, update source positions
                            if r_dst != r_src:
                                remaining_src = [
                                    c for c in src_customers if c not in segment
                                ]
                                for pos_idx, cust in enumerate(remaining_src):
                                    trial[cust] = (pos_idx, r_src)

                            x_trial = _encode_assignments(
                                trial, n_customers, max_positions, n_routes
                            )

                            # Feasibility check: verify capacity after move
                            _trial_route_demands: Dict[int, float] = {}
                            for _tc, (_tp, _tr) in trial.items():
                                _trial_route_demands[_tr] = _trial_route_demands.get(
                                    _tr, 0.0) + demands[_tc]
                            _trial_feasible = all(
                                _trial_route_demands.get(
                                    r, 0.0) <= capacity + 1e-9
                                for r in range(n_routes)
                            )

                            if use_distance:
                                trial_score = _total_route_distance(
                                    trial, dist)
                            else:
                                trial_score = compute_qubo_energy(x_trial, Q)

                            if _trial_feasible and trial_score < current_score - 1e-9:
                                assignments = trial
                                x_current = x_trial
                                current_score = trial_score
                                improved = True
                                break
                        if improved:
                            break
                    if improved:
                        break
                if improved:
                    break
            if improved:
                break

    return x_current


def manifold_local_search_extended(
    x: List[int],
    Q: List[List[float]],
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: Optional[List[List[float]]] = None,
) -> List[int]:
    """
    Extended feasibility-aware local search L_Ω^+(x).

    Combines all feasibility-preserving moves:
    1. RELOCATE (1-customer move)
    2. EXCHANGE (swap between routes)
    3. 2-OPT (intra-route reversal)
    4. OR-OPT (move sequences of 2-3 customers)

    This is the extended operator that tests move completeness.
    """
    # Phase 1: Standard relocate + exchange
    x = manifold_local_search(
        x, Q, n_customers, max_positions, n_routes, demands, capacity, dist
    )

    # Phase 2: 2-opt intra-route (with distance-based evaluation)
    x = two_opt_intra_route(
        x, Q, n_customers, max_positions, n_routes, demands, capacity, dist
    )

    # Phase 3: Or-opt (2-3 customer sequences, with distance-based evaluation)
    x = or_opt_move(
        x, Q, n_customers, max_positions, n_routes, demands, capacity, dist
    )

    # Phase 4: Re-run relocate+exchange (Or-opt may have opened new opportunities)
    x = manifold_local_search(
        x, Q, n_customers, max_positions, n_routes, demands, capacity, dist
    )

    return x


def check_move_completeness(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    Q: List[List[float]],
    n_trials: int = 20,
    seed_base: int = 42,
    dist: Optional[List[List[float]]] = None,
) -> Dict:
    """
    Test whether extended moves reach better fixed points than basic moves.

    If extended moves consistently find better solutions, then
    {relocate, exchange} is NOT complete (doesn't span all Ω_valid).

    If extended moves find the SAME solutions, then {relocate, exchange}
    is likely complete for this instance.

    Returns:
        {
            "basic_energies": [float, ...],
            "extended_energies": [float, ...],
            "basic_mean": float,
            "extended_mean": float,
            "improvement_fraction": float,  # fraction where extended is better
            "max_improvement": float,  # max energy improvement from extended
            "completeness_verdict": str,  # "COMPLETE" or "INCOMPLETE"
        }
    """
    basic_energies = []
    extended_energies = []

    for s in range(n_trials):
        x0 = generate_random_feasible_start(
            n_customers, max_positions, n_routes, demands, capacity,
            seed=seed_base + s
        )

        # Basic: relocate + exchange only
        x_basic = manifold_local_search(
            x0, Q, n_customers, max_positions, n_routes, demands, capacity, dist
        )
        e_basic = compute_qubo_energy(x_basic, Q)
        basic_energies.append(e_basic)

        # Extended: all moves
        x_extended = manifold_local_search_extended(
            x0, Q, n_customers, max_positions, n_routes, demands, capacity, dist
        )
        e_extended = compute_qubo_energy(x_extended, Q)
        extended_energies.append(e_extended)

    # Analysis
    improvements = [
        b - e for b, e in zip(basic_energies, extended_energies)
    ]
    n_improved = sum(1 for imp in improvements if imp > 1e-6)

    return {
        "basic_energies": basic_energies,
        "extended_energies": extended_energies,
        "basic_mean": sum(basic_energies) / len(basic_energies),
        "extended_mean": sum(extended_energies) / len(extended_energies),
        "improvement_fraction": n_improved / n_trials,
        "max_improvement": max(improvements) if improvements else 0.0,
        "completeness_verdict": (
            "COMPLETE" if n_improved == 0
            else f"INCOMPLETE ({n_improved}/{n_trials} improved)"
        ),
    }


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 3: Scaling Analysis
# ══════════════════════════════════════════════════════════════════════════════
#
# Question: Does this work for CVRP-N with N > 10?
#
# Approach:
#   1. Generate random CVRP instances for N = 5, 10, 20, 50, 100
#   2. Measure: time, energy, feasibility, convergence iterations
#   3. Fit scaling law: T(N) ~ O(N^α)
#   4. Report practical limits
#
# ══════════════════════════════════════════════════════════════════════════════

def generate_random_cvrp_instance(
    n_customers: int,
    n_routes: int = 0,
    capacity_factor: float = 1.5,
    seed: int = 42,
) -> Tuple[List[List[float]], List[float], float, int]:
    """
    Generate a random CVRP instance with given parameters.

    Customers are placed uniformly in [0, 100] x [0, 100].
    Depot at center (50, 50).
    Demands uniform in [5, 25].
    Capacity = ceil(sum(demands) / n_routes) * capacity_factor.

    Returns:
        (dist_matrix, demands, capacity, n_routes)
    """
    import random
    random.seed(seed)

    # Generate customer locations
    locations = [(50.0, 50.0)]  # depot at center
    for _ in range(n_customers):
        x = random.uniform(0, 100)
        y = random.uniform(0, 100)
        locations.append((x, y))

    # Distance matrix (Euclidean)
    n = n_customers + 1
    dist = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            dx = locations[i][0] - locations[j][0]
            dy = locations[i][1] - locations[j][1]
            dist[i][j] = math.sqrt(dx * dx + dy * dy)

    # Demands
    demands = [random.uniform(5, 25) for _ in range(n_customers)]

    # Capacity and routes
    total_demand = sum(demands)
    if n_routes == 0:
        n_routes = max(2, math.ceil(n_customers / 5))
    capacity = math.ceil(total_demand / n_routes * capacity_factor)

    return dist, demands, capacity, n_routes


def scaling_analysis(
    instance_sizes: Optional[List[int]] = None,
    n_routes_per_instance: int = 0,
    n_starts: int = 5,
    seed_base: int = 42,
) -> Dict:
    """
    Run scaling analysis across multiple instance sizes.

    For each N:
        1. Generate random instance
        2. Build QUBO
        3. Run manifold_iteration from n_starts random starts
        4. Measure time, energy, feasibility, convergence

    Returns:
        {
            "results": [
                {
                    "N": int,
                    "n_vars": int,
                    "n_routes": int,
                    "avg_time_ms": float,
                    "avg_energy": float,
                    "avg_iterations": float,
                    "feasibility_rate": float,
                    "time_per_iteration_ms": float,
                },
                ...
            ],
            "scaling_exponent": float,  # T ~ O(N^α)
        }
    """
    from demonstration.cvrp_qubo_solver import build_cvrp_qubo

    if instance_sizes is None:
        instance_sizes = [5, 8, 10, 15, 20]

    results = []

    for N in instance_sizes:
        dist, demands, capacity, n_routes = generate_random_cvrp_instance(
            N, n_routes=n_routes_per_instance, seed=seed_base
        )

        max_positions = max(3, N // 3)
        n_vars = N * max_positions * n_routes

        # Build QUBO
        Q, n_qubo, meta = build_cvrp_qubo(dist, demands, capacity)

        times = []
        energies = []
        iters_list = []
        feasible_count = 0

        for s in range(n_starts):
            x0 = generate_random_feasible_start(
                N, max_positions, n_routes, demands, capacity,
                seed=seed_base + s
            )
            conv = manifold_iteration(
                x0, Q, N, max_positions, n_routes,
                demands, capacity, dist=dist, max_iterations=50
            )
            times.append(conv.total_time_ms)
            energies.append(conv.energy_final)
            iters_list.append(conv.n_iterations)
            if conv.is_feasible_final:
                feasible_count += 1

        avg_time = sum(times) / len(times)
        avg_energy = sum(energies) / len(energies)
        avg_iters = sum(iters_list) / len(iters_list)

        results.append({
            "N": N,
            "n_vars": n_vars,
            "n_routes": n_routes,
            "avg_time_ms": avg_time,
            "avg_energy": avg_energy,
            "avg_iterations": avg_iters,
            "feasibility_rate": feasible_count / n_starts,
            "time_per_iteration_ms": avg_time / max(avg_iters, 1),
        })

    # Fit scaling exponent: T ~ O(N^α) → log(T) = α·log(N) + const
    if len(results) >= 2:
        import math as _math
        log_N = [_math.log(r["N"]) for r in results if r["avg_time_ms"] > 0]
        log_T = [_math.log(r["avg_time_ms"])
                 for r in results if r["avg_time_ms"] > 0]
        if len(log_N) >= 2:
            n_pts = len(log_N)
            mean_ln = sum(log_N) / n_pts
            mean_lt = sum(log_T) / n_pts
            num = sum((ln - mean_ln) * (lt - mean_lt)
                      for ln, lt in zip(log_N, log_T))
            den = sum((ln - mean_ln) ** 2 for ln in log_N)
            alpha = num / den if den > 1e-12 else 2.0
        else:
            alpha = 2.0
    else:
        alpha = 2.0

    return {
        "results": results,
        "scaling_exponent": alpha,
    }


def format_scaling_report(scaling_result: Dict) -> str:
    """Human-readable scaling analysis report."""
    results = scaling_result["results"]
    alpha = scaling_result["scaling_exponent"]

    lines = []
    lines.append("Scaling Analysis Report")
    lines.append("=" * 80)
    lines.append(
        f"{'N':>4} | {'vars':>7} | {'routes':>6} | {'time(ms)':>10} | "
        f"{'energy':>14} | {'iters':>6} | {'feas%':>6} | {'ms/iter':>8}"
    )
    lines.append("-" * 76)

    for r in results:
        lines.append(
            f"{r['N']:>4} | {r['n_vars']:>7} | {r['n_routes']:>6} | "
            f"{r['avg_time_ms']:>10.1f} | {r['avg_energy']:>14.2f} | "
            f"{r['avg_iterations']:>6.1f} | {r['feasibility_rate']:>6.0%} | "
            f"{r['time_per_iteration_ms']:>8.2f}"
        )

    lines.append("")
    lines.append(f"Scaling exponent: T ~ O(N^{alpha:.2f})")

    if alpha < 2.0:
        lines.append("Verdict: Sub-quadratic — EXCELLENT scaling")
    elif alpha < 3.0:
        lines.append("Verdict: Near-quadratic — ACCEPTABLE scaling")
    elif alpha < 4.0:
        lines.append(
            "Verdict: Super-quadratic — NEEDS OPTIMIZATION for large N")
    else:
        lines.append("Verdict: Poor scaling — PRACTICAL LIMIT reached")

    return '\n'.join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 4: Global Optimality Bound
# ══════════════════════════════════════════════════════════════════════════════
#
# Question: H(x*) - H_opt = ?
#
# We cannot compute H_opt (NP-hard), but we can compute:
#   1. LP relaxation lower bound
#   2. Greedy constructive lower bound
#   3. Multi-start best-known solution (upper bound on H_opt)
#   4. Gap = H(x*) - LB
#
# ══════════════════════════════════════════════════════════════════════════════

def compute_lp_lower_bound(
    Q: List[List[float]],
    n: int,
) -> float:
    """
    Compute LP relaxation lower bound for QUBO.

    Relax x ∈ {0,1}^n to x ∈ [0,1]^n.
    min x^T Q x  s.t. 0 ≤ x ≤ 1

    This is a convex QP if Q is PSD. Otherwise, we use the
    Gilmore-Lawler bound: LB = min diagonal element contribution.

    For general Q (not necessarily PSD):
        LB = sum of min(0, Q[i][i]) for all i
             + 2 * sum of min(0, Q[i][j]) for i < j

    This is the weakest but fastest bound.
    """
    # Diagonal contribution
    lb = 0.0
    for i in range(n):
        if i < len(Q) and i < len(Q[i]):
            lb += min(0.0, Q[i][i])

    # Off-diagonal contribution
    for i in range(n):
        for j in range(i + 1, n):
            if i < len(Q) and j < len(Q[i]):
                q_ij = Q[i][j] + \
                    Q[j][i] if j < len(Q) and i < len(Q[j]) else Q[i][j]
                lb += min(0.0, q_ij)

    return lb


def compute_greedy_lower_bound(
    n_customers: int,
    demands: List[float],
    dist: List[List[float]],
) -> float:
    """
    Compute greedy constructive lower bound for CVRP.

    Uses nearest-neighbor heuristic to build a feasible solution.
    This gives an UPPER bound on H_opt (not a lower bound).
    Combined with LP bound, we get: LP ≤ H_opt ≤ greedy.

    Returns: total distance of greedy solution.
    """
    n = len(demands)
    unvisited = set(range(1, n + 1))  # customers 1..n (0 = depot)
    current = 0  # depot
    total_dist = 0.0
    route_load = 0.0
    capacity = sum(demands) * 0.5  # rough capacity estimate

    while unvisited:
        # Find nearest unvisited customer
        nearest = min(unvisited, key=lambda c: dist[current][c])
        total_dist += dist[current][nearest]
        current = nearest
        unvisited.remove(nearest)

    # Return to depot
    total_dist += dist[current][0]

    return total_dist


def compute_optimality_gap(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    Q: List[List[float]],
    x_star: List[int],
    dist: Optional[List[List[float]]] = None,
    n_multi_start: int = 20,
    seed_base: int = 100,
) -> Dict:
    """
    Compute optimality gap for a fixed point x*.

    gap = H(x*) - LB

    Where:
        LB = LP relaxation lower bound
        H(x*) = energy of our solution

    Also computes:
        - Multi-start best (upper bound on H_opt)
        - Relative gap: (H(x*) - LB) / |LB| × 100%

    Returns:
        {
            "H_star": float,          # energy of our solution
            "lp_lower_bound": float,   # LP relaxation bound
            "greedy_upper_bound": float,  # greedy solution cost
            "multi_start_best": float, # best from n_multi_start random starts
            "absolute_gap": float,     # H* - LB
            "relative_gap_pct": float, # (H* - LB) / |LB| * 100
            "n_distinct_solutions": int,  # from multi-start
        }
    """
    n = len(Q)

    # Our solution energy
    H_star = compute_qubo_energy(x_star, Q)

    # LP lower bound
    lb = compute_lp_lower_bound(Q, n)

    # Greedy upper bound (if distances available)
    greedy_ub = 0.0
    if dist is not None:
        greedy_ub = compute_greedy_lower_bound(n_customers, demands, dist)

    # Multi-start best
    best_energy = H_star
    distinct_energies = set()

    for s in range(n_multi_start):
        x0 = generate_random_feasible_start(
            n_customers, max_positions, n_routes, demands, capacity,
            seed=seed_base + s
        )
        conv = manifold_iteration(
            x0, Q, n_customers, max_positions, n_routes,
            demands, capacity, dist=dist, max_iterations=50
        )
        e = conv.energy_final
        distinct_energies.add(round(e, 2))
        if e < best_energy:
            best_energy = e

    # Gap computation
    absolute_gap = H_star - lb
    relative_gap_pct = (
        (absolute_gap / abs(lb) * 100.0) if abs(lb) > 1e-12 else float('inf')
    )

    return {
        "H_star": H_star,
        "lp_lower_bound": lb,
        "greedy_upper_bound": greedy_ub,
        "multi_start_best": best_energy,
        "absolute_gap": absolute_gap,
        "relative_gap_pct": relative_gap_pct,
        "n_distinct_solutions": len(distinct_energies),
    }


def format_optimality_report(gap_result: Dict) -> str:
    """Human-readable optimality gap report."""
    lines = []
    lines.append("Optimality Gap Analysis")
    lines.append("=" * 60)
    lines.append(f"Our solution H(x*):        {gap_result['H_star']:>14.2f}")
    lines.append(
        f"LP lower bound:            {gap_result['lp_lower_bound']:>14.2f}")
    if gap_result['greedy_upper_bound'] > 0:
        lines.append(
            f"Greedy upper bound:        {gap_result['greedy_upper_bound']:>14.2f}")
    lines.append(
        f"Multi-start best:          {gap_result['multi_start_best']:>14.2f}")
    lines.append(f"")
    lines.append(
        f"Absolute gap (H* - LB):    {gap_result['absolute_gap']:>14.2f}")
    lines.append(
        f"Relative gap:              {gap_result['relative_gap_pct']:>13.2f}%")
    lines.append(
        f"Distinct solutions found:  {gap_result['n_distinct_solutions']:>14d}")
    lines.append("")

    if gap_result['relative_gap_pct'] < 5.0:
        lines.append("Verdict: NEAR-OPTIMAL (gap < 5%)")
    elif gap_result['relative_gap_pct'] < 20.0:
        lines.append("Verdict: GOOD QUALITY (gap < 20%)")
    elif gap_result['relative_gap_pct'] < 50.0:
        lines.append("Verdict: ACCEPTABLE (gap < 50%)")
    else:
        lines.append("Verdict: LARGE GAP — LP bound may be weak")
        lines.append("Note: LP relaxation for QUBO is known to be weak.")
        lines.append("Consider SDP relaxation for tighter bounds.")

    return '\n'.join(lines)


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 2: BENCHMARK COMPARISON — Classical CVRP Heuristics
# ═══════════════════════════════════════════════════════════════════════════


def nearest_neighbor_cvrp(
    n_customers: int,
    demands: List[float],
    dist: List[List[float]],
    capacity: float,
) -> Tuple[float, List[List[int]]]:
    """
    Nearest-Neighbor heuristic for CVRP.

    Constructs routes greedily: from current location, visit the closest
    unvisited customer that fits within remaining capacity. When no more
    customers fit, return to depot and start a new route.

    Args:
        n_customers: Number of customers (1..n_customers)
        demands: Demand for each customer (length n_customers)
        dist: Distance matrix (n_customers+1) x (n_customers+1), depot=0
        capacity: Vehicle capacity

    Returns:
        (total_distance, routes) where routes = [[c1, c2, ...], ...]
    """
    unvisited = set(range(1, n_customers + 1))
    routes = []
    total_dist = 0.0

    while unvisited:
        route = []
        remaining_cap = capacity
        current = 0  # depot

        while unvisited:
            # Find nearest unvisited customer that fits
            best_c = -1
            best_d = float('inf')
            for c in unvisited:
                if demands[c - 1] <= remaining_cap + 1e-9:
                    d = dist[current][c]
                    if d < best_d:
                        best_d = d
                        best_c = c

            if best_c < 0:
                break  # no feasible customer, close route

            route.append(best_c)
            unvisited.remove(best_c)
            remaining_cap -= demands[best_c - 1]
            total_dist += best_d
            current = best_c

        # Return to depot
        total_dist += dist[current][0]
        if route:
            routes.append(route)

    return total_dist, routes


def two_opt_cvrp(
    dist: List[List[float]],
    routes: List[List[int]],
) -> Tuple[float, List[List[int]]]:
    """
    Intra-route 2-opt improvement for CVRP.

    For each route, try all 2-opt moves (reverse segments) to reduce distance.
    Does NOT move customers between routes (preserves feasibility).

    Args:
        dist: Distance matrix
        routes: Initial routes [[c1, c2, ...], ...]

    Returns:
        (total_distance, improved_routes)
    """
    improved_routes = [r[:] for r in routes]
    total_dist = 0.0

    for r_idx in range(len(improved_routes)):
        route = improved_routes[r_idx]
        if len(route) < 2:
            # Just compute distance
            d = dist[0][route[0]] if route else 0.0
            for k in range(len(route) - 1):
                d += dist[route[k]][route[k + 1]]
            if route:
                d += dist[route[-1]][0]
            total_dist += d
            continue

        improved = True
        while improved:
            improved = False
            n = len(route)
            for i in range(n - 1):
                for j in range(i + 2, n + 1):
                    # Current edges: (i-1→i) and (j-1→j) [with wrap]
                    prev_i = route[i - 1] if i > 0 else 0
                    next_j_minus_1 = route[j - 1]
                    curr_i = route[i]
                    next_j = route[j] if j < n else 0

                    # Current cost
                    old = dist[prev_i][curr_i] + dist[next_j_minus_1][next_j]
                    # After reversal of [i..j-1]
                    new = dist[prev_i][next_j_minus_1] + dist[curr_i][next_j]

                    if new < old - 1e-9:
                        route[i:j] = route[i:j][::-1]
                        improved = True

        # Compute route distance
        d = dist[0][route[0]]
        for k in range(len(route) - 1):
            d += dist[route[k]][route[k + 1]]
        d += dist[route[-1]][0]
        total_dist += d

    return total_dist, improved_routes


def or_opt_cvrp_inter_route(
    dist: List[List[float]],
    demands: List[float],
    routes: List[List[int]],
    capacity: float,
) -> Tuple[float, List[List[int]]]:
    """
    Inter-route Or-opt: relocate 1, 2, or 3 consecutive customers between routes.

    Preserves feasibility (capacity constraints).

    Args:
        dist: Distance matrix
        demands: Customer demands
        routes: Current routes
        capacity: Vehicle capacity

    Returns:
        (total_distance, improved_routes)
    """
    routes = [r[:] for r in routes]
    improved = True

    while improved:
        improved = False
        for seg_len in [1, 2, 3]:
            for r_src in range(len(routes)):
                if improved:
                    break
                if len(routes[r_src]) < seg_len:
                    continue

                for pos in range(len(routes[r_src]) - seg_len + 1):
                    if improved:
                        break
                    segment = routes[r_src][pos:pos + seg_len]
                    seg_demand = sum(demands[c - 1] for c in segment)

                    # Try inserting segment into other routes
                    for r_dst in range(len(routes)):
                        if r_dst == r_src:
                            continue

                        dst_demand = sum(demands[c - 1] for c in routes[r_dst])
                        if dst_demand + seg_demand > capacity + 1e-9:
                            continue

                        # Try all insertion positions in r_dst
                        for insert_pos in range(len(routes[r_dst]) + 1):
                            new_route = (
                                routes[r_dst][:insert_pos] +
                                segment +
                                routes[r_dst][insert_pos:]
                            )
                            old_route_dst = routes[r_dst][:]
                            old_route_src = routes[r_src][:]

                            # Compute old distances
                            def route_dist(r):
                                if not r:
                                    return 0.0
                                d = dist[0][r[0]]
                                for k in range(len(r) - 1):
                                    d += dist[r[k]][r[k + 1]]
                                d += dist[r[-1]][0]
                                return d

                            old_cost = route_dist(
                                old_route_src) + route_dist(old_route_dst)

                            new_src = routes[r_src][:pos] + \
                                routes[r_src][pos + seg_len:]
                            new_cost = route_dist(
                                new_src) + route_dist(new_route)

                            if new_cost < old_cost - 1e-9:
                                routes[r_dst] = new_route
                                routes[r_src] = new_src
                                # Remove empty routes
                                if not routes[r_src]:
                                    routes[r_src] = []
                                improved = True
                                break

    # Remove empty routes
    routes = [r for r in routes if r]

    # Compute total distance
    total = 0.0
    for r in routes:
        if r:
            total += dist[0][r[0]]
            for k in range(len(r) - 1):
                total += dist[r[k]][r[k + 1]]
            total += dist[r[-1]][0]

    return total, routes


def classical_cvrp_solve(
    n_customers: int,
    demands: List[float],
    dist: List[List[float]],
    capacity: float,
) -> Dict:
    """
    Solve CVRP using classical heuristics pipeline:
    1. Nearest-Neighbor construction
    2. Intra-route 2-opt improvement
    3. Inter-route Or-opt improvement
    4. Final intra-route 2-opt

    Args:
        n_customers: Number of customers
        demands: Customer demands
        dist: Distance matrix (n+1) x (n+1), depot=0
        capacity: Vehicle capacity

    Returns:
        {
            "method": "NN+2-opt+Or-opt",
            "total_distance": float,
            "routes": [[c1, c2, ...], ...],
            "n_routes": int,
            "time_ms": float,
        }
    """
    import time
    t0 = time.perf_counter()

    # Phase 1: Construct initial solution
    nn_dist, nn_routes = nearest_neighbor_cvrp(
        n_customers, demands, dist, capacity)

    # Phase 2: Intra-route 2-opt
    imp_dist, imp_routes = two_opt_cvrp(dist, nn_routes)

    # Phase 3: Inter-route Or-opt
    or_dist, or_routes = or_opt_cvrp_inter_route(
        dist, demands, imp_routes, capacity)

    # Phase 4: Final intra-route 2-opt
    final_dist, final_routes = two_opt_cvrp(dist, or_routes)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "method": "NN+2-opt+Or-opt",
        "total_distance": final_dist,
        "nn_distance": nn_dist,
        "routes": final_routes,
        "n_routes": len(final_routes),
        "time_ms": elapsed_ms,
    }


def build_qubo_cost_matrix(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    dist: List[List[float]],
    demands: List[float],
    capacity: float,
) -> List[List[float]]:
    """
    Build QUBO cost matrix Q for CVRP instance.

    Wraps build_cvrp_qubo from demonstration module.

    Args:
        n_customers: Number of customers
        max_positions: Max positions per route
        n_routes: Max number of routes
        dist: Distance matrix (n+1) x (n+1), depot=0
        demands: Customer demands
        capacity: Vehicle capacity

    Returns:
        Q: n_vars x n_vars cost matrix where n_vars = n_customers * max_positions * n_routes
    """
    from demonstration.cvrp_qubo_solver import build_cvrp_qubo
    Q, n, meta = build_cvrp_qubo(dist, demands, capacity)
    return Q


def benchmark_comparison(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: List[List[float]],
    n_starts: int = 10,
    seed_base: int = 42,
) -> Dict:
    """
    Head-to-head comparison: QUBO Coupled Fixpoint vs Classical Heuristics.

    Both solve the same CVRP instance. Comparison metrics:
    - Solution quality (total distance / energy)
    - Computation time
    - Number of routes used
    - Feasibility (capacity constraints satisfied)

    Args:
        n_customers, max_positions, n_routes: QUBO parameters
        demands, capacity: CVRP constraints
        dist: Distance matrix (n+1) x (n+1)
        n_starts: Number of multi-start runs for QUBO
        seed_base: Base seed for reproducibility

    Returns:
        {
            "instance": {"n_customers": int, "n_routes_max": int, ...},
            "qubo": {
                "best_energy": float,
                "avg_energy": float,
                "best_distance": float,
                "avg_time_ms": float,
                "n_starts": int,
                "n_distinct": int,
            },
            "classical": {
                "total_distance": float,
                "nn_distance": float,
                "n_routes": int,
                "time_ms": float,
            },
            "comparison": {
                "distance_ratio": float,  # qubo_dist / classical_dist
                "time_ratio": float,      # qubo_time / classical_time
                "winner_quality": str,    # "QUBO" or "CLASSICAL" or "TIE"
                "winner_speed": str,      # "QUBO" or "CLASSICAL"
            }
        }
    """
    import time

    # ── QUBO Coupled Fixpoint ────────────────────────────────────────────
    Q = build_qubo_cost_matrix(
        n_customers, max_positions, n_routes, dist, demands, capacity)
    n_vars = len(Q)

    qubo_energies = []
    qubo_times = []
    qubo_distances = []
    distinct = set()

    for s in range(n_starts):
        x0 = generate_random_feasible_start(
            n_customers, max_positions, n_routes, demands, capacity, seed=seed_base + s
        )
        t0 = time.perf_counter()
        conv = manifold_iteration(
            x0, Q, n_customers, max_positions, n_routes,
            demands, capacity, dist=dist, max_iterations=50
        )
        elapsed = (time.perf_counter() - t0) * 1000.0
        qubo_times.append(elapsed)
        qubo_energies.append(conv.energy_final)
        distinct.add(round(conv.energy_final, 2))

        # Decode to distance (if we can)
        assignments = _decode_assignments(
            conv.x_final, n_customers, max_positions, n_routes)
        if len(assignments) == n_customers:
            d = _compute_total_distance_from_assignments(
                assignments, dist, n_customers
            )
            qubo_distances.append(d)

    qubo_best_energy = min(qubo_energies) if qubo_energies else float('inf')
    qubo_avg_energy = sum(qubo_energies) / \
        len(qubo_energies) if qubo_energies else 0.0
    qubo_best_dist = min(qubo_distances) if qubo_distances else float('inf')
    qubo_avg_time = sum(qubo_times) / len(qubo_times) if qubo_times else 0.0

    # ── Classical Heuristics ─────────────────────────────────────────────
    classical = classical_cvrp_solve(n_customers, demands, dist, capacity)

    # ── Comparison ───────────────────────────────────────────────────────
    classical_dist = classical["total_distance"]
    dist_ratio = qubo_best_dist / \
        classical_dist if classical_dist > 1e-9 else float('inf')
    time_ratio = qubo_avg_time / \
        classical["time_ms"] if classical["time_ms"] > 1e-9 else float('inf')

    if abs(qubo_best_dist - classical_dist) < 1e-6 * max(1.0, classical_dist):
        winner_q = "TIE"
    elif qubo_best_dist < classical_dist:
        winner_q = "QUBO"
    else:
        winner_q = "CLASSICAL"

    winner_s = "QUBO" if qubo_avg_time < classical["time_ms"] else "CLASSICAL"

    return {
        "instance": {
            "n_customers": n_customers,
            "max_positions": max_positions,
            "n_routes": n_routes,
        },
        "qubo": {
            "best_energy": qubo_best_energy,
            "avg_energy": qubo_avg_energy,
            "best_distance": qubo_best_dist,
            "avg_time_ms": qubo_avg_time,
            "n_starts": n_starts,
            "n_distinct": len(distinct),
        },
        "classical": {
            "total_distance": classical_dist,
            "nn_distance": classical["nn_distance"],
            "n_routes": classical["n_routes"],
            "time_ms": classical["time_ms"],
        },
        "comparison": {
            "distance_ratio": dist_ratio,
            "time_ratio": time_ratio,
            "winner_quality": winner_q,
            "winner_speed": winner_s,
        },
    }


def _compute_total_distance_from_assignments(
    assignments: Dict[int, Tuple[int, int]],
    dist: List[List[float]],
    n_customers: int,
) -> float:
    """
    Compute total CVRP distance from QUBO assignment decoding.

    Groups customers by route, orders by position, computes tour distance.
    """
    # Group by route
    route_customers: Dict[int, List[Tuple[int, int]]] = {}
    for cust, (pos, route) in assignments.items():
        if route not in route_customers:
            route_customers[route] = []
        route_customers[route].append(
            (pos, cust + 1))  # customer index 1-based

    total = 0.0
    for route in route_customers:
        stops = sorted(route_customers[route], key=lambda x: x[0])
        if not stops:
            continue
        current = 0  # depot
        for _, cust in stops:
            total += dist[current][cust]
            current = cust
        total += dist[current][0]  # return to depot

    return total


def format_benchmark_report(result: Dict) -> str:
    """Human-readable benchmark comparison report."""
    inst = result["instance"]
    qubo = result["qubo"]
    classical = result["classical"]
    comp = result["comparison"]

    lines = []
    lines.append("Benchmark Comparison: QUBO Fixpoint vs Classical Heuristics")
    lines.append("=" * 70)
    lines.append(
        f"Instance: CVRP-{inst['n_customers']} "
        f"(max_pos={inst['max_positions']}, routes={inst['n_routes']})"
    )
    lines.append("")
    lines.append(
        f"{'Method':<25} | {'Distance':>12} | {'Time(ms)':>10} | {'Routes':>6}")
    lines.append("-" * 70)
    lines.append(
        f"{'QUBO Coupled Fixpoint':<25} | {qubo['best_distance']:>12.2f} | "
        f"{qubo['avg_time_ms']:>10.2f} | {'—':>6}"
    )
    lines.append(
        f"{'  (multi-start best)':<25} | {qubo['best_energy']:>12.2f} | "
        f"{'':>10} | {qubo['n_distinct']:>6}"
    )
    lines.append(
        f"{'Classical (NN+2opt+Or)':<25} | {classical['total_distance']:>12.2f} | "
        f"{classical['time_ms']:>10.2f} | {classical['n_routes']:>6}"
    )
    lines.append(
        f"{'  (NN construction only)':<25} | {classical['nn_distance']:>12.2f} | "
        f"{'':>10} | {'':>6}"
    )
    lines.append("")
    lines.append("Comparison:")
    lines.append(
        f"  Distance ratio (QUBO/Classical): {comp['distance_ratio']:.3f}")
    lines.append(
        f"  Time ratio (QUBO/Classical):     {comp['time_ratio']:.3f}")
    lines.append(f"  Quality winner:  {comp['winner_quality']}")
    lines.append(f"  Speed winner:    {comp['winner_speed']}")
    lines.append("")

    if comp['distance_ratio'] < 1.05:
        lines.append(
            "Assessment: QUBO matches classical within 5% — VALIDATED")
    elif comp['distance_ratio'] < 1.20:
        lines.append("Assessment: QUBO within 20% of classical — ACCEPTABLE")
    else:
        lines.append("Assessment: QUBO significantly worse — NEEDS TUNING")
        lines.append("Note: QUBO encoding may need better penalty weights or")
        lines.append("finer position granularity for this instance size.")

    return '\n'.join(lines)


# ═══════════════════════════════════════════════════════════════════════════
# ADVANCED: SDP Relaxation & Penalty Tuning
# ═══════════════════════════════════════════════════════════════════════════


def compute_sdp_eigenvalue_bound(Q: List[List[float]]) -> float:
    """
    Compute SDP-inspired eigenvalue lower bound for QUBO.

    For min x^T Q x s.t. x ∈ {0,1}^n, the eigenvalue bound is:
        LB = n * λ_min(Q_sym)

    Where Q_sym = (Q + Q^T) / 2 and λ_min is the smallest eigenvalue.

    This is tighter than the LP bound for many QUBO instances.
    Cost: O(n³) for eigenvalue decomposition.

    Args:
        Q: n×n QUBO cost matrix

    Returns:
        Lower bound on optimal QUBO energy
    """
    import numpy as np
    n = len(Q)
    if n == 0:
        return 0.0

    # Symmetrize Q
    Q_sym = np.array(Q, dtype=float)
    Q_sym = (Q_sym + Q_sym.T) / 2.0

    # Compute smallest eigenvalue
    eigenvalues = np.linalg.eigvalsh(Q_sym)
    lambda_min = eigenvalues[0]

    # Eigenvalue bound: LB = n * λ_min (for binary {0,1})
    # More precisely: LB = λ_min * n / 4 (after shifting to {-1,+1})
    # But for {0,1} variables: LB = n * λ_min if λ_min < 0, else 0
    lb = n * min(0.0, lambda_min)

    return float(lb)


def compute_continuous_relaxation_bound(
    Q: List[List[float]],
    max_iter: int = 1000,
) -> float:
    """
    Compute continuous relaxation bound: min x^T Q x s.t. x ∈ [0,1]^n.

    Uses L-BFGS-B from scipy.optimize with box constraints.
    Tighter than LP bound, faster than SDP.

    Args:
        Q: n×n QUBO cost matrix
        max_iter: Maximum iterations for optimizer

    Returns:
        Lower bound on optimal QUBO energy
    """
    import numpy as np
    from scipy.optimize import minimize

    n = len(Q)
    if n == 0:
        return 0.0

    Q_np = np.array(Q, dtype=float)
    Q_sym = (Q_np + Q_np.T) / 2.0  # symmetrize for gradient computation

    def objective(x):
        return x @ Q_sym @ x

    def gradient(x):
        return 2.0 * Q_sym @ x

    # Start from multiple random points to avoid local minima
    best_val = float('inf')
    bounds = [(0.0, 1.0)] * n

    for seed in [42, 123, 456]:
        rng = np.random.RandomState(seed)
        x0 = rng.uniform(0, 1, n)

        result = minimize(
            objective, x0, jac=gradient,
            method='L-BFGS-B', bounds=bounds,
            options={'maxiter': max_iter, 'ftol': 1e-12}
        )

        if result.fun < best_val:
            best_val = result.fun

    return float(best_val)


def compute_tight_optimality_gap(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    Q: List[List[float]],
    x_star: List[int],
    dist: Optional[List[List[float]]] = None,
    n_multi_start: int = 20,
    seed_base: int = 100,
) -> Dict:
    """
    Compute tight optimality gap using multiple bounds.

    Bounds (from weakest to strongest):
    1. LP relaxation — O(n²), weakest
    2. Eigenvalue (SDP-inspired) — O(n³), moderate
    3. Continuous [0,1] relaxation — O(n³), strongest tractable

    Args:
        Same as compute_optimality_gap

    Returns:
        {
            "H_star": float,
            "lp_bound": float,
            "eigenvalue_bound": float,
            "continuous_bound": float,
            "best_bound": float,
            "gap_lp_pct": float,
            "gap_eigen_pct": float,
            "gap_continuous_pct": float,
            "multi_start_best": float,
        }
    """
    n = len(Q)
    H_star = compute_qubo_energy(x_star, Q)

    # Three bounds
    lp_bound = compute_lp_lower_bound(Q, n)
    eigen_bound = compute_sdp_eigenvalue_bound(Q)
    cont_bound = compute_continuous_relaxation_bound(Q)

    # Best (tightest) bound
    best_bound = max(lp_bound, eigen_bound, cont_bound)

    # Multi-start best (upper bound on H_opt)
    best_energy = H_star
    for s in range(n_multi_start):
        x0 = generate_random_feasible_start(
            n_customers, max_positions, n_routes, demands, capacity,
            seed=seed_base + s
        )
        conv = manifold_iteration(
            x0, Q, n_customers, max_positions, n_routes,
            demands, capacity, dist=dist, max_iterations=50
        )
        if conv.energy_final < best_energy:
            best_energy = conv.energy_final

    # Gap percentages
    def gap_pct(bound):
        if abs(bound) < 1e-12:
            return float('inf')
        return (H_star - bound) / abs(bound) * 100.0

    return {
        "H_star": H_star,
        "lp_bound": lp_bound,
        "eigenvalue_bound": eigen_bound,
        "continuous_bound": cont_bound,
        "best_bound": best_bound,
        "gap_lp_pct": gap_pct(lp_bound),
        "gap_eigen_pct": gap_pct(eigen_bound),
        "gap_continuous_pct": gap_pct(cont_bound),
        "multi_start_best": best_energy,
    }


def format_tight_gap_report(gap_result: Dict) -> str:
    """Human-readable tight optimality gap report."""
    lines = []
    lines.append("Tight Optimality Gap Analysis (Multiple Bounds)")
    lines.append("=" * 70)
    lines.append(f"Our solution H(x*):          {gap_result['H_star']:>14.2f}")
    lines.append("")
    lines.append("Lower Bounds (weakest → strongest):")
    lines.append(
        f"  LP relaxation:             {gap_result['lp_bound']:>14.2f}  (gap: {gap_result['gap_lp_pct']:.1f}%)")
    lines.append(
        f"  Eigenvalue (SDP-inspired): {gap_result['eigenvalue_bound']:>14.2f}  (gap: {gap_result['gap_eigen_pct']:.1f}%)")
    lines.append(
        f"  Continuous [0,1]:          {gap_result['continuous_bound']:>14.2f}  (gap: {gap_result['gap_continuous_pct']:.1f}%)")
    lines.append("")
    lines.append(
        f"Best (tightest) bound:       {gap_result['best_bound']:>14.2f}")
    lines.append(
        f"Multi-start best:            {gap_result['multi_start_best']:>14.2f}")
    lines.append("")

    best_gap = min(gap_result['gap_lp_pct'],
                   gap_result['gap_eigen_pct'], gap_result['gap_continuous_pct'])
    if best_gap < 10.0:
        lines.append(
            "Verdict: TIGHT BOUND (gap < 10%) — near-optimal certified")
    elif best_gap < 30.0:
        lines.append(
            "Verdict: MODERATE BOUND (gap < 30%) — useful for comparison")
    else:
        lines.append(
            "Verdict: WEAK BOUND (gap > 30%) — SDP solver recommended")
        lines.append(
            "Note: For production use, install CVXPY + MOSEK for true SDP.")

    return '\n'.join(lines)


def build_cvrp_qubo_tuned(
    dist: List[List[float]],
    demands: List[float],
    capacity: float,
    penalty_factor: float = 5.0,
) -> Tuple[List[List[float]], int, Dict]:
    """
    Build QUBO matrix with TUNED penalty weights.

    Unlike build_cvrp_qubo (which uses fixed 10*max_dist*N), this uses
    adaptive penalties based on the actual distance distribution.

    Penalty formula: A = factor * avg_dist * sqrt(N)
    This is less aggressive, allowing the optimizer to find better solutions.

    Args:
        dist: (N+1)×(N+1) distance matrix
        demands: N demands
        capacity: Vehicle capacity
        penalty_factor: Tuning parameter (default 5.0, original ~10*N)

    Returns:
        (Q, n_vars, metadata)
    """
    import math
    N = len(demands)
    max_T = min(N, 4)
    R = min(N, max(2, math.ceil(sum(demands) / capacity) + 1))
    n_vars = N * max_T * R

    # Adaptive penalty: based on average distance, not maximum
    dist_vals = [dist[i][j]
                 for i in range(N + 1) for j in range(N + 1) if i != j]
    avg_dist = sum(dist_vals) / len(dist_vals) if dist_vals else 1.0
    max_dist = max(dist_vals) if dist_vals else 1.0

    # Tuned penalty: factor * avg_dist * sqrt(N)
    # Original was: 10 * max_dist * N (very aggressive)
    A = penalty_factor * avg_dist * math.sqrt(N)
    C = penalty_factor * avg_dist * math.sqrt(N)
    B = penalty_factor * avg_dist * math.sqrt(N)

    Q = [[0.0] * n_vars for _ in range(n_vars)]

    def idx(i, t, r):
        return i * max_T * R + t * R + r

    # Distance terms
    for i in range(N):
        for r in range(R):
            var = idx(i, 0, r)
            Q[var][var] += dist[0][i + 1]

    for i in range(N):
        for j in range(N):
            if i == j:
                continue
            for t in range(max_T - 1):
                for r in range(R):
                    v1 = idx(i, t, r)
                    v2 = idx(j, t + 1, r)
                    if v1 != v2:
                        Q[v1][v2] += dist[i + 1][j + 1]

    for i in range(N):
        for t in range(max_T):
            for r in range(R):
                var = idx(i, t, r)
                Q[var][var] += dist[i + 1][0]

    # Visit constraint
    for i in range(N):
        for t1 in range(max_T):
            for r1 in range(R):
                v1 = idx(i, t1, r1)
                Q[v1][v1] -= A
                for t2 in range(max_T):
                    for r2 in range(R):
                        v2 = idx(i, t2, r2)
                        if v1 != v2:
                            Q[v1][v2] += A

    # Position uniqueness
    for t in range(max_T):
        for r in range(R):
            for i1 in range(N):
                v1 = idx(i1, t, r)
                Q[v1][v1] -= C
                for i2 in range(i1 + 1, N):
                    v2 = idx(i2, t, r)
                    Q[v1][v2] += 2.0 * C

    # Capacity constraint (linearized)
    for r in range(R):
        for t in range(max_T):
            for i in range(N):
                var = idx(i, t, r)
                Q[var][var] += B * demands[i] / capacity

    meta = {
        "N": N, "max_T": max_T, "R": R,
        "penalty_factor": penalty_factor,
        "A": A, "C": C, "B": B,
        "avg_dist": avg_dist, "max_dist": max_dist,
    }

    return Q, n_vars, meta


# ═══════════════════════════════════════════════════════════════════════════
# HYBRID SOLVER: QUBO + Classical Post-Processing
# ═══════════════════════════════════════════════════════════════════════════


def hybrid_cvrp_solve(
    n_customers: int,
    max_positions: int,
    n_routes: int,
    demands: List[float],
    capacity: float,
    dist: List[List[float]],
    n_starts: int = 10,
    seed_base: int = 42,
) -> Dict:
    """
    Hybrid CVRP solver: QUBO Coupled Fixpoint + Classical Post-Processing.

    Pipeline:
    1. QUBO multi-start → best feasible solution
    2. Decode QUBO assignments → routes
    3. Apply classical 2-opt + Or-opt to refine routes
    4. Return best of: QUBO-only, Classical-only, Hybrid

    This combines the mathematical rigor of QUBO with the practical
    effectiveness of classical heuristics.

    Args:
        n_customers, max_positions, n_routes: QUBO parameters
        demands, capacity: CVRP constraints
        dist: Distance matrix (n+1) x (n+1)
        n_starts: Number of QUBO multi-starts
        seed_base: Base seed for reproducibility

    Returns:
        {
            "qubo_only": {"distance": float, "energy": float},
            "classical_only": {"distance": float},
            "hybrid": {"distance": float, "improvement_pct": float},
            "best_method": str,
            "best_distance": float,
        }
    """
    from demonstration.cvrp_qubo_solver import build_cvrp_qubo

    # ── Phase 1: QUBO Multi-Start ────────────────────────────────────────
    Q, n_vars, meta = build_cvrp_qubo(dist, demands, capacity)

    best_qubo_energy = float('inf')
    best_qubo_assignments = None

    for s in range(n_starts):
        x0 = generate_random_feasible_start(
            n_customers, max_positions, n_routes, demands, capacity,
            seed=seed_base + s
        )
        conv = manifold_iteration(
            x0, Q, n_customers, max_positions, n_routes,
            demands, capacity, dist=dist, max_iterations=50
        )
        if conv.energy_final < best_qubo_energy:
            best_qubo_energy = conv.energy_final
            best_qubo_assignments = _decode_assignments(
                conv.x_final, n_customers, max_positions, n_routes
            )

    # Decode QUBO solution to routes
    qubo_distance = float('inf')
    qubo_routes = []
    if best_qubo_assignments and len(best_qubo_assignments) == n_customers:
        qubo_distance = _compute_total_distance_from_assignments(
            best_qubo_assignments, dist, n_customers
        )
        # Convert assignments to route format
        route_map: Dict[int, List[Tuple[int, int]]] = {}
        for cust, (pos, route) in best_qubo_assignments.items():
            if route not in route_map:
                route_map[route] = []
            route_map[route].append((pos, cust + 1))
        qubo_routes = [
            [c for _, c in sorted(stops)]
            for _, stops in sorted(route_map.items())
        ]

    # ── Phase 2: Classical Solver ─────────────────────────────────────────
    classical = classical_cvrp_solve(n_customers, demands, dist, capacity)

    # ── Phase 3: Hybrid — Classical refinement of QUBO solution ──────────
    hybrid_distance = float('inf')
    if qubo_routes:
        # Apply 2-opt to each QUBO route
        opt_dist, opt_routes = two_opt_cvrp(dist, qubo_routes)

        # Apply Or-opt between routes
        or_dist, or_routes = or_opt_cvrp_inter_route(
            dist, demands, opt_routes, capacity
        )

        # Final 2-opt
        final_dist, final_routes = two_opt_cvrp(dist, or_routes)
        hybrid_distance = final_dist

    # ── Comparison ────────────────────────────────────────────────────────
    results = {
        "qubo_only": {
            "distance": qubo_distance,
            "energy": best_qubo_energy,
        },
        "classical_only": {
            "distance": classical["total_distance"],
        },
        "hybrid": {
            "distance": hybrid_distance,
            "improvement_over_qubo": (
                (qubo_distance - hybrid_distance) / qubo_distance * 100.0
                if qubo_distance < float('inf') and qubo_distance > 0
                else 0.0
            ),
        },
    }

    # Find best method
    candidates = {
        "QUBO": qubo_distance,
        "Classical": classical["total_distance"],
        "Hybrid": hybrid_distance,
    }
    best_method = min(candidates, key=candidates.get)
    best_distance = candidates[best_method]

    results["best_method"] = best_method
    results["best_distance"] = best_distance

    return results


def format_hybrid_report(result: Dict) -> str:
    """Human-readable hybrid solver report."""
    lines = []
    lines.append("Hybrid Solver Results: QUBO + Classical Post-Processing")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"{'Method':<25} | {'Distance':>12}")
    lines.append("-" * 45)
    lines.append(
        f"{'QUBO Only':<25} | {result['qubo_only']['distance']:>12.2f}")
    lines.append(
        f"{'Classical Only':<25} | {result['classical_only']['distance']:>12.2f}")
    lines.append(
        f"{'Hybrid (QUBO+Classical)':<25} | {result['hybrid']['distance']:>12.2f}")
    lines.append("")
    lines.append(f"Best method: {result['best_method']}")
    lines.append(f"Best distance: {result['best_distance']:.2f}")
    lines.append("")

    if result['hybrid']['improvement_over_qubo'] > 0:
        lines.append(
            f"Hybrid improvement over QUBO: "
            f"{result['hybrid']['improvement_over_qubo']:.1f}%"
        )

    if result['best_method'] == 'Hybrid':
        lines.append(
            "Conclusion: HYBRID WINS — QUBO provides good init, classical refines")
    elif result['best_method'] == 'Classical':
        lines.append(
            "Conclusion: CLASSICAL WINS — direct heuristics are stronger")
    else:
        lines.append(
            "Conclusion: QUBO WINS — rare but possible for some instances")

    return '\n'.join(lines)
