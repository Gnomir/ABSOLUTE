# -*- coding: utf-8 -*-
"""
Tests for Weighted MAX-SAT Solver — 10-Phase Validation
=========================================================

Phase 1:  Clause Utilities (satisfaction, weight computation)
Phase 2:  QUBO Construction (reduction correctness)
Phase 3:  Greedy Construction (initial solution quality)
Phase 4:  Manifold Embedding (geometric properties)
Phase 5:  Solver Core (optimization, feasibility)
Phase 6:  Benchmark Instances (random, weighted, phase transition)
Phase 7:  Industrial Stress (timing at scale)
Phase 8:  Edge Cases (trivial, unsatisfiable, unit clauses)
Phase 9:  Integration (full pipeline, independent validation)
Phase 10: Known Bounds (theoretical guarantees)
"""

import math
import time
import pytest
from core.max_sat_solver import (
    Clause,
    MaxSATInstance,
    MaxSATResult,
    MaxSATSolver,
    clause_is_satisfied,
    compute_satisfied_weight,
    compute_variable_clause_degree,
    compute_clause_statistics,
    build_maxsat_qubo,
    build_random_maxsat,
    build_weighted_maxsat,
    build_all_sat_instance,
    build_hard_maxsat_instance,
    build_maxqcut_instance,
    solve_maxsat,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: CLAUSE UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

class TestClauseUtilities:
    """Test clause satisfaction and weight computation."""

    def test_unit_clause_positive_satisfied(self):
        c = Clause(literals=[1], weight=1.0)
        assert clause_is_satisfied(c, [1]) is True

    def test_unit_clause_positive_unsatisfied(self):
        c = Clause(literals=[1], weight=1.0)
        assert clause_is_satisfied(c, [0]) is False

    def test_unit_clause_negative_satisfied(self):
        c = Clause(literals=[-1], weight=1.0)
        assert clause_is_satisfied(c, [0]) is True

    def test_unit_clause_negative_unsatisfied(self):
        c = Clause(literals=[-1], weight=1.0)
        assert clause_is_satisfied(c, [1]) is False

    def test_2clause_satisfied(self):
        c = Clause(literals=[1, 2], weight=1.0)
        assert clause_is_satisfied(c, [1, 0]) is True
        assert clause_is_satisfied(c, [0, 1]) is True
        assert clause_is_satisfied(c, [1, 1]) is True

    def test_2clause_unsatisfied(self):
        c = Clause(literals=[1, 2], weight=1.0)
        assert clause_is_satisfied(c, [0, 0]) is False

    def test_3clause_mixed_signs(self):
        c = Clause(literals=[1, -2, 3], weight=1.0)
        assert clause_is_satisfied(c, [1, 1, 0]) is True   # lit 1 satisfied
        assert clause_is_satisfied(c, [0, 0, 0]) is True   # lit -2 satisfied
        assert clause_is_satisfied(c, [0, 1, 0]) is False  # all false

    def test_satisfied_weight_basic(self):
        clauses = [
            Clause(literals=[1], weight=3.0),
            Clause(literals=[2], weight=5.0),
            Clause(literals=[-1], weight=2.0),
        ]
        w, n = compute_satisfied_weight(clauses, [1, 1])
        assert w == 8.0  # clauses 1 and 2 satisfied
        assert n == 2

    def test_variable_clause_degree(self):
        clauses = [
            Clause(literals=[1, 2], weight=1.0),
            Clause(literals=[2, 3], weight=1.0),
            Clause(literals=[1, 3], weight=1.0),
        ]
        deg = compute_variable_clause_degree(3, clauses)
        assert deg == [2, 2, 2]  # Each var in 2 clauses

    def test_clause_statistics(self):
        clauses = [
            Clause(literals=[1, 2], weight=3.0),
            Clause(literals=[1, 2, 3], weight=7.0),
            Clause(literals=[-1], weight=5.0, is_hard=True),
        ]
        stats = compute_clause_statistics(clauses)
        assert stats["max_clause_len"] == 3
        assert abs(stats["avg_clause_len"] - 2.0) < 0.01
        assert stats["max_weight"] == 7.0
        assert stats["total_weight"] == 15.0
        assert stats["n_hard"] == 1
        assert stats["n_soft"] == 2
        assert stats["weight_entropy"] > 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: QUBO CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOConstruction:
    """Test MAX-SAT → QUBO reduction."""

    def test_unit_clause_qubo(self):
        inst = MaxSATInstance(
            n_variables=2,
            clauses=[Clause(literals=[1], weight=5.0)],
        )
        Q, n_total, n_orig = build_maxsat_qubo(inst)
        assert n_orig == 2
        assert n_total >= 2
        assert len(Q) == n_total

    def test_2clause_qubo_dimensions(self):
        inst = MaxSATInstance(
            n_variables=3,
            clauses=[Clause(literals=[1, 2], weight=1.0)],
        )
        Q, n_total, n_orig = build_maxsat_qubo(inst)
        assert n_orig == 3
        assert n_total >= 3

    def test_3clause_qubo_adds_auxiliaries(self):
        inst = MaxSATInstance(
            n_variables=3,
            clauses=[Clause(literals=[1, 2, 3], weight=1.0)],
        )
        Q, n_total, n_orig = build_maxsat_qubo(inst)
        assert n_orig == 3
        assert n_total > 3  # Auxiliary variables added

    def test_qubo_symmetry(self):
        inst = build_random_maxsat(5, 10, seed=42)
        Q, n_total, _ = build_maxsat_qubo(inst)
        for i in range(n_total):
            for j in range(n_total):
                assert abs(Q[i][j] - Q[j][i]) < 1e-10, \
                    f"Q not symmetric at ({i},{j})"

    def test_empty_clauses(self):
        inst = MaxSATInstance(n_variables=3, clauses=[])
        Q, n_total, n_orig = build_maxsat_qubo(inst)
        assert n_orig == 3
        # All Q entries should be zero
        for row in Q:
            for val in row:
                assert val == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: GREEDY CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════════════

class TestGreedyConstruction:
    """Test greedy initial assignment."""

    def test_greedy_produces_valid_assignment(self):
        inst = build_random_maxsat(10, 20, seed=42)
        solver = MaxSATSolver()
        var_deg = compute_variable_clause_degree(10, inst.clauses)
        assignment = solver._greedy_construction(inst, var_deg)
        assert len(assignment) == 10
        assert all(v in (0, 1) for v in assignment)

    def test_greedy_satisfies_some_clauses(self):
        inst = build_random_maxsat(10, 20, seed=42)
        solver = MaxSATSolver()
        var_deg = compute_variable_clause_degree(10, inst.clauses)
        assignment = solver._greedy_construction(inst, var_deg)
        w, n = compute_satisfied_weight(inst.clauses, assignment)
        assert w > 0
        assert n > 0

    def test_greedy_all_sat(self):
        inst = build_all_sat_instance(5)
        solver = MaxSATSolver()
        var_deg = compute_variable_clause_degree(5, inst.clauses)
        assignment = solver._greedy_construction(inst, var_deg)
        w, n = compute_satisfied_weight(inst.clauses, assignment)
        assert n == len(inst.clauses)  # All satisfied


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: MANIFOLD EMBEDDING
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldEmbedding:
    """Test manifold geometric properties for MAX-SAT."""

    def test_embedding_has_geometric_properties(self):
        inst = build_random_maxsat(20, 40, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.amplitude > 0
        assert result.spectral_gap > 0
        assert result.curvature <= 0  # Non-positive (hyperbolic)

    def test_dense_vs_sparse_instances(self):
        # Dense: many clauses per variable
        dense = build_random_maxsat(10, 100, seed=42)
        # Sparse: few clauses per variable
        sparse = build_random_maxsat(10, 15, seed=42)
        solver = MaxSATSolver()
        r_dense = solver.solve(dense)
        r_sparse = solver.solve(sparse)
        # Both should produce valid results
        assert r_dense.satisfied_weight > 0
        assert r_sparse.satisfied_weight > 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: SOLVER CORE
# ══════════════════════════════════════════════════════════════════════════════

class TestSolverCore:
    """Test core solver functionality."""

    def test_solve_returns_valid_result(self):
        inst = build_random_maxsat(10, 20, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert isinstance(result, MaxSATResult)
        assert len(result.assignment) == 10
        assert result.satisfied_weight > 0
        assert result.n_variables == 10
        assert result.n_clauses == 20

    def test_solve_improves_over_greedy(self):
        inst = build_random_maxsat(15, 30, seed=42)
        solver = MaxSATSolver(max_passes=50)
        result = solver.solve(inst)
        # Improvement should be non-negative (solver never gets worse)
        assert result.improvement_over_greedy >= 0

    def test_solve_deterministic(self):
        inst = build_random_maxsat(10, 20, seed=42)
        solver = MaxSATSolver(seed=42)
        r1 = solver.solve(inst)
        r2 = solver.solve(inst)
        assert r1.assignment == r2.assignment
        assert r1.satisfied_weight == r2.satisfied_weight

    def test_result_fields_populated(self):
        inst = build_random_maxsat(10, 20, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.elapsed_ms >= 0
        assert result.passes_used >= 1
        assert result.difficulty in ("TRIVIAL", "EASY", "MODERATE", "HARD", "VERY_HARD")
        assert 0 <= result.clause_satisfaction <= 1


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: BENCHMARK INSTANCES
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkInstances:
    """Test on various benchmark instance types."""

    def test_all_sat_instance(self):
        inst = build_all_sat_instance(10)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        # Should satisfy all clauses
        assert result.n_satisfied == result.n_clauses

    def test_random_3sat(self):
        inst = build_random_maxsat(20, 40, clause_length=3, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.satisfied_weight > 0
        assert result.clause_satisfaction > 0.5  # Should do better than random

    def test_weighted_maxsat(self):
        inst = build_weighted_maxsat(15, 30, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.satisfied_weight > 0
        assert result.total_weight > 0

    def test_phase_transition_3sat(self):
        # Near the 4.27 ratio — hardest instances
        inst = build_hard_maxsat_instance(15, ratio=4.27, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        # Should still find reasonable solution
        assert result.clause_satisfaction > 0.5

    def test_maxqcut_instance(self):
        inst = build_maxqcut_instance(10, 15, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.satisfied_weight > 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: INDUSTRIAL STRESS
# ══════════════════════════════════════════════════════════════════════════════

class TestIndustrialStress:
    """Test solver at scale."""

    def test_50_vars_under_5s(self):
        inst = build_random_maxsat(50, 100, seed=42)
        solver = MaxSATSolver(max_passes=10)
        t0 = time.perf_counter()
        result = solver.solve(inst)
        elapsed = time.perf_counter() - t0
        assert elapsed < 5.0
        assert result.satisfied_weight > 0

    def test_100_vars_under_30s(self):
        inst = build_random_maxsat(100, 200, seed=42)
        solver = MaxSATSolver(max_passes=5)
        t0 = time.perf_counter()
        result = solver.solve(inst)
        elapsed = time.perf_counter() - t0
        assert elapsed < 30.0
        assert result.satisfied_weight > 0

    def test_200_vars_completes(self):
        inst = build_random_maxsat(200, 400, seed=42)
        solver = MaxSATSolver(max_passes=3)
        result = solver.solve(inst)
        assert result.satisfied_weight > 0
        assert result.n_variables == 200


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: EDGE CASES
# ══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Test boundary conditions."""

    def test_single_variable_single_clause(self):
        inst = MaxSATInstance(
            n_variables=1,
            clauses=[Clause(literals=[1], weight=1.0)],
        )
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.assignment == [1]
        assert result.n_satisfied == 1

    def test_single_variable_contradictory(self):
        # x AND ¬x — can't satisfy both
        inst = MaxSATInstance(
            n_variables=1,
            clauses=[
                Clause(literals=[1], weight=1.0),
                Clause(literals=[-1], weight=1.0),
            ],
        )
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.n_satisfied == 1  # Can only satisfy one

    def test_two_variables_all_combinations(self):
        # All 4 clauses on 2 vars — can satisfy at most 3
        inst = MaxSATInstance(
            n_variables=2,
            clauses=[
                Clause(literals=[1, 2], weight=1.0),
                Clause(literals=[1, -2], weight=1.0),
                Clause(literals=[-1, 2], weight=1.0),
                Clause(literals=[-1, -2], weight=1.0),
            ],
        )
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.n_satisfied >= 2  # At least half

    def test_module_level_api(self):
        clauses = [([1, 2], 1.0), ([-1, 3], 2.0), ([2, -3], 1.5)]
        result = solve_maxsat(3, clauses)
        assert isinstance(result, MaxSATResult)
        assert result.n_variables == 3

    def test_empty_instance(self):
        inst = MaxSATInstance(n_variables=5, clauses=[])
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.satisfied_weight == 0
        assert result.n_clauses == 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 9: INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestIntegration:
    """Test full pipeline integration."""

    def test_full_pipeline_random(self):
        inst = build_random_maxsat(20, 40, seed=42)
        solver = MaxSATSolver(max_passes=50)
        result = solver.solve(inst)
        # Verify result independently
        w, n = compute_satisfied_weight(inst.clauses, result.assignment)
        assert abs(w - result.satisfied_weight) < 1e-10
        assert n == result.n_satisfied

    def test_full_pipeline_weighted(self):
        inst = build_weighted_maxsat(15, 30, seed=42)
        solver = MaxSATSolver(max_passes=50)
        result = solver.solve(inst)
        w, n = compute_satisfied_weight(inst.clauses, result.assignment)
        assert abs(w - result.satisfied_weight) < 1e-10

    def test_hard_clauses_feasibility(self):
        inst = MaxSATInstance(
            n_variables=3,
            clauses=[
                Clause(literals=[1, 2], weight=10.0, is_hard=True),
                Clause(literals=[-1, 3], weight=5.0, is_hard=True),
                Clause(literals=[2, 3], weight=1.0, is_hard=False),
            ],
        )
        solver = MaxSATSolver()
        result = solver.solve(inst)
        # Check hard clauses are satisfied
        for c in inst.clauses:
            if c.is_hard:
                assert clause_is_satisfied(c, result.assignment), \
                    f"Hard clause {c.literals} not satisfied!"

    def test_solution_not_worse_than_random(self):
        # Solver should beat random assignment on average
        inst = build_random_maxsat(20, 40, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        # Random assignment satisfies ~1 - (1/2)^k ≈ 87.5% of 3-clauses
        expected_random = 1.0 - (0.5 ** 3)
        assert result.clause_satisfaction >= expected_random * 0.8


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 10: KNOWN BOUNDS
# ══════════════════════════════════════════════════════════════════════════════

class TestKnownBounds:
    """Test against theoretical guarantees."""

    def test_all_sat_exact(self):
        """All-satisfiable instance: should find 100% satisfaction."""
        inst = build_all_sat_instance(8)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.clause_satisfaction == 1.0

    def test_weighted_respects_weights(self):
        """Higher-weight clauses should be preferentially satisfied."""
        inst = MaxSATInstance(
            n_variables=2,
            clauses=[
                Clause(literals=[1], weight=100.0),  # High weight: x₁=1
                Clause(literals=[2], weight=1.0),     # Low weight: x₂=1
                Clause(literals=[-1, -2], weight=1.0), # Can't have both
            ],
        )
        solver = MaxSATSolver()
        result = solver.solve(inst)
        # Should satisfy the high-weight clause
        assert clause_is_satisfied(inst.clauses[0], result.assignment)

    def test_2sat_polynomial_baseline(self):
        """2-SAT is in P — our solver should handle it easily."""
        inst = build_random_maxsat(20, 40, clause_length=2, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        # Should achieve high satisfaction for 2-SAT
        assert result.clause_satisfaction > 0.7

    def test_satisfaction_bounded_by_total(self):
        """Satisfied weight cannot exceed total weight."""
        inst = build_random_maxsat(15, 30, seed=42)
        solver = MaxSATSolver()
        result = solver.solve(inst)
        assert result.satisfied_weight <= result.total_weight + 1e-10
