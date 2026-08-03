"""
Tests for Phase 2: Benchmark Comparison (Classical CVRP Heuristics).

Tests classical heuristics (NN, 2-opt, Or-opt) and comparison framework.
"""
import pytest
from typing import List, Tuple


# ── Helper: small CVRP instance ──────────────────────────────────────────────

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
    return dist, demands, capacity


# ═══════════════════════════════════════════════════════════════════════════
# Test: Nearest-Neighbor CVRP
# ═══════════════════════════════════════════════════════════════════════════

class TestNearestNeighborCVRP:
    """Tests for nearest_neighbor_cvrp."""

    def test_all_customers_visited(self):
        from core.coupled_fixpoint import nearest_neighbor_cvrp
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        total_dist, routes = nearest_neighbor_cvrp(n, demands, dist, capacity)

        visited = set()
        for r in routes:
            visited.update(r)
        assert visited == set(range(1, n + 1))

    def test_capacity_respected(self):
        from core.coupled_fixpoint import nearest_neighbor_cvrp
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        _, routes = nearest_neighbor_cvrp(n, demands, dist, capacity)

        for r in routes:
            route_demand = sum(demands[c - 1] for c in r)
            assert route_demand <= capacity + 1e-9

    def test_positive_distance(self):
        from core.coupled_fixpoint import nearest_neighbor_cvrp
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        total_dist, _ = nearest_neighbor_cvrp(n, demands, dist, capacity)
        assert total_dist > 0

    def test_single_customer(self):
        from core.coupled_fixpoint import nearest_neighbor_cvrp
        dist = [[0.0, 10.0], [10.0, 0.0]]
        demands = [5.0]
        capacity = 10.0
        total_dist, routes = nearest_neighbor_cvrp(1, demands, dist, capacity)
        assert len(routes) == 1
        assert routes[0] == [1]
        assert abs(total_dist - 20.0) < 1e-9  # depot→1→depot


# ═══════════════════════════════════════════════════════════════════════════
# Test: 2-opt CVRP
# ═══════════════════════════════════════════════════════════════════════════

class TestTwoOptCVRP:
    """Tests for two_opt_cvrp."""

    def test_improves_or_maintains_distance(self):
        from core.coupled_fixpoint import two_opt_cvrp
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        from core.coupled_fixpoint import nearest_neighbor_cvrp
        nn_dist, nn_routes = nearest_neighbor_cvrp(n, demands, dist, capacity)
        imp_dist, imp_routes = two_opt_cvrp(dist, nn_routes)
        assert imp_dist <= nn_dist + 1e-9

    def test_preserves_all_customers(self):
        from core.coupled_fixpoint import two_opt_cvrp, nearest_neighbor_cvrp
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        _, nn_routes = nearest_neighbor_cvrp(n, demands, dist, capacity)
        _, imp_routes = two_opt_cvrp(dist, nn_routes)

        visited = set()
        for r in imp_routes:
            visited.update(r)
        assert visited == set(range(1, n + 1))


# ═══════════════════════════════════════════════════════════════════════════
# Test: Classical CVRP Solve
# ═══════════════════════════════════════════════════════════════════════════

class TestClassicalCVRPSolve:
    """Tests for classical_cvrp_solve."""

    def test_returns_correct_structure(self):
        from core.coupled_fixpoint import classical_cvrp_solve
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        result = classical_cvrp_solve(n, demands, dist, capacity)

        assert "method" in result
        assert "total_distance" in result
        assert "routes" in result
        assert "n_routes" in result
        assert "time_ms" in result
        assert result["total_distance"] > 0
        assert result["time_ms"] >= 0

    def test_all_customers_in_routes(self):
        from core.coupled_fixpoint import classical_cvrp_solve
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        result = classical_cvrp_solve(n, demands, dist, capacity)

        visited = set()
        for r in result["routes"]:
            visited.update(r)
        assert visited == set(range(1, n + 1))

    def test_capacity_constraints(self):
        from core.coupled_fixpoint import classical_cvrp_solve
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        result = classical_cvrp_solve(n, demands, dist, capacity)

        for r in result["routes"]:
            route_demand = sum(demands[c - 1] for c in r)
            assert route_demand <= capacity + 1e-9


# ═══════════════════════════════════════════════════════════════════════════
# Test: Benchmark Comparison
# ═══════════════════════════════════════════════════════════════════════════

class TestBenchmarkComparison:
    """Tests for benchmark_comparison."""

    def test_returns_correct_structure(self):
        from core.coupled_fixpoint import benchmark_comparison
        dist, demands, capacity = _small_cvrp()
        n = len(demands)
        max_positions = 4
        n_routes = 4

        result = benchmark_comparison(
            n, max_positions, n_routes, demands, capacity, dist,
            n_starts=3, seed_base=42
        )

        assert "instance" in result
        assert "qubo" in result
        assert "classical" in result
        assert "comparison" in result
        assert result["comparison"]["distance_ratio"] > 0
        assert result["comparison"]["winner_quality"] in [
            "QUBO", "CLASSICAL", "TIE"]
        assert result["comparison"]["winner_speed"] in ["QUBO", "CLASSICAL"]

    def test_qubo_and_classical_both_find_solutions(self):
        from core.coupled_fixpoint import benchmark_comparison
        dist, demands, capacity = _small_cvrp()
        n = len(demands)

        result = benchmark_comparison(
            n, 4, 4, demands, capacity, dist, n_starts=3
        )

        assert result["qubo"]["best_distance"] < float("inf")
        assert result["classical"]["total_distance"] > 0


# ═══════════════════════════════════════════════════════════════════════════
# Test: Format Benchmark Report
# ═══════════════════════════════════════════════════════════════════════════

class TestFormatBenchmarkReport:
    """Tests for format_benchmark_report."""

    def test_report_contains_key_info(self):
        from core.coupled_fixpoint import benchmark_comparison, format_benchmark_report
        dist, demands, capacity = _small_cvrp()
        n = len(demands)

        result = benchmark_comparison(
            n, 4, 4, demands, capacity, dist, n_starts=2)
        report = format_benchmark_report(result)

        assert "QUBO" in report
        assert "Classical" in report
        assert "Distance ratio" in report
        assert "Assessment" in report
