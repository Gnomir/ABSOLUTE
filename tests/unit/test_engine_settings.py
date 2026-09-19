"""
Tests for engine override mechanism and /engine-settings API.

Covers:
  - contextvars: set/reset, per-request isolation
  - _amplitude() override behavior: rust_native (Crossover bypass + Fallback Intelligence),
    wasm, python, auto
  - Fallback Intelligence: rust_native + N>1023 → WASM (not cap)
  - X-AQOE-Engine-Mode request header (Etap 2 per-request override)
  - preset → mode resolution + header aliases
  - EnginePreference DB model
  - engine_preference_middleware: header > Redis/PG > tier-default > Poincaré
  - Tier-based defaults: enterprise/unlimited → rust_native automatically (Etap 4)
  - /engine-settings GET/PUT/available/reset endpoints
  - Redis key format and TTL
"""

import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch, call
import pytest

# ─────────────────────────────────────────────────────────────────────────────
# Section 1: ContextVar
# ─────────────────────────────────────────────────────────────────────────────

class TestEngineOverrideContextVar:

    def test_default_is_none(self):
        from api.routes._engine_shared import _engine_override_cv
        assert _engine_override_cv.get() is None

    def test_set_rust_native(self):
        from api.routes._engine_shared import _engine_override_cv
        token = _engine_override_cv.set("rust_native")
        try:
            assert _engine_override_cv.get() == "rust_native"
        finally:
            _engine_override_cv.reset(token)

    def test_set_wasm(self):
        from api.routes._engine_shared import _engine_override_cv
        token = _engine_override_cv.set("wasm")
        try:
            assert _engine_override_cv.get() == "wasm"
        finally:
            _engine_override_cv.reset(token)

    def test_set_python(self):
        from api.routes._engine_shared import _engine_override_cv
        token = _engine_override_cv.set("python")
        try:
            assert _engine_override_cv.get() == "python"
        finally:
            _engine_override_cv.reset(token)

    def test_reset_token_restores_none(self):
        from api.routes._engine_shared import _engine_override_cv
        assert _engine_override_cv.get() is None
        token = _engine_override_cv.set("wasm")
        _engine_override_cv.reset(token)
        assert _engine_override_cv.get() is None

    def test_nested_set_restores_outer(self):
        from api.routes._engine_shared import _engine_override_cv
        token1 = _engine_override_cv.set("rust_native")
        try:
            token2 = _engine_override_cv.set("wasm")
            try:
                assert _engine_override_cv.get() == "wasm"
            finally:
                _engine_override_cv.reset(token2)
            assert _engine_override_cv.get() == "rust_native"
        finally:
            _engine_override_cv.reset(token1)
        assert _engine_override_cv.get() is None


# ─────────────────────────────────────────────────────────────────────────────
# Section 2: _amplitude() with engine override
# ─────────────────────────────────────────────────────────────────────────────

class TestAmplitudeWithOverride:

    def _set_override(self, mode):
        from api.routes._engine_shared import _engine_override_cv
        return _engine_override_cv.set(mode)

    def _reset_override(self, token):
        from api.routes._engine_shared import _engine_override_cv
        _engine_override_cv.reset(token)

    def test_auto_mode_qubits_500_uses_asymptotic(self):
        """Without override, qubits=500 falls into asymptotic_crossover (N≥106)."""
        from api.routes._engine_shared import _amplitude
        p, x, y, label = _amplitude(500)
        assert label == "asymptotic_crossover"
        assert p == 1.0

    def test_rust_native_override_small_qubits(self):
        """rust_native override on N<106 calls Rust engine."""
        from api.routes._engine_shared import _amplitude
        mock_engine = MagicMock()
        mock_engine.run_batch.return_value = ([0.85], [0.3], [0.92])
        with patch("api.routes._engine_shared._get_rust_engine", return_value=mock_engine):
            token = self._set_override("rust_native")
            try:
                p, x, y, label = _amplitude(50)
            finally:
                self._reset_override(token)
        assert label == "rust_native"
        mock_engine.run_batch.assert_called_once()

    def test_rust_native_override_bypasses_asymptotic_crossover(self):
        """rust_native override on N=500 must NOT return asymptotic_crossover."""
        from api.routes._engine_shared import _amplitude
        mock_engine = MagicMock()
        mock_engine.run_batch.return_value = ([1.0], [0.0], [1.0])
        with patch("api.routes._engine_shared._get_rust_engine", return_value=mock_engine):
            token = self._set_override("rust_native")
            try:
                p, x, y, label = _amplitude(500)
            finally:
                self._reset_override(token)
        # Energy-grid emergency use case: must be rust_native, NOT asymptotic_crossover
        assert label == "rust_native"
        assert label != "asymptotic_crossover"
        mock_engine.run_batch.assert_called_once()

    def test_rust_native_override_exactly_1023_uses_rust(self):
        """rust_native override on N=1023 (at limit) uses Rust and returns 'rust_native'."""
        from api.routes._engine_shared import _amplitude
        mock_engine = MagicMock()
        mock_engine.run_batch.return_value = ([1.0], [0.0], [1.0])
        with patch("api.routes._engine_shared._get_rust_engine", return_value=mock_engine):
            token = self._set_override("rust_native")
            try:
                p, x, y, label = _amplitude(1023)
            finally:
                self._reset_override(token)
        assert label == "rust_native"
        mock_engine.run_batch.assert_called_once()

    def test_rust_native_fallback_intelligence_uses_wasm_not_caps(self):
        """Fallback Intelligence: rust_native override on N=2000 uses WASM, not capped Rust."""
        from api.routes._engine_shared import _amplitude
        mock_wasm = MagicMock()
        mock_wasm.run.return_value = ([1.0], [0.0], [1.0])
        with patch("api.routes._engine_shared._get_wasm_engine", return_value=mock_wasm), \
             patch("api.routes._engine_shared._get_rust_engine") as mock_rust:
            token = self._set_override("rust_native")
            try:
                p, x, y, label = _amplitude(2000)
            finally:
                self._reset_override(token)
        # Rust must NOT be called with any capped value
        mock_rust.assert_not_called()
        # WASM is called instead
        mock_wasm.run.assert_called_once()
        assert label in ("rust_native_fallback_wasm", "rust_native_fallback_wasm_sovereign")

    def test_wasm_override_small_qubits(self):
        """wasm override on N=50 skips Rust and uses WASM."""
        from api.routes._engine_shared import _amplitude
        mock_wasm = MagicMock()
        mock_wasm.run.return_value = ([0.9], [0.1], [0.9])
        with patch("api.routes._engine_shared._get_wasm_engine", return_value=mock_wasm), \
             patch("api.routes._engine_shared._get_rust_engine") as mock_rust:
            token = self._set_override("wasm")
            try:
                p, x, y, label = _amplitude(50)
            finally:
                self._reset_override(token)
        assert "wasm" in label
        mock_rust.assert_not_called()

    def test_wasm_override_large_qubits(self):
        """wasm override on N=5000 routes to wasm_log_tensor."""
        from api.routes._engine_shared import _amplitude
        mock_wasm = MagicMock()
        mock_wasm.run.return_value = ([0.9], [0.1], [0.9])
        with patch("api.routes._engine_shared._get_wasm_engine", return_value=mock_wasm):
            token = self._set_override("wasm")
            try:
                p, x, y, label = _amplitude(5000)
            finally:
                self._reset_override(token)
        assert label == "wasm_log_tensor"

    def test_python_override_returns_python_fallback(self):
        """python override skips all hardware engines."""
        from api.routes._engine_shared import _amplitude
        with patch("api.routes._engine_shared._get_rust_engine") as mock_rust, \
             patch("api.routes._engine_shared._get_wasm_engine") as mock_wasm:
            token = self._set_override("python")
            try:
                p, x, y, label = _amplitude(50)
            finally:
                self._reset_override(token)
        assert label == "python_fallback"
        mock_rust.assert_not_called()
        mock_wasm.assert_not_called()

    def test_python_override_valid_probability(self):
        """python override result should have probability in [0, 1]."""
        from api.routes._engine_shared import _amplitude
        token = self._set_override("python")
        try:
            p, x, y, label = _amplitude(50)
        finally:
            self._reset_override(token)
        assert 0.0 <= p <= 1.0
        assert label == "python_fallback"

    def test_auto_override_uses_poincare_routing(self):
        """Explicit 'auto' override behaves same as no override (Poincaré routing)."""
        from api.routes._engine_shared import _amplitude
        # N=50 with no override → rust_native
        p1, x1, y1, label1 = _amplitude(50)
        # N=50 with explicit 'auto' override → same
        mock_engine = MagicMock()
        mock_engine.run_batch.return_value = ([p1], [x1], [y1])
        with patch("api.routes._engine_shared._get_rust_engine", return_value=mock_engine):
            token = self._set_override("auto")
            try:
                p2, x2, y2, label2 = _amplitude(50)
            finally:
                self._reset_override(token)
        # Both use Poincaré → same engine class
        assert label2 == "rust_native"

    def test_rust_native_fallback_on_engine_error(self):
        """If rust_native override fails, falls through to Poincaré routing (may use WASM)."""
        from api.routes._engine_shared import _amplitude
        mock_engine = MagicMock()
        mock_engine.run_batch.side_effect = RuntimeError("Rust init failed")
        with patch("api.routes._engine_shared._get_rust_engine", return_value=mock_engine):
            token = self._set_override("rust_native")
            try:
                # Should not raise — falls through to Poincaré
                p, x, y, label = _amplitude(50)
            finally:
                self._reset_override(token)
        # Falls through to Poincaré: Rust still fails → WASM or python_fallback
        assert label in ("rust_native", "python_fallback", "asymptotic_crossover", "wasm_log_tensor")


# ─────────────────────────────────────────────────────────────────────────────
# Section 3: Preset resolution
# ─────────────────────────────────────────────────────────────────────────────

class TestPresetToModeResolution:

    def test_max_speed_resolves_to_rust_native(self):
        from api.middleware.engine_pref import _PRESET_TO_MODE
        assert _PRESET_TO_MODE["max_speed"] == "rust_native"

    def test_balanced_resolves_to_auto(self):
        from api.middleware.engine_pref import _PRESET_TO_MODE
        assert _PRESET_TO_MODE["balanced"] == "auto"

    def test_max_precision_resolves_to_wasm(self):
        from api.middleware.engine_pref import _PRESET_TO_MODE
        assert _PRESET_TO_MODE["max_precision"] == "wasm"

    def test_resolve_preset_expands_max_speed(self):
        from api.middleware.engine_pref import _resolve_preset
        assert _resolve_preset("max_speed") == "rust_native"

    def test_resolve_preset_expands_balanced(self):
        from api.middleware.engine_pref import _resolve_preset
        assert _resolve_preset("balanced") == "auto"

    def test_resolve_preset_passes_through_valid_mode(self):
        from api.middleware.engine_pref import _resolve_preset
        assert _resolve_preset("rust_native") == "rust_native"

    def test_resolve_preset_none_returns_none(self):
        from api.middleware.engine_pref import _resolve_preset
        assert _resolve_preset(None) is None

    def test_resolve_preset_invalid_returns_none(self):
        from api.middleware.engine_pref import _resolve_preset
        assert _resolve_preset("turbo_mode") is None


# ─────────────────────────────────────────────────────────────────────────────
# Section 4: EnginePreference DB model
# ─────────────────────────────────────────────────────────────────────────────

class TestEnginePreferenceModel:

    def test_model_imported(self):
        from api.db.models import EnginePreference
        assert EnginePreference is not None

    def test_enum_imported(self):
        from api.db.models import EnginePreferenceMode
        assert EnginePreferenceMode is not None

    def test_enum_values(self):
        from api.db.models import EnginePreferenceMode
        assert EnginePreferenceMode.AUTO.value == "auto"
        assert EnginePreferenceMode.RUST_NATIVE.value == "rust_native"
        assert EnginePreferenceMode.WASM.value == "wasm"
        assert EnginePreferenceMode.PYTHON.value == "python"

    def test_model_tablename(self):
        from api.db.models import EnginePreference
        assert EnginePreference.__tablename__ == "engine_preferences"

    def test_model_has_license_key_column(self):
        from api.db.models import EnginePreference
        assert hasattr(EnginePreference, "license_key")

    def test_model_has_mode_column(self):
        from api.db.models import EnginePreference
        assert hasattr(EnginePreference, "mode")

    def test_model_has_preset_column(self):
        from api.db.models import EnginePreference
        assert hasattr(EnginePreference, "preset")

    def test_model_has_timestamps(self):
        from api.db.models import EnginePreference
        assert hasattr(EnginePreference, "created_at")
        assert hasattr(EnginePreference, "updated_at")


# ─────────────────────────────────────────────────────────────────────────────
# Section 5: Middleware behaviour
# ─────────────────────────────────────────────────────────────────────────────

class TestEnginePreferenceMiddleware:

    def _make_request(self, license_key=None, engine_header=None, tier="professional"):
        req = MagicMock()
        req.state = MagicMock()
        if license_key:
            req.state.license = {"license_key": license_key, "tier": tier}
        else:
            req.state.license = None
        # Controlled header mock — returns "" unless engine_header is set.
        def _header_get(name, default=""):
            if name == "X-AQOE-Engine-Mode":
                return engine_header or ""
            return default
        req.headers.get = _header_get
        return req

    @pytest.mark.asyncio
    async def test_no_license_no_override(self):
        """Requests without a license key must not set the contextvar."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        req = self._make_request(license_key=None)
        call_next = AsyncMock(return_value=MagicMock())
        await engine_preference_middleware(req, call_next)
        assert _engine_override_cv.get() is None

    @pytest.mark.asyncio
    async def test_auto_mode_does_not_set_cv(self):
        """Auto mode (or None from Redis) should NOT set the contextvar."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        req = self._make_request(license_key="TEST-KEY")
        call_next = AsyncMock(return_value=MagicMock())
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value=None), \
             patch("api.middleware.engine_pref._get_mode_from_postgres", new_callable=AsyncMock, return_value=None):
            await engine_preference_middleware(req, call_next)
        assert _engine_override_cv.get() is None

    @pytest.mark.asyncio
    async def test_rust_native_mode_sets_cv_during_call_next(self):
        """rust_native mode must be set in the contextvar when call_next executes."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(license_key="TEST-KEY")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value="rust_native"):
            await engine_preference_middleware(req, capturing_call_next)

        assert captured == ["rust_native"]
        assert _engine_override_cv.get() is None  # reset after request

    @pytest.mark.asyncio
    async def test_cv_reset_even_on_exception(self):
        """Contextvar must be reset even if call_next raises."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        req = self._make_request(license_key="TEST-KEY")

        async def failing_call_next(r):
            raise RuntimeError("downstream error")

        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value="rust_native"):
            with pytest.raises(RuntimeError):
                await engine_preference_middleware(req, failing_call_next)

        assert _engine_override_cv.get() is None  # must be reset

    @pytest.mark.asyncio
    async def test_redis_hit_does_not_call_postgres(self):
        """Redis cache hit should skip PostgreSQL lookup."""
        from api.middleware.engine_pref import engine_preference_middleware
        req = self._make_request(license_key="CACHED-KEY")
        call_next = AsyncMock(return_value=MagicMock())
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value="wasm") as mock_redis, \
             patch("api.middleware.engine_pref._get_mode_from_postgres", new_callable=AsyncMock) as mock_pg:
            await engine_preference_middleware(req, call_next)
        # INNO-002: _get_mode_from_redis now takes (license_key, tier)
        mock_redis.assert_called_once_with("CACHED-KEY", "professional")
        mock_pg.assert_not_called()


# ─────────────────────────────────────────────────────────────────────────────
# Section 6: API endpoint tests
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def client():
    import os
    os.environ.setdefault("TEST_MODE", "true")
    from fastapi.testclient import TestClient
    from api.gateway import create_app
    app = create_app()
    return TestClient(app, raise_server_exceptions=False)


def _auth_headers(license_key="TEST-LIC-001"):
    return {
        "Authorization": "Bearer test-token",
        "X-License-Key": license_key,
    }


class TestEngineSettingsEndpoints:

    def test_get_settings_without_jwt_returns_401(self, client):
        resp = client.get("/api/v1/engine-settings",
                          headers={"X-License-Key": "TEST-LIC-001"})
        assert resp.status_code in (401, 403)

    def test_get_settings_without_license_key_falls_back_to_account_default(self, client):
        """2026-08-29 fix: medicine is free -- real registered accounts are never
        issued a license key (only Stripe checkout provisions one), so this used
        to 400 for every non-paying user's Settings > Compute Engine tab. Now
        falls back to a per-account pseudo key derived from the JWT and succeeds."""
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.routes.engine_settings._get_mode_from_redis", return_value=None), \
             patch("api.routes.engine_settings._pg_get", new_callable=AsyncMock, return_value=None):
            resp = client.get("/api/v1/engine-settings",
                              headers={"Authorization": "Bearer tok"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["mode"] == "auto"
        assert data["source"] == "default"
        # Pseudo key must never leak the raw user_id and must stay masked like a real one.
        assert "u1" not in data["license_key"]
        assert "..." in data["license_key"]

    def test_get_settings_pseudo_key_is_stable_per_account(self, client):
        """Same account must resolve to the same pseudo key across requests
        (otherwise every GET would silently look like a different, empty account)."""
        from api.routes.engine_settings import _pseudo_license_key
        assert _pseudo_license_key("u1") == _pseudo_license_key("u1")
        assert _pseudo_license_key("u1") != _pseudo_license_key("u2")
        assert len(_pseudo_license_key("a" * 300)) <= 64  # fits engine_preferences.license_key column

    def test_put_settings_unknown_mode_returns_422(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "turbo"},
                              headers=_auth_headers())
        assert resp.status_code == 422

    def test_put_settings_unknown_preset_returns_422(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}):
            resp = client.put("/api/v1/engine-settings",
                              json={"preset": "ultra_fast"},
                              headers=_auth_headers())
        assert resp.status_code == 422

    def test_put_settings_no_mode_no_preset_returns_422(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}):
            resp = client.put("/api/v1/engine-settings",
                              json={},
                              headers=_auth_headers())
        assert resp.status_code == 422

    def test_put_settings_valid_mode(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.routes.engine_settings._pg_upsert", new_callable=AsyncMock), \
             patch("api.routes.engine_settings._set_mode_in_redis"):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "rust_native"},
                              headers=_auth_headers())
        assert resp.status_code == 200
        data = resp.json()
        assert data["mode"] == "rust_native"
        assert data["effective_mode"] == "rust_native"

    def test_put_settings_preset_max_speed(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.routes.engine_settings._pg_upsert", new_callable=AsyncMock), \
             patch("api.routes.engine_settings._set_mode_in_redis"):
            resp = client.put("/api/v1/engine-settings",
                              json={"preset": "max_speed"},
                              headers=_auth_headers())
        assert resp.status_code == 200
        data = resp.json()
        assert data["mode"] == "rust_native"
        assert data["preset"] == "max_speed"

    def test_put_settings_preset_balanced(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.routes.engine_settings._pg_upsert", new_callable=AsyncMock), \
             patch("api.routes.engine_settings._set_mode_in_redis"):
            resp = client.put("/api/v1/engine-settings",
                              json={"preset": "balanced"},
                              headers=_auth_headers())
        assert resp.status_code == 200
        assert resp.json()["mode"] == "auto"

    def test_post_reset_returns_auto(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.routes.engine_settings._pg_delete", new_callable=AsyncMock), \
             patch("api.routes.engine_settings._evict_redis"):
            resp = client.post("/api/v1/engine-settings/reset",
                               headers=_auth_headers())
        assert resp.status_code == 200
        assert resp.json()["mode"] == "auto"

    def test_post_reset_evicts_same_tier_default_as_get_and_put(self, client):
        """2026-08-29 fix: reset() used to read tier from the JWT payload
        (which never carries a "tier" claim) and defaulted to "free", while
        get/put default to "starter" from request.state.license -- a tier
        mismatch means the HMAC-isolated Redis key (INNO-002) reset() evicts
        is NOT the key get/put actually wrote to, so reset silently never
        cleared the cached mode. Confirmed live against the real container
        before this fix. Assert reset now evicts under the same default."""
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.routes.engine_settings._pg_delete", new_callable=AsyncMock), \
             patch("api.routes.engine_settings._evict_redis") as mock_evict:
            resp = client.post("/api/v1/engine-settings/reset",
                               headers=_auth_headers())
        assert resp.status_code == 200
        mock_evict.assert_called_once()
        _, kwargs = mock_evict.call_args
        assert kwargs.get("tier") == "starter"

    def test_get_available_returns_modes(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers())
        assert resp.status_code == 200
        data = resp.json()
        assert "available_modes" in data
        assert "presets" in data
        assert "auto" in data["available_modes"]

    def test_get_available_professional_tier_includes_wasm(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers())
        # Default tier from test state — check presets structure
        data = resp.json()
        preset_names = [p["name"] for p in data["presets"]]
        assert "max_speed" in preset_names
        assert "balanced" in preset_names
        assert "max_precision" in preset_names

    def _mock_license_row_session(self, plan_type):
        """AsyncSessionLocal() context manager whose SELECT returns a fake
        License row with the given plan_type (a PlanType member or None)."""
        from types import SimpleNamespace
        row = SimpleNamespace(plan_type=plan_type) if plan_type is not None else None
        exec_result = MagicMock()
        exec_result.scalar_one_or_none.return_value = row
        session = AsyncMock()
        session.execute = AsyncMock(return_value=exec_result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        return session

    def test_available_real_unlimited_key_includes_wasm(self, client):
        """K-316: /engine-settings is a `public_paths` entry in
        license_checker.py, so request.state.license is NEVER populated
        for this route even with a real, valid X-License-Key -- every
        account silently fell back to "starter" (confirmed live:
        UNLIMITED-TEST-KEY-DEV -> "starter", WASM missing from MANUAL
        OVERRIDE). _resolve_tier() must now resolve the real tier from
        the PostgreSQL License row instead."""
        from api.db.models import PlanType
        session = self._mock_license_row_session(PlanType.UNLIMITED)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers("UNLIMITED-TEST-KEY-DEV"))
        assert resp.status_code == 200
        data = resp.json()
        assert data["tier"] == "unlimited"
        assert "wasm" in data["available_modes"]
        assert data["engines"]["wasm"]["available"] is True

    def test_available_real_starter_key_excludes_wasm(self, client):
        """Sanity check: a real STARTER-tier key must still correctly
        exclude wasm -- this fix must resolve the real tier, not just
        always grant everything."""
        from api.db.models import PlanType
        session = self._mock_license_row_session(PlanType.STARTER)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers("STARTER-TEST-KEY-001"))
        assert resp.status_code == 200
        data = resp.json()
        assert data["tier"] == "starter"
        assert "wasm" not in data["available_modes"]

    def test_available_no_license_key_falls_back_to_starter(self, client):
        """No X-License-Key at all (free-tier browser session) must not
        attempt a DB lookup and must fall back to the "starter" default,
        same as before this fix."""
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}):
            resp = client.get("/api/v1/engine-settings/available",
                              headers={"Authorization": "Bearer tok"})
        assert resp.status_code == 200
        assert resp.json()["tier"] == "starter"

    def test_available_unknown_license_key_falls_back_to_starter(self, client):
        """A key with no matching License row (typo, revoked, fake) must
        fall back to "starter", not crash or silently grant access."""
        session = self._mock_license_row_session(None)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers("NOT-A-REAL-KEY"))
        assert resp.status_code == 200
        assert resp.json()["tier"] == "starter"

    def test_put_unlimited_key_can_select_wasm(self, client):
        """K-316: PUT with mode=wasm must NOT 403 for a real UNLIMITED-tier
        key -- confirmed live this previously always rejected with
        "requires Professional tier or above", for every real user."""
        from api.db.models import PlanType
        session = self._mock_license_row_session(PlanType.UNLIMITED)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session), \
             patch("api.routes.engine_settings._pg_upsert", new_callable=AsyncMock), \
             patch("api.routes.engine_settings._set_mode_in_redis"):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "wasm"},
                              headers=_auth_headers("UNLIMITED-TEST-KEY-DEV"))
        assert resp.status_code == 200
        assert resp.json()["mode"] == "wasm"

    def test_put_starter_key_still_rejects_wasm(self, client):
        """Sanity check: a real STARTER-tier key must still correctly be
        rejected for wasm -- this fix must resolve the real tier, not
        just always grant everything."""
        from api.db.models import PlanType
        session = self._mock_license_row_session(PlanType.STARTER)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "wasm"},
                              headers=_auth_headers("STARTER-TEST-KEY-001"))
        assert resp.status_code == 403

    def test_license_key_masked_in_response(self, client):
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.routes.engine_settings._get_mode_from_redis", return_value="rust_native"):
            resp = client.get("/api/v1/engine-settings",
                              headers=_auth_headers("MY-SECRET-LICENSE-KEY"))
        if resp.status_code == 200:
            data = resp.json()
            assert "MY-SECRET-LICENSE-KEY" not in data.get("license_key", "")
            assert "..." in data.get("license_key", "")


class TestWasmUnlimitedAndPythonRemoval:
    """K-318 (2026-09-19): partner asked for two real user-facing changes:
    (1) a new selectable "WASM Unlimited (BigDecimal)" mode for the real
    N>5B wasm_unlimited_sovereign regime (api/routes/_engine_shared.py),
    verified live in benchmark_wasm_heavy.py; (2) "python" removed from
    every tier's available_modes -- it stays a valid internal automatic
    fallback (_engine_shared.py's last-resort branch) but must never be
    something a user picks deliberately."""

    def test_python_absent_from_every_tier(self, client):
        from api.routes.engine_settings import _TIER_ENGINES
        for tier, modes in _TIER_ENGINES.items():
            assert "python" not in modes, f"python must not be user-selectable for tier={tier}"

    def test_available_unlimited_key_includes_wasm_unlimited(self, client):
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.UNLIMITED)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers("UNLIMITED-TEST-KEY-DEV"))
        assert resp.status_code == 200
        data = resp.json()
        assert "wasm_unlimited" in data["available_modes"]
        assert "python" not in data["available_modes"]
        assert data["engines"]["wasm_unlimited"]["available"] is True
        assert "python" not in data["engines"]

    def test_available_professional_key_excludes_wasm_unlimited(self, client):
        """WASM Unlimited is Enterprise/Unlimited only, per
        docs/ARCHITECTURE.md's Three-Engine table -- a Professional-tier
        key must NOT see it as available."""
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.PROFESSIONAL)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers("PRO-TEST-KEY"))
        assert resp.status_code == 200
        data = resp.json()
        assert "wasm_unlimited" not in data["available_modes"]
        assert "wasm" in data["available_modes"]

    def test_put_unlimited_key_can_select_wasm_unlimited(self, client):
        """Deliberately does NOT mock _pg_upsert -- a live browser test
        (2026-09-19) found that mocking it away let a real bug through:
        EnginePreferenceMode(mode) raised ValueError for "wasm_unlimited"
        because api/db/models.py's enum was missing that member (the
        column itself is plain VARCHAR(20) -- no migration needed, just
        the missing Python enum value). Exercising the real _pg_upsert
        here is what would have caught it before the live check did."""
        from types import SimpleNamespace
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.UNLIMITED)
        # First execute() (inside _resolve_tier) returns the License row;
        # second (inside the real _pg_upsert) returns "no existing
        # EnginePreference row yet" so it takes the INSERT branch.
        pref_exec_result = MagicMock()
        pref_exec_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(side_effect=[session.execute.return_value, pref_exec_result])
        session.add = MagicMock()
        session.commit = AsyncMock()
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session), \
             patch("api.routes.engine_settings._set_mode_in_redis"):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "wasm_unlimited"},
                              headers=_auth_headers("UNLIMITED-TEST-KEY-DEV"))
        assert resp.status_code == 200
        assert resp.json()["mode"] == "wasm_unlimited"
        # Confirm the real EnginePreference row was actually built with
        # the enum, not just that the endpoint returned 200.
        saved_row = session.add.call_args[0][0]
        assert saved_row.mode.value == "wasm_unlimited"

    def test_put_professional_key_rejects_wasm_unlimited(self, client):
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.PROFESSIONAL)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "wasm_unlimited"},
                              headers=_auth_headers("PRO-TEST-KEY"))
        assert resp.status_code == 403

    def test_available_contract_key_includes_wasm_and_wasm_unlimited(self, client):
        """K-326 (19.09.2026, партнер: "в налаштунках не має вибору, раст
        без пуанкаре, васм унлімітед, та васм слогскаляр... для
        контрактних") -- _TIER_ENGINES had no "contract" entry at all, so
        every lookup silently fell back to _TIER_ENGINES["starter"] (2
        modes: auto/rust_native only), even though K-306's create_contract()
        seeds a real contract's max_qubits from the SAME unlimited-tier
        defaults. A real contract account (verified live: obukhivua@
        gmail.com, K-323) saw no WASM/WASM Unlimited choice in Settings."""
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.CONTRACT)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.get("/api/v1/engine-settings/available",
                              headers=_auth_headers("CTR-TEST-KEY"))
        assert resp.status_code == 200
        data = resp.json()
        assert "rust_native" in data["available_modes"]
        assert "wasm" in data["available_modes"]
        assert "wasm_unlimited" in data["available_modes"]
        assert "python" not in data["available_modes"]

    def test_put_contract_key_can_select_wasm_unlimited(self, client):
        """Same real-_pg_upsert rigor as test_put_unlimited_key_can_select_
        wasm_unlimited -- a contract key must be able to actually SET the
        mode, not just see it listed as available."""
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.CONTRACT)
        pref_exec_result = MagicMock()
        pref_exec_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(side_effect=[session.execute.return_value, pref_exec_result])
        session.add = MagicMock()
        session.commit = AsyncMock()
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session), \
             patch("api.routes.engine_settings._set_mode_in_redis"):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "wasm_unlimited"},
                              headers=_auth_headers("CTR-TEST-KEY"))
        assert resp.status_code == 200
        assert resp.json()["mode"] == "wasm_unlimited"

    def test_put_contract_key_can_select_rust_native(self, client):
        """The other half of the partner's report -- "раст без пуанкаре"
        (rust_native, bypassing Poincaré auto-routing) must also be a real
        selectable option for a contract account, not just wasm_unlimited."""
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.CONTRACT)
        pref_exec_result = MagicMock()
        pref_exec_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(side_effect=[session.execute.return_value, pref_exec_result])
        session.add = MagicMock()
        session.commit = AsyncMock()
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session), \
             patch("api.routes.engine_settings._set_mode_in_redis"):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "rust_native"},
                              headers=_auth_headers("CTR-TEST-KEY"))
        assert resp.status_code == 200
        assert resp.json()["mode"] == "rust_native"

    def test_put_python_now_rejected_for_every_tier(self, client):
        """Before K-318, python was in every tier's allowlist (always
        succeeded). Now it must 403 even for the highest tier -- it is
        an internal fallback value, not a deliberate user choice."""
        from api.db.models import PlanType
        session = self._mock_license_row_session_static(PlanType.UNLIMITED)
        with patch("api.routes.engine_settings._require_jwt", new_callable=AsyncMock, return_value={"user_id": "u1"}), \
             patch("api.db.database.AsyncSessionLocal", return_value=session):
            resp = client.put("/api/v1/engine-settings",
                              json={"mode": "python"},
                              headers=_auth_headers("UNLIMITED-TEST-KEY-DEV"))
        assert resp.status_code == 403

    @staticmethod
    def _mock_license_row_session_static(plan_type):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock as _AsyncMock, MagicMock as _MagicMock
        row = SimpleNamespace(plan_type=plan_type) if plan_type is not None else None
        exec_result = _MagicMock()
        exec_result.scalar_one_or_none.return_value = row
        session = _AsyncMock()
        session.execute = _AsyncMock(return_value=exec_result)
        session.__aenter__ = _AsyncMock(return_value=session)
        session.__aexit__ = _AsyncMock(return_value=False)
        return session


# ─────────────────────────────────────────────────────────────────────────────
# Section 7: Redis key format
# ─────────────────────────────────────────────────────────────────────────────

class TestRedisKeyFormat:

    def test_key_pattern(self):
        # INNO-002: key is HMAC-derived; license_key must NOT appear in key name.
        license_key = "ABS-PRO-12345"
        tier = "professional"
        mock_cache = MagicMock()
        # get_signed returns (ok, data)
        mock_cache.get_signed.return_value = (True, {"mode": "rust_native"})
        mock_cache.generate_isolated_key.return_value = "pr:engine_pref:abc123"
        with patch("core.redis_cache.get_cache", return_value=mock_cache):
            from api.middleware.engine_pref import _get_mode_from_redis
            result = _get_mode_from_redis(license_key, tier)
        assert result == "rust_native"
        # The Redis key arg passed to get_signed must NOT contain the raw license_key.
        redis_key_arg = mock_cache.get_signed.call_args[0][0]
        assert license_key not in redis_key_arg, \
            "license_key must not appear in the Redis key name"

    def test_ttl_is_3600(self):
        from api.middleware.engine_pref import _ENGINE_PREF_TTL
        assert _ENGINE_PREF_TTL == 3600

    def test_set_mode_uses_correct_key_and_ttl(self):
        # INNO-002: write uses set_signed (tamper-evident); TTL is 3600s.
        mock_cache = MagicMock()
        mock_cache.generate_isolated_key.return_value = "en:engine_pref:def456"
        with patch("core.redis_cache.get_cache", return_value=mock_cache):
            from api.middleware.engine_pref import _set_mode_in_redis
            _set_mode_in_redis("MY-LIC", "enterprise", "wasm")
        mock_cache.set_signed.assert_called_once_with(
            "en:engine_pref:def456", {"mode": "wasm"},
            binding="MY-LIC", tier="enterprise", ttl=3600,
        )


# ─────────────────────────────────────────────────────────────────────────────
# Section 8: Fallback Intelligence (Etap 4)
# ─────────────────────────────────────────────────────────────────────────────

class TestFallbackIntelligence:
    """rust_native + N>1023 → WASM fallback instead of silently capping."""

    def _set_override(self, mode):
        from api.routes._engine_shared import _engine_override_cv
        return _engine_override_cv.set(mode)

    def _reset_override(self, token):
        from api.routes._engine_shared import _engine_override_cv
        _engine_override_cv.reset(token)

    def test_n_at_boundary_1023_still_rust(self):
        """N=1023 is at RUST_MAX_QUBITS — Rust should be used, not WASM fallback."""
        from api.routes._engine_shared import _amplitude
        mock_rust = MagicMock()
        mock_rust.run_batch.return_value = ([1.0], [0.0], [1.0])
        with patch("api.routes._engine_shared._get_rust_engine", return_value=mock_rust), \
             patch("api.routes._engine_shared._get_wasm_engine") as mock_wasm:
            token = self._set_override("rust_native")
            try:
                p, x, y, label = _amplitude(1023)
            finally:
                self._reset_override(token)
        assert label == "rust_native"
        mock_wasm.assert_not_called()

    def test_n_above_1023_uses_wasm(self):
        """N=1024 exceeds RUST_MAX_QUBITS — Fallback Intelligence kicks in → WASM."""
        from api.routes._engine_shared import _amplitude
        mock_wasm = MagicMock()
        mock_wasm.run.return_value = ([1.0], [0.0], [1.0])
        with patch("api.routes._engine_shared._get_wasm_engine", return_value=mock_wasm), \
             patch("api.routes._engine_shared._get_rust_engine") as mock_rust:
            token = self._set_override("rust_native")
            try:
                p, x, y, label = _amplitude(1024)
            finally:
                self._reset_override(token)
        mock_rust.assert_not_called()
        mock_wasm.run.assert_called_once()
        assert label in ("rust_native_fallback_wasm", "rust_native_fallback_wasm_sovereign")

    def test_fallback_label_not_capped(self):
        """Fallback Intelligence label must NOT be 'rust_native_capped'."""
        from api.routes._engine_shared import _amplitude
        mock_wasm = MagicMock()
        mock_wasm.run.return_value = ([1.0], [0.0], [1.0])
        with patch("api.routes._engine_shared._get_wasm_engine", return_value=mock_wasm):
            token = self._set_override("rust_native")
            try:
                p, x, y, label = _amplitude(5000)
            finally:
                self._reset_override(token)
        assert label != "rust_native_capped"

    def test_fallback_wasm_unavailable_drops_to_poincare(self):
        """If WASM is also unavailable during Fallback Intelligence, drop to Poincaré."""
        from api.routes._engine_shared import _amplitude
        with patch("api.routes._engine_shared._get_wasm_engine", return_value=None), \
             patch("api.routes._engine_shared._get_rust_engine") as mock_rust:
            token = self._set_override("rust_native")
            try:
                # Should not raise — Poincaré handles it
                p, x, y, label = _amplitude(2000)
            finally:
                self._reset_override(token)
        # Rust is NOT called (qubits > 1023 branch, WASM unavailable → Poincaré)
        mock_rust.assert_not_called()


# ─────────────────────────────────────────────────────────────────────────────
# Section 9: X-AQOE-Engine-Mode header override (Etap 2)
# ─────────────────────────────────────────────────────────────────────────────

class TestHeaderOverride:
    """X-AQOE-Engine-Mode header takes highest priority over saved prefs and tier defaults."""

    def _make_request(self, engine_header=None, license_key="TEST-KEY", tier="professional"):
        req = MagicMock()
        req.state = MagicMock()
        req.state.license = {"license_key": license_key, "tier": tier}
        def _header_get(name, default=""):
            if name == "X-AQOE-Engine-Mode":
                return engine_header or ""
            return default
        req.headers.get = _header_get
        return req

    @pytest.mark.asyncio
    async def test_header_rust_native_overrides_redis_wasm(self):
        """X-AQOE-Engine-Mode: rust_native beats saved 'wasm' preference in Redis."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(engine_header="rust_native")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value="wasm"):
            await engine_preference_middleware(req, capturing_call_next)

        assert captured == ["rust_native"]
        assert _engine_override_cv.get() is None  # reset after

    @pytest.mark.asyncio
    async def test_header_auto_skips_saved_pref(self):
        """X-AQOE-Engine-Mode: auto forces Poincaré routing even if Redis has rust_native."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(engine_header="auto")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value="rust_native"):
            await engine_preference_middleware(req, capturing_call_next)

        # 'auto' header → no override set → Poincaré routing
        assert captured == [None]

    @pytest.mark.asyncio
    async def test_header_short_rust_alias(self):
        """X-AQOE-Engine-Mode: 'rust' (short alias) resolves to 'rust_native'."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(engine_header="rust")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value=None), \
             patch("api.middleware.engine_pref._get_mode_from_postgres", new_callable=AsyncMock, return_value=None):
            await engine_preference_middleware(req, capturing_call_next)

        assert captured == ["rust_native"]

    @pytest.mark.asyncio
    async def test_header_invalid_value_falls_through(self):
        """X-AQOE-Engine-Mode with unknown value is ignored; saved pref takes over."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(engine_header="turbo_mode_xyz")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value="wasm"), \
             patch("api.middleware.engine_pref._get_mode_from_postgres", new_callable=AsyncMock, return_value=None):
            await engine_preference_middleware(req, capturing_call_next)

        # Invalid header ignored → Redis 'wasm' is used
        assert captured == ["wasm"]

    def test_header_aliases_constants(self):
        """_HEADER_ALIASES must map all short forms and presets."""
        from api.middleware.engine_pref import _HEADER_ALIASES
        assert _HEADER_ALIASES["rust"] == "rust_native"
        assert _HEADER_ALIASES["rust_native"] == "rust_native"
        assert _HEADER_ALIASES["wasm"] == "wasm"
        assert _HEADER_ALIASES["python"] == "python"
        assert _HEADER_ALIASES["auto"] == "auto"
        assert _HEADER_ALIASES["max_speed"] == "rust_native"
        assert _HEADER_ALIASES["max_precision"] == "wasm"

    def test_resolve_header_mode_case_insensitive(self):
        """_resolve_header_mode must be case-insensitive."""
        from api.middleware.engine_pref import _resolve_header_mode
        assert _resolve_header_mode("RUST") == "rust_native"
        assert _resolve_header_mode("Wasm") == "wasm"
        assert _resolve_header_mode("AUTO") == "auto"


# ─────────────────────────────────────────────────────────────────────────────
# Section 10: Tier-based defaults (Etap 4 Turbo Mode)
# ─────────────────────────────────────────────────────────────────────────────

class TestTierBasedDefaults:
    """Enterprise/unlimited tiers get rust_native by default (no explicit setup)."""

    def _make_request(self, tier, license_key="ENTERPRISE-KEY"):
        req = MagicMock()
        req.state = MagicMock()
        req.state.license = {"license_key": license_key, "tier": tier}
        def _header_get(name, default=""):
            return default
        req.headers.get = _header_get
        return req

    @pytest.mark.asyncio
    async def test_enterprise_tier_gets_rust_native_by_default(self):
        """Enterprise tier with no saved preference → rust_native auto-applied."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(tier="enterprise")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value=None), \
             patch("api.middleware.engine_pref._get_mode_from_postgres", new_callable=AsyncMock, return_value=None):
            await engine_preference_middleware(req, capturing_call_next)

        assert captured == ["rust_native"]
        assert _engine_override_cv.get() is None  # reset after

    @pytest.mark.asyncio
    async def test_unlimited_tier_gets_rust_native_by_default(self):
        """Unlimited tier with no saved preference → rust_native auto-applied."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(tier="unlimited")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value=None), \
             patch("api.middleware.engine_pref._get_mode_from_postgres", new_callable=AsyncMock, return_value=None):
            await engine_preference_middleware(req, capturing_call_next)

        assert captured == ["rust_native"]

    @pytest.mark.asyncio
    async def test_professional_tier_no_default_override(self):
        """Professional tier with no saved preference → no override (Poincaré routing)."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(tier="professional")
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value=None), \
             patch("api.middleware.engine_pref._get_mode_from_postgres", new_callable=AsyncMock, return_value=None):
            await engine_preference_middleware(req, capturing_call_next)

        assert captured == [None]  # no override → Poincaré

    @pytest.mark.asyncio
    async def test_enterprise_explicit_auto_disables_turbo(self):
        """Enterprise explicitly saved 'auto' → respect that choice, no turbo override."""
        from api.middleware.engine_pref import engine_preference_middleware
        from api.routes._engine_shared import _engine_override_cv
        captured = []

        async def capturing_call_next(r):
            captured.append(_engine_override_cv.get())
            return MagicMock()

        req = self._make_request(tier="enterprise")
        # Saved preference is explicitly "auto" → client opted out of Turbo Mode
        with patch("api.middleware.engine_pref._get_mode_from_redis", return_value="auto"):
            await engine_preference_middleware(req, capturing_call_next)

        assert captured == [None]  # 'auto' saved → no override → Poincaré

    def test_turbo_mode_tiers_constant(self):
        """_TURBO_MODE_TIERS must contain enterprise and unlimited."""
        from api.middleware.engine_pref import _TURBO_MODE_TIERS
        assert "enterprise" in _TURBO_MODE_TIERS
        assert "unlimited" in _TURBO_MODE_TIERS
        assert "professional" not in _TURBO_MODE_TIERS
        assert "starter" not in _TURBO_MODE_TIERS
