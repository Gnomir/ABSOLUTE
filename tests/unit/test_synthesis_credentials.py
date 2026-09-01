# -*- coding: utf-8 -*-
"""
Tests for api/utils/synthesis_credentials.py (BYOK storage) and the 3 new
POST/GET/DELETE /pharma/synthesis/credentials endpoints in
api/routes/synthesis.py.

K-197 (01.09.2026, audit/findings/K.md): partner — "API постачальника -
це і є лабораторії в яких працюють науковці. Для них потрібно створити
поле для апі. Якщо не має то апі наше." Same mocking pattern as
tests/unit/test_synthesis_jobs.py (AsyncSessionLocal) for the storage
layer, and tests/unit/test_lab_agent_byok.py (JWT mock + TestClient) for
the HTTP layer.
"""
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault(
    "CREDENTIAL_ENCRYPTION_KEY",
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
)

from fastapi.testclient import TestClient  # noqa: E402

_USER_A = "synthbyok_a@example.com"
_USER_B = "synthbyok_b@example.com"


def _session_returning(result):
    session = AsyncMock()
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


# ─── api/utils/synthesis_credentials.py (storage layer) ────────────────────

class TestSaveCredential:
    @pytest.mark.asyncio
    async def test_encrypts_and_never_returns_plaintext(self):
        from api.utils import synthesis_credentials as store

        session = _session_returning(MagicMock())
        with patch("api.utils.synthesis_credentials.AsyncSessionLocal", return_value=session):
            result = await store.save_credential("acct-1", "strateos", "sk-real-secret-0001")

        assert result["saved"] is True
        assert result["provider"] == "strateos"
        assert result["key_last4"] == "0001"
        assert "sk-real-secret-0001" not in str(result)

        params = session.execute.call_args[0][1]
        assert params["account_id"] == "acct-1"
        assert params["provider"] == "strateos"
        assert params["encrypted_key"] != "sk-real-secret-0001"
        assert params["key_last4"] == "0001"


class TestListCredentials:
    @pytest.mark.asyncio
    async def test_never_includes_encrypted_key_field(self):
        from api.utils import synthesis_credentials as store

        rows = [MagicMock(provider="emerald", key_last4="ab12", is_active=True, updated_at=None)]
        result = MagicMock()
        result.__iter__ = lambda self: iter(rows)
        session = _session_returning(result)

        with patch("api.utils.synthesis_credentials.AsyncSessionLocal", return_value=session):
            creds = await store.list_credentials("acct-1")

        assert len(creds) == 1
        assert creds[0]["provider"] == "emerald"
        assert creds[0]["key_last4"] == "ab12"
        assert "encrypted_key" not in creds[0]


class TestDeleteCredential:
    @pytest.mark.asyncio
    async def test_returns_true_when_row_deleted(self):
        from api.utils import synthesis_credentials as store

        result = MagicMock()
        result.rowcount = 1
        session = _session_returning(result)
        with patch("api.utils.synthesis_credentials.AsyncSessionLocal", return_value=session):
            deleted = await store.delete_credential("acct-1", "strateos")
        assert deleted is True

    @pytest.mark.asyncio
    async def test_returns_false_when_nothing_deleted(self):
        from api.utils import synthesis_credentials as store

        result = MagicMock()
        result.rowcount = 0
        session = _session_returning(result)
        with patch("api.utils.synthesis_credentials.AsyncSessionLocal", return_value=session):
            deleted = await store.delete_credential("acct-1", "strateos")
        assert deleted is False


class TestGetDecryptedKey:
    @pytest.mark.asyncio
    async def test_returns_none_when_not_configured(self):
        from api.utils import synthesis_credentials as store

        result = MagicMock()
        result.fetchone.return_value = None
        session = _session_returning(result)
        with patch("api.utils.synthesis_credentials.AsyncSessionLocal", return_value=session):
            key = await store.get_decrypted_key("acct-1", "strateos")
        assert key is None

    @pytest.mark.asyncio
    async def test_round_trips_the_real_stored_key(self):
        from api.utils import synthesis_credentials as store
        from api.utils.credential_vault import encrypt_credential

        real_key = "sk-account-own-strateos-key-9999"
        rec = MagicMock()
        rec._mapping = {"encrypted_key": encrypt_credential(real_key)}
        result = MagicMock()
        result.fetchone.return_value = rec
        session = _session_returning(result)

        with patch("api.utils.synthesis_credentials.AsyncSessionLocal", return_value=session):
            key = await store.get_decrypted_key("acct-1", "strateos")

        assert key == real_key


# ─── HTTP layer: POST/GET/DELETE /pharma/synthesis/credentials ─────────────

async def _fake_user_a(request):
    return {"user_id": _USER_A, "sub": _USER_A}


@pytest.fixture
def client():
    from fastapi import FastAPI
    from api.routes.synthesis import router

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_user_a):
        yield TestClient(app)


class TestSaveCredentialEndpoint:
    def test_rejects_unsupported_provider(self, client):
        r = client.post("/api/v1/pharma/synthesis/credentials", json={
            "provider": "not_a_real_provider", "api_key": "sk-whatever-0000",
        })
        assert r.status_code == 422

    def test_rejects_short_key(self, client):
        r = client.post("/api/v1/pharma/synthesis/credentials", json={
            "provider": "strateos", "api_key": "short",
        })
        assert r.status_code == 422

    def test_saves_and_never_echoes_plaintext(self, client):
        with patch("api.routes.synthesis._cred_store.save_credential",
                   AsyncMock(return_value={"provider": "strateos", "key_last4": "0001", "saved": True})) as mock_save:
            r = client.post("/api/v1/pharma/synthesis/credentials", json={
                "provider": "strateos", "api_key": "sk-real-secret-0001",
            })
        assert r.status_code == 200
        body = r.json()
        assert body["saved"] is True
        assert body["key_last4"] == "0001"
        assert "sk-real-secret-0001" not in r.text
        # account_id resolved from the JWT mock, not a client-supplied field
        assert mock_save.call_args[0][0] == _USER_A


class TestListCredentialsEndpoint:
    def test_returns_supported_providers_and_configured_list(self, client):
        with patch("api.routes.synthesis._cred_store.list_credentials",
                   AsyncMock(return_value=[{"provider": "strateos", "key_last4": "0001",
                                             "is_active": True, "updated_at": None}])):
            r = client.get("/api/v1/pharma/synthesis/credentials")
        assert r.status_code == 200
        body = r.json()
        assert body["credentials"][0]["provider"] == "strateos"
        assert "strateos" in body["supported_providers"]
        assert "emerald" in body["supported_providers"]


class TestDeleteCredentialEndpoint:
    def test_404_when_nothing_to_delete(self, client):
        with patch("api.routes.synthesis._cred_store.delete_credential",
                   AsyncMock(return_value=False)):
            r = client.delete("/api/v1/pharma/synthesis/credentials/strateos")
        assert r.status_code == 404

    def test_200_when_deleted(self, client):
        with patch("api.routes.synthesis._cred_store.delete_credential",
                   AsyncMock(return_value=True)):
            r = client.delete("/api/v1/pharma/synthesis/credentials/strateos")
        assert r.status_code == 200
        assert r.json()["deleted"] is True
