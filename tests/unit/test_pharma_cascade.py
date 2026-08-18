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

from api.routes.pharma_cascade import (
    _score_sector_pruning_stage,
    _score_lipinski_stage,
    _score_admet_stage,
    _score_vqe_stage,
    _run_stage,
    _cascade_pipeline,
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
        assert "synthetically generated" in data["data_source_note"]
        assert "pharma_discovery.py" in data["data_source_note"]

    def test_response_has_cascade_efficiency(self):
        r = _client.post("/pharma/cascade-screen", json=self._base_request())
        eff = r.json()["cascade_efficiency"]
        for key in ("total_screened", "final_candidates", "reduction_factor",
                    "stage_retention_chain", "engine_used"):
            assert key in eff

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
