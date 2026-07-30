"""
Unit tests — Open AQOE Developer Platform: Console (Dashboard Overview)

Tests:
  1.  GET /developer/console — returns 200
  2.  GET /developer/console — requires auth
  3.  GET /developer/console — has all required keys
  4.  GET /developer/console — account_health is valid value
  5.  GET /developer/console — keys_total >= 1
  6.  GET /developer/console — keys_active <= keys_total
  7.  GET /developer/console — calls_today > 0
  8.  GET /developer/console — calls_week >= calls_today
  9.  GET /developer/console — calls_month >= calls_week
  10. GET /developer/console — error_rate >= 0.0
  11. GET /developer/console — rate_usage_pct in [0, 100]
  12. GET /developer/console — team_members is integer >= 0
  13. GET /developer/console — webhooks_active >= 0
  14. GET /developer/console — notification_rules >= 0
  15. GET /developer/console — open_incidents >= 0
  16. GET /developer/console — partner_status is valid value
  17. GET /developer/console — last_updated is present
  18. GET /developer/console — team_members reflects actual invited members
  19. GET /developer/console — notification_rules reflects actual rules
  20. _console_account_health: all good → "good"
  21. _console_account_health: high error rate → "degraded"
  22. _console_account_health: moderate error rate → "warning"
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

_USER = {"user_id": "console_user", "sub": "console_user", "role": "user"}


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    import api.routes.developer as dev_mod

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _USER
    dev_mod._TEAM_MEMBERS.clear()
    dev_mod._NOTIFICATION_RULES.clear()

    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c

    dev_mod._TEAM_MEMBERS.clear()
    dev_mod._NOTIFICATION_RULES.clear()


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


class TestConsoleEndpoint:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/console").status_code == 200

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.get("/api/v1/developer/console")
        assert r.status_code in (401, 403)

    def test_has_required_keys(self, client):
        data = client.get("/api/v1/developer/console").json()
        required = {
            "account_health", "keys_total", "keys_active",
            "calls_today", "calls_week", "calls_month",
            "error_rate", "rate_usage_pct",
            "team_members", "webhooks_active", "notification_rules",
            "open_incidents", "partner_status", "last_updated",
        }
        assert required <= set(data.keys())

    def test_account_health_valid(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["account_health"] in {"good", "warning", "degraded"}

    def test_keys_total_at_least_one(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["keys_total"] >= 1

    def test_keys_active_lte_total(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["keys_active"] <= data["keys_total"]

    def test_calls_today_positive(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["calls_today"] > 0

    def test_calls_week_gte_today(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["calls_week"] >= data["calls_today"]

    def test_calls_month_gte_week(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["calls_month"] >= data["calls_week"]

    def test_error_rate_non_negative(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["error_rate"] >= 0.0

    def test_rate_usage_pct_in_range(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert 0.0 <= data["rate_usage_pct"] <= 100.0

    def test_team_members_non_negative_int(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert isinstance(data["team_members"], int)
        assert data["team_members"] >= 0

    def test_webhooks_active_non_negative(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["webhooks_active"] >= 0

    def test_notification_rules_non_negative(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["notification_rules"] >= 0

    def test_open_incidents_non_negative(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["open_incidents"] >= 0

    def test_partner_status_valid(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["partner_status"] in {"none", "pending", "approved", "rejected"}

    def test_last_updated_present(self, client):
        data = client.get("/api/v1/developer/console").json()
        assert data["last_updated"]

    def test_team_members_reflects_invites(self, client):
        import api.routes.developer as dev_mod
        dev_mod._TEAM_MEMBERS["console_user"] = [{"id": "x1"}, {"id": "x2"}]
        data = client.get("/api/v1/developer/console").json()
        assert data["team_members"] == 2
        dev_mod._TEAM_MEMBERS.clear()

    def test_notification_rules_reflects_rules(self, client):
        import api.routes.developer as dev_mod
        dev_mod._NOTIFICATION_RULES["console_user"] = [{"id": "r1"}]
        data = client.get("/api/v1/developer/console").json()
        assert data["notification_rules"] == 1
        dev_mod._NOTIFICATION_RULES.clear()


class TestConsoleHealthHelper:
    def test_all_good(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _console_account_health
        assert _console_account_health(0.5, False, 30.0) == "good"

    def test_high_error_rate_degraded(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _console_account_health
        assert _console_account_health(6.0, False, 30.0) == "degraded"

    def test_moderate_error_rate_warning(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _console_account_health
        assert _console_account_health(3.0, False, 30.0) == "warning"
