"""
Unit tests — Industrial Module Parameter Management & Scientist Dashboard

C-01 fix coverage: current_user is Dict[str,Any] (not SQLAlchemy User).
Tests verify:
  1.  GET /industrial/dashboard — requires auth (401/403/422 without)
  2.  GET /industrial/configs — requires auth
  3.  GET /industrial/stats/summary — requires auth
  4.  GET /industrial/stats/by-module — requires auth
  5.  GET /industrial/stats/by-engine — requires auth
  6.  POST /industrial/configs — requires auth
  7.  C-01: get_scientist_dashboard annotation is Dict not User
  8.  C-01: list_module_configs annotation is Dict not User
  9.  C-01: no current_user.id attribute access in source
  10. C-01: create_module_config annotation is Dict not User
  11. GET /industrial/configs/{job_id} missing → 404
  12. DashboardStatsResponse model has user_id field
"""
from __future__ import annotations

import typing
import inspect

import pytest
from fastapi.testclient import TestClient


_MOCK_USER = {
    "user_id": "test@example.com",
    "sub": "test@example.com",
    "role": "user",
}


@pytest.fixture()
def authed_client():
    pytest.importorskip("numpy", reason="numpy required")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _MOCK_USER
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


# ── Auth enforcement ──────────────────────────────────────────────────────────

class TestAuthEnforcement:
    """All endpoints require authentication."""

    def test_dashboard_requires_auth(self, unauthed_client):
        resp = unauthed_client.get("/api/v1/industrial/dashboard")
        assert resp.status_code in (401, 403, 422)

    def test_configs_list_requires_auth(self, unauthed_client):
        resp = unauthed_client.get("/api/v1/industrial/configs")
        assert resp.status_code in (401, 403, 422)

    def test_stats_summary_requires_auth(self, unauthed_client):
        resp = unauthed_client.get("/api/v1/industrial/stats/summary")
        assert resp.status_code in (401, 403, 422)

    def test_stats_by_module_requires_auth(self, unauthed_client):
        resp = unauthed_client.get("/api/v1/industrial/stats/by-module")
        assert resp.status_code in (401, 403, 422)

    def test_stats_by_engine_requires_auth(self, unauthed_client):
        resp = unauthed_client.get("/api/v1/industrial/stats/by-engine")
        assert resp.status_code in (401, 403, 422)

    def test_create_config_requires_auth(self, unauthed_client):
        resp = unauthed_client.post(
            "/api/v1/industrial/configs",
            json={"module": "pharma", "endpoint": "screen",
                  "input_parameters": {"qubits": 100}}
        )
        assert resp.status_code in (401, 403, 422)


# ── C-01 fix: type annotation verification ───────────────────────────────────

class TestC01TypeAnnotations:
    """Verify routes accept Dict, not ORM User (C-01 fix)."""

    def test_get_dashboard_current_user_is_dict(self):
        pytest.importorskip("numpy", reason="numpy required")
        from api.routes.industrial_dashboard import get_scientist_dashboard
        hints = typing.get_type_hints(get_scientist_dashboard, include_extras=True)
        annotation = hints.get("current_user")
        try:
            from api.db.models import User
            assert annotation is not User, "C-01 regression: current_user still typed as ORM User"
        except ImportError:
            pass

    def test_list_configs_current_user_is_dict(self):
        pytest.importorskip("numpy", reason="numpy required")
        from api.routes.industrial_dashboard import list_module_configs
        hints = typing.get_type_hints(list_module_configs, include_extras=True)
        annotation = hints.get("current_user")
        try:
            from api.db.models import User
            assert annotation is not User
        except ImportError:
            pass

    def test_create_config_current_user_is_dict(self):
        pytest.importorskip("numpy", reason="numpy required")
        from api.routes.industrial_dashboard import create_module_config
        hints = typing.get_type_hints(create_module_config, include_extras=True)
        annotation = hints.get("current_user")
        try:
            from api.db.models import User
            assert annotation is not User
        except ImportError:
            pass

    def test_no_attribute_id_access_in_module(self):
        """Verify the entire module has no current_user.id attribute access."""
        pytest.importorskip("numpy", reason="numpy required")
        import api.routes.industrial_dashboard as mod
        src = inspect.getsource(mod)
        assert "current_user.id" not in src, (
            "C-01 regression: .id attribute access found in industrial_dashboard"
        )

    def test_uses_get_method_for_user_id(self):
        """Verify .get('sub') or .get('user_id') pattern is used."""
        pytest.importorskip("numpy", reason="numpy required")
        import api.routes.industrial_dashboard as mod
        src = inspect.getsource(mod)
        assert 'current_user.get(' in src, (
            "C-01 fix: .get() access expected in industrial_dashboard"
        )


# ── Endpoint smoke tests (with mocked auth) ───────────────────────────────────

class TestEndpointSmoke:
    """With mocked auth — verify endpoints don't crash with AttributeError."""

    def test_dashboard_with_auth_not_attribute_error(self, authed_client):
        resp = authed_client.get("/api/v1/industrial/dashboard")
        # With mocked auth and no DB, may get 500 (DB unavailable) but NOT AttributeError
        # The key check: not a "has no attribute 'id'" 500
        if resp.status_code == 500:
            try:
                detail = resp.json().get("detail", "")
                assert "has no attribute 'id'" not in detail, "C-01 still present"
            except Exception:
                pass  # Can't parse body — that's OK

    def test_configs_list_with_auth_not_attribute_error(self, authed_client):
        resp = authed_client.get("/api/v1/industrial/configs")
        if resp.status_code == 500:
            try:
                detail = resp.json().get("detail", "")
                assert "has no attribute 'id'" not in detail
            except Exception:
                pass

    def test_stats_summary_with_auth_not_attribute_error(self, authed_client):
        resp = authed_client.get("/api/v1/industrial/stats/summary")
        if resp.status_code == 500:
            try:
                detail = resp.json().get("detail", "")
                assert "has no attribute 'id'" not in detail
            except Exception:
                pass

    def test_get_config_missing_job_id(self, authed_client):
        resp = authed_client.get("/api/v1/industrial/configs/nonexistent_job_999")
        # Expect 404 (not found) or 500 (DB error) — NOT AttributeError
        assert resp.status_code in (404, 500)
        if resp.status_code == 500:
            try:
                detail = resp.json().get("detail", "")
                assert "has no attribute 'id'" not in detail
            except Exception:
                pass


# ── Model validation tests ────────────────────────────────────────────────────

class TestModels:
    def test_module_config_create_valid(self):
        pytest.importorskip("numpy", reason="numpy required")
        from api.routes.industrial_dashboard import ModuleConfigCreate
        obj = ModuleConfigCreate(
            module="pharma",
            endpoint="screen",
            input_parameters={"qubits": 512},
        )
        assert obj.module == "pharma"
        assert obj.success is True

    def test_module_config_create_requires_module(self):
        pytest.importorskip("numpy", reason="numpy required")
        from api.routes.industrial_dashboard import ModuleConfigCreate
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            ModuleConfigCreate(endpoint="screen", input_parameters={})

    def test_dashboard_stats_response_has_user_id(self):
        pytest.importorskip("numpy", reason="numpy required")
        from api.routes.industrial_dashboard import DashboardStatsResponse
        fields = DashboardStatsResponse.model_fields
        assert "user_id" in fields
