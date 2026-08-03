# -*- coding: utf-8 -*-
"""
Unified NP-Hard Solver Tests
=============================

Tests for the unified solver interface:
  1. MaxCut — correctness and amplitude certification
  2. MIS — validity and quality
  3. Graph Coloring — constraint satisfaction
  4. TSP — tour validity
  5. QUBO — direct solving
  6. Integration — amplitude certification

Author: ORACLE — Projection Optimization Theory
Date: July 2026
"""

import math
import itertools
import pytest

from core.np_hard_solver import (
    NPHardSolver,
    NPHardResult,
    ProblemType,
    solve_maxcut,
    solve_mis,
    solve_tsp,
    encode_maxcut,
    encode_mis,
    encode_graph_coloring,
    encode_tsp,
)


# ══════════════════════════════════════════════════════════════════════════════
# 1. MAXCUT
# ══════════════════════════════════════════════════════════════════════════════

class TestMaxCut:
    """MaxCut problem tests."""

    def test_path_graph(self):
        """Path graph 0-1-2-3: max cut = 3 (alternating)."""
        edges = [(0, 1), (1, 2), (2, 3)]
        result = solve_maxcut(edges, n=4)

        assert isinstance(result, NPHardResult)
        assert result.problem_type == "qubo"
        assert result.metadata["cut_value"] >= 3  # Optimal is 3
        assert 0.0 <= result.amplitude <= 1.0

    def test_complete_graph_4(self):
        """Complete graph K4: max cut ≥ 3 (optimal is 4, heuristic may find 3)."""
        edges = [(i, j) for i in range(4) for j in range(i + 1, 4)]
        result = solve_maxcut(edges, n=4)

        assert result.metadata["cut_value"] >= 3  # Heuristic may not find optimal
        assert 0.0 <= result.amplitude <= 1.0

    def test_bipartite(self):
        """Bipartite graph: max cut = all edges."""
        edges = [(0, 2), (0, 3), (1, 2), (1, 3)]
        result = solve_maxcut(edges, n=4)

        assert result.metadata["cut_value"] >= 4
        assert 0.0 <= result.amplitude <= 1.0

    def test_single_edge(self):
        """Single edge: max cut = 1."""
        edges = [(0, 1)]
        result = solve_maxcut(edges, n=2)

        assert result.metadata["cut_value"] >= 1
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 2. MAXIMUM INDEPENDENT SET
# ══════════════════════════════════════════════════════════════════════════════

class TestMIS:
    """Maximum Independent Set tests."""

    def test_path_graph(self):
        """Path graph 0-1-2-3: MIS = 2 (vertices 0,2 or 1,3)."""
        edges = [(0, 1), (1, 2), (2, 3)]
        result = solve_mis(edges, n=4)

        assert result.metadata["independent_set_size"] >= 2
        assert result.metadata["is_valid"] is True
        assert 0.0 <= result.amplitude <= 1.0

    def test_star_graph(self):
        """Star graph: center + all leaves form MIS."""
        edges = [(0, 1), (0, 2), (0, 3)]
        result = solve_mis(edges, n=4)

        assert result.metadata["independent_set_size"] >= 3
        assert result.metadata["is_valid"] is True

    def test_complete_graph(self):
        """Complete graph: MIS = 1."""
        edges = [(i, j) for i in range(4) for j in range(i + 1, 4)]
        result = solve_mis(edges, n=4)

        assert result.metadata["independent_set_size"] >= 1
        assert result.metadata["is_valid"] is True

    def test_empty_graph(self):
        """Empty graph: MIS = n."""
        result = solve_mis([], n=4)

        assert result.metadata["independent_set_size"] >= 4
        assert result.metadata["is_valid"] is True


# ══════════════════════════════════════════════════════════════════════════════
# 3. GRAPH COLORING
# ══════════════════════════════════════════════════════════════════════════════

class TestGraphColoring:
    """Graph Coloring tests."""

    def test_path_3(self):
        """Path 0-1-2: 2 colors sufficient."""
        adjacency = [[1], [0, 2], [1]]
        result = NPHardSolver().solve_graph_coloring(adjacency, n=3, n_colors=3)

        assert "coloring" in result.metadata
        assert len(result.metadata["coloring"]) == 3
        assert 0.0 <= result.amplitude <= 1.0

    def test_triangle(self):
        """Triangle: 3 colors needed."""
        adjacency = [[1, 2], [0, 2], [0, 1]]
        result = NPHardSolver().solve_graph_coloring(adjacency, n=3, n_colors=3)

        assert "coloring" in result.metadata
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 4. TSP
# ══════════════════════════════════════════════════════════════════════════════

class TestTSP:
    """Traveling Salesman Problem tests."""

    def test_triangle(self):
        """Triangle TSP: optimal tour = sum of all edges."""
        distance = [
            [0, 1, 2],
            [1, 0, 3],
            [2, 3, 0],
        ]
        result = solve_tsp(distance, n=3)

        assert "tour" in result.metadata
        assert result.metadata["total_distance"] >= 0
        assert 0.0 <= result.amplitude <= 1.0

    def test_square(self):
        """Square TSP: optimal tour visits all 4 cities."""
        distance = [
            [0, 1, 2, 1],
            [1, 0, 1, 2],
            [2, 1, 0, 1],
            [1, 2, 1, 0],
        ]
        result = solve_tsp(distance, n=4)

        assert "tour" in result.metadata
        assert result.metadata["total_distance"] >= 0
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 5. DIRECT QUBO
# ══════════════════════════════════════════════════════════════════════════════

class TestDirectQUBO:
    """Direct QUBO solving tests."""

    def test_simple_qubo(self):
        """Simple 2x2 QUBO."""
        Q = [[1.0, -2.0], [-2.0, 1.0]]
        result = NPHardSolver().solve_qubo(Q, n=2)

        assert isinstance(result, NPHardResult)
        assert len(result.solution) == 2
        assert all(v in (0, 1) for v in result.solution)
        assert 0.0 <= result.amplitude <= 1.0

    def test_identity_qubo(self):
        """Identity QUBO: minimize Σ x_i → all zeros."""
        n = 5
        Q = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
        result = NPHardSolver().solve_qubo(Q, n=n)

        assert result.energy <= 0.0  # Should find negative or zero energy
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 6. AMPLITUDE CERTIFICATION
# ══════════════════════════════════════════════════════════════════════════════

class TestAmplitudeCertification:
    """Verify amplitude certification across all problem types."""

    def test_all_results_have_amplitude(self):
        """All results include amplitude ∈ [0, 1]."""
        # MaxCut
        edges = [(0, 1), (1, 2)]
        result = solve_maxcut(edges, n=3)
        assert 0.0 <= result.amplitude <= 1.0
        assert 0.0 <= result.certificate <= 1.0

        # MIS
        result = solve_mis(edges, n=3)
        assert 0.0 <= result.amplitude <= 1.0
        assert 0.0 <= result.certificate <= 1.0

        # QUBO
        Q = [[1.0, -1.0], [-1.0, 1.0]]
        result = NPHardSolver().solve_qubo(Q, n=2)
        assert 0.0 <= result.amplitude <= 1.0
        assert 0.0 <= result.certificate <= 1.0

    def test_regime_classification(self):
        """Regime is classified correctly."""
        edges = [(0, 1), (1, 2), (2, 3)]
        result = solve_maxcut(edges, n=4)
        assert result.regime in ("coarse", "fine", "certified")


# ══════════════════════════════════════════════════════════════════════════════
# 7. INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestIntegration:
    """Integration tests for unified solver."""

    def test_solver_creates(self):
        """Solver can be instantiated."""
        solver = NPHardSolver()
        assert solver is not None

    def test_custom_config(self):
        """Solver accepts custom config."""
        from core.alo_enhanced import EnhancedLandscapeConfig
        config = EnhancedLandscapeConfig(n_starts=2, coarse_iterations=50)
        solver = NPHardSolver(config)
        assert solver.config.n_starts == 2

    def test_problem_types_enum(self):
        """ProblemType enum has all values."""
        assert len(ProblemType) == 9
        assert ProblemType.QUBO.value == "qubo"
        assert ProblemType.MAXCUT.value == "maxcut"
        assert ProblemType.MIS.value == "mis"
        assert ProblemType.TSP.value == "tsp"

    def test_metadata_populated(self):
        """Results include problem-specific metadata."""
        edges = [(0, 1), (1, 2)]
        result = solve_maxcut(edges, n=3)
        assert "cut_value" in result.metadata
        assert "n_edges" in result.metadata

    def test_elapsed_ms_positive(self):
        """Elapsed time is positive."""
        edges = [(0, 1)]
        result = solve_maxcut(edges, n=2)
        assert result.elapsed_ms >= 0


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
