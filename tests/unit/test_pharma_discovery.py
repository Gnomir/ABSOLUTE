# -*- coding: utf-8 -*-
"""Unit tests — Pharma Drug Discovery Pipeline"""
import os, sys, math, pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from api.routes.pharma_discovery import (
    run_discovery_pipeline, _lipinski_score, _veber_score,
    _binding_affinity_score, _admet_score, _precognition_sample,
    _generate_compound_library, _score_compound_library,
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


class TestPipeline:
    def test_basic_run(self):
        r = run_discovery_pipeline("EGFR", 10_000, 512, False, "test", top_k=5)
        assert r.pipeline_id.startswith("PD_")
        assert r.n_screened == 10_000
        assert r.n_precognition == 100   # √10000
        assert r.savings_pct == pytest.approx(99.0, abs=0.1)

    def test_certainty_high(self):
        r = run_discovery_pipeline("BCL-2", 1_000, 512, False, "test")
        assert r.holomisha_certainty >= 0.999

    def test_lead_compounds_returned(self):
        r = run_discovery_pipeline("KRAS", 1_000, 512, False, "test", top_k=5)
        assert len(r.lead_compounds) == 5
        assert all("admet" in c for c in r.lead_compounds)
        assert all("binding_affinity_kcal_mol" in c for c in r.lead_compounds)

    def test_leads_sorted_by_score(self):
        r = run_discovery_pipeline("CDK4", 1_000, 512, False, "test", top_k=5)
        scores = [c["score"] for c in r.lead_compounds]
        assert scores == sorted(scores, reverse=True)

    def test_binding_negative_kcal(self):
        r = run_discovery_pipeline("HIV", 1_000, 512, False, "test")
        assert r.best_compound["binding_affinity_kcal_mol"] < 0

    def test_with_certification(self):
        r = run_discovery_pipeline("EGFR", 1_000, 512, True, "pharma-sys")
        assert r.certificate is not None
        assert "EU_AI_ACT_2026_ART_9" in r.certificate["compliance_standards"]

    def test_o1_amplitude_under_1ms(self):
        r = run_discovery_pipeline("TB", 10_000_000, 1023, False, "bench")
        assert r.stage_times_ms["amplitude_ms"] < 1.0

    def test_1m_compounds_under_200ms(self):
        r = run_discovery_pipeline("SARS", 1_000_000, 1023, False, "bench")
        assert r.total_time_ms < 200.0

    def test_precision_proof_decimal(self):
        r = run_discovery_pipeline("target", 1_000, 512, False, "test")
        assert r.precision_proof["deterministic"] is True
        assert len(r.precision_proof["proof_hash"]) == 64

    def test_savings_grow_with_n(self):
        r1 = run_discovery_pipeline("t", 1_000, 512, False, "t")
        r2 = run_discovery_pipeline("t", 10_000_000, 512, False, "t")
        assert r2.savings_pct > r1.savings_pct

    def test_all_oncology_targets(self):
        for target in ["EGFR", "BCL-2", "KRAS_G12C", "CDK4"]:
            r = run_discovery_pipeline(target, 1_000, 512, False, "test")
            assert r.best_compound is not None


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

    def test_benchmark_endpoint(self, client):
        r = client.post("/api/v1/pharma/discovery/benchmark")
        assert r.status_code == 200
        body = r.json()
        assert body["o1_proof"]["verdict"] == "O(1) CONFIRMED"
        assert "what_we_have_they_dont" in body
        assert len(body["what_we_have_they_dont"]) >= 5
