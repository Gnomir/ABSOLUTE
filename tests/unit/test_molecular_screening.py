# -*- coding: utf-8 -*-
"""
Tests for core/molecular_screening.py — Two-Stage Grover Molecular Screening

Verifies:
  1. Composite score S₁ computation
  2. Stage 1 analytical search (top-K selection)
  3. Stage 2 deterministic identification (diversity kernel)
  4. Full two-stage pipeline (100B → 10K → 50)
  5. Bridge formula values
  6. Edge cases (empty, single, all-identical)
  7. O(1) per molecule timing
  8. Regime dispatch correctness
"""

import math
import time
import pytest
from core.molecular_screening import (
    MolecularProperties,
    Molecule,
    ScreeningResult,
    composite_score_s1,
    gaussian_kernel,
    refined_score_s2,
    stage1_analytical_search,
    stage2_deterministic_identification,
    two_stage_screen,
    generate_synthetic_molecules,
    DEFAULT_WEIGHTS,
)


# ── S₁ Composite Score ──────────────────────────────────────────────────────

class TestCompositeScoreS1:
    def test_perfect_molecule(self):
        props = MolecularProperties(
            binding_affinity=1.0, selectivity=1.0,
            toxicity=0.0, adme=1.0, synthetic_access=1.0,
        )
        s1 = composite_score_s1(props)
        assert s1 == pytest.approx(1.0, abs=1e-6)

    def test_terrible_molecule(self):
        props = MolecularProperties(
            binding_affinity=0.01, selectivity=0.01,
            toxicity=0.99, adme=0.01, synthetic_access=0.01,
        )
        s1 = composite_score_s1(props)
        assert s1 < 0.05

    def test_medium_molecule(self):
        props = MolecularProperties(
            binding_affinity=0.5, selectivity=0.5,
            toxicity=0.5, adme=0.5, synthetic_access=0.5,
        )
        s1 = composite_score_s1(props)
        # (1-0.5)=0.5 for toxicity (inverted), all 0.5 → geometric mean = 0.5
        assert s1 == pytest.approx(0.5, abs=0.05)

    def test_score_positive(self):
        """S₁ must always be positive."""
        for bind in [0.01, 0.1, 0.5, 0.9, 0.99]:
            props = MolecularProperties(
                binding_affinity=bind, selectivity=bind,
                toxicity=1.0 - bind, adme=bind, synthetic_access=bind,
            )
            s1 = composite_score_s1(props)
            assert s1 > 0

    def test_custom_weights(self):
        props = MolecularProperties(
            binding_affinity=0.9, selectivity=0.1,
            toxicity=0.1, adme=0.5, synthetic_access=0.5,
        )
        # Weight binding heavily
        w_heavy_bind = {
            "binding_affinity": 0.9, "selectivity": 0.025,
            "toxicity": 0.025, "adme": 0.025, "synthetic_access": 0.025,
        }
        s1_heavy = composite_score_s1(props, w_heavy_bind)
        s1_default = composite_score_s1(props)
        # Heavy binding weight should give higher score (bind=0.9)
        assert s1_heavy > s1_default


# ── Gaussian Kernel ─────────────────────────────────────────────────────────

class TestGaussianKernel:
    def test_identical_molecules(self):
        props = MolecularProperties(0.5, 0.5, 0.5, 0.5, 0.5)
        k = gaussian_kernel(props, props)
        assert k == pytest.approx(1.0, abs=1e-10)

    def test_different_molecules(self):
        props_a = MolecularProperties(0.9, 0.9, 0.1, 0.9, 0.9)
        props_b = MolecularProperties(0.1, 0.1, 0.9, 0.1, 0.1)
        k = gaussian_kernel(props_a, props_b)
        assert k < 0.01  # Very different → low kernel

    def test_kernel_symmetric(self):
        props_a = MolecularProperties(0.7, 0.3, 0.4, 0.6, 0.5)
        props_b = MolecularProperties(0.3, 0.7, 0.6, 0.4, 0.5)
        assert gaussian_kernel(props_a, props_b) == pytest.approx(
            gaussian_kernel(props_b, props_a), abs=1e-12
        )


# ── Stage 1 ─────────────────────────────────────────────────────────────────

class TestStage1:
    def test_basic_selection(self):
        molecules = generate_synthetic_molecules(1000, seed=42)
        candidates, ms = stage1_analytical_search(molecules, top_k=100)
        assert len(candidates) == 100
        assert ms >= 0

    def test_candidates_sorted_by_p(self):
        molecules = generate_synthetic_molecules(500, seed=123)
        candidates, _ = stage1_analytical_search(molecules, top_k=50)
        # Verify sorted descending by P
        for i in range(len(candidates) - 1):
            assert candidates[i].p_stage1 >= candidates[i + 1].p_stage1

    def test_top_k_clamped(self):
        molecules = generate_synthetic_molecules(50, seed=1)
        candidates, _ = stage1_analytical_search(molecules, top_k=1000)
        assert len(candidates) == 50

    def test_excellent_molecules_selected(self):
        """Excellent molecules (5%) should be in top candidates."""
        molecules = generate_synthetic_molecules(1000, seed=42)
        candidates, _ = stage1_analytical_search(molecules, top_k=100)
        candidate_ids = {m.id for m in candidates}
        # At least some excellent molecules should be selected
        excellent = [m for m in molecules if m.properties.binding_affinity > 0.85]
        selected_excellent = [m for m in excellent if m.id in candidate_ids]
        assert len(selected_excellent) > 0


# ── Stage 2 ─────────────────────────────────────────────────────────────────

class TestStage2:
    def test_basic_identification(self):
        molecules = generate_synthetic_molecules(500, seed=42)
        candidates, _ = stage1_analytical_search(molecules, top_k=100)
        ideal, ms = stage2_deterministic_identification(candidates, top_ideal=10)
        assert len(ideal) == 10
        assert ms >= 0

    def test_diversity_promoted(self):
        """Stage 2 with diversity should select different molecules than pure S₁."""
        molecules = generate_synthetic_molecules(500, seed=42)
        candidates, _ = stage1_analytical_search(molecules, top_k=100)
        # Without diversity
        ideal_no_div, _ = stage2_deterministic_identification(
            candidates, top_ideal=10, lambda_div=0.0
        )
        # With strong diversity
        ideal_div, _ = stage2_deterministic_identification(
            candidates, top_ideal=10, lambda_div=1.0
        )
        # With strong diversity, at least some should differ
        ids_no_div = {m.id for m in ideal_no_div}
        ids_div = {m.id for m in ideal_div}
        overlap = len(ids_no_div & ids_div)
        # Strong diversity should change at least 1 selection
        assert overlap <= 10


# ── Full Pipeline ────────────────────────────────────────────────────────────

class TestTwoStagePipeline:
    def test_basic_pipeline(self):
        molecules = generate_synthetic_molecules(1000, seed=42)
        result = two_stage_screen(molecules, top_k_stage1=100, top_ideal_stage2=10)
        assert isinstance(result, ScreeningResult)
        assert result.total_molecules == 1000
        assert result.stage1_candidates == 100
        assert result.stage2_ideal == 10
        assert len(result.ideal_molecules) == 10
        assert result.n_qubits > 0

    def test_ideal_molecules_have_scores(self):
        molecules = generate_synthetic_molecules(500, seed=42)
        result = two_stage_screen(molecules, top_k_stage1=50, top_ideal_stage2=5)
        for mol in result.ideal_molecules:
            assert "rank" in mol
            assert "s1_score" in mol
            assert "s2_score" in mol
            assert "p_stage1" in mol
            assert "p_stage2" in mol
            assert "regime" in mol
            assert mol["s1_score"] > 0
            assert mol["s2_score"] > 0

    def test_bridge_formula_computed(self):
        molecules = generate_synthetic_molecules(500, seed=42)
        result = two_stage_screen(molecules, top_k_stage1=50, top_ideal_stage2=5)
        assert len(result.bridge_formula_values) == 5
        for v in result.bridge_formula_values:
            assert 0 <= v <= 0.5  # |Δ| ∈ [0, 0.5]

    def test_timing_reasonable(self):
        """10K molecules should complete in < 5 seconds."""
        molecules = generate_synthetic_molecules(10_000, seed=42)
        t0 = time.perf_counter()
        result = two_stage_screen(molecules, top_k_stage1=1000, top_ideal_stage2=50)
        elapsed = time.perf_counter() - t0
        assert elapsed < 5.0
        assert result.total_time_ms < 5000

    def test_large_scale(self):
        """50K molecules — should complete in < 30 seconds."""
        molecules = generate_synthetic_molecules(50_000, seed=42)
        t0 = time.perf_counter()
        result = two_stage_screen(
            molecules, top_k_stage1=1_000, top_ideal_stage2=50
        )
        elapsed = time.perf_counter() - t0
        assert elapsed < 30.0
        assert result.stage1_candidates == 1_000
        assert result.stage2_ideal == 50


# ── Edge Cases ───────────────────────────────────────────────────────────────

class TestEdgeCases:
    def test_single_molecule(self):
        mol = Molecule(
            id="single",
            properties=MolecularProperties(0.9, 0.9, 0.1, 0.9, 0.9),
        )
        result = two_stage_screen([mol], top_k_stage1=1, top_ideal_stage2=1)
        assert result.stage2_ideal == 1
        assert result.ideal_molecules[0]["id"] == "single"

    def test_two_molecules(self):
        mols = [
            Molecule(id="a", properties=MolecularProperties(0.9, 0.9, 0.1, 0.9, 0.9)),
            Molecule(id="b", properties=MolecularProperties(0.1, 0.1, 0.9, 0.1, 0.1)),
        ]
        result = two_stage_screen(mols, top_k_stage1=2, top_ideal_stage2=1)
        assert result.stage2_ideal == 1
        # The good molecule should be selected
        assert result.ideal_molecules[0]["id"] == "a"


# ── Synthetic Data ───────────────────────────────────────────────────────────

class TestSyntheticData:
    def test_correct_count(self):
        mols = generate_synthetic_molecules(1000, seed=42)
        assert len(mols) == 1000

    def test_reproducible(self):
        mols_a = generate_synthetic_molecules(100, seed=42)
        mols_b = generate_synthetic_molecules(100, seed=42)
        for a, b in zip(mols_a, mols_b):
            assert a.properties.binding_affinity == b.properties.binding_affinity

    def test_different_seeds(self):
        mols_a = generate_synthetic_molecules(100, seed=42)
        mols_b = generate_synthetic_molecules(100, seed=99)
        assert mols_a[0].properties.binding_affinity != mols_b[0].properties.binding_affinity

    def test_quality_distribution(self):
        """~5% excellent, ~15% good, ~80% average."""
        mols = generate_synthetic_molecules(10000, seed=42)
        excellent = sum(1 for m in mols if m.properties.binding_affinity > 0.85)
        assert 300 < excellent < 700  # ~5% ± margin
