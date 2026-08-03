# -*- coding: utf-8 -*-
"""
Tests for Open Problems 1-4 of the QUBO Coupled Fixpoint System.

Open Problem 1: Basin of Attraction — which x₀ → which x*?
Open Problem 2: Move Completeness — does {relocate, exchange} span all Ω_valid?
Open Problem 3: Scaling — does this work for CVRP-N with N > 10?
Open Problem 4: Global Optimality Bound — H(x*) - H_opt = ?
"""

import pytest
import math
from typing import List, Tuple, Dict

from core.coupled_fixpoint import (
    # Existing
    compute_qubo_energy,
    manifold_local_search,
    manifold_iteration,
    _decode_assignments,
    _encode_assignments,
    # Open Problem 1: Basin of Attraction
    generate_random_feasible_start,
    map_basin_of_attraction,
    analyze_basin_structure,
    _solution_signature,
    # Open Problem 2: Move Completeness
    _decode_routes,
    two_opt_intra_route,
    or_opt_move,
    manifold_local_search_extended,
    check_move_completeness,
    # Open Problem 3: Scaling
    generate_random_cvrp_instance,
    # Open Problem 4: Optimality Bound
    compute_lp_lower_bound,
    compute_greedy_lower_bound,
    compute_optimality_gap,
    format_optimality_report,
)
from core.feasibility_projection import analyze_cvrp_feasibility


# ── Shared test fixtures ──────────────────────────────────────────────────────

def _small_cvrp():
    """CVRP-5 instance for testing."""
    dist = [
        [0.0, 30.0, 50.0, 45.0, 20.0, 40.0],
        [30.0, 0.0, 25.0, 35.0, 40.0, 30.0],
        [50.0, 25.0, 0.0, 15.0, 45.0, 20.0],
        [45.0, 35.0, 15.0, 0.0, 50.0, 25.0],
        [20.0, 40.0, 45.0, 50.0, 0.0, 35.0],
        [40.0, 30.0, 20.0, 25.0, 35.0, 0.0],
    ]
    demands = [15.0, 20.0, 10.0, 25.0, 12.0]
    capacity = 40.0
    n_customers = 5
    max_positions = 4
    n_routes = 4
    return n_customers, max_positions, n_routes, demands, capacity, dist


def _build_Q(n_customers, max_positions, n_routes, dist):
    """Build a simple QUBO matrix for testing."""
    from demonstration.cvrp_qubo_solver import build_cvrp_qubo
    Q, n, meta = build_cvrp_qubo(
        dist, [15, 20, 10, 25, 12][:n_customers], 40.0)
    return Q


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 1: Basin of Attraction
# ══════════════════════════════════════════════════════════════════════════════

class TestGenerateRandomFeasibleStart:
    """Tests for generate_random_feasible_start."""

    def test_output_is_feasible(self):
        """Generated start must be in Ω_valid."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        report = analyze_cvrp_feasibility(x0, N, max_T, R, demands, cap)
        assert report.is_feasible, f"Generated start not feasible: {report}"

    def test_output_is_binary(self):
        """Output must be a binary vector."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        x0 = generate_random_feasible_start(
            N, max_T, R, demands, cap, seed=123)
        assert all(v in (0, 1) for v in x0)

    def test_correct_length(self):
        """Output length = N * max_T * R."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        assert len(x0) == N * max_T * R

    def test_different_seeds_different_starts(self):
        """Different seeds should produce different starting points."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        x1 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=1)
        x2 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=2)
        # They should differ (with high probability for different seeds)
        assert x1 != x2 or N < 3  # trivial case

    def test_same_seed_same_start(self):
        """Same seed should produce identical starting point."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        x1 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        x2 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        assert x1 == x2

    def test_all_customers_assigned(self):
        """Every customer must be assigned exactly once."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        assignments = _decode_assignments(x0, N, max_T, R)
        assert len(assignments) == N

    def test_feasible_across_multiple_seeds(self):
        """All generated starts should be feasible."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        for seed in range(20):
            x0 = generate_random_feasible_start(
                N, max_T, R, demands, cap, seed=seed)
            report = analyze_cvrp_feasibility(x0, N, max_T, R, demands, cap)
            assert report.is_feasible, f"Seed {seed} produced infeasible start"


class TestMapBasinOfAttraction:
    """Tests for map_basin_of_attraction."""

    def test_returns_correct_structure(self):
        """Result should have expected keys."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        result = map_basin_of_attraction(
            N, max_T, R, demands, cap, Q, n_starts=5, seed_base=42, dist=dist
        )
        assert "fixed_points" in result
        assert "n_distinct_fixed_points" in result
        assert "energy_range" in result
        assert "total_starts" in result
        assert result["total_starts"] == 5

    def test_at_least_one_fixed_point(self):
        """Should find at least one fixed point."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        result = map_basin_of_attraction(
            N, max_T, R, demands, cap, Q, n_starts=5, seed_base=42, dist=dist
        )
        assert result["n_distinct_fixed_points"] >= 1

    def test_basin_sizes_sum_to_total_starts(self):
        """Sum of basin sizes should equal n_starts."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        result = map_basin_of_attraction(
            N, max_T, R, demands, cap, Q, n_starts=10, seed_base=42, dist=dist
        )
        total_basin = sum(fp["basin_size"] for fp in result["fixed_points"])
        assert total_basin == 10

    def test_basin_fractions_sum_to_one(self):
        """Basin fractions should sum to 1.0."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        result = map_basin_of_attraction(
            N, max_T, R, demands, cap, Q, n_starts=10, seed_base=42, dist=dist
        )
        total_frac = sum(fp["basin_fraction"] for fp in result["fixed_points"])
        assert abs(total_frac - 1.0) < 1e-9


class TestAnalyzeBasinStructure:
    """Tests for analyze_basin_structure."""

    def test_single_basin_classification(self):
        """Single fixed point should be classified as 'Single fixed point'."""
        basin_map = {
            "n_distinct_fixed_points": 1,
            "total_starts": 10,
            "fixed_points": [
                {"energy": -100.0, "basin_size": 10, "basin_fraction": 1.0,
                 "convergence_iters": [2, 2, 2, 2, 2, 2, 2, 2, 2, 2]}
            ],
            "energy_range": (-100.0, -100.0),
            "energy_std": 0.0,
        }
        report = analyze_basin_structure(basin_map)
        assert "Single fixed point" in report

    def test_dominant_basin_classification(self):
        """Basin > 80% should be classified as 'Dominant'."""
        basin_map = {
            "n_distinct_fixed_points": 2,
            "total_starts": 10,
            "fixed_points": [
                {"energy": -100.0, "basin_size": 9, "basin_fraction": 0.9,
                 "convergence_iters": [2] * 9},
                {"energy": -80.0, "basin_size": 1, "basin_fraction": 0.1,
                 "convergence_iters": [3]},
            ],
            "energy_range": (-100.0, -80.0),
            "energy_std": 5.0,
        }
        report = analyze_basin_structure(basin_map)
        assert "Dominant" in report


class TestSolutionSignature:
    """Tests for _solution_signature."""

    def test_same_solution_same_signature(self):
        x = [1, 0, 1, 0, 1]
        assert _solution_signature(x) == _solution_signature(x[:])

    def test_different_solution_different_signature(self):
        x1 = [1, 0, 1, 0, 1]
        x2 = [1, 0, 0, 0, 1]
        assert _solution_signature(x1) != _solution_signature(x2)


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 2: Move Completeness
# ══════════════════════════════════════════════════════════════════════════════

class TestDecodeRoutes:
    """Tests for _decode_routes."""

    def test_basic_decoding(self):
        assignments = {0: (0, 0), 1: (1, 0), 2: (0, 1)}
        routes = _decode_routes(assignments, 2)
        assert routes[0] == [(0, 0), (1, 1)]
        assert routes[1] == [(0, 2)]

    def test_empty_route(self):
        assignments = {0: (0, 0)}
        routes = _decode_routes(assignments, 3)
        assert routes[1] == []
        assert routes[2] == []

    def test_sorted_by_position(self):
        assignments = {0: (2, 0), 1: (0, 0), 2: (1, 0)}
        routes = _decode_routes(assignments, 1)
        positions = [t for t, c in routes[0]]
        assert positions == sorted(positions)


class TestTwoOptIntraRoute:
    """Tests for two_opt_intra_route."""

    def test_preserves_feasibility(self):
        """2-opt should keep solution feasible."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        x_result = two_opt_intra_route(x0, Q, N, max_T, R, demands, cap)
        report = analyze_cvrp_feasibility(x_result, N, max_T, R, demands, cap)
        assert report.is_feasible

    def test_energy_non_increasing(self):
        """2-opt should not increase energy."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        e_before = compute_qubo_energy(x0, Q)
        x_result = two_opt_intra_route(x0, Q, N, max_T, R, demands, cap)
        e_after = compute_qubo_energy(x_result, Q)
        assert e_after <= e_before + 1e-6

    def test_infeasible_input_unchanged(self):
        """Infeasible input should be returned unchanged."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x_bad = [0] * (N * max_T * R)  # all zeros = infeasible
        x_result = two_opt_intra_route(x_bad, Q, N, max_T, R, demands, cap)
        assert x_result == x_bad


class TestOrOptMove:
    """Tests for or_opt_move."""

    def test_preserves_feasibility(self):
        """Or-opt should keep solution feasible."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        x_result = or_opt_move(x0, Q, N, max_T, R, demands, cap)
        report = analyze_cvrp_feasibility(x_result, N, max_T, R, demands, cap)
        assert report.is_feasible

    def test_energy_non_increasing(self):
        """Or-opt should not increase energy."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        e_before = compute_qubo_energy(x0, Q)
        x_result = or_opt_move(x0, Q, N, max_T, R, demands, cap)
        e_after = compute_qubo_energy(x_result, Q)
        assert e_after <= e_before + 1e-6


class TestManifoldLocalSearchExtended:
    """Tests for manifold_local_search_extended (L_Ω^+)."""

    def test_preserves_feasibility(self):
        """Extended search should keep solution feasible."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        x_result = manifold_local_search_extended(
            x0, Q, N, max_T, R, demands, cap, dist=dist)
        report = analyze_cvrp_feasibility(x_result, N, max_T, R, demands, cap)
        assert report.is_feasible

    def test_energy_at_least_as_good_as_basic(self):
        """Extended should produce <= distance than basic (more moves available)."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        x_basic = manifold_local_search(
            x0, Q, N, max_T, R, demands, cap, dist=dist)
        x_extended = manifold_local_search_extended(
            x0, Q, N, max_T, R, demands, cap, dist=dist)
        # Compare distance, not energy (we optimize distance for feasible)
        from core.coupled_fixpoint import _total_route_distance
        a_basic = _decode_assignments(x_basic, N, max_T, R)
        a_extended = _decode_assignments(x_extended, N, max_T, R)
        d_basic = _total_route_distance(a_basic, dist) if len(
            a_basic) >= N else float('inf')
        d_extended = _total_route_distance(a_extended, dist) if len(
            a_extended) >= N else float('inf')
        assert d_extended <= d_basic + 1e-6


class TestMoveCompletenessCheck:
    """Tests for check_move_completeness."""

    def test_returns_correct_structure(self):
        """Result should have expected keys."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        result = check_move_completeness(
            N, max_T, R, demands, cap, Q, n_trials=5, seed_base=42, dist=dist
        )
        assert "basic_energies" in result
        assert "extended_energies" in result
        assert "completeness_verdict" in result
        assert len(result["basic_energies"]) == 5
        assert len(result["extended_energies"]) == 5

    def test_extended_never_worse(self):
        """Extended moves should never produce worse distance than basic."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        from core.coupled_fixpoint import _total_route_distance
        for seed in range(10):
            x0 = generate_random_feasible_start(
                N, max_T, R, demands, cap, seed=42 + seed)
            x_basic = manifold_local_search(
                x0, Q, N, max_T, R, demands, cap, dist=dist)
            x_extended = manifold_local_search_extended(
                x0, Q, N, max_T, R, demands, cap, dist=dist)
            a_b = _decode_assignments(x_basic, N, max_T, R)
            a_e = _decode_assignments(x_extended, N, max_T, R)
            d_b = _total_route_distance(a_b, dist) if len(
                a_b) >= N else float('inf')
            d_e = _total_route_distance(a_e, dist) if len(
                a_e) >= N else float('inf')
            # Extended should be at least as good (lower distance)
            assert d_e <= d_b + 1e-6


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 3: Scaling
# ══════════════════════════════════════════════════════════════════════════════

class TestGenerateRandomCVRPInstance:
    """Tests for generate_random_cvrp_instance."""

    def test_correct_dimensions(self):
        """Distance matrix should be (N+1) × (N+1)."""
        dist, demands, cap, R = generate_random_cvrp_instance(10, seed=42)
        assert len(dist) == 11
        assert len(dist[0]) == 11
        assert len(demands) == 10

    def test_symmetric_distances(self):
        """Distance matrix should be symmetric."""
        dist, demands, cap, R = generate_random_cvrp_instance(10, seed=42)
        for i in range(len(dist)):
            for j in range(len(dist)):
                assert abs(dist[i][j] - dist[j][i]) < 1e-9

    def test_zero_diagonal(self):
        """Distance from node to itself should be 0."""
        dist, demands, cap, R = generate_random_cvrp_instance(10, seed=42)
        for i in range(len(dist)):
            assert dist[i][i] == 0.0

    def test_positive_demands(self):
        """All demands should be positive."""
        dist, demands, cap, R = generate_random_cvrp_instance(10, seed=42)
        assert all(d > 0 for d in demands)

    def test_capacity_sufficient_for_at_least_one_customer(self):
        """Capacity should be ≥ max single demand."""
        dist, demands, cap, R = generate_random_cvrp_instance(10, seed=42)
        assert cap >= max(demands)

    def test_deterministic_with_seed(self):
        """Same seed should produce same instance."""
        d1, dem1, c1, r1 = generate_random_cvrp_instance(10, seed=42)
        d2, dem2, c2, r2 = generate_random_cvrp_instance(10, seed=42)
        assert d1 == d2
        assert dem1 == dem2
        assert c1 == c2


class TestScalingAnalysis:
    """Tests for scaling_analysis (lightweight)."""

    def test_small_scaling(self):
        """Should work for small instances."""
        from core.coupled_fixpoint import scaling_analysis, format_scaling_report
        result = scaling_analysis(
            instance_sizes=[5, 8],
            n_starts=2,
            seed_base=42
        )
        assert len(result["results"]) == 2
        assert "scaling_exponent" in result
        # Report should be formattable
        report = format_scaling_report(result)
        assert "Scaling" in report


# ══════════════════════════════════════════════════════════════════════════════
# Open Problem 4: Global Optimality Bound
# ══════════════════════════════════════════════════════════════════════════════

class TestComputeLPLowerBound:
    """Tests for compute_lp_lower_bound."""

    def test_lower_bound_leq_actual_energy(self):
        """LP bound should be ≤ any feasible solution energy."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        lb = compute_lp_lower_bound(Q, len(Q))
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        energy = compute_qubo_energy(x0, Q)
        assert lb <= energy + 1e-6

    def test_zero_matrix_zero_bound(self):
        """Zero Q should give zero lower bound."""
        Q = [[0.0] * 5 for _ in range(5)]
        lb = compute_lp_lower_bound(Q, 5)
        assert lb == 0.0

    def test_negative_diagonal(self):
        """Negative diagonal should contribute to lower bound."""
        Q = [[-1.0, 0], [0, -2.0]]
        lb = compute_lp_lower_bound(Q, 2)
        assert lb == -3.0  # min(0,-1) + min(0,-2) = -1 + -2 = -3


class TestComputeGreedyLowerBound:
    """Tests for compute_greedy_lower_bound."""

    def test_positive_distance(self):
        """Greedy solution should have positive total distance."""
        dist = [
            [0.0, 30.0, 50.0],
            [30.0, 0.0, 25.0],
            [50.0, 25.0, 0.0],
        ]
        demands = [10.0, 15.0]
        result = compute_greedy_lower_bound(2, demands, dist)
        assert result > 0

    def test_returns_to_depot(self):
        """Greedy should include return to depot."""
        dist = [
            [0.0, 10.0],
            [10.0, 0.0],
        ]
        demands = [5.0]
        result = compute_greedy_lower_bound(1, demands, dist)
        # depot → customer → depot = 10 + 10 = 20
        assert abs(result - 20.0) < 1e-6


class TestComputeOptimalityGap:
    """Tests for compute_optimality_gap."""

    def test_returns_correct_structure(self):
        """Result should have expected keys."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        conv = manifold_iteration(x0, Q, N, max_T, R, demands, cap, dist=dist)
        result = compute_optimality_gap(
            N, max_T, R, demands, cap, Q, conv.x_final,
            dist=dist, n_multi_start=3, seed_base=42
        )
        assert "H_star" in result
        assert "lp_lower_bound" in result
        assert "absolute_gap" in result
        assert "relative_gap_pct" in result

    def test_gap_non_negative(self):
        """Gap should be ≥ 0 (LB ≤ H*)."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        conv = manifold_iteration(x0, Q, N, max_T, R, demands, cap, dist=dist)
        result = compute_optimality_gap(
            N, max_T, R, demands, cap, Q, conv.x_final,
            dist=dist, n_multi_start=3, seed_base=42
        )
        assert result["absolute_gap"] >= -1e-6

    def test_multi_start_best_leq_our_solution(self):
        """Multi-start best should be ≤ our single-start solution."""
        N, max_T, R, demands, cap, dist = _small_cvrp()
        Q = _build_Q(N, max_T, R, dist)
        x0 = generate_random_feasible_start(N, max_T, R, demands, cap, seed=42)
        conv = manifold_iteration(x0, Q, N, max_T, R, demands, cap, dist=dist)
        result = compute_optimality_gap(
            N, max_T, R, demands, cap, Q, conv.x_final,
            dist=dist, n_multi_start=5, seed_base=42
        )
        assert result["multi_start_best"] <= result["H_star"] + 1e-6


class TestFormatOptimalityReport:
    """Tests for format_optimality_report."""

    def test_report_contains_key_info(self):
        """Report should contain energy and gap information."""
        gap_result = {
            "H_star": -100.0,
            "lp_lower_bound": -120.0,
            "greedy_upper_bound": -90.0,
            "multi_start_best": -105.0,
            "absolute_gap": 20.0,
            "relative_gap_pct": 16.67,
            "n_distinct_solutions": 3,
        }
        report = format_optimality_report(gap_result)
        assert "-100.00" in report
        assert "-120.00" in report
        assert "GOOD QUALITY" in report
