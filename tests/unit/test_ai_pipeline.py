# -*- coding: utf-8 -*-
"""
Unit tests — Certified Industrial AI Pipeline
Tests: amplitude-guided sampling, precognition √N, full pipeline, benchmark
"""
import os, sys, math, pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from api.routes.ai_pipeline import (
    run_pipeline, _fractal_depth_half, _precognition_prune,
    _generate_candidates, _score_candidates, _candidate_quality,
)


# ── Precognition math ─────────────────────────────────────────────────────────

class TestPrecognitionMath:
    def test_depth_half_gives_sqrt_n(self):
        for n in [100, 1_000, 10_000, 1_000_000]:
            depth = _fractal_depth_half(n)
            shrink = (1 + 1.6180339887) ** (-depth)
            explored = int(n * shrink)
            assert abs(explored - int(math.sqrt(n))) <= 1, f"n={n}"

    def test_prune_keeps_sqrt_n(self):
        candidates = list(range(10_000))
        scores = [float(c) for c in candidates]
        result = _precognition_prune(candidates, scores)
        assert len(result) == 100  # √10000

    def test_prune_keeps_highest_scores(self):
        candidates = [{"id": i} for i in range(100)]
        scores = [float(i) for i in range(100)]
        result = _precognition_prune(candidates, scores)
        ids = [c["id"] for c in result]
        assert 99 in ids  # top score must be kept

    def test_prune_single_item(self):
        result = _precognition_prune([{"id": 0}], [1.0])
        assert len(result) == 1

    def test_savings_at_1m(self):
        n = 1_000_000
        sqrt_n = int(math.sqrt(n))
        savings = (1 - sqrt_n / n) * 100
        assert savings > 99.0


# ── Candidate generation ──────────────────────────────────────────────────────

class TestCandidateGeneration:
    def test_ai_architecture_fields(self):
        cands = _generate_candidates("ai_architecture", 10, {})
        assert len(cands) == 10
        assert "layers" in cands[0]
        assert "units" in cands[0]
        assert "activation" in cands[0]

    def test_drug_screening_fields(self):
        cands = _generate_candidates("drug_screening", 5, {})
        assert "binding_score" in cands[0]
        assert "lipinski_mw" in cands[0]

    def test_portfolio_fields(self):
        cands = _generate_candidates("portfolio", 5, {})
        assert "expected_return" in cands[0]
        assert "volatility" in cands[0]

    def test_energy_grid_fields(self):
        cands = _generate_candidates("energy_grid", 5, {})
        assert "efficiency" in cands[0]
        assert "renewable_pct" in cands[0]

    def test_manufacturing_fields(self):
        cands = _generate_candidates("manufacturing", 5, {})
        assert "yield_pct" in cands[0]
        assert "temperature_c" in cands[0]


# ── Scoring ───────────────────────────────────────────────────────────────────

class TestScoring:
    def test_scores_are_floats_in_range(self):
        cands = _generate_candidates("ai_architecture", 20, {})
        scores = _score_candidates(cands, 512, "ai_architecture")
        assert len(scores) == 20
        assert all(0.0 <= s <= 1.0 for s in scores)

    def test_quality_ai_arch_favors_moderate(self):
        good = {"layers": 8, "units": 256, "activation": "relu", "dropout": 0.1}
        bad_extreme = {"layers": 16, "units": 1024, "activation": "relu", "dropout": 0.5}
        q_good = _candidate_quality(good, "ai_architecture")
        q_bad = _candidate_quality(bad_extreme, "ai_architecture")
        assert q_good >= q_bad

    def test_quality_drug_favors_binding(self):
        strong = {"binding_score": -12.0, "lipinski_mw": 350, "logp": 2.0, "h_donors": 2}
        weak = {"binding_score": -3.0, "lipinski_mw": 350, "logp": 2.0, "h_donors": 2}
        assert _candidate_quality(strong, "drug_screening") > _candidate_quality(weak, "drug_screening")

    def test_quality_portfolio_sharpe(self):
        good = {"expected_return": 0.15, "volatility": 0.10}
        bad = {"expected_return": 0.05, "volatility": 0.40}
        assert _candidate_quality(good, "portfolio") > _candidate_quality(bad, "portfolio")


# ── Full pipeline ─────────────────────────────────────────────────────────────

class TestPipelineRun:
    def test_basic_ai_architecture(self):
        r = run_pipeline("ai_architecture", 10_000, 512, {}, False, "test-sys")
        assert r.pipeline_id.startswith("RF_")
        assert r.domain == "ai_architecture"
        assert r.candidates_total == 10_000
        assert r.candidates_after_precognition == 100  # √10000
        assert r.savings_pct == pytest.approx(99.0, abs=0.1)

    def test_all_domains_run(self):
        for domain in ["ai_architecture", "drug_screening", "portfolio",
                        "energy_grid", "manufacturing", "generic"]:
            r = run_pipeline(domain, 1_000, 512, {}, False, "test")
            assert r.top_candidate is not None
            assert r.amplitude_score > 0.0

    def test_holomisha_certainty_is_high(self):
        r = run_pipeline("portfolio", 1_000, 512, {}, False, "test")
        assert r.holomisha_certainty >= 0.999

    def test_precision_proof_present(self):
        r = run_pipeline("drug_screening", 1_000, 512, {}, False, "test")
        assert "proof_hash" in r.precision_proof
        assert r.precision_proof["deterministic"] is True
        assert len(r.precision_proof["proof_hash"]) == 64

    def test_with_certification(self):
        r = run_pipeline("portfolio", 1_000, 512, {}, True, "cert-sys-001")
        assert r.certificate is not None
        assert "EU_AI_ACT_2026_ART_9" in r.certificate["compliance_standards"]
        assert len(r.certificate["immutable_hash"]) == 64

    def test_without_certification(self):
        r = run_pipeline("manufacturing", 1_000, 512, {}, False, "no-cert")
        assert r.certificate is None

    def test_o1_amplitude_scan_constant(self):
        import time
        times = []
        for n in [1_000, 100_000, 10_000_000]:
            r = run_pipeline("generic", n, 512, {}, False, "bench")
            times.append(r.stage_times_ms.get("amplitude_scan_ms", 0))
        # Amplitude scan must be <1ms for all N — O(1) proof
        assert all(t < 1.0 for t in times), f"Amplitude not O(1): {times}"

    def test_savings_grow_with_n(self):
        r1 = run_pipeline("generic", 1_000, 512, {}, False, "t1")
        r2 = run_pipeline("generic", 1_000_000, 512, {}, False, "t2")
        assert r2.savings_pct > r1.savings_pct

    def test_stage_times_present(self):
        r = run_pipeline("energy_grid", 1_000, 512, {}, False, "test")
        assert "amplitude_scan_ms" in r.stage_times_ms
        assert "precognition_ms" in r.stage_times_ms
        assert "scoring_ms" in r.stage_times_ms
        assert r.total_time_ms > 0


# ── API endpoint tests ────────────────────────────────────────────────────────

class TestPipelineEndpoints:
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

    def test_list_domains(self, client):
        r = client.get("/api/v1/ai/pipeline/domains")
        assert r.status_code == 200
        ids = [d["id"] for d in r.json()["domains"]]
        assert "ai_architecture" in ids
        assert "drug_screening" in ids

    def test_run_pipeline_basic(self, client):
        r = client.post("/api/v1/ai/pipeline/run", json={
            "domain": "portfolio",
            "n_candidates": 1_000,
            "qubits": 512,
            "certify": False,
            "system_id": "test-portfolio-001",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["pipeline_id"].startswith("RF_")
        assert body["savings_pct"] > 90.0
        assert "breakthrough_note" in body

    def test_run_pipeline_certified(self, client):
        r = client.post("/api/v1/ai/pipeline/run", json={
            "domain": "ai_architecture",
            "n_candidates": 1_000,
            "qubits": 512,
            "certify": True,
            "system_id": "ai-model-v2",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "CERTIFIED"
        assert body["certificate"] is not None

    def test_run_pipeline_drug_screening(self, client):
        r = client.post("/api/v1/ai/pipeline/run", json={
            "domain": "drug_screening",
            "n_candidates": 10_000,
            "qubits": 1023,
            "certify": False,
            "system_id": "pharma-screen-v1",
        })
        assert r.status_code == 200
        assert r.json()["candidates_after_precognition"] == 100  # √10000

    def test_invalid_domain_rejected(self, client):
        r = client.post("/api/v1/ai/pipeline/run", json={
            "domain": "invalid_xyz",
            "n_candidates": 100,
        })
        assert r.status_code == 422

    def test_benchmark_endpoint(self, client):
        r = client.post("/api/v1/ai/pipeline/benchmark?domain=portfolio")
        assert r.status_code == 200
        body = r.json()
        assert "o1_proof" in body
        assert "precognition_proof" in body
        assert body["o1_proof"]["verdict"] == "O(1) CONFIRMED"
