# -*- coding: utf-8 -*-
"""
Tests for core/approved_drug_novelty.py (K-296, 16.09.2026).

Skips entirely if core/ml_models/approved_drug_reference.joblib isn't
present (run scripts/build_approved_drug_reference.py first) -- same
convention as tests/unit/test_target_reference_screening.py.
"""
import pytest

rdkit = pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")

from core.approved_drug_novelty import novelty_scores_batch

# Real Aspirin -- itself a real approved drug, expected to be present (or
# extremely close to something present) in the 2111-compound reference set.
ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
# Real Erlotinib -- also a real, well-known approved drug (K-282/283).
ERLOTINIB = "COCCOc1cc2ncnc(Nc3cccc(C#C)c3)c2cc1OCCOC"


pytestmark = pytest.mark.skipif(
    novelty_scores_batch(["C"])[0] is None,
    reason="requires core/ml_models/approved_drug_reference.joblib "
           "(run scripts/build_approved_drug_reference.py)",
)


class TestNoveltyScoresBatch:
    def test_known_approved_drug_scores_low_novelty(self):
        """Aspirin is itself in the reference set (or a very close match) --
        its novelty score should be low (it is NOT structurally new)."""
        scores = novelty_scores_batch([ASPIRIN])
        assert scores[0] is not None
        assert scores[0] < 0.1

    def test_erlotinib_scores_low_novelty(self):
        scores = novelty_scores_batch([ERLOTINIB])
        assert scores[0] is not None
        assert scores[0] < 0.1

    def test_invalid_smiles_returns_none(self):
        scores = novelty_scores_batch(["NOT_A_REAL_SMILES_!!!"])
        assert scores == [None]

    def test_empty_list_returns_empty(self):
        assert novelty_scores_batch([]) == []

    def test_batch_preserves_order_and_length(self):
        scores = novelty_scores_batch([ASPIRIN, "invalid!!!", ERLOTINIB])
        assert len(scores) == 3
        assert scores[0] is not None
        assert scores[1] is None
        assert scores[2] is not None

    def test_scores_are_in_valid_range(self):
        scores = novelty_scores_batch([ASPIRIN, ERLOTINIB])
        for s in scores:
            assert s is not None
            assert 0.0 <= s <= 1.0

    def test_none_or_empty_smiles_entry_returns_none(self):
        scores = novelty_scores_batch([ASPIRIN, "", None])
        assert scores[0] is not None
        assert scores[1] is None
        assert scores[2] is None
