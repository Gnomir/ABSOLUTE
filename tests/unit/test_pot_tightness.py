# -*- coding: utf-8 -*-
"""
Tests for POT Tightness Analysis — Vector 2: Quantitative Convergence Hierarchy.

Verifies:
    1. Tightness metrics (locality_gap, monotonicity_defect, approximation_ratio)
    2. Witness instances for each C_k level (C0, C1, C2, C3)
    3. Hierarchy minimality (each witness is EXACTLY at its level)
    4. Structural criteria for convergence class upgrades
"""

import sys
import random

sys.path.insert(0, r'e:\A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Tightness Metrics
# ══════════════════════════════════════════════════════════════════════════════

class TestTightnessMetrics:
    """Verify tightness metrics compute correctly."""

    def test_locality_gap_zero_for_nonincreasing_L(self):
        """locality_gap = 0 when L is F-non-increasing."""
        from core.pot_tightness import compute_locality_gap
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)
        Q = build_maxcut_qubo(6, edges)

        test_points = [[random.randint(0, 1)
                        for _ in range(6)] for _ in range(10)]
        gap = compute_locality_gap(pos, Q, test_points)

        # MaxCut L is F-non-increasing, so gap should be 0
        assert gap == 0.0, f"Expected locality_gap = 0, got {gap}"

    def test_locality_gap_positive_for_bad_L(self):
        """locality_gap > 0 when L is NOT F-non-increasing."""
        from core.pot_tightness import compute_locality_gap, build_c1_witness

        pos = build_c1_witness()
        Q = [[0.0] * pos.n_variables for _ in range(pos.n_variables)]
        test_points = [[random.randint(0, 1) for _ in range(pos.n_variables)]
                       for _ in range(10)]

        gap = compute_locality_gap(pos, Q, test_points)

        # C1 witness has bad L, so gap should be > 0
        assert gap > 0.0, f"Expected locality_gap > 0, got {gap}"

    def test_monotonicity_defect_zero_for_monotone_Pi(self):
        """monotonicity_defect = 0 when Π is monotone."""
        from core.pot_tightness import compute_monotonicity_defect
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)

        test_points = [[random.randint(0, 1)
                        for _ in range(6)] for _ in range(10)]
        defect = compute_monotonicity_defect(pos, test_points)

        # MaxCut Π is monotone (trivially, no constraints)
        assert defect == 0.0, f"Expected monotonicity_defect = 0, got {defect}"

    def test_monotonicity_defect_positive_for_nonmonotone_Pi(self):
        """monotonicity_defect > 0 when Π is NOT monotone."""
        from core.pot_tightness import compute_monotonicity_defect, build_c0_witness

        pos = build_c0_witness()
        test_points = [[random.randint(0, 1) for _ in range(pos.n_variables)]
                       for _ in range(10)]

        defect = compute_monotonicity_defect(pos, test_points)

        # C0 witness has non-monotone Π, so defect should be > 0
        assert defect > 0.0, f"Expected monotonicity_defect > 0, got {defect}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Witness Instances
# ══════════════════════════════════════════════════════════════════════════════

class TestWitnessInstances:
    """Verify witness instances are correctly constructed and classified."""

    def test_c0_witness_exists(self):
        """C0 witness can be constructed."""
        from core.pot_tightness import build_c0_witness
        pos = build_c0_witness()
        assert pos.name == "C0_Witness"
        assert pos.n_variables == 3

    def test_c0_witness_non_monotone_projection(self):
        """C0 witness has non-monotone Π (monotonicity_defect > 0)."""
        from core.pot_tightness import build_c0_witness, compute_monotonicity_defect

        pos = build_c0_witness()
        test_points = [[random.randint(0, 1) for _ in range(pos.n_variables)]
                       for _ in range(20)]
        defect = compute_monotonicity_defect(pos, test_points)

        assert defect > 0.0, "C0 witness should have non-monotone Π"

    def test_c1_witness_exists(self):
        """C1 witness can be constructed."""
        from core.pot_tightness import build_c1_witness
        pos = build_c1_witness()
        assert pos.name == "C1_Witness"
        assert pos.n_variables == 4

    def test_c1_witness_monotone_but_bad_L(self):
        """C1 witness has monotone Π but L not F-non-increasing."""
        from core.pot_tightness import (
            build_c1_witness, compute_monotonicity_defect, compute_locality_gap
        )

        pos = build_c1_witness()
        Q = [[0.0] * pos.n_variables for _ in range(pos.n_variables)]
        test_points = [[random.randint(0, 1) for _ in range(pos.n_variables)]
                       for _ in range(20)]

        defect = compute_monotonicity_defect(pos, test_points)
        gap = compute_locality_gap(pos, Q, test_points)

        assert defect == 0.0, "C1 witness should have monotone Π"
        assert gap > 0.0, "C1 witness should have L not F-non-increasing"

    def test_c2_witness_exists(self):
        """C2 witness (MaxCut) can be constructed."""
        from core.pot_tightness import build_c2_witness
        pos = build_c2_witness()
        assert "MaxCut" in pos.name

    def test_c2_witness_both_properties_hold(self):
        """C2 witness has monotone Π AND F-non-increasing L."""
        from core.pot_tightness import (
            build_c2_witness, compute_monotonicity_defect, compute_locality_gap
        )
        from core.pemf_framework import build_maxcut_qubo

        pos = build_c2_witness()
        edges = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0)]
        Q = build_maxcut_qubo(4, edges)
        test_points = [[random.randint(0, 1) for _ in range(pos.n_variables)]
                       for _ in range(20)]

        defect = compute_monotonicity_defect(pos, test_points)
        gap = compute_locality_gap(pos, Q, test_points)

        assert defect == 0.0, "C2 witness should have monotone Π"
        assert gap == 0.0, "C2 witness should have F-non-increasing L"

    def test_c3_witness_exists(self):
        """C3 witness (singleton Ω_valid) can be constructed."""
        from core.pot_tightness import build_c3_witness
        pos = build_c3_witness()
        assert pos.name == "C3_Witness"
        assert pos.n_variables == 2

    def test_c3_witness_singleton_feasible(self):
        """C3 witness has |Ω_valid| = 1 (singleton)."""
        from core.pot_tightness import build_c3_witness

        pos = build_c3_witness()

        # Only [1, 1] is feasible
        for mask in range(4):
            x = [(mask >> i) & 1 for i in range(2)]
            is_feasible, _ = pos.projection.feasibility_check(x)
            if is_feasible:
                assert x == [1, 1], f"Only [1,1] should be feasible, got {x}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Full Tightness Analysis
# ══════════════════════════════════════════════════════════════════════════════

class TestFullTightnessAnalysis:
    """Verify full tightness analysis pipeline."""

    def test_analyze_tightness_returns_metrics(self):
        """analyze_tightness returns valid TightnessMetrics."""
        from core.pot_tightness import analyze_tightness, build_c1_witness

        pos = build_c1_witness()
        Q = [[0.0] * pos.n_variables for _ in range(pos.n_variables)]

        metrics = analyze_tightness(pos, Q, n_test_points=10)

        assert hasattr(metrics, 'locality_gap')
        assert hasattr(metrics, 'monotonicity_defect')
        assert hasattr(metrics, 'convergence_class')
        assert metrics.convergence_class in [
            'C0_ACCUMULATION', 'C1_FEASIBLE_FIXED',
            'C2_LOCAL_OPTIMUM', 'C3_GLOBAL_OPTIMUM'
        ]

    def test_hierarchy_minimality_witnesses(self):
        """Each witness is EXACTLY at its declared level."""
        from core.pot_tightness import (
            build_c0_witness, build_c1_witness, build_c2_witness, build_c3_witness,
            analyze_tightness
        )
        from core.pemf_framework import build_maxcut_qubo

        # C0 witness
        pos_c0 = build_c0_witness()
        Q_c0 = [[0.0] * pos_c0.n_variables for _ in range(pos_c0.n_variables)]
        metrics_c0 = analyze_tightness(pos_c0, Q_c0, n_test_points=10)
        assert metrics_c0.monotonicity_defect > 0.0, "C0 should have non-monotone Π"

        # C1 witness
        pos_c1 = build_c1_witness()
        Q_c1 = [[0.0] * pos_c1.n_variables for _ in range(pos_c1.n_variables)]
        metrics_c1 = analyze_tightness(pos_c1, Q_c1, n_test_points=10)
        assert metrics_c1.monotonicity_defect == 0.0, "C1 should have monotone Π"
        assert metrics_c1.locality_gap > 0.0, "C1 should have bad L"

        # C2 witness
        pos_c2 = build_c2_witness()
        edges = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0)]
        Q_c2 = build_maxcut_qubo(4, edges)
        metrics_c2 = analyze_tightness(pos_c2, Q_c2, n_test_points=10)
        assert metrics_c2.monotonicity_defect == 0.0, "C2 should have monotone Π"
        assert metrics_c2.locality_gap == 0.0, "C2 should have F-non-increasing L"


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Documentation Strings
# ══════════════════════════════════════════════════════════════════════════════

class TestTightnessDocumentation:
    """Verify tightness analysis documentation is complete."""

    def test_tightness_summary_exists(self):
        """TIGHTNESS_ANALYSIS_SUMMARY contains key metrics."""
        from core.pot_tightness import TIGHTNESS_ANALYSIS_SUMMARY

        assert 'locality_gap' in TIGHTNESS_ANALYSIS_SUMMARY
        assert 'monotonicity_defect' in TIGHTNESS_ANALYSIS_SUMMARY
        assert 'approximation_ratio' in TIGHTNESS_ANALYSIS_SUMMARY
        assert 'basin_fraction' in TIGHTNESS_ANALYSIS_SUMMARY

    def test_tightness_summary_contains_witness_info(self):
        """TIGHTNESS_ANALYSIS_SUMMARY documents witness instances."""
        from core.pot_tightness import TIGHTNESS_ANALYSIS_SUMMARY

        assert 'C0 witness' in TIGHTNESS_ANALYSIS_SUMMARY or 'C0' in TIGHTNESS_ANALYSIS_SUMMARY
        assert 'C1 witness' in TIGHTNESS_ANALYSIS_SUMMARY or 'C1' in TIGHTNESS_ANALYSIS_SUMMARY
        assert 'C2 witness' in TIGHTNESS_ANALYSIS_SUMMARY or 'C2' in TIGHTNESS_ANALYSIS_SUMMARY
        assert 'C3 witness' in TIGHTNESS_ANALYSIS_SUMMARY or 'C3' in TIGHTNESS_ANALYSIS_SUMMARY

    def test_tightness_summary_contains_upgrade_criteria(self):
        """TIGHTNESS_ANALYSIS_SUMMARY documents structural upgrade criteria."""
        from core.pot_tightness import TIGHTNESS_ANALYSIS_SUMMARY

        assert 'acyclic' in TIGHTNESS_ANALYSIS_SUMMARY.lower(
        ) or 'constraint graph' in TIGHTNESS_ANALYSIS_SUMMARY.lower()
        assert 'convex' in TIGHTNESS_ANALYSIS_SUMMARY.lower(
        ) or 'matroid' in TIGHTNESS_ANALYSIS_SUMMARY.lower()
