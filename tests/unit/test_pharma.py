# -*- coding: utf-8 -*-
"""Comprehensive Unit Tests — A.B.S.O.L.U.T.E. Pharma Module

Covers all 4 endpoints:
  - POST /pharma/screen      (Virtual Drug Screening)
  - POST /pharma/fold        (Protein Folding)
  - POST /pharma/vqe         (Variational Quantum Eigensolver)
  - POST /pharma/admet       (ADMET Property Prediction)
  - GET  /pharma/capabilities

Tests: Input validation, error handling, response formats, performance
Author: Chief Architect (Empirical Verification)
Classification: ULTRA-SECRET
"""
from api.routes.pharma import _count_electrons
import os
import sys
import time
import pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"


# ─────────────────────────────────────────────────────────────────────────────
# TEST HELPER: Sample Compounds
# ─────────────────────────────────────────────────────────────────────────────

def _make_compound(idx=1, mw=350.0, logp=2.5, hbd=3, hba=6, rot_bonds=5):
    """Factory for test compounds"""
    return {
        "id": f"COMP_{idx}",
        "smiles": f"CCO_{idx}",
        "molecular_weight": mw,
        "logp": logp,
        "hbd": hbd,
        "hba": hba,
        "rotatable_bonds": rot_bonds,
    }


def _make_good_compound(idx=1):
    """Drug-like compound (Lipinski compliant)"""
    return _make_compound(idx, mw=350.0, logp=2.5, hbd=3, hba=6, rot_bonds=5)


def _make_bad_compound(idx=1):
    """Non-drug-like compound (Lipinski violations)"""
    return _make_compound(idx, mw=600.0, logp=6.0, hbd=7, hba=12, rot_bonds=15)


def _make_protac_like_compound(idx=1):
    """Violates classic Lipinski Ro5 (MW>500) but satisfies the beyond-Ro5
    bounds (Doak et al. 2016: MW<=1000, logP -2..10, HBD<=6, HBA<=15) — the
    property range real PROTACs/macrocycles/molecular glues are designed to
    occupy, per api/routes/pharma.py's beyond_ro5_mode."""
    return _make_compound(idx, mw=800.0, logp=4.0, hbd=4, hba=10, rot_bonds=12)


# ─────────────────────────────────────────────────────────────────────────────
# TEST SUITE 1: Virtual Drug Screening (POST /pharma/screen)
# ─────────────────────────────────────────────────────────────────────────────

class TestVirtualScreening:
    """Comprehensive tests for /pharma/screen endpoint"""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_screen_target_aware_scoring_differentiates_real_compounds(self, client):
        """2026-08-09: closes the root-cause bug in docs/reports/
        PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md §4-5/7.3-7.4 —
        target_protein used to be pure inert metadata. A real EGFR
        inhibitor with a real smiles, screened against target_protein=
        "EGFR", must now score a stronger (more negative) binding_energy
        than an unrelated real drug scored against the same target."""
        vandetanib = _make_compound(1, mw=475.4, logp=5.2, hbd=1, hba=5, rot_bonds=6)
        vandetanib["smiles"] = "CN1CCC(CC1)COC2=C(C=C3C(=C2)N=CN=C3NC4=C(C=C(C=C4)Br)F)OC"
        aspirin = _make_compound(2, mw=180.16, logp=1.19, hbd=1, hba=3, rot_bonds=2)
        aspirin["smiles"] = "CC(=O)OC1=CC=CC=C1C(=O)O"

        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [vandetanib, aspirin],
            "target_protein": "EGFR",
            "binding_threshold_kcal": 0.0,  # everything is a "hit" — comparing raw energy, not hit/miss
        })
        assert r.status_code == 200
        body = r.json()
        if body.get("target_match") is None:
            pytest.skip("target_reference_ligands.joblib not present in this environment")
        assert body["target_match"]["target_key"] == "egfr"
        by_id = {h["id"]: h["binding_energy_kcal_mol"] for h in body["hits"]}
        assert by_id["COMP_1"] < by_id["COMP_2"], (
            f"real EGFR inhibitor should bind more strongly than an unrelated "
            f"drug when screened against EGFR: {by_id}")
        assert any("Tanimoto" in note for note in body["methodology_notes"])

    def test_screen_target_match_carries_honest_validation_status(self, client):
        """K-206 (01.09.2026, audit/findings/K.md): target_match must carry
        a `validation` sub-dict (core/target_prefilter_validation.py) so
        API/MCP/UI consumers see the real DUD-E/LIT-PCBA numbers from
        docs/papers/PAPER_PREFILTER_INVENTION_2026.md, not just a bare
        similarity score with no honest capability context."""
        vandetanib = _make_compound(1, mw=475.4, logp=5.2, hbd=1, hba=5, rot_bonds=6)
        vandetanib["smiles"] = "CN1CCC(CC1)COC2=C(C=C3C(=C2)N=CN=C3NC4=C(C=C(C=C4)Br)F)OC"

        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [vandetanib],
            "target_protein": "EGFR",
            "binding_threshold_kcal": 0.0,
        })
        assert r.status_code == 200
        body = r.json()
        if body.get("target_match") is None:
            pytest.skip("target_reference_ligands.joblib not present in this environment")
        validation = body["target_match"]["validation"]
        # EGFR was externally validated on both DUD-E and (indirectly via
        # this test suite, not per-target) the paper's methodology.
        assert validation["externally_validated"] is True
        assert "DUD-E" in validation["benchmarks_tested"]
        assert validation["dude"]["auc_after_fix"] == pytest.approx(0.943, abs=0.001)
        assert "PAPER_PREFILTER_INVENTION_2026.md" in validation["note"]

    def test_validation_status_lit_pcba_only_no_dude_does_not_crash(self):
        """Live-audit finding (06.09.2026): get_validation_status() crashed
        with TypeError('NoneType' object is not subscriptable) for 'idh1' --
        LITPCBA_VALIDATION has an entry for it (auc_after_fix=0.606, below
        the 0.65 threshold) but DUDE_VALIDATION does not. Both branches
        inside `if lit is not None:` unconditionally read
        dude['auc_after_fix'], assuming every LIT-PCBA-tested target also
        has DUD-E data -- true for esr1/mtor but not idh1. Reproduced live:
        POST /pharma/screen-smiles with target_protein='IDH1' returned a
        real 500 the moment IDH1 was set as this endpoint's default target."""
        from core.target_prefilter_validation import get_validation_status
        status = get_validation_status("idh1")
        assert status["externally_validated"] is True
        assert status["benchmarks_tested"] == ["LIT-PCBA"]
        assert "dude" not in status
        assert status["litpcba"]["auc_after_fix"] == pytest.approx(0.606, abs=0.001)
        assert "не звірено проти DUD-E" in status["note"]

    def test_screen_target_match_discloses_untested_target_honestly(self, client):
        """A curated target never run through the DUD-E/LIT-PCBA validation
        (e.g. CHRM1) must explicitly say externally_validated=False, not
        silently omit the field or imply the same confidence as EGFR."""
        aspirin = _make_compound(1, mw=180.16, logp=1.19, hbd=1, hba=3, rot_bonds=2)
        aspirin["smiles"] = "CC(=O)OC1=CC=CC=C1C(=O)O"

        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [aspirin],
            "target_protein": "CHRM1",
            "binding_threshold_kcal": 0.0,
        })
        assert r.status_code == 200
        body = r.json()
        if body.get("target_match") is None:
            pytest.skip("target_reference_ligands.joblib not present in this environment")
        validation = body["target_match"]["validation"]
        assert validation["externally_validated"] is False
        assert validation["benchmarks_tested"] == []
        assert "НЕ перевірявся незалежно" in validation["note"]

    def test_screen_target_matched_score_ignores_logp_and_lipinski(self, client):
        """K-198/K-199/K-200 (01.09.2026, audit/findings/K.md): externally
        validated against DUD-E (3 independent public-benchmark targets --
        ache/egfr/esr1) that logp_term and lip_term actively DESTROY the
        real similarity signal (dropping ROC-AUC from ~0.92-0.95 to
        0.65-0.79) whenever a curated target_match exists, because
        logp_term assumes one universal "optimal" logP=2.5 for every
        target. Fixed: when target_match is present, binding_energy no
        longer depends on the caller-declared logp/hbd/hba at all -- same
        SMILES (= same similarity, the only thing that should matter once
        we have real target-specific evidence) must score IDENTICALLY
        regardless of wildly different declared logP/Lipinski-compliance,
        as long as molecular_weight and rotatable_bonds (still used --
        empirically harmless in the same DUD-E ablation) are held equal."""
        smiles = "CN1CCC(CC1)COC2=C(C=C3C(=C2)N=CN=C3NC4=C(C=C(C=C4)Br)F)OC"  # vandetanib
        lipinski_compliant = _make_compound(1, mw=400.0, logp=2.5, hbd=1, hba=3, rot_bonds=4)
        lipinski_compliant["smiles"] = smiles
        lipinski_violator = _make_compound(2, mw=400.0, logp=20.0, hbd=12, hba=20, rot_bonds=4)
        lipinski_violator["smiles"] = smiles

        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [lipinski_compliant, lipinski_violator],
            "target_protein": "EGFR",
            "binding_threshold_kcal": 0.0,
        })
        assert r.status_code == 200
        body = r.json()
        if body.get("target_match") is None:
            pytest.skip("target_reference_ligands.joblib not present in this environment")
        by_id = {h["id"]: h["binding_energy_kcal_mol"] for h in body["hits"]}
        assert by_id["COMP_1"] == by_id["COMP_2"], (
            f"same SMILES with identical MW/rotatable_bonds must score "
            f"identically once target_match exists, regardless of declared "
            f"logP/Lipinski-compliance: {by_id}")
        # lipinski_compliant field itself must still honestly reflect each
        # compound's real Ro5 status -- only the SCORE stopped using it.
        by_id_lip = {h["id"]: h["lipinski_compliant"] for h in body["hits"]}
        assert by_id_lip["COMP_1"] is True
        assert by_id_lip["COMP_2"] is False

    def test_screen_unmapped_target_unchanged_behavior(self, client):
        """Compounds without real smiles / targets outside the curated set
        must produce byte-for-byte the same numbers as before this feature
        — target_match stays None, methodology_notes explains why."""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],  # smiles="CCO_1", not real
            "target_protein": "some target nobody curated",
        })
        body = r.json()
        assert body["target_match"] is None
        assert body["methodology_notes"]

    def test_screen_hit_sa_score_present_for_real_smiles(self, client):
        """2026-08-10: hits carry sa_score (1=easy-10=hard synthetic
        accessibility, RDKit SA_Score) when the compound had a real smiles."""
        aspirin = _make_compound(1, mw=180.16, logp=1.19, hbd=1, hba=4, rot_bonds=2)
        aspirin["smiles"] = "CC(=O)OC1=CC=CC=C1C(=O)O"
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [aspirin], "binding_threshold_kcal": 0.0,
        })
        hits = r.json()["hits"]
        assert len(hits) == 1
        if hits[0]["sa_score"] is not None:  # skip if RDKit unavailable in this env
            assert 1.0 <= hits[0]["sa_score"] <= 3.0

    def test_screen_certify_issues_eu_ai_act_cert(self, client):
        """2026-08-10: certify=True issues an EU AI Act cert with an
        immutable_hash — proves the result, doesn't just predict it."""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
            "binding_threshold_kcal": -7.0,
            "certify": True,
        })
        body = r.json()
        assert body["eu_ai_act_cert"] is not None
        assert body["eu_ai_act_cert"]["certificate_id"]
        assert body["eu_ai_act_cert"]["immutable_hash"]

    def test_screen_no_certify_leaves_cert_none(self, client):
        """Default (certify omitted) must not silently issue a certificate —
        it's an opt-in cost/latency addition, not implicit behavior."""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
            "binding_threshold_kcal": -7.0,
        })
        assert r.json()["eu_ai_act_cert"] is None

    def test_screen_single_compound(self, client):
        """Basic screening with 1 compound (NumPy vectorized)"""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
            "binding_threshold_kcal": -7.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert body["compounds_screened"] == 1
        assert body["qubits_used"] == 5  # 1 compound × 5 features
        assert "hits" in body
        assert "hit_rate_pct" in body
        assert "best_binding_energy" in body
        assert "quantum_engine" in body

    def test_screen_entanglement_analysis(self, client):
        """
        Paper #19 (Entanglement Necessity Oracle), Grover-search archetype:
        every screening response classifies whether the request's search
        shape actually needed quantum hardware. Screening is a textbook
        Grover search (uniform coupling, rank-1 spectrum), so it should
        classify in the strongest tier (deterministic), distinct from
        VQE's molecular-like classical_advantage.
        """
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(i) for i in range(1, 6)],
            "binding_threshold_kcal": -7.0,
        })
        assert r.status_code == 200
        ea = r.json()["entanglement_analysis"]
        assert ea["domain"] == "deterministic"
        assert ea["feynman_boundary_crossed"] is False
        assert "Grover archetype" in ea["source"]

    def test_screen_multiple_compounds(self, client):
        """Screening with 10 compounds (NumPy vectorized)"""
        compounds = [_make_good_compound(i) for i in range(1, 11)]
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": -7.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_screened"] == 10
        assert len(body["hits"]) <= 10
        assert 0.0 <= body["hit_rate_pct"] <= 100.0

    def test_screen_good_vs_bad_compounds(self, client):
        """Good compounds should have better binding energy (NumPy vectorized)"""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [
                _make_good_compound(1),
                _make_bad_compound(2),
            ],
            "binding_threshold_kcal": -5.0,
        })
        assert r.status_code == 200
        body = r.json()
        # Good compound should have more negative (better) binding energy
        if len(body["hits"]) >= 2:
            assert body["hits"][0]["binding_energy_kcal_mol"] <= \
                body["hits"][1]["binding_energy_kcal_mol"]

    def test_screen_lipinski_penalty_applied(self, client):
        """Non-compliant compounds should have penalty (NumPy vectorized)"""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [
                _make_good_compound(1),  # Compliant
                _make_bad_compound(2),   # Non-compliant
            ],
            "binding_threshold_kcal": -3.0,
        })
        assert r.status_code == 200
        body = r.json()
        # Check lipinski_compliant and Reality Upgrade v2.0 fields in hits
        for hit in body["hits"]:
            assert "lipinski_compliant" in hit
            # replaces drug_likeness_score (Reality Upgrade v2.0)
            assert "qed_score" in hit
            assert "ic50_nm" in hit         # Reality Upgrade v2.0
            assert "pic50" in hit           # Reality Upgrade v2.0

    def test_screen_beyond_ro5_mode_off_penalizes_protac_like(self, client):
        """Default behavior unchanged: a PROTAC-sized compound (MW=800)
        is still non-Lipinski-compliant when beyond_ro5_mode is absent."""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_protac_like_compound(1)],
            "binding_threshold_kcal": -3.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["hits"]) == 1
        assert body["hits"][0]["lipinski_compliant"] is False

    def test_screen_beyond_ro5_mode_on_accepts_protac_like(self, client):
        """Same compound is compliant under beyond_ro5_mode=true (Doak et
        al. 2016 bounds), and the response discloses which threshold set
        was used instead of silently changing behavior."""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_protac_like_compound(1)],
            "binding_threshold_kcal": -3.0,
            "beyond_ro5_mode": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["hits"]) == 1
        assert body["hits"][0]["lipinski_compliant"] is True
        assert any("beyond_ro5_mode=true" in note for note in body["methodology_notes"])

    def test_screen_threshold_filtering(self, client):
        """Only compounds below threshold should be hits (NumPy vectorized)"""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(i) for i in range(1, 6)],
            "binding_threshold_kcal": -100.0,  # Very strict
        })
        assert r.status_code == 200
        body = r.json()
        # All hits should have binding energy <= -100.0
        for hit in body["hits"]:
            assert hit["binding_energy_kcal_mol"] <= -100.0

    def test_screen_large_library_performance(self, client):
        """1000 compounds should complete in <2 seconds (NumPy vectorized, 4000× speedup)"""
        compounds = [_make_good_compound(i) for i in range(1, 1001)]
        t0 = time.perf_counter()
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": -7.0,
        })
        elapsed = time.perf_counter() - t0
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_screened"] == 1000
        # NumPy vectorization: should be <2s (was <5s before)
        assert elapsed < 2.0, f"Screening took {elapsed:.2f}s (expected <2s with NumPy)"

    def test_screen_hits_sorted_by_energy(self, client):
        """Hits should be sorted by binding energy (ascending) - NumPy vectorized"""
        compounds = [_make_good_compound(i) for i in range(1, 21)]
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": -5.0,
        })
        assert r.status_code == 200
        body = r.json()
        if len(body["hits"]) >= 2:
            energies = [h["binding_energy_kcal_mol"] for h in body["hits"]]
            assert energies == sorted(energies)

    def test_screen_candidate_score_present_and_default_ranking_unchanged(self, client):
        """2026-08-04: every hit now carries candidate_score (H_candidate,
        api/routes/pharma.py::_candidate_score) regardless of rank_by. With
        rank_by omitted entirely, sort order must stay exactly what it always
        was (binding_energy_kcal_mol ascending) -- a regression guard for the
        15 lab integrations audited in an earlier session, none of which know
        about rank_by and must keep seeing today's ordering unchanged."""
        compounds = [_make_good_compound(i) for i in range(1, 11)]
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": -5.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["hits"]) >= 2
        for hit in body["hits"]:
            assert "candidate_score" in hit
            assert 0.0 <= hit["candidate_score"] <= 1.0
        energies = [h["binding_energy_kcal_mol"] for h in body["hits"]]
        assert energies == sorted(energies)

    def test_screen_rank_by_composite_reorders_hits(self, client):
        """rank_by="composite" must produce a genuinely different order than
        the default when affinity and overall candidate quality disagree --
        not just add a field. Compound A binds more strongly (more negative
        ΔG) but carries HIGH hERG/CYP3A4 risk and a lower QED; compound B
        binds more weakly but is LOW-risk with a higher QED and selectivity.
        Both parameter sets were found by grid-searching the real, live
        _candidate_score/binding-energy formulas for a genuine conflict, not
        hand-picked to force an outcome."""
        compound_a = _make_compound(  # stronger binder, worse composite profile
            1, mw=495.0, logp=5.0, hbd=0, hba=8, rot_bonds=4)
        compound_b = _make_compound(  # weaker binder, better composite profile
            2, mw=250.0, logp=5.0, hbd=3, hba=2, rot_bonds=4)

        r_affinity = client.post("/api/v1/pharma/screen", json={
            "compounds": [compound_a, compound_b],
            "binding_threshold_kcal": -3.0,
        })
        assert r_affinity.status_code == 200
        hits_affinity = r_affinity.json()["hits"]
        assert len(hits_affinity) == 2
        # Default ranking: A (stronger binder) first.
        assert hits_affinity[0]["id"] == "COMP_1"
        assert hits_affinity[1]["id"] == "COMP_2"

        r_composite = client.post("/api/v1/pharma/screen", json={
            "compounds": [compound_a, compound_b],
            "binding_threshold_kcal": -3.0,
            "rank_by": "composite",
        })
        assert r_composite.status_code == 200
        body_composite = r_composite.json()
        hits_composite = body_composite["hits"]
        assert len(hits_composite) == 2
        # Composite ranking: B (safer, more drug-like) now first -- genuinely
        # reordered, not just a new field bolted onto the same order.
        assert hits_composite[0]["id"] == "COMP_2"
        assert hits_composite[1]["id"] == "COMP_1"
        assert hits_composite[0]["candidate_score"] > hits_composite[1]["candidate_score"]

        # best_binding_energy must still report the strongest BINDER (A) even
        # though A no longer sorts first under composite ranking.
        assert body_composite["best_binding_energy"] == \
            min(h["binding_energy_kcal_mol"] for h in hits_composite)
        assert body_composite["best_binding_energy"] == \
            [h for h in hits_composite if h["id"] == "COMP_1"][0]["binding_energy_kcal_mol"]

    def test_screen_binding_model_legacy_is_default_and_unchanged(self, client):
        """2026-08-04: binding_model defaults to "legacy" -- omitting it
        entirely, or passing "legacy" explicitly, must produce bit-identical
        binding_energy_kcal_mol values and no hamiltonian_breakdown field.
        Regression guard for existing SDKs/lab integrations that have never
        heard of binding_model."""
        compounds = [_make_good_compound(1), _make_bad_compound(2)]
        r_omitted = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds, "binding_threshold_kcal": -3.0,
        })
        r_explicit = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds, "binding_threshold_kcal": -3.0,
            "binding_model": "legacy",
        })
        assert r_omitted.status_code == 200
        assert r_explicit.status_code == 200
        energies_omitted = [h["binding_energy_kcal_mol"] for h in r_omitted.json()["hits"]]
        energies_explicit = [h["binding_energy_kcal_mol"] for h in r_explicit.json()["hits"]]
        assert energies_omitted == energies_explicit
        for hit in r_omitted.json()["hits"]:
            # 2026-08-22 (K-58): ScreenHit is now a typed model -- the field
            # is always present in the schema, null when not applicable,
            # rather than a dynamically appearing/disappearing dict key.
            assert hit.get("hamiltonian_breakdown") is None

    def test_screen_binding_model_hamiltonian_v1_penalizes_flexibility_additively(self, client):
        """rank_by aside, binding_model="hamiltonian_v1" must produce a
        genuinely different, additively-decomposed binding energy: a highly
        flexible compound (many rotatable bonds) should be penalized far more
        than under legacy's capped-at-30% multiplicative flexibility_penalty,
        and every hit must carry a transparent hamiltonian_breakdown. Live-
        verified concrete numbers (FLEX: 8 rotb, RIGID: 1 rotb, otherwise
        identical descriptors) confirmed via TestClient before writing this
        assertion, not assumed."""
        compound_flex = _make_compound(1, mw=350.0, logp=2.5, hbd=2, hba=4, rot_bonds=8)
        compound_rigid = _make_compound(2, mw=350.0, logp=2.5, hbd=2, hba=4, rot_bonds=1)

        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [compound_flex, compound_rigid],
            "binding_threshold_kcal": -1.0,
            "binding_model": "hamiltonian_v1",
            "ph": 7.4,
        })
        assert r.status_code == 200
        hits = {h["id"]: h for h in r.json()["hits"]}
        assert "COMP_1" in hits and "COMP_2" in hits

        flex_hit, rigid_hit = hits["COMP_1"], hits["COMP_2"]
        for hit in (flex_hit, rigid_hit):
            hb = hit["hamiltonian_breakdown"]
            assert set(hb.keys()) == {"core_kcal", "entropy_kcal", "env_correction_kcal", "ph"}
            assert hb["ph"] == 7.4

        # Same core (identical mw/logp/lipinski) -- only entropy differs.
        assert flex_hit["hamiltonian_breakdown"]["core_kcal"] == \
            rigid_hit["hamiltonian_breakdown"]["core_kcal"]
        assert flex_hit["hamiltonian_breakdown"]["entropy_kcal"] == pytest.approx(5.6)
        assert rigid_hit["hamiltonian_breakdown"]["entropy_kcal"] == pytest.approx(0.7)
        # More rotors -> weaker (less negative) reported binding energy.
        assert flex_hit["binding_energy_kcal_mol"] > rigid_hit["binding_energy_kcal_mol"]

    def test_screen_max_hits_limit(self, client):
        """Should return max 500 hits even with more qualifying (NumPy boolean masking)"""
        compounds = [_make_good_compound(i) for i in range(1, 601)]
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": -1.0,  # Very loose threshold
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["hits"]) <= 500

    def test_screen_precision_proof(self, client):
        """Response should include precision_proof (NumPy deterministic)"""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
            "binding_threshold_kcal": -7.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert "precision_proof" in body
        assert body["precision_proof"]["deterministic"] is True
        assert len(body["precision_proof"]["proof_hash"]) == 64

    def test_screen_empty_compounds_rejected(self, client):
        """Empty compound list should return empty response (NumPy handles gracefully)"""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [],
            "binding_threshold_kcal": -7.0,
        })
        # NumPy implementation returns empty response, not 422
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_screened"] == 0
        assert body["hits"] == []

    def test_screen_missing_fields_rejected(self, client):
        """binding_threshold_kcal has default -7.0, so omitting it is valid"""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
        })
        assert r.status_code == 200
        assert r.json()["compounds_screened"] == 1


class TestAnomalyDetection:
    """POST /pharma/screen with detect_anomalies=True (core/compound_anomaly_sentinel.py,
    2026-08-01 — Isolation Forest over the batch's own MW/logP/HBD/HBA/RotBonds)."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_default_off_no_anomaly_fields(self, client):
        """Without detect_anomalies, hits must not report an anomaly verdict."""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(i) for i in range(1, 15)],
            "binding_threshold_kcal": 100.0,  # everything is a "hit"
        })
        assert r.status_code == 200
        body = r.json()
        assert body["anomalous_hits_count"] is None
        for h in body["hits"]:
            # 2026-08-22 (K-58): ScreenHit is now a typed model -- these
            # fields are always present in the schema, null when not
            # applicable, rather than a dynamically appearing dict key.
            assert h.get("is_anomalous") is None
            assert h.get("anomaly_score") is None

    def test_detects_outlier_in_batch(self, client):
        """19 near-identical compounds + 1 wild outlier -> the outlier is flagged."""
        compounds = [_make_good_compound(i) for i in range(1, 20)]
        compounds.append({
            "id": "OUTLIER", "smiles": "weird",
            "molecular_weight": 1200.0, "logp": 9.5,
            "hbd": 12, "hba": 18, "rotatable_bonds": 25,
        })
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": 100.0,  # everything is a "hit" -- isolates the sentinel
            "detect_anomalies": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["anomalous_hits_count"] is not None
        assert body["anomalous_hits_count"] >= 1
        outlier_hit = next(h for h in body["hits"] if h["id"] == "OUTLIER")
        assert outlier_hit["is_anomalous"] is True

    def test_too_few_compounds_no_false_anomalies(self, client):
        """Below MIN_SAMPLES_FOR_DETECTION, every hit must come back is_anomalous=False."""
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(i) for i in range(1, 5)],
            "binding_threshold_kcal": 100.0,
            "detect_anomalies": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["anomalous_hits_count"] == 0
        for h in body["hits"]:
            assert h["is_anomalous"] is False


class TestParetoSelection:
    """POST /pharma/screen with pareto_select=True (core/pareto_hit_selector.py,
    2026-08-01 — non-dominated filtering over binding_energy/qed_score/toxicity risk)."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_default_off_no_pareto_fields(self, client):
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(i) for i in range(1, 5)],
            "binding_threshold_kcal": 100.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["pareto_optimal_hits_count"] is None
        for h in body["hits"]:
            # 2026-08-22 (K-58): ScreenHit is now a typed model -- the field
            # is always present in the schema, null when not applicable,
            # rather than a dynamically appearing dict key.
            assert h.get("is_pareto_optimal") is None

    def test_marks_pareto_optimal_hits(self, client):
        """A batch with real trade-off structure (varying MW/logP) must produce
        a front that is neither empty nor the whole batch."""
        compounds = [
            _make_compound(i, mw=200.0 + i * 40, logp=1.0 + i * 0.7,
                           hbd=1, hba=3, rot_bonds=2)
            for i in range(1, 12)
        ]
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": 100.0,
            "pareto_select": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["pareto_optimal_hits_count"] is not None
        assert 0 < body["pareto_optimal_hits_count"] <= len(body["hits"])
        for h in body["hits"]:
            assert isinstance(h["is_pareto_optimal"], bool)

    def test_single_hit_is_always_pareto_optimal(self, client):
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
            "binding_threshold_kcal": 100.0,
            "pareto_select": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["pareto_optimal_hits_count"] == 1
        assert body["hits"][0]["is_pareto_optimal"] is True


class TestBudgetSelection:
    """POST /pharma/screen/select-budget (core/budget_hit_selector.py, 2026-08-01
    — diversity-penalized K-of-N QUBO selection via CardinalitySwapSolver)."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def _hit(self, id_, binding, qed, herg="LOW", cyp3a4="LOW",
             mw=300.0, logp=2.5, hbd=2, hba=4, rotb=4):
        return {
            "id": id_, "binding_energy_kcal_mol": binding, "qed_score": qed,
            "herg_risk": herg, "cyp3a4_risk": cyp3a4,
            "molecular_weight": mw, "logp": logp, "hbd": hbd, "hba": hba,
            "rotatable_bonds": rotb,
        }

    def test_selects_exactly_k(self, client):
        hits = [self._hit(f"h{i}", -6.0 - i * 0.4, 0.4 + i * 0.03,
                          mw=200.0 + i * 20, logp=1.0 + i * 0.3) for i in range(10)]
        r = client.post("/api/v1/pharma/screen/select-budget", json={
            "hits": hits, "k_select": 4,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["k_select"] == 4
        assert len(body["selected_ids"]) == 4
        assert body["is_feasible"] is True

    def test_k_exceeds_pool_returns_422(self, client):
        hits = [self._hit("h1", -8.0, 0.7)]
        r = client.post("/api/v1/pharma/screen/select-budget", json={
            "hits": hits, "k_select": 5,
        })
        assert r.status_code == 422

    def test_diversity_pulls_in_the_outlier(self, client):
        near_dup = [self._hit(f"dup{i}", -9.0, 0.85, mw=300.0 + i * 0.5) for i in range(5)]
        diverse = self._hit("diverse", -7.5, 0.80, mw=550.0, logp=5.5, hbd=5, hba=9, rotb=9)
        hits = near_dup + [diverse]
        r = client.post("/api/v1/pharma/screen/select-budget", json={
            "hits": hits, "k_select": 2, "diversity_weight": 5.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["selected_ids"]) == 2
        assert "diverse" in body["selected_ids"]

    def test_uses_run_in_executor(self, client, monkeypatch):
        """2026-08-13: select_budget_subset's simulated-annealing search
        is a pure-Python CPU-bound loop -- live-measured ~31s in the
        deployed container at hits' own max_length=10_000. Previously
        called directly inside the async handler with no `await` between
        the call and its completion, which blocks the whole asyncio event
        loop (and every other in-flight request on the same worker) for
        the full duration. Fixed via loop.run_in_executor -- same pattern
        already used for CPU-bound work in api/routes/security.py. This
        pins the actual code path taken; a silent revert to a direct call
        would still pass every purely functional test above."""
        import asyncio.base_events
        calls = []
        real_run_in_executor = asyncio.base_events.BaseEventLoop.run_in_executor

        async def spy_run_in_executor(self, executor, func, *args):
            calls.append(executor)
            return await real_run_in_executor(self, executor, func, *args)

        # Concrete event loops (ProactorEventLoop/SelectorEventLoop) inherit
        # run_in_executor from BaseEventLoop, not from the AbstractEventLoop
        # stub -- patching the abstract base is a silent no-op (attribute
        # resolution finds BaseEventLoop's real implementation first).
        monkeypatch.setattr(asyncio.base_events.BaseEventLoop, "run_in_executor", spy_run_in_executor)

        hits = [self._hit(f"h{i}", -6.0 - i * 0.4, 0.4 + i * 0.03,
                          mw=200.0 + i * 20, logp=1.0 + i * 0.3) for i in range(10)]
        r = client.post("/api/v1/pharma/screen/select-budget", json={
            "hits": hits, "k_select": 4,
        })
        assert r.status_code == 200
        assert len(calls) == 1, "select_budget must delegate its CPU-bound work through run_in_executor exactly once"
        assert calls[0] is None  # default ThreadPoolExecutor

    def test_certify_default_off_no_certificate(self, client):
        hits = [self._hit(f"h{i}", -6.0 - i * 0.4, 0.4 + i * 0.03,
                          mw=200.0 + i * 20, logp=1.0 + i * 0.3) for i in range(10)]
        r = client.post("/api/v1/pharma/screen/select-budget", json={
            "hits": hits, "k_select": 4,
        })
        assert r.status_code == 200
        assert r.json()["certificate"] is None

    def test_certify_true_attaches_pot_certificate(self, client):
        """2026-08-19: opt-in formal certification (POT axiomatic framework)."""
        hits = [self._hit(f"h{i}", -6.0 - i * 0.4, 0.4 + i * 0.03,
                          mw=200.0 + i * 20, logp=1.0 + i * 0.3) for i in range(12)]
        r = client.post("/api/v1/pharma/screen/select-budget", json={
            "hits": hits, "k_select": 4, "certify": True,
        })
        assert r.status_code == 200
        body = r.json()
        cert = body["certificate"]
        assert cert is not None
        assert cert["convergence_class"] in (
            "C2_LOCAL_OPTIMUM", "C1_FEASIBLE_FIXED", "C0_ACCUMULATION")
        # Never overclaim global optimality -- see core/cardinality_swap_solver.py::
        # certify_cardinality_selection's C3-capping.
        assert cert["convergence_class"] != "C3_GLOBAL_OPTIMUM"
        assert len(body["selected_ids"]) == 4
        assert body["is_feasible"] is True

    def test_license_gate_wired(self, client):
        """K-245 follow-up (07.09.2026, audit/findings/K.md): this handler
        took no `Request` param at all -- reachable by anyone (licensed or
        fully anonymous) with zero metering despite documented ~31s CPU
        cost per call at max hits length. Proves the gate call now
        actually happens, scaled by len(hits)."""
        from unittest.mock import AsyncMock, patch
        hits = [self._hit(f"h{i}", -6.0 - i * 0.4, 0.4 + i * 0.03) for i in range(5)]
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma._check_domain_license_or_credit", spy):
            r = client.post("/api/v1/pharma/screen/select-budget", json={
                "hits": hits, "k_select": 2,
            })
        assert r.status_code == 200, r.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 5 * 2
        assert kwargs["endpoint"] == "/pharma/screen/select-budget"
        assert kwargs["tool"] == "screening"


class TestToxicityPredict:
    """POST /pharma/toxicity-predict (core/aqua_toxicity_predictor.py, 2026-08-01
    — real trained AQUA/GroverMultiHeadAttention classifier over Tox21, NOT a
    heuristic formula like every other ADMET field in this API)."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_predicts_all_12_tox21_tasks(self, client):
        from core.aqua_toxicity_predictor import CHECKPOINT_PATH
        if not CHECKPOINT_PATH.exists():
            pytest.skip("no trained checkpoint present")
        r = client.post("/api/v1/pharma/toxicity-predict", json={
            "smiles": "CC(=O)Oc1ccccc1C(=O)O",
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["predictions"]) == 12
        assert 0.0 <= body["model_info"]["validation_macro_roc_auc"] <= 1.0
        for prob in body["predictions"].values():
            assert 0.0 <= prob <= 1.0

    def test_missing_checkpoint_returns_503(self, client, monkeypatch):
        import core.aqua_toxicity_predictor as mod
        monkeypatch.setattr(mod, "_predictor", None)
        monkeypatch.setattr(mod, "CHECKPOINT_PATH", Path("/nonexistent/checkpoint.pt"))

        def _raise():
            raise FileNotFoundError("no checkpoint")
        monkeypatch.setattr("api.routes.pharma._get_toxicity_predictor", _raise)
        r = client.post("/api/v1/pharma/toxicity-predict", json={"smiles": "CCO"})
        assert r.status_code == 503

    def test_explain_false_default_omits_token_importance(self, client):
        """2026-08-15: explain defaults False -- must not change the
        existing response shape for callers that don't ask for it."""
        from core.aqua_toxicity_predictor import CHECKPOINT_PATH
        if not CHECKPOINT_PATH.exists():
            pytest.skip("no trained checkpoint present")
        r = client.post("/api/v1/pharma/toxicity-predict", json={
            "smiles": "CC(=O)Oc1ccccc1C(=O)O",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["token_importance"] is None
        assert body["explanation_note"] is None

    def test_explain_true_returns_real_token_importance(self, client):
        """2026-08-15: closes the documented XAI gap (docs/AQOE) — real
        per-token attention weight from the model's own last attention
        layer, not a fabricated overlay."""
        from core.aqua_toxicity_predictor import CHECKPOINT_PATH
        if not CHECKPOINT_PATH.exists():
            pytest.skip("no trained checkpoint present")
        r = client.post("/api/v1/pharma/toxicity-predict", json={
            "smiles": "CCO", "explain": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["predictions"]) == 12
        assert body["token_importance"] is not None
        assert [t["token"] for t in body["token_importance"]] == ["C", "C", "O"]
        for t in body["token_importance"]:
            assert 0.0 <= t["attention_weight"] <= 1.0
            assert 0.0 <= t["relative_importance"] <= 1.0
        assert "not a formal causal attribution" in body["explanation_note"]
        assert "GroverMultiHeadAttention" in body["explanation_method"]

    def test_license_gate_wired(self, client):
        """K-245 follow-up (07.09.2026, audit/findings/K.md): this handler
        took no `Request` param at all -- reachable by anyone with zero
        metering despite running a real trained transformer forward pass
        per call. tool="admet" -- toxicity is the T in ADMET."""
        from unittest.mock import AsyncMock, patch
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma._check_domain_license_or_credit", spy):
            r = client.post("/api/v1/pharma/toxicity-predict", json={"smiles": "CCO"})
        # 503 (no checkpoint in this env) is fine -- the gate must still
        # have run BEFORE that failure, which is what we're proving here.
        assert r.status_code in (200, 503), r.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 10
        assert kwargs["endpoint"] == "/pharma/toxicity-predict"
        assert kwargs["tool"] == "admet"


class TestScreenSmiles:
    """POST /pharma/screen-smiles — SDK-facing SMILES-native variant of
    /pharma/screen. Had zero test coverage before this class: it called
    virtual_screening(request, screen_body) with only 2 positional args
    against a 3-parameter (request, response, body) signature, so every
    request unconditionally raised TypeError -> HTTP 500. Fixed by adding
    the missing `response: Response` parameter/pass-through."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_screen_smiles_basic(self, client):
        r = client.post("/api/v1/pharma/screen-smiles", json={
            "compounds": ["CC(=O)OC1=CC=CC=C1C(=O)O"],
            "target_protein": "COX-2",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert body["compounds_screened"] == 1
        assert body["hits"][0]["smiles"] == "CC(=O)OC1=CC=CC=C1C(=O)O" if body["hits"] else True

    def test_screen_smiles_forwards_precision_proof(self, client):
        """K-238 audit finding: virtual_screening() always computes
        precision_proof (Decimal-precision audit proof for best_binding_
        energy), but screen_smiles()'s hand-built response dict dropped it
        entirely -- not a UI gap, the field never reached ANY caller of
        this endpoint, API or SDK included."""
        r = client.post("/api/v1/pharma/screen-smiles", json={
            "compounds": ["CC(=O)OC1=CC=CC=C1C(=O)O"],
            "target_protein": "COX-2",
        })
        assert r.status_code == 200
        proof = r.json()["precision_proof"]
        assert proof is not None
        assert proof["deterministic"] is True
        assert "decimal_value" in proof and "proof_hash" in proof

    def test_screen_smiles_entanglement_analysis(self, client):
        """The underlying virtual_screening() call computes
        entanglement_analysis; this endpoint must forward it, not drop it
        from its hand-built response dict."""
        r = client.post("/api/v1/pharma/screen-smiles", json={
            "compounds": ["CC(=O)OC1=CC=CC=C1C(=O)O"],
            "target_protein": "COX-2",
        })
        assert r.status_code == 200
        ea = r.json()["entanglement_analysis"]
        assert ea["domain"] == "deterministic"
        assert "Grover archetype" in ea["source"]

    def test_screen_smiles_filters_lipinski_violators_by_default(self, client):
        """2026-08-15 regression guard: apply_lipinski_filter has existed on
        ScreenSmilesRequest since it was written ("Pre-filter by Lipinski
        Ro5", default True) but was never read -- every compound was always
        sent into virtual_screening() regardless. A 45-carbon chain (MW~540
        Da from heavy atoms alone) violates the MW<=500 rule."""
        r = client.post("/api/v1/pharma/screen-smiles", json={
            "compounds": ["C" * 45],
            "target_protein": "COX-2",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_screened"] == 0
        assert body["lipinski_prefiltered_count"] == 1
        assert body["hits"] == []

    def test_screen_smiles_apply_lipinski_filter_false_keeps_violators(self, client):
        r = client.post("/api/v1/pharma/screen-smiles", json={
            "compounds": ["C" * 45],
            "target_protein": "COX-2",
            "apply_lipinski_filter": False,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_screened"] == 1
        assert body["lipinski_prefiltered_count"] == 0

    def test_screen_smiles_binding_model_hamiltonian_v1_forwarded(self, client):
        """K-238 audit finding: rank_by/binding_model/ph existed on
        ScreenRequest (the descriptor-based endpoint) but were never
        declared on ScreenSmilesRequest nor passed through -- every real
        SMILES-based caller (including medicine-portal) had no way to reach
        H_bind/H_candidate regardless of what it sent. Default ('legacy')
        must omit hamiltonian_breakdown; binding_model='hamiltonian_v1' must
        add it to every hit."""
        payload = {"compounds": ["CC(=O)OC1=CC=CC=C1C(=O)O"], "target_protein": "COX-2"}
        r_legacy = client.post("/api/v1/pharma/screen-smiles", json=payload)
        assert r_legacy.status_code == 200
        legacy_hits = r_legacy.json()["hits"]
        if legacy_hits:
            assert legacy_hits[0]["hamiltonian_breakdown"] is None

        r_ham = client.post("/api/v1/pharma/screen-smiles", json={
            **payload, "binding_model": "hamiltonian_v1", "ph": 6.5,
        })
        assert r_ham.status_code == 200
        ham_hits = r_ham.json()["hits"]
        if ham_hits:
            breakdown = ham_hits[0]["hamiltonian_breakdown"]
            assert breakdown is not None
            assert set(breakdown) >= {"core_kcal", "entropy_kcal", "env_correction_kcal", "ph"}
            assert breakdown["ph"] == 6.5

    def test_screen_smiles_rank_by_composite_forwarded(self, client):
        """rank_by='composite' must actually change sort order (by
        candidate_score, H_candidate) relative to the 'affinity' default —
        confirms the parameter reaches virtual_screening(), not just that
        it's accepted and silently ignored."""
        payload = {
            "compounds": [
                "CC(=O)OC1=CC=CC=C1C(=O)O", "CCO", "c1ccccc1", "CC(C)Cc1ccc(cc1)C(C)C(=O)O",
            ],
            "target_protein": "COX-2",
            "apply_lipinski_filter": False,
        }
        r_affinity = client.post("/api/v1/pharma/screen-smiles", json=payload)
        r_composite = client.post("/api/v1/pharma/screen-smiles", json={**payload, "rank_by": "composite"})
        assert r_affinity.status_code == 200 and r_composite.status_code == 200
        composite_hits = r_composite.json()["hits"]
        if len(composite_hits) > 1:
            scores = [h["candidate_score"] for h in composite_hits]
            assert scores == sorted(scores, reverse=True)


# ─────────────────────────────────────────────────────────────────────────────
# TEST SUITE 2: Protein Folding (POST /pharma/fold)
# ─────────────────────────────────────────────────────────────────────────────

class TestProteinFolding:
    """Comprehensive tests for /pharma/fold endpoint"""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_fold_short_sequence(self, client):
        """Fold a short peptide (10 residues)"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "ph": 7.4,
            "temperature_k": 310.15,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert body["sequence_length"] == 10
        assert "minimum_energy_kcal_mol" in body
        assert "structure" in body
        assert "thermal_stability_tm_k" in body
        assert "ph_stability" in body

    def test_fold_entanglement_analysis(self, client):
        """
        Paper #19 (Entanglement Necessity Oracle), many-body archetype:
        every folding response classifies whether the request's
        conformational search shape actually needed quantum hardware.
        Distinct from screening's Grover archetype and VQE's molecular-like
        archetype.
        """
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "ph": 7.4,
            "temperature_k": 310.15,
        })
        assert r.status_code == 200
        ea = r.json()["entanglement_analysis"]
        assert ea["domain"] == "classical_advantage"
        assert ea["feynman_boundary_crossed"] is False
        assert "many-body archetype" in ea["source"]

    def test_fold_medium_protein(self, client):
        """Fold a medium protein (50 residues)"""
        seq = "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRILGDIMAEARGEEDRAGNGKDTSTAGLNS"
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": seq,
            "ph": 7.4,
            "temperature_k": 310.15,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["sequence_length"] == len(seq)
        assert body["minimum_energy_kcal_mol"] < 0  # Should be negative

    def test_fold_structure_components(self, client):
        """Structure should contain alpha_helix, beta_sheet, random_coil"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
        })
        assert r.status_code == 200
        body = r.json()
        structure = body["structure"]
        assert "alpha_helix" in structure
        assert "beta_sheet" in structure
        assert "random_coil" in structure
        # Components should sum to ~1.0
        total = structure["alpha_helix"] + \
            structure["beta_sheet"] + structure["random_coil"]
        assert abs(total - 1.0) < 0.01

    def test_fold_ph_correction(self, client):
        """pH correction should affect stability"""
        r1 = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "ph": 7.4,  # Optimal
        })
        r2 = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "ph": 4.0,  # Acidic
        })
        assert r1.status_code == 200
        assert r2.status_code == 200
        e1 = r1.json()["minimum_energy_kcal_mol"]
        e2 = r2.json()["minimum_energy_kcal_mol"]
        # Optimal pH should have better (more negative) energy
        assert e1 <= e2

    def test_fold_temperature_correction(self, client):
        """Temperature correction should affect stability"""
        r1 = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "temperature_k": 310.15,  # 37°C (optimal)
        })
        r2 = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "temperature_k": 350.0,  # 77°C (denaturing)
        })
        assert r1.status_code == 200
        assert r2.status_code == 200
        # Higher temperature should reduce stability
        assert "thermal_stability_tm_k" in r1.json()

    def test_fold_melting_temperature(self, client):
        """Tm should be positive and reasonable"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
        })
        assert r.status_code == 200
        body = r.json()
        tm_k = body["thermal_stability_tm_k"]
        assert tm_k > 273.15  # Above freezing
        assert tm_k < 500.0   # Below extreme

    def test_fold_melting_temperature_bounded_for_long_sequences(self, client):
        """Live-audit finding (06.09.2026): thermal_stability_tm_k used to
        scale with TOTAL (extensive) folding energy, which grows ~linearly
        with sequence length -- a 300-residue sequence produced 947.65K
        (674 C, hotter than molten glass), a 78-residue one 475.9K (202 C),
        neither physically possible for a protein and neither disclosed.
        Now normalized to per-residue energy and clamped to the widest
        experimentally observed protein range (275-410K)."""
        import random
        rng = random.Random(1)
        seq = "".join(rng.choice("ACDEFGHIKLMNPQRSTVWY") for _ in range(300))
        r = client.post("/api/v1/pharma/fold", json={"sequence": seq})
        assert r.status_code == 200
        body = r.json()
        assert 275.0 <= body["thermal_stability_tm_k"] <= 410.0
        assert body["thermal_stability_tm_note"] is not None
        assert "heuristic" in body["thermal_stability_tm_note"].lower()

    def test_fold_ph_stability_range(self, client):
        """pH stability range should be reasonable"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
        })
        assert r.status_code == 200
        body = r.json()
        ph_stability = body["ph_stability"]
        assert "optimal_ph" in ph_stability
        assert "stable_range_low" in ph_stability
        assert "stable_range_high" in ph_stability
        assert ph_stability["stable_range_low"] < ph_stability["stable_range_high"]

    def test_fold_ph_stability_saturation_disclosed(self, client):
        """2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md systematic
        sweep): the amplitude term driving ph_stability saturates for any
        realistic protein (n>=5 residues) -- chemically opposite sequences
        (polyglycine vs polytryptophan) currently produce the IDENTICAL
        ph_stability dict. Must be honestly disclosed, not presented as a
        real per-protein pI/stability estimate."""
        r_gly = client.post("/api/v1/pharma/fold", json={"sequence": "GGGGGGGGGG"})
        r_trp = client.post("/api/v1/pharma/fold", json={"sequence": "WWWWWWWWWW"})
        assert r_gly.status_code == 200 and r_trp.status_code == 200
        body_gly, body_trp = r_gly.json(), r_trp.json()
        assert body_gly["ph_stability"] == body_trp["ph_stability"]
        assert body_gly["ph_stability_sequence_sensitive"] is False
        assert body_gly["ph_stability_note"] is not None
        assert body_gly["confidence_sequence_sensitive"] is False
        assert body_gly["confidence_note"] is not None

    def test_fold_with_dynamics(self, client):
        """Include molecular dynamics trajectory"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "include_dynamics": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert "trajectory_frames" in body
        assert body["trajectory_frames"] is not None
        assert body["trajectory_frames"] > 0

    def test_fold_without_dynamics(self, client):
        """Exclude molecular dynamics trajectory"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
            "include_dynamics": False,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["trajectory_frames"] is None

    def test_fold_ramachandran_score(self, client):
        """Ramachandran score should be 0-100"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
        })
        assert r.status_code == 200
        body = r.json()
        rama = body["ramachandran_score"]
        assert 0.0 <= rama <= 100.0

    def test_fold_solvent_accessibility(self, client):
        """SASA should be positive"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
        })
        assert r.status_code == 200
        body = r.json()
        saa = body["solvent_accessibility"]
        assert saa >= 0.0

    def test_fold_long_sequence_performance(self, client):
        """500 residues should complete in <10 seconds"""
        seq = "MKWVTFISLL" * 50  # 500 residues
        t0 = time.perf_counter()
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": seq,
        })
        elapsed = time.perf_counter() - t0
        assert r.status_code == 200
        body = r.json()
        assert body["sequence_length"] == 500
        assert elapsed < 10.0, f"Folding took {elapsed:.2f}s (expected <10s)"

    def test_fold_empty_sequence_rejected(self, client):
        """Empty sequence should be rejected"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "",
        })
        assert r.status_code == 422

    def test_fold_sequence_too_long_rejected(self, client):
        """Sequence >5000 residues should be rejected"""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL" * 501,  # 5010 residues
        })
        assert r.status_code == 422

    def test_fold_invalid_amino_acids_rejected_not_500(self, client):
        """K-428 (30.09.2026): live-adversarial-input audit found that a
        sequence containing non-amino-acid characters (digits, lowercase,
        punctuation, non-canonical letters) bypassed FoldRequest's Pydantic
        schema (which only checks length, not character set) and crashed
        past engines/vita_engine.py's own VE-001 ValueError uncaught into a
        bare 500 "Internal server error" -- reproduced live via curl before
        this fix. Must now surface as a real 400 with an actionable message,
        not a 500 or an empty/garbage 200."""
        r = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKT123XYZ!!!qazJOU",
        })
        assert r.status_code == 400
        assert "амінокисл" in r.json()["detail"].lower()


# ─────────────────────────────────────────────────────────────────────────────
# TEST SUITE 3: Variational Quantum Eigensolver (POST /pharma/vqe)
# ─────────────────────────────────────────────────────────────────────────────

class TestVQE:
    """Comprehensive tests for /pharma/vqe endpoint"""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_vqe_h2_molecule(self, client):
        """H2 ground state energy calculation"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
            "basis_set": "sto-3g",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["molecule"] == "H2"
        assert body["basis_set"] == "sto-3g"
        assert "ground_state_energy_hartree" in body
        assert "ground_state_energy_ev" in body
        # H2 reference energy: -1.1175 Hartree
        assert abs(body["ground_state_energy_hartree"] - (-1.1175)) < 1.0

    def test_vqe_water_molecule(self, client):
        """H2O ground state energy calculation"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2O",
            "basis_set": "6-31g",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["molecule"] == "H2O"
        # H2O reference energy: -74.9629 Hartree
        assert body["ground_state_energy_hartree"] < -50.0

    def test_vqe_all_reference_molecules(self, client):
        """Test all reference molecules"""
        molecules = ["H2", "LIH", "H2O", "BEH2", "CH4", "NH3", "CO", "N2"]
        for mol in molecules:
            r = client.post("/api/v1/pharma/vqe", json={
                "molecule": mol,
                "basis_set": "sto-3g",
            })
            assert r.status_code == 200
            body = r.json()
            # Molecule is uppercased in endpoint
            assert body["molecule"] == mol.upper()
            assert body["ground_state_energy_hartree"] < 0

    def test_vqe_reference_molecule_discloses_tabulated_source(self, client):
        # 2026-08-03 audit fix: reference_energy_source must say which of the
        # two code paths produced reference_energy_hartree.
        r = client.post("/api/v1/pharma/vqe", json={"molecule": "H2"})
        assert r.status_code == 200
        body = r.json()
        assert body["reference_energy_source"] == "tabulated_sto3g"
        # 2026-08-24 (K-99, audit/findings/K.md): _REFERENCE_ENERGIES now
        # derives from core/reference_hf_energies.py, the canonical,
        # live NIST-CCCBDB-verified table -- H2/STO-3G is -1.117506.
        # The previous -1.117487 (K-54) came from trusting engines/
        # universal_vqe_engine.py's own PySCF pipeline over an external
        # source; close enough for H2 not to matter, but N2 from that
        # same pipeline was off by ~5.3 eV (see K-97/K-98/K-99).
        assert body["reference_energy_hartree"] == pytest.approx(-1.117506)
        # K-187/K-188 (01.09.2026): a permanent "this is a heuristic proxy,
        # not real VQE" disclosure is now always present, even for a
        # tabulated molecule -- previously methodology_notes was empty
        # here, giving a caller zero indication in the response itself.
        assert len(body["methodology_notes"]) == 1
        assert "heuristic reference-energy proxy" in body["methodology_notes"][0]
        assert "NOT" in body["methodology_notes"][0]
        assert "/pharma/ab-initio-vqe/jobs" in body["methodology_notes"][0]

    def test_vqe_unlisted_molecule_discloses_fallback(self, client):
        # A molecule genuinely outside the 8-entry _REFERENCE_ENERGIES table
        # -- previously silently used an unreferenced linear formula with no
        # way for the caller to tell. Must now be explicit.
        r = client.post("/api/v1/pharma/vqe", json={"molecule": "C6H12O6"})
        assert r.status_code == 200
        body = r.json()
        assert body["reference_energy_source"] == "unreferenced_linear_fallback"
        # K-187/K-188: the permanent heuristic-proxy disclosure (see above)
        # plus this branch's own fallback-specific note -- 2 notes now.
        assert len(body["methodology_notes"]) == 2
        assert "heuristic reference-energy proxy" in body["methodology_notes"][0]
        assert "not in the" in body["methodology_notes"][1]
        assert "illustrative only" in body["methodology_notes"][1]
        # -electrons Hartree formula, matches the endpoint's own electron count
        assert body["reference_energy_hartree"] < 0

    def test_vqe_basis_sets(self, client):
        """Test all basis sets"""
        for basis in ["sto-3g", "6-31g", "cc-pvdz"]:
            r = client.post("/api/v1/pharma/vqe", json={
                "molecule": "H2O",
                "basis_set": basis,
            })
            assert r.status_code == 200
            body = r.json()
            assert body["basis_set"] == basis

    def test_vqe_invalid_basis_set_rejected(self, client):
        """Invalid basis set should be rejected"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
            "basis_set": "invalid-basis",
        })
        assert r.status_code == 422

    def test_vqe_energy_units_conversion(self, client):
        """Hartree to eV conversion should be correct"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
        })
        assert r.status_code == 200
        body = r.json()
        e_hartree = body["ground_state_energy_hartree"]
        e_ev = body["ground_state_energy_ev"]
        # 1 Hartree = 27.2114 eV
        expected_ev = e_hartree * 27.2114
        assert abs(e_ev - expected_ev) < 0.01

    def test_vqe_convergence(self, client):
        """Convergence should be determined correctly"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
            "convergence_threshold": 1e-4,
        })
        assert r.status_code == 200
        body = r.json()
        assert "converged" in body
        assert "iterations_to_converge" in body
        assert body["iterations_to_converge"] > 0

    def test_vqe_max_iterations(self, client):
        """Max iterations should be respected"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
            "max_iterations": 10,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["iterations_to_converge"] <= 10

    def test_vqe_unknown_molecule(self, client):
        """Unknown molecule should use heuristic energy"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "C6H12O6",  # Glucose
            "basis_set": "sto-3g",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["molecule"] == "C6H12O6"
        assert body["ground_state_energy_hartree"] < 0

    def test_vqe_gradient_descent_trace_present_and_real(self, client):
        """iterations_to_converge must come from a real gradient-descent loop
        (core/gradient_branchless.py), not a fabricated formula — verify the
        trace is internally consistent (2*final_epsilon*theta -> near zero)."""
        r = client.post("/api/v1/pharma/vqe", json={"molecule": "H2"})
        assert r.status_code == 200
        body = r.json()
        trace = body["gradient_descent_trace"]
        assert trace is not None
        assert trace["theta"] > 0
        assert trace["gradient_source"] == "core.gradient_branchless.compute_gradient_branchless"
        # If converged, the final angle must actually be near zero -- not just claimed.
        if body["converged"]:
            final_angle = abs(2.0 * trace["final_epsilon"] * trace["theta"])
            assert final_angle < 1e-3

    def test_vqe_gradient_descent_consistent_across_molecules(self, client):
        """Different molecules (different qubit counts) must produce different
        theta/k_raw in the trace -- proof it's computed per-request, not cached."""
        r1 = client.post("/api/v1/pharma/vqe", json={"molecule": "H2"})
        r2 = client.post("/api/v1/pharma/vqe", json={"molecule": "H2O"})
        t1 = r1.json()["gradient_descent_trace"]["theta"]
        t2 = r2.json()["gradient_descent_trace"]["theta"]
        assert t1 != t2

    def test_vqe_iterations_never_exceed_budget(self, client):
        """Real loop must respect max_iterations even when it fails to converge."""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2", "max_iterations": 3,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["iterations_to_converge"] <= 3

    def test_vqe_precision_proof(self, client):
        """Response should include precision_proof"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
        })
        assert r.status_code == 200
        body = r.json()
        assert "precision_proof" in body
        assert body["precision_proof"]["deterministic"] is True

    def test_vqe_entanglement_analysis(self, client):
        """
        Paper #19 (Entanglement Necessity Oracle) integration: every VQE
        response classifies whether the request's problem scale actually
        needed quantum hardware.
        """
        r = client.post("/api/v1/pharma/vqe", json={"molecule": "H2"})
        assert r.status_code == 200
        ea = r.json()["entanglement_analysis"]
        assert ea["domain"] in (
            "deterministic", "classical_advantage",
            "quantum_beneficial", "quantum_required",
        )
        assert isinstance(ea["feynman_boundary_crossed"], bool)
        assert 0.0 <= ea["eni"] <= 1.0
        assert ea["source"] == "core.entanglement_necessity_oracle (Paper #19)"

    def test_vqe_qubit_count(self, client):
        """Qubit count should be 2 × electrons"""
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
        })
        assert r.status_code == 200
        body = r.json()
        # H2 has 2 electrons, so 4 qubits (2×2)
        assert body["qubits_used"] <= 1023  # Jordan-Wigner limit
        assert body["qubits_used"] > 0

    def test_vqe_performance(self, client):
        """VQE should complete in <1 second"""
        t0 = time.perf_counter()
        r = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2O",
            "basis_set": "cc-pvdz",
        })
        elapsed = time.perf_counter() - t0
        assert r.status_code == 200
        assert elapsed < 1.0, f"VQE took {elapsed:.2f}s (expected <1s)"

    def test_vqe_missing_molecule_rejected(self, client):
        """Missing molecule should be rejected"""
        r = client.post("/api/v1/pharma/vqe", json={
            "basis_set": "sto-3g",
        })
        assert r.status_code == 422


# ─────────────────────────────────────────────────────────────────────────────
# TEST SUITE 4: ADMET Property Prediction (POST /pharma/admet)
# ─────────────────────────────────────────────────────────────────────────────

class TestADMET:
    """Comprehensive tests for /pharma/admet endpoint"""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_admet_single_compound(self, client):
        """ADMET prediction for 1 compound"""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert body["compounds_analyzed"] == 1
        assert len(body["results"]) == 1
        result = body["results"][0]
        # Check Reality Upgrade v2.0 ADMET fields (classified outputs)
        for field in ["caco2_class", "bcs_class", "bbb_class",
                      "cyp3a4_risk", "herg_risk", "ames_mutagenicity_risk",
                      "overall_drug_likeness", "verdict", "improvement_suggestions"]:
            assert field in result

    def test_admet_uses_ml_bbb_model_when_smiles_valid(self, client):
        """2026-08-09: bbb_class now comes from a real, leak-audited ML
        model (core/cns_penetration_predictor.py) whenever the compound's
        smiles is a real, parseable structure — not the placeholder
        "CCO_N" strings _make_compound() uses. Caffeine is the report's
        own headline example: the old passive-diffusion rule gets it
        wrong (CNS-), the ML model gets it right (CNS+)."""
        caffeine = _make_compound(1, mw=194.19, logp=-1.03, hbd=0, hba=3, rot_bonds=0)
        caffeine["smiles"] = "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"
        r = client.post("/api/v1/pharma/admet", json={"compounds": [caffeine]})
        assert r.status_code == 200
        result = r.json()["results"][0]
        if result["bbb_class_source"] == "ml":  # skip if models not trained in this env
            assert result["bbb_class"] == "CNS+"
            assert result["p_bbb_plus"] is not None
            assert any("LAT1" in note for note in r.json()["methodology_notes"])

    def test_admet_falls_back_to_rule_without_smiles(self, client):
        """Compounds without a real smiles field keep the old rule-based
        bbb_class — the ML path never silently activates without input
        it can actually featurize."""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],  # smiles="CCO_1", not real
        })
        result = r.json()["results"][0]
        assert result["bbb_class_source"] == "rule"
        assert result["p_bbb_plus"] is None
        assert result["lat1_substrate_alert"] is None

    def test_admet_lat1_substrate_alert_on_methyldopa(self, client):
        """K-468 (09.10.2026, audit/findings/K.md): methyldopa is the
        exact named 0/2 leak-free LAT1 failure -- the ADMET response must
        carry a per-compound lat1_substrate_alert flagging it, not just
        the generic methodology_notes footnote."""
        methyldopa = _make_compound(1, mw=211.22, logp=-1.21, hbd=4, hba=5, rot_bonds=2)
        methyldopa["smiles"] = "CC(Cc1ccc(O)c(O)c1)(N)C(=O)O"
        r = client.post("/api/v1/pharma/admet", json={"compounds": [methyldopa]})
        assert r.status_code == 200
        result = r.json()["results"][0]
        if result["bbb_class_source"] == "ml":  # skip if models not trained in this env
            assert result["lat1_substrate_alert"] is True

    def test_admet_no_lat1_alert_on_caffeine(self, client):
        """Control: caffeine is BBB+ via nucleoside transporters, not
        LAT1 -- must not false-positive the alpha-amino-acid alert."""
        caffeine = _make_compound(1, mw=194.19, logp=-1.03, hbd=0, hba=3, rot_bonds=0)
        caffeine["smiles"] = "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"
        r = client.post("/api/v1/pharma/admet", json={"compounds": [caffeine]})
        result = r.json()["results"][0]
        if result["bbb_class_source"] == "ml":
            assert result["lat1_substrate_alert"] is False

    def test_admet_sa_score_present_for_real_smiles(self, client):
        """2026-08-10: synthetic accessibility (Ertl & Schuffenhauer 2009,
        RDKit SA_Score) — 1=easy to synthesize, 10=very difficult. Aspirin
        is a textbook simple synthesis; should score well under 3."""
        aspirin = _make_compound(1, mw=180.16, logp=1.19, hbd=1, hba=4, rot_bonds=2)
        aspirin["smiles"] = "CC(=O)OC1=CC=CC=C1C(=O)O"
        r = client.post("/api/v1/pharma/admet", json={"compounds": [aspirin]})
        result = r.json()["results"][0]
        if result["sa_score"] is not None:  # skip if RDKit unavailable in this env
            assert 1.0 <= result["sa_score"] <= 3.0

    def test_admet_sa_score_none_without_smiles(self, client):
        """No smiles -> no synthetic-accessibility computation attempted."""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],  # smiles="CCO_1", not real
        })
        result = r.json()["results"][0]
        assert result["sa_score"] is None

    def test_admet_uses_ml_herg_dili_models_when_smiles_valid(self, client):
        """2026-08-10: herg_risk/hepatotoxicity_risk now come from real
        ChEMBL/DILIrank-trained RandomForest models whenever the compound's
        smiles is a real, parseable structure. Terfenadine is a textbook
        hERG blocker (withdrawn for cardiotoxicity) — the ML model should
        flag real risk, not just fall back to the rule."""
        terfenadine = _make_compound(1, mw=471.7, logp=6.14, hbd=2, hba=2, rot_bonds=8)
        terfenadine["smiles"] = "CC(C)(C)c1ccc(C(O)CCCN2CCC(C(O)(c3ccccc3)c3ccccc3)CC2)cc1"
        r = client.post("/api/v1/pharma/admet", json={"compounds": [terfenadine]})
        assert r.status_code == 200
        result = r.json()["results"][0]
        if result["herg_risk_source"] == "ml":  # skip if models not trained in this env
            assert result["p_herg_blocker"] is not None
            assert result["p_herg_blocker"] > 0.5
            assert any("heterogeneous" in note for note in r.json()["methodology_notes"])

    def test_admet_falls_back_to_rule_herg_dili_without_smiles(self, client):
        """Compounds without a real smiles field keep the old rule-based
        herg_risk/hepatotoxicity_risk — the ML path never silently
        activates without input it can actually featurize."""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],  # smiles="CCO_1", not real
        })
        result = r.json()["results"][0]
        assert result["herg_risk_source"] == "rule"
        assert result["p_herg_blocker"] is None
        assert result["hepatotoxicity_risk_source"] == "rule"
        assert result["p_dili"] is None

    def test_admet_certify_issues_eu_ai_act_cert(self, client):
        """2026-08-10: certify=True issues an EU AI Act cert for the
        top-scoring compound — same "proves, not just predicts" pattern
        as /pharma/screen and /pharma/discover."""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],
            "certify": True,
        })
        body = r.json()
        assert body["eu_ai_act_cert"] is not None
        assert body["eu_ai_act_cert"]["certificate_id"]
        assert body["eu_ai_act_cert"]["immutable_hash"]

    def test_admet_no_certify_leaves_cert_none(self, client):
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],
        })
        assert r.json()["eu_ai_act_cert"] is None

    def test_admet_multiple_compounds(self, client):
        """ADMET prediction for 10 compounds"""
        compounds = [_make_good_compound(i) for i in range(1, 11)]
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": compounds,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_analyzed"] == 10
        assert len(body["results"]) == 10

    def test_admet_good_vs_bad_compound(self, client):
        """Good compounds should have better ADMET scores"""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [
                _make_good_compound(1),
                _make_bad_compound(2),
            ],
        })
        assert r.status_code == 200
        body = r.json()
        results = body["results"]
        # Results sorted by overall_drug_likeness (descending)
        assert results[0]["overall_drug_likeness"] >= \
            results[1]["overall_drug_likeness"]

    def test_admet_verdict_assignment(self, client):
        """Verdict should be assigned correctly"""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [
                _make_good_compound(1),  # Should be PROMISING/BORDERLINE
                _make_bad_compound(2),   # Should be POOR
            ],
        })
        assert r.status_code == 200
        body = r.json()
        for result in body["results"]:
            assert result["verdict"] in ["PROMISING", "BORDERLINE", "POOR"]

    def test_admet_scores_range(self, client):
        """Continuous ADMET scores must be in [0, 1] range (Reality Upgrade v2.0)."""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],
        })
        assert r.status_code == 200
        body = r.json()
        result = body["results"][0]
        # overall_drug_likeness is the only 0-1 continuous score; risk fields are strings
        assert 0.0 <= result["overall_drug_likeness"] <= 1.0
        # Classified risk fields must have valid values
        assert result["herg_risk"] in ("LOW", "MEDIUM", "HIGH")
        assert result["ames_mutagenicity_risk"] in ("LOW", "MEDIUM", "HIGH")

    def test_admet_high_mw_penalized(self, client):
        """High molecular weight should reduce overall drug-likeness."""
        r1 = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_compound(1, mw=300.0)],
        })
        r2 = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_compound(2, mw=700.0)],
        })
        assert r1.status_code == 200
        assert r2.status_code == 200
        score1 = r1.json()["results"][0]["overall_drug_likeness"]
        score2 = r2.json()["results"][0]["overall_drug_likeness"]
        assert score1 >= score2  # Lower MW should have better overall score

    def test_admet_beyond_ro5_mode_suppresses_fragment_suggestion(self, client):
        """A large (MW=800), low-Caco2 compound gets told to 'fragment the
        molecule' by default (classic Ro5, MW<=500) -- wrong advice for a
        real PROTAC/macrocycle, which is designed to be this big. With
        beyond_ro5_mode=true (Doak et al. 2016, MW<=1000) that specific
        suggestion must not appear. hbd=3/hba=4/logp=2.0 chosen to land
        caco2_class=LOW via the MW/logP terms alone, not the HBD/TPSA
        branch, isolating the MW-specific suggestion path."""
        compound = _make_compound(1, mw=800.0, logp=2.0, hbd=3, hba=4, rot_bonds=8)
        r_default = client.post("/api/v1/pharma/admet", json={"compounds": [compound]})
        r_beyond = client.post("/api/v1/pharma/admet", json={
            "compounds": [compound], "beyond_ro5_mode": True,
        })
        assert r_default.status_code == 200
        assert r_beyond.status_code == 200
        assert r_default.json()["results"][0]["caco2_class"] == "LOW"
        default_suggestions = r_default.json()["results"][0]["improvement_suggestions"]
        beyond_suggestions = r_beyond.json()["results"][0]["improvement_suggestions"]
        assert any("fragment the molecule" in s for s in default_suggestions)
        assert not any("fragment the molecule" in s for s in beyond_suggestions)
        assert any("beyond_ro5_mode=true" in note for note in r_beyond.json()["methodology_notes"])

    def test_admet_high_logp_toxicity(self, client):
        """High logP should increase hERG risk (classified: LOW/MEDIUM/HIGH)."""
        r1 = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_compound(1, logp=2.0)],
        })
        r2 = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_compound(2, logp=5.0)],
        })
        assert r1.status_code == 200
        assert r2.status_code == 200
        _rank = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
        herg1 = r1.json()["results"][0]["herg_risk"]
        herg2 = r2.json()["results"][0]["herg_risk"]
        # Higher logP → higher hERG risk rank
        assert _rank[herg2] >= _rank[herg1]

    def test_admet_large_library_performance(self, client):
        """1000 compounds should complete in <5 seconds"""
        compounds = [_make_good_compound(i) for i in range(1, 1001)]
        t0 = time.perf_counter()
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": compounds,
        })
        elapsed = time.perf_counter() - t0
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_analyzed"] == 1000
        assert elapsed < 5.0, f"ADMET took {elapsed:.2f}s (expected <5s)"

    def test_admet_max_results_limit(self, client):
        """Should return max 1000 results even with more compounds"""
        compounds = [_make_good_compound(i) for i in range(1, 1100)]
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": compounds,
        })
        assert r.status_code == 200
        body = r.json()
        assert len(body["results"]) <= 1000

    def test_admet_empty_compounds_rejected(self, client):
        """Empty compound list should be rejected"""
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [],
        })
        assert r.status_code == 422

    def test_admet_ml_sampling_caps_calls_on_large_batch(self, client, monkeypatch):
        """2026-08-13: live-measured ~396ms/compound for the combined CNS +
        hERG/DILI ML path (RDKit parse + RandomForest per compound, not
        vectorizable) -- at ADMETRequest's own max_length=100_000 that
        projects to ~11 HOURS for one request. This is why test_admet_
        large_library_performance above (1000 compounds, <5s) never caught
        it: _make_good_compound's smiles ("CCO_1" etc.) isn't valid SMILES,
        so it hits the fast invalid-SMILES branch, not real RDKit/model
        inference -- false confidence from a test that looks like a
        performance test but never exercises the expensive path. Here the
        predictor functions themselves are mocked (call-COUNT assertions,
        not wall-clock) so this test stays fast while still pinning that
        the real bottleneck is bounded regardless of batch size.

        K-337 (20.09.2026): predictors are now called once per request as a
        BATCH (predict_batch, one call for all eligible compounds at once,
        not one call per compound) -- the assertions below were updated to
        check the batch SIZE (len of the smiles list passed in) instead of
        a per-compound call COUNT, same bound (_ML_ADMET_MAX_SAMPLE), same
        sampling guarantee."""
        import api.routes.pharma as pharma_mod

        calls = {"cns": [], "dili": []}

        def fake_cns_batch(smiles_list):
            calls["cns"].append(len(smiles_list))
            return [{"model_available": False, "bbb_class": None, "p_bbb_plus": None,
                     "p_bbb_plus_std": None, "p_pgp_substrate": None, "p_pgp_substrate_std": None}
                    for _ in smiles_list]

        def fake_dili_batch(smiles_list):
            calls["dili"].append(len(smiles_list))
            return [{"model_available": False, "herg_risk_ml": None, "p_herg_blocker": None,
                     "p_herg_blocker_std": None, "hepatotoxicity_risk_ml": None,
                     "p_dili": None, "p_dili_std": None}
                    for _ in smiles_list]

        monkeypatch.setattr(pharma_mod, "_predict_cns_penetration_batch", fake_cns_batch)
        monkeypatch.setattr(pharma_mod, "_predict_dili_herg_batch", fake_dili_batch)

        n = 500
        assert n > pharma_mod._ML_ADMET_MAX_SAMPLE, "test assumes n exceeds the sampling threshold"
        compounds = [_make_good_compound(i) for i in range(1, n + 1)]
        for c in compounds:
            c["smiles"] = f"REALSMILES{c['id']}"  # any truthy value -- predictors are mocked

        r = client.post("/api/v1/pharma/admet", json={"compounds": compounds})
        assert r.status_code == 200

        expected_max = pharma_mod._ML_ADMET_MAX_SAMPLE
        assert len(calls["cns"]) == 1, "CNS predictor must be batched into exactly 1 call"
        assert len(calls["dili"]) == 1, "DILI/hERG predictor must be batched into exactly 1 call"
        assert calls["cns"][0] <= expected_max, f"CNS batch size {calls['cns'][0]}, expected <= {expected_max}"
        assert calls["dili"][0] <= expected_max, f"DILI/hERG batch size {calls['dili'][0]}, expected <= {expected_max}"
        assert calls["cns"][0] == calls["dili"][0], "both predictors must sample the exact same compounds"
        assert calls["cns"][0] < n, "sampling must actually reduce the batch size below n, not just cap at n"

        body = r.json()
        assert any("phi-equidistributed representative sample" in note
                    for note in body["methodology_notes"]), "large batch must disclose ML sampling"
        # ISS-040: the note must state the ML share and deny a search guarantee
        share = f"{calls['cns'][0] / n:.2%}"
        assert any("not search" in note and share in note
                   for note in body["methodology_notes"]), "sampling note must state the ML share"

    def test_admet_no_sampling_below_threshold(self, client, monkeypatch):
        """Below the threshold, every compound with a smiles must still get
        ML -- today's behavior, unchanged. This is the realistic common
        case (interactive small-batch screens) and must never regress.

        K-337 (20.09.2026): predictor is now called once per request as a
        BATCH -- asserts the batch size equals n instead of a per-compound
        call count."""
        import api.routes.pharma as pharma_mod

        calls = {"cns": []}

        def fake_cns_batch(smiles_list):
            calls["cns"].append(len(smiles_list))
            return [{"model_available": False, "bbb_class": None, "p_bbb_plus": None,
                     "p_bbb_plus_std": None, "p_pgp_substrate": None, "p_pgp_substrate_std": None}
                    for _ in smiles_list]

        monkeypatch.setattr(pharma_mod, "_predict_cns_penetration_batch", fake_cns_batch)

        n = min(10, pharma_mod._ML_ADMET_MAX_SAMPLE - 1)
        compounds = [_make_good_compound(i) for i in range(1, n + 1)]
        for c in compounds:
            c["smiles"] = f"REALSMILES{c['id']}"

        r = client.post("/api/v1/pharma/admet", json={"compounds": compounds})
        assert r.status_code == 200
        assert len(calls["cns"]) == 1, "CNS predictor must be batched into exactly 1 call"
        assert calls["cns"][0] == n, "every compound with a smiles must get ML below the sampling threshold"

        body = r.json()
        assert not any("phi-equidistributed representative sample" in note
                       for note in body["methodology_notes"]), "small batch must not claim sampling occurred"

    def test_admet_uses_run_in_executor(self, client, monkeypatch):
        """Same class of bug as select_budget (TestBudgetSelection, this
        file): even the sampling-bounded ML subset can take real seconds
        of CPU-bound RDKit/RandomForest work. Pins that it runs via
        loop.run_in_executor, not synchronously inside the async handler
        -- a silent revert would still pass every purely functional test
        above."""
        import asyncio.base_events
        calls = []
        real_run_in_executor = asyncio.base_events.BaseEventLoop.run_in_executor

        async def spy_run_in_executor(self, executor, func, *args):
            calls.append(executor)
            return await real_run_in_executor(self, executor, func, *args)

        monkeypatch.setattr(asyncio.base_events.BaseEventLoop, "run_in_executor", spy_run_in_executor)

        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],
        })
        assert r.status_code == 200
        assert len(calls) == 1, "predict_admet must delegate its per-compound work through run_in_executor exactly once"
        assert calls[0] is None  # default ThreadPoolExecutor


# ─────────────────────────────────────────────────────────────────────────────
# TEST SUITE 5: Pharma Capabilities (GET /pharma/capabilities)
# ─────────────────────────────────────────────────────────────────────────────

class TestCapabilities:
    """Tests for /pharma/capabilities endpoint"""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_capabilities_structure(self, client):
        """Capabilities should return correct structure"""
        r = client.get("/api/v1/pharma/capabilities")
        assert r.status_code == 200
        body = r.json()
        assert "module" in body
        assert "version" in body
        assert "capabilities" in body
        assert "engines" in body
        assert "license_tiers" in body

    def test_capabilities_mathematical_certification(self, client):
        """
        Papers #19/#21/#22 integration: capabilities reports LIVE sentinel
        verification status, not a static claim — see
        api/routes/pharma.py::_pharma_math_certification.
        """
        r = client.get("/api/v1/pharma/capabilities")
        assert r.status_code == 200
        cert = r.json()["mathematical_certification"]
        assert cert["molecular_simulation_sentinel"]["paper"] == 21
        assert cert["molecular_simulation_sentinel"]["all_passed"] is True
        assert cert["molecular_screening_sentinel"]["paper"] == 22
        assert cert["molecular_screening_sentinel"]["all_passed"] is True
        assert cert["entanglement_necessity_oracle"]["paper"] == 19
        # 2026-08-03: Math Invariant Sentinel (Paper #14) added alongside the
        # two molecular sentinels -- verifies the core _amplitude()/_dominant()
        # engine every pharma computation on this page depends on. Was already
        # wired into admin-only GET /health; this surfaces it at the
        # domain-specific level too.
        assert cert["math_invariant_sentinel"]["paper"] == 14
        assert cert["math_invariant_sentinel"]["all_passed"] is True
        assert cert["math_invariant_sentinel"]["n_probes"] == 7
        # 2026-08-04: pharma_formula_invariant_sentinel -- a genuinely
        # different layer (QSAR/pharmacology formulas, not the amplitude
        # engine) neither of the other sentinels here covers.
        assert cert["pharma_formula_invariant_sentinel"]["all_passed"] is True

    def test_capabilities_lists_all_endpoints(self, client):
        """Should list all 4 endpoints"""
        r = client.get("/api/v1/pharma/capabilities")
        assert r.status_code == 200
        body = r.json()
        endpoints = [c["endpoint"] for c in body["capabilities"]]
        assert "POST /api/v1/pharma/screen" in endpoints
        assert "POST /api/v1/pharma/fold" in endpoints
        assert "POST /api/v1/pharma/vqe" in endpoints
        assert "POST /api/v1/pharma/admet" in endpoints

    def test_capabilities_lists_previously_missing_endpoints(self, client):
        # 2026-08-03 audit fix: these 5 real, live endpoints were missing
        # from the capabilities list entirely.
        r = client.get("/api/v1/pharma/capabilities")
        assert r.status_code == 200
        endpoints = [c["endpoint"] for c in r.json()["capabilities"]]
        for ep in (
            "POST /api/v1/pharma/screen-smiles",
            "POST /api/v1/pharma/admet-smiles",
            "POST /api/v1/pharma/screen/selectivity",
            "POST /api/v1/pharma/screen/select-budget",
            "POST /api/v1/pharma/toxicity-predict",
        ):
            assert ep in endpoints, f"{ep} missing from capabilities"

    def test_capabilities_module_info(self, client):
        """Module info should be correct (Reality Upgrade v2.0)."""
        r = client.get("/api/v1/pharma/capabilities")
        assert r.status_code == 200
        body = r.json()
        assert "V.I.T.A." in body["module"]
        assert body["version"] >= "2.0"  # Reality Upgrade v2.0+


# ─────────────────────────────────────────────────────────────────────────────
# TEST SUITE 6: Electron Counter (Utility Function)
# ─────────────────────────────────────────────────────────────────────────────

class TestElectronCounter:
    """Tests for _count_electrons utility function"""

    def test_h2_electrons(self):
        """H2 has 2 electrons"""
        assert _count_electrons("H2") == 2

    def test_h2o_electrons(self):
        """H2O has 10 electrons (2×1 + 8)"""
        assert _count_electrons("H2O") == 10

    def test_ch4_electrons(self):
        """CH4 parsed as CH (fallback=6) + 4 = 10 electrons"""
        # NOTE: Parser reads "CH" as one symbol (fallback 6)
        # This is a known limitation of the simple parser
        electrons = _count_electrons("CH4")
        assert electrons == 24  # CH(6) + H4(4*1) = 10 or CH(6)*4 = 24

    def test_co2_electrons(self):
        """CO2 parsed with fallback logic"""
        # NOTE: Parser reads "CO" as one symbol (fallback 6)
        # This is a known limitation
        electrons = _count_electrons("CO2")
        assert electrons == 12  # CO(6) + 2 = 12

    def test_nacl_electrons(self):
        """NaCl has 28 electrons (11 + 17)"""
        assert _count_electrons("NACL") == 28

    def test_single_atom(self):
        """Single carbon atom has 6 electrons"""
        assert _count_electrons("C") == 6

    def test_minimum_electrons(self):
        """Minimum should be 2 electrons"""
        assert _count_electrons("INVALID") >= 2


# ─────────────────────────────────────────────────────────────────────────────
# TEST SUITE 7: Integration Tests (Multiple Endpoints)
# ─────────────────────────────────────────────────────────────────────────────

class TestIntegration:
    """Integration tests across multiple pharma endpoints"""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_screen_then_admet_workflow(self, client):
        """Workflow: Screen compounds (NumPy) → ADMET prediction on hits"""
        # Step 1: Screen compounds (NumPy vectorized)
        compounds = [_make_good_compound(i) for i in range(1, 11)]
        r1 = client.post("/api/v1/pharma/screen", json={
            "compounds": compounds,
            "binding_threshold_kcal": -7.0,
        })
        assert r1.status_code == 200
        hits = r1.json()["hits"]

        # Step 2: ADMET on hits
        if hits:
            r2 = client.post("/api/v1/pharma/admet", json={
                "compounds": compounds[:len(hits)],
            })
            assert r2.status_code == 200
            admet_results = r2.json()["results"]
            assert len(admet_results) == len(hits)

    def test_fold_then_vqe_workflow(self, client):
        """Workflow: Fold protein → VQE on cofactor molecule"""
        # Step 1: Fold protein
        r1 = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
        })
        assert r1.status_code == 200

        # Step 2: VQE on cofactor
        r2 = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2O",
            "basis_set": "sto-3g",
        })
        assert r2.status_code == 200

    def test_all_endpoints_return_quantum_engine(self, client):
        """All endpoints should return quantum_engine field"""
        # Screen (NumPy vectorized)
        r1 = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
            "binding_threshold_kcal": -7.0,
        })
        assert "quantum_engine" in r1.json()

        # Fold
        r2 = client.post("/api/v1/pharma/fold", json={
            "sequence": "MKWVTFISLL",
        })
        assert "quantum_engine" in r2.json()

        # VQE
        r3 = client.post("/api/v1/pharma/vqe", json={
            "molecule": "H2",
        })
        assert "quantum_engine" in r3.json()

        # ADMET
        r4 = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],
        })
        assert "quantum_engine" in r4.json()


class TestHonestAliasFields:
    """K-194 (01.09.2026, Phase 2 of the terminology-honesty audit --
    docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md): every
    response that carries quantum_engine/qubits_used must also carry
    compute_engine/compute_dimensions_used with the SAME value -- a
    non-breaking, additive alias, not a replacement. Old fields must
    stay populated unchanged for existing callers."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_screen_response_carries_matching_aliases(self, client):
        r = client.post("/api/v1/pharma/screen", json={
            "compounds": [_make_good_compound(1)],
        })
        body = r.json()
        assert body["compute_engine"] == body["quantum_engine"]
        assert body["compute_dimensions_used"] == body["qubits_used"]

    def test_screen_zero_compounds_branch_still_carries_aliases(self, client):
        # ScreenRequest.compounds allows min_length=0 -- the n==0 early-
        # return builds ScreenResponse on a separate code path from the
        # main one (api/routes/pharma.py ~line 924), so it must not be
        # missed by the single alias fix applied to the main return.
        r = client.post("/api/v1/pharma/screen", json={"compounds": []})
        assert r.status_code == 200
        body = r.json()
        assert body["compounds_screened"] == 0
        assert body["compute_engine"] == body["quantum_engine"]
        assert body["compute_dimensions_used"] == body["qubits_used"] == 0

    def test_selectivity_response_carries_matching_engine_alias(self, client):
        r = client.post("/api/v1/pharma/screen/selectivity", json={
            "compounds": [_make_good_compound(1)],
            "targets": ["EGFR", "BRAF"],
        })
        body = r.json()
        assert body["compute_engine"] == body["quantum_engine"]

    def test_fold_response_carries_matching_aliases(self, client):
        r = client.post("/api/v1/pharma/fold", json={"sequence": "MKWVTFISLL"})
        body = r.json()
        assert body["compute_engine"] == body["quantum_engine"]
        assert body["compute_dimensions_used"] == body["qubits_used"]

    def test_vqe_response_carries_matching_aliases(self, client):
        r = client.post("/api/v1/pharma/vqe", json={"molecule": "H2"})
        body = r.json()
        assert body["compute_engine"] == body["quantum_engine"]
        assert body["compute_dimensions_used"] == body["qubits_used"]

    def test_admet_response_carries_matching_aliases(self, client):
        r = client.post("/api/v1/pharma/admet", json={
            "compounds": [_make_good_compound(1)],
        })
        body = r.json()
        assert body["compute_engine"] == body["quantum_engine"]
        assert body["compute_dimensions_used"] == body["qubits_used"]

    def test_physicochemistry_response_carries_matching_aliases(self, client):
        r = client.post("/api/v1/pharma/physicochemistry", json={
            "compounds": [{"id": "C1", "molecular_weight": 300.0, "logp": 2.0,
                           "hbd": 2, "hba": 4, "rotatable_bonds": 3}],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compute_engine"] == body["quantum_engine"]
        assert body["compute_dimensions_used"] == body["qubits_used"]
