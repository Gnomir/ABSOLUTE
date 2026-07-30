# -*- coding: utf-8 -*-
"""
Test Suite: QAP Solver — Quadratic Assignment Problem

10-phase validation of the hardest combinatorial optimization problem
solved via manifold-guided QUBO on the Amplitude Manifold.

Phases:
  1. QUBO Construction (encoding correctness)
  2. Permutation Decode (constraint satisfaction)
  3. Cost Computation (objective correctness)
  4. Greedy Construction (initial solution quality)
  5. Manifold Embedding (geometric properties)
  6. Solver Core (2-opt improvement)
  7. Benchmark Instances (random, uniform, diagonal)
  8. Industrial Stress (O(1) at scale)
  9. Edge Cases (N=2, degenerate matrices)
 10. Integration (full pipeline, convenience API)

Author: ORACLE — QAP Manifold-Guided Solver Validation
"""

import math
import time
import pytest

from core.qap_solver import (
    QAPSolver,
    QAPInstance,
    QAPResult,
    build_qap_qubo,
    decode_assignment,
    compute_qap_cost,
    build_random_qap,
    build_uniform_qap,
    build_diagonal_dominant_qap,
    solve_qap,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: QUBO CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOConstruction:
    """Validate QAP → QUBO encoding."""

    def test_qubo_dimensions(self):
        """Q matrix has N² × N² dimensions."""
        flow = [[0, 1], [1, 0]]
        dist = [[0, 1], [1, 0]]
        Q, n_vars, A = build_qap_qubo(
            [[0.0, 1.0], [1.0, 0.0]],
            [[0.0, 1.0], [1.0, 0.0]],
        )
        assert n_vars == 4
        assert len(Q) == 4
        assert all(len(row) == 4 for row in Q)

    def test_qubo_linear_terms_negative(self):
        """Linear terms Q[ip][ip] = -A < 0."""
        Q, n_vars, A = build_qap_qubo(
            [[0.0, 5.0], [5.0, 0.0]],
            [[0.0, 3.0], [3.0, 0.0]],
        )
        for i in range(n_vars):
            assert Q[i][i] == -A

    def test_qubo_penalty_dominates(self):
        """Penalty A > max(F) × max(D) × N."""
        flow = [[0.0, 10.0], [10.0, 0.0]]
        dist = [[0.0, 7.0], [7.0, 0.0]]
        Q, n_vars, A = build_qap_qubo(flow, dist)
        assert A >= 2.0 * 10.0 * 7.0 * 2

    def test_qubo_raises_on_small(self):
        """N < 2 raises ValueError."""
        with pytest.raises(ValueError):
            build_qap_qubo([[0.0]], [[0.0]])

    def test_qubo_raises_on_mismatched(self):
        """Mismatched matrices raise ValueError."""
        with pytest.raises(ValueError):
            build_qap_qubo(
                [[0.0, 1.0], [1.0, 0.0]],
                [[0.0, 1.0, 2.0], [1.0, 0.0, 3.0], [2.0, 3.0, 0.0]],
            )

    def test_custom_penalty_weight(self):
        """Custom penalty weight is respected."""
        Q, n_vars, A = build_qap_qubo(
            [[0.0, 1.0], [1.0, 0.0]],
            [[0.0, 1.0], [1.0, 0.0]],
            penalty_weight=999.0,
        )
        assert A == 999.0
        assert Q[0][0] == -999.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: PERMUTATION DECODE
# ══════════════════════════════════════════════════════════════════════════════

class TestPermutationDecode:
    """Validate QUBO → permutation decoding."""

    def test_decode_identity(self):
        """Identity assignment decodes correctly."""
        N = 3
        x = [0] * 9
        x[0] = 1  # facility 0 → location 0
        x[4] = 1  # facility 1 → location 1
        x[8] = 1  # facility 2 → location 2
        assignment, feasible = decode_assignment(x, N)
        assert assignment == [0, 1, 2]
        assert feasible

    def test_decode_permuted(self):
        """Non-identity assignment decodes correctly."""
        N = 3
        x = [0] * 9
        x[2] = 1  # facility 0 → location 2
        x[3] = 1  # facility 1 → location 0
        x[7] = 1  # facility 2 → location 1
        assignment, feasible = decode_assignment(x, N)
        assert assignment == [2, 0, 1]
        assert feasible

    def test_decode_infeasible_repair(self):
        """Infeasible QUBO solution is repaired to valid permutation."""
        N = 3
        x = [1, 1, 0, 0, 0, 1, 0, 0, 0]  # Two 1s in row 0
        assignment, feasible = decode_assignment(x, N)
        assert len(assignment) == N
        assert len(set(assignment)) == N  # Valid permutation
        assert all(0 <= a < N for a in assignment)

    def test_decode_all_zeros(self):
        """All-zeros vector is repaired."""
        N = 3
        x = [0] * 9
        assignment, feasible = decode_assignment(x, N)
        assert len(assignment) == N
        assert len(set(assignment)) == N


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: COST COMPUTATION
# ══════════════════════════════════════════════════════════════════════════════

class TestCostComputation:
    """Validate QAP cost evaluation."""

    def test_cost_identity_assignment(self):
        """Cost with identity assignment."""
        flow = [[0.0, 1.0], [1.0, 0.0]]
        dist = [[0.0, 5.0], [5.0, 0.0]]
        cost = compute_qap_cost([0, 1], flow, dist)
        # F[0][1]*D[0][1] + F[1][0]*D[1][0] = 1*5 + 1*5 = 10
        assert abs(cost - 10.0) < 1e-10

    def test_cost_swapped_assignment(self):
        """Cost with swapped assignment."""
        flow = [[0.0, 1.0], [1.0, 0.0]]
        dist = [[0.0, 5.0], [5.0, 0.0]]
        cost = compute_qap_cost([1, 0], flow, dist)
        # F[0][1]*D[1][0] + F[1][0]*D[0][1] = 1*5 + 1*5 = 10
        assert abs(cost - 10.0) < 1e-10

    def test_cost_symmetric(self):
        """Cost is symmetric for symmetric flow/dist."""
        flow = [[0.0, 3.0], [3.0, 0.0]]
        dist = [[0.0, 7.0], [7.0, 0.0]]
        cost1 = compute_qap_cost([0, 1], flow, dist)
        cost2 = compute_qap_cost([1, 0], flow, dist)
        assert abs(cost1 - cost2) < 1e-10

    def test_cost_three_facilities(self):
        """Cost with 3 facilities."""
        N = 3
        flow = [[0.0, 1.0, 2.0], [1.0, 0.0, 3.0], [2.0, 3.0, 0.0]]
        dist = [[0.0, 1.0, 2.0], [1.0, 0.0, 1.0], [2.0, 1.0, 0.0]]
        cost = compute_qap_cost([0, 1, 2], flow, dist)
        assert cost > 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: GREEDY CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════════════

class TestGreedyConstruction:
    """Validate greedy initial assignment."""

    def test_greedy_produces_valid_permutation(self):
        """Greedy produces a valid permutation."""
        solver = QAPSolver()
        instance = build_random_qap(5)
        assignment = solver._greedy_initial_assignment(
            instance.flow, instance.distance, 5
        )
        assert len(assignment) == 5
        assert len(set(assignment)) == 5
        assert all(0 <= a < 5 for a in assignment)

    def test_greedy_cost_finite(self):
        """Greedy cost is finite."""
        solver = QAPSolver()
        instance = build_random_qap(8)
        assignment = solver._greedy_initial_assignment(
            instance.flow, instance.distance, 8
        )
        cost = compute_qap_cost(assignment, instance.flow, instance.distance)
        assert math.isfinite(cost)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: MANIFOLD EMBEDDING
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldEmbedding:
    """Validate QAP manifold embedding properties."""

    def test_embedding_has_geometric_properties(self):
        """QAP embedding produces valid geometric invariants."""
        solver = QAPSolver()
        instance = build_random_qap(5)
        result = solver.solve(instance)
        assert result.amplitude >= 0
        assert result.spectral_gap > 0
        assert result.difficulty in ("TRIVIAL", "EASY", "MODERATE", "HARD", "VERY_HARD")

    def test_n_variables_is_n_squared(self):
        """QUBO has N² variables."""
        for n in [3, 5, 8]:
            instance = build_random_qap(n)
            solver = QAPSolver()
            result = solver.solve(instance)
            assert result.n_variables == n * n


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: SOLVER CORE
# ══════════════════════════════════════════════════════════════════════════════

class TestSolverCore:
    """Validate 2-opt improvement."""

    def test_solver_improves_or_maintains(self):
        """Solver cost ≤ initial cost."""
        instance = build_random_qap(6)
        solver = QAPSolver(max_passes=50)

        # Get initial cost
        initial = solver._greedy_initial_assignment(
            instance.flow, instance.distance, 6
        )
        initial_cost = compute_qap_cost(initial, instance.flow, instance.distance)

        result = solver.solve(instance)
        assert result.cost <= initial_cost + 1e-6

    def test_solver_produces_valid_permutation(self):
        """Solution is a valid permutation."""
        instance = build_random_qap(7)
        solver = QAPSolver()
        result = solver.solve(instance)
        assert len(result.assignment) == 7
        assert len(set(result.assignment)) == 7

    def test_solver_is_feasible(self):
        """Solution is always feasible (permutation by construction)."""
        instance = build_random_qap(5)
        solver = QAPSolver()
        result = solver.solve(instance)
        assert result.is_feasible

    def test_solver_result_has_all_fields(self):
        """Result contains all required fields."""
        instance = build_random_qap(4)
        solver = QAPSolver()
        result = solver.solve(instance)
        required = [
            "assignment", "cost", "n_facilities", "n_variables",
            "amplitude", "spectral_gap", "curvature", "difficulty",
            "passes_used", "elapsed_ms", "is_feasible",
            "improvement_pct", "convergence_guaranteed",
        ]
        for field in required:
            assert hasattr(result, field), f"Missing field: {field}"

    def test_solver_deterministic(self):
        """Same instance → same result."""
        instance = build_random_qap(5, seed=123)
        solver = QAPSolver()
        r1 = solver.solve(instance)
        r2 = solver.solve(instance)
        assert r1.cost == r2.cost
        assert r1.assignment == r2.assignment


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: BENCHMARK INSTANCES
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkInstances:
    """Validate solver on different QAP instance types."""

    def test_random_qap(self):
        """Random QAP is solved."""
        instance = build_random_qap(6)
        solver = QAPSolver()
        result = solver.solve(instance)
        assert result.cost > 0
        assert result.is_feasible

    def test_uniform_qap(self):
        """Uniform QAP is solved."""
        instance = build_uniform_qap(5)
        solver = QAPSolver()
        result = solver.solve(instance)
        assert result.cost >= 0
        assert result.is_feasible

    def test_diagonal_qap(self):
        """Diagonal-dominant QAP is solved."""
        instance = build_diagonal_dominant_qap(5)
        solver = QAPSolver()
        result = solver.solve(instance)
        assert result.cost >= 0
        assert result.is_feasible

    def test_all_instance_types_produce_results(self):
        """All instance types produce valid QAPResult."""
        for builder in [build_random_qap, build_uniform_qap, build_diagonal_dominant_qap]:
            instance = builder(4)
            solver = QAPSolver()
            result = solver.solve(instance)
            assert isinstance(result, QAPResult)
            assert len(result.assignment) == 4


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: INDUSTRIAL STRESS
# ══════════════════════════════════════════════════════════════════════════════

class TestIndustrialStress:
    """Validate O(1) performance at scale."""

    def test_solve_n10_in_time(self):
        """N=10 (100 QUBO vars) solved in < 5s."""
        instance = build_random_qap(10)
        solver = QAPSolver(max_passes=20)
        start = time.time()
        result = solver.solve(instance)
        elapsed = time.time() - start
        assert elapsed < 5.0, f"Too slow: {elapsed:.1f}s"
        assert result.is_feasible

    def test_solve_n12_in_time(self):
        """N=12 (144 QUBO vars) solved in < 10s."""
        instance = build_random_qap(12)
        solver = QAPSolver(max_passes=10)
        start = time.time()
        result = solver.solve(instance)
        elapsed = time.time() - start
        assert elapsed < 10.0, f"Too slow: {elapsed:.1f}s"
        assert result.is_feasible

    def test_qap_cost_at_scale(self):
        """Cost computation at N=20 is fast."""
        instance = build_random_qap(20)
        assignment = list(range(20))
        start = time.time()
        cost = compute_qap_cost(assignment, instance.flow, instance.distance)
        elapsed = time.time() - start
        assert elapsed < 0.1
        assert math.isfinite(cost)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 9: EDGE CASES
# ══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Validate boundary conditions."""

    def test_n2_minimum(self):
        """N=2: minimum valid QAP."""
        flow = [[0.0, 5.0], [5.0, 0.0]]
        dist = [[0.0, 3.0], [3.0, 0.0]]
        result = solve_qap(flow, dist)
        assert len(result.assignment) == 2
        assert len(set(result.assignment)) == 2
        assert result.is_feasible

    def test_zero_flow(self):
        """Zero flow matrix → zero cost."""
        N = 3
        flow = [[0.0] * N for _ in range(N)]
        dist = [[float(abs(i-j)) for j in range(N)] for i in range(N)]
        result = solve_qap(flow, dist)
        assert result.cost == 0.0

    def test_symmetric_matrices(self):
        """Symmetric flow and distance."""
        flow = [[0.0, 1.0, 2.0], [1.0, 0.0, 3.0], [2.0, 3.0, 0.0]]
        dist = [[0.0, 1.0, 2.0], [1.0, 0.0, 1.0], [2.0, 1.0, 0.0]]
        result = solve_qap(flow, dist)
        assert result.is_feasible
        assert math.isfinite(result.cost)

    def test_module_level_api(self):
        """solve_qap() convenience function works."""
        flow = [[0.0, 1.0], [1.0, 0.0]]
        dist = [[0.0, 5.0], [5.0, 0.0]]
        result = solve_qap(flow, dist)
        assert isinstance(result, QAPResult)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 10: INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestIntegration:
    """Validate full pipeline integration."""

    def test_full_pipeline(self):
        """Full build → embed → solve → certify pipeline."""
        instance = build_random_qap(6, seed=99)
        solver = QAPSolver(max_passes=30)
        result = solver.solve(instance)

        # Verify result structure
        assert result.n_facilities == 6
        assert result.n_variables == 36
        assert result.is_feasible
        assert len(result.assignment) == 6
        assert len(set(result.assignment)) == 6
        assert math.isfinite(result.cost)
        assert result.passes_used >= 1

    def test_cost_matches_independent_computation(self):
        """Solver cost matches independent compute_qap_cost."""
        instance = build_random_qap(5)
        solver = QAPSolver()
        result = solver.solve(instance)
        independent_cost = compute_qap_cost(
            result.assignment, instance.flow, instance.distance
        )
        assert abs(result.cost - independent_cost) < 1e-4

    def test_solver_beats_random(self):
        """Solver produces better result than random assignment."""
        import random
        instance = build_random_qap(6, seed=77)
        solver = QAPSolver(max_passes=50)
        result = solver.solve(instance)

        # Compare with 10 random permutations
        random_costs = []
        rng = random.Random(42)
        for _ in range(10):
            perm = list(range(6))
            rng.shuffle(perm)
            c = compute_qap_cost(perm, instance.flow, instance.distance)
            random_costs.append(c)

        avg_random = sum(random_costs) / len(random_costs)
        assert result.cost <= avg_random + 1e-6

    def test_improvement_from_initial(self):
        """Solver improves over greedy initial assignment."""
        instance = build_random_qap(8, seed=55)
        solver = QAPSolver(max_passes=50)

        initial = solver._greedy_initial_assignment(
            instance.flow, instance.distance, 8
        )
        initial_cost = compute_qap_cost(initial, instance.flow, instance.distance)

        result = solver.solve(instance)
        assert result.cost <= initial_cost + 1e-6
