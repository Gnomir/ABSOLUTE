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
from fastapi.testclient import TestClient

_TEST_USER_ID = "notif_user_1"
_OTHER_USER_ID = "notif_user_2"


def _clear_notification_rules() -> None:
    """K-443 (30.09.2026): rules now live in a real DB table
    (developer_notification_rules), not the removed _NOTIFICATION_RULES
    dict -- delete all rows to give each test a clean-slate. Plain sync
    psycopg2 (mirroring api/middleware/jwt_auth.py::_pg_connect()), not
    the async engine -- see test_developer_partner.py's
    _clear_partner_apps() for why asyncio.run() here would corrupt
    TestClient's own event-loop-bound connection pool."""
    import os
    password = os.environ.get("DB_PASSWORD", "")
    if not password:
        return  # SQLite dev fallback -- table is fresh per test DB file anyway
    import psycopg2
    conn = psycopg2.connect(
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ.get("DB_NAME", "absolute"),
        user=os.environ.get("DB_USER", "absolute"),
        password=password,
        connect_timeout=5,
    )
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM developer_notification_rules")
        conn.commit()
    finally:
        conn.close()


def _as_user(app, user_id: str = _TEST_USER_ID) -> None:
    from api.middleware.jwt_auth import get_current_user
    app.dependency_overrides[get_current_user] = lambda u=user_id: {"user_id": u, "sub": u}


@pytest.fixture()
def client():
    """K-443: a single shared app/TestClient, identity swapped via
    _as_user() as needed -- NOT two separate create_app() instances (see
    test_developer_partner.py's client fixture docstring for why two
    TestClient instances doing real async DB I/O in one test corrupts
    api/db/database.py's shared AsyncEngine connection pool)."""
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    _as_user(_app)
    with TestClient(_app, raise_server_exceptions=False) as c:
        _clear_notification_rules()
        yield c
    _app.dependency_overrides.clear()
    _clear_notification_rules()


@pytest.fixture()
def app_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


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
    def test_get_empty_initially(self, client):
        resp = client.get("/api/v1/developer/notifications")
        assert resp.status_code == 200
        assert resp.json()["rules"] == []

    def test_post_creates_rule(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        assert resp.status_code == 201

    def test_post_rule_appears_in_get(self, client):
        client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        resp = client.get("/api/v1/developer/notifications")
        assert resp.status_code == 200
        assert len(resp.json()["rules"]) == 1

    def test_post_rule_has_required_fields(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        data = resp.json()
        assert {"id", "trigger_type", "threshold", "channel", "destination", "enabled", "created_at"} <= set(data.keys())

    def test_new_rule_is_enabled(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        assert resp.json()["enabled"] is True


# ── 5–13: Validation ─────────────────────────────────────────────────────────

class TestNotificationsValidation:
    def test_invalid_trigger_type(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule(trigger_type="revenue"))
        assert resp.status_code == 422

    def test_usage_pct_threshold_over_100(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule(trigger_type="usage_pct", threshold=101))
        assert resp.status_code == 422

    def test_error_rate_threshold_negative(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule(trigger_type="error_rate", threshold=-1))
        assert resp.status_code == 422

    def test_invalid_channel(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule(channel="sms"))
        assert resp.status_code == 422

    def test_invalid_email_destination(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_email_rule(destination="notanemail"))
        assert resp.status_code == 422

    def test_webhook_non_http_destination(self, client):
        resp = client.post("/api/v1/developer/notifications", json=_valid_webhook_rule(destination="ftp://example.com/hook"))
        assert resp.status_code == 422

    def test_calls_spike_trigger_valid(self, client):
        resp = client.post("/api/v1/developer/notifications",
                           json=_valid_email_rule(trigger_type="calls_spike", threshold=500))
        assert resp.status_code == 201

    def test_daily_limit_trigger_valid(self, client):
        resp = client.post("/api/v1/developer/notifications",
                           json=_valid_email_rule(trigger_type="daily_limit", threshold=90))
        assert resp.status_code == 201

    def test_calls_spike_threshold_below_1(self, client):
        resp = client.post("/api/v1/developer/notifications",
                           json=_valid_email_rule(trigger_type="calls_spike", threshold=0))
        assert resp.status_code == 422


# ── 14–16: Delete ────────────────────────────────────────────────────────────

class TestNotificationsDelete:
    def test_delete_removes_rule(self, client):
        rule_id = client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        resp = client.delete(f"/api/v1/developer/notifications/{rule_id}")
        assert resp.status_code == 204
        assert client.get("/api/v1/developer/notifications").json()["rules"] == []

    def test_delete_unknown_id_returns_404(self, client):
        resp = client.delete("/api/v1/developer/notifications/doesnotexist")
        assert resp.status_code == 404

    def test_delete_one_keeps_others(self, client):
        id1 = client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        client.post("/api/v1/developer/notifications", json=_valid_webhook_rule())
        client.delete(f"/api/v1/developer/notifications/{id1}")
        rules = client.get("/api/v1/developer/notifications").json()["rules"]
        assert len(rules) == 1
        assert rules[0]["id"] != id1


# ── 17–19: Toggle ────────────────────────────────────────────────────────────

class TestNotificationsToggle:
    def test_toggle_disables_enabled_rule(self, client):
        rule_id = client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        resp = client.put(f"/api/v1/developer/notifications/{rule_id}/toggle")
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False

    def test_toggle_re_enables_disabled_rule(self, client):
        rule_id = client.post("/api/v1/developer/notifications", json=_valid_email_rule()).json()["id"]
        client.put(f"/api/v1/developer/notifications/{rule_id}/toggle")
        resp = client.put(f"/api/v1/developer/notifications/{rule_id}/toggle")
        assert resp.json()["enabled"] is True

    def test_toggle_unknown_id_returns_404(self, client):
        resp = client.put("/api/v1/developer/notifications/doesnotexist/toggle")
        assert resp.status_code == 404


# ── 20–22: Auth + isolation ───────────────────────────────────────────────────

class TestNotificationsAuthIsolation:
    def test_get_requires_auth(self, app_client):
        resp = app_client.get("/api/v1/developer/notifications")
        assert resp.status_code in (401, 403)

    def test_post_requires_auth(self, app_client):
        resp = app_client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        assert resp.status_code in (401, 403)

    def test_user_isolation(self, client):
        client.post("/api/v1/developer/notifications", json=_valid_email_rule())
        _as_user(client.app, _OTHER_USER_ID)
        rules2 = client.get("/api/v1/developer/notifications").json()["rules"]
        assert rules2 == []
