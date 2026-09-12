# -*- coding: utf-8 -*-
"""
Tests for core/target_reference_screening.py::custom_reference_similarity_scores_batch
(K-257, 12.09.2026, audit/findings/K.md) -- the "Target-Aware Tanimoto"
boost for the Batch Grover Pre-Filter cascade, letting a researcher supply
their OWN reference active SMILES for a target that isn't one of the 8
curated ones in core/ml_models/target_reference_ligands.joblib.

Deliberately a SEPARATE file from tests/unit/test_target_reference_screening.py:
that file's module-level `pytestmark = pytest.mark.skipif(not known_targets(), ...)`
would incorrectly skip these tests too if the joblib database isn't built --
this function never reads that database, it only needs RDKit.

Origin: the partner's own NotebookLM-drafted prototype (13.04-20.04/filter/
про-фільтер=новий.md::src/prefilter_target_aware.py) proposed the same
"blend classical score with max-Tanimoto-to-known-actives" idea, but its
own self-test (test_target_aware_module) validated it against SYNTHETIC
random-byte fingerprints, not real molecules -- a real chemistry check was
never done. These tests reuse the SAME real, leak-free (2026-08-09,
confirmed absent from the curated EGFR reference set) positive/negative
control already established in test_target_reference_screening.py, rather
than inventing new molecules or trusting the prototype's synthetic result.
"""
import pytest

pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")

from core.target_reference_screening import custom_reference_similarity_scores_batch

EGFR_INHIBITORS_LEAK_FREE = {
    "Vandetanib":  "CN1CCC(CC1)COC2=C(C=C3C(=C2)N=CN=C3NC4=C(C=C(C=C4)Br)F)OC",
    "Icotinib":    "C#CC1=CC(=CC=C1)NC2=NC=NC3=CC4=C(C=C32)OCCOCCOCCO4",
    "Dacomitinib": "COC1=C(C=C2C(=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl)NC(=O)/C=C/CN4CCCCC4",
    "Brigatinib":  "CN1CCN(CC1)C2CCN(CC2)C3=CC(=C(C=C3)NC4=NC=C(C(=N4)NC5=CC=CC=C5P(=O)(C)C)Cl)OC",
    "Olmutinib":   "CN1CCN(CC1)C2=CC=C(C=C2)NC3=NC4=C(C(=N3)OC5=CC=CC(=C5)NC(=O)C=C)SC=C4",
}
UNRELATED_DRUGS = {
    "Aspirin": "CC(=O)OC1=CC=CC=C1C(=O)O",
    "Metformin": "CN(C)C(=N)N=C(N)N",
    "Caffeine": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
    "Ibuprofen": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
    "Paracetamol": "CC(=O)NC1=CC=C(C=C1)O",
}


class TestCustomReferenceSimilarityBatch:
    _EGFR_LIST = list(EGFR_INHIBITORS_LEAK_FREE.values())
    _UNRELATED_LIST = list(UNRELATED_DRUGS.values())

    def test_query_identical_to_reference_scores_near_one(self):
        vandetanib = EGFR_INHIBITORS_LEAK_FREE["Vandetanib"]
        result = custom_reference_similarity_scores_batch([vandetanib], [vandetanib])
        assert result[0] is not None
        assert result[0] >= 0.999

    def test_related_egfr_inhibitors_score_higher_than_unrelated_drugs(self):
        # One EGFR inhibitor as the researcher's own reference active; the
        # OTHER real EGFR inhibitors should score higher against it than
        # genuinely unrelated real drugs -- real structural generalization,
        # not a number invented for the test.
        reference = [EGFR_INHIBITORS_LEAK_FREE["Icotinib"]]
        other_egfr = [v for k, v in EGFR_INHIBITORS_LEAK_FREE.items() if k != "Icotinib"]

        egfr_scores = custom_reference_similarity_scores_batch(other_egfr, reference)
        unrelated_scores = custom_reference_similarity_scores_batch(self._UNRELATED_LIST, reference)

        assert all(s is not None for s in egfr_scores)
        assert all(s is not None for s in unrelated_scores)
        assert max(egfr_scores) > max(unrelated_scores)

    def test_empty_reference_list_returns_all_none(self):
        result = custom_reference_similarity_scores_batch(self._UNRELATED_LIST, [])
        assert result == [None] * len(self._UNRELATED_LIST)

    def test_invalid_reference_smiles_ignored_not_raised(self):
        result = custom_reference_similarity_scores_batch(
            [EGFR_INHIBITORS_LEAK_FREE["Vandetanib"]], ["not_a_real_smiles", ""],
        )
        assert result == [None]  # no valid reference fingerprint -> no boost, not a crash

    def test_invalid_query_smiles_returns_none_for_that_entry(self):
        reference = [EGFR_INHIBITORS_LEAK_FREE["Vandetanib"]]
        result = custom_reference_similarity_scores_batch(
            [EGFR_INHIBITORS_LEAK_FREE["Icotinib"], "not_a_real_smiles", None], reference,
        )
        assert result[0] is not None
        assert result[1] is None
        assert result[2] is None

    def test_empty_query_list(self):
        assert custom_reference_similarity_scores_batch([], self._EGFR_LIST) == []

    def test_scores_in_valid_range(self):
        result = custom_reference_similarity_scores_batch(self._UNRELATED_LIST, self._EGFR_LIST)
        for s in result:
            assert s is not None
            assert 0.0 <= s <= 1.0
