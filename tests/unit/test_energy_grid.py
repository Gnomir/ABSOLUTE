# -*- coding: utf-8 -*-
"""Unit tests — Energy Grid Optimization"""
import os, sys, pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from api.routes.energy_grid import (
    run_grid_optimization, _renewable_score, _stability_score,
    _carbon_intensity, _fault_risk, _generate_grid_nodes, _score_node,
)


class TestGridMath:
    def test_renewable_full(self):
        assert _renewable_score(60.0, 40.0) == 1.0

    def test_renewable_zero(self):
        assert _renewable_score(0.0, 0.0) == 0.0

    def test_renewable_partial(self):
        assert _renewable_score(30.0, 20.0) == pytest.approx(0.5)

    def test_stability_optimal_load(self):
        score = _stability_score(75.0, 100.0, 50.0)
        assert score > 0.8

    def test_stability_overloaded(self):
        score = _stability_score(99.0, 100.0, 50.2)
        assert score < 0.8

    def test_carbon_zero_renewable(self):
        carbon = _carbon_intensity(0.0, 100.0)
        assert carbon > 0.0

    def test_carbon_full_renewable(self):
        carbon = _carbon_intensity(100.0, 0.0)
        assert carbon == 0.0

    def test_fault_risk_old_overloaded(self):
        risk = _fault_risk(38.0, 0.95, 50.0)
        assert risk > 0.5

    def test_fault_risk_new_normal(self):
        risk = _fault_risk(2.0, 0.6, 20.0)
        assert risk < 0.3


class TestGridNodes:
    def test_generate_correct_count(self):
        nodes = _generate_grid_nodes(50, 0.8)
        assert len(nodes) == 50

    def test_nodes_have_required_fields(self):
        nodes = _generate_grid_nodes(10, 0.7)
        for n in nodes:
            for f in ("node_id", "capacity_mw", "load_mw", "solar_pct",
                      "wind_pct", "thermal_pct", "frequency_hz"):
                assert f in n

    def test_frequencies_near_50hz(self):
        nodes = _generate_grid_nodes(20, 0.8)
        for n in nodes:
            assert 49.0 <= n["frequency_hz"] <= 51.0

    def test_score_node_fields(self):
        nodes = _generate_grid_nodes(1, 0.8)
        s = _score_node(nodes[0], 0.8)
        for f in ("stability", "renewable_score", "carbon_g_kwh",
                  "fault_risk", "overall_score"):
            assert f in s

    def test_score_in_range(self):
        nodes = _generate_grid_nodes(10, 0.9)
        for n in nodes:
            s = _score_node(n, 0.9)
            assert 0.0 <= s["overall_score"] <= 1.0


class TestGridPipeline:
    def test_basic_run(self):
        r = run_grid_optimization(10_000, 512, False, "test")
        assert r["pipeline_id"].startswith("EG_")
        assert r["grid_topology"]["nodes_analyzed"] == 100  # √10000

    def test_savings_99_pct_at_10k(self):
        r = run_grid_optimization(10_000, 512, False, "test")
        assert r["grid_topology"]["savings_pct"] == pytest.approx(99.0, abs=0.1)

    def test_certainty_1(self):
        r = run_grid_optimization(1_000, 512, False, "test")
        assert r["holomisha_certainty"] >= 0.999

    def test_proof_deterministic(self):
        r = run_grid_optimization(1_000, 512, False, "test")
        assert r["precision_proof"]["deterministic"] is True

    def test_grid_health_fields(self):
        r = run_grid_optimization(1_000, 512, False, "test")
        h = r["grid_health"]
        for f in ("total_capacity_mw", "total_load_mw", "avg_renewable_pct",
                  "avg_carbon_g_kwh", "frequency_max_deviation_hz"):
            assert f in h

    def test_with_certification(self):
        r = run_grid_optimization(1_000, 512, True, "eu-grid")
        assert r["certificate"] is not None
        assert r["status"] == "CERTIFIED"

    def test_o1_amplitude_under_1ms(self):
        r = run_grid_optimization(10_000_000, 1023, False, "bench")
        assert r["stage_times_ms"]["amplitude_ms"] < 1.0

    def test_recommendations_present(self):
        r = run_grid_optimization(1_000, 512, False, "test")
        assert len(r["recommendations"]) >= 2

    def test_sovereign_note_present(self):
        r = run_grid_optimization(1_000, 512, False, "test")
        assert "air-gap" in r["sovereign_note"]
        assert "STM32" in r["sovereign_note"]

    def test_all_node_sizes(self):
        for n in [100, 1_000, 100_000, 1_000_000]:
            r = run_grid_optimization(n, 512, False, "test")
            assert r["grid_topology"]["nodes_analyzed"] == int(n**0.5)


class TestEndpoints:
    @pytest.fixture(scope="class")
    def client(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        with patch.dict(os.environ, {"TEST_MODE": "true",
                                      "ALLOWED_ORIGINS": "http://localhost"}):
            from api.gateway import create_app
            app = create_app()
        return TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })

    def test_optimize_endpoint(self, client):
        r = client.post("/api/v1/energy/grid/optimize", json={
            "n_nodes": 10_000, "qubits": 512,
            "certify": False, "system_id": "test-grid",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["grid_topology"]["savings_pct"] > 90.0
        assert "grid_health" in body

    def test_optimize_certified(self, client):
        r = client.post("/api/v1/energy/grid/optimize", json={
            "n_nodes": 1_000, "qubits": 512,
            "certify": True, "system_id": "eu-cert-grid",
        })
        assert r.status_code == 200
        assert r.json()["status"] == "CERTIFIED"

    def test_benchmark_endpoint(self, client):
        r = client.post("/api/v1/energy/grid/benchmark")
        assert r.status_code == 200
        body = r.json()
        assert body["o1_proof"]["verdict"] == "O(1) CONFIRMED"
        assert "vs_siemens_abb" in body
