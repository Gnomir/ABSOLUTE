# -*- coding: utf-8 -*-
"""Tests for core/topological_sector_pruning.py — the geometric pre-filter
extracted from Paper #21 (Molecular Simulation Sentinel)'s validated
Fibonacci hypersphere / cosine-similarity invariants (P3/P4/P7), applied to
real compound descriptor dicts for the first time (2026-08-19)."""
import math

import pytest

from core.topological_sector_pruning import (
    DEFAULT_TARGET_PROFILE,
    cosine_similarity,
    sector_prune,
    sector_similarity_score,
)


class TestCosineSimilarity:
    def test_self_similarity_is_one(self):
        v = [0.3, -0.5, 0.8, 0.1]
        assert cosine_similarity(v, v) == pytest.approx(1.0)

    def test_symmetric(self):
        a, b = [0.2, 0.9, -0.3], [-0.1, 0.4, 0.7]
        assert cosine_similarity(a, b) == pytest.approx(cosine_similarity(b, a))

    def test_bounded(self):
        a, b = [5.0, -3.0, 2.0], [-1.0, 4.0, 0.5]
        s = cosine_similarity(a, b)
        assert -1.0 <= s <= 1.0

    def test_zero_vector_returns_zero_not_nan(self):
        assert cosine_similarity([0.0, 0.0], [1.0, 1.0]) == 0.0
        assert cosine_similarity([1.0, 1.0], [0.0, 0.0]) == 0.0

    def test_opposite_vectors_near_negative_one(self):
        a = [1.0, 0.5, -0.3]
        b = [-1.0, -0.5, 0.3]
        assert cosine_similarity(a, b) == pytest.approx(-1.0)


class TestSectorSimilarityScore:
    def test_target_matches_itself_perfectly(self):
        score = sector_similarity_score(DEFAULT_TARGET_PROFILE, DEFAULT_TARGET_PROFILE)
        assert score == pytest.approx(1.0, abs=1e-9)

    def test_score_bounded_zero_to_one(self):
        cpd = {"mw": 650.0, "logp": -2.5, "hbd": 7, "hba": 11, "tpsa": 170.0, "rot_bonds": 14}
        score = sector_similarity_score(cpd)
        assert 0.0 <= score <= 1.0

    def test_missing_descriptor_does_not_raise(self):
        cpd = {"mw": 350.0}  # logp/hbd/hba/tpsa/rot_bonds absent
        score = sector_similarity_score(cpd)
        assert 0.0 <= score <= 1.0
        assert not math.isnan(score)

    def test_closer_compound_scores_higher(self):
        near = {"mw": 360.0, "logp": 2.6, "hbd": 2, "hba": 5, "tpsa": 78.0, "rot_bonds": 5}
        far = {"mw": 700.0, "logp": -3.0, "hbd": 0, "hba": 0, "tpsa": 0.0, "rot_bonds": 0}
        assert sector_similarity_score(near) > sector_similarity_score(far)


class TestSectorPrune:
    def _compound(self, i: int, mw: float, logp: float) -> dict:
        return {
            "compound_id": f"CPD_{i:04d}", "mw": mw, "logp": logp,
            "hbd": 2, "hba": 5, "tpsa": 75.0, "rot_bonds": 5,
        }

    def test_empty_input(self):
        survivors, stats = sector_prune([])
        assert survivors == []
        assert stats["input_count"] == 0
        assert stats["output_count"] == 0

    def test_keeps_requested_percentage(self):
        compounds = [self._compound(i, 200 + i, 1.0 + i * 0.01) for i in range(200)]
        survivors, stats = sector_prune(compounds, keep_top_pct=20.0)
        assert len(survivors) == 40
        assert stats["output_count"] == 40
        assert stats["input_count"] == 200
        assert stats["pruned_pct"] == pytest.approx(80.0)

    def test_never_returns_empty_for_nonempty_input(self):
        compounds = [self._compound(i, 500, 5.0) for i in range(3)]
        survivors, stats = sector_prune(compounds, keep_top_pct=1.0)
        assert len(survivors) >= 1

    def test_survivors_are_closer_to_target_on_average(self):
        near = [self._compound(i, 350 + i, 2.5) for i in range(50)]
        far = [self._compound(100 + i, 690, -2.9) for i in range(50)]
        compounds = near + far
        survivors, stats = sector_prune(compounds, keep_top_pct=50.0)
        survivor_ids = {c["compound_id"] for c in survivors}
        near_ids = {c["compound_id"] for c in near}
        # Near-target compounds should dominate the surviving 50%.
        assert len(survivor_ids & near_ids) > len(survivors) / 2

    def test_stats_reference_paper_21(self):
        _survivors, stats = sector_prune([self._compound(0, 350, 2.5)])
        assert "Paper #21" in stats["paper_reference"]
        assert stats["method"] == "topological_sector_pruning"
