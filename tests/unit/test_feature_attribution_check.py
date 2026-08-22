# -*- coding: utf-8 -*-
"""
Tests for core/feature_attribution_check.py -- Etap 6.9 (docs/roadmaps/
ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), Global-Importance-Weighted
Atom Highlighting. Real models, real RDKit bit-info API -- not mocked.
"""
import pytest

from core.feature_attribution_check import check_feature_attribution
from core.prediction_uncertainty import UnknownModel


class TestUnknownModel:
    def test_unknown_model_raises(self):
        with pytest.raises(UnknownModel):
            check_feature_attribution("not_a_real_model", "CCO")


class TestInvalidSmiles:
    def test_invalid_smiles_returns_honest_error(self):
        result = check_feature_attribution("bbb", "not_a_real_smiles_string")
        assert result.smiles_valid is False
        assert result.error is not None
        assert result.highlights == []


class TestRealModelAttribution:
    """Real bbb_classifier.joblib etc, real RDKit bit-info map -- no mocks."""

    def test_nicotine_bbb_returns_ranked_highlights(self):
        result = check_feature_attribution("bbb", "CN1CCC[C@H]1c1cccnc1", top_k=10)
        assert result.smiles_valid is True
        assert result.model_available is True
        assert result.n_bits_on > 0
        assert len(result.highlights) <= 10
        assert len(result.highlights) > 0
        # ranked descending by global_importance
        importances = [h.global_importance for h in result.highlights]
        assert importances == sorted(importances, reverse=True)

    def test_highlight_atom_envs_are_real_atom_indices(self):
        result = check_feature_attribution("bbb", "CN1CCC[C@H]1c1cccnc1", top_k=5)
        mol_n_atoms = 12  # nicotine
        for h in result.highlights:
            assert len(h.atom_envs) >= 1
            for atom_idx, radius in h.atom_envs:
                assert 0 <= atom_idx < mol_n_atoms
                assert radius >= 0

    def test_bbb_and_dili_report_nonzero_descriptor_residual(self):
        """bbb/dili use Morgan+descriptors -- real measured split
        (79.8%/89.8% fingerprint), so residual must be > 0."""
        for model_name in ("bbb", "dili"):
            result = check_feature_attribution(model_name, "CC(=O)Oc1ccccc1C(=O)O")
            assert result.descriptor_importance_residual_pct > 0
            assert result.descriptor_names_not_atom_mappable == [
                "MolWt", "MolLogP", "NumHBD", "NumHBA", "TPSA",
                "NumRotatableBonds", "NumRings", "NumAromaticRings",
            ]

    def test_pgp_and_herg_have_zero_descriptor_residual(self):
        """pgp/herg use Morgan fingerprint alone -- 100% atom-mappable."""
        for model_name in ("pgp", "herg"):
            result = check_feature_attribution(model_name, "CC(=O)Oc1ccccc1C(=O)O")
            assert result.descriptor_importance_residual_pct == 0.0
            assert result.descriptor_names_not_atom_mappable == []

    def test_fingerprint_plus_descriptor_pct_sums_near_100(self):
        result = check_feature_attribution("bbb", "CC(=O)Oc1ccccc1C(=O)O")
        total = result.fingerprint_importance_total_pct + result.descriptor_importance_residual_pct
        assert 99.0 <= total <= 100.5


class TestTopKBounds:
    def test_top_k_capped_at_max(self):
        result = check_feature_attribution("bbb", "CC(=O)Oc1ccccc1C(=O)O", top_k=9999)
        assert result.top_k_requested == 50

    def test_top_k_floored_at_1(self):
        result = check_feature_attribution("bbb", "CC(=O)Oc1ccccc1C(=O)O", top_k=0)
        assert result.top_k_requested == 1
