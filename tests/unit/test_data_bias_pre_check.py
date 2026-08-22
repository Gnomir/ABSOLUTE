# -*- coding: utf-8 -*-
"""
Tests for core/data_bias_pre_check.py -- Etap 6.4 (docs/roadmaps/
ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), Data Bias / Structural
Imbalance Pre-Check.

Verifies both reused logic (anomaly detection, via
core/compound_anomaly_sentinel.py, unmodified) and new logic (scaffold
concentration, via real RDKit Bemis-Murcko extraction) against known,
hand-verifiable inputs -- not just "returns something".
"""
import os

import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from core.data_bias_pre_check import TooManyCompounds, check_data_bias


class TestScaffoldConcentration:
    def test_identical_scaffold_detected(self):
        """4 real, distinct benzene derivatives -- same Bemis-Murcko
        scaffold (bare benzene ring), should be grouped as one."""
        smiles = [
            "CC(=O)Oc1ccccc1C(=O)O",   # aspirin
            "CC(=O)Oc1ccccc1C(=O)OC",  # aspirin methyl ester
            "CCc1ccccc1C(=O)O",
            "CC(=O)Oc1ccccc1",
        ]
        result = check_data_bias(smiles)
        assert result.n_valid == 4
        assert result.scaffold_analysis["n_unique_scaffolds"] == 1
        assert result.scaffold_analysis["largest_scaffold_group_fraction_pct"] == 100.0
        assert result.scaffold_analysis["top_scaffold_groups"][0]["scaffold_smiles"] == "c1ccccc1"

    def test_distinct_scaffolds_not_grouped(self):
        """Benzene vs naphthalene -- genuinely different real scaffolds."""
        smiles = ["c1ccccc1", "c1ccc2ccccc2c1"]
        result = check_data_bias(smiles)
        assert result.n_valid == 2
        assert result.scaffold_analysis["n_unique_scaffolds"] == 2
        assert result.scaffold_analysis["largest_scaffold_group_fraction_pct"] == 50.0

    def test_invalid_smiles_excluded_from_scaffold_analysis(self):
        smiles = ["c1ccccc1", "not_a_real_smiles_string", "c1ccccc1"]
        result = check_data_bias(smiles)
        assert result.n_valid == 2
        assert result.n_invalid == 1
        assert "not_a_real_smiles_string" in result.invalid_smiles

    def test_member_list_truncated_beyond_max(self):
        smiles = ["c1ccccc1"] * 25
        result = check_data_bias(smiles)
        group = result.scaffold_analysis["top_scaffold_groups"][0]
        assert group["count"] == 25
        assert len(group["member_smiles"]) == 20
        assert group["truncated"] is True


class TestAnomalyDetectionReuse:
    def test_insufficient_data_below_threshold(self):
        """Fewer than MIN_SAMPLES_FOR_DETECTION (10) real compounds --
        must honestly report insufficient_data, same as the underlying
        core/compound_anomaly_sentinel.py does, not a fabricated verdict."""
        smiles = ["CCO", "CCC", "CCCC"]
        result = check_data_bias(smiles)
        assert result.anomaly_detection["status"] == "insufficient_data"
        assert result.anomaly_detection["anomalous_count"] == 0

    def test_enough_valid_compounds_triggers_real_analysis(self):
        smiles = ["CC(=O)Oc1ccccc1C(=O)O"] * 12
        result = check_data_bias(smiles)
        assert result.anomaly_detection["status"] == "analyzed"
        assert result.anomaly_detection["n_analyzed"] == 12

    def test_only_valid_compounds_counted_toward_threshold(self):
        """9 valid + several invalid must still be insufficient_data --
        invalid SMILES must not silently inflate the count toward the
        anomaly-detection threshold."""
        smiles = ["CCO"] * 9 + ["garbage_smiles"] * 5
        result = check_data_bias(smiles)
        assert result.n_valid == 9
        assert result.anomaly_detection["status"] == "insufficient_data"


class TestTooManyCompounds:
    def test_raises_over_limit(self):
        with pytest.raises(TooManyCompounds):
            check_data_bias(["C"] * 10_001)


class TestResultStructure:
    def test_n_submitted_includes_invalid(self):
        smiles = ["c1ccccc1", "garbage"]
        result = check_data_bias(smiles)
        assert result.n_submitted == 2
        assert result.n_valid == 1
        assert result.n_invalid == 1
