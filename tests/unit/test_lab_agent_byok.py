# -*- coding: utf-8 -*-
"""
Tests for the BYOK client agent (session 231): credential_vault encryption,
llm_providers adapters, per-client provider lookup in lab_agent.py, the
list_my_compounds tool's user isolation, ethical guardrails presence, and
the /lab/credentials endpoints (never return plaintext).
"""
import asyncio
import os
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault(
    "CREDENTIAL_ENCRYPTION_KEY",
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
)

from fastapi.testclient import TestClient  # noqa: E402

_USER_A = "byoktest_a@example.com"
_USER_B = "byoktest_b@example.com"


async def _fake_user_a(request):
    return {"user_id": _USER_A, "sub": _USER_A}


async def _fake_user_b(request):
    return {"user_id": _USER_B, "sub": _USER_B}


@pytest.fixture
def client():
    from fastapi import FastAPI
    from api.routes.lab_assistant import router

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_user_a):
        yield TestClient(app)


# ─── credential_vault.py ──────────────────────────────────────────────────────

class TestCredentialVault:
    def test_round_trip(self):
        from api.utils.credential_vault import encrypt_credential, decrypt_credential
        plaintext = "sk-ant-real-looking-secret-value-0001"
        encrypted = encrypt_credential(plaintext)
        assert encrypted != plaintext
        assert decrypt_credential(encrypted) == plaintext

    def test_different_encryptions_of_same_plaintext_differ(self):
        # AES-GCM must use a fresh random nonce every call
        from api.utils.credential_vault import encrypt_credential
        pt = "sk-ant-same-value"
        assert encrypt_credential(pt) != encrypt_credential(pt)

    def test_missing_key_raises(self, monkeypatch):
        monkeypatch.delenv("CREDENTIAL_ENCRYPTION_KEY", raising=False)
        from api.utils.credential_vault import encrypt_credential
        with pytest.raises(RuntimeError):
            encrypt_credential("whatever")

    def test_wrong_length_key_raises(self, monkeypatch):
        monkeypatch.setenv("CREDENTIAL_ENCRYPTION_KEY", "abcd")
        from api.utils.credential_vault import encrypt_credential
        with pytest.raises(RuntimeError):
            encrypt_credential("whatever")

    def test_last4(self):
        from api.utils.credential_vault import last4
        assert last4("sk-ant-abcd1234") == "1234"
        assert last4("ab") == "ab"


# ─── llm_providers.py factory ─────────────────────────────────────────────────

class TestLLMProviderFactory:
    def test_unknown_provider_raises(self):
        from api.utils.llm_providers import get_provider
        with pytest.raises(ValueError):
            get_provider("mystery-vendor", api_key="k")

    def test_anthropic_provider_built(self):
        from api.utils.llm_providers import get_provider, AnthropicProvider
        provider = get_provider("anthropic", api_key="k", client=MagicMock())
        assert isinstance(provider, AnthropicProvider)

    def test_qwen_uses_dashscope_base_url(self):
        from api.utils.llm_providers import get_provider, OpenAICompatibleProvider
        provider = get_provider("qwen", api_key="k", client=MagicMock())
        assert isinstance(provider, OpenAICompatibleProvider)
        assert "dashscope" in provider.base_url

    def test_openrouter_uses_openrouter_base_url(self):
        from api.utils.llm_providers import get_provider, OpenAICompatibleProvider
        provider = get_provider("openrouter", api_key="k", client=MagicMock())
        assert isinstance(provider, OpenAICompatibleProvider)
        assert provider.base_url == "https://openrouter.ai/api/v1"
        assert provider.model  # a default model is always set

    def test_openrouter_model_override_replaces_default(self):
        from api.utils.llm_providers import get_provider
        provider = get_provider("openrouter", api_key="k", model="anthropic/claude-sonnet-5",
                                client=MagicMock())
        assert provider.model == "anthropic/claude-sonnet-5"

    def test_supported_providers_tuple(self):
        from api.utils.llm_providers import SUPPORTED_PROVIDERS
        assert set(SUPPORTED_PROVIDERS) == {
            # "grok" added K-185 (xAI's OpenAI-compatible Grok API) for the
            # multi-LLM alt-signal probe (Claude/Gemini/GPT/Grok).
            "anthropic", "gemini", "openai", "qwen", "kimi", "openrouter", "grok",
        }

    def test_empty_choices_raises_empty_provider_response(self):
        # Live-observed on OpenRouter free-tier models: an HTTP 200 with no
        # completion choices under multi-turn tool-calling load. Must raise
        # a specific, catchable error -- not crash with a bare TypeError on
        # response.choices[0].
        from api.utils.llm_providers import _parse_openai_response, EmptyProviderResponse
        fake_response = SimpleNamespace(choices=None, id="gen-test-empty", model="x/y:free")
        with pytest.raises(EmptyProviderResponse):
            _parse_openai_response(fake_response)

        fake_response_empty_list = SimpleNamespace(choices=[], id="gen-test-empty2", model="x/y:free")
        with pytest.raises(EmptyProviderResponse):
            _parse_openai_response(fake_response_empty_list)


# ─── _get_llm_provider() — DB lookup + decrypt ────────────────────────────────

class TestGetLlmProvider:
    @pytest.mark.asyncio
    async def test_no_credential_returns_none(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _get_llm_provider

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)

        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=None)
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=mock_result)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            provider = await _get_llm_provider(session)
        assert provider is None

    @pytest.mark.asyncio
    async def test_stored_credential_builds_provider_with_decrypted_key(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _get_llm_provider
        from api.utils.credential_vault import encrypt_credential

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)
        real_key = "sk-ant-the-real-secret"
        row = SimpleNamespace(provider="anthropic", encrypted_key=encrypt_credential(real_key),
                               model_override=None)

        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=row)
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=mock_result)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            with patch("api.utils.llm_providers.get_provider") as mock_get_provider:
                await _get_llm_provider(session)

        # The plaintext key -- decrypted server-side, just-in-time -- must
        # be what's passed to the provider factory, not the ciphertext.
        mock_get_provider.assert_called_once()
        called_args = mock_get_provider.call_args[0]
        assert called_args[0] == "anthropic"
        assert called_args[1] == real_key

    @pytest.mark.asyncio
    async def test_db_failure_degrades_to_none_not_exception(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _get_llm_provider

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)
        with patch("api.db.database.AsyncSessionLocal", side_effect=RuntimeError("db down")):
            provider = await _get_llm_provider(session)
        assert provider is None


# ─── _llm_respond() — retry on transient empty completions ───────────────────

class TestLlmRespondEmptyResponseRetry:
    @pytest.mark.asyncio
    async def test_retries_once_and_recovers(self):
        # Live-observed on OpenRouter's free NVIDIA Nemotron endpoint during
        # this session's manual verification: the second round of a
        # multi-turn tool-calling exchange occasionally comes back with no
        # completion choices, then succeeds on an immediate retry.
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _llm_respond
        from api.utils.llm_providers import EmptyProviderResponse, ProviderResponse

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)
        call_count = {"n": 0}

        def fake_complete(messages, tools=None, system=None):
            call_count["n"] += 1
            if call_count["n"] == 1:
                raise EmptyProviderResponse("empty on first try")
            return ProviderResponse(text="Real answer after retry", tool_calls=[])

        provider = MagicMock()
        provider.complete = fake_complete

        text, tools_called, engine = await _llm_respond(provider, session, "hello")

        assert text == "Real answer after retry"
        assert call_count["n"] == 2
        assert tools_called == []
        assert engine == "llm"

    @pytest.mark.asyncio
    async def test_two_consecutive_empty_responses_fall_back_to_rule_based(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _llm_respond
        from api.utils.llm_providers import EmptyProviderResponse

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)
        provider = MagicMock()
        provider.complete = MagicMock(side_effect=EmptyProviderResponse("still empty"))

        text, tools_called, engine = await _llm_respond(provider, session, "hello, what can you do?")

        # No unhandled exception -- degrades exactly like a missing/invalid key
        assert isinstance(text, str) and len(text) > 0
        # K-311: this IS the exact case the engine flag exists for -- a
        # configured provider that failed must be honestly reported as
        # rule_based, not "llm" just because a provider object existed.
        assert engine == "rule_based"


# ─── _llm_respond() — tool-iteration cap ──────────────────────────────────────

class TestLlmRespondIterationCap:
    @pytest.mark.asyncio
    async def test_cap_hit_forces_final_tools_none_call_instead_of_discarding_work(self):
        # Live-observed against a real reasoning model (OpenRouter free
        # NVIDIA Nemotron): a multi-part question can make the model keep
        # calling tools every round without ever stopping on its own, which
        # used to hit _MAX_LLM_TOOL_ITERATIONS and throw away every tool
        # result gathered behind a generic "limit reached" line. The fix:
        # one final tools=None call so the model must synthesize an answer
        # from what's already in `messages` instead of calling another tool.
        from api.utils.lab_agent import (
            create_session, AgentMode, UserLevel, _llm_respond, _MAX_LLM_TOOL_ITERATIONS,
        )
        from api.utils.llm_providers import ProviderResponse, ToolCall

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)

        def fake_complete(messages, tools=None, system=None):
            if tools is None:
                return ProviderResponse(text="Synthesized final answer from gathered data", tool_calls=[])
            return ProviderResponse(
                text="", tool_calls=[ToolCall(id="c1", name="aqoe_compute", arguments={"qubits": 10})]
            )

        provider = MagicMock()
        provider.complete = fake_complete

        text, tools_called, engine = await _llm_respond(provider, session, "multi-part question")

        assert text == "Synthesized final answer from gathered data"
        assert len(tools_called) == _MAX_LLM_TOOL_ITERATIONS
        assert engine == "llm"


# ─── list_my_compounds tool — per-user isolation ──────────────────────────────

class TestListMyCompoundsIsolation:
    @pytest.mark.asyncio
    async def test_no_account_id_returns_error_not_all_rows(self):
        from api.utils.lab_agent import _execute_tool
        result = await _execute_tool("list_my_compounds", {})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_query_is_scoped_to_callers_account_id(self):
        from api.utils.lab_agent import _execute_tool

        mock_rows = []
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=mock_rows)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            await _execute_tool("list_my_compounds", {"limit": 10}, account_id=_USER_A)

        # The SQL bind params must carry the CALLER's account_id, sourced
        # from the account_id kwarg -- never from tool_input.
        _, params = mock_db.execute.call_args[0]
        assert params["account_id"] == _USER_A

    @pytest.mark.asyncio
    async def test_llm_cannot_smuggle_a_different_user_id_via_tool_input(self):
        """Even if the LLM is tricked into passing a 'user_id' argument in
        tool_input, list_my_compounds has no such parameter -- only
        account_id (a real function kwarg the LLM never controls) is used
        for scoping."""
        from api.utils.lab_agent import _execute_tool

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=[])
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            await _execute_tool(
                "list_my_compounds",
                {"user_id": _USER_B, "account_id": _USER_B},  # LLM-supplied, must be ignored
                account_id=_USER_A,
            )

        _, params = mock_db.execute.call_args[0]
        assert params["account_id"] == _USER_A


# ─── Ethical guardrails ────────────────────────────────────────────────────────

class TestEthicalGuardrails:
    def test_present_in_every_mode_level_combination(self):
        from api.utils.lab_agent import _get_system_prompt, AgentMode, UserLevel
        for mode in AgentMode:
            for level in UserLevel:
                prompt = _get_system_prompt(mode, level)
                assert "ETHICAL GUARDRAILS" in prompt

    def test_covers_all_three_required_areas(self):
        from api.utils.lab_agent import _ETHICAL_GUARDRAILS
        lowered = _ETHICAL_GUARDRAILS.lower()
        assert "diagnos" in lowered  # medical non-diagnostic
        assert "confidential" in lowered
        assert "discrimination" in lowered or "fairness" in lowered


# ─── /lab/credentials endpoints ────────────────────────────────────────────────

class TestCredentialsEndpoints:
    def test_save_credential_never_returns_plaintext(self, client):
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            r = client.post("/api/v1/lab/credentials",
                            json={"provider": "anthropic", "api_key": "sk-ant-super-secret-0001"})
        assert r.status_code == 200
        body = r.json()
        assert body["key_last4"] == "0001"
        assert "sk-ant-super-secret-0001" not in json.dumps(body)
        assert "api_key" not in body

    def test_save_credential_encrypts_before_insert(self, client):
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            client.post("/api/v1/lab/credentials",
                       json={"provider": "anthropic", "api_key": "sk-ant-super-secret-0001"})

        _, params = mock_db.execute.call_args[0]
        assert params["encrypted_key"] != "sk-ant-super-secret-0001"
        from api.utils.credential_vault import decrypt_credential
        assert decrypt_credential(params["encrypted_key"]) == "sk-ant-super-secret-0001"

    def test_save_credential_unknown_provider_422(self, client):
        r = client.post("/api/v1/lab/credentials",
                        json={"provider": "not-a-real-provider", "api_key": "sk-whatever-1234"})
        assert r.status_code == 422

    def test_save_credential_openrouter_accepted(self, client):
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            r = client.post("/api/v1/lab/credentials",
                            json={"provider": "openrouter", "api_key": "sk-or-v1-secret-9999"})
        assert r.status_code == 200
        assert r.json()["key_last4"] == "9999"

    def test_list_credentials_never_returns_key_material(self, client):
        row = SimpleNamespace(provider="anthropic", key_last4="0001", model_override=None,
                              is_active=True, updated_at=None)
        mock_result = [row]
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=mock_result)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            r = client.get("/api/v1/lab/credentials")
        assert r.status_code == 200
        creds = r.json()["credentials"]
        assert creds == [{"provider": "anthropic", "key_last4": "0001",
                          "model_override": None, "is_active": True, "updated_at": None}]

    def test_delete_credential_not_found_404(self, client):
        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=mock_result)
        mock_db.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            r = client.delete("/api/v1/lab/credentials/anthropic")
        assert r.status_code == 404

    def test_delete_credential_success(self, client):
        mock_result = MagicMock()
        mock_result.rowcount = 1
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=mock_result)
        mock_db.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_db)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            r = client.delete("/api/v1/lab/credentials/anthropic")
        assert r.status_code == 200
        assert r.json()["deleted"] is True


# ─── Redis session persistence carries account_id ─────────────────────────────

class TestSessionAccountIdPersistence:
    @pytest.mark.asyncio
    async def test_account_id_round_trips_through_redis_save_load(self):
        from api.utils.lab_agent import (
            create_session, AgentMode, UserLevel, _save_session_redis, _load_session_redis,
        )

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A,
                                 account_id="org:acme")
        stored = {}

        class FakeCache:
            async def set(self, key, value, ttl=None):
                stored[key] = value

            async def get(self, key):
                return stored.get(key)

        with patch("core.redis_cache.get_cache", return_value=FakeCache()):
            await _save_session_redis(session)
            # Force a reload path (bypassing the in-memory _SESSIONS cache)
            loaded = await _load_session_redis(session.session_id)

        assert loaded is not None
        assert loaded.account_id == "org:acme"


# ─── agent_respond() — per-session lock ────────────────────────────────────────

class TestSessionLockPreventsRaces:
    @pytest.mark.asyncio
    async def test_concurrent_ask_calls_do_not_interleave_history(self):
        # Live-observed (2026-08-15): the same session_id received two
        # overlapping /ask requests (~37s and ~54s, per the "Slow request"
        # middleware log) -- BYOK LLM turns are slow enough for a second
        # request to land mid-turn, from a client retry, a double-click, or
        # a second tab. AgentSession.history is a plain mutable list with
        # no guard, so two concurrent agent_respond() calls could interleave
        # their user/assistant messages. The per-session asyncio.Lock added
        # in agent_respond() should serialize them instead.
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, agent_respond
        from api.utils.llm_providers import ProviderResponse

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)

        async def slow_get_llm_provider(_session):
            provider = MagicMock()

            def slow_complete(messages, tools=None, system=None):
                time.sleep(0.05)  # force real overlap between the two concurrent calls
                return ProviderResponse(text="answer", tool_calls=[])

            provider.complete = slow_complete
            return provider

        with patch("api.utils.lab_agent._get_llm_provider", side_effect=slow_get_llm_provider):
            await asyncio.gather(
                agent_respond(session, "first question"),
                agent_respond(session, "second question"),
            )

        roles = [m["role"] for m in session.history]
        assert len(roles) == 4
        # Each turn's (user, assistant) pair must stay together -- not
        # interleaved as (user, user, assistant, assistant).
        assert roles == ["user", "assistant", "user", "assistant"]
        assert session.total_turns == 2


# ─── lab_chat_sessions — durable Postgres persistence (2026-08-15) ────────────
#
# Client requirement: a chat stays as a named, resumable entry in the
# account until the user explicitly marks it done -- _SESSIONS (memory) and
# Redis (24h TTL) can't promise that on their own, so every turn also
# upserts into lab_chat_sessions (lab_chat_sessions_001 migration).

def _make_db_ctx():
    mock_db = AsyncMock()
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=mock_db)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return mock_db, ctx


class TestDeriveSessionTitle:
    def test_short_message_unchanged(self):
        from api.utils.lab_agent import _derive_session_title
        assert _derive_session_title("Screen Gefitinib") == "Screen Gefitinib"

    def test_collapses_whitespace_and_newlines(self):
        from api.utils.lab_agent import _derive_session_title
        assert _derive_session_title("Screen  \n Gefitinib\tnow") == "Screen Gefitinib now"

    def test_long_message_truncated_with_ellipsis(self):
        from api.utils.lab_agent import _derive_session_title
        long_msg = "x" * 200
        title = _derive_session_title(long_msg)
        assert len(title) == 78  # 77 chars + ellipsis
        assert title.endswith("…")


class TestPersistSessionPg:
    @pytest.mark.asyncio
    async def test_upsert_sends_full_history_and_title(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _persist_session_pg

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A,
                                 account_id="org:acme")
        session.add_message("user", "Screen Gefitinib against EGFR")
        session.add_message("assistant", "Sure, looking it up...")

        mock_db, ctx = _make_db_ctx()
        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            await _persist_session_pg(session, title="Screen Gefitinib against EGFR")

        _, params = mock_db.execute.call_args[0]
        assert params["session_id"] == session.session_id
        assert params["user_id"] == _USER_A
        assert params["account_id"] == "org:acme"
        assert params["title"] == "Screen Gefitinib against EGFR"
        assert params["history"] == session.history
        assert params["total_turns"] == 1
        mock_db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_db_failure_is_non_fatal(self):
        from api.utils.lab_agent import create_session, AgentMode, UserLevel, _persist_session_pg

        session = create_session(AgentMode.MANUAL, UserLevel.PROFESSIONAL, _USER_A)
        with patch("api.db.database.AsyncSessionLocal", side_effect=RuntimeError("db down")):
            await _persist_session_pg(session)  # must not raise


class TestGetSessionFromPg:
    @pytest.mark.asyncio
    async def test_reconstructs_agent_session_from_row(self):
        from api.utils.lab_agent import AgentMode, UserLevel, get_session_from_pg, _SESSIONS

        row = SimpleNamespace(
            session_id="resume-test-1", user_id=_USER_A, account_id=_USER_A,
            mode="semi_auto", user_level="beginner",
            history=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}],
            total_turns=1, error_count=0,
        )
        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=row)
        mock_db, ctx = _make_db_ctx()
        mock_db.execute = AsyncMock(return_value=mock_result)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            session = await get_session_from_pg("resume-test-1", _USER_A)

        assert session is not None
        assert session.mode == AgentMode.SEMI_AUTO
        assert session.user_level == UserLevel.BEGINNER
        assert len(session.history) == 2
        # Resuming must also warm the in-memory cache for subsequent turns
        assert _SESSIONS.get("resume-test-1") is session
        del _SESSIONS["resume-test-1"]  # don't leak into other tests

    @pytest.mark.asyncio
    async def test_no_row_returns_none(self):
        from api.utils.lab_agent import get_session_from_pg

        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=None)
        mock_db, ctx = _make_db_ctx()
        mock_db.execute = AsyncMock(return_value=mock_result)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            session = await get_session_from_pg("does-not-exist", _USER_A)
        assert session is None

    @pytest.mark.asyncio
    async def test_scoped_to_caller_user_id_in_query(self):
        """The SQL itself filters WHERE user_id = :uid -- a caller can never
        rehydrate someone else's session this way, IDOR-guard at the query
        level, independent of any application-layer ownership check."""
        from api.utils.lab_agent import get_session_from_pg

        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=None)
        mock_db, ctx = _make_db_ctx()
        mock_db.execute = AsyncMock(return_value=mock_result)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            await get_session_from_pg("some-session", _USER_B)

        _, params = mock_db.execute.call_args[0]
        assert params["uid"] == _USER_B


class TestListSessionsPg:
    @pytest.mark.asyncio
    async def test_returns_serialized_rows(self):
        from api.utils.lab_agent import list_sessions_pg
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        row = SimpleNamespace(
            session_id="s1", mode="manual", user_level="professional",
            title="Screen Gefitinib", status="active", total_turns=3,
            created_at=now, updated_at=now,
        )
        mock_result = MagicMock()
        mock_result.all = MagicMock(return_value=[row])
        mock_db, ctx = _make_db_ctx()
        mock_db.execute = AsyncMock(return_value=mock_result)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            sessions = await list_sessions_pg(_USER_A)

        assert sessions == [{
            "session_id": "s1", "mode": "manual", "user_level": "professional",
            "title": "Screen Gefitinib", "status": "active", "total_turns": 3,
            "created_at": now.isoformat(), "updated_at": now.isoformat(),
        }]

    @pytest.mark.asyncio
    async def test_db_failure_returns_empty_list_not_exception(self):
        from api.utils.lab_agent import list_sessions_pg
        with patch("api.db.database.AsyncSessionLocal", side_effect=RuntimeError("db down")):
            assert await list_sessions_pg(_USER_A) == []


class TestCompleteAndDeleteSessionPg:
    @pytest.mark.asyncio
    async def test_complete_returns_true_on_match(self):
        from api.utils.lab_agent import complete_session_pg
        mock_result = MagicMock(rowcount=1)
        mock_db, ctx = _make_db_ctx()
        mock_db.execute = AsyncMock(return_value=mock_result)
        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            assert await complete_session_pg("s1", _USER_A) is True

    @pytest.mark.asyncio
    async def test_complete_returns_false_when_not_found(self):
        from api.utils.lab_agent import complete_session_pg
        mock_result = MagicMock(rowcount=0)
        mock_db, ctx = _make_db_ctx()
        mock_db.execute = AsyncMock(return_value=mock_result)
        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            assert await complete_session_pg("s1", _USER_A) is False

    @pytest.mark.asyncio
    async def test_delete_returns_true_on_match(self):
        from api.utils.lab_agent import delete_session_pg
        mock_result = MagicMock(rowcount=1)
        mock_db, ctx = _make_db_ctx()
        mock_db.execute = AsyncMock(return_value=mock_result)
        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            assert await delete_session_pg("s1", _USER_A) is True
