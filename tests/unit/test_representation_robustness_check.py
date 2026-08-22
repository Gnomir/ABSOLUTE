# -*- coding: utf-8 -*-
"""
Tests for core/representation_robustness_check.py -- Etap 6.8 (docs/
roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), Representation-
Invariance Robustness Check. Real models, real RDKit SMILES enumeration
-- not mocked (matches the session's established discipline of testing
against the actual core/ml_models/*.joblib artifacts).
"""
import pytest

from core.prediction_uncertainty import UnknownModel
from core.representation_robustness_check import check_representation_robustness


class TestUnknownModel:
    def test_unknown_model_raises(self):
        with pytest.raises(UnknownModel):
            check_representation_robustness("not_a_real_model", "CCO")


class TestInvalidSmiles:
    def test_invalid_smiles_returns_honest_error(self):
        result = check_representation_robustness("bbb", "not_a_real_smiles_string")
        assert result.smiles_valid is False
        assert result.error is not None
        assert result.point_estimates == []


class TestRealModelInvariance:
    """Real bbb_classifier.joblib, real RDKit enumeration -- confirmed
    live before this module was written: nicotine gave spread=0.0 across
    11 SMILES variants for all 4 models (fingerprint/descriptor
    featurization is graph-based, not string-based)."""

    def test_nicotine_bbb_prediction_invariant_across_variants(self):
        result = check_representation_robustness(
            "bbb", "CN1CCC[C@H]1c1cccnc1", n_variants=10)
        assert result.smiles_valid is True
        assert result.model_available is True
        assert result.n_variants_generated >= 2
        assert result.spread == 0.0
        assert result.all_predictions_identical is True

    def test_all_four_models_return_valid_structure(self):
        for model_name in ("bbb", "pgp", "herg", "dili"):
            result = check_representation_robustness(
                model_name, "CC(=O)Oc1ccccc1C(=O)O", n_variants=5)
            assert result.smiles_valid is True
            assert result.spread is not None
            assert result.spread >= 0.0
            assert len(result.point_estimates) == result.n_variants_generated


class TestVariantGeneration:
    def test_n_variants_capped_at_max(self):
        result = check_representation_robustness(
            "bbb", "CC(=O)Oc1ccccc1C(=O)O", n_variants=9999)
        assert result.n_variants_requested == 50

    def test_n_variants_floored_at_1(self):
        result = check_representation_robustness(
            "bbb", "CC(=O)Oc1ccccc1C(=O)O", n_variants=0)
        assert result.n_variants_requested == 1

    def test_all_variants_are_distinct_strings(self):
        result = check_representation_robustness(
            "bbb", "CC(=O)Oc1ccccc1C(=O)O", n_variants=10)
        assert len(result.variant_smiles) == len(set(result.variant_smiles))
