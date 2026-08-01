# -*- coding: utf-8 -*-
"""Tests for core/compound_anomaly_sentinel.py — intra-batch outlier detection."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.compound_anomaly_sentinel import (
    detect_anomalies, MIN_SAMPLES_FOR_DETECTION,
)


def _normal_compound(i: int) -> dict:
    """A run-of-the-mill drug-like compound with tiny jitter, all close together."""
    return {
        "molecular_weight": 300.0 + (i % 5),
        "logp": 2.5 + (i % 3) * 0.1,
        "hbd": 1,
        "hba": 3,
        "rotatable_bonds": 4,
    }


def _wild_outlier() -> dict:
    """Structurally nothing like the normal cluster: huge MW, extreme logP."""
    return {
        "molecular_weight": 1200.0,
        "logp": 9.5,
        "hbd": 12,
        "hba": 18,
        "rotatable_bonds": 25,
    }


class TestInsufficientData:
    def test_below_minimum_returns_no_anomalies(self):
        compounds = [_normal_compound(i) for i in range(MIN_SAMPLES_FOR_DETECTION - 1)]
        results = detect_anomalies(compounds)
        assert len(results) == len(compounds)
        assert all(r.reason == "insufficient_data" for r in results)
        assert all(r.is_anomalous is False for r in results)
        assert all(r.anomaly_score is None for r in results)

    def test_empty_list(self):
        assert detect_anomalies([]) == []


class TestDetection:
    def test_wild_outlier_flagged_among_normal_batch(self):
        compounds = [_normal_compound(i) for i in range(19)] + [_wild_outlier()]
        results = detect_anomalies(compounds, contamination=0.1)
        assert len(results) == 20
        # The single wild outlier (last element) must be the flagged one.
        assert results[-1].is_anomalous is True
        assert results[-1].reason == "outlier_vs_batch"
        # Its anomaly score must be more negative (more anomalous) than any
        # of the normal cluster's scores.
        normal_scores = [r.anomaly_score for r in results[:-1]]
        assert results[-1].anomaly_score < min(normal_scores)

    def test_uniform_batch_flags_at_most_a_few(self):
        """All compounds near-identical -> contamination prior still reserves
        ~10% as 'least normal', but none should be a dramatic outlier."""
        compounds = [_normal_compound(i) for i in range(30)]
        results = detect_anomalies(compounds, contamination=0.1)
        flagged = [r for r in results if r.is_anomalous]
        assert len(flagged) <= 6  # ~10% of 30, generous margin

    def test_deterministic_same_batch_same_verdicts(self):
        compounds = [_normal_compound(i) for i in range(19)] + [_wild_outlier()]
        r1 = detect_anomalies(compounds)
        r2 = detect_anomalies(compounds)
        assert [r.is_anomalous for r in r1] == [r.is_anomalous for r in r2]
        assert [r.anomaly_score for r in r1] == [r.anomaly_score for r in r2]

    def test_all_results_have_reason(self):
        compounds = [_normal_compound(i) for i in range(15)]
        results = detect_anomalies(compounds)
        assert all(r.reason in ("outlier_vs_batch", "consistent_with_batch") for r in results)

    def test_missing_descriptor_fields_default_gracefully(self):
        """A compound dict missing some fields (e.g. from a bare SMILES lookup
        that only resolved MW) must not crash — falls back to neutral defaults."""
        compounds = [_normal_compound(i) for i in range(15)]
        compounds.append({"molecular_weight": 300.0})  # hbd/hba/rotatable_bonds missing
        results = detect_anomalies(compounds)
        assert len(results) == 16
