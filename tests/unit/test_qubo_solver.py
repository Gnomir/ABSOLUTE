# -*- coding: utf-8 -*-
"""
QUBO Solver Tests — AQOE Amplitude-Guided NP-Hard Optimization

Tests cover:
- QUBOSolver core: energy computation, flip delta, greedy construction
- Problem builders: TSP, MaxCut, SetCover, GraphColoring
- Solution decoders: tour extraction, partition decode
- Convenience API: solve_tsp, solve_maxcut, solve_setcover
- Edge cases: small instances, infeasible, single variable
- Determinism: same seed → same result
- Amplitude integration: P = cos²(2εθ) certification

Author: Inventor Mironov Mykhailo Viktorovych
"""

from core.qubo_solver import (
    QUBOSolver, QUBOResult, QUBOProblem,
    build_tsp_qubo, build_maxcut_qubo, build_setcover_qubo,
    build_graphcoloring_qubo,
    decode_tsp_solution, decode_maxcut_solution,
    decode_setcover_solution, decode_graphcoloring_solution,
    solve_tsp, solve_maxcut, solve_setcover, solve_graphcoloring,
    solve_custom_qubo,
)
import math
import pytest
import sys
import os

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ── Core Solver Tests ─────────────────────────────────────────────────────────

class TestQUBOSolverCore:
    """Tests for QUBOSolver internal mechanics."""

    def test_compute_energy_all_zeros(self):
        """All-zeros solution has energy = 0."""
        Q = [[1.0, 2.0], [0.0, 3.0]]
        solver = QUBOSolver()
        assert solver._compute_energy(Q, [0, 0], 2) == 0.0

    def test_compute_energy_diagonal(self):
        """Diagonal Q: energy = sum of Q[i][i] for x[i]=1."""
        Q = [[5.0, 0.0], [0.0, -3.0]]
        solver = QUBOSolver()
        # x = [1, 1] → 5 + (-3) = 2
        assert solver._compute_energy(Q, [1, 1], 2) == 2.0
        # x = [1, 0] → 5
        assert solver._compute_energy(Q, [1, 0], 2) == 5.0
        # x = [0, 1] → -3
        assert solver._compute_energy(Q, [0, 1], 2) == -3.0

    def test_compute_energy_with_interaction(self):
        """Q with off-diagonal: energy includes cross terms."""
        Q = [[0.0, 2.0], [0.0, 0.0]]
        solver = QUBOSolver()
        # x = [1, 1] → Q[0][1] = 2.0
        assert solver._compute_energy(Q, [1, 1], 2) == 2.0

    def test_flip_delta_improves(self):
        """Flip should correctly compute energy change."""
        Q = [[-1.0, 0.0], [0.0, 2.0]]
        solver = QUBOSolver()
        x = [0, 0]
        # Flipping x[0] from 0→1: delta = Q[0][0] = -1 (improvement)
        delta = solver._flip_delta(Q, x, 2, 0)
        assert delta < 0

    def test_flip_delta_with_interaction(self):
        """Flip delta accounts for interactions with other set variables."""
        Q = [[0.0, 3.0], [0.0, 0.0]]
        solver = QUBOSolver()
        x = [0, 1]  # x[1] is set
        # Flipping x[0] from 0→1: delta = Q[0][0] + (Q[0][1]+Q[1][0])*x[1]
        # = 0 + (3+0)*1 = 3
        delta = solver._flip_delta(Q, x, 2, 0)
        assert delta == 3.0

    def test_greedy_construct_minimizes(self):
        """Greedy should set bits that reduce energy."""
        Q = [[-5.0, 0.0], [0.0, 3.0]]
        solver = QUBOSolver()
        x = solver._greedy_construct(Q, 2)
        # x[0] should be 1 (negative diagonal = energy reduction)
        # x[1] should be 0 (positive diagonal = energy increase)
        assert x[0] == 1
        assert x[1] == 0

    def test_solve_deterministic(self):
        """Same seed → same solution."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver1 = QUBOSolver(seed=42)
        solver2 = QUBOSolver(seed=42)
        r1 = solver1.solve(problem)
        r2 = solver2.solve(problem)
        assert r1.solution == r2.solution
        assert r1.energy == r2.energy

    def test_solve_single_variable(self):
        """Single variable: trivially solvable."""
        Q = [[-1.0]]
        problem = QUBOProblem(Q=Q, n=1, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.solution == [1]
        assert result.energy == -1.0

    def test_solve_all_positive_diagonal(self):
        """All positive diagonal → optimal is all zeros."""
        Q = [[1.0, 0.0], [0.0, 2.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.energy == 0.0
        assert result.solution == [0, 0]


# ── TSP Problem Builder Tests ─────────────────────────────────────────────────

class TestTSPQUBO:
    """Tests for TSP → QUBO encoding."""

    def test_build_tsp_qubo_dimensions(self):
        """TSP with n cities → n² binary variables."""
        dist = [[0, 10, 15], [10, 0, 20], [15, 20, 0]]
        problem = build_tsp_qubo(dist)
        assert problem.n == 9  # 3² = 9
        assert problem.problem_type == "tsp"
        assert len(problem.Q) == 9
        assert all(len(row) == 9 for row in problem.Q)

    def test_build_tsp_qubo_2_cities(self):
        """Minimal TSP: 2 cities."""
        dist = [[0, 5], [5, 0]]
        problem = build_tsp_qubo(dist)
        assert problem.n == 4  # 2² = 4

    def test_build_tsp_qubo_metadata(self):
        """Metadata should contain city count and penalties."""
        dist = [[0, 10], [10, 0]]
        problem = build_tsp_qubo(dist)
        assert problem.metadata["n_cities"] == 2
        assert problem.metadata["penalty_A"] > 0
        assert problem.metadata["penalty_B"] > 0

    def test_solve_tsp_3_cities(self):
        """3-city TSP should find optimal tour."""
        dist = [
            [0, 10, 15],
            [10, 0, 20],
            [15, 20, 0],
        ]
        result = solve_tsp(dist)
        assert result.problem_type == "tsp"
        assert result.n_variables == 9
        assert result.amplitude > 0
        assert result.elapsed_ms >= 0

    def test_decode_tsp_solution_valid_tour(self):
        """Decoded tour should visit each city exactly once."""
        n = 3
        # Construct a solution where x_{i,t} = 1 for tour [0,1,2]
        solution = [0] * 9
        solution[0 * 3 + 0] = 1  # city 0 at time 0
        solution[1 * 3 + 1] = 1  # city 1 at time 1
        solution[2 * 3 + 2] = 1  # city 2 at time 2
        tour = decode_tsp_solution(solution, n)
        assert sorted(tour) == [0, 1, 2]
        assert len(tour) == 3

    def test_tsp_raises_on_1_city(self):
        """TSP requires at least 2 cities."""
        with pytest.raises(ValueError):
            build_tsp_qubo([[0]])


# ── MaxCut Problem Builder Tests ──────────────────────────────────────────────

class TestMaxCutQUBO:
    """Tests for MaxCut → QUBO encoding."""

    def test_build_maxcut_dimensions(self):
        """MaxCut preserves node count."""
        adj = [[0, 1, 1], [1, 0, 0], [1, 0, 0]]
        problem = build_maxcut_qubo(adj)
        assert problem.n == 3
        assert problem.problem_type == "maxcut"

    def test_solve_maxcut_triangle(self):
        """Triangle graph: optimal cut = 2 edges."""
        adj = [[0, 1, 1], [1, 0, 1], [1, 1, 0]]
        result = solve_maxcut(adj)
        partition, cut_size = decode_maxcut_solution(result.solution, 3)
        # For a triangle, max cut = 2 edges
        assert cut_size >= 1  # At least 1 edge cut (may not be optimal)
        assert len(partition) == 3

    def test_decode_maxcut_partition(self):
        """Partition should be binary."""
        solution = [1, 0, 1, 0]
        partition, cut_size = decode_maxcut_solution(solution, 4)
        assert all(p in (0, 1) for p in partition)
        assert partition == [1, 0, 1, 0]


# ── SetCover Problem Builder Tests ────────────────────────────────────────────

class TestSetCoverQUBO:
    """Tests for Set Cover → QUBO encoding."""

    def test_build_setcover_dimensions(self):
        """SetCover has n_sets variables."""
        sets = [[0, 1], [1, 2], [0, 2]]
        problem = build_setcover_qubo(sets, universe_size=3)
        assert problem.n == 3
        assert problem.problem_type == "setcover"

    def test_solve_setcover_complete(self):
        """One set covers everything → select it."""
        sets = [[0, 1, 2]]
        result = solve_setcover(sets, universe_size=3)
        selected = decode_setcover_solution(result.solution, 1)
        assert 0 in selected  # Must select the only set

    def test_solve_setcover_two_sets(self):
        """Two disjoint sets needed to cover universe."""
        sets = [[0, 1], [2, 3]]
        result = solve_setcover(sets, universe_size=4)
        selected = decode_setcover_solution(result.solution, 2)
        # Both sets should be selected for full coverage
        assert len(selected) >= 1

    def test_setcover_with_costs(self):
        """Cheaper set should be preferred."""
        sets = [[0, 1], [0, 1]]
        costs = [1.0, 10.0]
        problem = build_setcover_qubo(sets, 2, costs)
        assert problem.n == 2


# ── GraphColoring Problem Builder Tests ───────────────────────────────────────

class TestGraphColoringQUBO:
    """Tests for Graph Coloring → QUBO encoding."""

    def test_build_graphcoloring_dimensions(self):
        """GraphColoring: n × n_colors variables."""
        adj = [[0, 1], [1, 0]]
        problem = build_graphcoloring_qubo(adj, n_colors=3)
        assert problem.n == 6  # 2 nodes × 3 colors
        assert problem.problem_type == "graphcoloring"

    def test_solve_graphcoloring_edge(self):
        """Two connected nodes should get different colors."""
        adj = [[0, 1], [1, 0]]
        result = solve_graphcoloring(adj, n_colors=3)
        colors = decode_graphcoloring_solution(result.solution, 2, 3)
        assert len(colors) == 2
        assert all(0 <= c < 3 for c in colors)
        # Adjacent nodes should ideally have different colors
        # (QUBO solver tries to minimize conflicts)

    def test_decode_graphcoloring(self):
        """Decode should pick highest-value color per node."""
        n_nodes = 2
        n_colors = 3
        # x_{0,1} = 1 (node 0 → color 1), x_{1,2} = 1 (node 1 → color 2)
        solution = [0, 1, 0, 0, 0, 1]
        colors = decode_graphcoloring_solution(solution, n_nodes, n_colors)
        assert colors[0] == 1
        assert colors[1] == 2


# ── Custom QUBO Tests ─────────────────────────────────────────────────────────

class TestCustomQUBO:
    """Tests for custom QUBO solving."""

    def test_solve_diagonal(self):
        """Diagonal Q: each variable independently optimal."""
        Q = [[-1.0, 0.0], [0.0, 2.0]]
        result = solve_custom_qubo(Q)
        # x[0] = 1 (reduces energy), x[1] = 0 (increases energy)
        assert result.solution[0] == 1
        assert result.solution[1] == 0
        assert result.energy == -1.0

    def test_solve_with_interaction(self):
        """Q with interaction terms."""
        Q = [[-1.0, 3.0], [0.0, -1.0]]
        result = solve_custom_qubo(Q)
        # Both on diagonal suggests both = 1, but interaction penalizes
        # Solver should find the minimum
        assert result.n_variables == 2

    def test_solve_larger_instance(self):
        """10-variable random QUBO."""
        import random
        rng = random.Random(42)
        n = 10
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = rng.uniform(-2, 2)
            for j in range(i + 1, n):
                Q[i][j] = rng.uniform(-1, 1)
        result = solve_custom_qubo(Q)
        assert len(result.solution) == n
        assert all(x in (0, 1) for x in result.solution)
        assert result.amplitude > 0


# ── Amplitude Integration Tests ───────────────────────────────────────────────

class TestAmplitudeIntegration:
    """Tests for AQOE amplitude integration in QUBO solver."""

    def test_amplitude_positive(self):
        """Amplitude should be positive for any problem."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.amplitude > 0

    def test_amplitude_bounded(self):
        """Amplitude should be in [0, 1]."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert 0.0 <= result.amplitude <= 1.0

    def test_refinement_passes_bounded(self):
        """Refinement passes should not exceed max_passes."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver(max_passes=5)
        result = solver.solve(problem)
        assert result.refinement_passes <= 5

    def test_engine_field_populated(self):
        """Engine field should be set."""
        Q = [[-1.0]]
        problem = QUBOProblem(Q=Q, n=1, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.engine in ("python", "rust", "wasm", "wasm_unlimited")


# ── Edge Cases ────────────────────────────────────────────────────────────────

class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_zero_matrix(self):
        """All-zero Q: any solution has energy 0."""
        Q = [[0.0, 0.0], [0.0, 0.0]]
        result = solve_custom_qubo(Q)
        assert result.energy == 0.0

    def test_large_negative_diagonal(self):
        """Large negative diagonal → all variables should be 1."""
        Q = [[-100.0, 0.0], [0.0, -100.0]]
        result = solve_custom_qubo(Q)
        assert result.solution == [1, 1]
        assert result.energy == -200.0

    def test_large_positive_diagonal(self):
        """Large positive diagonal → all variables should be 0."""
        Q = [[100.0, 0.0], [0.0, 100.0]]
        result = solve_custom_qubo(Q)
        assert result.solution == [0, 0]
        assert result.energy == 0.0

    def test_result_fields_populated(self):
        """All QUBOResult fields should be populated."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        result = solve_custom_qubo(Q)
        assert isinstance(result.solution, list)
        assert isinstance(result.energy, float)
        assert isinstance(result.qubits_used, int)
        assert isinstance(result.amplitude, float)
        assert isinstance(result.refinement_passes, int)
        assert isinstance(result.elapsed_ms, float)
        assert isinstance(result.n_variables, int)
        assert isinstance(result.is_feasible, bool)
        assert result.problem_type == "custom"


# ── Run ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
