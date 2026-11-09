# -*- coding: utf-8 -*-
"""
Tests for core/prediction_uncertainty.py -- Etap 6.5 (docs/roadmaps/
ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), Uncertainty Quantification.

Does NOT re-test the underlying ensemble-disagreement std-dev logic --
that already exists and is already tested via core/cns_penetration_
predictor.py and core/dili_herg_predictor.py's own predict() functions
(this module reuses their private helpers directly). These tests cover
the new pieces: tree_vote_agreement_pct(), confidence_band(), and the
quantify() wiring across all 4 real models.
"""
import os

import numpy as np
import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from core.prediction_uncertainty import (
    SUPPORTED_MODELS,
    UnknownModel,
    confidence_band,
    quantify,
    tree_vote_agreement_pct,
)


class TestConfidenceBand:
    def test_high_confidence_at_and_above_threshold(self):
        assert confidence_band(95.0) == "high"
        assert confidence_band(100.0) == "high"

    def test_medium_confidence_in_range(self):
        assert confidence_band(85.0) == "medium"
        assert confidence_band(94.9) == "medium"

    def test_low_confidence_below_medium_threshold(self):
        assert confidence_band(84.9) == "low"
        assert confidence_band(51.0) == "low"


class FakeTree:
    def __init__(self, prediction):
        self._prediction = prediction

    def predict(self, features):
        return np.array([self._prediction])


class FakeModel:
    def __init__(self, tree_predictions):
        self.estimators_ = [FakeTree(p) for p in tree_predictions]


class TestTreeVoteAgreementPct:
    def test_unanimous_trees_100_pct(self):
        model = FakeModel([1] * 10)
        pct = tree_vote_agreement_pct(model, np.zeros((1, 5)))
        assert pct == 100.0

    def test_split_trees_matches_majority_fraction(self):
        model = FakeModel([1] * 7 + [0] * 3)
        pct = tree_vote_agreement_pct(model, np.zeros((1, 5)))
        assert pct == 70.0

    def test_even_split_50_pct(self):
        model = FakeModel([1] * 5 + [0] * 5)
        pct = tree_vote_agreement_pct(model, np.zeros((1, 5)))
        assert pct == 50.0


class TestQuantify:
    """Real models, real SMILES -- live-verified against the actual
    core/ml_models/*.joblib artifacts, not mocked."""

    def test_unknown_model_raises(self):
        with pytest.raises(UnknownModel):
            quantify("not_a_real_model", "CCO")

    def test_invalid_smiles_returns_honest_error(self):
        result = quantify("bbb", "not_a_real_smiles_string")
        assert result["model_available"] is True
        assert result["point_estimate"] is None
        assert "error" in result

    def test_all_four_supported_models_return_valid_structure(self):
        """K-399 (23.09.2026, audit/findings/K.md): n_trees is no longer a
        blanket 300 for all four models -- bbb/pgp are still a bare
        300-tree RandomForestClassifier, but herg/dili became a
        CalibratedClassifierCV of 5(->3, K-382) RandomForest folds after
        K-382 (22.09.2026), so their real total tree count is
        n_folds * trees_per_fold (900 at cv=3). This test used to assert
        a flat 300 for every model -- caught live: it silently encoded
        the pre-K-382 ensemble shape and would have kept "passing" a
        model.estimators_ AttributeError had test_compliance.py's own
        end-to-end endpoint test not caught the real crash first."""
        smiles = "CN1CCC[C@H]1c1cccnc1"  # real, valid compound (nicotine)
        for model_name in SUPPORTED_MODELS:
            result = quantify(model_name, smiles)
            assert result["model_available"] is True
            assert 0.0 <= result["point_estimate"] <= 1.0
            assert 0.0 <= result["prediction_std"] <= 0.5
            assert 0.0 <= result["tree_vote_agreement_pct"] <= 100.0
            assert result["confidence_band"] in ("high", "medium", "low")
            if model_name in ("bbb", "pgp"):
                assert result["n_trees"] == 300
            else:  # herg, dili -- CalibratedClassifierCV, real pooled tree count
                assert result["n_trees"] > 300
                assert result["n_trees"] % 300 == 0  # n_folds whole 300-tree RF clones

    def test_confidence_band_consistent_with_agreement_pct(self):
        """The band returned by quantify() must match confidence_band()
        applied to that same result's own agreement_pct -- no drift
        between the two computations."""
        smiles = "CC(=O)Oc1ccccc1C(=O)O"  # aspirin
        result = quantify("bbb", smiles)
        assert result["confidence_band"] == confidence_band(result["tree_vote_agreement_pct"])
