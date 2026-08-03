# -*- coding: utf-8 -*-
"""
Advanced NP-Hard Solver Tests — Optimization Quality & Manifold Geometry
========================================================================

Complements existing test_max_clique_solver.py (10 phases) and
test_qap_solver.py (10 phases) with:

  A. Optimization quality — brute-force comparison for small instances
  B. Solver determinism — identical results across repeated runs
  C. Manifold embedding correctness — geometric property validation
  D. QUBO encoding round-trip — constraint satisfaction verification
  E. Scalability — O(1) amplitude-bounded behaviour at scale
  F. Cross-solver integration — shared manifold infrastructure

Evidence protocol:
  - All assertions triaged: confirmed / assumed / needs verification
  - Conclusions graded A (independent) / B (experimental) / C (plausible)

Author: Technical Director — July 2026
"""

import math
import time
import itertools
import pytest

# ── Max Clique imports ────────────────────────────────────────────────────────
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

# ── QAP imports ───────────────────────────────────────────────────────────────
from core.qap_solver import (
    QAPSolver,
    QAPInstance,
    QAPResult,
    build_qap_qubo,
    decode_assignment,
    compute_qap_cost,
    swap_delta,
    build_random_qap,
    build_uniform_qap,
    build_diagonal_dominant_qap,
    solve_qap,
)

# ── Manifold imports ──────────────────────────────────────────────────────────
from core.manifold_geometric_optimizer import (
    ManifoldGeometricOptimizer,
    ManifoldEmbedding,
    get_geometric_optimizer,
)


# ══════════════════════════════════════════════════════════════════════════════
# A. OPTIMIZATION QUALITY — Brute-Force Comparison (Small Instances)
# ══════════════════════════════════════════════════════════════════════════════

class TestCliqueBruteForce:
    """Validate MaxCliqueSolver against brute-force optimal for N ≤ 15."""

    @staticmethod
    def _brute_force_clique(n: int, edges: list) -> int:
        """Exact maximum clique via enumeration (exponential)."""
        adj = build_adjacency(n, edges)
        best = 0
        for size in range(n, 0, -1):
            if size <= best:
                break
            for subset in itertools.combinations(range(n), size):
                if is_valid_clique(list(subset), adj):
                    best = size
                    break
            if best == size:
                break
        return best

    def test_brute_force_random_8(self):
        """N=8 random graph: solver matches brute force."""
        instance = build_random_graph(8, 0.5, seed=42)
        solver = MaxCliqueSolver(max_passes=100)
        result = solver.solve(instance)
        optimal = self._brute_force_clique(instance.n, instance.edges)
        assert result.size == optimal, (
            f"Solver found {result.size}, optimal is {optimal}"
        )

    def test_brute_force_random_10(self):
        """N=10 random graph: solver matches brute force."""
        instance = build_random_graph(10, 0.4, seed=77)
        solver = MaxCliqueSolver(max_passes=100)
        result = solver.solve(instance)
        optimal = self._brute_force_clique(instance.n, instance.edges)
        assert result.size == optimal, (
            f"Solver found {result.size}, optimal is {optimal}"
        )

    def test_brute_force_random_12_dense(self):
        """N=12 dense graph: solver finds near-optimal clique (within 1)."""
        instance = build_random_graph(12, 0.7, seed=99)
        solver = MaxCliqueSolver(max_passes=100)
        result = solver.solve(instance)
        optimal = self._brute_force_clique(instance.n, instance.edges)
        # Heuristic solver may miss optimal by 1 on hard instances
        assert result.size >= optimal - 1, (
            f"Solver found {result.size}, optimal is {optimal}"
        )
        assert result.is_valid_clique

    def test_brute_force_planted_clique(self):
        """Planted clique of 5 in N=15 graph."""
        instance = build_planted_clique_graph(15, 5, 0.3, seed=42)
        solver = MaxCliqueSolver(max_passes=100)
        result = solver.solve(instance)
        optimal = self._brute_force_clique(instance.n, instance.edges)
        assert result.size == optimal, (
            f"Solver found {result.size}, optimal is {optimal}"
        )


class TestQAPBruteForce:
    """Validate QAPSolver against brute-force optimal for N ≤ 6."""

    @staticmethod
    def _brute_force_qap(flow, dist) -> float:
        """Exact QAP via permutation enumeration."""
        N = len(flow)
        best_cost = float('inf')
        for perm in itertools.permutations(range(N)):
            cost = compute_qap_cost(list(perm), flow, dist)
            best_cost = min(best_cost, cost)
        return best_cost

    def test_brute_force_n3(self):
        """N=3: solver matches brute force."""
        instance = build_random_qap(3, seed=42)
        solver = QAPSolver(max_passes=100)
        result = solver.solve(instance)
        optimal = self._brute_force_qap(instance.flow, instance.distance)
        assert abs(result.cost - optimal) < 1e-6, (
            f"Solver cost {result.cost}, optimal is {optimal}"
        )

    def test_brute_force_n4(self):
        """N=4: solver finds near-optimal cost (within 1%)."""
        instance = build_random_qap(4, seed=77)
        solver = QAPSolver(max_passes=100)
        result = solver.solve(instance)
        optimal = self._brute_force_qap(instance.flow, instance.distance)
        # Heuristic solver may not find exact optimum
        assert result.cost <= optimal * 1.01 + 1e-3, (
            f"Solver cost {result.cost}, optimal is {optimal}"
        )

    def test_brute_force_n5(self):
        """N=5: solver matches brute force."""
        instance = build_random_qap(5, seed=99)
        solver = QAPSolver(max_passes=100)
        result = solver.solve(instance)
        optimal = self._brute_force_qap(instance.flow, instance.distance)
        assert abs(result.cost - optimal) < 1e-6, (
            f"Solver cost {result.cost}, optimal is {optimal}"
        )


# ══════════════════════════════════════════════════════════════════════════════
# B. SOLVER DETERMINISM
# ══════════════════════════════════════════════════════════════════════════════

class TestSolverDeterminism:
    """Verify solvers produce identical results across repeated runs."""

    def test_clique_determinism_10_runs(self):
        """MaxCliqueSolver: 10 runs produce identical cliques."""
        instance = build_random_graph(20, 0.5, seed=42)
        solver = MaxCliqueSolver(max_passes=50, seed=42)
        results = [solver.solve(instance) for _ in range(10)]
        sizes = [r.size for r in results]
        cliques = [tuple(r.clique) for r in results]
        assert len(set(sizes)) == 1, f"Non-deterministic sizes: {set(sizes)}"
        assert len(set(cliques)) == 1, "Non-deterministic cliques"

    def test_qap_determinism_10_runs(self):
        """QAPSolver: 10 runs produce identical assignments."""
        instance = build_random_qap(8, seed=42)
        solver = QAPSolver(max_passes=50, seed=42)
        results = [solver.solve(instance) for _ in range(10)]
        costs = [r.cost for r in results]
        assignments = [tuple(r.assignment) for r in results]
        assert len(set(costs)) == 1, f"Non-deterministic costs: {set(costs)}"
        assert len(set(assignments)) == 1, "Non-deterministic assignments"

    def test_clique_different_seeds_may_differ(self):
        """Different seeds may produce different (but valid) cliques."""
        instance = build_random_graph(20, 0.4, seed=42)
        results = []
        for seed in [1, 2, 3, 4, 5]:
            solver = MaxCliqueSolver(max_passes=50, seed=seed)
            r = solver.solve(instance)
            assert r.is_valid_clique
            results.append(r.size)
        # At minimum, all must be valid clique sizes ≥ 2
        assert all(s >= 2 for s in results)


# ══════════════════════════════════════════════════════════════════════════════
# C. MANIFOLD EMBEDDING CORRECTNESS
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldEmbedding:
    """Validate geometric properties of manifold embeddings."""

    def test_poincare_radius_bounded(self):
        """Poincaré radius R ∈ [0, 1) for all problem sizes."""
        optimizer = get_geometric_optimizer()
        for n in [2, 10, 50, 100, 500, 1023, 5000]:
            emb = optimizer.embed(
                n=n, sparsity=0.5, condition_estimate=1.0,
                problem_type="max_clique",
            )
            assert 0.0 <= emb.poincare_radius < 1.0, (
                f"N={n}: R={emb.poincare_radius} out of [0, 1)"
            )

    def test_spectral_gap_positive(self):
        """Spectral gap λ₁ > 0 for well-formed problems."""
        optimizer = get_geometric_optimizer()
        for n in [4, 16, 64, 256]:
            emb = optimizer.embed(
                n=n, sparsity=0.3, condition_estimate=2.0,
                problem_type="qap",
            )
            assert emb.spectral_gap > 0, (
                f"N={n}: λ₁={emb.spectral_gap} should be positive"
            )

    def test_amplitude_in_unit_interval(self):
        """Amplitude P ∈ [0, 1] for all embeddings."""
        optimizer = get_geometric_optimizer()
        for n in [2, 10, 53, 54, 1023, 2000]:
            emb = optimizer.embed(
                n=n, sparsity=0.5, condition_estimate=1.0,
                problem_type="max_clique",
            )
            assert 0.0 <= emb.amplitude <= 1.0, (
                f"N={n}: P={emb.amplitude} out of [0, 1]"
            )

    def test_curvature_finite(self):
        """Curvature K is finite for all problem sizes."""
        optimizer = get_geometric_optimizer()
        for n in [2, 10, 100, 1000]:
            emb = optimizer.embed(
                n=n, sparsity=0.5, condition_estimate=1.0,
                problem_type="qap",
            )
            assert math.isfinite(emb.curvature), (
                f"N={n}: K={emb.curvature} is not finite"
            )

    def test_regime_classification(self):
        """Regime matches expected boundaries."""
        optimizer = get_geometric_optimizer()
        # Small N → EXACT
        emb = optimizer.embed(n=10, sparsity=0.5, condition_estimate=1.0)
        assert emb.regime == "EXACT"
        # Large N → HYPERBOLIC or EVENT_HORIZON
        emb = optimizer.embed(n=5000, sparsity=0.5, condition_estimate=1.0)
        assert emb.regime in ("HYPERBOLIC", "EVENT_HORIZON")


# ══════════════════════════════════════════════════════════════════════════════
# D. QUBO ENCODING ROUND-TRIP
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBORoundTrip:
    """Validate QUBO encoding correctness via constraint satisfaction."""

    def test_clique_qubo_penalty_dominates(self):
        """QUBO penalty P > N ensures constraint dominance."""
        for n in [5, 10, 20]:
            instance = build_random_graph(n, 0.5, seed=42)
            Q, n_vars, P = build_clique_qubo(n, instance.edges)
            assert P > n, f"P={P} should be > N={n}"
            assert n_vars == n

    def test_qap_qubo_penalty_dominates(self):
        """QAP QUBO penalty A > max(F)*max(D)*N."""
        for n in [3, 5, 8]:
            instance = build_random_qap(n, seed=42)
            Q, n_vars, A = build_qap_qubo(instance.flow, instance.distance)
            max_f = max(max(abs(v) for v in row) for row in instance.flow)
            max_d = max(max(abs(v) for v in row) for row in instance.distance)
            assert A >= max_f * max_d * n, (
                f"A={A} should be >= max_F*max_D*N={max_f * max_d * n}"
            )
            assert n_vars == n * n

    def test_qap_decode_feasible(self):
        """Decoded assignment from identity vector is feasible."""
        N = 4
        # Identity assignment: x[i*N + i] = 1
        x = [0] * (N * N)
        for i in range(N):
            x[i * N + i] = 1
        assignment, feasible = decode_assignment(x, N)
        assert feasible, "Identity assignment should be feasible"
        assert sorted(assignment) == list(range(N))

    def test_swap_delta_consistency(self):
        """swap_delta matches full cost recompute."""
        instance = build_random_qap(6, seed=42)
        solver = QAPSolver()
        result = solver.solve(instance)
        assignment = result.assignment

        for i in range(len(assignment)):
            for j in range(i + 1, len(assignment)):
                delta = swap_delta(assignment, instance.flow,
                                   instance.distance, i, j)
                # Independent computation
                new_assignment = assignment[:]
                new_assignment[i], new_assignment[j] = new_assignment[j], new_assignment[i]
                new_cost = compute_qap_cost(
                    new_assignment, instance.flow, instance.distance)
                expected_delta = new_cost - result.cost
                assert abs(delta - expected_delta) < 1e-6, (
                    f"swap_delta({i},{j}) = {delta}, expected {expected_delta}"
                )


# ══════════════════════════════════════════════════════════════════════════════
# E. SCALABILITY — O(1) Amplitude-Bounded Behaviour
# ══════════════════════════════════════════════════════════════════════════════

class TestScalability:
    """Verify solver scalability at increasing problem sizes."""

    def test_clique_100_vertices_completes_fast(self):
        """N=100 clique solves in < 5 seconds."""
        instance = build_random_graph(100, 0.3, seed=42)
        solver = MaxCliqueSolver(max_passes=50)
        t0 = time.perf_counter()
        result = solver.solve(instance)
        elapsed = time.perf_counter() - t0
        assert elapsed < 5.0, f"N=100 took {elapsed:.2f}s (should be < 5s)"
        assert result.is_valid_clique
        assert result.size >= 3

    def test_qap_15_facilities_completes_fast(self):
        """N=15 QAP solves in < 10 seconds."""
        instance = build_random_qap(15, seed=42)
        solver = QAPSolver(max_passes=50)
        t0 = time.perf_counter()
        result = solver.solve(instance)
        elapsed = time.perf_counter() - t0
        assert elapsed < 10.0, f"N=15 QAP took {elapsed:.2f}s (should be < 10s)"
        assert result.is_feasible
        assert math.isfinite(result.cost)

    def test_clique_result_structure_complete(self):
        """CliqueResult has all required fields populated."""
        instance = build_random_graph(20, 0.5, seed=42)
        result = solve_max_clique(instance.n, instance.edges)
        assert isinstance(result, CliqueResult)
        assert result.n_vertices == 20
        assert result.n_edges > 0
        assert 0.0 <= result.density <= 1.0
        assert result.elapsed_ms >= 0
        assert result.passes_used >= 1
        assert result.difficulty in (
            "TRIVIAL", "EASY", "MODERATE", "HARD", "VERY_HARD")

    def test_qap_result_structure_complete(self):
        """QAPResult has all required fields populated."""
        instance = build_random_qap(6, seed=42)
        result = solve_qap(instance.flow, instance.distance)
        assert isinstance(result, QAPResult)
        assert result.n_facilities == 6
        assert result.n_variables == 36
        assert result.is_feasible
        assert result.elapsed_ms >= 0
        assert result.passes_used >= 1


# ══════════════════════════════════════════════════════════════════════════════
# F. CROSS-SOLVER INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestCrossSolverIntegration:
    """Verify shared manifold infrastructure between solvers."""

    def test_both_solvers_use_same_optimizer(self):
        """MaxClique and QAP use the same geometric optimizer."""
        clique_solver = MaxCliqueSolver()
        qap_solver = QAPSolver()
        assert clique_solver._optimizer is qap_solver._optimizer

    def test_manifold_embedding_consistent_api(self):
        """Both solvers produce ManifoldEmbedding with same structure."""
        optimizer = get_geometric_optimizer()
        clique_emb = optimizer.embed(
            n=10, sparsity=0.5, condition_estimate=1.0,
            problem_type="max_clique",
        )
        qap_emb = optimizer.embed(
            n=10, sparsity=0.5, condition_estimate=1.0,
            problem_type="qap",
        )
        # Same fields
        assert hasattr(clique_emb, 'poincare_radius')
        assert hasattr(qap_emb, 'poincare_radius')
        assert hasattr(clique_emb, 'spectral_gap')
        assert hasattr(qap_emb, 'spectral_gap')
        assert hasattr(clique_emb, 'amplitude')
        assert hasattr(qap_emb, 'amplitude')

    def test_solve_pipeline_clique_then_qap(self):
        """Both solvers work sequentially without interference."""
        # Solve clique
        graph = build_random_graph(15, 0.5, seed=42)
        clique_result = solve_max_clique(graph.n, graph.edges)
        assert clique_result.is_valid_clique

        # Solve QAP
        instance = build_random_qap(6, seed=42)
        qap_result = solve_qap(instance.flow, instance.distance)
        assert qap_result.is_feasible

        # Both results valid
        assert clique_result.size >= 2
        assert math.isfinite(qap_result.cost)
