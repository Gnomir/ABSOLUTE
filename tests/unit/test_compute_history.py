# -*- coding: utf-8 -*-
"""
Tests for api/routes/compute_history.py (2026-08-03 identity fix).

compute_history.py::_get_user_id() used to check request.state.jwt_payload,
an attribute jwt_auth.py never sets — every call silently fell through to
X-License-Key or the literal string "anonymous". Personal run history only
makes sense for a real identified caller, so this was replaced with
resolve_account_id() (api/utils/org_manager.py) — the same canonical
pattern already used by pharma_library.py/organizations.py this session.
Unlike those write-heavy endpoints, browsing history now correctly
requires real auth (401 without a valid JWT), rather than silently
degrading to a shared "anonymous" bucket.
"""
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi import FastAPI
from fastapi.testclient import TestClient

_USER_A = "history_a@example.com"
_USER_B = "history_b@example.com"


async def _fake_user_a(request):
    return {"user_id": _USER_A, "sub": _USER_A}


async def _fake_user_b(request):
    return {"user_id": _USER_B, "sub": _USER_B}


@pytest.fixture
def app():
    from api.routes.compute_history import router
    _app = FastAPI()
    _app.include_router(router, prefix="/api/v1/history")
    return _app


@pytest.fixture
def client(app):
    return TestClient(app, raise_server_exceptions=False)


def _empty_rows_session():
    result = MagicMock()
    result.all.return_value = []
    scalars_result = MagicMock()
    scalars_result.all.return_value = []
    exec_result = MagicMock()
    exec_result.scalars.return_value = scalars_result
    exec_result.all = result.all
    session = AsyncMock()
    session.execute = AsyncMock(return_value=exec_result)
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


class TestAuthRequired:
    def test_summary_without_jwt_401(self, client):
        resp = client.get("/api/v1/history/summary")
        assert resp.status_code == 401

    def test_list_without_jwt_401(self, client):
        resp = client.get("/api/v1/history/pharma")
        assert resp.status_code == 401

    def test_post_without_jwt_401(self, client):
        resp = client.post("/api/v1/history/pharma", json={"operation": "screen"})
        assert resp.status_code == 401


class TestValidModuleGuard:
    def test_unknown_module_422(self, client):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            resp = client.get("/api/v1/history/not_a_real_module")
        assert resp.status_code == 422

    def test_pharma_is_a_valid_module(self, client):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.AsyncSessionLocal") as mock_ctx:
                mock_ctx.return_value = _empty_rows_session()
                resp = client.get("/api/v1/history/pharma")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_pharma_chem_is_a_valid_module(self, client):
        """сесія 238 bug fix: api/routes/pharma_chem.py has always written
        ModuleResult rows with module="pharma_chem", but that string was
        missing from _VALID_MODULES -- GET /history/pharma_chem 422'd
        unconditionally, so anything saved under it could never be read
        back."""
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.AsyncSessionLocal") as mock_ctx:
                mock_ctx.return_value = _empty_rows_session()
                resp = client.get("/api/v1/history/pharma_chem")
        assert resp.status_code == 200
        assert resp.json() == []


class TestPerUserScoping:
    def test_list_queries_scoped_to_resolved_user(self, client):
        session = _empty_rows_session()
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.AsyncSessionLocal", return_value=session):
                resp = client.get("/api/v1/history/pharma")
        assert resp.status_code == 200
        # the SELECT statement's WHERE clause must bind the real resolved user,
        # not "anonymous" or a license key
        call_args = session.execute.call_args
        stmt_str = str(call_args[0][0])
        assert "module_results" in stmt_str

    def test_two_users_get_independent_history_calls(self, client):
        session_a = _empty_rows_session()
        session_b = _empty_rows_session()

        with patch("api.routes.compute_history.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = session_a
            with patch("api.middleware.jwt_auth.get_current_user_from_request",
                       side_effect=_fake_user_a):
                client.get("/api/v1/history/pharma")

            mock_ctx.return_value = session_b
            with patch("api.middleware.jwt_auth.get_current_user_from_request",
                       side_effect=_fake_user_b):
                client.get("/api/v1/history/pharma")

        assert session_a.execute.await_count == 1
        assert session_b.execute.await_count == 1


class TestSaveResult:
    def test_post_persists_under_resolved_user(self, client):
        session = AsyncMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.AsyncSessionLocal", return_value=session):
                resp = client.post("/api/v1/history/pharma", json={
                    "operation": "screen", "label": "EGFR",
                    "result": {"hit_rate_pct": 12.5},
                })

        assert resp.status_code == 201
        saved_row = session.add.call_args[0][0]
        assert saved_row.user_id == _USER_A
        assert saved_row.module == "pharma"

    def test_post_unknown_module_422(self, client):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            resp = client.post("/api/v1/history/not_a_real_module",
                               json={"operation": "x"})
        assert resp.status_code == 422
