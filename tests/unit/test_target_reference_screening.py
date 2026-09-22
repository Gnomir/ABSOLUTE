# -*- coding: utf-8 -*-
"""
Tests for core/target_reference_screening.py and its wiring into
POST /pharma/screen — the real, ligand-based-similarity fix for the root
cause documented in docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md
sections 4-5, 7.3-7.4: virtual_screening()'s binding_energy formula never
read ScreenRequest.target_protein at all, so the same compound scored
identically against any two named targets. Empirically confirmed there:
0/5 real, FDA-approved EGFR inhibitors passed the hit threshold against
their own real target (EGFR), while Ibuprofen and Paracetamol — with no
documented EGFR relationship — did.

These tests reproduce that exact 10-compound positive/negative control
set (5 real EGFR inhibitors, 5 unrelated real drugs) against the new
target-aware scoring and verify it actually differentiates them — the
same empirical method the original bug report used to prove the bug,
now used to prove the fix.

Skips entirely if core/ml_models/target_reference_ligands.joblib isn't
present (run scripts/build_target_reference_ligands.py first).
"""
import pytest

rdkit = pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")

from core.target_reference_screening import (
    known_targets,
    target_similarity_score,
    target_similarity_scores_batch,
)

pytestmark = pytest.mark.skipif(
    not known_targets(),
    reason="requires core/ml_models/target_reference_ligands.joblib "
           "(run scripts/build_target_reference_ligands.py)",
)

# Real SMILES, resolved live via PubChem (api.utils.molecule_resolver) —
# not hand-typed, to avoid transcription errors in complex kinase inhibitor
# structures.
#
# IMPORTANT: the report's original 5 EGFR inhibitors (Gefitinib, Erlotinib,
# Osimertinib, Afatinib, Lapatinib) all turned out to be literally present
# in the top-150 reference set built from ChEMBL's own most-potent EGFR
# actives — confirmed live (exact bit-identical Morgan fingerprint match)
# when this feature was built, 2026-08-09. That is the same data-leakage
# pattern the CNS-penetration research already found for BBB/P-gp (report
# §16): famous, extensively-tested real drugs are exactly the compounds
# most likely to already be in any large real bioactivity database. Using
# them here would trivially "prove" similarity=1.0 by exact match, not by
# genuine structural generalization. These 9 EGFR inhibitors were checked
# live and confirmed ABSENT (0 exact matches) from the 150-compound EGFR
# reference set before being used here.
#
# K-376 (21.09.2026, audit/findings/K.md): the reference-set builder's
# ChEMBL query was widened from IC50/Ki-only to IC50/Ki/EC50 (root-cause
# fix for a separate, documented CFTR-modulator blind spot -- see
# scripts/build_target_reference_ligands.py's fetch_potent_activities()
# docstring). Re-checked all 5 of these compounds against the rebuilt
# EGFR set afterward: Dacomitinib is now an EXACT match (similarity=1.0,
# leaked in via a newly-captured EC50 record) and was swapped for
# Mobocertinib (CHEMBL4650319), live-confirmed absent (similarity=0.3333,
# not 1.0) from the rebuilt set -- keeping this list genuinely leak-free
# rather than silently leaving a stale "confirmed absent" claim next to a
# compound that no longer meets it.
EGFR_INHIBITORS_LEAK_FREE = {
    "Vandetanib":   "CN1CCC(CC1)COC2=C(C=C3C(=C2)N=CN=C3NC4=C(C=C(C=C4)Br)F)OC",
    "Icotinib":     "C#CC1=CC(=CC=C1)NC2=NC=NC3=CC4=C(C=C32)OCCOCCOCCO4",
    "Mobocertinib": "C=CC(=O)Nc1cc(Nc2ncc(C(=O)OC(C)C)c(-c3cn(C)c4ccccc34)n2)c(OC)cc1N(C)CCN(C)C",
    "Brigatinib":   "CN1CCN(CC1)C2CCN(CC2)C3=CC(=C(C=C3)NC4=NC=C(C(=N4)NC5=CC=CC=C5P(=O)(C)C)Cl)OC",
    "Olmutinib":    "CN1CCN(CC1)C2=CC=C(C=C2)NC3=NC4=C(C(=N3)OC5=CC=CC(=C5)NC(=O)C=C)SC=C4",
}
UNRELATED_DRUGS = {
    "Aspirin": "CC(=O)OC1=CC=CC=C1C(=O)O",
    "Metformin": "CN(C)C(=N)N=C(N)N",
    "Caffeine": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
    "Ibuprofen": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
    "Paracetamol": "CC(=O)NC1=CC=C(C=C1)O",
}
# Kept for the alias-resolution test only — leak status doesn't matter there
# (it just checks that "EGFR"/"erbb1"/"HER1" all resolve to the same
# reference set, not the absolute similarity value).
_ALIAS_TEST_COMPOUND = "COC1=C(C=C2C(=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl)OCCCN4CCOCC4"  # Gefitinib


class TestKnownTargets:

    def test_curated_targets_present(self):
        targets = known_targets()
        assert "egfr" in targets
        assert len(targets) >= 3  # some targets may fail to build in a given run


class TestEGFRDifferentiation:
    """The exact regression this feature exists to fix: real EGFR
    inhibitors must score measurably more similar to real EGFR actives
    than unrelated drugs do — tested here on leak-free compounds only
    (see module docstring above for why the leaked ones aren't a fair
    test)."""

    def test_egfr_inhibitors_score_higher_than_unrelated_drugs(self):
        inhibitor_scores = [
            target_similarity_score(smi, "EGFR")["similarity"]
            for smi in EGFR_INHIBITORS_LEAK_FREE.values()
        ]
        unrelated_scores = [
            target_similarity_score(smi, "EGFR")["similarity"]
            for smi in UNRELATED_DRUGS.values()
        ]
        assert all(s is not None for s in inhibitor_scores)
        assert all(s is not None for s in unrelated_scores)
        # Live-verified 2026-09-21 (K-376, post-EC50-fix rebuild):
        # inhibitors 0.33-0.59 (mean 0.49), unrelated 0.07-0.20 (mean
        # 0.16) — clean, non-overlapping separation on compounds
        # confirmed absent from the reference set.
        assert min(inhibitor_scores) > max(unrelated_scores), (
            f"inhibitor_scores={inhibitor_scores} unrelated_scores={unrelated_scores}"
        )

    def test_target_alias_resolution(self):
        """ERBB1/HER1 are real synonyms for EGFR — must resolve to the
        same curated reference set."""
        r1 = target_similarity_score(_ALIAS_TEST_COMPOUND, "EGFR")
        r2 = target_similarity_score(_ALIAS_TEST_COMPOUND, "erbb1")
        r3 = target_similarity_score(_ALIAS_TEST_COMPOUND, "HER1")
        assert r1["target_key"] == r2["target_key"] == r3["target_key"] == "egfr"
        assert r1["similarity"] == r2["similarity"] == r3["similarity"]


class TestUnmappedTargetFallback:

    def test_unknown_target_returns_none(self):
        assert target_similarity_score(_ALIAS_TEST_COMPOUND, "some_made_up_target_xyz") is None

    def test_missing_smiles_returns_none(self):
        assert target_similarity_score(None, "EGFR") is None
        assert target_similarity_score("", "EGFR") is None

    def test_invalid_smiles_returns_none(self):
        assert target_similarity_score("not_a_real_smiles", "EGFR") is None


class TestBatchedScoringMatchesPerCompound:
    """2026-08-11: api/routes/pharma.py's virtual_screening() called
    target_similarity_score() in a plain Python loop over every compound in
    the request (up to 1_000_000 by ScreenRequest's own max_length) --
    profiled live: ~45s projected for a 100_000-compound targeted screen,
    synchronously blocking the whole gunicorn worker. target_similarity_scores_batch()
    computes the same per-compound Tanimoto-vs-150-references result via one
    BLAS matmul instead of N small numpy calls. These tests pin exact
    equivalence with the function it replaces, on a mixed real/invalid/
    missing/unmapped-target batch -- not just the happy path."""

    _MIXED_BATCH = (
        list(EGFR_INHIBITORS_LEAK_FREE.values())
        + list(UNRELATED_DRUGS.values())
        + [None, "", "not_a_real_smiles"]
    )

    def test_batch_matches_per_compound_egfr(self):
        expected = [target_similarity_score(s, "EGFR") for s in self._MIXED_BATCH]
        actual = target_similarity_scores_batch(self._MIXED_BATCH, "EGFR")
        assert len(actual) == len(self._MIXED_BATCH)
        for e, a in zip(expected, actual):
            if e is None:
                assert a is None
            else:
                assert a is not None
                assert a["similarity"] == e["similarity"]
                assert a["target_key"] == e["target_key"]
                assert a["chembl_target_id"] == e["chembl_target_id"]

    def test_batch_unmapped_target_all_none(self):
        actual = target_similarity_scores_batch(self._MIXED_BATCH, "some_made_up_target_xyz")
        assert actual == [None] * len(self._MIXED_BATCH)

    def test_batch_empty_list(self):
        assert target_similarity_scores_batch([], "EGFR") == []

    def test_batch_all_invalid_returns_all_none(self):
        actual = target_similarity_scores_batch([None, "", "not_a_real_smiles"], "EGFR")
        assert actual == [None, None, None]


class TestPharmacophoreSimilarity:
    """K-393 (22.09.2026): Gobbi 2D pharmacophore similarity as a SECOND,
    additive signal alongside 2D-Tanimoto -- direct follow-up to K-379's
    exploratory finding that it catches real actives 2D-Tanimoto misses
    (Darolutamide vs AR: 0.1525 -> 0.3252). Only "vegfr2" and "ar" carry
    pharm_fingerprints as of this pass (see scripts/
    build_target_reference_ligands.py's K-393 docstring for why a scoped
    rebuild, not all 135 curated targets) -- "egfr" stays Morgan-only, used
    here as the backward-compatibility control.

    Real, PubChem-resolved SMILES (api.utils.molecule_resolver) -- same
    discipline as the rest of this file, no hand-typed complex structures.
    """

    DAROLUTAMIDE = "C[C@@H](CN1C=CC(=N1)C2=CC(=C(C=C2)C#N)Cl)NC(=O)C3=NNC(=C3)C(C)O"
    APALUTAMIDE = "CNC(=O)C1=C(C=C(C=C1)N2C(=S)N(C(=O)C23CCC3)C4=CC(=C(N=C4)C#N)C(F)(F)F)F"
    ASPIRIN = "CC(=O)OC1=CC=CC=C1C(=O)O"
    CAFFEINE = "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"

    def test_pharmacophore_fields_present_for_rebuilt_target(self):
        r = target_similarity_score(self.DAROLUTAMIDE, "ar")
        assert r is not None
        assert "pharmacophore_similarity" in r
        assert "combined_similarity" in r
        assert 0.0 <= r["pharmacophore_similarity"] <= 1.0
        assert r["combined_similarity"] == round(max(r["similarity"], r["pharmacophore_similarity"]), 4)

    def test_pharmacophore_fields_absent_for_un_rebuilt_target(self):
        """EGFR was NOT rebuilt this pass -- must stay exactly as before,
        no new fields silently appearing (backward compatibility)."""
        r = target_similarity_score(_ALIAS_TEST_COMPOUND, "EGFR")
        assert r is not None
        assert "pharmacophore_similarity" not in r
        assert "combined_similarity" not in r

    def test_pharmacophore_catches_real_active_2d_tanimoto_alone_would_miss(self):
        """Live-verified 2026-09-22 (K-393): pharmacophore_similarity for
        Darolutamide vs AR reproduces K-379's exploratory number exactly
        (0.3252) -- real signal, not a fluke of this particular run."""
        r = target_similarity_score(self.DAROLUTAMIDE, "ar")
        assert r["pharmacophore_similarity"] > r["similarity"], (
            f"expected pharmacophore signal to exceed Morgan-only for this known "
            f"K-379 blind-spot case, got {r}"
        )

    def test_negative_control_unrelated_drugs_score_lower_than_known_actives(self):
        """Same discipline as K-379's own negative control -- pharmacophore
        similarity must not just be a scale artifact that inflates
        everything; unrelated real drugs must stay clearly below confirmed
        AR actives on combined_similarity."""
        active_scores = [
            target_similarity_score(smi, "ar")["combined_similarity"]
            for smi in (self.DAROLUTAMIDE, self.APALUTAMIDE)
        ]
        unrelated_scores = [
            target_similarity_score(smi, "ar")["combined_similarity"]
            for smi in (self.ASPIRIN, self.CAFFEINE)
        ]
        assert min(active_scores) > max(unrelated_scores), (
            f"active_scores={active_scores} unrelated_scores={unrelated_scores}"
        )

    def test_batch_pharmacophore_matches_single_compound(self):
        """Same equivalence discipline as TestBatchedScoringMatchesPerCompound
        above, extended to the two new pharmacophore fields."""
        smiles = [self.DAROLUTAMIDE, self.APALUTAMIDE, self.ASPIRIN, self.CAFFEINE, None, "not_a_real_smiles"]
        expected = [target_similarity_score(s, "ar") for s in smiles]
        actual = target_similarity_scores_batch(smiles, "ar")
        assert len(actual) == len(smiles)
        for e, a in zip(expected, actual):
            if e is None:
                assert a is None
            else:
                assert a is not None
                assert a["pharmacophore_similarity"] == e["pharmacophore_similarity"]
                assert a["combined_similarity"] == e["combined_similarity"]
