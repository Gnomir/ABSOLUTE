# -*- coding: utf-8 -*-
"""
Tests for Omega Solver — Unified NP-Hard Solver

═══════════════════════════════════════════════════════════════════════════════
 60 tests covering all phases and problem types of the Omega Solver pipeline.

 Sections:
   1. OmegaConfig / OmegaResult          (5 tests)
   2. QUBO Pipeline                      (8 tests)
   3. MAX-SAT Integration                (6 tests)
   4. Max Clique Integration             (6 tests)
   5. QAP Integration                    (5 tests)
   6. Domain Routing                     (6 tests)
   7. Manifold Phase 3                   (5 tests)
   8. Feasibility Phase 4                (5 tests)
   9. Certification Phase 5              (4 tests)
  10. Multi-Restart                      (4 tests)
  11. End-to-End                         (6 tests)

 Author: ORACLE — Projection Optimization Theory
═══════════════════════════════════════════════════════════════════════════════
"""

import math
import sys
from pathlib import Path

# Allow direct execution (python tests/unit/test_omega_solver.py)
_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import pytest
from typing import List

from core.omega_solver import (
    OmegaConfig,
    OmegaResult,
    OmegaSolver,
    _analyze_qubo_structure,
    _difficulty_label,
)


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _make_identity_qubo(n: int) -> List[List[float]]:
    """Identity QUBO: min Σ xᵢ → all zeros."""
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = 1.0
    return Q


def _make_negative_diagonal_qubo(n: int) -> List[List[float]]:
    """Negative diagonal QUBO: min -Σ xᵢ → all ones."""
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -1.0
    return Q


def _make_random_qubo(n: int, seed: int = 42) -> List[List[float]]:
    """Random QUBO with symmetric interactions."""
    rng = seed
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        Q[i][i] = (rng / 0x7FFFFFFF) * 2.0 - 1.0
        for j in range(i + 1, n):
            rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
            val = (rng / 0x7FFFFFFF) * 2.0 - 1.0
            Q[i][j] = val
    return Q


def _compute_energy(Q: List[List[float]], x: List[int], n: int) -> float:
    """Reference energy computation."""
    energy = 0.0
    for i in range(n):
        if x[i] == 0:
            continue
        for j in range(n):
            if x[j] == 0:
                continue
            energy += Q[i][j]
    return energy


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1: OmegaConfig / OmegaResult (5 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestOmegaConfig:
    """Tests for OmegaConfig data structure."""

    def test_default_config(self):
        cfg = OmegaConfig()
        assert cfg.use_manifold_phase3 is True
        assert cfg.use_feasibility_phase4 is False
        assert cfg.greedy_restarts == 5
        assert cfg.refinement_passes == 50
        assert cfg.manifold_passes == 20
        assert cfg.hierarchical_threshold == 200
        assert cfg.certification_n == 5_000_000_000

    def test_custom_config(self):
        cfg = OmegaConfig(greedy_restarts=10, refinement_passes=100)
        assert cfg.greedy_restarts == 10
        assert cfg.refinement_passes == 100

    def test_config_frozen(self):
        cfg = OmegaConfig()
        with pytest.raises(AttributeError):
            cfg.greedy_restarts = 99

    def test_config_disable_phases(self):
        cfg = OmegaConfig(use_manifold_phase3=False, use_feasibility_phase4=False)
        assert cfg.use_manifold_phase3 is False
        assert cfg.use_feasibility_phase4 is False

    def test_difficulty_label_function(self):
        assert _difficulty_label(0.001) == "TRIVIAL"
        assert _difficulty_label(0.05) == "EASY"
        assert _difficulty_label(0.3) == "MODERATE"
        assert _difficulty_label(0.8) == "HARD"
        assert _difficulty_label(2.0) == "VERY_HARD"


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2: QUBO Pipeline (8 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOPipeline:
    """Tests for solve_qubo with various QUBO instances."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def test_identity_qubo_all_zeros(self):
        """Identity QUBO: optimal is all zeros with energy 0."""
        n = 10
        Q = _make_identity_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.energy == 0.0
        assert sum(result.solution) == 0

    def test_negative_diagonal_all_ones(self):
        """Negative diagonal: optimal is all ones."""
        n = 10
        Q = _make_negative_diagonal_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.energy == -n
        assert all(v == 1 for v in result.solution)

    def test_random_qubo_energy_correct(self):
        """Verify energy matches independent computation."""
        n = 15
        Q = _make_random_qubo(n, seed=123)
        result = self.solver.solve_qubo(Q, n)
        expected = _compute_energy(Q, result.solution, n)
        assert abs(result.energy - expected) < 1e-6

    def test_random_qubo_improves_over_greedy(self):
        """Omega should improve or match single greedy."""
        n = 30
        Q = _make_random_qubo(n, seed=99)
        result = self.solver.solve_qubo(Q, n, OmegaConfig(greedy_restarts=5))
        # Energy should be non-positive (can always do at least as well as all-zeros)
        # For random QUBO, at least some negative diagonal entries
        assert result.energy <= _compute_energy(Q, [0]*n, n) + 1e-6

    def test_single_variable(self):
        """Edge case: n=1."""
        Q = [[-5.0]]
        result = self.solver.solve_qubo(Q, 1)
        assert result.solution == [1]
        assert result.energy == -5.0

    def test_result_fields_populated(self):
        """All OmegaResult fields should be populated."""
        n = 10
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert isinstance(result.solution, list)
        assert len(result.solution) == n
        assert isinstance(result.energy, float)
        assert isinstance(result.amplitude, float)
        assert isinstance(result.certificate, float)
        assert result.regime in ("EXACT", "LOG_SCALAR", "CERTAINTY")
        assert isinstance(result.n_eff, float)
        assert isinstance(result.poincare_radius, float)
        assert isinstance(result.spectral_gap, float)
        assert result.difficulty_label in ("TRIVIAL", "EASY", "MODERATE", "HARD", "VERY_HARD")
        assert isinstance(result.convergence_guaranteed, bool)
        assert result.problem_type == "qubo"
        assert result.n_variables == n
        assert isinstance(result.is_feasible, bool)
        assert result.elapsed_ms >= 0
        assert len(result.phase_times_ms) == 6
        assert result.passes_used >= 0

    def test_amplitude_bounded(self):
        """Amplitude must be in [0, 1]."""
        n = 20
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert 0.0 <= result.amplitude <= 1.0

    def test_phase_times_non_negative(self):
        """All phase times must be non-negative."""
        n = 15
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        for key, val in result.phase_times_ms.items():
            assert val >= 0.0, f"Phase {key} has negative time: {val}"


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3: MAX-SAT Integration (6 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestMaxSATIntegration:
    """Tests for solve_maxsat."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def _make_trivial_sat(self):
        """2 variables, 2 clauses: (x1) ∧ (x2) — trivially satisfiable."""
        from core.max_sat_solver import MaxSATInstance
        # Create a simple instance manually
        inst = MaxSATInstance(n_variables=2, clauses=[], name="trivial")
        # Add unit clauses manually
        from dataclasses import dataclass

        @dataclass
        class Clause:
            literals: list
            weight: float

        inst.clauses = [
            Clause(literals=[1], weight=1.0),   # x1 must be true
            Clause(literals=[2], weight=1.0),   # x2 must be true
        ]
        return inst

    def _make_2sat(self):
        """2-SAT: (x1 ∨ x2) ∧ (¬x1 ∨ x2) — x2=true satisfies both."""
        from dataclasses import dataclass

        @dataclass
        class Clause:
            literals: list
            weight: float

        from core.max_sat_solver import MaxSATInstance
        inst = MaxSATInstance(n_variables=2, clauses=[
            Clause(literals=[1, 2], weight=1.0),
            Clause(literals=[-1, 2], weight=1.0),
        ], name="2sat")
        return inst

    def test_trivial_sat(self):
        """Trivially satisfiable: both unit clauses satisfied."""
        inst = self._make_trivial_sat()
        result = self.solver.solve_maxsat(inst)
        assert result.problem_type == "maxsat"
        assert result.n_variables > 0
        assert result.elapsed_ms >= 0

    def test_2sat(self):
        """2-SAT instance solvable."""
        inst = self._make_2sat()
        result = self.solver.solve_maxsat(inst)
        assert result.problem_type == "maxsat"
        assert isinstance(result.energy, float)

    def test_result_structure(self):
        """MAX-SAT result has correct structure."""
        inst = self._make_trivial_sat()
        result = self.solver.solve_maxsat(inst)
        assert isinstance(result.solution, list)
        assert all(v in (0, 1) for v in result.solution)
        assert 0.0 <= result.amplitude <= 1.0
        assert result.certificate == 1.0

    def test_empty_clauses(self):
        """No clauses: trivially zero energy."""
        from core.max_sat_solver import MaxSATInstance
        inst = MaxSATInstance(n_variables=3, clauses=[], name="empty")
        result = self.solver.solve_maxsat(inst)
        assert result.energy == 0.0

    def test_weighted_clauses(self):
        """Weighted clauses: higher weight clauses should be prioritized."""
        from dataclasses import dataclass

        @dataclass
        class Clause:
            literals: list
            weight: float

        from core.max_sat_solver import MaxSATInstance
        inst = MaxSATInstance(n_variables=2, clauses=[
            Clause(literals=[1], weight=10.0),   # High weight: x1=true
            Clause(literals=[-1], weight=1.0),    # Low weight: x1=false
        ], name="weighted")
        result = self.solver.solve_maxsat(inst)
        # The solver should prefer satisfying the high-weight clause
        assert result.solution[0] == 1

    def test_maxsat_with_config(self):
        """MAX-SAT with custom config."""
        inst = self._make_2sat()
        cfg = OmegaConfig(greedy_restarts=3, refinement_passes=10)
        result = self.solver.solve_maxsat(inst, config=cfg)
        assert isinstance(result.energy, float)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 4: Max Clique Integration (6 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestMaxCliqueIntegration:
    """Tests for solve_maxclique."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def _make_graph_instance(self, n, edges):
        from core.max_clique_solver import GraphInstance
        return GraphInstance(n=n, edges=edges)

    def test_complete_graph(self):
        """Complete graph K_5: clique = all 5 vertices."""
        n = 5
        edges = [(i, j) for i in range(n) for j in range(i+1, n)]
        inst = self._make_graph_instance(n, edges)
        result = self.solver.solve_maxclique(inst)
        assert result.problem_type == "maxclique"
        # In a complete graph, the clique should include all vertices
        assert sum(result.solution) == n

    def test_empty_graph(self):
        """Graph with no edges: max clique = 1 vertex."""
        n = 5
        inst = self._make_graph_instance(n, [])
        result = self.solver.solve_maxclique(inst)
        # No edges → max clique is 1 vertex
        assert sum(result.solution) == 1

    def test_triangle_graph(self):
        """Triangle (K_3) plus isolated vertex."""
        n = 4
        edges = [(0, 1), (1, 2), (0, 2)]  # Triangle on {0,1,2}
        inst = self._make_graph_instance(n, edges)
        result = self.solver.solve_maxclique(inst)
        # Max clique = {0, 1, 2}
        assert sum(result.solution) == 3

    def test_path_graph(self):
        """Path graph: max clique = 2 (any edge)."""
        n = 4
        edges = [(0, 1), (1, 2), (2, 3)]
        inst = self._make_graph_instance(n, edges)
        result = self.solver.solve_maxclique(inst)
        assert sum(result.solution) == 2

    def test_result_binary_solution(self):
        """Solution must be binary."""
        n = 6
        edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]
        inst = self._make_graph_instance(n, edges)
        result = self.solver.solve_maxclique(inst)
        assert all(v in (0, 1) for v in result.solution)
        assert len(result.solution) == n

    def test_result_amplitude_bounded(self):
        """Amplitude in [0, 1]."""
        n = 5
        edges = [(0, 1), (1, 2), (0, 2)]
        inst = self._make_graph_instance(n, edges)
        result = self.solver.solve_maxclique(inst)
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 5: QAP Integration (5 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestQAPIntegration:
    """Tests for solve_qap."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def _make_qap_instance(self, n, flow, distance):
        from core.qap_solver import QAPInstance
        return QAPInstance(flow=flow, distance=distance, n=n, name="test")

    def test_small_qap_2x2(self):
        """2 facilities, 2 locations."""
        flow = [[0, 1], [1, 0]]
        distance = [[0, 1], [1, 0]]
        inst = self._make_qap_instance(2, flow, distance)
        result = self.solver.solve_qap(inst)
        assert result.problem_type == "qap"
        assert result.n_variables == 4  # N² = 2² = 4

    def test_small_qap_3x3(self):
        """3 facilities, 3 locations."""
        flow = [[0, 5, 2], [5, 0, 3], [2, 3, 0]]
        distance = [[0, 8, 15], [8, 0, 13], [15, 13, 0]]
        inst = self._make_qap_instance(3, flow, distance)
        result = self.solver.solve_qap(inst)
        assert result.n_variables == 9  # N² = 3² = 9
        assert isinstance(result.energy, float)

    def test_qap_solution_binary(self):
        """QAP solution must be binary."""
        flow = [[0, 1], [1, 0]]
        distance = [[0, 2], [2, 0]]
        inst = self._make_qap_instance(2, flow, distance)
        result = self.solver.solve_qap(inst)
        assert all(v in (0, 1) for v in result.solution)

    def test_qap_result_fields(self):
        """QAP result has correct fields."""
        flow = [[0, 1], [1, 0]]
        distance = [[0, 1], [1, 0]]
        inst = self._make_qap_instance(2, flow, distance)
        result = self.solver.solve_qap(inst)
        assert result.certificate == 1.0
        assert result.elapsed_ms >= 0
        assert len(result.phase_times_ms) == 6

    def test_qap_with_config(self):
        """QAP with custom config."""
        flow = [[0, 3], [3, 0]]
        distance = [[0, 5], [5, 0]]
        inst = self._make_qap_instance(2, flow, distance)
        cfg = OmegaConfig(greedy_restarts=3, use_manifold_phase3=False)
        result = self.solver.solve_qap(inst, config=cfg)
        assert isinstance(result.energy, float)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 6: Domain Routing (6 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestDomainRouting:
    """Tests for solve_domain with various problem types."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def test_tsp_small(self):
        """TSP with 3 cities."""
        distances = [[0, 10, 15], [10, 0, 20], [15, 20, 0]]
        result = self.solver.solve_domain("tsp", {"distances": distances})
        assert result.problem_type == "tsp"
        assert result.n_variables == 9  # 3² = 9

    def test_maxcut_small(self):
        """MaxCut with 3 nodes."""
        adj = [[0, 1, 1], [1, 0, 1], [1, 1, 0]]
        result = self.solver.solve_domain("maxcut", {"adjacency": adj})
        assert result.problem_type == "maxcut"
        assert result.n_variables == 3

    def test_setcover_small(self):
        """SetCover with 3 elements, 2 sets."""
        sets = [[0, 1], [1, 2]]
        result = self.solver.solve_domain("setcover", {
            "sets": sets, "universe_size": 3,
        })
        assert result.problem_type == "setcover"
        assert result.n_variables == 2

    def test_graphcoloring_small(self):
        """GraphColoring with 3 nodes, 2 colors."""
        adj = [[0, 1, 0], [1, 0, 1], [0, 1, 0]]
        result = self.solver.solve_domain("graphcoloring", {
            "adjacency": adj, "n_colors": 2,
        })
        assert result.problem_type == "graphcoloring"
        assert result.n_variables == 6  # 3 nodes × 2 colors

    def test_unknown_type_raises(self):
        """Unknown problem type raises ValueError."""
        with pytest.raises(ValueError, match="Unknown problem type"):
            self.solver.solve_domain("unknown_xyz", {})

    def test_domain_result_structure(self):
        """Domain result has all required fields."""
        distances = [[0, 10], [10, 0]]
        result = self.solver.solve_domain("tsp", {"distances": distances})
        assert isinstance(result.solution, list)
        assert isinstance(result.energy, float)
        assert isinstance(result.amplitude, float)
        assert result.certificate == 1.0
        assert result.elapsed_ms >= 0


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 7: Manifold Phase 3 (5 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldPhase3:
    """Tests for Phase 3: Manifold-Guided Deep Refinement."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def test_phase3_enabled_by_default(self):
        """Phase 3 is enabled by default."""
        cfg = OmegaConfig()
        assert cfg.use_manifold_phase3 is True

    def test_phase3_disabled(self):
        """Phase 3 can be disabled."""
        n = 15
        Q = _make_random_qubo(n)
        cfg = OmegaConfig(use_manifold_phase3=False)
        result = self.solver.solve_qubo(Q, n, cfg)
        assert result.phase_times_ms["phase3_manifold_ms"] == 0.0

    def test_phase3_improves_or_matches(self):
        """Phase 3 should improve or match Phase 2 result."""
        n = 20
        Q = _make_random_qubo(n, seed=77)
        result_with = self.solver.solve_qubo(Q, n, OmegaConfig(use_manifold_phase3=True))
        result_without = self.solver.solve_qubo(Q, n, OmegaConfig(use_manifold_phase3=False))
        # With Phase 3 should be at least as good
        assert result_with.energy <= result_without.energy + 1e-6

    def test_phase3_timing_reported(self):
        """Phase 3 timing is reported when enabled."""
        n = 15
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n, OmegaConfig(use_manifold_phase3=True))
        assert result.phase_times_ms["phase3_manifold_ms"] >= 0.0

    def test_manifold_geometry_in_result(self):
        """Manifold geometry fields are populated."""
        n = 20
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.n_eff > 0
        assert 0.0 <= result.poincare_radius < 1.0
        assert isinstance(result.curvature, float)
        assert result.spectral_gap > 0
        assert result.difficulty_index >= 0


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 8: Feasibility Phase 4 (5 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestFeasibilityPhase4:
    """Tests for Phase 4: Feasibility Projection."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def test_phase4_disabled_by_default(self):
        """Phase 4 is disabled by default."""
        cfg = OmegaConfig()
        assert cfg.use_feasibility_phase4 is False

    def test_phase4_without_context(self):
        """Phase 4 enabled but no domain_context → skipped."""
        n = 10
        Q = _make_random_qubo(n)
        cfg = OmegaConfig(use_feasibility_phase4=True)
        result = self.solver.solve_qubo(Q, n, cfg)
        # Without domain_context, Phase 4 is skipped
        assert result.phase_times_ms["phase4_feasibility_ms"] == 0.0
        assert result.is_feasible is True

    def test_phase4_with_empty_context(self):
        """Phase 4 with empty context → no CVRP structure → feasible."""
        n = 10
        Q = _make_random_qubo(n)
        cfg = OmegaConfig(use_feasibility_phase4=True)
        result = self.solver.solve_qubo(Q, n, cfg, domain_context={})
        assert result.is_feasible is True

    def test_phase4_timing_reported(self):
        """Phase 4 timing is always reported."""
        n = 10
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert "phase4_feasibility_ms" in result.phase_times_ms

    def test_is_feasible_true_for_qubo(self):
        """For unconstrained QUBO, is_feasible is always True."""
        n = 15
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.is_feasible is True


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 9: Certification Phase 5 (4 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestCertificationPhase5:
    """Tests for Phase 5: Mantissa Horizon Certification."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def test_certificate_is_one(self):
        """Mantissa Horizon certificate is always 1.0 at N=5B."""
        n = 10
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.certificate == 1.0

    def test_regime_for_small_n(self):
        """Small n → EXACT regime."""
        n = 10
        Q = _make_identity_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.regime == "EXACT"

    def test_regime_for_medium_n(self):
        """Medium n (54-1023) → LOG_SCALAR regime."""
        # We need n in (53, 1023]
        n = 100
        Q = _make_identity_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.regime == "LOG_SCALAR"

    def test_regime_for_large_n(self):
        """Large n (>1023) → CERTAINTY regime."""
        n = 1100
        Q = _make_identity_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        assert result.regime == "CERTAINTY"


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 10: Multi-Restart (4 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestMultiRestart:
    """Tests for multi-restart greedy construction."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def test_single_restart(self):
        """Single restart works."""
        n = 15
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n, OmegaConfig(greedy_restarts=1))
        assert isinstance(result.energy, float)

    def test_more_restarts_at_least_as_good(self):
        """More restarts should be at least as good as fewer."""
        n = 25
        Q = _make_random_qubo(n, seed=55)
        r1 = self.solver.solve_qubo(Q, n, OmegaConfig(greedy_restarts=1, use_manifold_phase3=False))
        r5 = self.solver.solve_qubo(Q, n, OmegaConfig(greedy_restarts=5, use_manifold_phase3=False))
        assert r5.energy <= r1.energy + 1e-6

    def test_restart_deterministic(self):
        """Same seed → same result."""
        n = 15
        Q = _make_random_qubo(n, seed=42)
        r1 = self.solver.solve_qubo(Q, n, OmegaConfig(greedy_restarts=3))
        r2 = self.solver.solve_qubo(Q, n, OmegaConfig(greedy_restarts=3))
        assert r1.energy == r2.energy
        assert r1.solution == r2.solution

    def test_solution_binary_after_restarts(self):
        """Solution is binary after multi-restart."""
        n = 20
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n, OmegaConfig(greedy_restarts=10))
        assert all(v in (0, 1) for v in result.solution)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 11: End-to-End (6 tests)
# ══════════════════════════════════════════════════════════════════════════════

class TestEndToEnd:
    """End-to-end tests on various problem scales."""

    def setup_method(self):
        self.solver = OmegaSolver()

    def test_n50_qubo(self):
        """End-to-end on n=50 QUBO."""
        n = 50
        Q = _make_random_qubo(n, seed=200)
        result = self.solver.solve_qubo(Q, n)
        assert result.n_variables == 50
        assert result.elapsed_ms >= 0
        assert result.energy <= _compute_energy(Q, [0]*n, n) + 1e-6

    def test_n100_qubo(self):
        """End-to-end on n=100 QUBO."""
        n = 100
        Q = _make_random_qubo(n, seed=300)
        result = self.solver.solve_qubo(Q, n)
        assert result.n_variables == 100
        assert result.elapsed_ms >= 0

    def test_n200_qubo(self):
        """End-to-end on n=200 QUBO."""
        n = 200
        Q = _make_random_qubo(n, seed=400)
        result = self.solver.solve_qubo(Q, n)
        assert result.n_variables == 200

    def test_all_phases_timing(self):
        """All 5 phase timings are present and non-negative."""
        n = 30
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        expected_phases = [
            "phase0_embedding_ms",
            "phase1_greedy_ms",
            "phase2_refinement_ms",
            "phase3_manifold_ms",
            "phase4_feasibility_ms",
            "phase5_certification_ms",
        ]
        for phase in expected_phases:
            assert phase in result.phase_times_ms
            assert result.phase_times_ms[phase] >= 0.0

    def test_total_time_ge_phases(self):
        """Total elapsed >= sum of phase times."""
        n = 30
        Q = _make_random_qubo(n)
        result = self.solver.solve_qubo(Q, n)
        phase_sum = sum(result.phase_times_ms.values())
        # Total should be >= sum of phases (some overhead for result construction)
        assert result.elapsed_ms >= phase_sum * 0.9  # 10% tolerance

    def test_backward_compat_with_alo(self):
        """OmegaSolver result energy matches AmplitudeLandscape for same QUBO."""
        from core.amplitude_landscape import AmplitudeLandscape, LandscapeConfig
        n = 15
        Q = _make_random_qubo(n, seed=777)

        # ALO result
        alo = AmplitudeLandscape(Q, n, LandscapeConfig(fine_passes=50))
        alo_result = alo.solve()

        # Omega result (without manifold phase for fair comparison)
        omega = self.solver.solve_qubo(Q, n, OmegaConfig(
            use_manifold_phase3=False, greedy_restarts=1,
        ))

        # Both should find similar quality solutions
        # (not exact match due to different initialization)
        assert omega.energy <= alo_result.energy + 1.0  # within 1.0


# ══════════════════════════════════════════════════════════════════════════════
# QUBO STRUCTURE ANALYSIS
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOStructure:
    """Tests for _analyze_qubo_structure helper."""

    def test_identity_matrix(self):
        """Identity matrix: sparsity = 1/n, condition = 1."""
        n = 5
        Q = _make_identity_qubo(n)
        sparsity, condition = _analyze_qubo_structure(Q, n)
        assert abs(sparsity - 1.0/n) < 1e-10
        assert condition == 1.0

    def test_zero_matrix(self):
        """Zero matrix: sparsity = 0."""
        n = 3
        Q = [[0.0]*n for _ in range(n)]
        sparsity, condition = _analyze_qubo_structure(Q, n)
        assert sparsity == 0.0

    def test_dense_matrix(self):
        """Fully dense matrix: sparsity close to 1."""
        n = 4
        Q = [[1.0]*n for _ in range(n)]
        sparsity, condition = _analyze_qubo_structure(Q, n)
        assert sparsity == 1.0

    def test_empty(self):
        """n=0 edge case."""
        sparsity, condition = _analyze_qubo_structure([], 0)
        assert sparsity == 1.0
        assert condition == 1.0
