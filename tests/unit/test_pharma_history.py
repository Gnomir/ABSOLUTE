# -*- coding: utf-8 -*-
"""
Tests for pharma.py run-history integration (2026-08-03).

Closes the audit finding that compute_history.py listed "pharma" as a
supported module while pharma.py never wrote to it. Covers:
  - _history_account_id(): real JWT -> resolved id; no JWT -> None (never
    raises — /pharma/screen must stay usable by pure API-key/SDK callers)
  - _persist_pharma_history(): skips the DB write when uid is None,
    writes a ModuleResult(module="pharma") row when a real user is present
  - /pharma/screen and /pharma/screen/selectivity call the persist helper
    on success, and keep working (200) even with no JWT at all
"""
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi import HTTPException

_USER = "pharma_history_test@example.com"


async def _fake_user(request):
    return {"user_id": _USER, "sub": _USER}


def _make_compound(idx=1, mw=350.0, logp=2.5, hbd=3, hba=6, rot_bonds=5):
    return {
        "id": f"COMP_{idx}", "smiles": f"CCO_{idx}",
        "molecular_weight": mw, "logp": logp, "hbd": hbd, "hba": hba,
        "rotatable_bonds": rot_bonds,
    }


# ─── _history_account_id ─────────────────────────────────────────────────────

class TestHistoryAccountId:
    @pytest.mark.asyncio
    async def test_resolves_real_user(self):
        from api.routes.pharma import _history_account_id

        request = MagicMock()
        request.headers = {}
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=_fake_user):
            uid = await _history_account_id(request)
        assert uid == _USER

    @pytest.mark.asyncio
    async def test_no_jwt_returns_none_never_raises(self):
        from api.routes.pharma import _history_account_id

        request = MagicMock()
        # 2026-08-15: request.headers must be a real (empty) dict, not an
        # unconfigured MagicMock -- resolve_account_id() now also falls back
        # to resolve_developer_key_identity() (commit 4708363), which reads
        # request.headers.get("Authorization"/"X-API-Key", "") directly. An
        # unconfigured MagicMock().get(...) returns a truthy Mock instead of
        # "", so the fallback thought a dev key was present and crashed in
        # hashlib.sha256(raw_key.encode()) instead of exercising the
        # no-identity-at-all path this test is actually named for.
        request.headers = {}
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=HTTPException(401, "Not authenticated")):
            uid = await _history_account_id(request)
        assert uid is None


# ─── _persist_pharma_history ─────────────────────────────────────────────────

class TestPersistPharmaHistory:
    @pytest.mark.asyncio
    async def test_skips_write_when_no_account(self):
        from api.routes.pharma import _persist_pharma_history

        request = MagicMock()
        with patch("api.routes.pharma._history_account_id", AsyncMock(return_value=None)):
            with patch("api.routes.pharma.AsyncSessionLocal") as mock_ctx:
                await _persist_pharma_history(
                    request, operation="screen", label="EGFR", params={},
                    result={}, amplitude=0.9, engine="rust_native",
                    qubits=5, compute_ms=1.0)
        mock_ctx.assert_not_called()

    @pytest.mark.asyncio
    async def test_writes_module_result_for_real_account(self):
        from api.routes.pharma import _persist_pharma_history

        session = AsyncMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        request = MagicMock()
        with patch("api.routes.pharma._history_account_id", AsyncMock(return_value=_USER)):
            with patch("api.routes.pharma.AsyncSessionLocal", return_value=session):
                await _persist_pharma_history(
                    request, operation="screen", label="EGFR",
                    params={"compounds": 5}, result={"hit_rate_pct": 40.0},
                    amplitude=0.9, engine="rust_native", qubits=25, compute_ms=1.2)

        saved_row = session.add.call_args[0][0]
        assert saved_row.user_id == _USER
        assert saved_row.module == "pharma"
        assert saved_row.operation == "screen"
        assert saved_row.label == "EGFR"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_db_failure_does_not_raise(self):
        from api.routes.pharma import _persist_pharma_history

        request = MagicMock()
        with patch("api.routes.pharma._history_account_id", AsyncMock(return_value=_USER)):
            with patch("api.routes.pharma.AsyncSessionLocal", side_effect=RuntimeError("db down")):
                await _persist_pharma_history(
                    request, operation="screen", label="x", params={},
                    result={}, amplitude=0.9, engine="e", qubits=5, compute_ms=1.0)
        # no exception raised -> test passes


# ─── Endpoint-level wiring ────────────────────────────────────────────────────

class TestScreenEndpointHistoryWiring:
    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_screen_succeeds_without_jwt_history_skipped(self, client):
        """Regression guard: pure API-key callers (no JWT at all) must not
        be broken by adding history — the endpoint must still return 200."""
        with patch("api.routes.pharma._persist_pharma_history",
                   AsyncMock()) as mock_persist:
            resp = client.post("/api/v1/pharma/screen", json={
                "compounds": [_make_compound(1)],
                "binding_threshold_kcal": -7.0,
            })
        assert resp.status_code == 200
        mock_persist.assert_awaited_once()

    def test_selectivity_calls_persist_history(self, client):
        with patch("api.routes.pharma._persist_pharma_history",
                   AsyncMock()) as mock_persist:
            resp = client.post("/api/v1/pharma/screen/selectivity", json={
                "compounds": [_make_compound(1)],
                "targets": ["EGFR", "BRAF"],
            })
        assert resp.status_code == 200
        mock_persist.assert_awaited_once()
        call_kwargs = mock_persist.call_args.kwargs
        assert call_kwargs["operation"] == "screen_selectivity"
