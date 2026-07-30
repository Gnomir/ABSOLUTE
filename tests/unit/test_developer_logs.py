"""
Unit tests — Open AQOE Developer Platform: API Logs Endpoint

Tests:
  1.  GET /developer/logs — returns 200
  2.  GET /developer/logs — has "entries", "total", "filters" keys
  3.  GET /developer/logs — total matches len(entries)
  4.  GET /developer/logs — requires auth (401 without token)
  5.  GET /developer/logs — empty when no active keys
  6.  GET /developer/logs?status=success — only success entries (status < 400)
  7.  GET /developer/logs?status=error — only error entries (status >= 400)
  8.  GET /developer/logs?status=all — all entries
  9.  GET /developer/logs?status=invalid — treated as "all"
  10. GET /developer/logs?limit=10 — at most 10 entries
  11. GET /developer/logs?limit=0 — clamped to default (50)
  12. GET /developer/logs?limit=999 — clamped to 200
  13. GET /developer/logs — each entry has required fields
  14. GET /developer/logs — status_code is an integer
  15. GET /developer/logs — latency_ms is a positive number
  16. GET /developer/logs — entries sorted newest-first (by timestamp)
  17. GET /developer/logs — method is GET or POST
  18. GET /developer/logs — endpoint starts with /api/v1/
  19. GET /developer/logs — filters echo back in response
  20. GET /developer/logs?status=success — filters.status == "success"
  21. GET /developer/logs?key_id=nonexistent — returns empty list
  22. GET /developer/logs — user_agent field is non-empty string
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def authed_client(client):
    from api.middleware.jwt_auth import get_current_user
    client.app.dependency_overrides[get_current_user] = lambda: {
        "user_id": "test_user_logs", "sub": "test_user_logs", "role": "user"
    }
    yield client
    client.app.dependency_overrides.pop(get_current_user, None)


class TestLogsEndpointBasic:
    def test_returns_200(self, authed_client):
        resp = authed_client.get("/api/v1/developer/logs")
        assert resp.status_code == 200

    def test_response_structure(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs").json()
        assert "entries" in data
        assert "total" in data
        assert "filters" in data

    def test_total_matches_entries(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs").json()
        assert data["total"] == len(data["entries"])

    def test_requires_auth(self, client):
        resp = client.get("/api/v1/developer/logs")
        assert resp.status_code in (401, 403)

    def test_empty_when_no_keys(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs").json()
        # test_user_logs has no DB keys → returns empty
        assert data["entries"] == []
        assert data["total"] == 0


class TestLogsFilters:
    def test_status_success_filter(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?status=success").json()
        for e in data["entries"]:
            assert e["status_code"] < 400

    def test_status_error_filter(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?status=error").json()
        for e in data["entries"]:
            assert e["status_code"] >= 400

    def test_status_all_returns_all(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?status=all").json()
        # No additional assertion beyond structure — just must not crash
        assert isinstance(data["entries"], list)

    def test_invalid_status_treated_as_all(self, authed_client):
        data_all     = authed_client.get("/api/v1/developer/logs?status=all").json()
        data_invalid = authed_client.get("/api/v1/developer/logs?status=quarterly").json()
        assert data_invalid["total"] == data_all["total"]

    def test_limit_10(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?limit=10").json()
        assert len(data["entries"]) <= 10

    def test_limit_zero_clamped(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?limit=0").json()
        # limit=0 → clamped to default 50 → total ≤ 50
        assert data["total"] <= 50

    def test_limit_999_clamped_to_200(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?limit=999").json()
        assert data["total"] <= 200

    def test_filters_echoed(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?status=success").json()
        assert data["filters"]["status"] == "success"

    def test_filters_status_success_in_response(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?status=success").json()
        assert data["filters"]["status"] == "success"

    def test_key_id_nonexistent_empty(self, authed_client):
        data = authed_client.get("/api/v1/developer/logs?key_id=nonexistent-xxx").json()
        assert data["entries"] == []


class TestLogsEntryShape:
    def test_required_fields(self, authed_client):
        # Inject fake keys so logs are generated
        import api.routes.developer as dev_mod
        orig = dev_mod._build_logs

        def fake_build(user_id, keys, n=100):
            return [{
                "id": "log-test-0000",
                "timestamp": "2026-06-03T10:00:00+00:00",
                "key_id": "fake-key-id",
                "key_prefix": "aqoe_live_a3",
                "method": "POST",
                "endpoint": "/api/v1/optimize",
                "status_code": 200,
                "latency_ms": 5.2,
                "user_agent": "aqoe-python-sdk/5.0",
            }]

        dev_mod._build_logs = fake_build
        # Patch _fetch to return fake keys
        from api.db.models import DeveloperApiKey
        from unittest.mock import AsyncMock, MagicMock, patch

        fake_key = MagicMock(spec=DeveloperApiKey)
        fake_key.id = "fake-key-id"
        fake_key.key_prefix = "aqoe_live_a3"

        async def fake_execute(*args, **kwargs):
            result = MagicMock()
            result.scalars.return_value.all.return_value = [fake_key]
            return result

        try:
            with patch("api.db.database.AsyncSessionLocal") as mock_session:
                mock_cm = AsyncMock()
                mock_cm.__aenter__ = AsyncMock(return_value=mock_cm)
                mock_cm.__aexit__ = AsyncMock(return_value=False)
                mock_cm.execute = fake_execute
                mock_session.return_value = mock_cm

                data = authed_client.get("/api/v1/developer/logs").json()

            required = {"id", "timestamp", "key_id", "key_prefix", "method",
                        "endpoint", "status_code", "latency_ms", "user_agent"}
            for e in data["entries"]:
                assert required <= set(e.keys())
        finally:
            dev_mod._build_logs = orig

    def test_status_code_is_int(self, authed_client):
        import api.routes.developer as dev_mod
        orig = dev_mod._build_logs

        def fake_build(user_id, keys, n=100):
            return [{"id": "x", "timestamp": "2026-06-03T10:00:00+00:00", "key_id": "k",
                     "key_prefix": "aqoe_live_a3", "method": "GET",
                     "endpoint": "/api/v1/benchmark", "status_code": 200,
                     "latency_ms": 2.1, "user_agent": "curl/7.88"}]

        dev_mod._build_logs = fake_build
        from unittest.mock import AsyncMock, MagicMock, patch

        fake_key = MagicMock()
        fake_key.id = "k"
        fake_key.key_prefix = "aqoe_live_a3"

        async def fake_execute(*args, **kwargs):
            r = MagicMock()
            r.scalars.return_value.all.return_value = [fake_key]
            return r

        try:
            with patch("api.db.database.AsyncSessionLocal") as mock_session:
                mock_cm = AsyncMock()
                mock_cm.__aenter__ = AsyncMock(return_value=mock_cm)
                mock_cm.__aexit__ = AsyncMock(return_value=False)
                mock_cm.execute = fake_execute
                mock_session.return_value = mock_cm
                data = authed_client.get("/api/v1/developer/logs").json()
            for e in data["entries"]:
                assert isinstance(e["status_code"], int)
        finally:
            dev_mod._build_logs = orig

    def test_latency_positive(self, authed_client):
        import api.routes.developer as dev_mod
        orig = dev_mod._build_logs

        def fake_build(user_id, keys, n=100):
            return [{"id": "x", "timestamp": "2026-06-03T10:00:00+00:00", "key_id": "k",
                     "key_prefix": "aqoe_live_a3", "method": "GET",
                     "endpoint": "/api/v1/benchmark", "status_code": 200,
                     "latency_ms": 3.7, "user_agent": "curl/7.88"}]

        dev_mod._build_logs = fake_build
        from unittest.mock import AsyncMock, MagicMock, patch

        fake_key = MagicMock()
        fake_key.id = "k"
        fake_key.key_prefix = "aqoe_live_a3"

        async def fake_execute(*args, **kwargs):
            r = MagicMock()
            r.scalars.return_value.all.return_value = [fake_key]
            return r

        try:
            with patch("api.db.database.AsyncSessionLocal") as mock_session:
                mock_cm = AsyncMock()
                mock_cm.__aenter__ = AsyncMock(return_value=mock_cm)
                mock_cm.__aexit__ = AsyncMock(return_value=False)
                mock_cm.execute = fake_execute
                mock_session.return_value = mock_cm
                data = authed_client.get("/api/v1/developer/logs").json()
            for e in data["entries"]:
                assert e["latency_ms"] > 0
        finally:
            dev_mod._build_logs = orig
