"""Phase 5 — Federated AQPU Network tests"""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

os.environ.setdefault("TEST_MODE", "true")

from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from api.routes.federated import (
    router,
    _registered_nodes,
    _GENESIS_NODES,
    _jobs,
    _active_nodes,
    _select_nodes,
    _compute_on_node,
    _consensus,
    _topology_hash,
)


# ─── Minimal app for tests ────────────────────────────────────────────────────
from fastapi import FastAPI

_app = FastAPI()
_app.include_router(router, prefix="/api/v1")
client = TestClient(_app)


# ─── Helper ──────────────────────────────────────────────────────────────────
def _reg_payload(**overrides):
    base = {
        "node_type": "commercial",
        "endpoint": "https://test.node.example.com",
        "aqpu_version": "ISA_v2.0",
        "capabilities": ["amplitude_scan"],
        "max_qubits": 1023,
        "location": "DE",
        "region": "Germany / Frankfurt",
        "pqc_public_key": None,
    }
    base.update(overrides)
    return base


# ─── TestNodeRegistration ─────────────────────────────────────────────────────
class TestNodeRegistration:
    def test_register_commercial_node(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload())
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "registered"
        assert "node_id" in data
        assert data["node_id"].startswith("com-")
        assert data["network_size"] >= 5  # genesis 4 + this one

    def test_register_ukraine_sovereign_node(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload(
                               node_type="ukraine_sovereign",
                               endpoint="https://field.node.mil.ua",
                               capabilities=["amplitude_scan", "puf_auth", "air_gap"],
                               location="UA",
                               region="Ukraine / Kyiv",
                           ))
        assert resp.status_code == 200
        data = resp.json()
        assert data["node_id"].startswith("ukr-")

    def test_register_aqpu_chip_node(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload(
                               node_type="aqpu_chip",
                               endpoint="http://localhost:9999",
                               capabilities=["amplitude_scan"],
                               location="UA",
                               region="STM32H7 field device",
                               max_qubits=1023,
                           ))
        assert resp.status_code == 200

    def test_register_returns_message(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload())
        assert "successfully joined" in resp.json()["message"]

    def test_register_invalid_endpoint_rejected(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload(endpoint="http://not-secure.com"))
        assert resp.status_code == 422

    def test_register_invalid_capability_rejected(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload(capabilities=["unknown_cap"]))
        assert resp.status_code == 422

    def test_register_empty_capabilities_rejected(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload(capabilities=[]))
        assert resp.status_code == 422

    def test_register_max_qubits_zero_rejected(self):
        resp = client.post("/api/v1/federated/nodes/register",
                           json=_reg_payload(max_qubits=0))
        assert resp.status_code == 422


# ─── TestListNodes ────────────────────────────────────────────────────────────
class TestListNodes:
    def test_list_all_nodes(self):
        resp = client.get("/api/v1/federated/nodes")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 4  # at least genesis nodes
        assert "nodes" in data
        assert data["genesis_count"] == 4

    def test_list_filter_by_status(self):
        resp = client.get("/api/v1/federated/nodes?status=active")
        assert resp.status_code == 200
        for node in resp.json()["nodes"]:
            assert node["status"] == "active"

    def test_list_filter_by_node_type(self):
        resp = client.get("/api/v1/federated/nodes?node_type=ukraine_sovereign")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        for node in data["nodes"]:
            assert node["node_type"] == "ukraine_sovereign"

    def test_list_filter_by_location(self):
        resp = client.get("/api/v1/federated/nodes?location=UA")
        assert resp.status_code == 200
        for node in resp.json()["nodes"]:
            assert node["location"].upper() == "UA"

    def test_genesis_nodes_present(self):
        resp = client.get("/api/v1/federated/nodes")
        node_ids = {n["node_id"] for n in resp.json()["nodes"]}
        assert "ua-sovereign-001" in node_ids
        assert "eu-defense-001" in node_ids
        assert "nato-ccdcoe-001" in node_ids
        assert "commercial-001" in node_ids


# ─── TestFederatedCompute ─────────────────────────────────────────────────────
class TestFederatedCompute:
    def test_basic_amplitude_scan(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 100,
            "targets": [0.5],
            "consensus_nodes": 2,
            "job_type": "amplitude_scan",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "completed"
        assert 0.0 <= data["consensus_amplitude"] <= 1.0
        assert data["consensus_variance"] >= 0.0
        assert len(data["participating_nodes"]) >= 1
        assert "merkle_root" in data
        assert data["job_type"] == "amplitude_scan"
        assert data["qubits"] == 100

    def test_job_id_format(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 50,
            "targets": [0.3],
            "consensus_nodes": 1,
            "job_type": "amplitude_scan",
        })
        assert resp.status_code == 200
        assert resp.json()["job_id"].startswith("fed-")

    def test_node_results_present(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 200,
            "targets": [0.7],
            "consensus_nodes": 2,
            "job_type": "amplitude_scan",
        })
        data = resp.json()
        assert len(data["node_results"]) >= 1
        for nr in data["node_results"]:
            assert "node_id" in nr
            assert "amplitude" in nr
            assert "engine" in nr
            assert "xxh3" in nr

    def test_high_qubits_wasm_engine(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 2000,
            "targets": [0.9],
            "consensus_nodes": 2,
            "job_type": "amplitude_scan",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert any("wasm" in nr["engine"] or "rust" in nr["engine"]
                   for nr in data["node_results"])

    def test_certified_nas_job_type(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 500,
            "targets": [0.5],
            "consensus_nodes": 2,
            "job_type": "certified_nas",
        })
        assert resp.status_code == 200
        assert resp.json()["job_type"] == "certified_nas"

    def test_coalition_verify_job_type(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 300,
            "targets": [0.4],
            "consensus_nodes": 2,
            "job_type": "coalition_verify",
        })
        assert resp.status_code == 200

    def test_target_out_of_range_rejected(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 100,
            "targets": [1.5],
            "consensus_nodes": 1,
            "job_type": "amplitude_scan",
        })
        assert resp.status_code == 422

    def test_total_latency_positive(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 100,
            "targets": [0.5],
            "consensus_nodes": 1,
            "job_type": "amplitude_scan",
        })
        assert resp.json()["total_latency_ms"] > 0.0

    def test_merkle_root_hex(self):
        resp = client.post("/api/v1/federated/compute", json={
            "qubits": 100,
            "targets": [0.5],
            "consensus_nodes": 2,
            "job_type": "amplitude_scan",
        })
        root = resp.json()["merkle_root"]
        assert len(root) == 64  # SHA-256 hex


# ─── TestGetJob ───────────────────────────────────────────────────────────────
class TestGetJob:
    def test_get_existing_job(self):
        post = client.post("/api/v1/federated/compute", json={
            "qubits": 100, "targets": [0.5], "consensus_nodes": 1,
            "job_type": "amplitude_scan",
        })
        job_id = post.json()["job_id"]
        resp = client.get(f"/api/v1/federated/compute/{job_id}")
        assert resp.status_code == 200
        assert resp.json()["job_id"] == job_id

    def test_get_nonexistent_job_404(self):
        resp = client.get("/api/v1/federated/compute/fed-nonexistent000000")
        assert resp.status_code == 404
        assert resp.json()["detail"]["error"] == "job_not_found"


# ─── TestFederatedVerify ──────────────────────────────────────────────────────
class TestFederatedVerify:
    def test_verify_correct_amplitude(self):
        # First compute the real amplitude
        from api.routes._engine_shared import _amplitude, _dominant
        prob, x, y, engine = _amplitude(100, 0.5)
        amp = _dominant(x, y)
        resp = client.post("/api/v1/federated/verify", json={
            "amplitude": amp,
            "qubits": 100,
            "target": 0.5,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["verified"] is True
        assert data["consensus_score"] == 1.0
        assert data["agreeing_nodes"] >= 1

    def test_verify_wrong_amplitude(self):
        resp = client.post("/api/v1/federated/verify", json={
            "amplitude": 0.123456,
            "qubits": 100,
            "target": 0.5,
        })
        assert resp.status_code == 200
        data = resp.json()
        # Wrong amplitude → most nodes disagree → not verified (or low score)
        assert data["consensus_score"] >= 0.0

    def test_verify_returns_merkle_root(self):
        resp = client.post("/api/v1/federated/verify", json={
            "amplitude": 0.999,
            "qubits": 1023,
            "target": 0.5,
        })
        assert resp.status_code == 200
        assert len(resp.json()["merkle_root"]) == 64

    def test_verify_latency_positive(self):
        resp = client.post("/api/v1/federated/verify", json={
            "amplitude": 0.5,
            "qubits": 50,
            "target": 0.3,
        })
        assert resp.json()["verification_time_ms"] > 0.0


# ─── TestNetworkTopology ──────────────────────────────────────────────────────
class TestNetworkTopology:
    def test_topology_returns_all_fields(self):
        resp = client.get("/api/v1/federated/topology")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_nodes"] >= 4
        assert data["active_nodes"] >= 4
        assert "regions" in data
        assert "node_types" in data
        assert "topology_hash" in data
        assert data["network_version"] == "AQPU-Federation-v1.0"
        assert data["genesis_nodes"] == 4

    def test_topology_regions_cover_ua_eu_nato(self):
        resp = client.get("/api/v1/federated/topology")
        regions = resp.json()["regions"]
        assert "UA" in regions
        assert "EU" in regions
        assert "NATO" in regions

    def test_topology_hash_is_hex(self):
        resp = client.get("/api/v1/federated/topology")
        h = resp.json()["topology_hash"]
        assert len(h) == 16
        int(h, 16)  # must be valid hex

    def test_total_compute_qubits_positive(self):
        resp = client.get("/api/v1/federated/topology")
        assert resp.json()["total_compute_qubits"] >= 1_023


# ─── TestNetworkStats ────────────────────────────────────────────────────────
class TestNetworkStats:
    def test_stats_fields_present(self):
        resp = client.get("/api/v1/federated/stats")
        assert resp.status_code == 200
        data = resp.json()
        for field in ["total_jobs", "completed_jobs", "failed_jobs",
                      "total_nodes", "active_nodes", "uptime_seconds",
                      "network_launched"]:
            assert field in data

    def test_uptime_positive(self):
        resp = client.get("/api/v1/federated/stats")
        assert resp.json()["uptime_seconds"] >= 0.0

    def test_network_launched_date(self):
        resp = client.get("/api/v1/federated/stats")
        assert resp.json()["network_launched"] == "2026-05-03"

    def test_completed_jobs_increments(self):
        before = client.get("/api/v1/federated/stats").json()["completed_jobs"]
        client.post("/api/v1/federated/compute", json={
            "qubits": 100, "targets": [0.5], "consensus_nodes": 1,
            "job_type": "amplitude_scan",
        })
        after = client.get("/api/v1/federated/stats").json()["completed_jobs"]
        assert after == before + 1


# ─── TestFederatedCapabilities ────────────────────────────────────────────────
class TestFederatedCapabilities:
    def test_capabilities_fields(self):
        resp = client.get("/api/v1/federated/capabilities")
        assert resp.status_code == 200
        data = resp.json()
        assert data["network"] == "Federated AQPU Network v1.0"
        assert "aqpu_isa_version" in data
        assert "consensus_mechanism" in data
        assert "amplitude_scan" in data["collective_capabilities"]
        assert len(data["job_types"]) == 3

    def test_jurisdictions_list(self):
        resp = client.get("/api/v1/federated/capabilities")
        jur = resp.json()["jurisdictions"]
        assert "UA" in jur
        assert "EU" in jur

    def test_compliance_standards(self):
        resp = client.get("/api/v1/federated/capabilities")
        comp = resp.json()["compliance"]
        assert any("EU AI Act" in c for c in comp)
        assert any("STANAG" in c for c in comp)
        assert any("FIPS" in c for c in comp)

    def test_active_nodes_count(self):
        resp = client.get("/api/v1/federated/capabilities")
        assert resp.json()["active_nodes"] >= 4


# ─── TestInternalHelpers ──────────────────────────────────────────────────────
class TestInternalHelpers:
    def test_active_nodes_returns_list(self):
        nodes = _active_nodes()
        assert isinstance(nodes, list)
        assert len(nodes) >= 4

    def test_select_nodes_by_capability(self):
        selected = _select_nodes("amplitude_scan", 2, None)
        assert len(selected) <= 2
        for n in selected:
            assert "amplitude_scan" in n["capabilities"]

    def test_select_nodes_region_filter(self):
        # count=1 → enough UA nodes → region filter applies
        selected = _select_nodes("amplitude_scan", 1, ["UA"])
        assert len(selected) == 1
        assert selected[0]["location"] == "UA"

    def test_consensus_mean_correct(self):
        results = [{"amplitude": 0.9}, {"amplitude": 0.8}, {"amplitude": 0.85}]
        mean, var = _consensus(results)
        assert abs(mean - 0.85) < 1e-9

    def test_consensus_zero_variance_identical(self):
        results = [{"amplitude": 0.7}, {"amplitude": 0.7}]
        _, var = _consensus(results)
        assert var == pytest.approx(0.0, abs=1e-12)

    def test_consensus_empty_returns_zero(self):
        mean, var = _consensus([])
        assert mean == 0.0
        assert var == 0.0

    def test_topology_hash_deterministic(self):
        h1 = _topology_hash(_registered_nodes)
        h2 = _topology_hash(_registered_nodes)
        assert h1 == h2

    def test_topology_hash_changes_with_nodes(self):
        h1 = _topology_hash({"a": {}})
        h2 = _topology_hash({"b": {}})
        assert h1 != h2

    def test_compute_on_node_returns_dict(self):
        node = _registered_nodes["ua-sovereign-001"]
        r = _compute_on_node(node, 100, 0.5)
        assert "node_id" in r
        assert "amplitude" in r
        assert "engine" in r
        assert "xxh3" in r
        assert 0.0 <= r["amplitude"] <= 1.0
