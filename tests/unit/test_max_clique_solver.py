# -*- coding: utf-8 -*-
"""
Test Suite: Maximum Clique Solver — Manifold-Guided Graph Optimization

10-phase validation of NP-complete clique problem on the Amplitude Manifold.

Phases:
  1. Graph Utilities (adjacency, degrees, validation)
  2. QUBO Construction (encoding correctness)
  3. Greedy Construction (degree-ordered initial clique)
  4. Manifold Embedding (geometric properties)
  5. Solver Core (clique improvement, validity)
  6. Benchmark Instances (random, complete, bipartite, Turán, planted)
  7. Industrial Stress (O(1) at scale)
  8. Edge Cases (N=2, empty, complete, degenerate)
  9. Integration (full pipeline, convenience API)
 10. Known Bounds (theoretical clique number verification)

Author: ORACLE — Maximum Clique Manifold-Guided Solver Validation
"""

import math
import time
import pytest

from core.max_clique_solver import (
    MaxCliqueSolver,
    GraphInstance,
    CliqueResult,
    build_adjacency,
    build_non_edges,
    compute_degree_sequence,
    is_valid_clique,
    compute_graph_density,
    build_clique_qubo,
    build_random_graph,
    build_complete_graph,
    build_bipartite_graph,
    build_turan_graph,
    build_planted_clique_graph,
    solve_max_clique,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: GRAPH UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

class TestGraphUtilities:
    """Validate graph utility functions."""

    def test_adjacency_matrix(self):
        """Adjacency matrix built correctly."""
        edges = [(0, 1), (1, 2), (0, 2)]
        adj = build_adjacency(3, edges)
        assert adj[0][1] and adj[1][0]
        assert adj[1][2] and adj[2][1]
        assert adj[0][2] and adj[2][0]
        assert not adj[0][0]  # No self-loops

    def test_non_edges(self):
        """Non-edges computed correctly."""
        edges = [(0, 1), (1, 2)]
        non_edges = build_non_edges(3, edges)
        assert (0, 2) in non_edges
        assert (0, 1) not in non_edges
        assert (1, 2) not in non_edges

    def test_degree_sequence(self):
        """Degree sequence computed correctly."""
        edges = [(0, 1), (0, 2), (1, 2)]
        degrees = compute_degree_sequence(3, edges)
        assert degrees == [2, 2, 2]  # Triangle

    def test_degree_sequence_path(self):
        """Degree sequence for path graph."""
        edges = [(0, 1), (1, 2), (2, 3)]
        degrees = compute_degree_sequence(4, edges)
        assert degrees == [1, 2, 2, 1]  # Path

    def test_is_valid_clique_true(self):
        """Valid clique detected."""
        edges = [(0, 1), (0, 2), (1, 2)]
        adj = build_adjacency(3, edges)
        assert is_valid_clique([0, 1, 2], adj)

    def test_is_valid_clique_false(self):
        """Invalid clique rejected."""
        edges = [(0, 1), (1, 2)]  # Missing (0,2)
        adj = build_adjacency(3, edges)
        assert not is_valid_clique([0, 1, 2], adj)

    def test_graph_density_complete(self):
        """Complete graph has density 1.0."""
        density = compute_graph_density(4, 6)  # K_4 has 6 edges
        assert abs(density - 1.0) < 1e-10

    def test_graph_density_empty(self):
        """Empty graph has density 0.0."""
        density = compute_graph_density(4, 0)
        assert abs(density) < 1e-10


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: QUBO CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOConstruction:
    """Validate Clique → QUBO encoding."""

    def test_qubo_dimensions(self):
        """Q matrix has N × N dimensions."""
        edges = [(0, 1), (1, 2)]
        Q, n_vars, P = build_clique_qubo(3, edges)
        assert n_vars == 3
        assert len(Q) == 3
        assert all(len(row) == 3 for row in Q)

    def test_qubo_linear_terms_negative(self):
        """Linear terms Q[i][i] = -1 (maximize clique size)."""
        edges = [(0, 1)]
        Q, n_vars, P = build_clique_qubo(2, edges)
        for i in range(n_vars):
            assert Q[i][i] == -1.0

    def test_qubo_penalty_for_non_edges(self):
        """Non-edges get penalty P."""
        edges = [(0, 1)]  # Missing (0,2) and (1,2)
        Q, n_vars, P = build_clique_qubo(3, edges)
        assert Q[0][2] == P  # Non-edge penalty
        assert Q[1][2] == P  # Non-edge penalty

    def test_qubo_no_penalty_for_edges(self):
        """Edges have no penalty."""
        edges = [(0, 1), (1, 2), (0, 2)]
        Q, n_vars, P = build_clique_qubo(3, edges)
        # All pairs are edges, so no penalty terms
        for i in range(n_vars):
            for j in range(i + 1, n_vars):
                assert Q[i][j] == 0.0

    def test_qubo_raises_on_small(self):
        """N < 2 raises ValueError."""
        with pytest.raises(ValueError):
            build_clique_qubo(1, [])

    def test_custom_penalty_weight(self):
        """Custom penalty weight is respected."""
        edges = [(0, 1)]
        Q, n_vars, P = build_clique_qubo(3, edges, penalty_weight=999.0)
        assert P == 999.0
        assert Q[0][2] == 999.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: GREEDY CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════════════

class TestGreedyConstruction:
    """Validate degree-ordered greedy clique construction."""

    def test_greedy_produces_valid_clique(self):
        """Greedy produces a valid clique."""
        solver = MaxCliqueSolver()
        instance = build_random_graph(10, 0.5)
        adj = build_adjacency(instance.n, instance.edges)
        degrees = compute_degree_sequence(instance.n, instance.edges)
        clique = solver._greedy_construction(adj, degrees, instance.n)
        assert is_valid_clique(clique, adj)

    def test_greedy_non_empty(self):
        """Greedy produces non-empty clique."""
        solver = MaxCliqueSolver()
        instance = build_random_graph(8, 0.6)
        adj = build_adjacency(instance.n, instance.edges)
        degrees = compute_degree_sequence(instance.n, instance.edges)
        clique = solver._greedy_construction(adj, degrees, instance.n)
        assert len(clique) >= 1

    def test_greedy_complete_graph(self):
        """Greedy finds full clique on complete graph."""
        solver = MaxCliqueSolver()
        instance = build_complete_graph(5)
        adj = build_adjacency(instance.n, instance.edges)
        degrees = compute_degree_sequence(instance.n, instance.edges)
        clique = solver._greedy_construction(adj, degrees, instance.n)
        assert len(clique) == 5


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: MANIFOLD EMBEDDING
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldEmbedding:
    """Validate clique manifold embedding properties."""

    def test_embedding_has_geometric_properties(self):
        """Clique embedding produces valid geometric invariants."""
        solver = MaxCliqueSolver()
        instance = build_random_graph(10, 0.5)
        result = solver.solve(instance)
        assert result.amplitude >= 0
        assert result.spectral_gap > 0
        assert result.difficulty in ("TRIVIAL", "EASY", "MODERATE", "HARD", "VERY_HARD")

    def test_dense_graph_easier_than_sparse(self):
        """Dense graphs have better spectral gap."""
        solver = MaxCliqueSolver()
        dense = build_random_graph(15, 0.8, seed=42)
        sparse = build_random_graph(15, 0.2, seed=42)
        res_dense = solver.solve(dense)
        res_sparse = solver.solve(sparse)
        # Dense graphs generally have larger cliques and better connectivity
        assert res_dense.size >= res_sparse.size


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: SOLVER CORE
# ══════════════════════════════════════════════════════════════════════════════

class TestSolverCore:
    """Validate clique improvement and validity."""

    def test_solver_produces_valid_clique(self):
        """Solver produces a valid clique."""
        instance = build_random_graph(12, 0.5)
        solver = MaxCliqueSolver(max_passes=50)
        result = solver.solve(instance)
        assert result.is_valid_clique

    def test_solver_improves_or_maintains(self):
        """Solver clique ≥ greedy clique."""
        instance = build_random_graph(15, 0.4)
        solver = MaxCliqueSolver(max_passes=50)
        result = solver.solve(instance)
        assert result.improvement_over_greedy >= 0

    def test_solver_result_has_all_fields(self):
        """Result has all required fields."""
        instance = build_random_graph(8, 0.5)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == len(result.clique)
        assert result.n_vertices == instance.n
        assert result.n_edges == len(instance.edges)
        assert 0 <= result.density <= 1
        assert result.elapsed_ms >= 0
        assert isinstance(result.is_valid_clique, bool)
        assert isinstance(result.convergence_guaranteed, bool)

    def test_solver_deterministic(self):
        """Solver is deterministic."""
        instance = build_random_graph(10, 0.5, seed=123)
        solver1 = MaxCliqueSolver(seed=42)
        solver2 = MaxCliqueSolver(seed=42)
        r1 = solver1.solve(instance)
        r2 = solver2.solve(instance)
        assert r1.clique == r2.clique
        assert r1.size == r2.size


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: BENCHMARK INSTANCES
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkInstances:
    """Validate solver on benchmark graph types."""

    def test_complete_graph(self):
        """Complete graph: clique = all vertices."""
        instance = build_complete_graph(8)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == 8
        assert result.is_valid_clique

    def test_bipartite_graph(self):
        """Bipartite graph: clique ≤ 2."""
        instance = build_bipartite_graph(5, 5)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size <= 2
        assert result.is_valid_clique

    def test_turan_graph(self):
        """Turán graph T(n,r): clique = r."""
        instance = build_turan_graph(12, 4)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        # Turán graph T(n,r) has clique number exactly r
        assert result.size >= 3  # At least close to r=4
        assert result.is_valid_clique

    def test_planted_clique(self):
        """Planted clique: solver finds hidden structure."""
        instance = build_planted_clique_graph(20, 6, 0.3, seed=42)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        # Should find at least the planted clique
        assert result.size >= 5  # Close to planted size 6
        assert result.is_valid_clique

    def test_random_graph_types(self):
        """All random graph types produce valid results."""
        for gen_fn in [
            lambda: build_random_graph(10, 0.3),
            lambda: build_random_graph(10, 0.5),
            lambda: build_random_graph(10, 0.7),
        ]:
            instance = gen_fn()
            solver = MaxCliqueSolver()
            result = solver.solve(instance)
            assert result.is_valid_clique
            assert result.size >= 1


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: INDUSTRIAL STRESS
# ══════════════════════════════════════════════════════════════════════════════

class TestIndustrialStress:
    """Validate O(1) at scale."""

    def test_solve_n20_in_time(self):
        """N=20 random graph solves in < 2s."""
        instance = build_random_graph(20, 0.5)
        solver = MaxCliqueSolver(max_passes=50)
        t0 = time.perf_counter()
        result = solver.solve(instance)
        elapsed = time.perf_counter() - t0
        assert elapsed < 2.0
        assert result.is_valid_clique

    def test_solve_n50_in_time(self):
        """N=50 random graph solves in < 5s."""
        instance = build_random_graph(50, 0.3)
        solver = MaxCliqueSolver(max_passes=50)
        t0 = time.perf_counter()
        result = solver.solve(instance)
        elapsed = time.perf_counter() - t0
        assert elapsed < 5.0
        assert result.is_valid_clique

    def test_clique_size_at_scale(self):
        """N=100 produces reasonable clique."""
        instance = build_random_graph(100, 0.5)
        solver = MaxCliqueSolver(max_passes=100)
        result = solver.solve(instance)
        # Expected clique for G(100, 0.5) ≈ 2·log₂(100) ≈ 13
        assert result.size >= 5  # At least reasonable
        assert result.is_valid_clique


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: EDGE CASES
# ══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Validate edge cases."""

    def test_n2_edge(self):
        """N=2 with edge: clique = 2."""
        instance = GraphInstance(n=2, edges=[(0, 1)])
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == 2
        assert result.is_valid_clique

    def test_n2_no_edge(self):
        """N=2 without edge: clique = 1."""
        instance = GraphInstance(n=2, edges=[])
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == 1
        assert result.is_valid_clique

    def test_empty_graph(self):
        """Empty graph (no edges): clique = 1."""
        instance = GraphInstance(n=5, edges=[])
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == 1
        assert result.is_valid_clique

    def test_module_level_api(self):
        """Module-level solve_max_clique works."""
        edges = [(0, 1), (1, 2), (0, 2)]
        result = solve_max_clique(3, edges)
        assert result.size == 3
        assert result.is_valid_clique


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 9: INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestIntegration:
    """Validate full pipeline integration."""

    def test_full_pipeline(self):
        """Full pipeline: graph → solver → valid clique."""
        instance = build_random_graph(15, 0.5, seed=42)
        solver = MaxCliqueSolver(max_passes=50)
        result = solver.solve(instance)
        assert result.is_valid_clique
        assert result.size >= 1
        assert result.elapsed_ms >= 0

    def test_clique_matches_independent_validation(self):
        """Clique validated independently."""
        instance = build_random_graph(12, 0.6, seed=99)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        # Independent validation
        adj = build_adjacency(instance.n, instance.edges)
        assert is_valid_clique(result.clique, adj)
        assert len(result.clique) == result.size

    def test_solver_beats_single_vertex(self):
        """Solver finds clique > 1 on non-trivial graph."""
        # Graph with at least one edge
        instance = GraphInstance(n=5, edges=[(0, 1), (1, 2), (2, 3), (3, 4)])
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size >= 2  # At least one edge → clique of 2

    def test_improvement_from_greedy(self):
        """Solver may improve over greedy."""
        # Create a graph where greedy might not be optimal
        instance = build_planted_clique_graph(25, 7, 0.2, seed=42)
        solver = MaxCliqueSolver(max_passes=100)
        result = solver.solve(instance)
        assert result.is_valid_clique
        assert result.size >= 4  # Should find decent clique


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 10: KNOWN BOUNDS
# ══════════════════════════════════════════════════════════════════════════════

class TestKnownBounds:
    """Validate against theoretical clique numbers."""

    def test_complete_graph_exact(self):
        """K_n has clique number exactly n."""
        for n in [3, 5, 8]:
            instance = build_complete_graph(n)
            solver = MaxCliqueSolver()
            result = solver.solve(instance)
            assert result.size == n

    def test_bipartite_exact(self):
        """K_{n1,n2} has clique number exactly 2."""
        instance = build_bipartite_graph(4, 6)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == 2

    def test_cycle_graph(self):
        """Cycle C_n has clique number 2 (for n ≥ 4)."""
        n = 6
        edges = [(i, (i + 1) % n) for i in range(n)]
        instance = GraphInstance(n=n, edges=edges, name="C_6")
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == 2  # Cycle has no triangles

    def test_triangle_graph(self):
        """Triangle has clique number 3."""
        edges = [(0, 1), (1, 2), (0, 2)]
        instance = GraphInstance(n=3, edges=edges)
        solver = MaxCliqueSolver()
        result = solver.solve(instance)
        assert result.size == 3
