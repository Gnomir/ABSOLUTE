"""
Unit tests — Open AQOE Developer Platform: Developer Settings Endpoint

Tests:
  1.  GET /developer/settings — returns 200
  2.  GET /developer/settings — requires auth
  3.  GET /developer/settings — has all required keys
  4.  GET /developer/settings — default_engine is "auto"
  5.  GET /developer/settings — webhook_retry_count default 3
  6.  GET /developer/settings — key_expiry_alert_days default 7
  7.  GET /developer/settings — rate_limit_alert_pct default 80
  8.  PUT /developer/settings — returns 200
  9.  PUT /developer/settings — requires auth
  10. PUT /developer/settings — updated default_engine persists on GET
  11. PUT /developer/settings — updated notification_email persists
  12. PUT /developer/settings — updated timezone persists
  13. PUT /developer/settings — invalid default_engine → 422
  14. PUT /developer/settings — webhook_retry_count < 1 → 422
  15. PUT /developer/settings — webhook_retry_count > 5 → 422
  16. PUT /developer/settings — key_expiry_alert_days < 1 → 422
  17. PUT /developer/settings — key_expiry_alert_days > 90 → 422
  18. PUT /developer/settings — rate_limit_alert_pct < 50 → 422
  19. PUT /developer/settings — rate_limit_alert_pct > 95 → 422
  20. PUT /developer/settings — invalid email format → 422
  21. PUT /developer/settings — empty notification_email is valid (use account email)
  22. User isolation — settings from user A not visible to user B
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

_USER_A = {"user_id": "settings_user_a", "sub": "settings_user_a", "role": "user"}
_USER_B = {"user_id": "settings_user_b", "sub": "settings_user_b", "role": "user"}

_VALID_SETTINGS = {
    "notification_email":    "alerts@company.com",
    "default_engine":        "rust_native",
    "timezone":              "Europe/Kyiv",
    "webhook_retry_count":   3,
    "key_expiry_alert_days": 14,
    "rate_limit_alert_pct":  75,
}


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    import api.routes.developer as dev_mod

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _USER_A
    dev_mod._DEVELOPER_SETTINGS.clear()

    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c

    dev_mod._DEVELOPER_SETTINGS.clear()


@pytest.fixture()
def client_b():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _USER_B
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


class TestGetSettings:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/settings").status_code == 200

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.get("/api/v1/developer/settings")
        assert r.status_code in (401, 403)

    def test_has_required_keys(self, client):
        data = client.get("/api/v1/developer/settings").json()
        required = {
            "notification_email", "default_engine", "timezone",
            "webhook_retry_count", "key_expiry_alert_days", "rate_limit_alert_pct",
        }
        assert required <= set(data.keys())

    def test_default_engine_is_auto(self, client):
        data = client.get("/api/v1/developer/settings").json()
        assert data["default_engine"] == "auto"

    def test_webhook_retry_count_default_3(self, client):
        data = client.get("/api/v1/developer/settings").json()
        assert data["webhook_retry_count"] == 3

    def test_key_expiry_alert_days_default_7(self, client):
        data = client.get("/api/v1/developer/settings").json()
        assert data["key_expiry_alert_days"] == 7

    def test_rate_limit_alert_pct_default_80(self, client):
        data = client.get("/api/v1/developer/settings").json()
        assert data["rate_limit_alert_pct"] == 80


class TestPutSettings:
    def test_returns_200(self, client):
        r = client.put("/api/v1/developer/settings", json=_VALID_SETTINGS)
        assert r.status_code == 200

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.put("/api/v1/developer/settings", json=_VALID_SETTINGS)
        assert r.status_code in (401, 403)

    def test_engine_persists(self, client):
        client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "default_engine": "wasm_log_scalar"})
        data = client.get("/api/v1/developer/settings").json()
        assert data["default_engine"] == "wasm_log_scalar"

    def test_email_persists(self, client):
        client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "notification_email": "test@example.io"})
        data = client.get("/api/v1/developer/settings").json()
        assert data["notification_email"] == "test@example.io"

    def test_timezone_persists(self, client):
        client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "timezone": "Asia/Tokyo"})
        data = client.get("/api/v1/developer/settings").json()
        assert data["timezone"] == "Asia/Tokyo"

    def test_invalid_engine_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "default_engine": "quantum_turbo"})
        assert r.status_code == 422

    def test_retry_count_below_min_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "webhook_retry_count": 0})
        assert r.status_code == 422

    def test_retry_count_above_max_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "webhook_retry_count": 6})
        assert r.status_code == 422

    def test_expiry_days_below_min_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "key_expiry_alert_days": 0})
        assert r.status_code == 422

    def test_expiry_days_above_max_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "key_expiry_alert_days": 91})
        assert r.status_code == 422

    def test_rate_pct_below_min_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "rate_limit_alert_pct": 49})
        assert r.status_code == 422

    def test_rate_pct_above_max_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "rate_limit_alert_pct": 96})
        assert r.status_code == 422

    def test_invalid_email_422(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "notification_email": "not-an-email"})
        assert r.status_code == 422

    def test_empty_email_allowed(self, client):
        r = client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "notification_email": ""})
        assert r.status_code == 200


class TestUserIsolation:
    def test_settings_isolated_between_users(self, client, client_b):
        import api.routes.developer as dev_mod
        dev_mod._DEVELOPER_SETTINGS.clear()

        client.put("/api/v1/developer/settings", json={**_VALID_SETTINGS, "default_engine": "rust_native"})
        data_b = client_b.get("/api/v1/developer/settings").json()
        # User B sees defaults, not user A's custom settings
        assert data_b["default_engine"] == "auto"
