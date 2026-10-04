# -*- coding: utf-8 -*-
"""Unit tests — Pharma Drug Discovery Pipeline"""
import os, sys, math, pytest
from pathlib import Path
from unittest.mock import patch, AsyncMock
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from api.routes.pharma_discovery import (
    run_discovery_pipeline, _lipinski_score, _veber_score,
    _binding_affinity_score, _admet_score, _precognition_sample,
    _generate_compound_library, _score_compound_library,
    _precognition_sample_size, _fetch_and_rank_by_target_similarity,
)


class TestLipinski:
    def test_fully_compliant(self):
        assert _lipinski_score(350, 2.5, 3, 6) == 1.0

    def test_all_violated(self):
        assert _lipinski_score(600, 6, 6, 11) == 0.0

    def test_one_violation(self):
        assert _lipinski_score(550, 2.5, 3, 6) == pytest.approx(0.75)


class TestVeber:
    def test_compliant(self):
        assert _veber_score(5, 80.0) == 1.0

    def test_violated(self):
        assert _veber_score(12, 150.0) == 0.5


class TestBindingAffinity:
    def test_optimal_compound(self):
        score = _binding_affinity_score(350.0, 2.5, 0.9)
        assert score > 0.7

    def test_poor_compound(self):
        score = _binding_affinity_score(800.0, 7.0, 0.5)
        assert score < 0.5

    def test_amplitude_scales_score(self):
        s1 = _binding_affinity_score(350.0, 2.5, 0.5)
        s2 = _binding_affinity_score(350.0, 2.5, 1.0)
        assert s2 > s1


class TestADMET:
    def test_returns_all_fields(self):
        a = _admet_score(350, 2.5, 3, 6, 5, 80, 0.9)
        for k in ("absorption", "distribution", "metabolism", "excretion",
                  "toxicity", "overall"):
            assert k in a

    def test_good_compound_high_score(self):
        a = _admet_score(350, 2.0, 2, 5, 4, 70, 0.9)
        assert a["overall"] > 0.5

    def test_bad_compound_lower_score(self):
        a = _admet_score(600, 6.0, 7, 12, 12, 180, 0.3)
        assert a["overall"] < 0.4


class TestPrecognition:
    def test_sqrt_n(self):
        assert _precognition_sample(10_000, 0.8) == 100
        assert _precognition_sample(1_000_000, 0.8) == 1000

    def test_min_one(self):
        assert _precognition_sample(1, 0.5) == 1


class TestPrecognitionSampleSize:
    """K-169 (29.08.2026): single source of truth for the real-library
    Precognition sample size, replacing the literal that used to be
    duplicated in _fetch_real_library_sample() and
    _fetch_and_rank_by_target_similarity()."""

    def test_default_multiplier_matches_bare_sqrt(self):
        assert _precognition_sample_size(7800) == int(math.sqrt(7800))

    def test_multiplier_scales_linearly_with_sqrt(self):
        base = _precognition_sample_size(10_000, multiplier=1.0)
        assert _precognition_sample_size(10_000, multiplier=2.0) == base * 2
        assert _precognition_sample_size(10_000, multiplier=4.0) == base * 4

    def test_min_one(self):
        assert _precognition_sample_size(1) == 1
        assert _precognition_sample_size(0) == 1


class TestScoreCompoundLibraryTargetSimilarity:
    """K-169 (29.08.2026): _score_compound_library used to be entirely
    target-blind (Lipinski/Veber/binding-affinity only), even for compounds
    Stage 2 already ranked by Tanimoto similarity to the actual target --
    live-diagnosed to actively rank real target-relevant hits below decoys
    with merely nicer generic MW/logP at realistic top_k. Now folds in
    target_similarity (0.6 weight) when Stage 2 attached it."""

    def _compound(self, target_similarity=None, mw=350.0, logp=2.5):
        return {
            "mw": mw, "logp": logp, "hbd": 2, "hba": 4,
            "rot_bonds": 4, "tpsa": 60.0,
            "target_similarity": target_similarity,
        }

    def test_no_target_similarity_unchanged_from_generic_score(self):
        """Synthetic mode / theta-score fallback: no compound carries
        target_similarity -- score must equal the pre-K-169 generic
        Lipinski/Veber/binding-affinity composite exactly."""
        compounds = [self._compound(target_similarity=None) for _ in range(3)]
        # Strip the key entirely too -- _generate_compound_library() and
        # _fetch_real_library_sample() never set it in the first place.
        for c in compounds:
            del c["target_similarity"]
        scores = _score_compound_library(compounds, amp=0.9)
        assert len(scores) == 3
        assert scores[0] == pytest.approx(scores[1])

    def test_high_target_similarity_outranks_better_generic_properties(self):
        """The exact failure mode found live on ABL1/imatinib: a compound
        with poor generic drug-likeness but high target similarity must
        now be able to outrank a compound with ideal generic properties
        but zero target relevance."""
        target_relevant_but_generic_poor = self._compound(
            target_similarity=0.95, mw=900.0, logp=6.5)  # Lipinski violations
        generic_ideal_but_target_irrelevant = self._compound(
            target_similarity=0.05, mw=350.0, logp=2.5)  # textbook-perfect
        scores = _score_compound_library(
            [target_relevant_but_generic_poor, generic_ideal_but_target_irrelevant], amp=0.9)
        assert scores[0] > scores[1]

    def test_partial_target_similarity_falls_back_to_generic(self):
        """If even one compound in the batch lacks target_similarity (mixed
        real+synthetic rows should never happen in production, but the
        function must degrade safely rather than crash on a None in the
        numpy array)."""
        compounds = [self._compound(target_similarity=0.9), self._compound(target_similarity=None)]
        scores = _score_compound_library(compounds, amp=0.9)
        assert len(scores) == 2
        assert all(isinstance(s, float) for s in scores)

    def test_missing_n_reference_compounds_defaults_to_flat_0_6_weight(self):
        """K-300 (18.09.2026): no n_reference_compounds key at all (every
        pre-K-300 call site) must reproduce the exact pre-K-300 weight --
        proven here directly against the formula, not just 'doesn't crash'."""
        compound_no_ref_info = self._compound(target_similarity=0.8)
        # Equivalent hand-computed generic composite + explicit 0.6 blend.
        from api.routes.pharma_discovery import _lipinski_score, _veber_score, _binding_affinity_score
        lip = _lipinski_score(350.0, 2.5, 2, 4)
        veb = _veber_score(4, 60.0)
        bind = _binding_affinity_score(350.0, 2.5, 0.9)
        generic = lip * 0.3 + veb * 0.2 + bind * 0.5
        expected = 0.8 * 0.6 + generic * 0.4
        scores = _score_compound_library([compound_no_ref_info], amp=0.9)
        assert scores[0] == pytest.approx(expected, abs=1e-4)

    def test_sparse_reference_target_gets_lower_weight_than_well_resourced(self):
        """K-300: a real, verified fact from core/ml_models/
        target_reference_ligands.joblib -- gsr has 1 reference ligand,
        egfr has 150 (the cap). Poor generic properties (mw=900/logp=6.5,
        same setup as the pre-existing K-169 test above) isolate the
        target_similarity signal's own effect: trusting a well-resourced
        target's 0.9 similarity MORE (vs. the poor generic score) must
        rank it higher than trusting a sparse target's identical 0.9 LESS."""
        sparse = self._compound(target_similarity=0.9, mw=900.0, logp=6.5)
        sparse["n_reference_compounds"] = 1  # real gsr count
        well_resourced = self._compound(target_similarity=0.9, mw=900.0, logp=6.5)
        well_resourced["n_reference_compounds"] = 150  # real egfr count (the cap)
        scores = _score_compound_library([sparse, well_resourced], amp=0.9)
        assert scores[1] > scores[0]

    def test_sparse_reference_weight_matches_sigmoid_formula(self):
        """Direct check against K_0=100: gsr (N_ref=1) -> w≈1/101≈0.0099."""
        compound = self._compound(target_similarity=1.0, mw=900.0, logp=6.5)  # poor generic
        compound["n_reference_compounds"] = 1
        from api.routes.pharma_discovery import _lipinski_score, _veber_score, _binding_affinity_score
        lip = _lipinski_score(900.0, 6.5, 2, 4)
        veb = _veber_score(4, 60.0)
        bind = _binding_affinity_score(900.0, 6.5, 0.9)
        generic = lip * 0.3 + veb * 0.2 + bind * 0.5
        w = 1.0 / (1.0 + 100.0)
        expected = 1.0 * w + generic * (1.0 - w)
        scores = _score_compound_library([compound], amp=0.9)
        assert scores[0] == pytest.approx(expected, abs=1e-4)


class TestPipeline:
    """run_discovery_pipeline() is async (2026-08-01: real-library mode added,
    see docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md) — every direct call
    must be awaited. All calls below omit user_id, so they exercise the
    synthetic_demonstration path (unchanged behavior, regression-safe)."""

    async def test_basic_run(self):
        r = await run_discovery_pipeline("EGFR", 10_000, 512, False, "test", top_k=5)
        assert r.pipeline_id.startswith("PD_")
        assert r.n_screened == 10_000
        assert r.n_precognition == 100   # √10000
        assert r.savings_pct == pytest.approx(99.0, abs=0.1)
        assert r.data_source == "synthetic_demonstration"

    async def test_certainty_high(self):
        r = await run_discovery_pipeline("BCL-2", 1_000, 512, False, "test")
        assert r.holomisha_certainty >= 0.999

    async def test_methodology_disclosure_always_present(self):
        """K-169 (29.08.2026, WORK_DISCIPLINE.md Principle 4): the recall/
        domain-limit disclosure is not opt-in like evidence_package -- every
        response carries it, synthetic-demo mode included."""
        r = await run_discovery_pipeline("EGFR", 1_000, 512, False, "test")
        assert r.methodology_disclosure is not None
        assert "measured_recall_at_default_settings" in r.methodology_disclosure
        assert "domain_limit" in r.methodology_disclosure
        assert "disclaimer" in r.methodology_disclosure

    async def test_lead_compounds_returned(self):
        r = await run_discovery_pipeline("KRAS", 1_000, 512, False, "test", top_k=5)
        assert len(r.lead_compounds) == 5
        assert all("admet" in c for c in r.lead_compounds)
        assert all("binding_affinity_kcal_mol" in c for c in r.lead_compounds)

    async def test_controlled_substance_notice_flagged_for_dat_and_oprm1(self):
        """30.08.2026 (K-185 follow-up, partner's compliance ask):
        controlled-substance-class reference targets are flagged, not
        excluded (audit/findings/K.md K-166/K-183 addenda,
        PAPER_TARGET_TRIAGE_DOSSIER_2026.md §8.3 for the legal basis)."""
        for target in ("DAT", "OPRM1"):
            r = await run_discovery_pipeline(target, 1_000, 512, False, "test")
            assert r.controlled_substance_notice is not None
            assert r.controlled_substance_notice["flagged"] is True
            assert "60/95-ВР" in r.controlled_substance_notice["legal_basis"]
            assert r.controlled_substance_notice["target_class"]

    async def test_controlled_substance_notice_none_for_uncontrolled_target(self):
        r = await run_discovery_pipeline("EGFR", 1_000, 512, False, "test")
        assert r.controlled_substance_notice is None

    async def test_top_k_none_returns_every_precognition_survivor_capped_at_100(self):
        """K-178 (29.08.2026): top_k=None is the new default (was a fixed
        30, K-169; 10 before that) -- both silently re-truncated Stage 2's
        already-computed target-similarity ranking (K-177's rank
        diagnostic: 37.8% of historically-missed actives HAD survived
        Stage 2, just past the old fixed cutoff). None now means "return
        everything Stage 2 judged relevant", capped at 100 only for
        response size. n_compounds=10_000 -> n_precognition=100 (sqrt),
        so the cap -- not a truncation below the Stage-2 pool -- is what
        should bind here."""
        r = await run_discovery_pipeline("EGFR", 10_000, 512, False, "test")  # top_k omitted
        assert r.n_precognition == 100
        assert len(r.lead_compounds) == 100

    async def test_top_k_none_stays_under_100_for_a_smaller_pool(self):
        """A library small enough that n_precognition < 100 -- confirms the
        default is "all Stage 2 survivors", not always exactly 100."""
        r = await run_discovery_pipeline("KRAS", 1_000, 512, False, "test")  # top_k omitted
        assert r.n_precognition < 100
        assert len(r.lead_compounds) == r.n_precognition

    async def test_explicit_top_k_still_truncates_as_before(self):
        """Backward compat: a caller that explicitly asks for a small
        top_k (e.g. the pre-K-178 default of 30) still gets exactly that,
        not the new "return everything" default."""
        r = await run_discovery_pipeline("EGFR", 10_000, 512, False, "test", top_k=30)
        assert len(r.lead_compounds) == 30

    async def test_synthetic_mode_sa_score_is_none(self):
        """2026-08-20: sa_score is present but None for synthetic-demo leads
        (no real SMILES to score) -- same honesty pattern as data_source."""
        r = await run_discovery_pipeline("KRAS", 1_000, 512, False, "test", top_k=5)
        assert all("sa_score" in c for c in r.lead_compounds)
        assert all(c["sa_score"] is None for c in r.lead_compounds)

    async def test_leads_carry_full_medchem_profile(self):
        """2026-08-20: pharma.py's /pharma/screen has long carried real
        IC50/pIC50/QED/potency-class/hERG/CYP3A4/size-class/oral-
        bioavailability-class/PAINS scoring -- pharma_discovery_screen (the
        flagship Discovery page + Lab Assistant tool) only ever exposed a
        single composite admet.overall number. Reused pharma.py's own
        functions, not reimplemented -- this checks they're wired and
        return sane values, not the underlying formulas (already covered
        by test_pharma.py)."""
        r = await run_discovery_pipeline("KRAS", 1_000, 512, False, "test", top_k=5)
        for c in r.lead_compounds:
            assert c["ic50_nm"] > 0
            assert c["pic50"] > 0
            assert c["potency_class"] in {
                "ULTRA_POTENT", "VERY_POTENT", "POTENT", "MODERATE", "WEAK", "INACTIVE"}
            assert 0.0 < c["qed_score"] <= 1.0
            assert c["herg_risk"] in {"LOW", "MEDIUM", "HIGH"}
            assert c["cyp3a4_risk"] in {"LOW", "MEDIUM", "HIGH"}
            assert c["size_class"] in {"FRAGMENT", "LEAD_LIKE", "DRUG_LIKE", "BEYOND_RO5"}
            assert c["oral_bioavailability_class"] in {
                "CLASS_I_HIGH", "CLASS_II_MEDIUM", "CLASS_III_LOW"}
            assert "type" in c["pains_alert"] and "count" in c["pains_alert"]

    async def test_pareto_select_off_by_default(self):
        """2026-08-20: pareto_select is opt-in -- must not compute/mark
        anything when the caller doesn't ask for it."""
        r = await run_discovery_pipeline("KRAS", 1_000, 512, False, "test", top_k=5)
        assert r.pareto_optimal_count is None
        assert all("is_pareto_optimal" not in c for c in r.lead_compounds)

    async def test_pareto_select_marks_leads_and_counts(self):
        r = await run_discovery_pipeline(
            "KRAS", 1_000, 512, False, "test", top_k=5, pareto_select=True,
        )
        assert all("is_pareto_optimal" in c for c in r.lead_compounds)
        assert r.pareto_optimal_count == sum(
            1 for c in r.lead_compounds if c["is_pareto_optimal"]
        )
        assert r.pareto_optimal_count >= 1

    async def test_leads_sorted_by_score(self):
        r = await run_discovery_pipeline("CDK4", 1_000, 512, False, "test", top_k=5)
        scores = [c["score"] for c in r.lead_compounds]
        assert scores == sorted(scores, reverse=True)

    async def test_binding_negative_kcal(self):
        r = await run_discovery_pipeline("HIV", 1_000, 512, False, "test")
        assert r.best_compound["binding_affinity_kcal_mol"] < 0

    async def test_with_certification(self):
        r = await run_discovery_pipeline("EGFR", 1_000, 512, True, "pharma-sys")
        assert r.certificate is not None
        assert "EU_AI_ACT_2026_ART_9" in r.certificate["compliance_standards"]

    async def test_o1_amplitude_under_1ms(self):
        r = await run_discovery_pipeline("TB", 10_000_000, 1023, False, "bench")
        assert r.stage_times_ms["amplitude_ms"] < 1.0

    async def test_1m_compounds_under_200ms(self):
        r = await run_discovery_pipeline("SARS", 1_000_000, 1023, False, "bench")
        assert r.total_time_ms < 200.0

    async def test_precision_proof_decimal(self):
        r = await run_discovery_pipeline("target", 1_000, 512, False, "test")
        assert r.precision_proof["deterministic"] is True
        assert len(r.precision_proof["proof_hash"]) == 64

    async def test_compliance_artifacts_off_by_default(self):
        """2026-08-21: evidence_package/gap_analysis/declaration_template
        are opt-in even when certify=True -- must stay None unless asked."""
        r = await run_discovery_pipeline("EGFR", 1_000, 512, True, "pharma-sys")
        assert r.certificate is not None
        assert r.evidence_package is None
        assert r.annex_iv_gap_analysis is None
        assert r.declaration_of_conformity_template is None

    async def test_compliance_artifacts_reuse_same_certified_run(self):
        """All three opt-in artifacts must come from the SAME assessment/
        certificate this pipeline already computes in Stage 6, not a
        separate call -- confirmed by matching certificate_id/system_id."""
        r = await run_discovery_pipeline(
            "EGFR", 1_000, 512, True, "pharma-sys",
            include_evidence_package=True, include_ai_components=True,
            include_gap_analysis=True, include_declaration_template=True,
        )
        assert r.certificate is not None
        assert r.evidence_package["legalStatus"]["isOfficialCertificate"] is False
        assert (r.evidence_package["internalComplianceRecord"]["recordId"]
                == r.certificate["certificate_id"])
        assert len(r.evidence_package["aiComponents"]) > 0
        assert r.annex_iv_gap_analysis["system_id"] == "pharma-sys"
        assert len(r.annex_iv_gap_analysis["sections"]) == 9
        assert (r.declaration_of_conformity_template["items"]
                ["6_standardsReference"]["value"]
                == r.certificate["compliance_standards"])

    async def test_compliance_artifacts_stay_none_when_not_certified(self):
        r = await run_discovery_pipeline(
            "EGFR", 1_000, 512, False, "pharma-sys",
            include_evidence_package=True, include_gap_analysis=True,
            include_declaration_template=True,
        )
        assert r.certificate is None
        assert r.evidence_package is None
        assert r.annex_iv_gap_analysis is None
        assert r.declaration_of_conformity_template is None


class TestAmplitudeSaturationDisclosure:
    """2026-08-12 (independent audit finding, applied): amp = _dominant(x, y)
    is a single scalar shared across every compound in the batch. For
    qubits >= ~107 (the default DiscoveryRequest.qubits=1023 included),
    _amplitude() hits the "asymptotic crossover" regime and amp is exactly
    1.0 always -- it cannot discriminate between compounds. These tests pin
    the honest disclosure added for this, mirroring the pattern already
    used in engines/vita_engine.py::fold_protein()."""

    async def test_default_qubits_saturates_and_is_disclosed(self):
        r = await run_discovery_pipeline("EGFR", 1_000, 1023, False, "test")
        assert r.amplitude_saturated is True
        assert r.amplitude_note is not None
        assert "does not discriminate" in r.amplitude_note

    async def test_qubits_1_not_saturated(self):
        """Live-measured 2026-08-12: amp(qubits=1) = 0.7071 -- the ONLY
        practical qubit value found where amp meaningfully differs from 1.0.
        This is itself a finding, not an assumption: for a single-marked-
        item Grover search, P at the analytically optimal integer iteration
        count is close to 1 for nearly ALL N (a known property of Grover's
        algorithm, not a bug) -- amp(qubits=3)=0.972, amp(qubits=6)=0.998,
        amp(qubits=10)=0.9997, all already > the 0.999 saturation
        threshold. qubits=1 is the clearest non-saturated case."""
        r = await run_discovery_pipeline("EGFR", 1_000, 1, False, "test")
        assert r.amplitude_saturated is False
        assert r.amplitude_note is None

    async def test_saturated_amplitude_does_not_affect_relative_ranking(self):
        """Direct falsification attempt: if amp truly discriminates between
        compounds, changing qubits (hence amp) while holding the compound
        library generation seed-equivalent should change WHICH compound
        wins. It should not, when amp is a shared constant multiplier that
        cancels out of the relative comparison."""
        r_saturated_a = await run_discovery_pipeline("EGFR", 1_000, 512, False, "test")
        r_saturated_b = await run_discovery_pipeline("EGFR", 1_000, 1023, False, "test")
        assert r_saturated_a.amplitude_saturated is True
        assert r_saturated_b.amplitude_saturated is True
        # Both saturate to the identical amp=1.0 -> identical best compound.
        assert (r_saturated_a.best_compound["mw"]
                == r_saturated_b.best_compound["mw"])

    async def test_savings_grow_with_n(self):
        r1 = await run_discovery_pipeline("t", 1_000, 512, False, "t")
        r2 = await run_discovery_pipeline("t", 10_000_000, 512, False, "t")
        assert r2.savings_pct > r1.savings_pct

    async def test_all_oncology_targets(self):
        for target in ["EGFR", "BCL-2", "KRAS_G12C", "CDK4"]:
            r = await run_discovery_pipeline(target, 1_000, 512, False, "test")
            assert r.best_compound is not None


class TestRealLibraryMode:
    """use_real_library=True path (2026-08-01 fix) — samples from a REAL
    compound_library row set instead of synthesizing placeholder compounds."""

    @pytest.fixture(autouse=True)
    async def _seed_real_library(self):
        """Seed a small real library for user 'pytest-user' via the actual
        DB-backed insert path (async fixture — pytest-asyncio mode=auto)."""
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text

        # Found 16.08.2026 (session audit, full-suite run only — 52/52 pass
        # standalone): `engine` is a module-level singleton created once at
        # import time; its connection pool can hold a connection checked in
        # by an EARLIER test file's now-closed event loop (pytest-asyncio's
        # default fixture loop scope is per-function). Reusing that stale
        # connection raises `RuntimeError: Event loop is closed` deep inside
        # asyncpg. dispose() discards any stale pooled connections so the
        # next checkout is created fresh on THIS test's current loop — the
        # standard mitigation for this SQLAlchemy-async/pytest-asyncio
        # pitfall, scoped to just this fixture (no shared pytest.ini change).
        # Disposing again AFTER seeding matters too: the test body's own
        # HTTP call (TestClient's anyio portal thread, a DIFFERENT execution
        # context than this fixture's) must not inherit a connection this
        # fixture's own loop checked out — same failure, different endpoint.
        await engine.dispose()

        async with AsyncSessionLocal() as session:
            await session.execute(sql_text(
                "DELETE FROM compound_library WHERE user_id = 'pytest-user'"))
            for i in range(20):
                await session.execute(sql_text("""
                    INSERT INTO compound_library
                      (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                       rotatable_bonds, tpsa, lipinski_pass)
                    VALUES
                      ('pytest-user', 'test-lib', :name, 'CCO', :mw, 2.5, 1, 2, 3, 60.0, TRUE)
                """), {"name": f"REAL_CPD_{i}", "mw": 300.0 + i})
            await session.commit()
        await engine.dispose()

    async def test_real_library_uses_actual_count(self):
        r = await run_discovery_pipeline(
            "EGFR", 999_999_999, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
        )
        assert r.data_source == "real_compound_library"
        assert r.n_screened == 20          # real COUNT(*), NOT the requested 999,999,999
        # K-182 (29.08.2026): _DEFAULT_SAMPLE_MULTIPLIER=32.0 now applies --
        # floor(sqrt(20)*32)=143, naturally capped at the actual library
        # size (20 rows exist, SQL LIMIT can't return more than that).
        assert r.n_precognition == 20
        assert "your real compound_library" in r.breakthrough_note.lower() \
            or "real" in r.breakthrough_note.lower()

    async def test_precognition_method_is_target_aware_for_curated_target(self):
        """K-138 (26.08.2026): "EGFR" is one of the 8 curated targets in
        core/target_reference_screening.py, so this now correctly routes
        through _fetch_and_rank_by_target_similarity (real Tanimoto-vs-
        ChEMBL-actives ranking) instead of the target-blind theta-score
        filter -- this test used to assert the OLD, pre-fix behavior
        (precognition_method == "theta_score_ranked" even for a curated
        target); that assertion is exactly the gap K-138 found and this
        pipeline change closes. See test_precognition_method_is_theta_score_
        ranked_for_uncurated_target below for the still-correct fallback
        case."""
        r = await run_discovery_pipeline(
            "EGFR", 999_999_999, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
        )
        assert r.precognition_method == "target_aware_tanimoto_ranked"

    async def test_precognition_method_is_theta_score_ranked_for_uncurated_target(self):
        """A target with no curated ChEMBL reference set must still fall
        back to the original theta-score ranking, unchanged -- this is the
        byte-for-byte-compatible path K-138's fix preserves for every
        target outside the curated 8."""
        r = await run_discovery_pipeline(
            "SOME_UNCURATED_TARGET_XYZ", 999_999_999, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
        )
        assert r.precognition_method == "theta_score_ranked"

    async def test_real_library_sa_score_computed_from_real_smiles(self):
        """2026-08-20: found reading real Lab Assistant chat history that a
        user's own gap-analysis listed synthetic accessibility scoring as
        missing from this pipeline -- it existed in cheminformatics.py, just
        was never wired in here. All seeded compounds share smiles='CCO'
        (ethanol) -- a real, valid, trivially-scoreable structure."""
        r = await run_discovery_pipeline(
            "EGFR", 20, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
        )
        assert all("sa_score" in c for c in r.lead_compounds)
        assert all(c["sa_score"] is not None for c in r.lead_compounds)
        assert all(1.0 <= c["sa_score"] <= 10.0 for c in r.lead_compounds)

    async def test_real_library_pareto_select_uses_three_objectives(self):
        """With real sa_score available, pareto_select must run the full
        3-objective front (binding + ADMET + SA), not silently degrade."""
        r = await run_discovery_pipeline(
            "EGFR", 20, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib", pareto_select=True,
        )
        assert all("is_pareto_optimal" in c for c in r.lead_compounds)
        assert r.pareto_optimal_count is not None

    async def test_real_library_novelty_score_computed_from_real_smiles(self):
        """K-296 (16.09.2026): novelty_score (core/approved_drug_novelty.py)
        must be computed for real-library leads, same fail-soft contract as
        sa_score above -- skipped entirely if the reference asset isn't
        built (core/ml_models/approved_drug_reference.joblib)."""
        from core.approved_drug_novelty import novelty_scores_batch as _nsb
        if _nsb(["C"])[0] is None:
            pytest.skip("requires core/ml_models/approved_drug_reference.joblib "
                        "(run scripts/build_approved_drug_reference.py)")
        r = await run_discovery_pipeline(
            "EGFR", 20, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
        )
        assert all("novelty_score" in c for c in r.lead_compounds)
        assert all(c["novelty_score"] is not None for c in r.lead_compounds)
        assert all(0.0 <= c["novelty_score"] <= 1.0 for c in r.lead_compounds)

    async def test_real_library_pareto_select_uses_four_objectives_with_novelty(self):
        """With real sa_score AND real novelty_score both available,
        pareto_select must run the full 4-objective front (binding + ADMET +
        SA + novelty) -- proven by comparing the front against the
        3-objective-only front computed directly via core/pareto_hit_
        selector.py on the same leads (a 4th real objective can only ever
        keep or grow the optimal set, never shrink it, since dominance gets
        strictly harder to prove with more objectives)."""
        from core.approved_drug_novelty import novelty_scores_batch as _nsb
        if _nsb(["C"])[0] is None:
            pytest.skip("requires core/ml_models/approved_drug_reference.joblib "
                        "(run scripts/build_approved_drug_reference.py)")
        r = await run_discovery_pipeline(
            "EGFR", 20, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib", pareto_select=True,
        )
        assert all("is_pareto_optimal" in c for c in r.lead_compounds)
        assert r.pareto_optimal_count is not None

        from core.pareto_hit_selector import pareto_front_discovery
        leads_without_novelty = [
            {k: v for k, v in c.items() if k != "novelty_score"} for c in r.lead_compounds
        ]
        three_obj_mask = pareto_front_discovery(leads_without_novelty)
        four_obj_count = r.pareto_optimal_count
        three_obj_count = sum(1 for m in three_obj_mask if m)
        assert four_obj_count >= three_obj_count

    async def test_small_library_sample_has_no_anomaly_check(self):
        # 20 real rows -> sqrt(20)=4 sampled at mult=1x, below
        # MIN_SAMPLES_FOR_DETECTION (10) -- anomaly detection must not run
        # (would be a fabricated verdict on too few points, same principle
        # as compound_anomaly_sentinel.py's own insufficient_data guard).
        # K-182 (29.08.2026): _DEFAULT_SAMPLE_MULTIPLIER is now 32.0 (real
        # recall-optimization default, unrelated to this guard's own
        # logic) -- pin it back to 1.0 here so this test keeps exercising
        # a genuinely small sample regardless of what the production
        # default happens to be.
        import api.routes.pharma_discovery as pd_mod
        with patch.object(pd_mod, "_DEFAULT_SAMPLE_MULTIPLIER", 1.0):
            r = await run_discovery_pipeline(
                "EGFR", 999_999_999, 512, False, "test", top_k=5,
                user_id="pytest-user", library_id="test-lib",
            )
        assert r.n_precognition == 4
        assert r.compound_anomalies is None

    async def test_explicit_sample_multiplier_overrides_production_default(self):
        """K-182 (29.08.2026): sample_multiplier moved from an internal-only
        knob (module-constant patching only, see the test above) to a real
        DiscoveryRequest field threaded through run_discovery_pipeline's own
        parameter -- this proves the wiring itself, not just that the
        constant changed. Passing 1.0 explicitly must reproduce the same
        result as patching _DEFAULT_SAMPLE_MULTIPLIER to 1.0, without
        touching the module constant at all."""
        r = await run_discovery_pipeline(
            "EGFR", 999_999_999, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
            sample_multiplier=1.0,
        )
        assert r.n_precognition == 4
        assert r.compound_anomalies is None

    async def test_no_library_raises_404(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            await run_discovery_pipeline(
                "EGFR", 1000, 512, False, "test",
                user_id="nobody-has-uploaded-anything",
            )
        assert exc_info.value.status_code == 404

    async def test_real_library_ml_admet_fields_always_present(self):
        """K-301 (18.09.2026): hERG/DILI/CNS ML fields must always exist on
        every real-library lead (present but None when the model artifacts
        aren't available or a lead is outside the ml_admet_eligible slice)
        -- never silently absent, same contract as sa_score/novelty_score."""
        r = await run_discovery_pipeline(
            "EGFR", 20, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
        )
        for c in r.lead_compounds:
            for key in ("herg_risk_source", "p_herg_blocker",
                        "hepatotoxicity_risk", "p_dili",
                        "bbb_class", "p_bbb_plus"):
                assert key in c
            assert c["herg_risk_source"] in ("rule", "ml")
            assert c["herg_risk"] is not None

    async def test_real_library_ml_admet_used_when_models_available(self):
        """With real trained models present (core/dili_herg_predictor.py,
        core/cns_penetration_predictor.py) and only 5 real leads (well
        under _ML_ADMET_MAX_SAMPLE ~75), every lead must be scored by the
        real RandomForest models, not the cheap rule-based fallback."""
        from core.dili_herg_predictor import models_available as _herg_dili_available
        from core.cns_penetration_predictor import models_available as _cns_available
        if not (_herg_dili_available() and _cns_available()):
            pytest.skip("requires trained model artifacts for "
                        "dili_herg_predictor/cns_penetration_predictor")
        r = await run_discovery_pipeline(
            "EGFR", 20, 512, False, "test", top_k=5,
            user_id="pytest-user", library_id="test-lib",
        )
        assert all(c["herg_risk_source"] == "ml" for c in r.lead_compounds)
        assert all(c["p_herg_blocker"] is not None for c in r.lead_compounds)
        assert all(c["hepatotoxicity_risk"] in ("LOW", "MEDIUM", "HIGH")
                   for c in r.lead_compounds)
        assert all(c["p_dili"] is not None for c in r.lead_compounds)
        assert all(c["bbb_class"] in ("CNS+", "CNS-") for c in r.lead_compounds)
        assert all(c["p_bbb_plus"] is not None for c in r.lead_compounds)

    async def test_ml_admet_bound_respects_max_sample(self):
        """K-301's whole reason for existing: the real ML models cost
        ~173ms/compound -- applying them unbounded to a large top_k would
        take minutes. Patching _ML_ADMET_MAX_SAMPLE down to 2 (< the 5
        real leads requested) must leave leads 2-4 on the cheap rule-based
        fallback, proving the bound is actually enforced, not just present
        in a comment."""
        from core.dili_herg_predictor import models_available as _herg_dili_available
        if not _herg_dili_available():
            pytest.skip("requires trained model artifacts for dili_herg_predictor")
        import api.routes.pharma_discovery as pd_mod
        with patch.object(pd_mod, "_ML_ADMET_MAX_SAMPLE", 2):
            r = await run_discovery_pipeline(
                "EGFR", 20, 512, False, "test", top_k=5,
                user_id="pytest-user", library_id="test-lib",
            )
        sources = [c["herg_risk_source"] for c in r.lead_compounds]
        assert sources[:2] == ["ml", "ml"]
        assert all(s == "rule" for s in sources[2:])


class TestThetaScorePrecognitionRecall:
    """2026-08-18: proves the theta-score Stage 1 fix (replacing ORDER BY
    RANDOM()) actually changes behavior, not just that the SQL runs.
    Seeds a library where a small minority of compounds are genuinely
    high-quality (fully Lipinski/Veber compliant) among a majority of
    fully-violating ones, at a ratio where a random sqrt(N) draw would very
    likely miss most of the good ones (expected good-in-sample under pure
    random draw = n_sample * n_good / n_total = 10 * 5 / 100 = 0.5).
    Deterministic theta-score ranking must recover ALL of them, every run
    (not just on average) -- the same recall property verified standalone in
    docs/solvers/AMPLITUDE_SELECTOR_WRAP_EXPERIMENT_2026-08-18.md part 3."""

    _USER = "theta_score_recall_test_user"

    @pytest.fixture(autouse=True)
    async def _seed_mixed_quality_library(self):
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text

        await engine.dispose()

        async with AsyncSessionLocal() as session:
            await session.execute(sql_text(
                "DELETE FROM compound_library WHERE user_id = :uid"), {"uid": self._USER})
            # 95 fully Lipinski/Veber-VIOLATING compounds (theta-score ~0)
            for i in range(95):
                await session.execute(sql_text("""
                    INSERT INTO compound_library
                      (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                       rotatable_bonds, tpsa, lipinski_pass)
                    VALUES
                      (:uid, 'mixed-lib', :name, 'CCO', 600.0, 6.0, 6, 11, 15, 150.0, FALSE)
                """), {"uid": self._USER, "name": f"BAD_{i}"})
            # 5 fully Lipinski/Veber-COMPLIANT compounds (theta-score = max)
            for i in range(5):
                await session.execute(sql_text("""
                    INSERT INTO compound_library
                      (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                       rotatable_bonds, tpsa, lipinski_pass)
                    VALUES
                      (:uid, 'mixed-lib', :name, 'CCO', 300.0, 2.5, 1, 2, 3, 60.0, TRUE)
                """), {"uid": self._USER, "name": f"GOOD_{i}"})
            await session.commit()
        await engine.dispose()

    async def test_all_good_compounds_survive_precognition_every_run(self):
        # 100 rows -> sqrt(100)*32 (K-182's _DEFAULT_SAMPLE_MULTIPLIER) =
        # 320, naturally capped at the actual library size (100 rows exist
        # -- the whole library is sampled at this multiplier). Still a
        # meaningful assertion: proves the 5 GOOD compounds are genuinely
        # ranked above the 95 BAD ones by theta-score, not merely present
        # because everything is.
        for _ in range(3):  # repeat runs -- must be deterministic, not lucky
            r = await run_discovery_pipeline(
                "EGFR", 999_999_999, 512, False, "test", top_k=5,
                user_id=self._USER, library_id="mixed-lib",
            )
            assert r.n_precognition == 100
            # lead_compounds is only top_k=5 of the 100 sampled; re-fetch
            # directly (same sample_multiplier the pipeline just used) to
            # inspect the full 100-compound sample (the whole library, at
            # this multiplier) and confirm ALL 5 GOOD_* are in it, not just
            # whichever made top_k.
            from api.routes.pharma_discovery import (
                _fetch_real_library_sample, _DEFAULT_SAMPLE_MULTIPLIER,
            )
            _, sample = await _fetch_real_library_sample(
                self._USER, "mixed-lib", sample_multiplier=_DEFAULT_SAMPLE_MULTIPLIER)
            sampled_names = {c["compound_id"] for c in sample}
            good_recovered = sum(1 for n in sampled_names if n.startswith("GOOD_"))
            assert good_recovered == 5, (
                f"theta-score ranking should deterministically recover all 5 "
                f"GOOD compounds out of 100 (95 bad), got {good_recovered}/5 "
                f"in sample={sorted(sampled_names)}"
            )
            # And they must rank ABOVE the bad ones (highest theta_score first).
            # Exact values: GOOD (lip=1.0, veber=1.0) -> S=1.0 -> theta=asin(1)=pi/2≈1.5708.
            # BAD (lip=0.0, veber=0.5 -- Veber's floor is 0.5, never 0 even on
            # full violation) -> S=0.2 -> theta=asin(sqrt(0.2))≈0.4636. Assert
            # the real gap between them rather than a guessed absolute cutoff.
            good_thetas = [c["theta_score"] for c in sample if c["compound_id"].startswith("GOOD_")]
            bad_thetas = [c["theta_score"] for c in sample if c["compound_id"].startswith("BAD_")]
            assert good_thetas and bad_thetas
            assert min(good_thetas) > max(bad_thetas), (
                f"every GOOD theta_score must rank above every BAD one: "
                f"good={good_thetas} bad={bad_thetas}"
            )
            assert all(t == pytest.approx(math.pi / 2, abs=1e-3) for t in good_thetas)
            assert all(t == pytest.approx(math.asin(math.sqrt(0.2)), abs=1e-3) for t in bad_thetas)


class TestRealLibraryAnomalyDetection:
    """2026-08-04: compound_anomaly_sentinel wired into the real-library path
    (part of the reasoning in its own docstring: 'a genuinely atypical
    candidate worth a closer look' -- this is where a real user's own real
    compounds actually flow through). Sampling was ORDER BY RANDOM() in SQL
    until 2026-08-18 (replaced with deterministic theta-score ranking, see
    _THETA_SCORE_SQL_EXPR in pharma_discovery.py) -- these tests still verify
    the wiring/structure (does the summary appear with the right shape, gated
    on the right threshold) rather than pinning exact compound identities, not
    because sampling is random anymore but because that wasn't this test
    class's concern; the underlying detection algorithm's per-compound
    correctness is covered deterministically in test_compound_anomaly_sentinel.py."""

    _USER = "anomaly_test_user"

    @pytest.fixture(autouse=True)
    async def _seed_large_real_library(self):
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text

        # See _seed_real_library's comment above (event-loop/pool pitfall).
        await engine.dispose()

        async with AsyncSessionLocal() as session:
            await session.execute(sql_text(
                "DELETE FROM compound_library WHERE user_id = :uid"), {"uid": self._USER})
            # 110 rows -> sqrt(110)*32 (K-182's _DEFAULT_SAMPLE_MULTIPLIER)
            # = 335, naturally capped at the actual library size (110 rows
            # exist -- the whole library is sampled), comfortably past
            # MIN_SAMPLES_FOR_DETECTION (10) so the anomaly branch runs.
            for i in range(110):
                await session.execute(sql_text("""
                    INSERT INTO compound_library
                      (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                       rotatable_bonds, tpsa, lipinski_pass)
                    VALUES
                      (:uid, 'big-lib', :name, 'CCO', :mw, 2.5, 1, 2, 3, 60.0, TRUE)
                """), {"uid": self._USER, "name": f"BIG_CPD_{i}", "mw": 300.0 + (i % 5)})
            await session.commit()
        await engine.dispose()

    async def test_large_real_library_triggers_anomaly_check(self):
        r = await run_discovery_pipeline(
            "EGFR", 999_999_999, 512, False, "test", top_k=5,
            user_id=self._USER, library_id="big-lib",
        )
        assert r.n_precognition == 110
        assert r.compound_anomalies is not None
        assert r.compound_anomalies["n_checked"] == 110
        assert "n_anomalous" in r.compound_anomalies
        assert "anomalous_compound_ids" in r.compound_anomalies

    async def test_endpoint_response_includes_compound_anomalies(self):
        from unittest.mock import patch

        async def _fake_user(request):
            return {"user_id": self._USER, "sub": self._USER}

        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            with patch("api.middleware.jwt_auth.get_current_user_from_request",
                       side_effect=_fake_user):
                client = TestClient(app, headers={
                    "Origin": "http://localhost",
                    "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
                })
                r = client.post("/api/v1/pharma/discovery/screen", json={
                    "target": "EGFR", "n_compounds": 100_000_000, "qubits": 512,
                    "certify": False, "system_id": "test-anomaly-http",
                    "use_real_library": True, "library_id": "big-lib",
                })
        finally:
            license_validator.enabled = original_enabled

        assert r.status_code == 200, r.text
        body = r.json()
        assert "compound_anomalies" in body
        assert body["compound_anomalies"]["n_checked"] == 110

    async def test_synthetic_mode_never_runs_anomaly_check(self):
        # Deliberate scope boundary (see the Stage 2 comment in
        # pharma_discovery.py): synthetic-demonstration compounds are
        # analytically generated, not real data with real data-quality risk.
        r = await run_discovery_pipeline(
            "EGFR", 1_000_000, 512, False, "test", top_k=5,
        )
        assert r.data_source == "synthetic_demonstration"
        assert r.compound_anomalies is None


class TestRealLibraryIdentityResolution:
    """2026-08-03 fix: use_real_library's user_id resolution used to read
    request.state.jwt_payload (never set anywhere), silently falling back to
    the shared "anonymous"/X-License-Key bucket. Now uses the real, verified
    JWT via resolve_account_id() -- these tests exercise the actual HTTP
    endpoints (not run_discovery_pipeline() directly) so the identity layer
    itself is covered, not just the pipeline logic around it."""

    _JWT_USER = "discovery_test@example.com"

    @staticmethod
    async def _fake_jwt_user(request):
        return {"user_id": TestRealLibraryIdentityResolution._JWT_USER,
                "sub": TestRealLibraryIdentityResolution._JWT_USER}

    @pytest.fixture(autouse=True)
    async def _seed_real_library_for_jwt_user(self):
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text

        # See _seed_real_library's comment above (event-loop/pool pitfall).
        await engine.dispose()

        async with AsyncSessionLocal() as session:
            await session.execute(sql_text(
                "DELETE FROM compound_library WHERE user_id = :uid"),
                {"uid": self._JWT_USER})
            for i in range(20):
                await session.execute(sql_text("""
                    INSERT INTO compound_library
                      (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                       rotatable_bonds, tpsa, lipinski_pass)
                    VALUES
                      (:uid, 'jwt-lib', :name, 'CCO', :mw, 2.5, 1, 2, 3, 60.0, TRUE)
                """), {"uid": self._JWT_USER, "name": f"REAL_CPD_{i}", "mw": 300.0 + i})
            await session.commit()
        await engine.dispose()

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
            }, raise_server_exceptions=False)
        finally:
            license_validator.enabled = original_enabled

    def test_screen_with_real_jwt_uses_real_user_library(self, client):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=self._fake_jwt_user):
            r = client.post("/api/v1/pharma/discovery/screen", json={
                "target": "EGFR", "n_compounds": 100_000_000, "qubits": 512,
                "certify": False, "system_id": "test-identity",
                "use_real_library": True, "library_id": "jwt-lib",
            })
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["data_source"] == "real_compound_library"
        assert body["n_screened"] == 20  # this JWT user's real 20 rows, not a shared bucket

    def test_screen_real_library_without_jwt_is_401_not_anonymous(self, client):
        # No JWT patch active -- previously this silently fell through to
        # X-License-Key/"anonymous" and (if that bucket had rows) could read
        # another tenant's data. Now it must reject, not silently substitute.
        r = client.post("/api/v1/pharma/discovery/screen", json={
            "target": "EGFR", "n_compounds": 1000, "qubits": 512,
            "certify": False, "system_id": "test-identity-401",
            "use_real_library": True,
        })
        assert r.status_code == 401

    def test_benchmark_with_real_jwt_uses_real_user_library(self, client):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=self._fake_jwt_user):
            r = client.post(
                "/api/v1/pharma/discovery/benchmark"
                "?use_real_library=true&library_id=jwt-lib")
        assert r.status_code == 200, r.text
        comparison = r.json()["real_library_comparison"]
        assert comparison is not None
        assert comparison["library_size"] == 20

    def test_benchmark_real_library_without_jwt_is_401(self, client):
        r = client.post("/api/v1/pharma/discovery/benchmark?use_real_library=true")
        assert r.status_code == 401


class TestEndpoints:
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

    def test_targets_list(self, client):
        r = client.get("/api/v1/pharma/discovery/targets")
        assert r.status_code == 200
        body = r.json()
        assert "oncology" in body
        assert "infectious" in body
        assert len(body["oncology"]) >= 4

    def test_screen_endpoint(self, client):
        r = client.post("/api/v1/pharma/discovery/screen", json={
            "target": "EGFR",
            "n_compounds": 10_000,
            "qubits": 512,
            "certify": False,
            "system_id": "test-pharma",
            "top_k": 5,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["n_screened"] == 10_000
        assert body["n_evaluated"] == 100
        assert body["savings_pct"] == pytest.approx(99.0, abs=0.1)

    def test_screen_certified(self, client):
        r = client.post("/api/v1/pharma/discovery/screen", json={
            "target": "BCL-2",
            "n_compounds": 1_000,
            "qubits": 512,
            "certify": True,
            "system_id": "certified-pharma",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "CERTIFIED"
        assert body["certificate"] is not None

    def test_screen_certified_with_compliance_artifacts(self, client):
        r = client.post("/api/v1/pharma/discovery/screen", json={
            "target": "BCL-2", "n_compounds": 1_000, "qubits": 512,
            "certify": True, "system_id": "certified-pharma",
            "include_evidence_package": True, "include_ai_components": True,
            "include_gap_analysis": True, "include_declaration_template": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["certificate"] is not None
        assert body["evidence_package"]["legalStatus"]["isOfficialCertificate"] is False
        assert len(body["annex_iv_gap_analysis"]["sections"]) == 9
        assert "Annex V" in body["declaration_of_conformity_template"]["annexReference"]

    def test_benchmark_endpoint(self, client):
        r = client.post("/api/v1/pharma/discovery/benchmark")
        assert r.status_code == 200
        body = r.json()
        assert body["o1_proof"]["verdict"] == "O(1) CONFIRMED"
        assert "what_we_have_they_dont" in body
        assert len(body["what_we_have_they_dont"]) >= 5

    def test_benchmark_endpoint_sweeps_up_to_10_billion(self, client):
        """K-321 (19.09.2026, партнер: "зазначити в самому інструменті,
        максимальна база даних") -- live-verified up to 10B against the real
        deployment (audit/findings/K.md K-321); the tool's own /benchmark
        sweep and o1_proof.amplitude_scan_max must reflect that stated max,
        not silently cap at the old 100M."""
        r = client.post("/api/v1/pharma/discovery/benchmark")
        assert r.status_code == 200
        body = r.json()
        sizes = [row["library_size"] for row in body["benchmark_results"]]
        assert sizes[-1] == 10_000_000_000
        assert body["o1_proof"]["amplitude_scan_max"]["library_size"] == 10_000_000_000
        assert "library_10B" in body["breakthrough_comparison"]["realityforge"]

    def test_screen_accepts_n_compounds_above_old_100m_cap(self, client):
        """K-321: DiscoveryRequest.n_compounds le= raised from 100M to the
        live-verified 10B ceiling -- a request the API used to 422 on must
        now succeed."""
        r = client.post("/api/v1/pharma/discovery/screen", json={
            "target": "EGFR", "n_compounds": 10_000_000_000, "qubits": 512,
            "certify": False, "system_id": "test-k321-max", "top_k": 3,
        })
        assert r.status_code == 200, r.text
        assert r.json()["n_screened"] == 10_000_000_000

    def test_screen_calls_persist_history(self, client):
        """2026-08-15 regression guard: /pharma/discovery/screen computed a
        real EU AI Act certificate but never called any history-persist
        function at all -- results were invisible to /history/pharma and
        the account dashboard's activity feed. Patched where the name is
        looked up (pharma_discovery imports it from pharma.py)."""
        with patch("api.routes.pharma_discovery._persist_pharma_history",
                   AsyncMock()) as mock_persist:
            r = client.post("/api/v1/pharma/discovery/screen", json={
                "target": "EGFR", "n_compounds": 10_000, "qubits": 512,
                "certify": False, "system_id": "test-pharma", "top_k": 5,
            })
        assert r.status_code == 200
        mock_persist.assert_awaited_once()
        call_kwargs = mock_persist.call_args.kwargs
        assert call_kwargs["operation"] == "discovery_screen"
        assert call_kwargs["verified"] is False
        assert call_kwargs["cert_id"] is None

    def test_screen_certified_persists_verified_true(self, client):
        with patch("api.routes.pharma_discovery._persist_pharma_history",
                   AsyncMock()) as mock_persist:
            r = client.post("/api/v1/pharma/discovery/screen", json={
                "target": "BCL-2", "n_compounds": 1_000, "qubits": 512,
                "certify": True, "system_id": "certified-pharma",
            })
        assert r.status_code == 200
        mock_persist.assert_awaited_once()
        call_kwargs = mock_persist.call_args.kwargs
        assert call_kwargs["verified"] is True
        assert call_kwargs["cert_id"] == r.json()["certificate"]["certificate_id"]


class TestPlateLayoutEndpoint:
    """POST /pharma/discovery/plate-layout -- 2026-08-12, first production
    use of core/qap_two_exchange_solver.py. Requires rdkit (real SMILES
    parsing); each test skips itself individually rather than at module
    scope so the rest of this file still runs outside Docker."""

    _EGFR = [
        "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1",  # Gefitinib
        "COCCOc1cc2ncnc(Nc3cccc(C#C)c3)c2cc1OCCOC",  # Erlotinib
        "COc1cc(N(C)CCN(C)C)c(NC(=O)C=C)cc1Nc1nccc(-c2cn(C)c3ccccc23)n1",  # Osimertinib
    ]
    _UNRELATED = [
        "CC(=O)Oc1ccccc1C(=O)O",  # Aspirin
        "CN(C)C(=N)N=C(N)N",  # Metformin
        "Cn1cnc2c1c(=O)n(C)c(=O)n2C",  # Caffeine
    ]

    @pytest.fixture(scope="class")
    def client(self):
        pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")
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

    def test_returns_valid_assignment(self, client):
        r = client.post("/api/v1/pharma/discovery/plate-layout", json={
            "smiles_list": self._EGFR + self._UNRELATED,
            "plate_format": "96",
        })
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body["assignments"]) == 6
        assert len(set(a["well_index"] for a in body["assignments"])) == 6

    def test_optimized_beats_random_baseline(self, client):
        r = client.post("/api/v1/pharma/discovery/plate-layout", json={
            "smiles_list": self._EGFR + self._UNRELATED,
            "plate_format": "96",
        })
        body = r.json()
        assert (body["optimized_similarity_weighted_distance_mm"]
                >= body["random_baseline_similarity_weighted_distance_mm"])

    def test_too_many_compounds_returns_422(self, client):
        r = client.post("/api/v1/pharma/discovery/plate-layout", json={
            "smiles_list": ["CC(=O)Oc1ccccc1C(=O)O"] * 41,
            "plate_format": "96",
        })
        assert r.status_code == 422

    def test_invalid_plate_format_returns_422(self, client):
        r = client.post("/api/v1/pharma/discovery/plate-layout", json={
            "smiles_list": self._UNRELATED,
            "plate_format": "1536",
        })
        assert r.status_code == 422

    def test_unparseable_smiles_returns_422(self, client):
        r = client.post("/api/v1/pharma/discovery/plate-layout", json={
            "smiles_list": ["not_a_real_smiles!!!", "CC(=O)Oc1ccccc1C(=O)O"],
            "plate_format": "96",
        })
        assert r.status_code == 422

    def test_response_includes_reproducibility_receipt(self, client):
        r = client.post("/api/v1/pharma/discovery/plate-layout", json={
            "smiles_list": self._EGFR + self._UNRELATED,
            "plate_format": "96",
        })
        body = r.json()
        assert "reproducibility_receipt" in body
        receipt = body["reproducibility_receipt"]
        assert receipt["method"] == "plate_layout"
        assert len(receipt["output_hash"]) == 64

    def test_two_identical_calls_give_identical_output_hash(self, client):
        payload = {"smiles_list": self._EGFR + self._UNRELATED, "plate_format": "96"}
        r1 = client.post("/api/v1/pharma/discovery/plate-layout", json=payload)
        r2 = client.post("/api/v1/pharma/discovery/plate-layout", json=payload)
        h1 = r1.json()["reproducibility_receipt"]["output_hash"]
        h2 = r2.json()["reproducibility_receipt"]["output_hash"]
        assert h1 == h2


class TestReproducibilityVerifyEndpoint:
    """2026-08-13 (lab_bottlenecks_roadmap.md Point A): POST
    /reproducibility/verify-plate-layout -- proof by live server-side
    recomputation, not a database lookup."""

    _SMILES = [
        "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1",  # Gefitinib
        "CC(=O)Oc1ccccc1C(=O)O",  # Aspirin
        "CN(C)C(=N)N=C(N)N",  # Metformin
    ]

    @pytest.fixture(scope="class")
    def client(self):
        pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")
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

    def test_verifies_a_genuine_result(self, client):
        original = client.post("/api/v1/pharma/discovery/plate-layout", json={
            "smiles_list": self._SMILES, "plate_format": "96",
        }).json()
        receipt = original["reproducibility_receipt"]

        r = client.post("/api/v1/reproducibility/verify-plate-layout", json={
            "smiles_list": self._SMILES,
            "plate_format": "96",
            "seed": receipt["seed"],
            "claimed_output_hash": receipt["output_hash"],
        })
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["reproducible"] is True
        assert body["recomputed_output_hash"] == receipt["output_hash"]

    def test_rejects_a_tampered_claimed_hash(self, client):
        r = client.post("/api/v1/reproducibility/verify-plate-layout", json={
            "smiles_list": self._SMILES,
            "plate_format": "96",
            "seed": 42,
            "claimed_output_hash": "0" * 64,
        })
        assert r.status_code == 200, r.text
        assert r.json()["reproducible"] is False


class TestAnchorOnChain:
    """2026-08-19: opt-in blockchain anchoring (anchor_on_chain=False by
    default -- live-verified end-to-end against the real deployed
    ReceiptRegistry contract on Polygon Amoy in this session; these tests
    mock the registry so CI never makes a real network call or spends gas).
    """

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
            }, raise_server_exceptions=False)
        finally:
            license_validator.enabled = original_enabled

    async def test_default_does_not_anchor(self):
        result = await run_discovery_pipeline(
            "EGFR", 1000, 512, False, "test", top_k=3,
        )
        assert result.blockchain_anchor is None

    async def test_anchor_on_chain_true_calls_registry(self):
        from api.routes.pharma_discovery import _try_anchor_receipt

        mock_registry = AsyncMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "a" * 64)
        mock_registry.contract_address = "0x" + "1" * 40

        with patch("api.routes.blockchain.get_receipt_registry", return_value=mock_registry):
            result = await run_discovery_pipeline(
                "EGFR", 1000, 512, False, "test", top_k=3, anchor_on_chain=True,
            )

        assert result.blockchain_anchor is not None
        assert result.blockchain_anchor["anchored"] is True
        assert result.blockchain_anchor["tx_hash"] == "0x" + "a" * 64
        mock_registry.anchor_receipt.assert_called_once()
        called_kwargs = mock_registry.anchor_receipt.call_args.kwargs
        assert called_kwargs["receipt_hash_hex"] == result.reproducibility_receipt["receipt_hash"]

    async def test_anchor_on_chain_never_raises_when_unconfigured(self):
        from fastapi import HTTPException

        with patch(
            "api.routes.blockchain.get_receipt_registry",
            side_effect=HTTPException(status_code=503, detail="Blockchain module unavailable"),
        ):
            result = await run_discovery_pipeline(
                "EGFR", 1000, 512, False, "test", top_k=3, anchor_on_chain=True,
            )

        assert result.blockchain_anchor is not None
        assert result.blockchain_anchor["anchored"] is False
        assert "unavailable" in result.blockchain_anchor["reason"]

    async def test_anchor_on_chain_handles_duplicate_gracefully(self):
        mock_registry = AsyncMock()
        mock_registry.anchor_receipt = AsyncMock(side_effect=ValueError("already anchored"))

        with patch("api.routes.blockchain.get_receipt_registry", return_value=mock_registry):
            result = await run_discovery_pipeline(
                "EGFR", 1000, 512, False, "test", top_k=3, anchor_on_chain=True,
            )

        assert result.blockchain_anchor["anchored"] is False
        # pharma_discovery.py's ValueError branch returns a hardcoded
        # Ukrainian message regardless of the underlying exception text
        # (see its own code comment) -- this assertion was stale (asserting
        # an English substring that can never match) until caught by a
        # broad regression run during K-457's work (04.10.2026,
        # audit/findings/K.md).
        assert "вже закріплено в блокчейні" in result.blockchain_anchor["reason"]

    async def test_endpoint_response_includes_blockchain_anchor_key(self, client):
        resp = client.post("/api/v1/pharma/discovery/screen", json={
            "target": "EGFR", "n_compounds": 1000, "qubits": 512,
            "certify": False, "anchor_on_chain": False,
        })
        assert resp.status_code == 200, resp.text
        assert "blockchain_anchor" in resp.json()
        assert resp.json()["blockchain_anchor"] is None


class TestFetchAndRankByTargetSimilarityCombinedSignal:
    """K-425 (29.09.2026): _fetch_and_rank_by_target_similarity must rank
    by combined_similarity for vegfr2 (the one target that passed the
    per-target production-readiness probe -- scripts/probe_vegfr2_
    production_readiness.py) and by plain Morgan-only similarity for every
    other curated target (AR stays blocked -- K-397's root-caused, still
    unresolved regression on Darolutamide/Apalutamide)."""

    @pytest.fixture(autouse=True)
    async def _seed_two_compounds(self):
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text
        await engine.dispose()
        async with AsyncSessionLocal() as session:
            await session.execute(sql_text(
                "DELETE FROM compound_library WHERE user_id = 'k425-pytest-user'"))
            # Two arbitrary, distinctly-named rows -- their real SMILES don't
            # matter here because _target_similarity_scores_batch itself is
            # patched below; only the row COUNT and identity need to be real.
            for name, smi in (("LOW_MORGAN_HIGH_COMBINED", "CCO"), ("HIGH_MORGAN_LOW_COMBINED", "CCN")):
                await session.execute(sql_text("""
                    INSERT INTO compound_library
                      (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                       rotatable_bonds, tpsa, lipinski_pass)
                    VALUES
                      ('k425-pytest-user', 'k425-lib', :name, :smi, 300.0, 2.5, 1, 2, 3, 60.0, TRUE)
                """), {"name": name, "smi": smi})
            await session.commit()
        await engine.dispose()

    @staticmethod
    def _fake_sims(target_key):
        # Row order must match the SQL insertion/select order above.
        return [
            {"similarity": 0.10, "combined_similarity": 0.90, "target_key": target_key,
             "target_name": "x", "chembl_target_id": "CHEMBL_X", "n_reference_compounds": 10},
            {"similarity": 0.80, "combined_similarity": 0.20, "target_key": target_key,
             "target_name": "x", "chembl_target_id": "CHEMBL_X", "n_reference_compounds": 10},
        ]

    async def test_vegfr2_ranks_by_combined_similarity(self):
        with patch("api.routes.pharma_discovery._target_similarity_scores_batch",
                   return_value=self._fake_sims("vegfr2")):
            real_total, compounds = await _fetch_and_rank_by_target_similarity(
                "k425-pytest-user", "k425-lib", "VEGFR2")
        assert real_total == 2
        # combined_similarity favors the first row (0.90 > 0.20) -- must sort first.
        assert compounds[0]["compound_id"] == "LOW_MORGAN_HIGH_COMBINED"
        assert compounds[0]["target_similarity"] == 0.90

    async def test_ar_still_ranks_by_morgan_only_similarity(self):
        """AR is NOT in the K-425 allowlist -- K-397 found combined_similarity
        actively hurts it (Darolutamide 684->979/7806). Must keep ranking by
        plain "similarity", unchanged from before this pass."""
        with patch("api.routes.pharma_discovery._target_similarity_scores_batch",
                   return_value=self._fake_sims("ar")):
            real_total, compounds = await _fetch_and_rank_by_target_similarity(
                "k425-pytest-user", "k425-lib", "AR")
        assert real_total == 2
        # plain similarity favors the second row (0.80 > 0.10) -- must sort first.
        assert compounds[0]["compound_id"] == "HIGH_MORGAN_LOW_COMBINED"
        assert compounds[0]["target_similarity"] == 0.80

    async def test_egfr_still_ranks_by_morgan_only_similarity(self):
        """Any other curated target (not just AR) must also stay Morgan-only
        -- the allowlist is opt-in per verified target, not opt-out."""
        with patch("api.routes.pharma_discovery._target_similarity_scores_batch",
                   return_value=self._fake_sims("egfr")):
            real_total, compounds = await _fetch_and_rank_by_target_similarity(
                "k425-pytest-user", "k425-lib", "EGFR")
        assert compounds[0]["compound_id"] == "HIGH_MORGAN_LOW_COMBINED"
        assert compounds[0]["target_similarity"] == 0.80
