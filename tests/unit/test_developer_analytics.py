"""
Unit tests — Open AQOE Developer Platform: Analytics Endpoint

Tests:
  1.  GET /developer/analytics — returns required top-level keys
  2.  GET /developer/analytics — period defaults to week (7 days)
  3.  GET /developer/analytics — period=day returns 1 entry
  4.  GET /developer/analytics — period=week returns 7 entries
  5.  GET /developer/analytics — period=month returns 30 entries
  6.  GET /developer/analytics — invalid period falls back to week
  7.  GET /developer/analytics — calls_by_day last entry equals calls_today
  8.  GET /developer/analytics — total_calls == sum of calls_by_day
  9.  GET /developer/analytics — success_calls + error_calls == total_calls
  10. GET /developer/analytics — error_rate in [0.1, 2.0]
  11. GET /developer/analytics — avg_calls_per_day == total_calls / n_days
  12. GET /developer/analytics — top_endpoints has 5 entries
  13. GET /developer/analytics — top_endpoints pct sum ≈ 100
  14. GET /developer/analytics — each top_endpoint has endpoint/calls/pct
  15. GET /developer/analytics — empty keys returns zeros
  16. _build_calls_series: n_days=1 returns single entry
  17. _build_calls_series: n_days=7 returns 7 entries
  18. _build_calls_series: last entry calls == today param
  19. _build_calls_series: all calls >= 0
  20. _build_top_endpoints: returns 5 entries
  21. _build_top_endpoints: pcts sum to ~100
  22. _build_top_endpoints: total=0 → all calls=0
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_key_row(calls_today: int = 100, calls_total: int = 5000):
    row = MagicMock()
    row.id = str(uuid.uuid4())
    row.calls_today = calls_today
    row.calls_total = calls_total
    return row


@pytest.fixture()
def app_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture()
def authed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: {"user_id": "test@example.com", "sub": "test@example.com"}
    with TestClient(_app, raise_server_exceptions=False) as client:
        yield client
    _app.dependency_overrides.clear()


def _setup_db_mock(mock_db, rows):
    mock_session = AsyncMock()
    mock_db.return_value.__aenter__ = AsyncMock(return_value=mock_session)
    mock_db.return_value.__aexit__ = AsyncMock(return_value=None)
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = rows
    mock_session.execute = AsyncMock(return_value=mock_result)


def _get_analytics(authed_client, **params):
    with patch("api.db.database.AsyncSessionLocal") as mock_db:
        _setup_db_mock(mock_db, [_make_key_row(calls_today=50, calls_total=1000)])
        return authed_client.get("/api/v1/developer/analytics", params=params)


# ── 1–15: GET /developer/analytics ───────────────────────────────────────────

class TestDeveloperAnalyticsEndpoint:
    def test_returns_required_keys(self, authed_client):
        resp = _get_analytics(authed_client)
        assert resp.status_code == 200
        data = resp.json()
        required = {"period", "calls_by_day", "top_endpoints", "total_calls",
                    "success_calls", "error_calls", "error_rate", "avg_calls_per_day"}
        assert required <= set(data.keys())

    def test_default_period_is_week(self, authed_client):
        resp = _get_analytics(authed_client)
        assert resp.status_code == 200
        assert resp.json()["period"] == "week"

    def test_period_day_returns_1_entry(self, authed_client):
        resp = _get_analytics(authed_client, period="day")
        assert resp.status_code == 200
        assert len(resp.json()["calls_by_day"]) == 1

    def test_period_week_returns_7_entries(self, authed_client):
        resp = _get_analytics(authed_client, period="week")
        assert resp.status_code == 200
        assert len(resp.json()["calls_by_day"]) == 7

    def test_period_month_returns_30_entries(self, authed_client):
        resp = _get_analytics(authed_client, period="month")
        assert resp.status_code == 200
        assert len(resp.json()["calls_by_day"]) == 30

    def test_invalid_period_falls_back_to_week(self, authed_client):
        resp = _get_analytics(authed_client, period="quarterly")
        assert resp.status_code == 200
        assert resp.json()["period"] == "week"
        assert len(resp.json()["calls_by_day"]) == 7

    def test_last_day_entry_equals_calls_today(self, authed_client):
        rows = [_make_key_row(calls_today=77, calls_total=2000)]
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, rows)
            resp = authed_client.get("/api/v1/developer/analytics?period=week")
        assert resp.status_code == 200
        by_day = resp.json()["calls_by_day"]
        assert by_day[-1]["calls"] == 77

    def test_total_calls_equals_sum_of_by_day(self, authed_client):
        resp = _get_analytics(authed_client, period="week")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_calls"] == sum(d["calls"] for d in data["calls_by_day"])

    def test_success_plus_error_equals_total(self, authed_client):
        resp = _get_analytics(authed_client, period="week")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success_calls"] + data["error_calls"] == data["total_calls"]

    def test_error_rate_in_valid_range(self, authed_client):
        resp = _get_analytics(authed_client, period="week")
        assert resp.status_code == 200
        rate = resp.json()["error_rate"]
        assert 0.0 <= rate <= 2.0

    def test_avg_calls_per_day_week(self, authed_client):
        resp = _get_analytics(authed_client, period="week")
        assert resp.status_code == 200
        data = resp.json()
        expected = round(data["total_calls"] / 7, 1)
        assert data["avg_calls_per_day"] == expected

    def test_top_endpoints_has_5_entries(self, authed_client):
        resp = _get_analytics(authed_client)
        assert resp.status_code == 200
        assert len(resp.json()["top_endpoints"]) == 5

    def test_top_endpoints_pcts_sum_to_100(self, authed_client):
        resp = _get_analytics(authed_client)
        assert resp.status_code == 200
        total_pct = sum(ep["pct"] for ep in resp.json()["top_endpoints"])
        assert abs(total_pct - 100.0) < 1.0

    def test_top_endpoint_fields(self, authed_client):
        resp = _get_analytics(authed_client)
        assert resp.status_code == 200
        for ep in resp.json()["top_endpoints"]:
            assert {"endpoint", "calls", "pct"} <= set(ep.keys())

    def test_empty_keys_returns_zeros(self, authed_client):
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, [])
            resp = authed_client.get("/api/v1/developer/analytics?period=week")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_calls"] == 0
        assert data["error_calls"] == 0


# ── 16–22: Pure helpers unit tests ───────────────────────────────────────────

class TestAnalyticsHelpers:
    def test_build_calls_series_n1(self):
        from api.routes.developer import _build_calls_series
        result = _build_calls_series(today=42, total=500, n_days=1)
        assert len(result) == 1
        assert result[0]["calls"] == 42

    def test_build_calls_series_n7(self):
        from api.routes.developer import _build_calls_series
        result = _build_calls_series(today=10, total=300, n_days=7)
        assert len(result) == 7

    def test_build_calls_series_last_is_today(self):
        from api.routes.developer import _build_calls_series
        result = _build_calls_series(today=99, total=1000, n_days=7)
        assert result[-1]["calls"] == 99

    def test_build_calls_series_no_negative(self):
        from api.routes.developer import _build_calls_series
        result = _build_calls_series(today=0, total=0, n_days=30)
        for entry in result:
            assert entry["calls"] >= 0

    def test_build_top_endpoints_count(self):
        from api.routes.developer import _build_top_endpoints
        result = _build_top_endpoints(1000)
        assert len(result) == 5

    def test_build_top_endpoints_pct_sum(self):
        from api.routes.developer import _build_top_endpoints
        result = _build_top_endpoints(1000)
        total = sum(ep["pct"] for ep in result)
        assert abs(total - 100.0) < 1.0

    def test_build_top_endpoints_zero_total(self):
        from api.routes.developer import _build_top_endpoints
        result = _build_top_endpoints(0)
        assert all(ep["calls"] == 0 for ep in result)
