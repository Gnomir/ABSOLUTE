# -*- coding: utf-8 -*-
"""
Unit tests for api/routes/pharma_unified_pipeline.py + api/utils/
unified_pipeline_jobs.py -- the unified Discovery+Pre-Filter pipeline
(K-294, 15.09.2026, audit/findings/K.md; partner: "Потрібно об'єднати
діскавері з пре-фільтром... це один інструмент з єтапами").

Exercises the real cascade (api.utils.prefilter_jobs.run_cascade_stages)
and the real Discovery scoring tail (api.routes.pharma_discovery.
score_and_enrich_compounds) together, on real molecules -- only the
Postgres writes are mocked, same convention as test_pharma_prefilter.py's
TestRunPrefilterJobCascade / test_pharma_discovery.py's TestPipeline.
"""
import os

import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI

_DEFAULT_TEST_USER = "unified_pipeline_test@example.com"

ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
CAFFEINE = "Cn1cnc2c1c(=O)n(c(=O)n2C)C"
DEFAULT_POCKET_VOLUME = 250.0


async def _fake_default_user(request):
    return {"user_id": _DEFAULT_TEST_USER, "sub": _DEFAULT_TEST_USER}


@pytest.fixture(scope="module")
def app():
    from api.routes.pharma_unified_pipeline import router
    _app = FastAPI()
    _app.include_router(router, prefix="/api/v1")
    return _app


@pytest.fixture(scope="module")
def client(app):
    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_default_user):
        yield TestClient(app, raise_server_exceptions=False)


def _csv_bytes(rows, header="id,smiles"):
    lines = [header] + [",".join(r) for r in rows]
    return ("\n".join(lines) + "\n").encode("utf-8")


# ── run_unified_pipeline_job (real cascade + real Discovery scoring) ───────

async def _run_job(job_id, candidates, curated_target=None, min_score=0.85,
                    top_k=100, pharmacophore_dim_n=78.0,
                    target_pocket_volume=DEFAULT_POCKET_VOLUME,
                    qubits=512, certify=False, pareto_select=False):
    from api.utils.unified_pipeline_jobs import run_unified_pipeline_job
    completed = {}
    failed = {}

    async def _fake_mark_completed(jid, stats, results):
        completed["stats"] = stats
        completed["results"] = results

    async def _fake_mark_failed(jid, error):
        failed["error"] = error

    with patch("api.utils.unified_pipeline_jobs.mark_running", AsyncMock()), \
         patch("api.utils.unified_pipeline_jobs.mark_completed", _fake_mark_completed), \
         patch("api.utils.unified_pipeline_jobs.mark_failed", _fake_mark_failed):
        await run_unified_pipeline_job(
            job_id, candidates, min_score, top_k, pharmacophore_dim_n,
            target_pocket_volume, curated_target, False, "PAINS", False,
            "full", False, qubits, certify, "test-system",
            False, 0.15,  # soft_margin_gating, soft_margin_threshold (K-298)
            pareto_select,
            False, False, False, False, False,
        )
    assert not failed, f"job failed unexpectedly: {failed.get('error')}"
    return completed


class TestRunUnifiedPipelineJob:
    @pytest.mark.asyncio
    async def test_real_molecules_carry_fields_from_both_systems(self):
        """Merged output must have BOTH prefilter-origin fields
        (delta_g_kcal_mol, pains_alert -- Stage 0-2) AND Discovery-origin
        fields (admet, ic50_nm, qed_score, potency_class -- Stage 5-7)."""
        completed = await _run_job(
            "job-1", [("mol_1", ASPIRIN, 78.0), ("mol_2", CAFFEINE, 78.0)],
        )
        stats = completed["stats"]
        assert stats["total_input"] == 2
        assert stats["stage0_survivors"] == 2
        assert stats["stage2_survivors"] == 2
        assert stats["total_retained"] == 2
        assert stats["holomisha_certainty"] is not None
        assert stats["precision_proof_hash"]

        results = completed["results"]
        assert len(results) == 2
        for r in results:
            # Stage 0-2 (pre-filter) fields
            assert r["delta_g_kcal_mol"] is not None
            # Stage 5-7 (Discovery) fields
            assert r["admet"] is not None
            assert r["ic50_nm"] is not None
            assert r["qed_score"] is not None
            assert r["potency_class"] is not None
            assert 0.0 <= r["score"]

    @pytest.mark.asyncio
    async def test_curated_target_enables_target_aware_ranking(self):
        """ASPIRIN/CAFFEINE (not ERLOTINIB -- real kinase inhibitors like
        Erlotinib/Gefitinib trip the pre-filter's property-based PAINS
        approximation at Stage 0, same documented behavior as
        test_pharma_prefilter.py's TestTargetAwareTanimotoBoostCascade,
        so this test uses molecules already proven to survive Stage 0-2)."""
        completed = await _run_job(
            "job-2", [("mol_1", ASPIRIN, 78.0), ("mol_2", CAFFEINE, 78.0)],
            curated_target="EGFR",
        )
        results = completed["results"]
        assert len(results) == 2
        for r in results:
            assert r["target_similarity"] is not None
            assert 0.0 <= r["target_similarity"] <= 1.0

    @pytest.mark.asyncio
    async def test_unknown_curated_target_falls_back_gracefully(self):
        """No matching curated key -> target_similarity_scores_batch returns
        all-None -> job must still complete via the generic-scoring
        fallback, not crash."""
        completed = await _run_job(
            "job-3", [("mol_1", ASPIRIN, 78.0)], curated_target="NOT_A_REAL_TARGET",
        )
        assert completed["stats"]["total_retained"] == 1
        assert completed["results"][0]["target_similarity"] is None

    @pytest.mark.asyncio
    async def test_zero_stage2_survivors_completes_honestly_without_discovery_stages(self):
        """n=1 dim -> Hilbert score far below min_score -- Stage 1 empties
        the pool before Discovery's Stage 3-8 ever runs."""
        completed = await _run_job(
            "job-4", [("mol_1", ASPIRIN, 1.0)], pharmacophore_dim_n=1.0,
        )
        stats = completed["stats"]
        assert stats["stage1_survivors"] == 0
        assert stats["total_retained"] == 0
        assert stats["holomisha_certainty"] is None
        assert completed["results"] == []

    @pytest.mark.asyncio
    async def test_top_k_bounds_survivors_carried_into_discovery_stages(self):
        candidates = [(f"mol_{i}", ASPIRIN, 78.0) for i in range(5)]
        completed = await _run_job("job-5", candidates, top_k=2)
        assert completed["stats"]["stage2_survivors"] == 2
        assert len(completed["results"]) == 2

    @pytest.mark.asyncio
    async def test_certify_true_issues_a_real_certificate(self):
        completed = await _run_job(
            "job-6", [("mol_1", ASPIRIN, 78.0)], certify=True,
        )
        assert completed["stats"]["eu_ai_act_certificate"] is not None
        assert "certificate_id" in completed["stats"]["eu_ai_act_certificate"]

    @pytest.mark.asyncio
    async def test_pareto_select_marks_leads(self):
        candidates = [(f"mol_{i}", ASPIRIN, 78.0) for i in range(3)]
        completed = await _run_job("job-7", candidates, pareto_select=True)
        assert completed["stats"]["pareto_optimal_count"] is not None
        assert all("is_pareto_optimal" in r for r in completed["results"])

    @pytest.mark.asyncio
    async def test_novelty_score_present_on_results(self):
        """K-296 follow-up (18.09.2026): novelty_score (core/
        approved_drug_novelty.py) is computed inside score_and_enrich_
        compounds() -- shared by both the standalone Discovery endpoint
        and this unified pipeline (K-294) -- but the unified path's own
        DB write/response mapping originally didn't carry the field
        through. Skips if the reference asset isn't built."""
        from core.approved_drug_novelty import novelty_scores_batch as _nsb
        if _nsb(["C"])[0] is None:
            pytest.skip("requires core/ml_models/approved_drug_reference.joblib "
                        "(run scripts/build_approved_drug_reference.py)")
        completed = await _run_job(
            "job-8", [("mol_1", ASPIRIN, 78.0), ("mol_2", CAFFEINE, 78.0)],
        )
        assert all("novelty_score" in r for r in completed["results"])
        assert all(r["novelty_score"] is not None for r in completed["results"])
        assert all(0.0 <= r["novelty_score"] <= 1.0 for r in completed["results"])

    @pytest.mark.asyncio
    async def test_admet_ml_fields_present_on_results(self):
        """K-304 (18.09.2026, pre-deployment audit): same gap class as
        K-296 follow-up above -- K-301's real hERG/DILI/CNS ADMET ML
        fields (herg_risk_source, p_herg_blocker, hepatotoxicity_risk,
        p_dili, bbb_class, p_bbb_plus) are computed inside score_and_
        enrich_compounds() -- shared by both the standalone Discovery
        endpoint and this unified pipeline (K-294) -- but the unified
        path's own DB write/response mapping never carried these 6
        fields through (predates K-301). Only 2 leads requested, well
        under _ML_ADMET_MAX_SAMPLE, so both should be ML-scored when
        the model artifacts are available."""
        from core.dili_herg_predictor import models_available as _herg_dili_available
        if not _herg_dili_available():
            pytest.skip("requires trained model artifacts for dili_herg_predictor")
        completed = await _run_job(
            "job-9", [("mol_1", ASPIRIN, 78.0), ("mol_2", CAFFEINE, 78.0)],
        )
        for key in ("herg_risk_source", "p_herg_blocker", "hepatotoxicity_risk",
                    "p_dili", "bbb_class", "p_bbb_plus"):
            assert all(key in r for r in completed["results"])
        assert all(r["herg_risk_source"] == "ml" for r in completed["results"])
        assert all(r["p_herg_blocker"] is not None for r in completed["results"])
        assert all(r["bbb_class"] in ("CNS+", "CNS-") for r in completed["results"])


# ── Upload endpoint ──────────────────────────────────────────────────────

class TestUploadEndpoint:
    def _upload(self, client, content, filename="batch.csv", **form):
        return client.post(
            "/api/v1/pharma/discovery/unified/upload",
            files={"file": (filename, content, "text/csv")},
            data=form,
        )

    def test_rejects_unsupported_extension(self, client):
        resp = self._upload(client, b"whatever", filename="batch.pdf")
        assert resp.status_code == 400

    def test_rejects_oversized_file(self, client):
        big = b"id,smiles\n" + (b"x," + ASPIRIN.encode() + b"\n")
        with patch("api.routes.pharma_unified_pipeline._MAX_UPLOAD_BYTES", 5):
            resp = self._upload(client, big)
        assert resp.status_code == 400

    def test_rejects_invalid_csv(self, client):
        resp = self._upload(client, b"id,name\nmol_1,Aspirin\n")
        assert resp.status_code == 400

    def test_unknown_curated_target_rejected_400(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_unified_pipeline._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = self._upload(client, content, target="NOT_A_REAL_TARGET_XYZ")
        assert resp.status_code == 400

    def test_unknown_structural_filter_rejected_400(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_unified_pipeline._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = self._upload(client, content, structural_filter="NOT_A_REAL_CATALOG")
        assert resp.status_code == 400

    def test_success_returns_202_and_job_id(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN), ("mol_2", CAFFEINE)])
        with patch("api.routes.pharma_unified_pipeline._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")), \
             patch("api.routes.pharma_unified_pipeline.create_job",
                   AsyncMock(return_value="job-abc")) as mock_create, \
             patch("api.routes.pharma_unified_pipeline.run_unified_pipeline_job",
                   AsyncMock()) as mock_run:
            resp = self._upload(client, content, target="EGFR", min_score="0.9", top_k="50")

        assert resp.status_code == 202, resp.text
        body = resp.json()
        assert body["job_id"] == "job-abc"
        assert body["job_status"] == "queued"
        assert body["total_input"] == 2

        _, kwargs = mock_create.call_args
        assert kwargs["target"] == "egfr"
        assert kwargs["min_score"] == 0.9
        assert kwargs["top_k"] == 50

        run_args = mock_run.call_args[0]
        assert run_args[6] == "egfr"  # curated_target positional slot

    def test_license_gate_wired_with_real_row_count(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN), ("mol_2", CAFFEINE)])
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma_unified_pipeline._check_domain_license_or_credit", spy), \
             patch("api.routes.pharma_unified_pipeline.create_job", AsyncMock(return_value="job-x")), \
             patch("api.routes.pharma_unified_pipeline.run_unified_pipeline_job", AsyncMock()):
            resp = self._upload(client, content)
        assert resp.status_code == 202, resp.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 2 * 5
        assert kwargs["endpoint"] == "/pharma/discovery/unified/upload"
        assert kwargs["tool"] == "screening"


class TestListJobs:
    def test_returns_job_history(self, client):
        with patch("api.routes.pharma_unified_pipeline.list_jobs", AsyncMock(return_value=[
            {"job_id": "job-1", "status": "completed", "total_retained": 3},
        ])):
            resp = client.get("/api/v1/pharma/discovery/unified/jobs")
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] == 1
        assert body["jobs"][0]["job_id"] == "job-1"


class TestGetJob:
    def test_not_found_returns_404(self, client):
        with patch("api.routes.pharma_unified_pipeline.get_job", AsyncMock(return_value=None)):
            resp = client.get("/api/v1/pharma/discovery/unified/jobs/missing")
        assert resp.status_code == 404

    def test_other_account_job_returns_403(self, client):
        with patch("api.routes.pharma_unified_pipeline.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": "someone_else@example.com", "status": "completed",
        })):
            resp = client.get("/api/v1/pharma/discovery/unified/jobs/job-1")
        assert resp.status_code == 403

    def test_own_job_returns_200(self, client):
        with patch("api.routes.pharma_unified_pipeline.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": _DEFAULT_TEST_USER, "status": "completed",
            "total_retained": 5, "results": [],
        })):
            resp = client.get("/api/v1/pharma/discovery/unified/jobs/job-1")
        assert resp.status_code == 200
        assert resp.json()["total_retained"] == 5
