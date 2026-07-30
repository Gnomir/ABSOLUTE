"""
Unit tests — Open AQOE Developer Platform: Notifications Endpoint

Tests:
  1.  GET /developer/notifications — returns empty list initially
  2.  POST /developer/notifications — creates rule, returns 201
  3.  POST — created rule appears in GET list
  4.  POST — rule contains all required fields
  5.  POST — invalid trigger_type → 422
  6.  POST — threshold out of range for usage_pct → 422
  7.  POST — threshold out of range for error_rate → 422
  8.  POST — invalid channel → 422
  9.  POST — invalid email destination → 422
  10. POST — webhook destination requires http(s) URL → 422
  11. POST — calls_spike trigger succeeds
  12. POST — daily_limit trigger succeeds
  13. POST — calls_spike threshold < 1 → 422
  14. DELETE /developer/notifications/{id} — removes rule
  15. DELETE — unknown id → 404
  16. DELETE — other rules remain after delete
  17. PUT /developer/notifications/{id}/toggle — disables enabled rule
  18. PUT toggle — re-enables disabled rule
  19. PUT toggle — unknown id → 404
  20. GET without auth → 401
  21. POST without auth → 401
  22. User isolation — user A cannot see user B's rules
"""
from __future__ import annotations

import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture()
def authed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    import api.routes.developer as dev_mod
    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: {"user_id": "notif_user_1", "sub": "notif_user_1"}
    with __import__("fastapi").testclient.TestClient(_app, raise_server_exceptions=False) as client:
        # clear in-memory store before each test
        dev_mod._NOTIFICATION_RULES.clear()
        yield client
    _app.dependency_overrides.clear()
    dev_mod._NOTIFICATION_RULES.clear()


@pytest.fixture()
def authed_client2():
    """Second user for isolation tests."""
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: {"user_id": "notif_user_2", "sub": "notif_user_2"}
    with __import__("fastapi").testclient.TestClient(_app, raise_server_exceptions=False) as client:
        yield client
    _app.dependency_overrides.clear()


def _valid_email_rule(**kwargs):
    base = {"trigger_type": "usage_pct", "threshold": 80, "channel": "email", "destination": "dev@example.com"}
    base.update(kwargs)
    return base


def _valid_webhook_rule(**kwargs):
    base = {"trigger_type": "error_rate", "threshold": 2.0, "channel": "webhook", "destination": "https://example.com/hook"}
    base.update(kwargs)
    return base


# ── 1–4: Basic CRUD ──────────────────────────────────────────────────────────

class TestNotificationsBasic:
    def test_get_empty_initially(self, authed_client):
        resp = authed_client.get("/api/v1/developer/notifications")
        assert resp.status_code == 200
        assert resp.json()["rules"] == []

    def test_post_creates_rule(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        assert resp.status_code == 201

    def test_post_rule_appears_in_get(self, authed_client):
        authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        resp = authed_client.get("/api/v1/developer/notifications")
        assert resp.status_code == 200
        assert len(resp.json()["rules"]) == 1

    def test_post_rule_has_required_fields(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        data = resp.json()
        assert {"id", "trigger_type", "threshold", "channel", "destination", "enabled", "created_at"} <= set(data.keys())

    def test_new_rule_is_enabled(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        assert resp.json()["enabled"] is True


# ── 5–13: Validation ─────────────────────────────────────────────────────────

class TestNotificationsValidation:
    def test_invalid_trigger_type(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule(trigger_type="revenue"))
        assert resp.status_code == 422

    def test_usage_pct_threshold_over_100(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule(trigger_type="usage_pct", threshold=101))
        assert resp.status_code == 422

    def test_error_rate_threshold_negative(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule(trigger_type="error_rate", threshold=-1))
        assert resp.status_code == 422

    def test_invalid_channel(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule(channel="sms"))
        assert resp.status_code == 422

    def test_invalid_email_destination(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule(destination="notanemail"))
        assert resp.status_code == 422

    def test_webhook_non_http_destination(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications", json=_valid_webhook_rule(destination="ftp://example.com/hook"))
        assert resp.status_code == 422

    def test_calls_spike_trigger_valid(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications",
                                  json=_valid_email_rule(trigger_type="calls_spike", threshold=500))
        assert resp.status_code == 201

    def test_daily_limit_trigger_valid(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications",
                                  json=_valid_email_rule(trigger_type="daily_limit", threshold=90))
        assert resp.status_code == 201

    def test_calls_spike_threshold_below_1(self, authed_client):
        resp = authed_client.post("/api/v1/developer/notifications",
                                  json=_valid_email_rule(trigger_type="calls_spike", threshold=0))
        assert resp.status_code == 422


# ── 14–16: Delete ────────────────────────────────────────────────────────────

class TestNotificationsDelete:
    def test_delete_removes_rule(self, authed_client):
        rule_id = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        resp = authed_client.delete(f"/api/v1/developer/notifications/{rule_id}")
        assert resp.status_code == 204
        assert authed_client.get("/api/v1/developer/notifications").json()["rules"] == []

    def test_delete_unknown_id_returns_404(self, authed_client):
        resp = authed_client.delete("/api/v1/developer/notifications/doesnotexist")
        assert resp.status_code == 404

    def test_delete_one_keeps_others(self, authed_client):
        id1 = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        authed_client.post("/api/v1/developer/notifications", json=_valid_webhook_rule())
        authed_client.delete(f"/api/v1/developer/notifications/{id1}")
        rules = authed_client.get("/api/v1/developer/notifications").json()["rules"]
        assert len(rules) == 1
        assert rules[0]["id"] != id1


# ── 17–19: Toggle ────────────────────────────────────────────────────────────

class TestNotificationsToggle:
    def test_toggle_disables_enabled_rule(self, authed_client):
        rule_id = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        resp = authed_client.put(f"/api/v1/developer/notifications/{rule_id}/toggle")
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False

    def test_toggle_re_enables_disabled_rule(self, authed_client):
        rule_id = authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        authed_client.put(f"/api/v1/developer/notifications/{rule_id}/toggle")
        resp = authed_client.put(f"/api/v1/developer/notifications/{rule_id}/toggle")
        assert resp.json()["enabled"] is True

    def test_toggle_unknown_id_returns_404(self, authed_client):
        resp = authed_client.put("/api/v1/developer/notifications/doesnotexist/toggle")
        assert resp.status_code == 404


# ── 20–22: Auth + isolation ───────────────────────────────────────────────────

class TestNotificationsAuthIsolation:
    def test_get_requires_auth(self, app_client):
        resp = app_client.get("/api/v1/developer/notifications")
        assert resp.status_code in (401, 403)

    def test_post_requires_auth(self, app_client):
        resp = app_client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        assert resp.status_code in (401, 403)

    def test_user_isolation(self, authed_client, authed_client2):
        import api.routes.developer as dev_mod
        dev_mod._NOTIFICATION_RULES.clear()
        authed_client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        rules2 = authed_client2.get("/api/v1/developer/notifications").json()["rules"]
        assert rules2 == []


@pytest.fixture()
def app_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with __import__("fastapi").testclient.TestClient(_app, raise_server_exceptions=False) as client:
        yield client
