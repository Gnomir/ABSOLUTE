# -*- coding: utf-8 -*-
"""
Unit tests for api/routes/pharma_prefilter.py + api/utils/prefilter_jobs.py —
the Batch Grover Pre-Filter (K-249, 11.09.2026, audit/findings/K.md).

Integrates a partner-designed prototype (never physically implemented,
SQLite+Parquet) using the REAL engine instead of a duplicate reimplementation:
_amplitude()/_dominant() (api/routes/_engine_shared.py), parse_smiles()
(api/utils/cheminformatics.py), _pains_alert (api/routes/pharma.py),
_lipinski (api/routes/pharma_library.py). These tests exercise the CSV
parsing/scoring logic directly against the real helpers (not mocked) and
the route layer with the DB/job-queue functions mocked (matching
test_pharma_vqe_universal.py's convention).
"""
import gzip
import os

import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI

_DEFAULT_TEST_USER = "prefilter_test@example.com"

ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
CAFFEINE = "Cn1cnc2c1c(=O)n(c(=O)n2C)C"


async def _fake_default_user(request):
    return {"user_id": _DEFAULT_TEST_USER, "sub": _DEFAULT_TEST_USER}


@pytest.fixture(scope="module")
def app():
    from api.routes.pharma_prefilter import router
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


# ── CSV parsing helper ───────────────────────────────────────────────────────

class TestParsePrefilterCsv:
    def test_parses_id_and_smiles(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = _csv_bytes([("mol_1", ASPIRIN), ("mol_2", CAFFEINE)])
        candidates = _parse_prefilter_csv(content, "batch.csv")
        assert candidates == [("mol_1", ASPIRIN), ("mol_2", CAFFEINE)]

    def test_auto_generates_id_when_column_absent(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = ("smiles\n" + ASPIRIN + "\n" + CAFFEINE + "\n").encode("utf-8")
        candidates = _parse_prefilter_csv(content, "batch.csv")
        assert candidates == [("CMP_00000001", ASPIRIN), ("CMP_00000002", CAFFEINE)]

    def test_gz_transparently_decompressed(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        raw = _csv_bytes([("mol_1", ASPIRIN)])
        gz_content = gzip.compress(raw)
        candidates = _parse_prefilter_csv(gz_content, "batch.csv.gz")
        assert candidates == [("mol_1", ASPIRIN)]

    def test_missing_smiles_column_raises(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = b"id,name\nmol_1,Aspirin\n"
        with pytest.raises(ValueError, match="smiles"):
            _parse_prefilter_csv(content, "batch.csv")

    def test_blank_smiles_rows_skipped(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = ("id,smiles\nmol_1,\nmol_2," + ASPIRIN + "\n").encode("utf-8")
        candidates = _parse_prefilter_csv(content, "batch.csv")
        assert candidates == [("mol_2", ASPIRIN)]

    def test_no_valid_rows_raises(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = b"id,smiles\n"
        with pytest.raises(ValueError, match="No valid rows"):
            _parse_prefilter_csv(content, "batch.csv")


# ── run_prefilter_job scoring logic (real engine, DB writes mocked) ─────────

class TestRunPrefilterJobScoring:
    """Exercises the real _amplitude/_dominant/parse_smiles/_lipinski/
    _pains_alert chain -- only the Postgres writes are mocked."""

    @pytest.mark.asyncio
    async def test_high_dim_n_retains_lipinski_passing_compounds(self):
        from api.utils.prefilter_jobs import run_prefilter_job

        completed = {}

        async def _fake_mark_completed(job_id, stats, results):
            completed["stats"] = stats
            completed["results"] = results

        with patch("api.utils.prefilter_jobs.mark_running", AsyncMock()), \
             patch("api.utils.prefilter_jobs.mark_completed", _fake_mark_completed), \
             patch("api.utils.prefilter_jobs.mark_failed", AsyncMock()) as mock_failed:
            await run_prefilter_job(
                "job-1", [("mol_1", ASPIRIN), ("mol_2", CAFFEINE)],
                min_score=0.85, top_k=100, pharmacophore_dim_n=78.0,
            )

        mock_failed.assert_not_called()
        assert completed["stats"]["total_input"] == 2
        assert completed["stats"]["total_retained"] == 2
        ids = {r["compound_id"] for r in completed["results"]}
        assert ids == {"mol_1", "mol_2"}
        for r in completed["results"]:
            assert 0.0 <= r["score_p"] <= 1.0
            assert r["mw"] is not None

    @pytest.mark.asyncio
    async def test_low_dim_n_below_min_score_retains_nothing(self):
        """n=1 -> score_p ~= 0.707 (live-verified), below the default 0.85
        min_score -- every candidate is excluded regardless of Lipinski
        status, matching the prototype's own base_score_p-gates-everything
        design (K-249)."""
        from api.utils.prefilter_jobs import run_prefilter_job

        completed = {}

        async def _fake_mark_completed(job_id, stats, results):
            completed["stats"] = stats
            completed["results"] = results

        with patch("api.utils.prefilter_jobs.mark_running", AsyncMock()), \
             patch("api.utils.prefilter_jobs.mark_completed", _fake_mark_completed), \
             patch("api.utils.prefilter_jobs.mark_failed", AsyncMock()):
            await run_prefilter_job(
                "job-2", [("mol_1", ASPIRIN)],
                min_score=0.85, top_k=100, pharmacophore_dim_n=1.0,
            )

        assert completed["stats"]["total_retained"] == 0
        assert completed["results"] == []

    @pytest.mark.asyncio
    async def test_invalid_smiles_skipped_not_failed(self):
        from api.utils.prefilter_jobs import run_prefilter_job

        completed = {}

        async def _fake_mark_completed(job_id, stats, results):
            completed["stats"] = stats
            completed["results"] = results

        with patch("api.utils.prefilter_jobs.mark_running", AsyncMock()), \
             patch("api.utils.prefilter_jobs.mark_completed", _fake_mark_completed), \
             patch("api.utils.prefilter_jobs.mark_failed", AsyncMock()) as mock_failed:
            await run_prefilter_job(
                "job-3", [("bad_1", "NOT_A_REAL_SMILES_!!!"), ("mol_1", ASPIRIN)],
                min_score=0.85, top_k=100, pharmacophore_dim_n=78.0,
            )

        mock_failed.assert_not_called()
        assert completed["stats"]["total_input"] == 2
        assert completed["stats"]["total_retained"] == 1
        assert completed["results"][0]["compound_id"] == "mol_1"

    @pytest.mark.asyncio
    async def test_top_k_truncates_survivors(self):
        from api.utils.prefilter_jobs import run_prefilter_job

        completed = {}

        async def _fake_mark_completed(job_id, stats, results):
            completed["stats"] = stats
            completed["results"] = results

        candidates = [(f"mol_{i}", ASPIRIN) for i in range(5)]
        with patch("api.utils.prefilter_jobs.mark_running", AsyncMock()), \
             patch("api.utils.prefilter_jobs.mark_completed", _fake_mark_completed), \
             patch("api.utils.prefilter_jobs.mark_failed", AsyncMock()):
            await run_prefilter_job(
                "job-4", candidates, min_score=0.85, top_k=2, pharmacophore_dim_n=78.0,
            )

        assert completed["stats"]["total_retained"] == 2
        assert len(completed["results"]) == 2


# ── Upload endpoint ───────────────────────────────────────────────────────────

class TestUploadEndpoint:
    def _upload(self, client, content, filename="batch.csv", **form):
        return client.post(
            "/api/v1/pharma/prefilter/upload",
            files={"file": (filename, content, "text/csv")},
            data=form,
        )

    def test_rejects_unsupported_extension(self, client):
        resp = self._upload(client, b"whatever", filename="batch.pdf")
        assert resp.status_code == 400

    def test_rejects_oversized_file(self, client):
        big = b"id,smiles\n" + (b"x," + ASPIRIN.encode() + b"\n") * 1  # small file
        with patch("api.routes.pharma_prefilter._MAX_UPLOAD_BYTES", 5):
            resp = self._upload(client, big)
        assert resp.status_code == 400

    def test_rejects_invalid_csv(self, client):
        resp = self._upload(client, b"id,name\nmol_1,Aspirin\n")
        assert resp.status_code == 400

    def test_license_gate_wired_with_real_row_count_and_screening_tool(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN), ("mol_2", CAFFEINE)])
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit", spy), \
             patch("api.routes.pharma_prefilter.create_job", AsyncMock(return_value="job-x")), \
             patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()):
            resp = self._upload(client, content)

        assert resp.status_code == 202, resp.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 2 * 5  # len(candidates) * 5
        assert kwargs["endpoint"] == "/pharma/prefilter/upload"
        assert kwargs["tool"] == "screening"

    def test_success_returns_202_and_job_id(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            with patch("api.routes.pharma_prefilter.create_job",
                       AsyncMock(return_value="job-abc")) as mock_create:
                with patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()):
                    resp = self._upload(content=content, client=client, min_score="0.9", top_k="50")

        assert resp.status_code == 202
        body = resp.json()
        assert body["job_id"] == "job-abc"
        assert body["status"] == "ok"
        assert body["job_status"] == "queued"
        assert body["total_input"] == 1
        # min_score/top_k actually reached create_job, not silently dropped
        _, kwargs = mock_create.call_args
        assert kwargs["min_score"] == 0.9
        assert kwargs["top_k"] == 50


# ── Jobs list/detail ──────────────────────────────────────────────────────────

class TestListJobs:
    def test_returns_job_history(self, client):
        with patch("api.routes.pharma_prefilter.list_jobs", AsyncMock(return_value=[
            {"job_id": "job-1", "status": "completed", "total_retained": 3},
            {"job_id": "job-2", "status": "queued", "total_retained": None},
        ])):
            resp = client.get("/api/v1/pharma/prefilter/jobs")
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] == 2
        assert body["jobs"][0]["job_id"] == "job-1"


class TestGetJob:
    def test_not_found_returns_404(self, client):
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=None)):
            resp = client.get("/api/v1/pharma/prefilter/jobs/missing")
        assert resp.status_code == 404

    def test_other_account_job_returns_403(self, client):
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": "someone_else@example.com", "status": "completed",
        })):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-1")
        assert resp.status_code == 403

    def test_own_job_returns_200(self, client):
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": _DEFAULT_TEST_USER, "status": "completed",
            "total_retained": 5, "results": [],
        })):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-1")
        assert resp.status_code == 200
        assert resp.json()["total_retained"] == 5
