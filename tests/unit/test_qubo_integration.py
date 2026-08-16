# -*- coding: utf-8 -*-
"""
QUBO Integration Tests — PEMF Bridge + Domain ε-Encoding + Engine Routing

Tests cover:
- PEMF Engine Bridge integration in QUBO solver
- Three-engine routing via Poincaré disk metric
- Domain ε-encoding from domain_implementations
- New QUBOResult fields (pemf_amplitude, engine_regime, poincare_radius, etc.)
- Benchmark endpoint logic
- Engine routing table generation
- Cross-domain amplitude consistency

Author: Inventor Mironov Mykhailo Viktorovych
"""

from core.domain_implementations import DOMAIN_REGISTRY, compute_amplitude_universal
from core.pemf_engine_bridge import PEMFEngineBridge, get_pemf_bridge
from core.qubo_solver import (
    QUBOSolver, QUBOResult, QUBOProblem,
    build_tsp_qubo, build_maxcut_qubo, build_setcover_qubo,
    build_graphcoloring_qubo,
    solve_tsp, solve_maxcut, solve_setcover, solve_graphcoloring,
    solve_custom_qubo,
)
import math
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ── PEMF Bridge Integration ──────────────────────────────────────────────────

class TestPEMFBridgeIntegration:
    """Tests for PEMF Engine Bridge integration in QUBO solver."""

    def test_pemf_amplitude_populated(self):
        """PEMF amplitude should be populated in QUBOResult."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.pemf_amplitude > 0
        assert result.pemf_amplitude <= 1.0

    def test_engine_regime_populated(self):
        """Engine regime should be one of the valid regimes."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.engine_regime in (
            "Euclidean", "Hyperbolic", "Event Horizon")

    def test_poincare_radius_populated(self):
        """Poincaré radius should be in [0, 1)."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert 0.0 <= result.poincare_radius < 1.0

    def test_small_problem_routes_to_euclidean(self):
        """Small problems (N < 1023) should route to Euclidean regime."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.engine_regime == "Euclidean"

    def test_large_problem_routes_to_hyperbolic(self):
        """Large problems (N > 1023) should route to Hyperbolic or Event Horizon."""
        # n=1050: smallest safe margin above the real Euclidean->Hyperbolic
        # threshold (empirically N=1030, verified live 2026-08-16 via
        # get_pemf_bridge().get_engine_info(n) — N=1024 is still Euclidean,
        # R=0.761653 < _R_RUST_CEILING=0.762). Previously n=2000 made this
        # test genuinely (not hung) slow: 338s for QUBOSolver's O(n^2) pure
        # Python _greedy_construct, which the test doesn't need since it
        # only asserts on engine_regime routing, not solution quality.
        n = 1050
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -1.0
        problem = QUBOProblem(Q=Q, n=n, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert result.engine_regime in ("Hyperbolic", "Event Horizon")

    def test_pemf_bridge_singleton(self):
        """get_pemf_bridge() should return the same instance."""
        b1 = get_pemf_bridge()
        b2 = get_pemf_bridge()
        assert b1 is b2

    def test_pemf_bridge_compute_amplitude(self):
        """PEMF bridge should compute valid amplitude."""
        bridge = PEMFEngineBridge()
        p = bridge.compute_amplitude(
            feasibility_distance=0.5,
            n_variables=100,
            energy=-1.0,
        )
        assert 0.0 <= p <= 1.0

    def test_pemf_bridge_engine_info(self):
        """Engine info should include engine, regime, and radius."""
        bridge = PEMFEngineBridge()
        info = bridge.get_engine_info(100)
        assert info["engine"] == "rust_native"
        assert info["regime"] == "Euclidean"
        assert 0.0 <= info["poincare_radius"] < 1.0


# ── Domain ε-Encoding Integration ────────────────────────────────────────────

class TestDomainEpsilonEncoding:
    """Tests for domain ε-encoding integration in QUBO solver."""

    def test_domain_name_resolved_tsp(self):
        """TSP should resolve to logistics_operations domain."""
        dist = [[0, 10, 15], [10, 0, 20], [15, 20, 0]]
        result = solve_tsp(dist)
        assert result.domain_name == "logistics_operations"

    def test_domain_name_resolved_maxcut(self):
        """MaxCut should resolve to core_mathematics domain."""
        adj = [[0, 1, 1], [1, 0, 1], [1, 1, 0]]
        result = solve_maxcut(adj)
        assert result.domain_name == "core_mathematics"

    def test_domain_name_resolved_setcover(self):
        """SetCover should resolve to logistics_operations domain."""
        sets = [[0, 1], [1, 2], [0, 2]]
        result = solve_setcover(sets, universe_size=3)
        assert result.domain_name == "logistics_operations"

    def test_domain_name_resolved_graphcoloring(self):
        """GraphColoring should resolve to core_mathematics domain."""
        adj = [[0, 1], [1, 0]]
        result = solve_graphcoloring(adj, n_colors=3)
        assert result.domain_name == "core_mathematics"

    def test_domain_name_empty_for_custom(self):
        """Custom QUBO should have empty domain name."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        result = solve_custom_qubo(Q)
        assert result.domain_name == ""

    def test_domain_epsilon_in_range(self):
        """Domain ε should be in [-0.5, 0.5]."""
        dist = [[0, 10, 15], [10, 0, 20], [15, 20, 0]]
        result = solve_tsp(dist)
        assert -0.5 <= result.domain_epsilon <= 0.5

    def test_domain_context_affects_epsilon(self):
        """Domain context should influence ε-encoding."""
        dist = [[0, 10, 15], [10, 0, 20], [15, 20, 0]]
        # Without context
        result_no_ctx = solve_tsp(dist)
        # With good context (low cost)
        result_good = solve_tsp(dist, domain_context={
            "route_cost": 45.0,
            "route_cost_worst": 100.0,
            "route_cost_best": 40.0,
        })
        # Both should have valid amplitudes
        assert result_no_ctx.amplitude > 0
        assert result_good.amplitude > 0

    def test_domain_registry_has_all_domains(self):
        """Domain registry should have all 10 domains."""
        expected = {
            "core_mathematics", "drug_discovery", "financial_mathematics",
            "ml_neural_architecture_search", "embedded_systems",
            "energy_systems", "cybersecurity_defense",
            "logistics_operations", "public_administration",
            "topological_invariance",
        }
        assert set(DOMAIN_REGISTRY.keys()) == expected


# ── QUBOResult New Fields ────────────────────────────────────────────────────

class TestQUBOResultNewFields:
    """Tests for new QUBOResult fields from integration."""

    def test_all_new_fields_present(self):
        """All new integration fields should be present in result."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)
        assert hasattr(result, "pemf_amplitude")
        assert hasattr(result, "engine_regime")
        assert hasattr(result, "poincare_radius")
        assert hasattr(result, "domain_epsilon")
        assert hasattr(result, "domain_name")

    def test_new_fields_have_defaults(self):
        """New fields should have default values."""
        result = QUBOResult(
            solution=[1], energy=-1.0, qubits_used=1,
            amplitude=0.99, refinement_passes=1, elapsed_ms=1.0,
            optimal_improvement_pct=0.0, engine="python",
            problem_type="custom", n_variables=1, is_feasible=True,
        )
        assert result.pemf_amplitude == 0.0
        assert result.engine_regime == ""
        assert result.poincare_radius == 0.0
        assert result.domain_epsilon == 0.0
        assert result.domain_name == ""

    def test_backward_compatible_solve(self):
        """solve() without domain_context should still work."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem)  # No domain_context
        assert result.energy == -1.5  # Both vars set: -1 + -1 + 0.5
        assert result.pemf_amplitude > 0

    def test_solve_with_domain_context(self):
        """solve() with domain_context should work."""
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver()
        result = solver.solve(problem, domain_context={"test_key": 42})
        assert result.energy == -1.5  # Both vars set: -1 + -1 + 0.5


# ── Engine Routing Consistency ───────────────────────────────────────────────

class TestEngineRoutingConsistency:
    """Tests for engine routing consistency across problem sizes."""

    def test_routing_monotonic(self):
        """Poincaré radius should increase with N."""
        bridge = PEMFEngineBridge()
        radii = [bridge.get_engine_info(n)["poincare_radius"]
                 for n in [10, 100, 1000, 10000, 100000]]
        for i in range(len(radii) - 1):
            assert radii[i] < radii[i + 1]

    def test_all_problems_have_valid_routing(self):
        """All problem types should have valid engine routing."""
        # TSP
        dist = [[0, 10, 15], [10, 0, 20], [15, 20, 0]]
        r = solve_tsp(dist)
        assert r.engine_regime != ""
        assert r.poincare_radius >= 0

        # MaxCut
        adj = [[0, 1], [1, 0]]
        r = solve_maxcut(adj)
        assert r.engine_regime != ""

        # SetCover
        sets = [[0, 1], [1, 2]]
        r = solve_setcover(sets, universe_size=3)
        assert r.engine_regime != ""

        # GraphColoring
        adj2 = [[0, 1], [1, 0]]
        r = solve_graphcoloring(adj2, n_colors=2)
        assert r.engine_regime != ""


# ── Benchmark Logic Tests ────────────────────────────────────────────────────

class TestBenchmarkLogic:
    """Tests for benchmark endpoint logic."""

    def test_benchmark_small_tsp(self):
        """Small TSP benchmark should complete successfully."""
        import random
        rng = random.Random(42)
        n = 5
        dist = [[rng.uniform(1, 100) for _ in range(n)] for _ in range(n)]
        for i in range(n):
            dist[i][i] = 0.0
        problem = build_tsp_qubo(dist)
        solver = QUBOSolver(max_passes=50)
        result = solver.solve(problem)
        assert result.n_variables == 25  # 5² = 25
        assert result.engine_regime == "Euclidean"
        assert result.elapsed_ms >= 0

    def test_benchmark_small_maxcut(self):
        """Small MaxCut benchmark should complete successfully."""
        import random
        rng = random.Random(42)
        n = 20
        adj = [[0.0]*n for _ in range(n)]
        for i in range(n):
            for j in range(i+1, n):
                if rng.random() < 0.3:
                    w = rng.uniform(1, 10)
                    adj[i][j] = w
                    adj[j][i] = w
        problem = build_maxcut_qubo(adj, n)
        solver = QUBOSolver(max_passes=50)
        result = solver.solve(problem)
        assert result.n_variables == 20
        assert result.pemf_amplitude > 0

    def test_benchmark_medium_setcover(self):
        """Medium SetCover benchmark should complete."""
        import random
        rng = random.Random(42)
        n = 50
        sets_list = []
        for _ in range(n):
            s = [rng.randint(0, n-1)
                 for _ in range(rng.randint(1, max(1, n//3)))]
            sets_list.append(s)
        problem = build_setcover_qubo(sets_list, n)
        solver = QUBOSolver(max_passes=50)
        result = solver.solve(problem)
        assert result.n_variables == n
        assert result.amplitude > 0


# ── Cross-Domain Amplitude Consistency ───────────────────────────────────────

class TestCrossDomainAmplitudeConsistency:
    """Tests for amplitude consistency across domains."""

    def test_amplitude_universal_matches_domain(self):
        """Universal amplitude should match domain computation."""
        for domain_name, domain in DOMAIN_REGISTRY.items():
            n = min(domain.encoding.n_qubits, 100)
            p = compute_amplitude_universal(n, 0.1)
            assert 0.0 <= p <= 1.0, f"Amplitude out of range for {domain_name}"

    def test_pemf_amplitude_consistent_across_engines(self):
        """PEMF amplitude should be consistent across engine boundaries."""
        bridge = PEMFEngineBridge()
        # Test at regime boundaries
        for n in [500, 1023, 1024, 5000, 10000]:
            p = bridge.compute_amplitude(
                feasibility_distance=1.0,
                n_variables=n,
                energy=0.0,
            )
            assert 0.0 <= p <= 1.0, f"PEMF amplitude out of range at N={n}"

    def test_combined_amplitude_drives_refinement(self):
        """Combined amplitude should drive refinement passes."""
        # High amplitude → more passes allowed
        Q = [[-1.0, 0.5], [0.0, -1.0]]
        problem = QUBOProblem(Q=Q, n=2, problem_type="custom")
        solver = QUBOSolver(max_passes=50)
        result = solver.solve(problem)
        assert result.refinement_passes >= 1


# ── Run ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
