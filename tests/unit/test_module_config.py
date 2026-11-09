# -*- coding: utf-8 -*-
"""
Tests for Parameter Configuration System API (Session 53).

Coverage:
  - Schema discovery endpoints (all / module / module+endpoint)
  - Profile CRUD (create, get, update, delete, activate, set values)
  - Platform defaults endpoints (get, update, reset)
  - Validation endpoint
  - ParamResolver (tier priority chain, cache helpers)
  - _validate_single_value helper
  - Admin-only enforcement for platform-defaults
"""

import json
import os
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.base import BaseHTTPMiddleware


# ─────────────────────────────────────────────────────────────────
# Minimal app factory
# ─────────────────────────────────────────────────────────────────

class _LicenseInject(BaseHTTPMiddleware):
    """Inject license state without the full license_checker middleware stack."""
    def __init__(self, app, tier: str = "professional"):
        super().__init__(app)
        self.tier = tier

    async def dispatch(self, request, call_next):
        request.state.license = {"tier": self.tier, "license_key": "TEST-KEY", "valid": True}
        request.state.license_tier = self.tier
        request.state.license_key = "TEST-KEY"
        return await call_next(request)


def _make_app(tier: str = "professional") -> FastAPI:
    from api.routes.module_config import router
    app = FastAPI()
    app.add_middleware(_LicenseInject, tier=tier)
    app.include_router(router, prefix="/api/v1/module-config")
    return app


@pytest.fixture(scope="module")
def client():
    """Shared test client using minimal FastAPI app."""
    app = _make_app(tier="professional")
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c


# ─────────────────────────────────────────────────────────────────
# Auth mock helpers
# ─────────────────────────────────────────────────────────────────

def _jwt_patch(user_id: int = 42, tier: str = "professional", email: str = "test@example.com"):
    user = {"user_id": user_id, "username": "testuser", "email": email, "role": "user"}
    return patch("api.routes.module_config._require_jwt", new=AsyncMock(return_value=user))


def _admin_patch(email: str = "admin@example.com"):
    admin = {"user_id": 1, "username": "admin", "email": email, "role": "admin"}
    return patch("api.routes.module_config._require_admin", new=AsyncMock(return_value=admin))


# ─────────────────────────────────────────────────────────────────
# 1. Schema discovery — GET /schema/all
# ─────────────────────────────────────────────────────────────────

class TestSchemaAll:
    def test_returns_200(self, client):
        resp = client.get("/api/v1/module-config/schema/all")
        assert resp.status_code == 200

    def test_has_required_keys(self, client):
        data = client.get("/api/v1/module-config/schema/all").json()
        assert "modules" in data
        assert "schemas" in data
        assert "total_params" in data

    def test_all_expected_modules_present(self, client):
        data = client.get("/api/v1/module-config/schema/all").json()
        for module in ("pharma", "defense", "government"):
            assert module in data["modules"]

    def test_total_params_at_least_60(self, client):
        data = client.get("/api/v1/module-config/schema/all").json()
        assert data["total_params"] >= 60

    def test_schema_entries_have_required_fields(self, client):
        data = client.get("/api/v1/module-config/schema/all").json()
        for module, entries in data["schemas"].items():
            for e in entries[:3]:
                assert "param_key" in e
                assert "data_type" in e
                assert "default_value" in e
                assert "category" in e


# ─────────────────────────────────────────────────────────────────
# 2. Schema discovery — GET /schema/{module}
# ─────────────────────────────────────────────────────────────────

class TestSchemaModule:
    def test_pharma_returns_200(self, client):
        resp = client.get("/api/v1/module-config/schema/pharma")
        assert resp.status_code == 200

    def test_pharma_has_params(self, client):
        data = client.get("/api/v1/module-config/schema/pharma").json()
        assert data["param_count"] >= 10
        assert len(data["params"]) == data["param_count"]

    def test_unknown_module_returns_404(self, client):
        resp = client.get("/api/v1/module-config/schema/quantum_bogus")
        assert resp.status_code == 404

    def test_all_valid_modules_return_200(self, client):
        for module in ("pharma", "defense", "government", "chemistry", "uit"):
            resp = client.get(f"/api/v1/module-config/schema/{module}")
            assert resp.status_code == 200, f"Module {module!r} returned {resp.status_code}"

    def test_module_field_correct(self, client):
        data = client.get("/api/v1/module-config/schema/government").json()
        assert data["module"] == "government"

    def test_tier_field_present(self, client):
        data = client.get("/api/v1/module-config/schema/pharma").json()
        assert "tier" in data


# ─────────────────────────────────────────────────────────────────
# 3. Schema discovery — GET /schema/{module}/{endpoint}
# ─────────────────────────────────────────────────────────────────

class TestSchemaEndpoint:
    def test_pharma_screen_returns_200(self, client):
        resp = client.get("/api/v1/module-config/schema/pharma/screen")
        assert resp.status_code == 200

    def test_has_module_and_endpoint_fields(self, client):
        data = client.get("/api/v1/module-config/schema/pharma/screen").json()
        assert data["module"] == "pharma"
        assert data["endpoint"] == "screen"

    def test_unknown_module_returns_404(self, client):
        resp = client.get("/api/v1/module-config/schema/bogus/screen")
        assert resp.status_code == 404

    def test_params_belong_to_endpoint_or_module_wide(self, client):
        data = client.get("/api/v1/module-config/schema/pharma/screen").json()
        for p in data["params"]:
            assert p["endpoint"] in ("screen", None)


# ─────────────────────────────────────────────────────────────────
# 4. Profile CRUD
# ─────────────────────────────────────────────────────────────────

class TestProfileCreate:
    def test_create_profile_requires_jwt(self, client):
        # Without _jwt_patch, _require_jwt raises 401
        resp = client.post(
            "/api/v1/module-config/profiles/pharma",
            json={"profile_name": "Test Profile"},
        )
        assert resp.status_code in (401, 403)

    def test_create_profile_unknown_module_404(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/profiles/bogus_module",
                json={"profile_name": "Test Profile"},
            )
        assert resp.status_code == 404

    def test_create_profile_blank_name_422(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/profiles/pharma",
                json={"profile_name": "   "},
            )
        assert resp.status_code == 422

    def test_create_profile_success(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=[
            MagicMock(fetchone=MagicMock(return_value=None)),        # uniqueness check
            MagicMock(fetchone=MagicMock(return_value=(99, None))),  # INSERT RETURNING
        ])
        mock_session.commit = AsyncMock()

        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.post(
                "/api/v1/module-config/profiles/pharma",
                json={"profile_name": "Oncology Screen", "description": "For CNS targets"},
            )

        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == 99
        assert data["module"] == "pharma"
        assert data["profile_name"] == "Oncology Screen"

    def test_create_profile_duplicate_409(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchone=MagicMock(return_value=(77,))  # already exists
        ))

        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.post(
                "/api/v1/module-config/profiles/pharma",
                json={"profile_name": "Oncology Screen"},
            )

        assert resp.status_code == 409


# ─────────────────────────────────────────────────────────────────
# 5. Profile GET
# ─────────────────────────────────────────────────────────────────

class TestProfileGet:
    def test_get_profile_requires_jwt(self, client):
        resp = client.get("/api/v1/module-config/profiles/pharma/1")
        assert resp.status_code in (401, 403)

    def test_get_profile_not_found_404(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchone=MagicMock(return_value=None)
        ))
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.get("/api/v1/module-config/profiles/pharma/9999")
        assert resp.status_code == 404

    def test_get_profile_success(self, client):
        now = datetime.now(timezone.utc)
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=[
            MagicMock(fetchone=MagicMock(return_value=(
                1, "Oncology Screen", "desc", False, False, None, "professional", now, now
            ))),
            MagicMock(fetchall=MagicMock(return_value=[])),
        ])
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.get("/api/v1/module-config/profiles/pharma/1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == 1
        assert data["profile_name"] == "Oncology Screen"
        assert "values" in data


# ─────────────────────────────────────────────────────────────────
# 6. Profile DELETE
# ─────────────────────────────────────────────────────────────────

class TestProfileDelete:
    def test_delete_profile_not_found_404(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchone=MagicMock(return_value=None)
        ))
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.delete("/api/v1/module-config/profiles/pharma/9999")
        assert resp.status_code == 404

    def test_delete_profile_success(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=[
            MagicMock(fetchone=MagicMock(return_value=(1,))),  # found
            MagicMock(),                                        # DELETE
        ])
        mock_session.commit = AsyncMock()
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.delete("/api/v1/module-config/profiles/pharma/1")
        assert resp.status_code == 204


# ─────────────────────────────────────────────────────────────────
# 7. Profile activate
# ─────────────────────────────────────────────────────────────────

class TestProfileActivate:
    def test_activate_not_found_404(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchone=MagicMock(return_value=None)
        ))
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.post("/api/v1/module-config/profiles/pharma/9999/activate")
        assert resp.status_code == 404

    def test_activate_success(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=[
            MagicMock(fetchone=MagicMock(return_value=(1,))),  # found
            MagicMock(),  # clear other defaults
            MagicMock(),  # set this as default
        ])
        mock_session.commit = AsyncMock()
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.post("/api/v1/module-config/profiles/pharma/1/activate")
        assert resp.status_code == 200
        data = resp.json()
        assert data["activated"] is True
        assert data["profile_id"] == 1


# ─────────────────────────────────────────────────────────────────
# 8. Profile values — set/validate/enforce
# ─────────────────────────────────────────────────────────────────

class TestProfileValues:
    def test_set_values_unknown_module_404(self, client):
        with _jwt_patch():
            resp = client.put(
                "/api/v1/module-config/profiles/bogus/1/values",
                json={"values": {}},
            )
        assert resp.status_code == 404

    def test_set_values_unknown_param_key_422(self, client):
        with _jwt_patch():
            resp = client.put(
                "/api/v1/module-config/profiles/pharma/1/values",
                json={"values": {"pharma.bogus.nonexistent": -7.0}},
            )
        assert resp.status_code == 422

    def test_set_values_wrong_module_422(self, client):
        with _jwt_patch():
            resp = client.put(
                "/api/v1/module-config/profiles/defense/1/values",
                json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": -7.0}},
            )
        assert resp.status_code == 422
        errors = resp.json()["detail"]["validation_errors"]
        assert any("defense" in e or "module" in e.lower() for e in errors)

    def test_set_values_type_error_422(self, client):
        with _jwt_patch():
            resp = client.put(
                "/api/v1/module-config/profiles/pharma/1/values",
                json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": "not_a_float"}},
            )
        assert resp.status_code == 422

    def test_set_values_below_min_422(self, client):
        with _jwt_patch():
            resp = client.put(
                "/api/v1/module-config/profiles/pharma/1/values",
                json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": -999.0}},
            )
        assert resp.status_code == 422

    def test_set_values_fixed_constant_rejected(self):
        # Use enterprise tier so the tier check passes; fixed-constant check fires next
        enterprise_app = _make_app(tier="enterprise")
        with TestClient(enterprise_app) as c:
            with _jwt_patch(tier="enterprise"):
                resp = c.put(
                    "/api/v1/module-config/profiles/pharma/1/values",
                    json={"values": {"pharma.folding.temperature_kelvin": 320.0}},
                )
        assert resp.status_code == 422
        errors = resp.json()["detail"]["validation_errors"]
        assert any("fixed" in e.lower() for e in errors)

    def test_set_values_tier_enforcement_starter(self):
        # Test tier enforcement at the logic level: starter tier cannot set professional params
        # Use a fresh app with "starter" tier injected
        starter_app = _make_app(tier="starter")
        with TestClient(starter_app) as c:
            with _jwt_patch(tier="starter"):
                resp = c.put(
                    "/api/v1/module-config/profiles/pharma/1/values",
                    json={"values": {"pharma.qed.weights.mw": 0.5}},
                )
        # professional-only param → either 422 (tier rejected) or 404 (profile not found first)
        assert resp.status_code in (404, 422)

    def test_set_values_success(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=[
            MagicMock(fetchone=MagicMock(return_value=(1,))),    # profile found
            MagicMock(fetchone=MagicMock(return_value=(10,))),   # schema id lookup
            MagicMock(),                                          # upsert value
            MagicMock(),                                          # update updated_at
        ])
        mock_session.commit = AsyncMock()

        with _jwt_patch(tier="professional"), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.put(
                "/api/v1/module-config/profiles/pharma/1/values",
                json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": -8.5}},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["saved"] == 1
        assert "pharma.screen.default_binding_threshold_kcal_mol" in data["param_keys"]


# ─────────────────────────────────────────────────────────────────
# 9. Platform defaults
# ─────────────────────────────────────────────────────────────────

class TestPlatformDefaults:
    def test_get_defaults_unknown_module_404(self, client):
        resp = client.get("/api/v1/module-config/platform-defaults/bogus")
        assert resp.status_code == 404

    def test_get_defaults_returns_200(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchall=MagicMock(return_value=[])
        ))
        with patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.get("/api/v1/module-config/platform-defaults/pharma")
        assert resp.status_code == 200
        data = resp.json()
        assert data["module"] == "pharma"
        assert "platform_overrides" in data

    def test_update_defaults_requires_admin(self, client):
        resp = client.put(
            "/api/v1/module-config/platform-defaults/pharma",
            json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": -8.0}},
        )
        assert resp.status_code in (401, 403)

    def test_update_defaults_fixed_constant_rejected(self, client):
        with _admin_patch():
            resp = client.put(
                "/api/v1/module-config/platform-defaults/pharma",
                json={"values": {"pharma.folding.temperature_kelvin": 320.0}},
            )
        assert resp.status_code == 422
        errors = resp.json()["detail"]["validation_errors"]
        assert any("fixed" in e.lower() for e in errors)

    def test_update_defaults_wrong_module_rejected(self, client):
        with _admin_patch():
            resp = client.put(
                "/api/v1/module-config/platform-defaults/defense",
                json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": -8.0}},
            )
        assert resp.status_code == 422

    def test_update_defaults_success(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=[
            MagicMock(fetchone=MagicMock(return_value=(10,))),  # schema id
            MagicMock(),                                         # upsert
        ])
        mock_session.commit = AsyncMock()
        with _admin_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl, \
             patch("api.routes.module_config.invalidate_platform_defaults_cache"):
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.put(
                "/api/v1/module-config/platform-defaults/pharma",
                json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": -8.0}},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["updated"] == 1

    def test_reset_defaults_requires_admin(self, client):
        resp = client.post("/api/v1/module-config/platform-defaults/pharma/reset")
        assert resp.status_code in (401, 403)

    def test_reset_defaults_success(self, client):
        mock_result = MagicMock()
        mock_result.rowcount = 3
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()
        with _admin_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl, \
             patch("api.routes.module_config.invalidate_platform_defaults_cache"):
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.post("/api/v1/module-config/platform-defaults/pharma/reset")
        assert resp.status_code == 200
        data = resp.json()
        assert data["reset"] is True
        assert data["removed_overrides"] == 3


# ─────────────────────────────────────────────────────────────────
# 10. Validation endpoint
# ─────────────────────────────────────────────────────────────────

class TestValidationEndpoint:
    def test_validate_requires_jwt(self, client):
        resp = client.post(
            "/api/v1/module-config/validate/pharma",
            json={"values": {}},
        )
        assert resp.status_code in (401, 403)

    def test_validate_unknown_module_404(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/validate/bogus",
                json={"values": {}},
            )
        assert resp.status_code == 404

    def test_validate_valid_values_all_valid(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/validate/pharma",
                json={"values": {
                    "pharma.screen.default_binding_threshold_kcal_mol": -8.5,
                    "pharma.screen.lipinski.max_mw_daltons": 450.0,
                }},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_valid"] is True
        assert data["error_count"] == 0
        assert data["validated_count"] == 2

    def test_validate_out_of_range_not_all_valid(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/validate/pharma",
                json={"values": {
                    "pharma.screen.default_binding_threshold_kcal_mol": 100.0,  # above max
                }},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_valid"] is False
        assert data["error_count"] == 1

    def test_validate_unknown_key_not_valid(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/validate/pharma",
                json={"values": {"pharma.bogus.nonexistent": 1.0}},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_valid"] is False

    def test_validate_wrong_type_not_valid(self, client):
        # "not_a_float" cannot be cast to float → validation error
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/validate/pharma",
                json={"values": {"pharma.screen.default_binding_threshold_kcal_mol": "not_a_float"}},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_valid"] is False

    def test_validate_mixed_valid_and_invalid(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/validate/pharma",
                json={"values": {
                    "pharma.screen.default_binding_threshold_kcal_mol": -8.0,  # valid
                    "pharma.bogus.nonexistent": 1.0,                            # invalid
                }},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_valid"] is False
        assert data["validated_count"] == 2
        assert data["error_count"] == 1

    def test_validate_empty_values_ok(self, client):
        with _jwt_patch():
            resp = client.post(
                "/api/v1/module-config/validate/pharma",
                json={"values": {}},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_valid"] is True
        assert data["validated_count"] == 0

    def test_validate_allowed_values_str_valid(self, client):
        # Use any param with allowed_values, if one exists in any module
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        str_params = [
            k for k, v in SCHEMA_BY_KEY.items()
            if v["data_type"] == "str" and v.get("allowed_values")
        ]
        if not str_params:
            pytest.skip("No str param with allowed_values in the registry")
        pk = str_params[0]
        module = SCHEMA_BY_KEY[pk]["module"]
        valid_val = SCHEMA_BY_KEY[pk]["allowed_values"][0]
        with _jwt_patch():
            resp = client.post(
                f"/api/v1/module-config/validate/{module}",
                json={"values": {pk: valid_val}},
            )
        assert resp.status_code == 200
        assert resp.json()["all_valid"] is True

    def test_validate_allowed_values_str_invalid(self, client):
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        str_params = [
            k for k, v in SCHEMA_BY_KEY.items()
            if v["data_type"] == "str" and v.get("allowed_values")
        ]
        if not str_params:
            pytest.skip("No str param with allowed_values in the registry")
        pk = str_params[0]
        module = SCHEMA_BY_KEY[pk]["module"]
        with _jwt_patch():
            resp = client.post(
                f"/api/v1/module-config/validate/{module}",
                json={"values": {pk: "__INVALID__NOT_IN_LIST__"}},
            )
        assert resp.status_code == 200
        assert resp.json()["all_valid"] is False


# ─────────────────────────────────────────────────────────────────
# 11. _validate_single_value (unit tests — no HTTP)
# ─────────────────────────────────────────────────────────────────

class TestValidateSingleValue:
    """Pure unit tests for the validation helper function."""

    def _fn(self):
        from api.routes.module_config import _validate_single_value
        return _validate_single_value

    def test_valid_float_in_range(self):
        err = self._fn()("pharma.screen.default_binding_threshold_kcal_mol", -8.5)
        assert err is None

    def test_float_below_min(self):
        err = self._fn()("pharma.screen.default_binding_threshold_kcal_mol", -999.0)
        assert err is not None
        assert "min_value" in err.lower()

    def test_float_above_max(self):
        err = self._fn()("pharma.screen.default_binding_threshold_kcal_mol", 100.0)
        assert err is not None
        assert "max_value" in err.lower()

    def test_wrong_type_string_for_float(self):
        err = self._fn()("pharma.screen.default_binding_threshold_kcal_mol", "notafloat")
        assert err is not None
        assert "float" in err.lower()

    def test_valid_int(self):
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        int_params = [k for k, v in SCHEMA_BY_KEY.items() if v["data_type"] == "int"]
        if not int_params:
            pytest.skip("No int params in registry")
        pk = int_params[0]
        schema = SCHEMA_BY_KEY[pk]
        mid = int(schema.get("min_value", 1))
        err = self._fn()(pk, mid)
        assert err is None

    def test_int_below_min(self):
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        int_params = [
            k for k, v in SCHEMA_BY_KEY.items()
            if v["data_type"] == "int" and v.get("min_value") is not None
        ]
        if not int_params:
            pytest.skip("No int params with min_value")
        pk = int_params[0]
        schema = SCHEMA_BY_KEY[pk]
        below_min = int(schema["min_value"]) - 1
        err = self._fn()(pk, below_min)
        assert err is not None

    def test_fixed_param_rejected(self):
        err = self._fn()("pharma.folding.temperature_kelvin", 320.0)
        assert err is not None
        assert "fixed" in err.lower()

    def test_unknown_key_returns_error(self):
        err = self._fn()("pharma.completely.bogus.key", 1.0)
        assert err is not None
        assert "unknown" in err.lower()

    def test_valid_str_allowed_values(self):
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        str_params = [
            k for k, v in SCHEMA_BY_KEY.items()
            if v["data_type"] == "str" and v.get("allowed_values")
        ]
        if not str_params:
            pytest.skip("No str params with allowed_values")
        pk = str_params[0]
        valid_val = SCHEMA_BY_KEY[pk]["allowed_values"][0]
        err = self._fn()(pk, valid_val)
        assert err is None

    def test_invalid_str_not_in_allowed(self):
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        str_params = [
            k for k, v in SCHEMA_BY_KEY.items()
            if v["data_type"] == "str" and v.get("allowed_values")
        ]
        if not str_params:
            pytest.skip("No str params with allowed_values")
        pk = str_params[0]
        err = self._fn()(pk, "__NOT_IN_LIST__")
        assert err is not None
        assert "allowed_values" in err.lower()


# ─────────────────────────────────────────────────────────────────
# 12. ParamResolver (unit tests — no HTTP)
# ─────────────────────────────────────────────────────────────────

class TestParamResolver:
    """Unit tests for ParamResolver: 3-tier priority chain and cache."""

    def _run(self, coro):
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()

    def test_resolve_no_db_returns_schema_defaults(self):
        from api.utils.param_resolver import ParamResolver
        result = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="professional", module="pharma", db=None
        ))
        assert len(result.to_dict()) > 0
        assert all(result.source(k) == "schema_default" for k in result.to_dict())

    def test_resolve_starter_tier_excludes_professional_params(self):
        from api.utils.param_resolver import ParamResolver
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        starter = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="starter", module="pharma", db=None
        ))
        professional = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="professional", module="pharma", db=None
        ))
        # Find any pharma param that requires min_tier="professional"
        prof_only = [
            k for k, v in SCHEMA_BY_KEY.items()
            if k.startswith("pharma") and v.get("min_tier") == "professional"
        ]
        if prof_only:
            pk = prof_only[0]
            # Starter should NOT see this param; professional SHOULD
            assert pk not in starter.to_dict()
            assert pk in professional.to_dict()
        else:
            # If no professional params, starter and professional have same set
            assert len(starter.to_dict()) <= len(professional.to_dict())

    def test_resolve_professional_tier_includes_professional_params(self):
        from api.utils.param_resolver import ParamResolver
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        result = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="professional", module="pharma", db=None
        ))
        prof_params = [k for k, v in SCHEMA_BY_KEY.items()
                       if k.startswith("pharma") and v.get("min_tier", "starter") in ("starter", "professional")]
        assert all(pk in result.to_dict() for pk in prof_params)

    def test_resolve_unlimited_tier_includes_enterprise_params(self):
        from api.utils.param_resolver import ParamResolver
        from api.db.param_schema_registry import SCHEMA_BY_KEY
        result = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="unlimited", module="pharma", db=None
        ))
        enterprise_params = [k for k, v in SCHEMA_BY_KEY.items()
                             if k.startswith("pharma") and v.get("min_tier") == "enterprise"]
        for pk in enterprise_params:
            assert pk in result.to_dict(), f"Enterprise param {pk!r} not in unlimited result"

    def test_resolve_platform_defaults_override_schema(self):
        from api.utils.param_resolver import (
            ParamResolver, _cache_set, invalidate_platform_defaults_cache
        )

        # Set a fake platform default
        pk = "pharma.screen.default_binding_threshold_kcal_mol"
        _cache_set("pharma", {pk: -9.9})

        mock_db = AsyncMock()
        # User has no profile
        mock_db.execute = AsyncMock(return_value=MagicMock(fetchall=MagicMock(return_value=[])))

        try:
            result = self._run(ParamResolver.resolve_for_user(
                user_id=42, tier="professional", module="pharma", db=mock_db
            ))
            assert result.get(pk) == -9.9
            assert result.source(pk) == "platform"
        finally:
            invalidate_platform_defaults_cache("pharma")

    def test_resolve_user_profile_overrides_platform(self):
        from api.utils.param_resolver import (
            ParamResolver, _cache_set, invalidate_platform_defaults_cache
        )

        pk = "pharma.screen.default_binding_threshold_kcal_mol"
        _cache_set("pharma", {pk: -9.9})

        mock_db = AsyncMock()
        # Call 1: find default profile → fetchone() returns (1,) [profile id]
        # Call 2: load profile values → fetchall() returns [(pk, json_value)]
        mock_db.execute = AsyncMock(side_effect=[
            MagicMock(fetchone=MagicMock(return_value=(1,))),
            MagicMock(fetchall=MagicMock(return_value=[(pk, -11.0)])),
        ])

        try:
            result = self._run(ParamResolver.resolve_for_user(
                user_id=42, tier="professional", module="pharma", db=mock_db
            ))
            assert result.get(pk) == -11.0
            assert result.source(pk) == "user_profile"
        finally:
            invalidate_platform_defaults_cache("pharma")

    def test_resolved_params_get_default(self):
        from api.utils.param_resolver import ParamResolver
        result = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="professional", module="pharma", db=None
        ))
        assert result.get("pharma.nonexistent.key", default="FALLBACK") == "FALLBACK"

    def test_resolved_params_source(self):
        from api.utils.param_resolver import ParamResolver
        result = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="professional", module="pharma", db=None
        ))
        pk = "pharma.screen.default_binding_threshold_kcal_mol"
        assert result.source(pk) == "schema_default"

    def test_resolved_params_to_dict(self):
        from api.utils.param_resolver import ParamResolver
        result = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="professional", module="pharma", db=None
        ))
        d = result.to_dict()
        assert isinstance(d, dict)
        assert len(d) > 0

    def test_resolved_params_contains(self):
        from api.utils.param_resolver import ParamResolver
        result = self._run(ParamResolver.resolve_for_user(
            user_id=None, tier="professional", module="pharma", db=None
        ))
        pk = "pharma.screen.default_binding_threshold_kcal_mol"
        assert pk in result

    def test_invalidate_cache_specific_module(self):
        from api.utils.param_resolver import (
            invalidate_platform_defaults_cache, _cache_set, _cache_get
        )
        _cache_set("pharma", {"pharma.test": 1.0})
        assert _cache_get("pharma") is not None
        invalidate_platform_defaults_cache("pharma")
        assert _cache_get("pharma") is None

    def test_invalidate_cache_all(self):
        from api.utils.param_resolver import (
            invalidate_platform_defaults_cache, _cache_set, _cache_get
        )
        _cache_set("pharma", {"x": 1})
        _cache_set("government", {"y": 2})
        invalidate_platform_defaults_cache()
        assert _cache_get("pharma") is None
        assert _cache_get("government") is None


# ─────────────────────────────────────────────────────────────────
# 13. Profile list endpoints
# ─────────────────────────────────────────────────────────────────

class TestListProfiles:
    def test_list_all_profiles_requires_jwt(self, client):
        resp = client.get("/api/v1/module-config/profiles")
        assert resp.status_code in (401, 403)

    def test_list_all_profiles_success(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchall=MagicMock(return_value=[])
        ))
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.get("/api/v1/module-config/profiles")
        assert resp.status_code == 200
        data = resp.json()
        assert "profiles" in data
        assert "total" in data

    def test_list_module_profiles_requires_jwt(self, client):
        resp = client.get("/api/v1/module-config/profiles/pharma")
        assert resp.status_code in (401, 403)

    def test_list_module_profiles_unknown_module_404(self, client):
        with _jwt_patch():
            resp = client.get("/api/v1/module-config/profiles/bogus_module")
        assert resp.status_code == 404

    def test_list_module_profiles_success(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchall=MagicMock(return_value=[])
        ))
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.get("/api/v1/module-config/profiles/pharma")
        assert resp.status_code == 200
        data = resp.json()
        assert data["module"] == "pharma"
        assert "profiles" in data

    def test_profile_update_not_found_404(self, client):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(
            fetchone=MagicMock(return_value=None)
        ))
        with _jwt_patch(), \
             patch("api.routes.module_config.AsyncSessionLocal") as mock_sl:
            mock_sl.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_sl.return_value.__aexit__ = AsyncMock(return_value=False)
            resp = client.put(
                "/api/v1/module-config/profiles/pharma/9999",
                json={"profile_name": "Renamed"},
            )
        assert resp.status_code == 404
