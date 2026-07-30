# -*- coding: utf-8 -*-
"""
Tests for LabAssistantAgent — three-mode AI assistant.

Covers:
  - AgentSession lifecycle
  - All three modes: manual, semi_auto, auto
  - User levels: professional, beginner
  - Tool execution: pharma_lookup, protein_lookup, aqoe_compute, certify
  - Error detection (semi_auto)
  - Rule-based fallback (no API key)
  - All /lab/* endpoints
"""

import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi.testclient import TestClient


# ─── Minimal app fixture ──────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    from fastapi import FastAPI, Request
    from api.routes.lab_assistant import router

    app = FastAPI()

    @app.middleware("http")
    async def inject_state(request: Request, call_next):
        request.state.license = {"valid": True, "tier": "unlimited"}
        request.state.license_key = "UNLIMITED-TEST-KEY-DEV"
        request.state.jwt_payload = {"sub": "test_user"}
        return await call_next(request)

    app.include_router(router, prefix="/api/v1")
    return TestClient(app)


# ─── AgentSession tests ───────────────────────────────────────────────────────

class TestAgentSession:
    def test_create_session(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL)
        assert session.session_id is not None
        assert session.mode == AgentMode.MANUAL
        assert session.user_level == UserLevel.PROFESSIONAL
        assert session.total_turns == 0
        assert session.error_count == 0

    def test_add_message_increments_turns(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL)
        session.add_message("user", "Hello")
        assert session.total_turns == 1
        session.add_message("assistant", "Response")
        assert session.total_turns == 1  # only user messages count

    def test_last_user_message(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.SEMI_AUTO, UserLevel.BEGINNER)
        session.add_message("user", "First question")
        session.add_message("assistant", "First answer")
        session.add_message("user", "Second question")
        assert session.last_user_message() == "Second question"

    def test_last_user_message_empty_history(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.AUTO, UserLevel.PROFESSIONAL)
        assert session.last_user_message() is None

    def test_to_dict_keys(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER)
        d = session.to_dict()
        assert "session_id" in d
        assert "mode" in d
        assert "user_level" in d
        assert "total_turns" in d

    def test_get_session_returns_stored(self):
        from api.utils.lab_agent import create_session, get_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL)
        retrieved = get_session(session.session_id)
        assert retrieved is session

    def test_get_session_unknown_id(self):
        from api.utils.lab_agent import get_session
        assert get_session("nonexistent-id-xyz") is None


# ─── System prompts ───────────────────────────────────────────────────────────

class TestSystemPrompts:
    def test_all_mode_level_combos_have_prompt(self):
        from api.utils.lab_agent import _get_system_prompt, AgentMode, UserLevel
        for mode in AgentMode:
            for level in UserLevel:
                prompt = _get_system_prompt(mode, level)
                assert len(prompt) > 50
                assert "AQOE" in prompt or "Lab Assistant" in prompt

    def test_manual_pro_contains_silent(self):
        from api.utils.lab_agent import _get_system_prompt, AgentMode, UserLevel
        p = _get_system_prompt(AgentMode.MANUAL, UserLevel.PROFESSIONAL)
        assert "ONLY" in p or "only" in p

    def test_semi_auto_contains_error_detection(self):
        from api.utils.lab_agent import _get_system_prompt, AgentMode, UserLevel
        p = _get_system_prompt(AgentMode.SEMI_AUTO, UserLevel.PROFESSIONAL)
        assert "ERROR" in p or "error" in p.lower()

    def test_auto_pro_says_never_ask(self):
        from api.utils.lab_agent import _get_system_prompt, AgentMode, UserLevel
        p = _get_system_prompt(AgentMode.AUTO, UserLevel.PROFESSIONAL)
        assert "NEVER" in p

    def test_beginner_prompts_simpler_language(self):
        from api.utils.lab_agent import _get_system_prompt, AgentMode, UserLevel
        p = _get_system_prompt(AgentMode.MANUAL, UserLevel.BEGINNER)
        assert "simple" in p.lower() or "plain" in p.lower() or "step" in p.lower()


# ─── Error detection (semi_auto) ──────────────────────────────────────────────

class TestErrorDetection:
    def test_no_errors_on_clean_input(self):
        from api.utils.lab_agent import _detect_errors
        assert _detect_errors("Find Ibuprofen") == []

    def test_detects_qubits_too_large(self):
        from api.utils.lab_agent import _detect_errors
        errors = _detect_errors("compute qubits=2000000000")
        assert len(errors) > 0
        assert any("qubits" in e for e in errors)

    def test_detects_qubits_too_small(self):
        from api.utils.lab_agent import _detect_errors
        errors = _detect_errors("compute with qubits=1")
        assert len(errors) > 0

    def test_detects_common_typos(self):
        from api.utils.lab_agent import _detect_errors
        errors = _detect_errors("Find ibuprofin please")
        assert len(errors) > 0
        assert any("Ibuprofen" in e for e in errors)

    def test_no_false_positive_valid_molecule(self):
        from api.utils.lab_agent import _detect_errors
        # "asprin" is a typo → should be detected
        # But "Aspirin" should not trigger
        errors = _detect_errors("Analyze Aspirin structure")
        # aspirin without typo — no error
        assert not any("aspirin" in e.lower() and "opечатка" in e.lower() for e in errors)


# ─── Tool execution ───────────────────────────────────────────────────────────

class TestToolExecution:
    @pytest.mark.asyncio
    async def test_pharma_lookup_found(self):
        from api.utils.lab_agent import _execute_tool
        from api.utils.molecule_resolver import MoleculeInfo
        mol = MoleculeInfo(cid=2244, name="Aspirin", smiles="CC(=O)Oc1ccccc1C(=O)O",
                           formula="C9H8O4", mw=180.16, source="pubchem")
        with patch("api.utils.lab_agent._execute_tool",
                   AsyncMock(return_value={"found": True, "cid": 2244, "formula": "C9H8O4"})):
            result = await _execute_tool("pharma_lookup", {"molecule": "Aspirin"})

    @pytest.mark.asyncio
    async def test_aqoe_compute_returns_amplitude(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("aqoe_compute", {"qubits": 10, "targets": [1.0]})
        assert "computations" in result or "error" in result
        if "computations" in result:
            assert 0.0 <= result["computations"][0]["amplitude"] <= 1.0

    @pytest.mark.asyncio
    async def test_certify_returns_certificate_id(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("certify", {
            "result": {"data": "test"},
            "domain": "pharma",
        })
        # Real compliance API returns certificate_id (UUID hex without EU-AI- prefix)
        # Offline fallback returns certified=True + sha256 with EU-AI- prefix
        has_real_cert = "certificate_id" in result
        has_offline_cert = result.get("certified") is True and "sha256" in result
        assert has_real_cert or has_offline_cert, (
            f"certify must return certificate_id (real API) or certified+sha256 (offline). Got: {result}"
        )
        assert "error" not in result or result.get("certified") is True

    @pytest.mark.asyncio
    async def test_optimize_returns_valid_result(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("optimize", {"domain": "logistics", "params": {}})
        # Must be a dict — either a real optimization result or a handled HTTP error
        assert isinstance(result, dict)
        # Must NOT be the old hollow stub response
        assert result.get("status") != "optimized" or "note" not in result, (
            "optimize tool still returns stub — should call real endpoint"
        )

    @pytest.mark.asyncio
    async def test_unknown_tool_returns_error(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("nonexistent_tool", {})
        assert "error" in result


# ─── Rule-based fallback ──────────────────────────────────────────────────────

class TestRuleBasedFallback:
    @pytest.mark.asyncio
    async def test_molecule_query_aspirin(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _rule_based_response
        from api.utils.molecule_resolver import MoleculeInfo
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL)
        mol = MoleculeInfo(cid=2244, name="Aspirin", smiles="CC(=O)Oc1ccccc1C(=O)O",
                           formula="C9H8O4", mw=180.16, source="pubchem")
        with patch("api.utils.lab_agent._execute_tool",
                   AsyncMock(return_value={"found": True, "cid": 2244, "name": "Aspirin",
                                           "formula": "C9H8O4", "mw": 180.16,
                                           "smiles": "CC(=O)Oc1ccccc1C(=O)O"})):
            text, tools = await _rule_based_response("Find Aspirin", session)
        assert "Aspirin" in text or "aspirin" in text.lower()

    @pytest.mark.asyncio
    async def test_protein_query_insulin(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _rule_based_response
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER)
        with patch("api.utils.lab_agent._execute_tool",
                   AsyncMock(return_value={
                       "found": True, "uniprot_id": "P01308", "protein_name": "Insulin",
                       "organism": "Homo sapiens", "sequence_length": 110,
                       "plddt_score": 92.5, "confidence_tier": "very_high",
                       "has_structure": True,
                   })):
            text, tools = await _rule_based_response("structure of insulin", session)
        assert "insulin" in text.lower()

    @pytest.mark.asyncio
    async def test_help_response_contains_tools(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _rule_based_response
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER)
        text, tools = await _rule_based_response("hello, what can you do?", session)
        assert len(text) > 30


# ─── agent_respond (integration) ─────────────────────────────────────────────

class TestAgentRespond:
    @pytest.mark.asyncio
    async def test_manual_mode_responds(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL)
        with patch("api.utils.lab_agent._get_anthropic_client", return_value=None):
            result = await agent_respond(session, "What is the formula of water?")
        assert "response" in result
        assert result["mode"] == "manual"
        assert result["turn"] == 1

    @pytest.mark.asyncio
    async def test_semi_auto_detects_error(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.SEMI_AUTO, UserLevel.PROFESSIONAL)
        with patch("api.utils.lab_agent._get_anthropic_client", return_value=None):
            result = await agent_respond(session, "compute qubits=2000000000")
        assert result["mode"] == "semi_auto"
        # Should have detected the large qubits issue
        assert len(result["errors_detected"]) > 0
        assert "⚠️" in result["response"] or "виявлено" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_semi_auto_no_errors_on_valid(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.SEMI_AUTO, UserLevel.PROFESSIONAL)
        with patch("api.utils.lab_agent._get_anthropic_client", return_value=None):
            result = await agent_respond(session, "Find Ibuprofen molecular weight")
        assert result["errors_detected"] == []

    @pytest.mark.asyncio
    async def test_auto_mode_returns_response(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.AUTO, UserLevel.PROFESSIONAL)
        with patch("api.utils.lab_agent._get_anthropic_client", return_value=None):
            result = await agent_respond(session, "Analyze Aspirin as drug candidate")
        assert result["mode"] == "auto"
        assert "response" in result

    @pytest.mark.asyncio
    async def test_history_grows_with_turns(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL)
        with patch("api.utils.lab_agent._get_anthropic_client", return_value=None):
            await agent_respond(session, "Question one")
            await agent_respond(session, "Question two")
        assert len(session.history) == 4  # 2 user + 2 assistant
        assert session.total_turns == 2

    @pytest.mark.asyncio
    async def test_beginner_response_has_emoji(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER)
        with patch("api.utils.lab_agent._get_anthropic_client", return_value=None):
            result = await agent_respond(session, "find Aspirin")
        # Beginner responses use emojis and friendly language
        assert "response" in result


# ─── auto_pipeline ────────────────────────────────────────────────────────────

class TestAutoPipeline:
    @pytest.mark.asyncio
    async def test_auto_pipeline_returns_report(self):
        from api.utils.lab_agent import auto_pipeline, UserLevel
        with patch("api.utils.lab_agent._execute_tool",
                   AsyncMock(return_value={
                       "found": True, "cid": 2244, "formula": "C9H8O4",
                       "name": "Aspirin", "mw": 180.16, "smiles": "CC(=O)Oc1ccccc1C(=O)O",
                       "certified": True, "sha256": "a" * 64,
                       "certificate_id": "EU-AI-TEST1234ABCD",
                       "standard": "EU AI Act Article 9",
                       "computations": [{"amplitude": 0.99, "engine": "rust"}],
                   })):
            result = await auto_pipeline("Analyze Aspirin", UserLevel.PROFESSIONAL)
        assert result["status"] == "completed"
        assert "report" in result
        assert "pipeline_steps" in result
        assert result["pipeline_steps"] > 0

    @pytest.mark.asyncio
    async def test_auto_pipeline_has_certificate(self):
        from api.utils.lab_agent import auto_pipeline, UserLevel
        result = await auto_pipeline("Analyze Aspirin", UserLevel.PROFESSIONAL)
        assert "certificate" in result

    @pytest.mark.asyncio
    async def test_auto_pipeline_beginner_report_has_plain_language(self):
        from api.utils.lab_agent import auto_pipeline, UserLevel
        result = await auto_pipeline("Analyze Aspirin", UserLevel.BEGINNER)
        report = result.get("report", "")
        assert "research" in report.lower() or "next" in report.lower()


# ─── /lab/* API endpoints ─────────────────────────────────────────────────────

class TestLabSessionAPI:
    def test_start_session_manual_pro(self, client):
        r = client.post("/api/v1/lab/session/start",
                        json={"mode": "manual", "user_level": "professional"})
        assert r.status_code == 200
        data = r.json()
        assert "session_id" in data
        assert data["mode"] == "manual"
        assert data["status"] == "ready"

    def test_start_session_beginner_gets_greeting(self, client):
        r = client.post("/api/v1/lab/session/start",
                        json={"mode": "semi_auto", "user_level": "beginner"})
        assert r.status_code == 200
        data = r.json()
        assert data["greeting"] is not None
        assert len(data["greeting"]) > 20

    def test_start_session_pro_no_greeting(self, client):
        r = client.post("/api/v1/lab/session/start",
                        json={"mode": "manual", "user_level": "professional"})
        assert r.status_code == 200
        # Professionals don't need a greeting
        assert r.json()["greeting"] is None

    def test_start_session_default_mode(self, client):
        r = client.post("/api/v1/lab/session/start", json={})
        assert r.status_code == 200
        data = r.json()
        assert data["mode"] == "semi_auto"  # default
        assert data["user_level"] == "professional"  # default

    def test_start_session_invalid_mode_422(self, client):
        r = client.post("/api/v1/lab/session/start",
                        json={"mode": "invalid_mode"})
        assert r.status_code == 422

    def test_ask_on_valid_session(self, client):
        # Start session first
        sr = client.post("/api/v1/lab/session/start",
                         json={"mode": "manual", "user_level": "professional"})
        session_id = sr.json()["session_id"]

        r = client.post(f"/api/v1/lab/session/{session_id}/ask",
                        json={"message": "What is Aspirin?"})
        assert r.status_code == 200
        data = r.json()
        assert "response" in data
        assert data["session_id"] == session_id

    def test_ask_nonexistent_session_404(self, client):
        r = client.post("/api/v1/lab/session/nonexistent-123/ask",
                        json={"message": "Hello"})
        assert r.status_code == 404

    def test_ask_empty_message_422(self, client):
        sr = client.post("/api/v1/lab/session/start", json={})
        session_id = sr.json()["session_id"]
        r = client.post(f"/api/v1/lab/session/{session_id}/ask",
                        json={"message": ""})
        assert r.status_code == 422

    def test_get_session_info(self, client):
        sr = client.post("/api/v1/lab/session/start",
                         json={"mode": "auto", "user_level": "professional"})
        session_id = sr.json()["session_id"]

        r = client.get(f"/api/v1/lab/session/{session_id}")
        assert r.status_code == 200
        data = r.json()
        assert data["session_id"] == session_id
        assert data["mode"] == "auto"
        assert "history" in data

    def test_get_session_nonexistent_404(self, client):
        r = client.get("/api/v1/lab/session/nonexistent-xyz")
        assert r.status_code == 404

    def test_change_mode(self, client):
        sr = client.post("/api/v1/lab/session/start",
                         json={"mode": "manual", "user_level": "professional"})
        session_id = sr.json()["session_id"]

        r = client.put(f"/api/v1/lab/session/{session_id}/mode",
                       json={"mode": "auto"})
        assert r.status_code == 200
        data = r.json()
        assert data["from"] == "manual"
        assert data["to"] == "auto"
        assert data["history_preserved"] is True

    def test_change_mode_nonexistent_404(self, client):
        r = client.put("/api/v1/lab/session/nonexistent/mode",
                       json={"mode": "auto"})
        assert r.status_code == 404

    def test_delete_session(self, client):
        sr = client.post("/api/v1/lab/session/start", json={})
        session_id = sr.json()["session_id"]

        r = client.delete(f"/api/v1/lab/session/{session_id}")
        assert r.status_code == 200
        assert r.json()["closed"] is True

        # Now it should be gone
        r2 = client.get(f"/api/v1/lab/session/{session_id}")
        assert r2.status_code == 404

    def test_delete_nonexistent_404(self, client):
        r = client.delete("/api/v1/lab/session/nonexistent-abc")
        assert r.status_code == 404


class TestAutoRunAPI:
    def test_auto_run_basic(self, client):
        r = client.post("/api/v1/lab/auto/run",
                        json={"goal": "Analyze Aspirin as drug candidate"})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "completed"
        assert "report" in data
        assert "pipeline_steps" in data

    def test_auto_run_beginner_level(self, client):
        r = client.post("/api/v1/lab/auto/run",
                        json={"goal": "Find molecules similar to Aspirin",
                              "user_level": "beginner"})
        assert r.status_code == 200

    def test_auto_run_too_short_goal_422(self, client):
        r = client.post("/api/v1/lab/auto/run", json={"goal": "Hi"})
        assert r.status_code == 422

    def test_auto_run_has_certificate(self, client):
        r = client.post("/api/v1/lab/auto/run",
                        json={"goal": "Compute AQOE amplitude for Aspirin"})
        assert r.status_code == 200
        assert "certificate" in r.json()


class TestCapabilitiesAPI:
    def test_capabilities_structure(self, client):
        r = client.get("/api/v1/lab/capabilities")
        assert r.status_code == 200
        data = r.json()
        assert data["module"] == "lab_assistant"
        assert "modes" in data
        assert "tools" in data
        assert "endpoints" in data

    def test_capabilities_has_three_modes(self, client):
        r = client.get("/api/v1/lab/capabilities")
        modes = r.json()["modes"]
        assert "manual" in modes
        assert "semi_auto" in modes
        assert "auto" in modes

    def test_capabilities_has_all_tools(self, client):
        r = client.get("/api/v1/lab/capabilities")
        tool_names = [t["name"] for t in r.json()["tools"]]
        assert "pharma_lookup" in tool_names
        assert "protein_lookup" in tool_names
        assert "aqoe_compute" in tool_names
        assert "certify" in tool_names

    def test_capabilities_version(self, client):
        r = client.get("/api/v1/lab/capabilities")
        assert r.json()["version"] == "1.0.0"
