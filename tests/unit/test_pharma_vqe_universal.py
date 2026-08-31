# -*- coding: utf-8 -*-
"""
Unit tests for api/routes/pharma_vqe_universal.py — the async job endpoints
for the real ab initio Universal VQE pipeline.
"""
import os
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

_DEFAULT_TEST_USER = "vqe_test@example.com"


async def _fake_default_user(request):
    return {"user_id": _DEFAULT_TEST_USER, "sub": _DEFAULT_TEST_USER}


@pytest.fixture(scope="module")
def app():
    from api.routes.pharma_vqe_universal import router
    _app = FastAPI()
    _app.include_router(router, prefix="/api/v1")
    return _app


@pytest.fixture(scope="module")
def client(app):
    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_default_user):
        yield TestClient(app, raise_server_exceptions=False)


class TestCapabilities:
    def test_returns_200_and_discloses_difference_from_heuristic_vqe(self, client):
        resp = client.get("/api/v1/pharma/ab-initio-vqe/capabilities")
        assert resp.status_code == 200
        body = resp.json()
        assert body["ansatz"] == "UCCSD_singlet"
        assert "differs_from" in body
        assert body["differs_from"]["endpoint"] == "POST /pharma/vqe"
        assert "sto-3g" in body["supported_basis_sets"]


class TestStartJob:
    def test_request_validation_rejects_bad_basis_set(self, client):
        with patch("api.routes.pharma_vqe_universal._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = client.post(
                "/api/v1/pharma/ab-initio-vqe/jobs",
                json={"smiles": "O", "basis_set": "not-a-real-basis"},
            )
        assert resp.status_code == 422

    def test_request_validation_rejects_empty_smiles(self, client):
        with patch("api.routes.pharma_vqe_universal._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = client.post("/api/v1/pharma/ab-initio-vqe/jobs", json={"smiles": ""})
        assert resp.status_code == 422

    def test_qubit_ceiling_above_hard_max_rejected(self, client):
        with patch("api.routes.pharma_vqe_universal._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = client.post(
                "/api/v1/pharma/ab-initio-vqe/jobs",
                json={"smiles": "O", "qubit_ceiling": 999},
            )
        assert resp.status_code == 422

    def test_success_returns_202_and_job_id(self, client):
        with patch("api.routes.pharma_vqe_universal._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            with patch("api.routes.pharma_vqe_universal.create_job",
                       AsyncMock(return_value="vqe-job-abc")) as mock_create:
                with patch("api.routes.pharma_vqe_universal.run_vqe_job", AsyncMock()):
                    resp = client.post(
                        "/api/v1/pharma/ab-initio-vqe/jobs",
                        json={"smiles": "CCO", "basis_set": "sto-3g"},
                    )
        assert resp.status_code == 202
        body = resp.json()
        assert body["job_id"] == "vqe-job-abc"
        assert body["status"] == "queued"
        # smiles/basis_set actually reached create_job, not silently dropped
        sent_payload = mock_create.call_args[0][1]
        assert sent_payload.smiles == "CCO"
        assert sent_payload.basis_set == "sto-3g"


class TestGetJob:
    def test_not_found_returns_404(self, client):
        with patch("api.routes.pharma_vqe_universal.get_job", AsyncMock(return_value=None)):
            resp = client.get("/api/v1/pharma/ab-initio-vqe/jobs/missing")
        assert resp.status_code == 404

    def test_other_account_job_returns_403(self, client):
        with patch("api.routes.pharma_vqe_universal.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": "someone_else@example.com", "status": "completed",
        })):
            resp = client.get("/api/v1/pharma/ab-initio-vqe/jobs/job-1")
        assert resp.status_code == 403

    def test_own_job_returns_200(self, client):
        with patch("api.routes.pharma_vqe_universal.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": _DEFAULT_TEST_USER, "status": "completed",
            "smiles": "O", "ground_state_energy_hartree": -74.96,
        })):
            resp = client.get("/api/v1/pharma/ab-initio-vqe/jobs/job-1")
        assert resp.status_code == 200
        assert resp.json()["smiles"] == "O"


class TestListJobs:
    def test_returns_job_history(self, client):
        with patch("api.routes.pharma_vqe_universal.list_jobs", AsyncMock(return_value=[
            {"job_id": "job-1", "status": "completed", "smiles": "O"},
            {"job_id": "job-2", "status": "queued", "smiles": "CCO"},
        ])):
            resp = client.get("/api/v1/pharma/ab-initio-vqe/jobs")
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] == 2
        assert body["jobs"][0]["job_id"] == "job-1"


class TestLegacyPathBackwardCompat:
    """K-188 (01.09.2026): moved the canonical path off /pharma/vqe/universal/*
    (URL-level collision with the heuristic /pharma/vqe flagged in K-187's
    terminology audit) onto /pharma/ab-initio-vqe/* -- non-breaking, the old
    path must keep working for existing callers, just hidden from the
    OpenAPI schema so it stops being the visible/discoverable surface."""

    def test_legacy_capabilities_path_still_works(self, client):
        resp = client.get("/api/v1/pharma/vqe/universal/capabilities")
        assert resp.status_code == 200
        assert resp.json()["ansatz"] == "UCCSD_singlet"

    def test_legacy_jobs_post_path_still_works(self, client):
        with patch("api.routes.pharma_vqe_universal._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            with patch("api.routes.pharma_vqe_universal.create_job",
                       AsyncMock(return_value="vqe-job-legacy")):
                with patch("api.routes.pharma_vqe_universal.run_vqe_job", AsyncMock()):
                    resp = client.post(
                        "/api/v1/pharma/vqe/universal/jobs",
                        json={"smiles": "CCO", "basis_set": "sto-3g"},
                    )
        assert resp.status_code == 202
        assert resp.json()["job_id"] == "vqe-job-legacy"

    def test_legacy_paths_hidden_from_openapi_schema(self, app):
        schema = app.openapi()
        paths = schema["paths"]
        assert "/api/v1/pharma/ab-initio-vqe/jobs" in paths
        assert "/api/v1/pharma/ab-initio-vqe/capabilities" in paths
        assert "/api/v1/pharma/vqe/universal/jobs" not in paths
        assert "/api/v1/pharma/vqe/universal/capabilities" not in paths
