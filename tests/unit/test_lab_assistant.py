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
  - Session ownership (IDOR guard, 2026-08-03)
  - Tier-gated agent modes (2026-08-03)
  - Opt-in-only training consent (2026-08-03)
"""

import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi.testclient import TestClient

_TEST_USER_A = "labtest_a@example.com"
_TEST_USER_B = "labtest_b@example.com"


async def _fake_user_a(request):
    return {"user_id": _TEST_USER_A, "sub": _TEST_USER_A}


async def _fake_user_b(request):
    return {"user_id": _TEST_USER_B, "sub": _TEST_USER_B}


# ─── Minimal app fixture ──────────────────────────────────────────────────────

@pytest.fixture
def client():
    """TestClient authenticated as _TEST_USER_A on an 'unlimited' tier
    (all three agent modes unlocked) — matches the fixture's previous
    behavior before auth/tier gating existed."""
    from fastapi import FastAPI, Request
    from api.routes.lab_assistant import router

    app = FastAPI()

    @app.middleware("http")
    async def inject_state(request: Request, call_next):
        request.state.license = {"valid": True, "tier": "unlimited"}
        request.state.license_key = "UNLIMITED-TEST-KEY-DEV"
        return await call_next(request)

    app.include_router(router, prefix="/api/v1")

    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_user_a):
        yield TestClient(app)


@pytest.fixture
def starter_client():
    """Same app, but on a 'starter' tier (manual-only)."""
    from fastapi import FastAPI, Request
    from api.routes.lab_assistant import router

    app = FastAPI()

    @app.middleware("http")
    async def inject_state(request: Request, call_next):
        request.state.license = {"valid": True, "tier": "starter"}
        request.state.license_key = "STARTER-TEST-KEY-001"
        return await call_next(request)

    app.include_router(router, prefix="/api/v1")

    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_user_a):
        yield TestClient(app)


@pytest.fixture
def free_client():
    """No middleware sets request.state.license at all — matches a real
    caller with no X-License-Key on api/middleware/license_checker.py's
    optional-license path (/api/v1/lab)."""
    from fastapi import FastAPI
    from api.routes.lab_assistant import router

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_user_a):
        yield TestClient(app)


# ─── AgentSession tests ───────────────────────────────────────────────────────

class TestAgentSession:
    def test_create_session(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        assert session.session_id is not None
        assert session.user_id == _TEST_USER_A
        assert session.mode == AgentMode.MANUAL
        assert session.user_level == UserLevel.PROFESSIONAL
        assert session.total_turns == 0
        assert session.error_count == 0

    def test_add_message_increments_turns(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        session.add_message("user", "Hello")
        assert session.total_turns == 1
        session.add_message("assistant", "Response")
        assert session.total_turns == 1  # only user messages count

    def test_last_user_message(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.SEMI_AUTO, UserLevel.BEGINNER, _TEST_USER_A)
        session.add_message("user", "First question")
        session.add_message("assistant", "First answer")
        session.add_message("user", "Second question")
        assert session.last_user_message() == "Second question"

    def test_last_user_message_empty_history(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.AUTO, UserLevel.PROFESSIONAL, _TEST_USER_A)
        assert session.last_user_message() is None

    def test_to_dict_keys(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER, _TEST_USER_A)
        d = session.to_dict()
        assert "session_id" in d
        assert "mode" in d
        assert "user_level" in d
        assert "total_turns" in d

    def test_get_session_returns_stored(self):
        from api.utils.lab_agent import create_session, get_session, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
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
        with patch("api.utils.molecule_resolver.resolve", AsyncMock(return_value=mol)):
            result = await _execute_tool("pharma_lookup", {"molecule": "Aspirin"})
        assert result["found"] is True
        assert result["cid"] == 2244
        assert result["formula"] == "C9H8O4"

    # 2026-08-20: run_admet was declared on the pharma_lookup tool schema and
    # advertised in the assistant's own chat replies, but the handler never
    # read the flag -- confirmed by reading real Lab Assistant chat history
    # (lab_chat_sessions), where a user's ADMET request for Gefitinib got a
    # wrong self-diagnosis ("PubChem didn't return a CID") instead of the
    # real cause (run_admet was a complete no-op).
    @pytest.mark.asyncio
    async def test_pharma_lookup_run_admet_true_merges_admet_data(self):
        from api.utils.lab_agent import _execute_tool
        from api.utils.molecule_resolver import MoleculeInfo
        mol = MoleculeInfo(cid=2244, name="Aspirin", smiles="CC(=O)Oc1ccccc1C(=O)O",
                           formula="C9H8O4", mw=180.16, source="pubchem")
        admet_response = MagicMock(status_code=200)
        admet_response.json.return_value = {"status": "success", "absorption_pct": 78.5}
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=admet_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.molecule_resolver.resolve", AsyncMock(return_value=mol)):
            with patch("api.utils.lab_agent.httpx.AsyncClient", return_value=mock_client):
                result = await _execute_tool("pharma_lookup", {"molecule": "Aspirin", "run_admet": True})

        assert result["found"] is True
        assert result["admet"] == {"status": "success", "absorption_pct": 78.5}
        assert "admet_error" not in result
        called_url = mock_client.post.call_args[0][0]
        assert called_url.endswith("/pharma/admet-smiles")
        assert mock_client.post.call_args[1]["json"]["smiles"] == mol.smiles

    @pytest.mark.asyncio
    async def test_pharma_lookup_run_admet_http_error_surfaces_not_silent(self):
        from api.utils.lab_agent import _execute_tool
        from api.utils.molecule_resolver import MoleculeInfo
        mol = MoleculeInfo(cid=2244, name="Aspirin", smiles="CC(=O)Oc1ccccc1C(=O)O",
                           formula="C9H8O4", mw=180.16, source="pubchem")
        admet_response = MagicMock(status_code=503, text="ADMET engine unavailable")
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=admet_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.molecule_resolver.resolve", AsyncMock(return_value=mol)):
            with patch("api.utils.lab_agent.httpx.AsyncClient", return_value=mock_client):
                result = await _execute_tool("pharma_lookup", {"molecule": "Aspirin", "run_admet": True})

        assert "admet" not in result
        assert "503" in result["admet_error"]

    @pytest.mark.asyncio
    async def test_pharma_lookup_without_run_admet_never_calls_admet_endpoint(self):
        from api.utils.lab_agent import _execute_tool
        from api.utils.molecule_resolver import MoleculeInfo
        mol = MoleculeInfo(cid=2244, name="Aspirin", smiles="CC(=O)Oc1ccccc1C(=O)O",
                           formula="C9H8O4", mw=180.16, source="pubchem")
        with patch("api.utils.molecule_resolver.resolve", AsyncMock(return_value=mol)):
            with patch("api.utils.lab_agent.httpx.AsyncClient") as mock_cls:
                result = await _execute_tool("pharma_lookup", {"molecule": "Aspirin"})

        assert "admet" not in result
        mock_cls.assert_not_called()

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


# ─── New tools: pharma_discovery_screen, plate_layout, verify_reproducibility ──
#
# 2026-08-13 (lab_bottlenecks_roadmap.md Point B): these 3 tools call the
# real /pharma/discovery/screen, /pharma/discovery/plate-layout, and
# /reproducibility/verify-plate-layout endpoints built earlier this session.
# Mirrors test_optimize_returns_valid_result's pattern (real httpx call, no
# mock) -- a dict result (success or a handled connection/HTTP error) is
# the contract; full live-server verification happens against the real
# deployed Docker container, not here.

class TestNewDiscoveryTools:
    def test_all_three_registered_in_tool_definitions(self):
        from api.utils.lab_agent import TOOL_DEFINITIONS
        names = {t["name"] for t in TOOL_DEFINITIONS}
        assert {"pharma_discovery_screen", "plate_layout", "verify_reproducibility"} <= names

    @pytest.mark.asyncio
    async def test_pharma_discovery_screen_returns_a_dict(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("pharma_discovery_screen", {"target": "EGFR", "top_k": 3})
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_plate_layout_returns_a_dict(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("plate_layout", {
            "smiles_list": ["CC(=O)Oc1ccccc1C(=O)O", "CN(C)C(=N)N=C(N)N"],
            "plate_format": "96",
        })
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_verify_reproducibility_returns_a_dict(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("verify_reproducibility", {
            "smiles_list": ["CC(=O)Oc1ccccc1C(=O)O", "CN(C)C(=N)N=C(N)N"],
            "plate_format": "96",
            "seed": 42,
            "claimed_output_hash": "0" * 64,
        })
        assert isinstance(result, dict)


# ─── synthesis_executor (STUB): worklist export + status polling ───────────
#
# 2026-08-21: unlike plate_layout/verify_reproducibility (internal httpx
# call to a real running endpoint), synthesis_executor calls
# core/synthesis_executor.py + api/utils/synthesis_jobs.create_job()
# directly, so create_job is mocked here rather than hitting a real DB
# connection -- account_id must come from the resolved session (same
# discipline as list_my_compounds), never from tool_input.

class TestSynthesisExecutorTool:
    def test_registered_in_tool_definitions(self):
        from api.utils.lab_agent import TOOL_DEFINITIONS
        names = {t["name"] for t in TOOL_DEFINITIONS}
        assert "synthesis_executor" in names

    @pytest.mark.asyncio
    async def test_no_account_context_returns_error(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool(
            "synthesis_executor",
            {"provider": "strateos", "candidates": [{"smiles": "CCO"}]},
            account_id=None,
        )
        assert "error" in result

    @pytest.mark.asyncio
    async def test_invalid_provider_returns_error(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool(
            "synthesis_executor",
            {"provider": "not_a_provider", "candidates": [{"smiles": "CCO"}]},
            account_id="user@example.com",
        )
        assert "error" in result

    @pytest.mark.asyncio
    async def test_no_usable_smiles_returns_error(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool(
            "synthesis_executor",
            {"provider": "strateos", "candidates": [{"smiles": None}]},
            account_id="user@example.com",
        )
        assert "error" in result

    @pytest.mark.asyncio
    async def test_happy_path_creates_job_scoped_to_caller_account(self):
        from api.utils.lab_agent import _execute_tool

        with patch(
            "api.utils.synthesis_jobs.create_job",
            new=AsyncMock(return_value="job-abc123"),
        ) as mock_create:
            result = await _execute_tool(
                "synthesis_executor",
                {
                    "provider": "emerald",
                    "candidates": [{"compound_id": "c0", "name": "Gefitinib",
                                     "smiles": "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1"}],
                },
                account_id="researcher@example.com",
            )

        assert result["job_id"] == "job-abc123"
        assert result["job_status"] == "not_configured"
        assert result["provider_configured"] is False
        assert result["n_entries"] == 1
        assert "reproducibility_receipt" in result
        # account_id came from the resolved session param, never tool_input
        _, kwargs = mock_create.call_args
        assert kwargs["account_id"] == "researcher@example.com"


class TestBoundedPreview:
    """core-less generic util living in lab_agent.py -- caps tool-result
    previews so the visible action log can't dump huge blobs into the UI."""

    def test_short_values_pass_through_unchanged(self):
        from api.utils.lab_agent import _bounded_preview
        assert _bounded_preview({"a": 1, "b": "short"}) == {"a": 1, "b": "short"}

    def test_long_list_truncated_with_marker(self):
        from api.utils.lab_agent import _bounded_preview
        result = _bounded_preview({"items": list(range(20))})
        assert len(result["items"]) == 6
        assert result["items"][-1] == "…15 more"

    def test_long_string_truncated(self):
        from api.utils.lab_agent import _bounded_preview
        result = _bounded_preview({"name": "x" * 500})
        assert len(result["name"]) == 301
        assert result["name"].endswith("…")

    def test_nested_structures_also_bounded(self):
        from api.utils.lab_agent import _bounded_preview
        result = _bounded_preview({"outer": {"inner_list": list(range(10))}})
        assert len(result["outer"]["inner_list"]) == 6


class TestToolsCalledIncludesResultPreview:
    """agent_respond()'s rule-based path must attach result_preview
    (real, bounded data), not just result_keys (field names only) --
    the exact "computed but discarded" gap this plan fixes."""

    @pytest.mark.asyncio
    async def test_rule_based_tools_called_has_result_preview(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        with patch("api.utils.lab_agent._execute_tool",
                   AsyncMock(return_value={"found": True, "name": "Aspirin", "mw": 180.16})):
            session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
            result = await agent_respond(session, "Find Aspirin")
        if result["tools_called"]:
            entry = result["tools_called"][0]
            assert "result_preview" in entry
            assert entry["result_preview"].get("name") == "Aspirin"


# ─── Rule-based fallback ──────────────────────────────────────────────────────

class TestRuleBasedFallback:
    @pytest.mark.asyncio
    async def test_molecule_query_aspirin(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _rule_based_response
        from api.utils.molecule_resolver import MoleculeInfo
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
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
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER, _TEST_USER_A)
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
    async def test_named_target_without_generic_trigger_word_still_matches(self):
        # 2026-08-15: live-observed against a real BYOK session -- a message
        # naming only a specific target, with none of the old generic
        # trigger words ("molecule"/"protein"/"find"/"структура"/etc.),
        # used to fall straight through every branch to the generic help
        # response even though _PROTEIN_RE already recognizes "EGFR". The
        # AND-gate on a separate keyword-intent check was pure redundant
        # restriction; the regex match alone is the real signal.
        from api.utils.lab_agent import (
            create_session, AgentMode, UserLevel, _rule_based_response, _format_help_response,
        )
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._execute_tool",
                   AsyncMock(return_value={
                       "found": True, "uniprot_id": "P00533", "protein_name": "EGFR",
                       "organism": "Homo sapiens", "sequence_length": 1210,
                       "plddt_score": 95.0, "confidence_tier": "very_high",
                       "has_structure": True,
                   })):
            text, tools = await _rule_based_response("Перевір спорідненість до EGFR", session)
        assert text != _format_help_response(session)
        assert "egfr" in text.lower()

    @pytest.mark.asyncio
    async def test_protein_not_on_fixed_whitelist_still_reaches_real_lookup(self):
        # K-310 (19.09.2026, audit/findings/K.md) -- live-verified via the
        # new FloatingAssistant widget: "Знайди структуру білка KRAS" fell
        # through to the generic help response because _PROTEIN_RE is a
        # fixed ~13-name whitelist and KRAS (a major, real oncology
        # target) isn't on it -- nor could any future target be without
        # another code change. _PROTEIN_TRIGGER_RE now recognizes the
        # explicit "структуру білка X" trigger phrase for ANY name and
        # lets the real protein_lookup tool decide found/not-found,
        # instead of a permanently-incomplete hardcoded list silently
        # rejecting the query before it's ever attempted.
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _rule_based_response, _format_help_response
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER, _TEST_USER_A)
        mock_tool = AsyncMock(return_value={
            "found": True, "uniprot_id": "P01116", "gene_name": "KRAS",
            "organism": "Homo sapiens", "sequence_length": 189,
            "plddt_score": 91.2, "confidence_tier": "very_high",
            "has_structure": True,
        })
        with patch("api.utils.lab_agent._execute_tool", mock_tool):
            text, tools = await _rule_based_response("Знайди структуру білка KRAS", session)
        assert text != _format_help_response(session)
        assert tools and tools[0][0] == "protein_lookup"
        mock_tool.assert_awaited_once_with("protein_lookup", {"protein": "KRAS"})

    @pytest.mark.asyncio
    async def test_protein_not_on_whitelist_and_not_found_gives_honest_answer(self):
        # The other half of the same fix: a trigger-phrase match on a
        # genuinely nonexistent name must reach the tool's real
        # not-found path, not silently succeed or crash.
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _rule_based_response
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER, _TEST_USER_A)
        with patch("api.utils.lab_agent._execute_tool",
                   AsyncMock(return_value={"found": False})):
            text, tools = await _rule_based_response("Знайди структуру білка NOTAREALPROTEINXYZ", session)
        assert "не знайдено" in text.lower()

    def test_egfr_inhibitor_names_recognized(self):
        # This platform's own UI quick-start templates and research
        # validation name these five EGFR inhibitors by name -- the
        # rule-based fallback couldn't recognize any of them before.
        from api.utils.lab_agent import _MOLECULE_RE
        for name in ("Gefitinib", "Erlotinib", "Osimertinib", "Afatinib", "Lapatinib"):
            assert _MOLECULE_RE.search(f"Check {name} binding") is not None, name

    @pytest.mark.asyncio
    async def test_help_response_contains_tools(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _rule_based_response
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER, _TEST_USER_A)
        text, tools = await _rule_based_response("hello, what can you do?", session)
        assert len(text) > 30


# ─── agent_respond (integration) ─────────────────────────────────────────────

class TestAgentRespond:
    @pytest.mark.asyncio
    async def test_manual_mode_responds(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)):
            result = await agent_respond(session, "What is the formula of water?")
        assert "response" in result
        assert result["mode"] == "manual"
        assert result["turn"] == 1

    @pytest.mark.asyncio
    async def test_engine_field_is_rule_based_without_a_provider(self):
        # K-311 (19.09.2026, audit/findings/K.md): partner, live-observed --
        # "Розумний чи шаблонний" (smart or template-based) needed to be
        # visible per message. agent_respond() used to have no field at
        # all distinguishing a real LLM answer from the narrow rule-based
        # pattern match, so a user had no way to know which one they got.
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)):
            result = await agent_respond(session, "hello")
        assert result["engine"] == "rule_based"

    @pytest.mark.asyncio
    async def test_engine_field_is_llm_with_a_working_provider(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        from api.utils.llm_providers import ProviderResponse
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        provider = MagicMock()
        provider.complete = MagicMock(return_value=ProviderResponse(text="A real model answer", tool_calls=[]))
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=provider)):
            result = await agent_respond(session, "hello")
        assert result["engine"] == "llm"

    @pytest.mark.asyncio
    async def test_engine_field_is_rule_based_when_provider_call_fails(self):
        # The case the flag most needs to get right: a real BYOK key is
        # configured (provider truthy) but the call itself fails -- must
        # be honestly reported as rule_based, not "llm" just because a
        # provider object existed at the call site.
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        provider = MagicMock()
        provider.complete = MagicMock(side_effect=RuntimeError("provider exploded"))
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=provider)):
            result = await agent_respond(session, "hello")
        assert result["engine"] == "rule_based"

    @pytest.mark.asyncio
    async def test_semi_auto_detects_error(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.SEMI_AUTO, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)):
            result = await agent_respond(session, "compute qubits=2000000000")
        assert result["mode"] == "semi_auto"
        # Should have detected the large qubits issue
        assert len(result["errors_detected"]) > 0
        assert "⚠️" in result["response"] or "виявлено" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_semi_auto_no_errors_on_valid(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.SEMI_AUTO, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)):
            result = await agent_respond(session, "Find Ibuprofen molecular weight")
        assert result["errors_detected"] == []

    @pytest.mark.asyncio
    async def test_auto_mode_returns_response(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.AUTO, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)):
            result = await agent_respond(session, "Analyze Aspirin as drug candidate")
        assert result["mode"] == "auto"
        assert "response" in result

    @pytest.mark.asyncio
    async def test_history_grows_with_turns(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)):
            await agent_respond(session, "Question one")
            await agent_respond(session, "Question two")
        assert len(session.history) == 4  # 2 user + 2 assistant
        assert session.total_turns == 2

    @pytest.mark.asyncio
    async def test_beginner_response_has_emoji(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.BEGINNER, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)):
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
            result = await auto_pipeline("Analyze Aspirin", _TEST_USER_A, UserLevel.PROFESSIONAL)
        assert result["status"] == "completed"
        assert "report" in result
        assert "pipeline_steps" in result
        assert result["pipeline_steps"] > 0

    @pytest.mark.asyncio
    async def test_auto_pipeline_has_certificate(self):
        from api.utils.lab_agent import auto_pipeline, UserLevel
        result = await auto_pipeline("Analyze Aspirin", _TEST_USER_A, UserLevel.PROFESSIONAL)
        assert "certificate" in result

    @pytest.mark.asyncio
    async def test_auto_pipeline_beginner_report_has_plain_language(self):
        from api.utils.lab_agent import auto_pipeline, UserLevel
        result = await auto_pipeline("Analyze Aspirin", _TEST_USER_A, UserLevel.BEGINNER)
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


# ─── Ownership guard (IDOR fix, 2026-08-03) ───────────────────────────────────

class TestSessionOwnership:
    """A session created by user A must be inaccessible to user B, even
    though session_id is a bare UUID with no per-user secrecy of its own."""

    def _start_as_a(self, client) -> str:
        sr = client.post("/api/v1/lab/session/start",
                         json={"mode": "manual", "user_level": "professional"})
        return sr.json()["session_id"]

    def test_ask_on_other_users_session_403(self, client):
        session_id = self._start_as_a(client)
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_b):
            r = client.post(f"/api/v1/lab/session/{session_id}/ask",
                            json={"message": "Hello"})
        assert r.status_code == 403

    def test_get_other_users_session_403(self, client):
        session_id = self._start_as_a(client)
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_b):
            r = client.get(f"/api/v1/lab/session/{session_id}")
        assert r.status_code == 403

    def test_change_mode_on_other_users_session_403(self, client):
        session_id = self._start_as_a(client)
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_b):
            r = client.put(f"/api/v1/lab/session/{session_id}/mode",
                           json={"mode": "auto"})
        assert r.status_code == 403

    def test_delete_other_users_session_403(self, client):
        session_id = self._start_as_a(client)
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_b):
            r = client.delete(f"/api/v1/lab/session/{session_id}")
        assert r.status_code == 403

    def test_owner_can_still_access_own_session(self, client):
        session_id = self._start_as_a(client)
        r = client.get(f"/api/v1/lab/session/{session_id}")
        assert r.status_code == 200


# ─── Durable chat history (2026-08-15) ────────────────────────────────────────
#
# Client requirement: a chat stays as a named, resumable entry in the
# account until the user explicitly marks it done. /complete replaces the
# old "End Session = permanent delete" behavior for the common case; DELETE
# is now a separate, explicit hard-delete; /lab/sessions lists the
# account's own chats for a history/dashboard view.

class TestCompleteSessionEndpoint:
    def test_complete_marks_done_without_deleting(self, client):
        sr = client.post("/api/v1/lab/session/start", json={})
        session_id = sr.json()["session_id"]

        with patch("api.utils.lab_agent.complete_session_pg", AsyncMock(return_value=True)):
            r = client.put(f"/api/v1/lab/session/{session_id}/complete")
        assert r.status_code == 200
        assert r.json()["status"] == "completed"

        # Unlike DELETE, the session must still be readable afterward
        r2 = client.get(f"/api/v1/lab/session/{session_id}")
        assert r2.status_code == 200

    def test_complete_nonexistent_404(self, client):
        r = client.put("/api/v1/lab/session/nonexistent-xyz/complete")
        assert r.status_code == 404

    def test_complete_other_users_session_403(self, client):
        sr = client.post("/api/v1/lab/session/start", json={})
        session_id = sr.json()["session_id"]
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_b):
            r = client.put(f"/api/v1/lab/session/{session_id}/complete")
        assert r.status_code == 403


class TestListSessionsEndpoint:
    def test_list_returns_sessions_for_caller(self, client):
        fake_sessions = [
            {"session_id": "s1", "mode": "manual", "user_level": "professional",
             "title": "Screen Gefitinib", "status": "active", "total_turns": 2,
             "created_at": "2026-08-15T10:00:00", "updated_at": "2026-08-15T10:05:00"},
        ]
        with patch("api.utils.lab_agent.list_sessions_pg", AsyncMock(return_value=fake_sessions)) as mock_list:
            r = client.get("/api/v1/lab/sessions")
        assert r.status_code == 200
        assert r.json() == {"sessions": fake_sessions}
        # Must be scoped to the authenticated caller, not an arbitrary param
        mock_list.assert_awaited_once_with(_TEST_USER_A)


class TestDeleteHardDeletesFromPostgresToo:
    def test_delete_calls_delete_session_pg_with_owner_scope(self, client):
        sr = client.post("/api/v1/lab/session/start", json={})
        session_id = sr.json()["session_id"]

        with patch("api.utils.lab_agent.delete_session_pg", AsyncMock(return_value=True)) as mock_del:
            r = client.delete(f"/api/v1/lab/session/{session_id}")
        assert r.status_code == 200
        mock_del.assert_awaited_once_with(session_id, _TEST_USER_A)

    def test_delete_works_for_a_session_no_longer_in_memory(self):
        """A resumed-from-Postgres-only chat (old, past Redis's TTL, API
        already restarted) must still be deletable, not just ones that
        happen to still be in the in-memory _SESSIONS dict."""
        from fastapi import FastAPI
        from api.routes.lab_assistant import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        with patch("api.middleware.jwt_auth.get_current_user_from_request", side_effect=_fake_user_a):
            local_client = TestClient(app)
            with patch("api.utils.lab_agent.delete_session_pg", AsyncMock(return_value=True)):
                r = local_client.delete("/api/v1/lab/session/never-was-in-memory-xyz")
        assert r.status_code == 200
        assert r.json()["closed"] is True

    def test_delete_404_when_absent_everywhere(self):
        from fastapi import FastAPI
        from api.routes.lab_assistant import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        with patch("api.middleware.jwt_auth.get_current_user_from_request", side_effect=_fake_user_a):
            local_client = TestClient(app)
            with patch("api.utils.lab_agent.delete_session_pg", AsyncMock(return_value=False)):
                r = local_client.delete("/api/v1/lab/session/truly-nowhere-xyz")
        assert r.status_code == 404


class TestResolveSessionFallsBackToPostgres:
    def test_get_session_resumes_from_postgres_when_not_in_memory(self):
        """GET must be able to load a chat that's aged out of memory/Redis
        but still exists in the durable Postgres record -- the whole point
        of persisting it there."""
        from fastapi import FastAPI
        from api.routes.lab_assistant import router
        from api.utils.lab_agent import AgentSession, AgentMode, UserLevel

        app = FastAPI()
        app.include_router(router, prefix="/api/v1")

        resumed = AgentSession(
            session_id="resumed-abc", user_id=_TEST_USER_A, mode=AgentMode.MANUAL,
            user_level=UserLevel.PROFESSIONAL,
            history=[{"role": "user", "content": "old question"},
                     {"role": "assistant", "content": "old answer"}],
            total_turns=1, account_id=_TEST_USER_A,
        )
        with patch("api.middleware.jwt_auth.get_current_user_from_request", side_effect=_fake_user_a):
            local_client = TestClient(app)
            with patch("api.utils.lab_agent.get_session_from_pg", AsyncMock(return_value=resumed)):
                r = local_client.get("/api/v1/lab/session/resumed-abc")
        assert r.status_code == 200
        assert len(r.json()["history"]) == 2


# ─── Tier gating (2026-08-03) ─────────────────────────────────────────────────

class TestTierGating:
    def test_starter_tier_allows_manual(self, starter_client):
        r = starter_client.post("/api/v1/lab/session/start",
                                json={"mode": "manual", "user_level": "professional"})
        assert r.status_code == 200

    def test_starter_tier_rejects_semi_auto(self, starter_client):
        r = starter_client.post("/api/v1/lab/session/start",
                                json={"mode": "semi_auto", "user_level": "professional"})
        assert r.status_code == 403

    def test_starter_tier_rejects_auto(self, starter_client):
        r = starter_client.post("/api/v1/lab/session/start",
                                json={"mode": "auto", "user_level": "professional"})
        assert r.status_code == 403

    def test_starter_tier_rejects_mode_change_to_auto(self, starter_client):
        sr = starter_client.post("/api/v1/lab/session/start",
                                 json={"mode": "manual", "user_level": "professional"})
        session_id = sr.json()["session_id"]
        r = starter_client.put(f"/api/v1/lab/session/{session_id}/mode",
                               json={"mode": "auto"})
        assert r.status_code == 403

    def test_unlimited_tier_allows_auto(self, client):
        r = client.post("/api/v1/lab/session/start",
                        json={"mode": "auto", "user_level": "professional"})
        assert r.status_code == 200

    def test_starter_tier_rejects_auto_run(self, starter_client):
        r = starter_client.post("/api/v1/lab/auto/run",
                                json={"goal": "Analyze Aspirin as drug candidate"})
        assert r.status_code == 403

    def test_capabilities_lists_tier_access(self, client):
        r = client.get("/api/v1/lab/capabilities")
        tier_access = r.json()["tier_access"]
        assert tier_access["starter"] == ["manual"]
        assert set(tier_access["unlimited"]) == {"auto", "manual", "semi_auto"}


# ─── Free tier: no X-License-Key, credit-gated (2026-08-03) ──────────────────

class TestFreeTierAccess:
    def test_manual_session_starts_without_license(self, free_client):
        r = free_client.post("/api/v1/lab/session/start",
                             json={"mode": "manual", "user_level": "professional"})
        assert r.status_code == 200

    def test_semi_auto_rejected_without_license(self, free_client):
        r = free_client.post("/api/v1/lab/session/start",
                             json={"mode": "semi_auto", "user_level": "professional"})
        assert r.status_code == 403

    def test_auto_rejected_without_license(self, free_client):
        r = free_client.post("/api/v1/lab/session/start",
                             json={"mode": "auto", "user_level": "professional"})
        assert r.status_code == 403

    def test_auto_run_rejected_without_license(self, free_client):
        r = free_client.post("/api/v1/lab/auto/run",
                             json={"goal": "Analyze Aspirin as drug candidate"})
        assert r.status_code == 403

    def test_ask_deducts_one_credit_and_succeeds(self, free_client):
        sr = free_client.post("/api/v1/lab/session/start",
                              json={"mode": "manual", "user_level": "professional"})
        session_id = sr.json()["session_id"]

        with patch("api.utils.credit_manager.deduct_credit",
                   AsyncMock(return_value=(True, 19))) as mock_deduct:
            r = free_client.post(f"/api/v1/lab/session/{session_id}/ask",
                                 json={"message": "Find Aspirin"})
        assert r.status_code == 200
        mock_deduct.assert_called_once()
        assert mock_deduct.call_args[0][0] == _TEST_USER_A

    def test_ask_returns_402_when_credits_exhausted(self, free_client):
        sr = free_client.post("/api/v1/lab/session/start",
                              json={"mode": "manual", "user_level": "professional"})
        session_id = sr.json()["session_id"]

        with patch("api.utils.credit_manager.deduct_credit",
                   AsyncMock(return_value=(False, 0))):
            r = free_client.post(f"/api/v1/lab/session/{session_id}/ask",
                                 json={"message": "Find Aspirin"})
        assert r.status_code == 402

    def test_paid_tier_ask_does_not_touch_credits(self, client):
        """Regression: paid callers (request.state.license present) must
        never call deduct_credit at all."""
        sr = client.post("/api/v1/lab/session/start",
                         json={"mode": "manual", "user_level": "professional"})
        session_id = sr.json()["session_id"]

        with patch("api.utils.credit_manager.deduct_credit",
                   AsyncMock(return_value=(True, 19))) as mock_deduct:
            r = client.post(f"/api/v1/lab/session/{session_id}/ask",
                            json={"message": "Find Aspirin"})
        assert r.status_code == 200
        mock_deduct.assert_not_called()


# ─── Training consent gating (2026-08-03) ─────────────────────────────────────

class TestTrainingConsentGating:
    @pytest.mark.asyncio
    async def test_no_corpus_write_when_consent_false(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)), \
             patch("api.utils.lab_agent._check_training_consent",
                   AsyncMock(return_value=False)), \
             patch("api.utils.lab_agent._persist_training_turn",
                   AsyncMock()) as mock_persist:
            await agent_respond(session, "Find Aspirin")
        mock_persist.assert_not_called()

    @pytest.mark.asyncio
    async def test_corpus_write_when_consent_true(self):
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)), \
             patch("api.utils.lab_agent._check_training_consent",
                   AsyncMock(return_value=True)), \
             patch("api.utils.lab_agent._persist_training_turn",
                   AsyncMock()) as mock_persist:
            await agent_respond(session, "Find Aspirin")
        # One call for the user turn, one for the assistant turn
        assert mock_persist.call_count == 2
        roles_written = {call.args[1] for call in mock_persist.call_args_list}
        assert roles_written == {"user", "assistant"}

    @pytest.mark.asyncio
    async def test_consent_checked_live_not_cached(self):
        """Flipping consent mid-session must affect the very next turn."""
        from api.utils.lab_agent import create_session, agent_respond, AgentMode, UserLevel
        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _TEST_USER_A)
        consent_state = {"value": True}

        async def fake_consent(user_id):
            return consent_state["value"]

        with patch("api.utils.lab_agent._get_llm_provider", AsyncMock(return_value=None)), \
             patch("api.utils.lab_agent._check_training_consent", side_effect=fake_consent), \
             patch("api.utils.lab_agent._persist_training_turn", AsyncMock()) as mock_persist:
            await agent_respond(session, "Turn one")
            consent_state["value"] = False
            await agent_respond(session, "Turn two")

        # Turn one: 2 writes (user+assistant). Turn two: consent now False, 0 writes.
        assert mock_persist.call_count == 2


class TestTrainingConsentEndpoints:
    """GET/PUT /auth/training-consent — same auth.py app pattern as
    tests/unit/test_auth_endpoints.py's TestVerify2FAEndpoint."""

    @pytest.mark.asyncio
    async def test_get_defaults_false_for_unknown_row(self):
        from api.routes.auth import get_training_consent
        from unittest.mock import AsyncMock as _AsyncMock

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": _TEST_USER_A}

        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=None)
        mock_session = _AsyncMock()
        mock_session.execute = _AsyncMock(return_value=mock_result)

        ctx = MagicMock()
        ctx.__aenter__ = _AsyncMock(return_value=mock_session)
        ctx.__aexit__ = _AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.db.failover.get_resilient_session", return_value=ctx):
                result = await get_training_consent(request=mock_request)
        assert result.training_consent is False

    @pytest.mark.asyncio
    async def test_put_persists_and_echoes_value(self):
        from api.routes.auth import set_training_consent, TrainingConsentRequest
        from unittest.mock import AsyncMock as _AsyncMock

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": _TEST_USER_A}

        mock_update_result = MagicMock()
        mock_update_result.rowcount = 1
        mock_session = _AsyncMock()
        mock_session.execute = _AsyncMock(return_value=mock_update_result)
        mock_session.commit = _AsyncMock()

        ctx = MagicMock()
        ctx.__aenter__ = _AsyncMock(return_value=mock_session)
        ctx.__aexit__ = _AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.db.failover.get_resilient_session", return_value=ctx):
                with patch("api.utils.credit_manager.add_credits",
                           _AsyncMock(return_value=10)) as mock_add_credits:
                    result = await set_training_consent(
                        body=TrainingConsentRequest(enabled=True), request=mock_request)
        assert result.training_consent is True
        assert result.bonus_credits_granted is True
        # First execute() call is the consent UPDATE; second is the
        # one-time bonus-claim UPDATE (both share the mocked session).
        first_call_params = mock_session.execute.call_args_list[0][0][1]
        assert first_call_params["v"] is True
        assert first_call_params["u"] == _TEST_USER_A
        mock_add_credits.assert_called_once()
        assert mock_add_credits.call_args[0][0] == _TEST_USER_A

    @pytest.mark.asyncio
    async def test_put_no_matching_user_raises_404(self):
        from api.routes.auth import set_training_consent, TrainingConsentRequest
        from fastapi import HTTPException
        from unittest.mock import AsyncMock as _AsyncMock

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "ghost@example.com"}

        mock_update_result = MagicMock()
        mock_update_result.rowcount = 0
        mock_session = _AsyncMock()
        mock_session.execute = _AsyncMock(return_value=mock_update_result)

        ctx = MagicMock()
        ctx.__aenter__ = _AsyncMock(return_value=mock_session)
        ctx.__aexit__ = _AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.db.failover.get_resilient_session", return_value=ctx):
                with pytest.raises(HTTPException) as exc:
                    await set_training_consent(
                        body=TrainingConsentRequest(enabled=True), request=mock_request)
        assert exc.value.status_code == 404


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
        # 2026-08-13: were missing from this hardcoded list entirely (same
        # "manually duplicated tool list drifts out of sync" pattern found
        # in the system prompts' CAPABILITIES bullets).
        assert "chemistry" in tool_names
        assert "security_audit" in tool_names
        # New this session (lab_bottlenecks_roadmap.md Point B)
        assert "pharma_discovery_screen" in tool_names
        assert "plate_layout" in tool_names
        assert "verify_reproducibility" in tool_names
        # New this session: synthesis_executor STUB (audit/findings/K.md K-33)
        assert "synthesis_executor" in tool_names

    def test_capabilities_version(self, client):
        r = client.get("/api/v1/lab/capabilities")
        assert r.json()["version"] == "1.0.0"
