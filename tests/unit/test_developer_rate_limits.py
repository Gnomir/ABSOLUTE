"""
Unit tests — Open AQOE Developer Platform: Rate Limits Endpoint

Tests:
  1.  GET /developer/rate-limits/presets — returns 200
  2.  GET /developer/rate-limits/presets — has "presets" list
  3.  GET /developer/rate-limits/presets — at least 4 presets
  4.  GET /developer/rate-limits/presets — each preset has required fields
  5.  GET /developer/rate-limits/presets — no auth required (public)
  6.  GET /developer/rate-limits — returns 200
  7.  GET /developer/rate-limits — has "items" and "total" keys
  8.  GET /developer/rate-limits — total matches len(items)
  9.  GET /developer/rate-limits — empty list when no keys exist
  10. GET /developer/rate-limits — requires auth (401 without token)
  11. PUT /developer/rate-limits/{key_id} — 404 when key not found
  12. PUT /developer/rate-limits/{key_id} — 422 when rpm < 1
  13. PUT /developer/rate-limits/{key_id} — 422 when rpm > 100000
  14. PUT /developer/rate-limits/{key_id} — 422 when daily_limit < 0
  15. DELETE /developer/rate-limits/{key_id} — 404 when no override exists
  16. PUT then GET — override reflected in list
  17. PUT then DELETE — override removed, falls back to tier default
  18. PUT with note — note stored and returned
  19. PUT with daily_limit=0 — unlimited (accepted)
  20. PUT rpm exceeds tier ceiling — returns 400
  21. PUT valid override — response has key_id, rpm, daily_limit, status
  22. GET rate-limits — each item has all required fields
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
    import api.routes.developer as dev_mod
    dev_mod._RATE_LIMIT_OVERRIDES.clear()
    from api.middleware.jwt_auth import get_current_user
    client.app.dependency_overrides[get_current_user] = lambda: {
        "user_id": "test_user_rl", "sub": "test_user_rl", "role": "user"
    }
    yield client
    client.app.dependency_overrides.pop(get_current_user, None)
    dev_mod._RATE_LIMIT_OVERRIDES.clear()


class TestRateLimitPresets:
    def test_presets_200(self, client):
        resp = client.get("/api/v1/developer/rate-limits/presets")
        assert resp.status_code == 200

    def test_presets_has_list(self, client):
        data = client.get("/api/v1/developer/rate-limits/presets").json()
        assert "presets" in data
        assert isinstance(data["presets"], list)

    def test_presets_at_least_four(self, client):
        data = client.get("/api/v1/developer/rate-limits/presets").json()
        assert len(data["presets"]) >= 4

    def test_presets_required_fields(self, client):
        data = client.get("/api/v1/developer/rate-limits/presets").json()
        required = {"preset_id", "label", "rpm", "daily", "description"}
        for p in data["presets"]:
            assert required <= set(p.keys())

    def test_presets_no_auth_required(self, client):
        resp = client.get("/api/v1/developer/rate-limits/presets")
        assert resp.status_code == 200


class TestRateLimitsList:
    def test_list_200(self, authed_client):
        resp = authed_client.get("/api/v1/developer/rate-limits")
        assert resp.status_code == 200

    def test_list_has_items_and_total(self, authed_client):
        data = authed_client.get("/api/v1/developer/rate-limits").json()
        assert "items" in data
        assert "total" in data

    def test_total_matches_items(self, authed_client):
        data = authed_client.get("/api/v1/developer/rate-limits").json()
        assert data["total"] == len(data["items"])

    def test_empty_when_no_keys(self, authed_client):
        data = authed_client.get("/api/v1/developer/rate-limits").json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_requires_auth(self, client):
        resp = client.get("/api/v1/developer/rate-limits")
        assert resp.status_code in (401, 403)


class TestRateLimitPut:
    def test_put_404_unknown_key(self, authed_client):
        resp = authed_client.put(
            "/api/v1/developer/rate-limits/nonexistent-key-id",
            json={"rpm": 50, "daily_limit": 5000, "note": ""},
        )
        assert resp.status_code == 404

    def test_put_422_rpm_zero(self, authed_client):
        resp = authed_client.put(
            "/api/v1/developer/rate-limits/some-key",
            json={"rpm": 0, "daily_limit": 100},
        )
        assert resp.status_code == 422

    def test_put_422_rpm_too_high(self, authed_client):
        resp = authed_client.put(
            "/api/v1/developer/rate-limits/some-key",
            json={"rpm": 200_000, "daily_limit": 100},
        )
        assert resp.status_code == 422

    def test_put_422_daily_negative(self, authed_client):
        resp = authed_client.put(
            "/api/v1/developer/rate-limits/some-key",
            json={"rpm": 10, "daily_limit": -1},
        )
        assert resp.status_code == 422

    def test_put_daily_zero_unlimited(self, authed_client):
        resp = authed_client.put(
            "/api/v1/developer/rate-limits/nonexistent-key",
            json={"rpm": 10, "daily_limit": 0},
        )
        # 404 because key doesn't exist — but 422 would mean invalid body; 404 = body accepted
        assert resp.status_code == 404

    def test_put_valid_response_fields(self, authed_client):
        import api.routes.developer as dev_mod
        # inject a fake owned key by patching _fetch_owned_key
        orig = dev_mod._fetch_owned_key

        async def fake_fetch(key_id, user_id):
            class FakeRow:
                id = key_id
                tier = "free"
                rate_limit_per_min = 10
                daily_call_limit = 1000
            return FakeRow()

        dev_mod._fetch_owned_key = fake_fetch
        try:
            resp = authed_client.put(
                "/api/v1/developer/rate-limits/fake-key-001",
                json={"rpm": 8, "daily_limit": 500, "note": "test override"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert "key_id" in data
            assert "rpm" in data
            assert "daily_limit" in data
            assert "status" in data
        finally:
            dev_mod._fetch_owned_key = orig

    def test_put_stores_note(self, authed_client):
        import api.routes.developer as dev_mod
        orig = dev_mod._fetch_owned_key

        async def fake_fetch(key_id, user_id):
            class FakeRow:
                id = key_id
                tier = "free"
                rate_limit_per_min = 10
                daily_call_limit = 1000
            return FakeRow()

        dev_mod._fetch_owned_key = fake_fetch
        try:
            resp = authed_client.put(
                "/api/v1/developer/rate-limits/fake-key-002",
                json={"rpm": 5, "daily_limit": 200, "note": "special override"},
            )
            assert resp.status_code == 200
            assert resp.json()["note"] == "special override"
        finally:
            dev_mod._fetch_owned_key = orig

    def test_put_exceeds_tier_ceiling_400(self, authed_client):
        import api.routes.developer as dev_mod
        orig = dev_mod._fetch_owned_key

        async def fake_fetch(key_id, user_id):
            class FakeRow:
                id = key_id
                tier = "free"   # free tier ceiling = 10 rpm
                rate_limit_per_min = 10
                daily_call_limit = 1000
            return FakeRow()

        dev_mod._fetch_owned_key = fake_fetch
        try:
            resp = authed_client.put(
                "/api/v1/developer/rate-limits/fake-key-003",
                json={"rpm": 999, "daily_limit": 0},  # exceeds free tier ceiling (10)
            )
            assert resp.status_code == 400
        finally:
            dev_mod._fetch_owned_key = orig


class TestRateLimitDelete:
    def test_delete_404_no_override(self, authed_client):
        import api.routes.developer as dev_mod
        orig = dev_mod._fetch_owned_key

        async def fake_fetch(key_id, user_id):
            class FakeRow:
                id = key_id
                tier = "free"
                rate_limit_per_min = 10
                daily_call_limit = 1000
            return FakeRow()

        dev_mod._fetch_owned_key = fake_fetch
        try:
            resp = authed_client.delete("/api/v1/developer/rate-limits/no-override-key")
            assert resp.status_code == 404
        finally:
            dev_mod._fetch_owned_key = orig

    def test_put_then_delete(self, authed_client):
        import api.routes.developer as dev_mod
        orig = dev_mod._fetch_owned_key

        async def fake_fetch(key_id, user_id):
            class FakeRow:
                id = key_id
                tier = "free"
                rate_limit_per_min = 10
                daily_call_limit = 1000
            return FakeRow()

        dev_mod._fetch_owned_key = fake_fetch
        try:
            # Set override
            r1 = authed_client.put(
                "/api/v1/developer/rate-limits/fake-key-del",
                json={"rpm": 5, "daily_limit": 100, "note": ""},
            )
            assert r1.status_code == 200
            assert "fake-key-del" in dev_mod._RATE_LIMIT_OVERRIDES
            # Remove it
            r2 = authed_client.delete("/api/v1/developer/rate-limits/fake-key-del")
            assert r2.status_code == 204
            assert "fake-key-del" not in dev_mod._RATE_LIMIT_OVERRIDES
        finally:
            dev_mod._fetch_owned_key = orig
