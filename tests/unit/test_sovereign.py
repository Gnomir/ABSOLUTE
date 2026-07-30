# -*- coding: utf-8 -*-
"""
Unit tests — Sovereign Kit (Defense Module)
Tests: threat assessment, kit provisioning, SPI ring, 4D lattice, capabilities
"""
import os, sys, math, pytest, asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from api.routes.sovereign import (
    _lattice_det, _system_state_fingerprint,
    _CHIP_PROFILES, ThreatAssessRequest, KitProvisionRequest, RingSimRequest,
    threat_assessment, provision_sovereign_kit, simulate_ring,
)

_PHI = 1.6180339887498948482


# ── 4D Lattice math ───────────────────────────────────────────────────────────

class TestLattice4D:
    def test_determinant_formula(self):
        det = _lattice_det(0.5, 0.5, 0.5, 0.1)
        expected = _PHI * 0.25 + 0.25 + 0.25 - 0.1
        assert abs(det - expected) < 1e-10

    def test_threat_shifts_determinant(self):
        d_low  = _lattice_det(0.5, 0.5, 0.5, 0.0)
        d_high = _lattice_det(0.5, 0.5, 0.5, 1.0)
        assert d_low > d_high  # w (threat) increases → det decreases

    def test_fingerprint_deterministic(self):
        f1 = _system_state_fingerprint("chip-A", "mission-1", 0.2)
        f2 = _system_state_fingerprint("chip-A", "mission-1", 0.2)
        assert f1["sha256_fingerprint"] == f2["sha256_fingerprint"]

    def test_different_chips_different_fingerprints(self):
        f1 = _system_state_fingerprint("chip-A", "mission-1", 0.2)
        f2 = _system_state_fingerprint("chip-B", "mission-1", 0.2)
        assert f1["sha256_fingerprint"] != f2["sha256_fingerprint"]

    def test_fingerprint_has_all_fields(self):
        f = _system_state_fingerprint("chip", "mission", 0.5)
        for key in ("x", "y", "z", "w", "determinant", "sha256_fingerprint"):
            assert key in f

    def test_coordinates_in_range(self):
        f = _system_state_fingerprint("stm32h743", "ALPHA-001", 0.3)
        assert 0.0 <= f["x"] <= 1.0
        assert 0.0 <= f["y"] <= 1.0
        assert 0.0 <= f["z"] <= 1.0


# ── Chip profiles ─────────────────────────────────────────────────────────────

class TestChipProfiles:
    def test_all_chips_have_required_fields(self):
        for chip_id, profile in _CHIP_PROFILES.items():
            for f in ("tier", "sram_kb", "flash_kb", "has_fpu",
                      "max_qubits", "price_usd"):
                assert f in profile, f"{chip_id} missing {f}"

    def test_tier_a_chips_have_fpu(self):
        for chip_id, p in _CHIP_PROFILES.items():
            if p["tier"] == "A":
                assert p["has_fpu"] is True, f"{chip_id} Tier A must have FPU"

    def test_stm32h743_is_flagship(self):
        p = _CHIP_PROFILES["stm32h743"]
        assert p["sram_kb"] >= 1024
        assert p["max_qubits"] == 1023

    def test_nrf52840_cheap(self):
        assert _CHIP_PROFILES["nrf52840"]["price_usd"] <= 5

    def test_rp2040_tier_b(self):
        assert _CHIP_PROFILES["rp2040"]["tier"] == "B"


# ── Threat assessment ─────────────────────────────────────────────────────────

class TestThreatAssessment:
    @pytest.mark.asyncio
    async def test_basic_assessment(self):
        req = ThreatAssessRequest(
            threat_vectors=["network_scan", "firmware_tamper", "side_channel"],
            qubits=512
        )
        r = await threat_assessment(req)
        assert "assessment_id" in r
        assert r["assessment_id"].startswith("TA_")
        assert r["threats_assessed"] == 3

    @pytest.mark.asyncio
    async def test_threats_sorted_by_risk(self):
        req = ThreatAssessRequest(
            threat_vectors=["t1", "t2", "t3", "t4", "t5"],
            qubits=512
        )
        r = await threat_assessment(req)
        scores = [t["risk_score"] for t in r["threats"]]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_priority_classification(self):
        req = ThreatAssessRequest(threat_vectors=["test"], qubits=512)
        r = await threat_assessment(req)
        assert r["threats"][0]["priority"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW")

    @pytest.mark.asyncio
    async def test_lattice_state_present(self):
        req = ThreatAssessRequest(threat_vectors=["t1", "t2"], qubits=512)
        r = await threat_assessment(req)
        assert "lattice_state" in r
        assert "determinant" in r["lattice_state"]
        assert "sha256_fingerprint" in r["lattice_state"]

    @pytest.mark.asyncio
    async def test_precision_proof_1e12(self):
        req = ThreatAssessRequest(threat_vectors=["threat"], qubits=512)
        r = await threat_assessment(req)
        assert r["precision_proof"]["deterministic"] is True
        assert "proof_hash" in r["precision_proof"]

    @pytest.mark.asyncio
    async def test_computation_under_100ms(self):
        req = ThreatAssessRequest(
            threat_vectors=[f"threat_{i}" for i in range(20)],
            qubits=1023
        )
        r = await threat_assessment(req)
        assert r["computation_ms"] < 100.0


# ── Kit provisioning ──────────────────────────────────────────────────────────

class TestKitProvisioning:
    @pytest.mark.asyncio
    async def test_provision_stm32h743(self):
        req = KitProvisionRequest(
            chip_id="stm32h743",
            mission_id="MISSION-TEST-001",
            coalition_size=3,
            sovereign_mode=True
        )
        r = await provision_sovereign_kit(req)
        assert r["kit_id"].startswith("SK_")
        assert r["status"] == "PROVISIONED"
        assert r["chip"]["id"] == "stm32h743"
        assert r["sovereign_mode"] is True

    @pytest.mark.asyncio
    async def test_coalition_agents_assigned(self):
        req = KitProvisionRequest(
            chip_id="nrf52840",
            mission_id="MISSION-NRF-001",
            coalition_size=5
        )
        r = await provision_sovereign_kit(req)
        assert len(r["coalition"]["agents"]) == 5
        assert r["coalition"]["pricing_usd"] == 50  # 5 × $10

    @pytest.mark.asyncio
    async def test_mathematical_passport_present(self):
        req = KitProvisionRequest(
            chip_id="stm32h743",
            mission_id="PASSPORT-TEST",
            coalition_size=1
        )
        r = await provision_sovereign_kit(req)
        passport = r["mathematical_passport"]
        assert passport["certainty"] == 1.0
        assert len(passport["hash"]) == 64
        assert passport["precision_proof"]["deterministic"] is True

    @pytest.mark.asyncio
    async def test_puf_seed_is_8_hex_chars(self):
        req = KitProvisionRequest(
            chip_id="rp2040",
            mission_id="PUF-TEST-001",
            coalition_size=1
        )
        r = await provision_sovereign_kit(req)
        assert len(r["puf_seed_hint"]) == 8

    @pytest.mark.asyncio
    async def test_aqpu_config_no_malloc_no_os(self):
        req = KitProvisionRequest(
            chip_id="stm32h743",
            mission_id="AQPU-TEST",
            coalition_size=1
        )
        r = await provision_sovereign_kit(req)
        aqpu = r["aqpu_config"]
        assert aqpu["no_malloc"] is True
        assert aqpu["no_os"] is True
        assert aqpu["puf_armor"] is True
        assert aqpu["isa_version"] == "1.0"

    @pytest.mark.asyncio
    async def test_all_six_aqpu_instructions_present(self):
        req = KitProvisionRequest(
            chip_id="stm32h743",
            mission_id="ISA-TEST",
            coalition_size=1
        )
        r = await provision_sovereign_kit(req)
        expected = {"AQPU_COLLAPSE", "AQPU_PHASE_SHIFT", "AQPU_DAC_OUT",
                    "AQPU_FMA_CPLX", "AQPU_BITREV_SWAP", "AQPU_LOG_REDUCE"}
        assert set(r["aqpu_config"]["instructions"]) == expected

    @pytest.mark.asyncio
    async def test_ring_config_no_network(self):
        req = KitProvisionRequest(
            chip_id="nrf52840",
            mission_id="RING-TEST",
            coalition_size=2,
            sovereign_mode=True
        )
        r = await provision_sovereign_kit(req)
        ring = r["ring_config"]
        assert ring["no_ethernet"] is True
        assert ring["no_ip"] is True
        assert ring["sovereign_mode"] is True

    @pytest.mark.asyncio
    async def test_invalid_chip_rejected(self):
        with pytest.raises(Exception):
            KitProvisionRequest(
                chip_id="unknown_chip_xyz",
                mission_id="TEST",
                coalition_size=1
            )

    @pytest.mark.asyncio
    async def test_provisioning_under_50ms(self):
        req = KitProvisionRequest(
            chip_id="stm32h743",
            mission_id="SPEED-TEST",
            coalition_size=15
        )
        r = await provision_sovereign_kit(req)
        assert r["provisioning_ms"] < 50.0


# ── SPI Ring simulation ───────────────────────────────────────────────────────

class TestSPIRing:
    @pytest.mark.asyncio
    async def test_ring_3_nodes(self):
        req = RingSimRequest(node_count=3, mission="threat_scan", qubits_per_node=512)
        r = await simulate_ring(req)
        assert r["ring_id"].startswith("SR_")
        assert r["node_count"] == 3
        assert len(r["nodes"]) == 3

    @pytest.mark.asyncio
    async def test_all_nodes_have_amplitude(self):
        req = RingSimRequest(node_count=5, mission="recon", qubits_per_node=512)
        r = await simulate_ring(req)
        for node in r["nodes"]:
            assert 0.0 <= node["amplitude"] <= 1.0

    @pytest.mark.asyncio
    async def test_log_sum_exp_aggregation(self):
        req = RingSimRequest(node_count=4, mission="test", qubits_per_node=512)
        r = await simulate_ring(req)
        assert r["aggregation"] == "log-sum-exp (AQPU_LOG_REDUCE)"
        assert r["final_amplitude"] > 0.0

    @pytest.mark.asyncio
    async def test_ring_certainty_1(self):
        req = RingSimRequest(node_count=3, mission="test", qubits_per_node=512)
        r = await simulate_ring(req)
        assert r["certainty"] == 1.0

    @pytest.mark.asyncio
    async def test_ring_has_sovereign_note(self):
        req = RingSimRequest(node_count=2, mission="test", qubits_per_node=512)
        r = await simulate_ring(req)
        assert "No Ethernet" in r["sovereign_note"]
        assert "No cloud" in r["sovereign_note"]


# ── Capabilities ──────────────────────────────────────────────────────────────

class TestCapabilities:
    @pytest.fixture(scope="class")
    def client(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        with patch.dict(os.environ, {"TEST_MODE": "true",
                                      "ALLOWED_ORIGINS": "http://localhost"}):
            from api.gateway import create_app
            app = create_app()
        return TestClient(app, headers={"Origin": "http://localhost"})

    def test_capabilities_endpoint(self, client):
        r = client.get("/api/v1/sovereign/capabilities")
        assert r.status_code == 200
        body = r.json()
        assert "what_cannot_be_done" in body
        assert len(body["what_cannot_be_done"]) == 5
        assert "Come Back Alive" in body["mission_alignment"]

    def test_capabilities_show_all_chips(self, client):
        r = client.get("/api/v1/sovereign/capabilities")
        chip_ids = [c["chip_id"] for c in r.json()["chips"]]
        assert "stm32h743" in chip_ids
        assert "nrf52840" in chip_ids
        assert "rp2040" in chip_ids

    def test_capabilities_vs_traditional(self, client):
        r = client.get("/api/v1/sovereign/capabilities")
        vs = r.json()["vs_traditional"]
        assert "100,000x" in vs["advantage"]
