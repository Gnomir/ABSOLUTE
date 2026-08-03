# -*- coding: utf-8 -*-
"""
Feasibility Projection Operator Tests

Tests cover:
- FeasibilityReport / ProjectionResult data structures
- analyze_cvrp_feasibility: unvisited, duplicates, capacity, position conflicts
- project_cvrp_feasible: projection operator Π(x) → x' ∈ Ω_valid
- compute_feasibility_amplitude: P = cos²(α·π/2·d_norm)
- project_and_certify: full pipeline
- Edge cases: already feasible, all unvisited, single customer

Author: Inventor Mironov Mykhailo Viktorovych
"""

from core.feasibility_projection import (
    FeasibilityReport,
    ProjectionResult,
    analyze_cvrp_feasibility,
    project_cvrp_feasible,
    compute_feasibility_amplitude,
    project_and_certify,
)
import math
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_solution(n_customers, max_T, n_routes):
    """Create an all-zeros solution vector."""
    return [0] * (n_customers * max_T * n_routes)


def _set_var(x, i, t, r, max_T, n_routes):
    """Set x_{i,t,r} = 1 in binary vector."""
    idx = i * max_T * n_routes + t * n_routes + r
    x[idx] = 1
    return x


def _idx(i, t, r, max_T, n_routes):
    return i * max_T * n_routes + t * n_routes + r


# ── FeasibilityReport Tests ──────────────────────────────────────────────────

class TestFeasibilityReport:
    """Tests for FeasibilityReport data structure."""

    def test_default_report_is_infeasible(self):
        r = FeasibilityReport()
        assert not r.is_feasible
        assert r.feasibility_distance == 0.0
        assert r.n_unvisited == 0

    def test_str_feasible(self):
        r = FeasibilityReport(is_feasible=True, feasibility_distance=0.0)
        assert "FEASIBLE" in str(r)

    def test_str_infeasible(self):
        r = FeasibilityReport(is_feasible=False, feasibility_distance=5.0)
        assert "INFEASIBLE" in str(r)
        assert "5.0" in str(r)


# ── analyze_cvrp_feasibility Tests ───────────────────────────────────────────

class TestAnalyzeCVRPFeasibility:
    """Tests for CVRP feasibility analysis."""

    def test_all_zeros_all_unvisited(self):
        """All-zero solution: every customer unvisited."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0

        report = analyze_cvrp_feasibility(x, N, max_T, R, demands, capacity)
        assert report.n_unvisited == 3
        assert not report.is_feasible
        assert report.feasibility_distance > 0

    def test_perfect_solution_feasible(self):
        """Each customer assigned exactly once, no violations."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0

        # Customer 0 → pos 0, route 0
        _set_var(x, 0, 0, 0, max_T, R)
        # Customer 1 → pos 1, route 0
        _set_var(x, 1, 1, 0, max_T, R)
        # Customer 2 → pos 0, route 1
        _set_var(x, 2, 0, 1, max_T, R)

        report = analyze_cvrp_feasibility(x, N, max_T, R, demands, capacity)
        assert report.n_unvisited == 0
        assert report.n_duplicates == 0
        assert report.n_capacity_violations == 0
        assert report.is_feasible
        assert report.feasibility_distance == 0.0

    def test_duplicate_customer(self):
        """Customer assigned to two positions → duplicate detected."""
        N, max_T, R = 2, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 10]
        capacity = 30.0

        # Customer 0 → pos 0, route 0 AND pos 1, route 0
        _set_var(x, 0, 0, 0, max_T, R)
        _set_var(x, 0, 1, 0, max_T, R)
        # Customer 1 → pos 0, route 1
        _set_var(x, 1, 0, 1, max_T, R)

        report = analyze_cvrp_feasibility(x, N, max_T, R, demands, capacity)
        assert report.n_duplicates == 1  # one excess assignment
        assert not report.is_feasible

    def test_capacity_violation(self):
        """Route demand exceeds capacity."""
        N, max_T, R = 3, 3, 1
        x = _make_solution(N, max_T, R)
        demands = [20, 20, 20]
        capacity = 30.0  # all 3 on one route = 60 > 30

        _set_var(x, 0, 0, 0, max_T, R)
        _set_var(x, 1, 1, 0, max_T, R)
        _set_var(x, 2, 2, 0, max_T, R)

        report = analyze_cvrp_feasibility(x, N, max_T, R, demands, capacity)
        assert report.n_capacity_violations >= 1
        assert report.total_excess_demand > 0
        assert not report.is_feasible

    def test_position_conflict(self):
        """Two customers at same (position, route) slot."""
        N, max_T, R = 2, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 10]
        capacity = 30.0

        # Both customers at pos 0, route 0
        _set_var(x, 0, 0, 0, max_T, R)
        _set_var(x, 1, 0, 0, max_T, R)

        report = analyze_cvrp_feasibility(x, N, max_T, R, demands, capacity)
        assert not report.is_feasible
        assert report.feasibility_distance > 0


# ── project_cvrp_feasible Tests ──────────────────────────────────────────────

class TestProjectCVRPFeasible:
    """Tests for the projection operator Π(x)."""

    def test_projection_makes_feasible_from_all_zeros(self):
        """Projection should assign all unvisited customers."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0

        x_proj, report = project_cvrp_feasible(
            x, N, max_T, R, demands, capacity
        )
        assert report.n_unvisited == 0
        assert report.is_feasible

    def test_projection_preserves_already_feasible(self):
        """If already feasible, projection should not change much."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0

        _set_var(x, 0, 0, 0, max_T, R)
        _set_var(x, 1, 1, 0, max_T, R)
        _set_var(x, 2, 0, 1, max_T, R)

        x_proj, report = project_cvrp_feasible(
            x, N, max_T, R, demands, capacity
        )
        assert report.is_feasible
        assert report.feasibility_distance == 0.0

    def test_projection_removes_duplicates(self):
        """Duplicate assignments should be resolved."""
        N, max_T, R = 2, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 10]
        capacity = 30.0

        # Customer 0 at two positions
        _set_var(x, 0, 0, 0, max_T, R)
        _set_var(x, 0, 1, 0, max_T, R)
        _set_var(x, 1, 0, 1, max_T, R)

        x_proj, report = project_cvrp_feasible(
            x, N, max_T, R, demands, capacity
        )
        assert report.n_duplicates == 0
        assert report.is_feasible

    def test_projection_fixes_capacity(self):
        """Overloaded routes should be rebalanced."""
        N, max_T, R = 4, 4, 2
        x = _make_solution(N, max_T, R)
        demands = [20, 20, 20, 20]
        capacity = 40.0

        # All 4 on route 0 → demand = 80 > 40
        for i in range(4):
            _set_var(x, i, i, 0, max_T, R)

        x_proj, report = project_cvrp_feasible(
            x, N, max_T, R, demands, capacity
        )
        assert report.n_capacity_violations == 0
        assert report.is_feasible

    def test_projection_output_is_binary(self):
        """Projected solution should contain only 0s and 1s."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0

        x_proj, _ = project_cvrp_feasible(
            x, N, max_T, R, demands, capacity
        )
        assert all(v in (0, 1) for v in x_proj)

    def test_projection_output_correct_length(self):
        """Projected vector should have correct size."""
        N, max_T, R = 5, 4, 3
        x = _make_solution(N, max_T, R)
        demands = [10, 10, 10, 10, 10]
        capacity = 25.0

        x_proj, _ = project_cvrp_feasible(
            x, N, max_T, R, demands, capacity
        )
        assert len(x_proj) == N * max_T * R


# ── compute_feasibility_amplitude Tests ──────────────────────────────────────

class TestComputeFeasibilityAmplitude:
    """Tests for feasibility-based amplitude."""

    def test_feasible_gives_p_one(self):
        """d=0 → P = cos²(0) = 1.0."""
        amp, eps, theta = compute_feasibility_amplitude(0.0, 100)
        assert amp == pytest.approx(1.0, abs=1e-10)

    def test_infeasible_gives_less_than_one(self):
        """d>0 → P < 1.0."""
        amp, _, _ = compute_feasibility_amplitude(10.0, 100, sensitivity=5.0)
        assert amp < 1.0
        assert amp >= 0.0

    def test_higher_distance_lower_amplitude(self):
        """Larger d → smaller P (monotonically decreasing for d_norm ∈ [0,1])."""
        amp_small, _, _ = compute_feasibility_amplitude(
            5.0, 100, sensitivity=5.0)
        amp_large, _, _ = compute_feasibility_amplitude(
            50.0, 100, sensitivity=5.0)
        assert amp_small > amp_large

    def test_amplitude_bounded_zero_one(self):
        """P ∈ [0, 1] for any input."""
        for d in [0.0, 1.0, 10.0, 100.0, 1000.0]:
            amp, _, _ = compute_feasibility_amplitude(d, 50, sensitivity=5.0)
            assert 0.0 <= amp <= 1.0

    def test_sensitivity_effect(self):
        """Higher sensitivity → lower P for same distance."""
        amp_low, _, _ = compute_feasibility_amplitude(
            10.0, 100, sensitivity=1.0)
        amp_high, _, _ = compute_feasibility_amplitude(
            10.0, 100, sensitivity=5.0)
        assert amp_low > amp_high


# ── project_and_certify Tests ────────────────────────────────────────────────

class TestProjectAndCertify:
    """Tests for full projection pipeline."""

    def test_full_pipeline_produces_feasible(self):
        """Full pipeline should yield feasible solution."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0
        Q = [[0.0] * (N * max_T * R) for _ in range(N * max_T * R)]

        result = project_and_certify(
            x, Q, N, max_T, R, demands, capacity
        )
        assert isinstance(result, ProjectionResult)
        assert result.feasibility_after == 0.0
        assert result.amplitude_after == pytest.approx(1.0, abs=1e-10)

    def test_pipeline_computes_hamming(self):
        """Hamming distance should be ≥ 0."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0
        Q = [[0.0] * (N * max_T * R) for _ in range(N * max_T * R)]

        result = project_and_certify(
            x, Q, N, max_T, R, demands, capacity
        )
        assert result.hamming_distance >= 0

    def test_pipeline_amplitude_before_less_than_after(self):
        """Infeasible → feasible: amplitude should improve."""
        N, max_T, R = 3, 3, 2
        x = _make_solution(N, max_T, R)
        demands = [10, 15, 12]
        capacity = 30.0
        Q = [[0.0] * (N * max_T * R) for _ in range(N * max_T * R)]

        result = project_and_certify(
            x, Q, N, max_T, R, demands, capacity
        )
        assert result.amplitude_before < result.amplitude_after


# ── Run ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
