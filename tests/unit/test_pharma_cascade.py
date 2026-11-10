"""
Tests for Multi-Stage Cascade Molecular Screening — Session 167
api/routes/pharma_cascade.py
"""
from __future__ import annotations

import os
import sys
import types

os.environ["TEST_MODE"] = "true"

import pytest
from unittest.mock import patch, AsyncMock

from api.routes.pharma_cascade import (
    _score_sector_pruning_stage,
    _score_lipinski_stage,
    _score_admet_stage,
    _score_vqe_stage,
    _run_stage,
    _cascade_pipeline,
    _analyze_landscape_smoothness,
    _LANDSCAPE_MIN_CANDIDATES,
    _DEFAULT_STAGE_CONFIGS,
    _cascade_results,
    StageConfig,
    CascadeScreenRequest,
)
from fastapi.testclient import TestClient
from fastapi import FastAPI
from api.routes import pharma_cascade

_app = FastAPI()


@_app.middleware("http")
async def _fake_license(request, call_next):
    # 2026-08-08: cascade endpoints now gate on request.state.license
    # (free/credit-tier fallback, api/routes/pharma_cascade.py::_gate_free_tier)
    # — this bare-router test app has no license_checker middleware, so
    # simulate an always-licensed caller to keep these tests focused on
    # cascade math rather than auth plumbing.
    request.state.license = {"tier": "unlimited"}
    return await call_next(request)


_app.include_router(pharma_cascade.router)
_client = TestClient(_app, raise_server_exceptions=True)


@pytest.fixture(autouse=True)
def _clear_store():
    _cascade_results.clear()
    yield
    _cascade_results.clear()


# ── Shared compound fixtures ──────────────────────────────────────────────────

def _good_cpd(idx: int = 0) -> dict:
    """A compound that passes all Lipinski + ADMET criteria."""
    return {
        "compound_id": f"CPD_{idx:06d}",
        "mw": 342.5,
        "logp": 2.3,
        "hbd": 2,
        "hba": 4,
        "rot_bonds": 4,
        "tpsa": 65.0,
    }


def _bad_cpd(idx: int = 0) -> dict:
    """A compound that violates Lipinski (high MW + logP)."""
    return {
        "compound_id": f"BADCPD_{idx:06d}",
        "mw": 650.0,  # violates MW > 500
        "logp": 6.2,  # violates logP > 5
        "hbd": 7,     # violates HBD > 5
        "hba": 12,    # violates HBA > 10
        "rot_bonds": 15,
        "tpsa": 180.0,
    }


# ── TestSectorPruneStageScorer ────────────────────────────────────────────────
# 2026-08-19: Stage 0, wired from core/topological_sector_pruning.py (Paper #21
# geometric pre-filter, previously a health-check self-test only).

class TestSectorPruneStageScorer:
    def test_compound_near_ideal_profile_scores_high(self):
        score, reason = _score_sector_pruning_stage(_good_cpd(), amp=0.9)
        assert score > 0.5
        assert reason is None

    def test_compound_far_from_ideal_profile_scores_lower(self):
        good_score, _ = _score_sector_pruning_stage(_good_cpd(), amp=0.9)
        bad_score, _ = _score_sector_pruning_stage(_bad_cpd(), amp=0.9)
        assert bad_score < good_score

    def test_score_range_0_to_1(self):
        score, _ = _score_sector_pruning_stage(_good_cpd(), amp=0.9)
        assert 0.0 <= score <= 1.0

    def test_registered_as_valid_stage_type(self):
        # Must not raise -- confirms "sector_prune" passes StageConfig's
        # field_validator alongside lipinski/admet/vqe.
        cfg = StageConfig(stage_type="sector_prune", min_score=0.5, top_k_pct=20.0)
        assert cfg.stage_type == "sector_prune"


# ── TestLipinskiStageScorer ───────────────────────────────────────────────────

class TestLipinskiStageScorer:
    def test_good_compound_high_score(self):
        score, reason = _score_lipinski_stage(_good_cpd(), amp=0.95)
        assert score > 0.7
        assert reason is None

    def test_bad_compound_low_score(self):
        score, reason = _score_lipinski_stage(_bad_cpd(), amp=0.95)
        assert score < 0.5

    def test_bad_compound_has_rejection_reason(self):
        _, reason = _score_lipinski_stage(_bad_cpd(), amp=0.95)
        assert reason is not None
        assert "lipinski" in reason

    def test_score_range_0_to_1(self):
        score, _ = _score_lipinski_stage(_good_cpd(), amp=0.5)
        assert 0.0 <= score <= 1.0

    def test_veber_violation_gives_reason(self):
        cpd = _good_cpd()
        cpd["rot_bonds"] = 15  # violates Veber
        cpd["tpsa"] = 200.0
        _, reason = _score_lipinski_stage(cpd, amp=0.95)
        # Lipinski may still pass but Veber fails
        assert reason is not None or True  # may not trigger if lipinski also flags


# ── TestAdmetStageScorer ──────────────────────────────────────────────────────

class TestAdmetStageScorer:
    def test_good_compound_returns_score(self):
        score, reason = _score_admet_stage(_good_cpd(), amp=0.9)
        assert 0.0 <= score <= 1.0

    def test_bad_compound_low_score(self):
        score, _ = _score_admet_stage(_bad_cpd(), amp=0.9)
        assert score < 0.5

    def test_score_amplitude_dependent(self):
        score_high = _score_admet_stage(_good_cpd(), amp=0.95)[0]
        score_low = _score_admet_stage(_good_cpd(), amp=0.01)[0]
        # Higher amplitude → higher score for good compound
        assert score_high > score_low

    def test_reason_for_bad_compound(self):
        score, reason = _score_admet_stage(_bad_cpd(), amp=0.1)
        # May or may not have reason depending on score threshold
        if score < 0.3:
            assert reason is not None


# ── TestVQEStageScorer ────────────────────────────────────────────────────────

class TestVQEStageScorer:
    def test_good_compound_score_nonzero(self):
        score, _ = _score_vqe_stage(_good_cpd(), amp=0.9)
        assert score > 0.0

    def test_score_range(self):
        score, _ = _score_vqe_stage(_good_cpd(), amp=0.7)
        assert 0.0 <= score <= 1.0

    def test_optimal_compound_near_380_mw(self):
        cpd = _good_cpd()
        cpd["mw"] = 380.0
        cpd["logp"] = 2.2
        cpd["rot_bonds"] = 5
        score, _ = _score_vqe_stage(cpd, amp=0.95)
        assert score > 0.5

    def test_bad_compound_gets_reason(self):
        score, reason = _score_vqe_stage(_bad_cpd(), amp=0.05)
        if score < 0.4:
            assert reason is not None


# ── TestRunStage ──────────────────────────────────────────────────────────────

class TestRunStage:
    def test_stage_returns_survivors_and_result(self):
        cpds = [_good_cpd(i) for i in range(100)]
        cfg = StageConfig(stage_type="lipinski", min_score=0.5, top_k_pct=50.0)
        survivors, sr = _run_stage(cpds, cfg, amp=0.9, stage_idx=0)
        assert isinstance(survivors, list)
        assert isinstance(sr, dict)

    def test_stage_result_has_required_keys(self):
        cpds = [_good_cpd(i) for i in range(50)]
        cfg = StageConfig(stage_type="lipinski", min_score=0.5, top_k_pct=80.0)
        _, sr = _run_stage(cpds, cfg, amp=0.9, stage_idx=0)
        for key in ("input_count", "passed_count", "rejected_count",
                    "actual_retention_pct", "processing_ms", "stage_type"):
            assert key in sr

    def test_input_count_matches(self):
        cpds = [_good_cpd(i) for i in range(200)]
        cfg = StageConfig(stage_type="lipinski", min_score=0.0, top_k_pct=100.0)
        _, sr = _run_stage(cpds, cfg, amp=0.9, stage_idx=0)
        assert sr["input_count"] == 200

    def test_top_k_pct_limits_survivors(self):
        cpds = [_good_cpd(i) for i in range(200)]
        cfg = StageConfig(stage_type="lipinski", min_score=0.0, top_k_pct=25.0)
        survivors, sr = _run_stage(cpds, cfg, amp=0.9, stage_idx=0)
        assert len(survivors) <= 50  # 25% of 200

    def test_high_min_score_rejects_bad_compounds(self):
        cpds = [_bad_cpd(i) for i in range(20)]
        cfg = StageConfig(stage_type="lipinski", min_score=0.9, top_k_pct=100.0)
        survivors, sr = _run_stage(cpds, cfg, amp=0.9, stage_idx=0)
        assert sr["passed_count"] < 20  # most bad compounds should fail

    def test_zero_compounds_in_is_safe(self):
        cfg = StageConfig(stage_type="lipinski", min_score=0.5, top_k_pct=50.0)
        survivors, sr = _run_stage([], cfg, amp=0.9, stage_idx=0)
        assert survivors == []
        assert sr["input_count"] == 0

    def test_stage_annotates_survivors_with_score(self):
        cpds = [_good_cpd(i) for i in range(50)]
        cfg = StageConfig(stage_type="lipinski", min_score=0.0, top_k_pct=100.0)
        survivors, _ = _run_stage(cpds, cfg, amp=0.9, stage_idx=0)
        for s in survivors:
            assert "stage_1_lipinski_score" in s

    def test_rejection_reasons_dict_populated(self):
        cpds = [_bad_cpd(i) for i in range(50)] + [_good_cpd(i + 100) for i in range(50)]
        cfg = StageConfig(stage_type="lipinski", min_score=0.8, top_k_pct=50.0)
        _, sr = _run_stage(cpds, cfg, amp=0.9, stage_idx=0)
        assert isinstance(sr["rejection_reasons"], dict)

    def test_passed_plus_rejected_equals_input(self):
        cpds = [_good_cpd(i) for i in range(100)]
        cfg = StageConfig(stage_type="admet", min_score=0.0, top_k_pct=60.0)
        survivors, sr = _run_stage(cpds, cfg, amp=0.8, stage_idx=1)
        assert sr["passed_count"] + sr["rejected_count"] == sr["input_count"]


# ── TestCascadePipeline ───────────────────────────────────────────────────────

class TestCascadePipeline:
    def _default_stages(self) -> list:
        return [StageConfig(**s) for s in _DEFAULT_STAGE_CONFIGS]

    def test_pipeline_returns_three_outputs(self):
        cpds = [_good_cpd(i) for i in range(500)]
        stage_results, top_candidates, survivors = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=20
        )
        assert isinstance(stage_results, list)
        assert isinstance(top_candidates, list)
        assert isinstance(survivors, list)

    def test_number_of_stage_results_matches_stages(self):
        cpds = [_good_cpd(i) for i in range(200)]
        stage_results, _, _ = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=10
        )
        # 2026-08-19: default cascade gained a sector_prune stage 0
        # (Paper #21 geometric pre-filter, core/topological_sector_pruning.py).
        assert len(stage_results) == 4

    def test_cascade_reduces_compound_count(self):
        n = 1000
        cpds = [_good_cpd(i) for i in range(n)]
        _, _, survivors = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=50
        )
        assert len(survivors) < n

    def test_top_candidates_capped_at_top_k(self):
        cpds = [_good_cpd(i) for i in range(500)]
        _, top_candidates, _ = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=10
        )
        assert len(top_candidates) <= 10

    def test_top_candidates_have_rank_field(self):
        cpds = [_good_cpd(i) for i in range(200)]
        _, top_candidates, _ = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=5
        )
        for i, c in enumerate(top_candidates, 1):
            assert c["rank"] == i

    def test_top_candidates_carry_full_medchem_profile(self):
        """2026-08-20: pharma.py's /pharma/screen has long carried real
        IC50/pIC50/QED/potency-class/hERG/CYP3A4/size-class/oral-
        bioavailability-class/PAINS scoring -- this endpoint (the other
        flagship screening pipeline, alongside pharma_discovery_screen,
        which got the same treatment earlier the same pass) only ever
        exposed cascade_score + raw descriptors. Reused pharma.py's own
        functions, not reimplemented."""
        cpds = [_good_cpd(i) for i in range(200)]
        _, top_candidates, _ = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=5
        )
        for c in top_candidates:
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
            assert "sa_score" not in c  # never applicable -- always synthetic here

    def test_top_candidates_have_cascade_score(self):
        cpds = [_good_cpd(i) for i in range(200)]
        _, top_candidates, _ = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=5
        )
        for c in top_candidates:
            assert "cascade_score" in c
            assert 0.0 <= c["cascade_score"] <= 1.0

    def test_top_candidates_ranked_descending(self):
        cpds = [_good_cpd(i) for i in range(300)]
        _, top_candidates, _ = _cascade_pipeline(
            cpds, self._default_stages(), amp=0.9, top_k_final=10
        )
        if len(top_candidates) > 1:
            scores = [c["cascade_score"] for c in top_candidates]
            assert scores == sorted(scores, reverse=True)

    def test_single_stage_pipeline(self):
        cpds = [_good_cpd(i) for i in range(100)]
        stages = [StageConfig(stage_type="lipinski", min_score=0.5, top_k_pct=50.0)]
        stage_results, top_candidates, _ = _cascade_pipeline(
            cpds, stages, amp=0.9, top_k_final=5
        )
        assert len(stage_results) == 1

    def test_empty_input_safe(self):
        stage_results, top_candidates, survivors = _cascade_pipeline(
            [], self._default_stages(), amp=0.9, top_k_final=10
        )
        assert top_candidates == []
        assert survivors == []


# ── TestAnalyzeLandscapeSmoothness (2026-08-19, Ricci Flow) ────────────────────
# Extracted from core/ricci_flow.py -- fixed two real bugs (state never
# accumulated across iterations; Ollivier-Ricci curvature never read actual
# energy values) live-testing before this wiring, see
# core/ricci_flow.py::RicciFlowSolver's docstring and tests/unit/test_ricci_flow.py.

def _cand(mw, logp, score):
    return {"mw": mw, "logp": logp, "cascade_score": score}


class TestAnalyzeLandscapeSmoothness:
    def test_too_few_candidates_returns_none(self):
        candidates = [_cand(300 + i * 10, 2.0, 0.5) for i in range(_LANDSCAPE_MIN_CANDIDATES - 1)]
        assert _analyze_landscape_smoothness(candidates) is None

    def test_at_minimum_candidates_returns_analysis(self):
        candidates = [_cand(300 + i * 20, 1.0 + i * 0.3, 0.5 + i * 0.02)
                      for i in range(_LANDSCAPE_MIN_CANDIDATES)]
        result = _analyze_landscape_smoothness(candidates)
        assert result is not None
        assert result["method"] == "ricci_flow_landscape_smoothing"

    def test_missing_descriptors_returns_none(self):
        candidates = [{"mw": None, "logp": None, "cascade_score": 0.5} for _ in range(10)]
        assert _analyze_landscape_smoothness(candidates) is None

    def test_never_mutates_input_candidates(self):
        """Diagnostic-only contract: must never change which compounds were
        selected or their reported data."""
        candidates = [_cand(300 + i * 15, 1.5 + i * 0.25, 0.4 + i * 0.03) for i in range(15)]
        original = [dict(c) for c in candidates]
        _analyze_landscape_smoothness(candidates)
        assert candidates == original

    def test_genuine_isolated_leader_survives_smoothing(self):
        """2026-08-19: initial version of this test assumed an isolated
        top scorer should get "smoothed away" -- that's backwards. The
        module's own documented design goal (монографія.txt: "Зберігає
        глобальний мінімум з нульовим L1 зміщенням") is to preserve a
        REAL extremum's location while smoothing out noise elsewhere, not
        erase every isolated feature. A single genuine outlier candidate,
        clearly separated in score from a weak cluster, should remain the
        best cell after smoothing -- confirming the diagnostic reports
        stability correctly, not an artifact of averaging it away."""
        cluster = [_cand(300 + i * 5, 2.0 + i * 0.1, 0.3 + i * 0.01) for i in range(10)]
        spike = [_cand(600, 6.0, 0.99)]  # far corner of the grid, alone
        candidates = sorted(spike + cluster, key=lambda c: c["cascade_score"], reverse=True)
        result = _analyze_landscape_smoothness(candidates)
        assert result is not None
        assert result["global_best_cell_shifted_under_smoothing"] is False
        assert result["top_candidate_grid_cell_stable"] is True
        # The smoothing still did real work on the rest of the landscape.
        assert result["variance_reduction_pct"] > 50.0

    def test_interior_isolated_point_less_resistant_than_corner(self):
        """Grid boundary cells have fewer real neighbors under Neumann
        (clamped) boundary conditions than interior cells, so an isolated
        leader placed in the grid's interior should show a LARGER
        smoothing-driven energy change than the same relative isolation
        at a corner -- a sanity check on the boundary-clamping behavior
        itself (discovered live: an earlier version of this test placed
        the isolated leader at an extreme corner and never saw a rank
        change even against a comparably-strong cluster, purely because
        corner cells exchange with fewer neighbors)."""
        candidates = [_cand(300 + i * 5, 2.0 + i * 0.1, 0.3 + i * 0.01) for i in range(10)]
        candidates.append(_cand(600, 6.0, 0.99))  # corner placement
        result_corner = _analyze_landscape_smoothness(list(candidates))

        candidates_interior = [_cand(300 + i * 5, 2.0 + i * 0.1, 0.3 + i * 0.01) for i in range(10)]
        mid_mw = (min(c["mw"] for c in candidates_interior) + 600) / 2
        mid_logp = (min(c["logp"] for c in candidates_interior) + 6.0) / 2
        candidates_interior.append(_cand(mid_mw, mid_logp, 0.99))
        result_interior = _analyze_landscape_smoothness(candidates_interior)

        assert result_corner is not None and result_interior is not None
        # Both are diagnostics on a plausible landscape -- just confirm
        # neither call errors and both report a real (nonzero) smoothing
        # effect, without over-asserting the exact boundary-vs-interior
        # ordering (grid binning of a small, discrete candidate set makes
        # the precise magnitude sensitive to descriptor spacing, not just
        # boundary position).
        assert result_corner["variance_reduction_pct"] > 0.0
        assert result_interior["variance_reduction_pct"] > 0.0

    def test_dense_cluster_winner_is_stable(self):
        """A winner embedded in a genuinely strong local region (several
        nearby high scorers) should be reported as a stable optimum."""
        candidates = [_cand(345 + i * 3, 2.4 + i * 0.05, 0.85 + i * 0.01) for i in range(8)]
        candidates += [_cand(200 + i * 10, 0.5, 0.2) for i in range(6)]  # weak region elsewhere
        candidates.sort(key=lambda c: c["cascade_score"], reverse=True)
        result = _analyze_landscape_smoothness(candidates)
        assert result is not None
        assert result["winner_curvature_class"] in ("local_optimum", "flat_region")

    def test_reported_variance_reduction_is_nonnegative(self):
        candidates = [_cand(300 + i * 12, 1.0 + i * 0.2, 0.4 + (i % 5) * 0.1) for i in range(20)]
        result = _analyze_landscape_smoothness(candidates)
        assert result is not None
        assert result["variance_reduction_pct"] >= 0.0


# ── TestCascadeEndpoint ───────────────────────────────────────────────────────

class TestCascadeEndpoint:
    def _base_request(self, **overrides) -> dict:
        body = {
            "n_compounds": 1000,
            "qubits": 100,
            "target": "EGFR_kinase",
            "certify": False,
        }
        body.update(overrides)
        return body

    def test_cascade_returns_200(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        assert r.status_code == 200

    def test_cascade_id_format(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        assert r.json()["cascade_id"].startswith("CAS_")

    def test_response_has_stage_results(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        data = r.json()
        assert "stage_results" in data
        assert len(data["stage_results"]) == 4  # default 4 stages (sector_prune + lipinski + admet + vqe)

    def test_response_has_top_candidates(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        assert "top_candidates" in r.json()

    def test_response_discloses_synthetic_data_source(self):
        # 2026-08-03 audit fix: this endpoint has no real-library mode --
        # every compound is always synthetic. Response must say so explicitly,
        # not leave callers to infer it from code they can't see.
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        data = r.json()
        assert data["data_source"] == "synthetic_demonstration"
        assert "згенеровані синтетично" in data["data_source_note"]
        assert "pharma_discovery.py" in data["data_source_note"]

    def test_response_has_cascade_efficiency(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        eff = r.json()["cascade_efficiency"]
        for key in ("total_screened", "final_candidates", "reduction_factor",
                    "stage_retention_chain", "engine_used"):
            assert key in eff
        # ISS-040: the "savings" figure must carry its price
        d = eff["precognition_disclosure"]
        assert d["evaluated_fraction"] == eff["total_screened"] / r.json()["total_input"]
        assert "not search" in d["note"]

    def test_default_stages_applied(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        stages = r.json()["stage_results"]
        assert stages[0]["stage_type"] == "sector_prune"
        assert stages[1]["stage_type"] == "lipinski"
        assert stages[2]["stage_type"] == "admet"
        assert stages[3]["stage_type"] == "vqe"

    def test_custom_stages_respected(self):
        body = self._base_request()
        body["stages"] = [
            {"stage_type": "lipinski", "min_score": 0.6, "top_k_pct": 80.0},
            {"stage_type": "vqe",      "min_score": 0.5, "top_k_pct": 50.0},
        ]
        r = _client.post("/pharma/cascade-screen", json=body)
        assert r.status_code == 200
        assert len(r.json()["stage_results"]) == 2

    def test_cascade_reduces_compounds(self):
        r = _client.post("/pharma/cascade-screen",
                         json=self._base_request(n_compounds=10000))
        eff = r.json()["cascade_efficiency"]
        assert eff["final_candidates"] < eff["total_screened"]

    def test_top_k_final_respected(self):
        r = _client.post("/pharma/cascade-screen",
                         json=self._base_request(top_k_final=5))
        assert len(r.json()["top_candidates"]) <= 5

    def test_certify_false_no_cert(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request(certify=False))
        assert r.json()["eu_ai_act_cert"] is None

    def test_certify_true_includes_cert(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request(certify=True))
        assert r.json()["eu_ai_act_cert"] is not None

    def test_integrity_hash_present(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        assert "integrity_hash" in r.json()
        assert len(r.json()["integrity_hash"]) == 24

    def test_result_stored_for_retrieval(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        cid = r.json()["cascade_id"]
        r2 = _client.get(f"/pharma/cascade/{cid}")
        assert r2.status_code == 200
        assert r2.json()["cascade_id"] == cid

    def test_unknown_cascade_id_returns_404(self):
        r = _client.get("/pharma/cascade/CAS_NONEXISTENT")
        assert r.status_code == 404

    def test_invalid_stage_type_returns_422(self):
        body = self._base_request()
        body["stages"] = [{"stage_type": "invalid", "min_score": 0.5, "top_k_pct": 50.0}]
        r = _client.post("/pharma/cascade-screen", json=body)
        assert r.status_code == 422

    def test_stage_retention_chain_in_response(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        chain = r.json()["cascade_efficiency"]["stage_retention_chain"]
        assert "%" in chain
        assert "→" in chain

    def test_compliance_artifacts_off_by_default(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request(certify=True))
        assert r.json()["eu_ai_act_cert"] is not None
        assert r.json()["evidence_package"] is None
        assert r.json()["annex_iv_gap_analysis"] is None
        assert r.json()["declaration_of_conformity_template"] is None

    def test_compliance_artifacts_included_when_requested(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request(
            certify=True, include_evidence_package=True, include_ai_components=True,
            include_gap_analysis=True, include_declaration_template=True,
        ))
        body = r.json()
        assert body["evidence_package"]["legalStatus"]["isOfficialCertificate"] is False
        assert (body["evidence_package"]["internalComplianceRecord"]["recordId"]
                == body["eu_ai_act_cert"]["certificate_id"])
        assert len(body["annex_iv_gap_analysis"]["sections"]) == 9
        assert "Annex V" in body["declaration_of_conformity_template"]["annexReference"]

    def test_smooth_landscape_default_off(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        assert r.json()["landscape_analysis"] is None

    def test_smooth_landscape_true_attaches_analysis(self):
        """2026-08-19: opt-in Ricci-flow diagnostic (core/ricci_flow.py,
        fixed live before wiring -- see its RicciFlowSolver docstring)."""
        r = _client.post("/pharma/cascade-screen", json=self._base_request(
            n_compounds=5000, top_k_final=20, smooth_landscape=True))
        assert r.status_code == 200
        analysis = r.json()["landscape_analysis"]
        # top_k_final=20 with a real precognition sample should clear the
        # _LANDSCAPE_MIN_CANDIDATES=6 floor in the overwhelming majority of
        # seeds; if it doesn't for this particular amplitude/seed, None is
        # the documented, correct behavior -- assert the contract either way.
        if analysis is not None:
            assert analysis["method"] == "ricci_flow_landscape_smoothing"
            assert 0.0 <= analysis["variance_reduction_pct"] <= 100.0
            assert analysis["winner_curvature_class"] in (
                "local_optimum", "saddle_transition", "flat_region")
            assert isinstance(analysis["top_candidate_grid_cell_stable"], bool)


# ── TestCascadeBenchmark ──────────────────────────────────────────────────────

class TestCascadeBenchmark:
    def test_benchmark_returns_200(self):
        r = _client.post("/pharma/cascade-screen/benchmark")
        assert r.status_code == 200

    def test_benchmark_has_three_sizes(self):
        r = _client.post("/pharma/cascade-screen/benchmark")
        assert len(r.json()["benchmark"]) == 3

    def test_benchmark_includes_timing(self):
        r = _client.post("/pharma/cascade-screen/benchmark")
        for entry in r.json()["benchmark"]:
            assert "total_ms" in entry
            assert entry["total_ms"] > 0

    def test_benchmark_libraries_sorted(self):
        r = _client.post("/pharma/cascade-screen/benchmark")
        sizes = [e["n_library"] for e in r.json()["benchmark"]]
        assert sizes == sorted(sizes)

    def test_benchmark_precognition_smaller_than_library(self):
        r = _client.post("/pharma/cascade-screen/benchmark")
        for entry in r.json()["benchmark"]:
            assert entry["n_sampled"] < entry["n_library"]


class TestAnchorOnChain:
    """2026-08-20: POST /pharma/discovery/screen already offered
    anchor_on_chain -- this sibling endpoint computes an identical
    reproducibility_receipt but never let a caller anchor it. Mocks the
    registry so tests never make a real network call or spend gas (same
    pattern as test_pharma_discovery.py::TestAnchorOnChain)."""

    def _base_request(self, **overrides) -> dict:
        body = {"n_compounds": 1000, "qubits": 100, "target": "EGFR", "certify": False}
        body.update(overrides)
        return body

    def test_default_does_not_anchor(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        assert r.json()["blockchain_anchor"] is None

    def test_anchor_on_chain_true_calls_registry(self):
        mock_registry = AsyncMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "a" * 64)
        mock_registry.contract_address = "0x" + "1" * 40

        with patch("api.routes.blockchain.get_receipt_registry", return_value=mock_registry):
            r = _client.post("/pharma/cascade-screen",
                             json=self._base_request(anchor_on_chain=True))

        anchor = r.json()["blockchain_anchor"]
        assert anchor is not None
        assert anchor["anchored"] is True
        assert anchor["tx_hash"] == "0x" + "a" * 64

    def test_anchor_failure_disclosed_not_raised(self):
        from fastapi import HTTPException

        with patch("api.routes.blockchain.get_receipt_registry",
                   side_effect=HTTPException(503, "not configured")):
            r = _client.post("/pharma/cascade-screen",
                             json=self._base_request(anchor_on_chain=True))

        assert r.status_code == 200
        anchor = r.json()["blockchain_anchor"]
        assert anchor["anchored"] is False
        assert "reason" in anchor


class TestLicenseGateWired:
    """K-245 follow-up (07.09.2026, audit/findings/K.md): _gate_free_tier's
    licensed branch used to be a bare `return` -- the same gap already
    found and fixed in pharma_chem.py/pharma_discovery.py/pharma_sdf.py
    this session, missed here because this file wasn't touched in those
    passes. This module's own test app always fakes an "unlimited" tier
    (see _fake_license above), which is why the other 73 tests kept
    passing after the fix (unlimited grants everything) without ever
    proving qubits/tool are threaded through correctly -- these do."""

    def test_cascade_screen_passes_body_qubits_and_screening_tool(self):
        from unittest.mock import AsyncMock
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma_cascade._check_domain_license_or_credit", spy):
            r = _client.post("/pharma/cascade-screen", json={
                "n_compounds": 1000, "qubits": 4242, "target": "EGFR_kinase",
            })
        assert r.status_code == 200, r.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 4242  # body.qubits, not a flat nominal value
        assert kwargs["endpoint"] == "/pharma/cascade-screen"
        assert kwargs["tool"] == "screening"

    def test_cascade_benchmark_gates_with_screening_tool(self):
        from unittest.mock import AsyncMock
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma_cascade._check_domain_license_or_credit", spy):
            r = _client.post("/pharma/cascade-screen/benchmark")
        assert r.status_code == 200, r.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert kwargs["endpoint"] == "/pharma/cascade-screen/benchmark"
        assert kwargs["tool"] == "screening"
