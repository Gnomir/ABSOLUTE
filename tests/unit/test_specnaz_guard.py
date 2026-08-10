"""
tests/unit/test_specnaz_guard.py
==================================

Session 55: SpecnazGuard Security Configuration

60 unit tests covering:
  TestThreatScoring        (12) — _score_threat() inline scoring
  TestMiddlewareDispatch   (10) — thresholds, headers, non-blocking
  TestCoalitionClient      (10) — activate_guard_coalition transport waterfall
  TestCoalitionGuardEndpoint (12) — holomisha coalition_guard.py logic
  TestSecurityRouteExtension (10) — GET /coalition/status + POST /activate
  TestGatewayRegistration   (6) — import checks + config constants
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import unittest
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ── Event-loop helper (matches test_security_audit.py pattern) ────────────────

def run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ── Minimal FastAPI request mock ──────────────────────────────────────────────

class _MockRequest:
    def __init__(
        self,
        path: str = "/api/v1/optimize",
        query: str = "",
        ua: str = "Mozilla/5.0",
        accept: str = "application/json",
        headers: Dict[str, str] | None = None,
    ):
        self.url = MagicMock()
        self.url.path = path
        self.url.query = query
        self.headers = {
            "user-agent": ua,
            **({"accept": accept} if accept else {}),
            **(headers or {}),
        }
        self.client = MagicMock()
        self.client.host = "127.0.0.1"
        self.state = MagicMock()
        self.app = MagicMock()
        # FastAPI-compatible query_params (dict-like from raw query string)
        from urllib.parse import parse_qs
        parsed = parse_qs(query, keep_blank_values=True)
        self.query_params = {k: v[0] for k, v in parsed.items()}


# =============================================================================
# 1. TestThreatScoring
# =============================================================================

class TestThreatScoring:
    """_score_threat() pure inline scoring — 12 tests."""

    @pytest.fixture(autouse=True)
    def _import(self):
        os.environ["TEST_MODE"] = "true"
        from api.middleware.specnaz_guard import _score_threat
        self.score = _score_threat

    def test_clean_request_scores_zero(self):
        req = _MockRequest(path="/api/v1/optimize", query="")
        assert self.score(req) == 0.0

    def test_path_traversal_detected(self):
        req = _MockRequest(path="/api/v1/../etc/passwd")
        assert self.score(req) >= 0.6

    def test_path_traversal_percent_encoded(self):
        req = _MockRequest(path="/api/v1/..%2fetc%2fpasswd")
        assert self.score(req) >= 0.6

    def test_sql_union_select_in_query(self):
        req = _MockRequest(query="id=1 union select * from users")
        assert self.score(req) >= 0.5

    def test_sql_or_1_eq_1_in_query(self):
        req = _MockRequest(query="name=' or 1=1--")
        assert self.score(req) >= 0.5

    def test_xss_script_tag_in_query(self):
        req = _MockRequest(query="name=<script>alert(1)</script>")
        assert self.score(req) >= 0.4

    def test_xss_javascript_protocol(self):
        req = _MockRequest(query="url=javascript:alert(1)")
        assert self.score(req) >= 0.4

    def test_malicious_ua_sqlmap(self):
        req = _MockRequest(ua="sqlmap/1.7.6#stable")
        assert self.score(req) >= 0.8

    def test_malicious_ua_nikto(self):
        req = _MockRequest(ua="nikto/2.1.6")
        assert self.score(req) >= 0.8

    def test_missing_accept_adds_small_score(self):
        req = _MockRequest(accept="")
        s = self.score(req)
        assert s == pytest.approx(0.1, abs=0.01)

    def test_multiple_threats_capped_at_1(self):
        req = _MockRequest(
            path="/../../etc/passwd",
            query="union select * from users",
            ua="sqlmap/1.7",
            accept="",
        )
        assert self.score(req) == 1.0

    def test_score_is_pure_no_side_effects(self):
        req = _MockRequest(path="/api/v1/pharma")
        s1 = self.score(req)
        s2 = self.score(req)
        assert s1 == s2 == 0.0


# =============================================================================
# 2. TestMiddlewareDispatch
# =============================================================================

class TestMiddlewareDispatch:
    """SpecnazGuardMiddleware threshold + header logic — 10 tests."""

    @pytest.fixture(autouse=True)
    def _setup(self):
        os.environ["TEST_MODE"] = "true"
        os.environ["SPECNAZ_GUARD_ENABLED"] = "true"

    def _make_middleware(self):
        # Re-import with TEST_MODE=true so dispatch is disabled
        import importlib
        import api.middleware.specnaz_guard as m
        importlib.reload(m)
        return m.SpecnazGuardMiddleware(), m

    def test_clean_request_passes_through(self):
        mw, mod = self._make_middleware()
        mock_resp = MagicMock()
        mock_resp.headers = {}
        call_next = AsyncMock(return_value=mock_resp)
        req = _MockRequest()
        resp = run(mw(req, call_next))
        call_next.assert_awaited_once()

    def test_skip_health_path(self):
        mw, mod = self._make_middleware()
        mock_resp = MagicMock()
        mock_resp.headers = {}
        call_next = AsyncMock(return_value=mock_resp)
        req = _MockRequest(path="/health")
        run(mw(req, call_next))
        call_next.assert_awaited_once()

    def test_skip_metrics_path(self):
        mw, mod = self._make_middleware()
        mock_resp = MagicMock()
        mock_resp.headers = {}
        call_next = AsyncMock(return_value=mock_resp)
        req = _MockRequest(path="/metrics")
        run(mw(req, call_next))
        call_next.assert_awaited_once()

    def test_high_score_adds_threat_header(self):
        import importlib
        import api.middleware.specnaz_guard as m
        importlib.reload(m)
        mw = m.SpecnazGuardMiddleware()

        mock_resp = MagicMock()
        mock_resp.headers = {}
        call_next = AsyncMock(return_value=mock_resp)
        req = _MockRequest(ua="sqlmap/1.7", accept="")

        run(mw(req, call_next))
        # score = 0.8 (sqlmap) + 0.1 (no accept) = 0.9 ≥ THRESHOLD_SINGULARITY
        assert "X-Specnaz-Threat-Score" in mock_resp.headers

    def test_low_score_no_threat_header(self):
        import importlib
        import api.middleware.specnaz_guard as m
        importlib.reload(m)
        mw = m.SpecnazGuardMiddleware()

        mock_resp = MagicMock()
        mock_resp.headers = {}
        call_next = AsyncMock(return_value=mock_resp)
        req = _MockRequest()  # clean request
        run(mw(req, call_next))
        assert "X-Specnaz-Threat-Score" not in mock_resp.headers

    def test_threshold_guardian_is_0_5(self):
        from api.middleware.specnaz_guard import THRESHOLD_GUARDIAN
        assert THRESHOLD_GUARDIAN == pytest.approx(0.5)

    def test_threshold_singularity_is_0_8(self):
        from api.middleware.specnaz_guard import THRESHOLD_SINGULARITY
        assert THRESHOLD_SINGULARITY == pytest.approx(0.8)

    def test_response_always_returned(self):
        """Middleware never drops the response."""
        mw, mod = self._make_middleware()
        sentinel = object()
        mock_resp = MagicMock()
        mock_resp.headers = {}
        call_next = AsyncMock(return_value=mock_resp)
        req = _MockRequest(ua="sqlmap/1.7")
        resp = run(mw(req, call_next))
        assert resp is mock_resp

    def test_disabled_guard_passes_through(self):
        os.environ["SPECNAZ_GUARD_ENABLED"] = "false"
        import importlib
        import api.middleware.specnaz_guard as m
        importlib.reload(m)
        mw = m.SpecnazGuardMiddleware()
        os.environ["SPECNAZ_GUARD_ENABLED"] = "true"

        mock_resp = MagicMock()
        mock_resp.headers = {}
        call_next = AsyncMock(return_value=mock_resp)
        req = _MockRequest(ua="sqlmap/1.7")
        run(mw(req, call_next))
        # header NOT added because middleware is disabled
        assert "X-Specnaz-Threat-Score" not in mock_resp.headers

    def test_specnaz_guard_singleton_exists(self):
        from api.middleware.specnaz_guard import specnaz_guard, SpecnazGuardMiddleware
        assert isinstance(specnaz_guard, SpecnazGuardMiddleware)


# =============================================================================
# 3. TestCoalitionClient
# =============================================================================

class TestCoalitionClient:
    """activate_guard_coalition transport waterfall — 10 tests."""

    @pytest.fixture(autouse=True)
    def _env(self):
        os.environ["TEST_MODE"] = "true"
        # Ensure no HOLOMISHA_URL so HTTP mode is skipped
        old = os.environ.pop("HOLOMISHA_URL", None)
        yield
        if old is not None:
            os.environ["HOLOMISHA_URL"] = old

    def _stub_result(self, alliance="GUARDIAN_SITE"):
        from api.utils.holomisha_client import _guard_stub
        return _guard_stub({"alliance": alliance, "threat_score": 0.5})

    def test_stub_returns_dict(self):
        result = self._stub_result()
        assert isinstance(result, dict)

    def test_stub_alliance_field(self):
        result = self._stub_result("SINGULARITY_GUARD")
        assert result["alliance"] == "SINGULARITY_GUARD"

    def test_stub_transport_field(self):
        result = self._stub_result()
        assert result["_transport"] == "stub"

    def test_stub_stub_reason(self):
        result = self._stub_result()
        assert result["_stub_reason"] == "holomisha_unavailable"

    def test_stub_proof_is_sha256(self):
        result = self._stub_result()
        assert len(result["proof"]) == 64
        int(result["proof"], 16)  # valid hex

    def test_stub_certainty_is_0_5(self):
        result = self._stub_result()
        assert result["certainty"] == pytest.approx(0.5)

    def test_stub_success_is_false(self):
        result = self._stub_result()
        assert result["success"] is False

    def test_stub_required_fields_present(self):
        result = self._stub_result()
        for field in ("guard_id", "alliance", "agents_deployed", "threat_score",
                      "risk_score", "certainty", "actions_taken", "proof",
                      "complexity", "duration_ms", "success"):
            assert field in result, f"Missing field: {field}"

    def test_activate_guard_falls_back_to_stub(self):
        """When both HTTP and direct fail, stub is returned."""
        from api.utils.holomisha_client import activate_guard_coalition

        with patch("api.utils.holomisha_client._guard_via_http",
                   AsyncMock(side_effect=RuntimeError("no http"))), \
             patch("api.utils.holomisha_client._guard_via_direct",
                   AsyncMock(side_effect=RuntimeError("no direct"))):
            result = run(activate_guard_coalition({
                "alliance": "GUARDIAN_SITE",
                "threat_score": 0.6,
            }))
        assert result["_transport"] == "stub"

    def test_activate_guard_uses_direct_when_available(self):
        """Direct mode is used when HTTP is unavailable."""
        from api.utils.holomisha_client import activate_guard_coalition

        direct_result = {
            "guard_id": "test-id",
            "alliance": "GUARDIAN_SITE",
            "agents_deployed": ["SENTINEL"],
            "threat_score": 0.6,
            "risk_score": 0.77,
            "certainty": 0.95,
            "actions_taken": [],
            "proof": "a" * 64,
            "complexity": "O(√N)",
            "duration_ms": 1.0,
            "success": True,
            "_transport": "direct",
        }
        with patch("api.utils.holomisha_client._guard_via_direct",
                   AsyncMock(return_value=direct_result)):
            result = run(activate_guard_coalition({
                "alliance": "GUARDIAN_SITE",
                "threat_score": 0.6,
            }))
        assert result["_transport"] == "direct"


# =============================================================================
# 4. TestCoalitionGuardEndpoint
# =============================================================================

class TestCoalitionGuardEndpoint:
    """holomisha coalition_guard.py core logic — 12 tests."""

    @pytest.fixture(autouse=True)
    def _load_module(self):
        """Load coalition_guard.py directly via spec_from_file_location.

        Bypasses holomisha.server.api.__init__ → verify_amplitude chain
        that needs server.core.service_validator (only available inside
        the holomisha virtualenv).  coalition_guard.py itself only imports
        fastapi + pydantic at module level; CoalitionOrchestrator is a
        lazy import inside run_guard_activation(), so we patch it in sys.modules.
        """
        import importlib.util

        # Lazy import of CoalitionOrchestrator inside run_guard_activation() →
        # patch server.core.coalition_orchestrator before calling the function.
        mock_result = MagicMock()
        mock_result.success = True
        mock_result.passport = MagicMock()
        mock_result.passport.certainty = 1.0

        self.mock_orch_class = MagicMock()
        self.mock_orch_class.return_value.execute_alliance.return_value = mock_result

        mod_path = os.path.join(
            os.path.dirname(__file__), "..", "..",
            "holomisha", "server", "api", "v1", "coalition_guard.py",
        )
        if not os.path.exists(mod_path):
            pytest.skip("coalition_guard.py not found")

        with patch.dict(sys.modules, {
            "server.core.coalition_orchestrator": MagicMock(
                CoalitionOrchestrator=self.mock_orch_class
            ),
        }):
            spec = importlib.util.spec_from_file_location("_coalition_guard", mod_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.mod = mod
            yield

    def test_guardian_site_is_valid_alliance(self):
        assert "GUARDIAN_SITE" in self.mod._GUARD_ALLIANCES

    def test_singularity_guard_is_valid_alliance(self):
        assert "SINGULARITY_GUARD" in self.mod._GUARD_ALLIANCES

    def test_run_guard_activation_returns_dict(self):
        result = run(self.mod.run_guard_activation({
            "alliance": "GUARDIAN_SITE",
            "threat_score": 0.6,
            "request_path": "/api/v1/test",
            "client_ip": "10.0.0.1",
        }))
        assert isinstance(result, dict)

    def test_result_has_guard_id(self):
        result = run(self.mod.run_guard_activation({"alliance": "GUARDIAN_SITE", "threat_score": 0.6}))
        assert "guard_id" in result
        assert len(result["guard_id"]) > 0

    def test_result_agents_not_empty(self):
        result = run(self.mod.run_guard_activation({"alliance": "GUARDIAN_SITE", "threat_score": 0.6}))
        assert len(result["agents_deployed"]) > 0

    def test_result_proof_is_sha256(self):
        result = run(self.mod.run_guard_activation({"alliance": "GUARDIAN_SITE", "threat_score": 0.6}))
        assert len(result["proof"]) == 64
        int(result["proof"], 16)  # valid hex

    def test_result_complexity_sqrt_n(self):
        result = run(self.mod.run_guard_activation({"alliance": "GUARDIAN_SITE", "threat_score": 0.5}))
        assert result["complexity"] == "O(√N)"

    def test_risk_score_sqrt_of_threat(self):
        import math
        risk = self.mod._threat_to_risk(0.64)
        assert risk == pytest.approx(math.sqrt(0.64), abs=1e-6)

    def test_risk_zero_threat_zero_risk(self):
        assert self.mod._threat_to_risk(0.0) == pytest.approx(0.0)

    def test_risk_full_threat_full_risk(self):
        assert self.mod._threat_to_risk(1.0) == pytest.approx(1.0)

    def test_proof_is_deterministic(self):
        p1 = self.mod._compute_proof("id-001", "GUARDIAN_SITE", 0.6, ["SENTINEL", "AEGIS"])
        p2 = self.mod._compute_proof("id-001", "GUARDIAN_SITE", 0.6, ["SENTINEL", "AEGIS"])
        assert p1 == p2

    def test_unknown_alliance_raises(self):
        with pytest.raises(ValueError, match="Unknown alliance"):
            run(self.mod.run_guard_activation({"alliance": "INVALID", "threat_score": 0.5}))


# =============================================================================
# 5. TestSecurityRouteExtension
# =============================================================================

class TestSecurityRouteExtension:
    """GET /coalition/status + POST /activate — 10 tests."""

    @pytest.fixture(autouse=True)
    def _app(self):
        os.environ["TEST_MODE"] = "true"
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        # Patch dependencies before importing the route
        with patch("api.utils.holomisha_client.activate_guard_coalition",
                   AsyncMock(return_value={
                       "guard_id": "test-guard-001",
                       "alliance": "GUARDIAN_SITE",
                       "agents_deployed": ["SENTINEL", "AEGIS"],
                       "risk_score": 0.77,
                       "certainty": 0.95,
                       "proof": "a" * 64,
                       "_transport": "stub",
                   })):
            app = FastAPI()
            from api.routes.security import router
            app.include_router(router, prefix="/api/v1")
            self.client = TestClient(app, raise_server_exceptions=False)
            yield

    def test_coalition_status_endpoint_exists(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        assert resp.status_code == 200

    def test_coalition_status_returns_alliances(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        data = resp.json()
        assert "alliances" in data
        assert "GUARDIAN_SITE" in data["alliances"]
        assert "SINGULARITY_GUARD" in data["alliances"]

    def test_coalition_status_no_license_required(self):
        # No auth headers needed
        resp = self.client.get("/api/v1/security/coalition/status")
        assert resp.status_code != 401

    def test_coalition_status_threshold_values(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        data = resp.json()
        assert data["alliances"]["GUARDIAN_SITE"]["threshold"] == pytest.approx(0.5)
        assert data["alliances"]["SINGULARITY_GUARD"]["threshold"] == pytest.approx(0.8)

    def test_coalition_status_complexity(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        data = resp.json()
        assert data["complexity"] == "O(√N)"

    def test_coalition_status_threat_patterns(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        data = resp.json()
        assert "threat_patterns" in data

    def test_coalition_activate_requires_auth(self):
        resp = self.client.post(
            "/api/v1/security/coalition/activate",
            json={"alliance": "GUARDIAN_SITE", "reason": "test"},
        )
        # Should fail with 401 (no Bearer token)
        assert resp.status_code in (401, 403)

    def test_coalition_status_specnaz_guard_field(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        data = resp.json()
        assert "specnaz_guard" in data

    def test_coalition_status_guardian_site_agents(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        data = resp.json()
        agents = data["alliances"]["GUARDIAN_SITE"]["agents"]
        assert "SENTINEL" in agents
        assert "AEGIS" in agents

    def test_coalition_status_recent_activations_field(self):
        resp = self.client.get("/api/v1/security/coalition/status")
        data = resp.json()
        assert "recent_activations" in data
        assert isinstance(data["recent_activations"], list)


# =============================================================================
# 6. TestGatewayRegistration
# =============================================================================

class TestGatewayRegistration:
    """Module import + configuration checks — 6 tests."""

    def test_middleware_module_importable(self):
        import importlib
        mod = importlib.import_module("api.middleware.specnaz_guard")
        assert mod is not None

    def test_specnaz_guard_class_exists(self):
        from api.middleware.specnaz_guard import SpecnazGuardMiddleware
        assert callable(SpecnazGuardMiddleware)

    def test_score_threat_function_exists(self):
        from api.middleware.specnaz_guard import _score_threat
        assert callable(_score_threat)

    def test_dispatch_coalition_function_exists(self):
        from api.middleware.specnaz_guard import _dispatch_coalition
        assert callable(_dispatch_coalition)

    def test_threshold_constants_defined(self):
        from api.middleware.specnaz_guard import THRESHOLD_GUARDIAN, THRESHOLD_SINGULARITY
        assert 0 < THRESHOLD_GUARDIAN < THRESHOLD_SINGULARITY < 1.0

    def test_activate_guard_coalition_importable(self):
        from api.utils.holomisha_client import activate_guard_coalition
        assert callable(activate_guard_coalition)


# =============================================================================
# 7. TestAutoTighten — repeated-attack -> Smith->Exorcist->Apply loop
# (2026-08-10) — the live wiring behind "агенти... якщо виявлять уязвимість
# створять латку, і все це на льоту": _maybe_auto_tighten() is what
# SpecnazGuardMiddleware._dispatch_coalition() actually calls per detected
# threat. Config-write side effects are mocked (apply_approved_patches) so
# these tests exercise only the pure trigger/counting logic, not PostgreSQL.
# =============================================================================

class TestAutoTighten:

    @pytest.fixture(autouse=True)
    def _reset_tracker(self):
        """_recent_threats is a module-level BoundedDict — must not leak
        state between tests."""
        from api.middleware import specnaz_guard as sg
        sg._recent_threats.clear()
        yield
        sg._recent_threats.clear()

    def test_does_not_fire_below_trigger_count(self):
        from api.middleware.specnaz_guard import _maybe_auto_tighten
        with patch("api.utils.specnaz_patch_applicator.apply_approved_patches", new=AsyncMock(return_value=[])):
            r1 = run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.1", "HIGH"))
            r2 = run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.1", "HIGH"))
        assert r1 is None
        assert r2 is None

    def test_fires_exactly_at_trigger_count(self):
        from api.middleware.specnaz_guard import _maybe_auto_tighten
        mock_apply = AsyncMock(return_value=[{"status": "APPLIED"}])
        with patch("api.utils.specnaz_patch_applicator.apply_approved_patches", mock_apply):
            run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.2", "HIGH"))
            run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.2", "HIGH"))
            r3 = run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.2", "HIGH"))
        assert r3 is not None
        assert r3["applied"] == [{"status": "APPLIED"}]
        mock_apply.assert_awaited_once()

    def test_resets_counter_after_firing(self):
        from api.middleware.specnaz_guard import _maybe_auto_tighten
        mock_apply = AsyncMock(return_value=[{"status": "APPLIED"}])
        with patch("api.utils.specnaz_patch_applicator.apply_approved_patches", mock_apply):
            run(_maybe_auto_tighten("XSS_ATTACK", "203.0.113.3", "HIGH"))
            run(_maybe_auto_tighten("XSS_ATTACK", "203.0.113.3", "HIGH"))
            run(_maybe_auto_tighten("XSS_ATTACK", "203.0.113.3", "HIGH"))  # fires
            r4 = run(_maybe_auto_tighten("XSS_ATTACK", "203.0.113.3", "HIGH"))  # back to count=1
        assert r4 is None
        assert mock_apply.await_count == 1

    def test_disabled_via_config_never_fires(self):
        from api.middleware.specnaz_guard import _maybe_auto_tighten
        from api.db.config_manager import config_manager
        mock_apply = AsyncMock(return_value=[{"status": "APPLIED"}])
        with patch("api.utils.specnaz_patch_applicator.apply_approved_patches", mock_apply), \
             patch.object(config_manager, "get_bool", return_value=False):
            for _ in range(5):
                r = run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.4", "HIGH"))
        assert r is None
        mock_apply.assert_not_awaited()

    def test_critical_severity_targets_singularity_key(self):
        from api.middleware.specnaz_guard import _maybe_auto_tighten
        captured: Dict[str, Any] = {}

        async def _capture(smith_result, exorcist_result):
            captured["target"] = smith_result["patches"][0]["target"] if smith_result["patches"] else None
            return [{"status": "APPLIED"}]

        with patch("api.utils.specnaz_patch_applicator.apply_approved_patches", new=_capture):
            for _ in range(3):
                run(_maybe_auto_tighten("CRITICAL_THREAT", "203.0.113.5", "CRITICAL"))
        assert captured["target"] == "specnaz.threshold_singularity"

    def test_independent_ips_tracked_separately(self):
        from api.middleware.specnaz_guard import _maybe_auto_tighten
        mock_apply = AsyncMock(return_value=[{"status": "APPLIED"}])
        with patch("api.utils.specnaz_patch_applicator.apply_approved_patches", mock_apply):
            run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.6", "HIGH"))
            run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.7", "HIGH"))
            r = run(_maybe_auto_tighten("SQL_INJECTION", "203.0.113.6", "HIGH"))
        assert r is None  # only 2 events for .6, not yet at trigger=3
        mock_apply.assert_not_awaited()
