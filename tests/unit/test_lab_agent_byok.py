# -*- coding: utf-8 -*-
"""
Tests for the BYOK client agent (session 231): credential_vault encryption,
llm_providers adapters, per-client provider lookup in lab_agent.py, the
list_my_compounds tool's user isolation, ethical guardrails presence, and
the /lab/credentials endpoints (never return plaintext).
"""
import os
import json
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

    def test_supported_providers_tuple(self):
        from api.utils.llm_providers import SUPPORTED_PROVIDERS
        assert set(SUPPORTED_PROVIDERS) == {"anthropic", "gemini", "openai", "qwen", "kimi"}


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
