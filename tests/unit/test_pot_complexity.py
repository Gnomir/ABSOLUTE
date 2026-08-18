# -*- coding: utf-8 -*-
"""
Tests for POT Complexity Classification — Vector 3: Tractability Boundaries.

Verifies:
    1. Axiom complexity table is complete and correct
    2. Operator cost measurement works
    3. Classification cost measurement identifies bottleneck
    4. Tractability hierarchy classification works
    5. Complexity profile generation works
"""

import sys
import math

sys.path.insert(0, r'd:\A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Axiom Complexity Table
# ══════════════════════════════════════════════════════════════════════════════

class TestAxiomComplexityTable:
    """Verify axiom complexity specifications are complete."""

    def test_all_axioms_present(self):
        """All axioms A1-A6 have complexity specifications."""
        from core.pot_complexity import AXIOM_COMPLEXITY_TABLE

        required_axioms = ["A1", "A2a", "A2b", "A3", "A4", "A5", "A6"]
        for axiom in required_axioms:
            assert axiom in AXIOM_COMPLEXITY_TABLE, f"Missing complexity for {axiom}"

    def test_all_axioms_are_polynomial(self):
        """All axiom verifications are polynomial-time (sampling-based)."""
        from core.pot_complexity import AXIOM_COMPLEXITY_TABLE

        for axiom, spec in AXIOM_COMPLEXITY_TABLE.items():
            assert spec.is_polynomial, f"{axiom} should be polynomial-time verifiable"

    def test_complexity_classes_valid(self):
        """All complexity classes are valid VerificationComplexity enums."""
        from core.pot_complexity import AXIOM_COMPLEXITY_TABLE, VerificationComplexity

        for axiom, spec in AXIOM_COMPLEXITY_TABLE.items():
            assert isinstance(spec.complexity_class, VerificationComplexity), \
                f"{axiom} has invalid complexity class"

    def test_exhaustive_costs_exponential(self):
        """Exhaustive verification costs are O(2ⁿ) — intractable."""
        from core.pot_complexity import AXIOM_COMPLEXITY_TABLE

        for axiom, spec in AXIOM_COMPLEXITY_TABLE.items():
            if axiom != "A1":  # A1 is O(1) even exhaustive
                assert "2ⁿ" in spec.exhaustive_cost or "2^n" in spec.exhaustive_cost, \
                    f"{axiom} exhaustive cost should be exponential"


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Operator Cost Measurement
# ══════════════════════════════════════════════════════════════════════════════

class TestOperatorCostMeasurement:
    """Verify operator cost measurement works correctly."""

    def test_measure_operator_costs_returns_dict(self):
        """measure_operator_costs returns dict with C_Pi, C_L, C_F, C_d."""
        from core.pot_complexity import measure_operator_costs
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)
        Q = build_maxcut_qubo(6, edges)

        costs = measure_operator_costs(pos, Q, n_samples=5)

        assert "C_Pi" in costs
        assert "C_L" in costs
        assert "C_F" in costs
        assert "C_d" in costs
        assert all(v >= 0 for v in costs.values()
                   ), "Costs must be non-negative"

    def test_operator_costs_are_finite(self):
        """All operator costs are finite numbers."""
        from core.pot_complexity import measure_operator_costs
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)
        Q = build_maxcut_qubo(6, edges)

        costs = measure_operator_costs(pos, Q, n_samples=5)

        for key, value in costs.items():
            assert math.isfinite(value), f"{key} must be finite, got {value}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Classification Cost Measurement
# ══════════════════════════════════════════════════════════════════════════════

class TestClassificationCost:
    """Verify classification cost measurement identifies bottleneck."""

    def test_measure_classification_cost(self):
        """measure_classification_cost returns (time, bottleneck)."""
        from core.pot_complexity import measure_classification_cost
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)
        Q = build_maxcut_qubo(6, edges)

        total_time, bottleneck = measure_classification_cost(
            pos, Q, n_test_points=10)

        assert total_time >= 0, "Total time must be non-negative"
        assert bottleneck in ["A1", "A2a", "A2b", "A3", "A4", "A5", "A6"], \
            f"Invalid bottleneck: {bottleneck}"

    def test_bottleneck_is_valid_axiom(self):
        """Bottleneck is always one of the axiom verifications."""
        from core.pot_complexity import measure_classification_cost
        from core.pot_framework import build_graphcoloring_pos
        from core.pemf_framework import generate_random_graph

        edges = [(i, j) for i, j, _ in generate_random_graph(6, 0.4, 123)]
        pos = build_graphcoloring_pos(6, edges, 3)
        n_vars = 6 * 3
        Q = [[0.0] * n_vars for _ in range(n_vars)]
        for i, j in edges:
            for c in range(3):
                Q[i * 3 + c][j * 3 + c] += 10.0

        total_time, bottleneck = measure_classification_cost(
            pos, Q, n_test_points=10)

        assert bottleneck in ["A1", "A2a", "A2b", "A3", "A4", "A5", "A6"]


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Tractability Hierarchy
# ══════════════════════════════════════════════════════════════════════════════

class TestTractabilityHierarchy:
    """Verify tractability hierarchy classification."""

    def test_tractability_classes_defined(self):
        """Tractability classes A, B, C are defined."""
        from core.pot_complexity import TRACTABILITY_HIERARCHY

        assert "A" in TRACTABILITY_HIERARCHY
        assert "B" in TRACTABILITY_HIERARCHY
        assert "C" in TRACTABILITY_HIERARCHY

    def test_classify_tractability_returns_valid_class(self):
        """classify_tractability returns A, B, or C."""
        from core.pot_complexity import classify_tractability
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)
        Q = build_maxcut_qubo(6, edges)

        tract_class = classify_tractability(pos, Q)

        assert tract_class in ["A", "B", "C"]

    def test_maxcut_is_class_a_or_b(self):
        """MaxCut should be Class A (efficient) or B (moderate)."""
        from core.pot_complexity import classify_tractability
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(8, 0.3, 42)
        pos = build_maxcut_pos(8, edges)
        Q = build_maxcut_qubo(8, edges)

        tract_class = classify_tractability(pos, Q)

        # MaxCut has simple operators, should be A or B
        assert tract_class in [
            "A", "B"], f"MaxCut should be A or B, got {tract_class}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Complexity Profile
# ══════════════════════════════════════════════════════════════════════════════

class TestComplexityProfile:
    """Verify full complexity profile generation."""

    def test_build_complexity_profile(self):
        """build_complexity_profile returns valid ComplexityProfile."""
        from core.pot_complexity import build_complexity_profile
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)
        Q = build_maxcut_qubo(6, edges)

        profile = build_complexity_profile(
            pos, Q, n_test_points=10, n_samples=5)

        assert hasattr(profile, 'axiom_costs')
        assert hasattr(profile, 'operator_costs')
        assert hasattr(profile, 'total_classification_cost')
        assert hasattr(profile, 'tightness_metrics_cost')
        assert hasattr(profile, 'bottleneck')
        assert hasattr(profile, 'recommendation')

    def test_profile_has_recommendation(self):
        """Complexity profile includes practical recommendation."""
        from core.pot_complexity import build_complexity_profile
        from core.pot_framework import build_maxcut_pos
        from core.pemf_framework import generate_random_graph, build_maxcut_qubo

        edges = generate_random_graph(6, 0.3, 42)
        pos = build_maxcut_pos(6, edges)
        Q = build_maxcut_qubo(6, edges)

        profile = build_complexity_profile(
            pos, Q, n_test_points=10, n_samples=5)

        assert len(profile.recommendation) > 0, "Recommendation must not be empty"


# ══════════════════════════════════════════════════════════════════════════════
# TEST: Documentation Strings
# ══════════════════════════════════════════════════════════════════════════════

class TestComplexityDocumentation:
    """Verify complexity documentation is complete."""

    def test_complexity_summary_exists(self):
        """COMPLEXITY_CLASSIFICATION_SUMMARY contains key information."""
        from core.pot_complexity import COMPLEXITY_CLASSIFICATION_SUMMARY

        assert "AXIOM VERIFICATION COMPLEXITY" in COMPLEXITY_CLASSIFICATION_SUMMARY
        assert "TRACTABILITY HIERARCHY" in COMPLEXITY_CLASSIFICATION_SUMMARY
        assert "POLYNOMIAL" in COMPLEXITY_CLASSIFICATION_SUMMARY
        assert "BOTTLENECK" in COMPLEXITY_CLASSIFICATION_SUMMARY

    def test_complexity_summary_contains_all_axioms(self):
        """Summary table includes all axioms A1-A6."""
        from core.pot_complexity import COMPLEXITY_CLASSIFICATION_SUMMARY

        for axiom in ["A1", "A2", "A3", "A4", "A5", "A6"]:
            assert axiom in COMPLEXITY_CLASSIFICATION_SUMMARY, \
                f"Missing {axiom} in summary"

    def test_complexity_summary_contains_tractability_classes(self):
        """Summary includes tractability classes A, B, C."""
        from core.pot_complexity import COMPLEXITY_CLASSIFICATION_SUMMARY

        assert "Class A" in COMPLEXITY_CLASSIFICATION_SUMMARY
        assert "Class B" in COMPLEXITY_CLASSIFICATION_SUMMARY
        assert "Class C" in COMPLEXITY_CLASSIFICATION_SUMMARY
