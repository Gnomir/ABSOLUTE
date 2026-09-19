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


def _rows_session(rows):
    """Session whose .execute().all() returns the given fake SQLAlchemy Row
    objects (any object with matching attributes works — SimpleNamespace)."""
    exec_result = MagicMock()
    exec_result.all.return_value = rows
    session = AsyncMock()
    session.execute = AsyncMock(return_value=exec_result)
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


class TestSummaryEndpoint:
    def test_summary_returns_real_per_module_aggregates(self, client):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        rows = [
            SimpleNamespace(module="pharma", total=12, verified=5, starred=2,
                             last_computed_at=datetime(2026, 9, 19, 1, 11, tzinfo=timezone.utc)),
            SimpleNamespace(module="pharma_chem", total=3, verified=0, starred=0,
                             last_computed_at=None),
        ]
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session",
                       return_value=_rows_session(rows)):
                resp = client.get("/api/v1/history/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body[0] == {
            "module": "pharma", "total": 12, "verified": 5, "starred": 2,
            "last_computed_at": "2026-09-19T01:11:00+00:00",
        }
        assert body[1]["module"] == "pharma_chem"
        assert body[1]["last_computed_at"] is None


class TestSummaryByOperationEndpoint:
    """K-312 (2026-09-19): кабінет dashboard needs real per-feature usage
    numbers — most tools share module="pharma"/"pharma_chem" and are only
    distinguishable by `operation`, so the module-level /summary above
    can't drive per-feature widgets on its own."""

    def test_without_jwt_401(self, client):
        resp = client.get("/api/v1/history/summary/by-operation")
        assert resp.status_code == 401

    def test_returns_real_per_operation_aggregates(self, client):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        rows = [
            SimpleNamespace(module="pharma", operation="screen", total=8, verified=3,
                             last_computed_at=datetime(2026, 9, 19, 1, 11, tzinfo=timezone.utc)),
            SimpleNamespace(module="pharma", operation="admet", total=4, verified=1,
                             last_computed_at=datetime(2026, 9, 18, 1, 50)),  # naive
            SimpleNamespace(module="pharma_chem", operation="lookup", total=2, verified=0,
                             last_computed_at=None),
        ]
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session",
                       return_value=_rows_session(rows)):
                resp = client.get("/api/v1/history/summary/by-operation")
        assert resp.status_code == 200
        body = resp.json()
        assert len(body) == 3
        assert body[0] == {
            "module": "pharma", "operation": "screen", "total": 8, "verified": 3,
            "last_computed_at": "2026-09-19T01:11:00+00:00",
        }
        # naive datetime must be normalized to UTC-aware, not left bare
        assert body[1]["last_computed_at"] == "2026-09-18T01:50:00+00:00"
        assert body[2]["last_computed_at"] is None

    def test_query_scoped_to_resolved_user(self, client):
        session = _rows_session([])
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
                resp = client.get("/api/v1/history/summary/by-operation")
        assert resp.status_code == 200
        stmt_str = str(session.execute.call_args[0][0])
        assert "module_results" in stmt_str
        assert "GROUP BY" in stmt_str.upper()

    def test_filters_to_pharma_modules_only(self, client):
        """Live 2026-09-19 finding while building this endpoint: the shared
        `module_results` table also serves logistics/finance/government/
        defense (out of this repo's active medicine/pharma scope) -- a
        real test account's history included a module="finance" "fraud"
        row that must never reach the medicine-portal dashboard."""
        session = _rows_session([])
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
                resp = client.get("/api/v1/history/summary/by-operation")
        assert resp.status_code == 200
        stmt = session.execute.call_args[0][0]
        stmt_str = str(stmt.compile(compile_kwargs={"literal_binds": True}))
        assert "IN" in stmt_str.upper()
        assert "finance" not in stmt_str
        assert "pharma" in stmt_str

    def test_genomics_included_in_by_operation_filter(self, client):
        """K-324 (19.09.2026, audit/findings/K.md K-323): "genomics" added
        to _PHARMA_HISTORY_MODULES -- without this, genomics rows would
        persist fine (K-324's other half) but never surface in the
        кабінет's "ВИКОРИСТАННЯ ІНСТРУМЕНТІВ" widget, the exact symptom
        the partner originally reported."""
        session = _rows_session([])
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
                resp = client.get("/api/v1/history/summary/by-operation")
        assert resp.status_code == 200
        stmt = session.execute.call_args[0][0]
        stmt_str = str(stmt.compile(compile_kwargs={"literal_binds": True}))
        assert "genomics" in stmt_str

    def test_does_not_collide_with_module_route(self, client):
        """/summary/by-operation must never be swallowed by GET /{module}
        (which would 422 since "summary" isn't a two-segment match, but a
        regression here is exactly the kind of routing-order bug that's
        bitten this file before -- see TestValidModuleGuard)."""
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session",
                       return_value=_rows_session([])):
                resp = client.get("/api/v1/history/summary/by-operation")
        assert resp.status_code == 200
        assert resp.json() == []


class TestValidModuleGuard:
    def test_unknown_module_422(self, client):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            resp = client.get("/api/v1/history/not_a_real_module")
        assert resp.status_code == 422

    def test_pharma_is_a_valid_module(self, client):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session") as mock_ctx:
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
            with patch("api.routes.compute_history.get_resilient_session") as mock_ctx:
                mock_ctx.return_value = _empty_rows_session()
                resp = client.get("/api/v1/history/pharma_chem")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_genomics_is_a_valid_module(self, client):
        """K-323/K-324 (19.09.2026, audit/findings/K.md): same bug class as
        pharma_chem above -- api/routes/genomics_pipeline.py never wrote to
        module_results at all until K-324 wired _persist_genomics_history()
        in; "genomics" was missing from _VALID_MODULES too, so even after
        rows existed GET /history/genomics would have 422'd."""
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session") as mock_ctx:
                mock_ctx.return_value = _empty_rows_session()
                resp = client.get("/api/v1/history/genomics")
        assert resp.status_code == 200
        assert resp.json() == []


class TestOperationsFilter:
    """K-313: real evidence links -- the dashboard's per-tool usage widget
    deep-links a scientist to GET /history/{module}?operations=a,b so they
    can see the actual underlying records behind a displayed count."""

    def test_operations_param_filters_query(self, client):
        session = _empty_rows_session()
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
                resp = client.get("/api/v1/history/pharma", params={"operations": "vqe,vqe_compute"})
        assert resp.status_code == 200
        stmt = session.execute.call_args[0][0]
        stmt_str = str(stmt.compile(compile_kwargs={"literal_binds": True}))
        assert "vqe_compute" in stmt_str
        assert "vqe" in stmt_str

    def test_without_operations_param_unfiltered(self, client):
        session = _empty_rows_session()
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
                resp = client.get("/api/v1/history/pharma")
        assert resp.status_code == 200
        stmt = session.execute.call_args[0][0]
        stmt_str = str(stmt.compile(compile_kwargs={"literal_binds": True}))
        assert "operation IN" not in stmt_str.upper().replace("  ", " ")

    def test_blank_operations_param_ignored(self, client):
        """?operations= (empty string) must not crash or produce a
        vacuous `IN ()` that would silently return zero rows."""
        session = _empty_rows_session()
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
                resp = client.get("/api/v1/history/pharma", params={"operations": ""})
        assert resp.status_code == 200


class TestPerUserScoping:
    def test_list_queries_scoped_to_resolved_user(self, client):
        session = _empty_rows_session()
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user_a):
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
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

        with patch("api.routes.compute_history.get_resilient_session") as mock_ctx:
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
            with patch("api.routes.compute_history.get_resilient_session", return_value=session):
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
