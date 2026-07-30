"""
Session 57 — Digital Specnaz Intelligence Layer Tests
======================================================

Tests for:
  - SynergyMatrix (M[i,j] coordination, C = Σ M×W, target 7.35)
  - AgentSkillsStore (skills vector, cosine similarity)
  - TeamSelector (NL → team, Ukrainian + English)
  - TemperHardeningPipeline (8 levels, HardeningReport)
  - ProofGenerator (PROOF.md content + seal)
  - api/security/scanner.py (full_scan, run_hardening, select_team)
  - New security endpoints (POST /scan, GET /hardening/levels, POST /hardening/run)

Pattern: spec_from_file_location for holomisha modules (avoids
         __init__ → verify_amplitude → service_validator chain).
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch
import pytest

# ── Path setup ─────────────────────────────────────────────────────────────────

_ROOT = Path(__file__).resolve().parents[2]             # E:\A.B.S.O.L.U.T.E
_CORE = _ROOT / "holomisha" / "server" / "core"

if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _load(module_file: str, module_name: str) -> Any:
    path = _CORE / module_file
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Lazy module cache ──────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def synergy_mod():
    return _load("synergy_matrix.py", "synergy_matrix")

@pytest.fixture(scope="module")
def skills_mod():
    return _load("agent_skills_store.py", "agent_skills_store")

@pytest.fixture(scope="module")
def selector_mod():
    return _load("team_selector.py", "team_selector")

@pytest.fixture(scope="module")
def hardening_mod():
    return _load("temper_hardening.py", "temper_hardening")

@pytest.fixture(scope="module")
def proof_mod():
    return _load("proof_generator.py", "proof_generator")


# ══════════════════════════════════════════════════════════════════════════════
# 1. TestSynergyMatrix
# ══════════════════════════════════════════════════════════════════════════════

class TestSynergyMatrix:

    def test_agent_count(self, synergy_mod):
        assert synergy_mod._N == 13

    def test_all_agent_names_known(self, synergy_mod):
        for name in synergy_mod._AGENT_NAMES:
            assert name in synergy_mod._AGENT_INDEX

    def test_core_audit_team_size(self, synergy_mod):
        assert len(synergy_mod._CORE_AUDIT_AGENTS) == 7

    def test_weight_matrix_symmetric(self, synergy_mod):
        W = synergy_mod._W_MATRIX
        n = synergy_mod._N
        for i in range(n):
            for j in range(n):
                assert W[i][j] == W[j][i]

    def test_weight_matrix_zero_diagonal(self, synergy_mod):
        from decimal import Decimal
        W = synergy_mod._W_MATRIX
        for i in range(synergy_mod._N):
            assert W[i][i] == Decimal("0")

    def test_core_audit_synergy_target(self, synergy_mod):
        """7-agent coalition must achieve C = 7.35."""
        sm = synergy_mod.SynergyMatrix()
        sm.activate_core_audit()
        c = sm.coordination_strength()
        from decimal import Decimal
        assert abs(c - Decimal("7.35")) < Decimal("0.001"), f"Expected 7.35, got {c}"

    def test_empty_matrix_zero_strength(self, synergy_mod):
        from decimal import Decimal
        sm = synergy_mod.SynergyMatrix()
        assert sm.coordination_strength() == Decimal("0")

    def test_single_pair_activation(self, synergy_mod):
        from decimal import Decimal
        sm = synergy_mod.SynergyMatrix()
        sm.activate("SCOUT", "JUDGE")
        c = sm.coordination_strength()
        # Both in core audit → W = 0.35
        assert c == Decimal("0.35")

    def test_reset_clears_matrix(self, synergy_mod):
        from decimal import Decimal
        sm = synergy_mod.SynergyMatrix()
        sm.activate_core_audit()
        sm.reset()
        assert sm.coordination_strength() == Decimal("0")

    def test_optimal_team_adds_judge(self, synergy_mod):
        sm = synergy_mod.SynergyMatrix()
        team = sm.optimal_team(["SCOUT", "GHOST-HUNTER"])
        assert "JUDGE" in team

    def test_optimal_team_no_duplicates(self, synergy_mod):
        sm = synergy_mod.SynergyMatrix()
        team = sm.optimal_team(["SCOUT", "SCOUT", "JUDGE"])
        assert len(team) == len(set(team))

    def test_build_proof_has_required_keys(self, synergy_mod):
        sm = synergy_mod.SynergyMatrix()
        sm.activate_core_audit()
        proof = sm.build_proof()
        for key in ("verified", "coordination_strength", "active_pairs",
                    "target", "proof_hash"):
            assert key in proof

    def test_to_dict_at_target_when_core_active(self, synergy_mod):
        sm = synergy_mod.SynergyMatrix()
        sm.activate_core_audit()
        d = sm.to_dict()
        assert d["at_target"] is True


# ══════════════════════════════════════════════════════════════════════════════
# 2. TestAgentSkillsStore
# ══════════════════════════════════════════════════════════════════════════════

class TestAgentSkillsStore:

    def test_store_has_13_agents(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        assert len(store.agent_names()) == 13

    def test_vocabulary_non_empty(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        caps = store.get_all_capabilities()
        assert len(caps) > 20

    def test_scout_has_credential_scan(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        assert "credential_scan" in store.get_agent_skills("SCOUT")

    def test_judge_has_verdict_aggregation(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        assert "verdict_aggregation" in store.get_agent_skills("JUDGE")

    def test_find_agents_returns_sorted_scores(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        results = store.find_agents_for_task(["credential_scan"])
        scores = [s for _, s in results]
        assert scores == sorted(scores, reverse=True)

    def test_find_agents_scout_top_for_credential(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        results = store.find_agents_for_task(["credential_scan", "secret_detection"])
        top_agent = results[0][0]
        assert top_agent == "SCOUT"

    def test_find_agents_ghost_hunter_for_eval(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        results = store.find_agents_for_task(["eval_detection", "exec_detection"])
        names = [a for a, _ in results]
        assert "GHOST-HUNTER" in names[:2]

    def test_find_agents_respects_top_k(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        results = store.find_agents_for_task(["code_analysis"], top_k=3)
        assert len(results) <= 3

    def test_to_dict_structure(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        d = store.to_dict()
        assert d["n_agents"] == 13
        assert d["vocabulary"] > 20

    def test_unknown_agent_returns_empty(self, skills_mod):
        store = skills_mod.AgentSkillsStore()
        skills = store.get_agent_skills("UNKNOWN_AGENT_XYZ")
        assert skills == []


# ══════════════════════════════════════════════════════════════════════════════
# 3. TestTeamSelector
# ══════════════════════════════════════════════════════════════════════════════

class TestTeamSelector:

    def test_select_returns_required_keys(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("scan for credentials and backdoors")
        for key in ("team", "capabilities_matched", "coordination_strength",
                    "at_target", "target", "proof"):
            assert key in result

    def test_select_team_contains_judge(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("check security audit")
        assert "JUDGE" in result["team"]

    def test_select_scout_for_credential(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("check for leaked credential and password")
        assert "SCOUT" in result["team"]

    def test_select_ghost_hunter_for_backdoor(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("detect backdoor eval exec obfuscated code")
        assert "GHOST-HUNTER" in result["team"]

    def test_ukrainian_task_credential_leak(self, selector_mod):
        """Ukrainian: 'Перевір витік credentials'."""
        ts = selector_mod.TeamSelector()
        result = ts.select("Перевір витік credentials та backdoor код")
        assert len(result["team"]) >= 2

    def test_coordination_strength_is_positive(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("full security scan")
        assert result["coordination_strength"] > 0.0

    def test_target_is_7_35(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("check anything")
        assert result["target"] == 7.35

    def test_empty_task_uses_defaults(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("xyzzy-not-a-real-keyword")
        assert len(result["team"]) >= 1  # fallback default capabilities

    def test_capabilities_for_task_credential(self, selector_mod):
        ts = selector_mod.TeamSelector()
        caps = ts.capabilities_for_task("credential leak detection")
        assert "credential_scan" in caps or "secret_detection" in caps

    def test_no_duplicate_agents_in_team(self, selector_mod):
        ts = selector_mod.TeamSelector()
        result = ts.select("full audit scan verify all")
        team = result["team"]
        assert len(team) == len(set(team))


# ══════════════════════════════════════════════════════════════════════════════
# 4. TestTemperHardening
# ══════════════════════════════════════════════════════════════════════════════

class TestTemperHardening:

    def test_level_enum_has_8_members(self, hardening_mod):
        assert len(list(hardening_mod.HardeningLevel)) == 8

    def test_level_values_1_through_8(self, hardening_mod):
        values = [lvl.value for lvl in hardening_mod.HardeningLevel]
        assert sorted(values) == list(range(1, 9))

    def test_run_basic_level(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.BASIC)
        assert report.achieved_level == hardening_mod.HardeningLevel.BASIC
        assert "BASIC" in report.level_results

    def test_run_standard_level_includes_basic(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.STANDARD)
        assert "BASIC" in report.level_results
        assert "STANDARD" in report.level_results

    def test_run_deep_detection_includes_4_levels(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.DEEP_DETECTION)
        for lvl in ("BASIC", "STANDARD", "ENHANCED", "DEEP_DETECTION"):
            assert lvl in report.level_results

    def test_to_dict_has_required_keys(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.BASIC)
        d = report.to_dict()
        for key in ("scan_path", "achieved_level", "level_number",
                    "verdict", "proof_hash", "elapsed_ms", "levels_passed"):
            assert key in d

    def test_verdict_one_of_four_values(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.BASIC)
        assert report.verdict in ("SECURE", "HARDENED", "REVIEW_NEEDED", "CRITICAL")

    def test_proof_hash_is_64_hex_chars(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.BASIC)
        assert len(report.proof_hash) == 64
        assert all(c in "0123456789abcdef" for c in report.proof_hash)

    def test_elapsed_ms_positive(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.BASIC)
        assert report.elapsed_ms >= 0.0

    def test_total_seclusion_includes_7_levels(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            report = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.TOTAL_SECLUSION)
        assert "TOTAL_SECLUSION" in report.level_results
        d = report.level_results["TOTAL_SECLUSION"]
        assert d.get("proof_md_available") is True

    def test_level_descriptions_returns_8(self, hardening_mod):
        desc = hardening_mod.TemperHardeningPipeline.level_descriptions()
        assert len(desc) == 8

    def test_level_descriptions_have_required_keys(self, hardening_mod):
        desc = hardening_mod.TemperHardeningPipeline.level_descriptions()
        for item in desc:
            assert "level" in item
            assert "name" in item
            assert "description" in item

    def test_deterministic_proof_hash(self, hardening_mod):
        """Same empty dir → same proof_hash (only depends on verdicts)."""
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            r1 = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.BASIC)
            r2 = pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.BASIC)
        assert r1.proof_hash == r2.proof_hash


# ══════════════════════════════════════════════════════════════════════════════
# 5. TestProofGenerator
# ══════════════════════════════════════════════════════════════════════════════

class TestProofGenerator:

    def _make_report(self, hardening_mod):
        pipeline = hardening_mod.TemperHardeningPipeline()
        with tempfile.TemporaryDirectory() as tmp:
            return pipeline.run(tmp, target_level=hardening_mod.HardeningLevel.TOTAL_SECLUSION)

    def test_generate_returns_string(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        result = gen.generate(report)
        assert isinstance(result, str)

    def test_proof_contains_passport_header(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        md     = gen.generate(report)
        assert "PROOF.md" in md
        assert "Mathematical Security Passport" in md

    def test_proof_contains_four_pillars(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        md     = gen.generate(report)
        assert "Zero-State Integrity" in md
        assert "Memory Safety Proof" in md
        assert "Logical Invariance" in md
        assert "Infinite Loop Immunity" in md

    def test_proof_contains_sha256_seal(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        md     = gen.generate(report)
        assert "SHA-256 SEAL" in md

    def test_proof_contains_team_when_provided(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        md     = gen.generate(report, team=["SCOUT", "JUDGE"], coordination_strength=7.35)
        assert "SCOUT" in md
        assert "7.35" in md

    def test_generate_seal_is_64_hex(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        import uuid
        seal = gen.generate_seal(str(uuid.uuid4()), report)
        assert len(seal) == 64
        assert all(c in "0123456789abcdef" for c in seal)

    def test_deterministic_seal(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        pid = "test-passport-id-123"
        s1 = gen.generate_seal(pid, report)
        s2 = gen.generate_seal(pid, report)
        assert s1 == s2

    def test_proof_contains_realityforge_credit(self, proof_mod, hardening_mod):
        gen    = proof_mod.ProofGenerator()
        report = self._make_report(hardening_mod)
        md     = gen.generate(report)
        assert "RealityForge" in md or "holomisha" in md


# ══════════════════════════════════════════════════════════════════════════════
# 6. TestSecurityScanner (api/security/scanner.py)
# ══════════════════════════════════════════════════════════════════════════════

class TestSecurityScanner:

    def test_select_team_returns_dict(self):
        from api.security.scanner import select_team
        result = select_team("check credentials and backdoors")
        assert isinstance(result, dict)

    def test_select_team_has_team_key(self):
        from api.security.scanner import select_team
        result = select_team("security audit scan")
        assert "team" in result
        assert isinstance(result["team"], list)

    def test_run_hardening_returns_dict(self):
        from api.security.scanner import run_hardening
        with tempfile.TemporaryDirectory() as tmp:
            result = run_hardening(tmp, target_level_name="BASIC")
        assert isinstance(result, dict)

    def test_run_hardening_has_verdict(self):
        from api.security.scanner import run_hardening
        with tempfile.TemporaryDirectory() as tmp:
            result = run_hardening(tmp, target_level_name="BASIC")
        assert "verdict" in result
        assert result["verdict"] in ("SECURE", "HARDENED", "REVIEW_NEEDED", "CRITICAL")

    def test_full_scan_returns_dict(self):
        from api.security.scanner import full_scan
        with tempfile.TemporaryDirectory() as tmp:
            result = full_scan("audit for credentials", tmp, target_level="BASIC")
        assert isinstance(result, dict)

    def test_full_scan_has_required_keys(self):
        from api.security.scanner import full_scan
        with tempfile.TemporaryDirectory() as tmp:
            result = full_scan("scan code", tmp, target_level="BASIC")
        for key in ("verdict", "team", "synergy_score", "hardening_level",
                    "proof_hash", "complexity"):
            assert key in result

    def test_full_scan_team_contains_judge(self):
        from api.security.scanner import full_scan
        with tempfile.TemporaryDirectory() as tmp:
            result = full_scan("check security audit", tmp, target_level="BASIC")
        assert "JUDGE" in result["team"]

    def test_hardening_level_descriptions_returns_list(self):
        from api.security.scanner import hardening_level_descriptions
        desc = hardening_level_descriptions()
        assert isinstance(desc, list)
        assert len(desc) == 8

    def test_full_scan_proof_md_none_below_level7(self):
        from api.security.scanner import full_scan
        with tempfile.TemporaryDirectory() as tmp:
            result = full_scan("scan code", tmp, target_level="BASIC")
        assert result.get("proof_md") is None

    def test_generate_proof_returns_string(self):
        from api.security.scanner import run_hardening, generate_proof
        with tempfile.TemporaryDirectory() as tmp:
            h = run_hardening(tmp, target_level_name="BASIC")
        proof_md = generate_proof(h, team=["SCOUT", "JUDGE"], coordination_strength=7.35)
        assert isinstance(proof_md, str)
        assert len(proof_md) > 50


# ══════════════════════════════════════════════════════════════════════════════
# 7. TestNewSecurityEndpoints
# ══════════════════════════════════════════════════════════════════════════════

def _make_app():
    """Create minimal FastAPI app with only the security router."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from api.routes.security import router
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    return TestClient(app)


class TestNewSecurityEndpoints:

    def test_hardening_levels_endpoint(self):
        client = _make_app()
        resp = client.get("/api/v1/security/hardening/levels")
        assert resp.status_code == 200
        data = resp.json()
        assert "hardening_levels" in data
        assert data["total_levels"] == 8

    def test_hardening_levels_has_all_8(self):
        client = _make_app()
        resp = client.get("/api/v1/security/hardening/levels")
        data = resp.json()
        names = [lvl["name"] for lvl in data["hardening_levels"]]
        assert "BASIC" in names
        assert "TOTAL_SECLUSION" in names

    def test_hardening_levels_complexity_field(self):
        client = _make_app()
        resp = client.get("/api/v1/security/hardening/levels")
        data = resp.json()
        assert "O(√N)" in data["complexity"]

    def test_hardening_run_endpoint(self):
        client = _make_app()
        with tempfile.TemporaryDirectory() as tmp:
            resp = client.post(
                "/api/v1/security/hardening/run",
                json={"scan_path": tmp, "target_level": "BASIC"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "verdict" in data

    def test_hardening_run_invalid_level(self):
        client = _make_app()
        with tempfile.TemporaryDirectory() as tmp:
            resp = client.post(
                "/api/v1/security/hardening/run",
                json={"scan_path": tmp, "target_level": "ULTRA_HYPER_LEVEL"},
            )
        assert resp.status_code == 422

    def test_scan_endpoint_returns_200(self):
        client = _make_app()
        with tempfile.TemporaryDirectory() as tmp:
            resp = client.post(
                "/api/v1/security/scan",
                json={
                    "task_description": "check credentials and backdoors",
                    "scan_path": tmp,
                    "target_level": "BASIC",
                },
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "verdict" in data
        assert "team" in data

    def test_scan_endpoint_team_contains_judge(self):
        client = _make_app()
        with tempfile.TemporaryDirectory() as tmp:
            resp = client.post(
                "/api/v1/security/scan",
                json={
                    "task_description": "full security audit",
                    "scan_path": tmp,
                    "target_level": "BASIC",
                },
            )
        data = resp.json()
        assert "JUDGE" in data.get("team", [])

    def test_scan_invalid_level_returns_422(self):
        client = _make_app()
        resp = client.post(
            "/api/v1/security/scan",
            json={
                "task_description": "scan code",
                "scan_path": "/tmp",
                "target_level": "INVALID_LEVEL",
            },
        )
        assert resp.status_code == 422
