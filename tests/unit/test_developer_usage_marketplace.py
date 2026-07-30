"""
Unit tests — Open AQOE Developer Platform: Usage Analytics + Marketplace

Tests:
  1.  GET /developer/usage — returns summary + by_key list
  2.  GET /developer/usage — summary totals match by_key sums
  3.  GET /developer/usage — empty keys returns zeros
  4.  GET /developer/usage — active_keys_count only counts active
  5.  GET /developer/usage — usage_pct is None when daily_call_limit=0
  6.  GET /developer/usage — usage_pct computed correctly
  7.  GET /developer/usage — peak key is highest calls_today
  8.  GET /developer/marketplace — returns categories list
  9.  GET /developer/marketplace — categories include 'all' + SDK + Lab Integration + Tool
  10. GET /developer/marketplace — returns items list
  11. GET /developer/marketplace — total equals len(items)
  12. GET /developer/marketplace — filter by SDK category
  13. GET /developer/marketplace — filter by Lab Integration category
  14. GET /developer/marketplace — filter by Tool category
  15. GET /developer/marketplace — search by name
  16. GET /developer/marketplace — search by tag
  17. GET /developer/marketplace — search case-insensitive
  18. GET /developer/marketplace — unknown category returns empty
  19. GET /developer/marketplace — each item has required fields
  20. GET /developer/marketplace — status values are stable/beta
  21. GET /developer/marketplace — SDK items have install_cmd
  22. GET /developer/marketplace — total items >= 30 (full catalog)
  23. Marketplace item: Python SDK present
  24. Marketplace item: CDD Vault present
  25. Marketplace item: AQOE CLI present
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_key_row(
    key_id: str = None,
    user_id: str = "user@example.com",
    tier: str = "free",
    environment: str = "live",
    is_active: bool = True,
    calls_today: int = 10,
    calls_total: int = 500,
    daily_call_limit: int = 1000,
):
    row = MagicMock()
    row.id = key_id or str(uuid.uuid4())
    row.user_id = user_id
    row.key_prefix = f"aqoe_{environment}_a3f8k2"
    row.name = "Test Key"
    row.tier = tier
    row.environment = environment
    row.is_active = is_active
    row.calls_today = calls_today
    row.calls_total = calls_total
    row.daily_call_limit = daily_call_limit
    row.last_used_at = None
    row.expires_at = None
    row.created_at = datetime(2026, 5, 1, tzinfo=timezone.utc)
    return row


@pytest.fixture()
def app_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as client:
        yield client


def _jwt_user(user_id: str = "user@example.com") -> dict:
    return {"user_id": user_id, "sub": user_id, "role": "user"}


@pytest.fixture()
def authed_client():
    """TestClient with get_current_user overridden via dependency_overrides."""
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _jwt_user()
    with TestClient(_app, raise_server_exceptions=False) as client:
        yield client
    _app.dependency_overrides.clear()


# ── 1–7: GET /developer/usage ─────────────────────────────────────────────────

class TestDeveloperUsageEndpoint:
    def test_usage_returns_summary(self, authed_client):
        rows = [_make_key_row(calls_today=5, calls_total=100)]
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, rows)
            resp = authed_client.get("/api/v1/developer/usage")
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "by_key" in data

    def test_usage_summary_totals_match_by_key(self, authed_client):
        rows = [
            _make_key_row(calls_today=10, calls_total=200),
            _make_key_row(calls_today=30, calls_total=800),
        ]
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, rows)
            resp = authed_client.get("/api/v1/developer/usage")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["total_calls_today"] == 40
        assert data["summary"]["total_calls_total"] == 1000

    def test_usage_empty_keys_returns_zeros(self, authed_client):
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, [])
            resp = authed_client.get("/api/v1/developer/usage")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["total_calls_today"] == 0
        assert data["summary"]["active_keys_count"] == 0

    def test_usage_active_keys_count(self, authed_client):
        rows = [
            _make_key_row(is_active=True),
            _make_key_row(is_active=False),
            _make_key_row(is_active=True),
        ]
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, rows)
            resp = authed_client.get("/api/v1/developer/usage")
        assert resp.status_code == 200
        assert resp.json()["summary"]["active_keys_count"] == 2

    def test_usage_pct_none_when_unlimited(self, authed_client):
        rows = [_make_key_row(calls_today=50, daily_call_limit=0)]
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, rows)
            resp = authed_client.get("/api/v1/developer/usage")
        assert resp.status_code == 200
        assert resp.json()["by_key"][0]["usage_pct"] is None

    def test_usage_pct_computed_correctly(self, authed_client):
        rows = [_make_key_row(calls_today=250, daily_call_limit=1000)]
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, rows)
            resp = authed_client.get("/api/v1/developer/usage")
        assert resp.status_code == 200
        assert resp.json()["by_key"][0]["usage_pct"] == 25.0

    def test_usage_peak_key_is_highest_calls_today(self, authed_client):
        row_a = _make_key_row(calls_today=5)
        row_b = _make_key_row(calls_today=100)
        row_b.key_prefix = "aqoe_live_peak99"
        rows = [row_b, row_a]  # already sorted desc by mock
        with patch("api.db.database.AsyncSessionLocal") as mock_db:
            _setup_db_mock(mock_db, rows)
            resp = authed_client.get("/api/v1/developer/usage")
        assert resp.status_code == 200
        assert resp.json()["summary"]["peak_calls_today_key"] == "aqoe_live_peak99"


# ── 8–22: GET /developer/marketplace ─────────────────────────────────────────

class TestDeveloperMarketplaceEndpoint:
    def _get(self, app_client, **params):
        return app_client.get("/api/v1/developer/marketplace", params=params)

    def test_marketplace_returns_categories(self, app_client):
        resp = self._get(app_client)
        assert resp.status_code == 200
        assert "categories" in resp.json()

    def test_marketplace_categories_include_all_and_types(self, app_client):
        resp = self._get(app_client)
        cats = resp.json()["categories"]
        assert "all" in cats
        assert "SDK" in cats
        assert "Lab Integration" in cats
        assert "Tool" in cats

    def test_marketplace_returns_items_list(self, app_client):
        resp = self._get(app_client)
        assert "items" in resp.json()
        assert isinstance(resp.json()["items"], list)

    def test_marketplace_total_matches_items_len(self, app_client):
        resp = self._get(app_client)
        data = resp.json()
        assert data["total"] == len(data["items"])

    def test_marketplace_filter_sdk(self, app_client):
        resp = self._get(app_client, category="SDK")
        data = resp.json()
        assert data["total"] > 0
        for item in data["items"]:
            assert item["category"] == "SDK"

    def test_marketplace_filter_lab_integration(self, app_client):
        resp = self._get(app_client, category="Lab Integration")
        data = resp.json()
        assert data["total"] > 0
        for item in data["items"]:
            assert item["category"] == "Lab Integration"

    def test_marketplace_filter_tool(self, app_client):
        resp = self._get(app_client, category="Tool")
        data = resp.json()
        assert data["total"] > 0
        for item in data["items"]:
            assert item["category"] == "Tool"

    def test_marketplace_search_by_name(self, app_client):
        resp = self._get(app_client, search="python")
        data = resp.json()
        assert data["total"] >= 1
        names = [i["name"].lower() for i in data["items"]]
        assert any("python" in n for n in names)

    def test_marketplace_search_by_tag(self, app_client):
        resp = self._get(app_client, search="knime")
        data = resp.json()
        assert data["total"] >= 1

    def test_marketplace_search_case_insensitive(self, app_client):
        resp_lower = self._get(app_client, search="python")
        resp_upper = self._get(app_client, search="PYTHON")
        assert resp_lower.json()["total"] == resp_upper.json()["total"]

    def test_marketplace_unknown_category_empty(self, app_client):
        resp = self._get(app_client, category="UnknownCat999")
        assert resp.json()["total"] == 0
        assert resp.json()["items"] == []

    def test_marketplace_items_have_required_fields(self, app_client):
        resp = self._get(app_client)
        required = {"id", "name", "category", "description", "install_cmd", "status", "tests_count", "tags"}
        for item in resp.json()["items"]:
            assert required <= set(item.keys()), f"Missing fields in {item['id']}"

    def test_marketplace_status_values(self, app_client):
        resp = self._get(app_client)
        for item in resp.json()["items"]:
            assert item["status"] in ("stable", "beta")

    def test_marketplace_sdk_items_have_install_cmd(self, app_client):
        resp = self._get(app_client, category="SDK")
        for item in resp.json()["items"]:
            assert item["install_cmd"]

    def test_marketplace_total_items_ge_30(self, app_client):
        resp = self._get(app_client)
        assert resp.json()["total"] >= 30


# ── 23–25: Specific items present ─────────────────────────────────────────────

class TestMarketplaceSpecificItems:
    def _all_items(self, app_client):
        return app_client.get("/api/v1/developer/marketplace").json()["items"]

    def test_python_sdk_present(self, app_client):
        ids = [i["id"] for i in self._all_items(app_client)]
        assert "sdk-python" in ids

    def test_cdd_vault_present(self, app_client):
        ids = [i["id"] for i in self._all_items(app_client)]
        assert "lab-cdd" in ids

    def test_aqoe_cli_present(self, app_client):
        ids = [i["id"] for i in self._all_items(app_client)]
        assert "tool-cli" in ids


# ── DB mock helper ────────────────────────────────────────────────────────────

def _setup_db_mock(mock_db, rows):
    mock_session = AsyncMock()
    mock_db.return_value.__aenter__ = AsyncMock(return_value=mock_session)
    mock_db.return_value.__aexit__ = AsyncMock(return_value=None)
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = rows
    mock_session.execute = AsyncMock(return_value=mock_result)
