# -*- coding: utf-8 -*-
"""
Remaining Solvers Tests — QUBO, QAP, MaxSAT, MaxClique, POT
=============================================================

Direct tests for solvers that were only tested indirectly.

Author: ORACLE — Projection Optimization Theory
Date: July 2026
"""

import math
import time
import random
import pytest

from core.qubo_solver import QUBOSolver, QUBOProblem
from core.qap_solver import QAPSolver, QAPInstance
from core.max_sat_solver import MaxSATSolver, MaxSATInstance, Clause
from core.max_clique_solver import MaxCliqueSolver, GraphInstance


# ══════════════════════════════════════════════════════════════════════════════
# 1. QUBOSolver
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOSolver:
    """QUBOSolver direct tests."""

    def test_solver_creates(self):
        """QUBOSolver can be instantiated."""
        solver = QUBOSolver()
        assert solver is not None

    def test_solve_simple_qubo(self):
        """Solve simple 2x2 QUBO."""
        Q = [[1.0, -2.0], [-2.0, 1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)

        assert len(result.solution) == 2
        assert all(v in (0, 1) for v in result.solution)
        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0

    def test_solve_random_qubo(self):
        """Solve random QUBO instance."""
        n = 10
        random.seed(42)
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = random.uniform(-2.0, 2.0)
            for j in range(i + 1, n):
                val = random.uniform(-1.0, 1.0)
                Q[i][j] = val
                Q[j][i] = val

        problem = QUBOProblem(Q=Q, n=n, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)

        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0

    def test_amplitude_certification(self):
        """Amplitude P ∈ [0, 1]."""
        Q = [[1.0, -1.0], [-1.0, 1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)

        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 2. QAPSolver
# ══════════════════════════════════════════════════════════════════════════════

class TestQAPSolver:
    """QAPSolver direct tests."""

    def test_solver_creates(self):
        """QAPSolver can be instantiated."""
        solver = QAPSolver()
        assert solver is not None

    def test_solve_simple_qap(self):
        """Solve simple 3x3 QAP."""
        flow = [[0, 1, 2], [1, 0, 1], [2, 1, 0]]
        dist = [[0, 1, 2], [1, 0, 1], [2, 1, 0]]
        instance = QAPInstance(flow=flow, distance=dist, n=3)
        solver = QAPSolver()
        result = solver.solve(instance)

        assert len(result.assignment) == 3
        assert sorted(result.assignment) == [0, 1, 2]
        assert result.is_feasible
        assert result.cost < float('inf')
        assert 0.0 <= result.amplitude <= 1.0

    def test_solve_random_qap(self):
        """Solve random QAP instance."""
        n = 5
        random.seed(42)
        flow = [[random.randint(1, 10) for _ in range(n)] for _ in range(n)]
        dist = [[random.randint(1, 10) for _ in range(n)] for _ in range(n)]

        instance = QAPInstance(flow=flow, distance=dist, n=n)
        solver = QAPSolver()
        result = solver.solve(instance)

        assert result.is_feasible
        assert result.cost < float('inf')
        assert 0.0 <= result.amplitude <= 1.0

    def test_determinism(self):
        """Same input produces same output."""
        flow = [[0, 1, 2], [1, 0, 1], [2, 1, 0]]
        dist = [[0, 1, 2], [1, 0, 1], [2, 1, 0]]
        instance = QAPInstance(flow=flow, distance=dist, n=3)

        solver1 = QAPSolver(max_passes=10)
        result1 = solver1.solve(instance)

        solver2 = QAPSolver(max_passes=10)
        result2 = solver2.solve(instance)

        assert result1.assignment == result2.assignment
        assert result1.cost == result2.cost


# ══════════════════════════════════════════════════════════════════════════════
# 3. MaxSATSolver
# ══════════════════════════════════════════════════════════════════════════════

class TestMaxSATSolver:
    """MaxSATSolver direct tests."""

    def test_solver_creates(self):
        """MaxSATSolver can be instantiated."""
        solver = MaxSATSolver()
        assert solver is not None

    def test_solve_simple_sat(self):
        """Solve simple SAT instance."""
        clauses = [
            Clause(literals=[1, -2], weight=1.0),
            Clause(literals=[-1, 2], weight=1.0),
        ]
        instance = MaxSATInstance(clauses=clauses, n_variables=2)
        solver = MaxSATSolver()
        result = solver.solve(instance)

        assert len(result.assignment) == 2
        assert all(v in (0, 1) for v in result.assignment)
        assert 0.0 <= result.amplitude <= 1.0

    def test_solve_weighted_sat(self):
        """Solve weighted MAX-SAT instance."""
        clauses = [
            Clause(literals=[1, -2], weight=1.0),
            Clause(literals=[-1, 2], weight=1.0),
            Clause(literals=[1, 2], weight=0.5),
        ]
        instance = MaxSATInstance(clauses=clauses, n_variables=2)
        solver = MaxSATSolver()
        result = solver.solve(instance)

        assert result.n_satisfied >= 0
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 4. MaxCliqueSolver
# ══════════════════════════════════════════════════════════════════════════════

class TestMaxCliqueSolver:
    """MaxCliqueSolver direct tests."""

    def test_solver_creates(self):
        """MaxCliqueSolver can be instantiated."""
        solver = MaxCliqueSolver()
        assert solver is not None

    def test_solve_simple_graph(self):
        """Solve simple graph (triangle)."""
        edges = [(0, 1), (1, 2), (0, 2)]
        instance = GraphInstance(n=3, edges=edges)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)

        assert result.size >= 2
        assert result.is_valid_clique
        assert 0.0 <= result.amplitude <= 1.0

    def test_solve_complete_graph(self):
        """Solve complete graph K4."""
        edges = [(i, j) for i in range(4) for j in range(i + 1, 4)]
        instance = GraphInstance(n=4, edges=edges)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)

        assert result.size == 4
        assert result.is_valid_clique

    def test_solve_random_graph(self):
        """Solve random graph."""
        n = 10
        random.seed(42)
        edges = [(i, j) for i in range(n) for j in range(i + 1, n)
                 if random.random() < 0.5]
        instance = GraphInstance(n=n, edges=edges)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)

        assert result.size >= 1
        assert result.is_valid_clique
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 5. POT Engine (basic)
# ══════════════════════════════════════════════════════════════════════════════

class TestPOTEngine:
    """POT Engine basic tests."""

    def test_framework_loads(self):
        """POT framework can be imported."""
        from core.pot_framework import build_maxcut_pos
        assert build_maxcut_pos is not None

    def test_build_maxcut_pos(self):
        """Build MaxCut POS system."""
        from core.pot_framework import build_maxcut_pos
        edges = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)]
        pos = build_maxcut_pos(4, edges)
        assert pos is not None
        assert pos.n_variables == 4

    def test_pos_iteration(self):
        """Run POS iteration."""
        from core.pot_framework import build_maxcut_pos
        from core.qubo_ops import compute_energy
        edges = [(0, 1, 1.0), (1, 2, 1.0)]
        pos = build_maxcut_pos(3, edges)

        Q = [[0.0] * 3 for _ in range(3)]
        for i, j, w in edges:
            Q[i][i] -= w
            Q[j][j] -= w
            Q[i][j] += 2 * w
            Q[j][i] += 2 * w

        x0 = [0, 1, 0]
        result = pos.iterate(x0, Q, max_iterations=10)

        assert result['solution'] is not None
        assert result['energy'] < float('inf')
        assert result['iterations'] >= 1


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
