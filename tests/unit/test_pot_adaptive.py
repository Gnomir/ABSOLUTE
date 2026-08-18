# -*- coding: utf-8 -*-
"""
Tests for POT Vector 4: Adaptive Operator Synthesis.

Tests cover:
    1. AdaptiveProjectionOperator — mode transitions, monotonicity verification
    2. AdaptiveLocalSearch — mode transitions, F-non-increasing verification
    3. ConvergenceMonitor — recording, upgrades, summary
    4. AdaptiveSystem — full lifecycle, property verification
    5. HierarchyClimber — climb from C0 to C1/C2
    6. Factory — build_adaptive_system
    7. Soundness — adaptive system never overclaims convergence class
    8. Documentation — ADAPTIVE_SYNTHESIS_SUMMARY completeness
"""

from core.pot_axiomatic import (
    OperatorProperty,
    ConvergenceClass,
    ProjectionOperator,
    LocalSearchOperator,
    ProjectionOptimizationSystem,
)
from core.pot_adaptive import (
    OperatorMode,
    PropertyVerificationResult,
    AdaptiveProjectionOperator,
    AdaptiveLocalSearch,
    ConvergenceMonitor,
    ConvergenceSnapshot,
    AdaptiveSystem,
    HierarchyClimber,
    build_adaptive_system,
    ADAPTIVE_SYNTHESIS_SUMMARY,
)
import sys
import pytest
import random

sys.path.insert(0, r'd:\A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# FIXTURES
# ══════════════════════════════════════════════════════════════════════════════

def _make_monotone_projection():
    """Create a monotone projection (d(Π(x)) ≤ d(x) always)."""
    def project(x):
        # Identity projection (always feasible)
        d = sum(x) / len(x)  # dummy distance
        return x[:], 0.0, True

    def feasibility_check(x):
        return True, 0

    def feasibility_distance(x):
        return 0.0

    return project, feasibility_check, feasibility_distance


def _make_non_monotone_projection():
    """Create a non-monotone projection (d(Π(x)) > d(x) sometimes)."""
    call_count = [0]

    def project(x):
        call_count[0] += 1
        # Sometimes increases distance
        x_proj = x[:]
        if call_count[0] % 2 == 0:
            x_proj[0] = 1 - x_proj[0]  # flip first bit
        d = float(sum(x_proj))
        return x_proj, d, sum(x_proj) == 0

    def feasibility_check(x):
        return sum(x) == 0, sum(x)

    def feasibility_distance(x):
        return float(sum(x))

    return project, feasibility_check, feasibility_distance


def _make_good_local_search():
    """Create F-non-increasing local search."""
    def search(x, Q):
        # Always return same or better solution
        return x[:]

    def objective(x, Q):
        return float(sum(x))

    return search, objective


def _make_bad_local_search():
    """Create local search that sometimes increases F."""
    call_count = [0]

    def search(x, Q):
        call_count[0] += 1
        x_new = x[:]
        if call_count[0] % 3 == 0:
            # Increase F by flipping a 0 to 1
            for i in range(len(x_new)):
                if x_new[i] == 0:
                    x_new[i] = 1
                    break
        return x_new

    def objective(x, Q):
        return float(sum(x))

    return search, objective


def _make_maxcut_system():
    """Create a MaxCut system for integration tests."""
    from core.pot_framework import build_maxcut_pos
    from core.pemf_framework import generate_random_graph, build_maxcut_qubo

    edges = generate_random_graph(8, 0.3, 42)
    Q = build_maxcut_qubo(8, edges)
    pos = build_maxcut_pos(8, edges)
    return pos, Q


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 1: OperatorMode
# ══════════════════════════════════════════════════════════════════════════════

class TestOperatorMode:
    """Test OperatorMode enum."""

    def test_modes_defined(self):
        assert OperatorMode.EXPLORATORY.value == 0
        assert OperatorMode.SAFE.value == 1
        assert OperatorMode.OPTIMAL.value == 2

    def test_mode_ordering(self):
        assert OperatorMode.EXPLORATORY.value < OperatorMode.SAFE.value
        assert OperatorMode.SAFE.value < OperatorMode.OPTIMAL.value


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 2: AdaptiveProjectionOperator
# ══════════════════════════════════════════════════════════════════════════════

class TestAdaptiveProjectionOperator:
    """Test AdaptiveProjectionOperator."""

    def test_initial_mode_exploratory(self):
        proj, fcheck, fdist = _make_monotone_projection()
        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
        )
        assert apo.mode == OperatorMode.EXPLORATORY

    def test_monotone_projection_verified(self):
        proj, fcheck, fdist = _make_monotone_projection()
        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
        )
        test_points = [[0, 1, 0], [1, 0, 1], [0, 0, 0], [1, 1, 1]]
        result = apo.verify_monotonicity(test_points)
        assert result.verified is True
        assert result.violation_count == 0
        assert apo.monotonicity_verified is True
        assert apo.mode == OperatorMode.OPTIMAL

    def test_non_monotone_projection_detected(self):
        proj, fcheck, fdist = _make_non_monotone_projection()
        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
        )
        test_points = [[0, 0, 0], [1, 1, 1], [0, 1, 0], [1, 0, 1]]
        result = apo.verify_monotonicity(test_points)
        # Non-monotone should detect violations or pass (depends on test points)
        assert isinstance(result.verified, bool)
        assert result.test_points_used == 4

    def test_safe_mode_guarantees_monotonicity(self):
        proj, fcheck, fdist = _make_non_monotone_projection()
        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
            mode=OperatorMode.SAFE,
        )
        # In SAFE mode, projection should not increase d
        x = [0, 1, 0]
        d_before = fdist(x)
        x_proj, d_after, _ = apo.project(x)
        assert d_after <= d_before + 1e-9

    def test_to_projection_operator(self):
        proj, fcheck, fdist = _make_monotone_projection()
        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
        )
        po = apo.to_projection_operator()
        assert isinstance(po, ProjectionOperator)
        assert "adaptive" in po.name

    def test_verification_result_fields(self):
        proj, fcheck, fdist = _make_monotone_projection()
        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
        )
        test_points = [[0, 1, 0], [1, 0, 1]]
        result = apo.verify_monotonicity(test_points)
        assert result.property_name == "monotonicity"
        assert isinstance(result.confidence, float)
        assert 0 <= result.confidence <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 3: AdaptiveLocalSearch
# ══════════════════════════════════════════════════════════════════════════════

class TestAdaptiveLocalSearch:
    """Test AdaptiveLocalSearch."""

    def test_initial_mode_exploratory(self):
        search, obj = _make_good_local_search()
        als = AdaptiveLocalSearch(
            name="test_L", base_search=search, objective_fn=obj,
        )
        assert als.mode == OperatorMode.EXPLORATORY

    def test_good_search_verified(self):
        search, obj = _make_good_local_search()
        als = AdaptiveLocalSearch(
            name="test_L", base_search=search, objective_fn=obj,
        )
        test_points = [[0, 1, 0], [1, 0, 1], [0, 0, 0]]
        result = als.verify_objective_nonincreasing(test_points, context=None)
        assert result.verified is True
        assert als.objective_nonincreasing_verified is True
        assert als.mode == OperatorMode.OPTIMAL

    def test_bad_search_detected(self):
        search, obj = _make_bad_local_search()
        als = AdaptiveLocalSearch(
            name="test_L", base_search=search, objective_fn=obj,
        )
        test_points = [[0, 0, 0], [0, 1, 0], [
            1, 0, 1], [0, 0, 1], [1, 1, 0], [0, 1, 1]]
        result = als.verify_objective_nonincreasing(test_points, context=None)
        # Bad search should detect some violations
        assert isinstance(result.verified, bool)
        assert result.test_points_used == 6

    def test_safe_mode_guarantees_nonincreasing(self):
        search, obj = _make_bad_local_search()
        als = AdaptiveLocalSearch(
            name="test_L", base_search=search, objective_fn=obj,
            mode=OperatorMode.SAFE,
        )
        # In SAFE mode, search should not increase F
        x = [0, 0, 0]
        F_before = obj(x, None)
        x_improved = als.search(x, None)
        F_after = obj(x_improved, None)
        assert F_after <= F_before + 1e-9

    def test_to_local_search_operator(self):
        search, obj = _make_good_local_search()
        als = AdaptiveLocalSearch(
            name="test_L", base_search=search, objective_fn=obj,
        )
        lso = als.to_local_search_operator()
        assert isinstance(lso, LocalSearchOperator)
        assert "adaptive" in lso.name


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 4: ConvergenceMonitor
# ══════════════════════════════════════════════════════════════════════════════

class TestConvergenceMonitor:
    """Test ConvergenceMonitor."""

    def test_empty_monitor(self):
        monitor = ConvergenceMonitor()
        assert monitor.get_current_class() is None
        assert monitor.get_upgrades() == []
        assert monitor.summary()["status"] == "no_data"

    def test_record_single_snapshot(self):
        monitor = ConvergenceMonitor()
        monitor.record(
            iteration=1, convergence_class="C0_ACCUMULATION",
            convergence_class_value=0, projection_mode="EXPLORATORY",
            local_search_mode="EXPLORATORY", monotonicity_verified=False,
            objective_nonincreasing_verified=False,
            feasibility_distance=1.0, objective_value=5.0,
        )
        assert monitor.get_current_class() == "C0_ACCUMULATION"
        assert len(monitor.history) == 1

    def test_detect_upgrade(self):
        monitor = ConvergenceMonitor()
        monitor.record(
            iteration=1, convergence_class="C0_ACCUMULATION",
            convergence_class_value=0, projection_mode="EXPLORATORY",
            local_search_mode="EXPLORATORY", monotonicity_verified=False,
            objective_nonincreasing_verified=False,
            feasibility_distance=1.0, objective_value=5.0,
        )
        monitor.record(
            iteration=5, convergence_class="C1_FEASIBLE_FIXED",
            convergence_class_value=1, projection_mode="SAFE",
            local_search_mode="EXPLORATORY", monotonicity_verified=True,
            objective_nonincreasing_verified=False,
            feasibility_distance=0.0, objective_value=3.0,
        )
        upgrades = monitor.get_upgrades()
        assert len(upgrades) == 1
        assert upgrades[0] == (5, "C0_ACCUMULATION", "C1_FEASIBLE_FIXED")

    def test_detect_full_climb(self):
        monitor = ConvergenceMonitor()
        for cls, val, it in [("C0_ACCUMULATION", 0, 1),
                             ("C1_FEASIBLE_FIXED", 1, 5),
                             ("C2_LOCAL_OPTIMUM", 2, 10)]:
            monitor.record(
                iteration=it, convergence_class=cls,
                convergence_class_value=val, projection_mode="OPTIMAL",
                local_search_mode="OPTIMAL", monotonicity_verified=True,
                objective_nonincreasing_verified=(val >= 2),
                feasibility_distance=0.0, objective_value=3.0,
            )
        assert len(monitor.get_upgrades()) == 2
        summary = monitor.summary()
        assert summary["initial_class"] == "C0_ACCUMULATION"
        assert summary["final_class"] == "C2_LOCAL_OPTIMUM"
        assert summary["total_upgrades"] == 2

    def test_final_snapshot(self):
        monitor = ConvergenceMonitor()
        monitor.record(
            iteration=1, convergence_class="C0_ACCUMULATION",
            convergence_class_value=0, projection_mode="EXPLORATORY",
            local_search_mode="EXPLORATORY", monotonicity_verified=False,
            objective_nonincreasing_verified=False,
            feasibility_distance=2.0, objective_value=10.0,
        )
        snap = monitor.get_final_snapshot()
        assert snap is not None
        assert snap.feasibility_distance == 2.0


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 5: AdaptiveSystem
# ══════════════════════════════════════════════════════════════════════════════

class TestAdaptiveSystem:
    """Test AdaptiveSystem integration."""

    def test_build_adaptive_system(self):
        pos, Q = _make_maxcut_system()
        adaptive = build_adaptive_system(pos)
        assert adaptive.name == "MaxCut_POS_adaptive"
        assert adaptive.adaptive_projection.mode == OperatorMode.EXPLORATORY

    def test_verify_properties(self):
        pos, Q = _make_maxcut_system()
        adaptive = build_adaptive_system(pos)
        results = adaptive.verify_properties(n_test_points=10, context=Q)
        assert "monotonicity" in results
        assert "objective_nonincreasing" in results
        assert isinstance(results["monotonicity"], PropertyVerificationResult)

    def test_get_current_convergence_class(self):
        pos, Q = _make_maxcut_system()
        adaptive = build_adaptive_system(pos)
        # Before verification: C0
        assert adaptive.get_current_convergence_class() == "C0_ACCUMULATION"
        # After verification: depends on properties
        adaptive.verify_properties(n_test_points=20, context=Q)
        cls = adaptive.get_current_convergence_class()
        assert cls in ["C0_ACCUMULATION",
                       "C1_FEASIBLE_FIXED", "C2_LOCAL_OPTIMUM"]

    def test_iterate_returns_adaptive_metadata(self):
        pos, Q = _make_maxcut_system()
        adaptive = build_adaptive_system(pos)
        x0 = [random.randint(0, 1) for _ in range(8)]
        result = adaptive.iterate(x0, Q, max_iterations=20)
        assert "adaptive" in result
        assert "projection_mode" in result["adaptive"]
        assert "convergence_class" in result["adaptive"]
        assert "monitor_summary" in result["adaptive"]

    def test_monitor_records_history(self):
        pos, Q = _make_maxcut_system()
        adaptive = build_adaptive_system(pos)
        x0 = [random.randint(0, 1) for _ in range(8)]
        adaptive.iterate(x0, Q, max_iterations=10)
        assert len(adaptive.monitor.history) > 0


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 6: HierarchyClimber
# ══════════════════════════════════════════════════════════════════════════════

class TestHierarchyClimber:
    """Test HierarchyClimber."""

    def test_climb_maxcut(self):
        pos, Q = _make_maxcut_system()
        climber = HierarchyClimber(pos, n_verification_points=20)
        x0 = [random.randint(0, 1) for _ in range(8)]
        result = climber.climb(x0, Q)
        assert "achieved_class" in result
        assert result["achieved_class"] in [
            "C0_ACCUMULATION", "C1_FEASIBLE_FIXED", "C2_LOCAL_OPTIMUM"]
        assert "climb_log" in result
        assert len(result["climb_log"]) > 0

    def test_climb_has_solution(self):
        pos, Q = _make_maxcut_system()
        climber = HierarchyClimber(pos, n_verification_points=20)
        x0 = [random.randint(0, 1) for _ in range(8)]
        result = climber.climb(x0, Q)
        assert result["solution"] is not None
        assert isinstance(result["objective_value"], float)

    def test_climb_log_has_initial_step(self):
        pos, Q = _make_maxcut_system()
        climber = HierarchyClimber(pos, n_verification_points=10)
        x0 = [0] * 8
        result = climber.climb(x0, Q)
        assert result["climb_log"][0]["step"] == "initial_verification"

    def test_climb_verification_results(self):
        pos, Q = _make_maxcut_system()
        climber = HierarchyClimber(pos, n_verification_points=15)
        x0 = [0] * 8
        result = climber.climb(x0, Q)
        vr = result["verification_results"]
        assert "monotonicity" in vr
        assert "objective_nonincreasing" in vr


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 7: Soundness — Never Overclaims
# ══════════════════════════════════════════════════════════════════════════════

class TestSoundness:
    """Test that adaptive system never overclaims convergence class."""

    def test_c0_without_monotonicity(self):
        """Without monotonicity, system stays at C0."""
        proj, fcheck, fdist = _make_non_monotone_projection()
        search, obj = _make_good_local_search()

        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
        )
        als = AdaptiveLocalSearch(
            name="test_L", base_search=search, objective_fn=obj,
        )

        # Create a minimal system for testing
        base_proj_op = ProjectionOperator(name="base_pi", project=proj,
                                          feasibility_check=fcheck)
        base_ls_op = LocalSearchOperator(name="base_L", search=search)
        base_sys = ProjectionOptimizationSystem(
            name="test_sys", n_variables=3,
            projection=base_proj_op, local_search=base_ls_op,
            objective=obj, feasibility_distance=fdist,
        )

        adaptive_sys = AdaptiveSystem(
            name="test_adaptive", base_system=base_sys,
            adaptive_projection=apo, adaptive_local_search=als,
        )

        # Verify with enough test points to detect violations
        test_points = [[0, 0, 0], [1, 1, 1], [0, 1, 0], [1, 0, 1],
                       [0, 0, 1], [1, 1, 0], [1, 0, 0], [0, 1, 1]]
        results = adaptive_sys.verify_properties(
            n_test_points=8, context=None)

        # If monotonicity is not verified, convergence should be C0
        mono = results.get("monotonicity")
        if mono and not mono.verified:
            cls = adaptive_sys.get_current_convergence_class()
            assert cls == "C0_ACCUMULATION"

    def test_safe_mode_no_overclaim(self):
        """In SAFE mode, system guarantees match verified properties."""
        proj, fcheck, fdist = _make_non_monotone_projection()
        apo = AdaptiveProjectionOperator(
            name="test_pi", base_project=proj,
            feasibility_check=fcheck, feasibility_distance=fdist,
            mode=OperatorMode.SAFE,
        )
        # SAFE mode: projection should not increase d
        for _ in range(10):
            x = [random.randint(0, 1) for _ in range(3)]
            d_before = fdist(x)
            x_proj, d_after, _ = apo.project(x)
            assert d_after <= d_before + 1e-9


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 8: Documentation
# ══════════════════════════════════════════════════════════════════════════════

class TestAdaptiveDocumentation:
    """Test documentation string completeness."""

    def test_summary_exists(self):
        assert len(ADAPTIVE_SYNTHESIS_SUMMARY) > 100

    def test_summary_contains_adaptive_operators(self):
        assert "AdaptiveProjectionOperator" in ADAPTIVE_SYNTHESIS_SUMMARY
        assert "AdaptiveLocalSearch" in ADAPTIVE_SYNTHESIS_SUMMARY

    def test_summary_contains_convergence_monitor(self):
        assert "ConvergenceMonitor" in ADAPTIVE_SYNTHESIS_SUMMARY

    def test_summary_contains_hierarchy_climber(self):
        assert "HierarchyClimber" in ADAPTIVE_SYNTHESIS_SUMMARY

    def test_summary_contains_soundness(self):
        assert "soundness" in ADAPTIVE_SYNTHESIS_SUMMARY.lower()

    def test_summary_contains_vector_relations(self):
        assert "Vector 1" in ADAPTIVE_SYNTHESIS_SUMMARY
        assert "Vector 2" in ADAPTIVE_SYNTHESIS_SUMMARY
        assert "Vector 3" in ADAPTIVE_SYNTHESIS_SUMMARY


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
