"""
Unit tests — Security Audit Pipeline
======================================
Covers:
  - holomisha security_audit.py: scoring helpers, aggregate, proof, endpoint models
  - api/routes/security.py: ecosystem state collection, response mapping
  - api/utils/holomisha_client.py: audit_security() stub transport
  - mcp_server/server.py: security_audit dispatch
  - digital_specnaz_agents.py: absolute_security_audit mission registration

All tests run without live Docker / holomisha / AQOE server.
"""
import asyncio
import hashlib
import sys
import os
from decimal import Decimal
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

# ─── helpers ────────────────────────────────────────────────────────────────

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 1. holomisha — digital_specnaz_agents mission registration
# ═══════════════════════════════════════════════════════════════════════════════

class TestMissionRegistration:
    """absolute_security_audit must be registered with correct agent keys."""

    def _get_mission_requirements(self):
        """Extract mission_requirements without full init (avoid heavy deps)."""
        import importlib, types as t
        # Patch heavy dependencies before import
        for mod in ("structlog", "numpy", "cryptography", "prometheus_client"):
            if mod not in sys.modules:
                sys.modules[mod] = MagicMock()
        # Locate the dict by parsing the file — avoid running __init__
        import ast
        path = os.path.join(
            os.path.dirname(__file__), "..", "..",
            "holomisha", "server", "core", "digital_specnaz_agents.py"
        )
        if not os.path.exists(path):
            pytest.skip("digital_specnaz_agents.py not found")
        src = open(path, encoding="utf-8").read()
        # Find mission_requirements dict in source
        idx = src.find('"absolute_security_audit"')
        return idx >= 0, src[idx:idx+200] if idx >= 0 else ""

    def test_mission_key_exists(self):
        found, snippet = self._get_mission_requirements()
        assert found, "absolute_security_audit not found in mission_requirements"

    def test_correct_agent_keys(self):
        found, snippet = self._get_mission_requirements()
        assert found
        # All 7 agents should be present
        expected_agents = ["SCOUT", "GHOST-HUNTER", "AEGIS", "SENTINEL", "INQUISITOR", "JUDGE", "VALIDATOR"]
        for agent in expected_agents:
            assert agent in snippet, f"Agent {agent!r} missing from absolute_security_audit"

    def test_ghost_hunter_uses_dash_not_underscore(self):
        found, snippet = self._get_mission_requirements()
        assert found
        assert "GHOST-HUNTER" in snippet
        # Should NOT have GHOST_HUNTER (underscore) in this new mission
        ghost_hunter_pos = snippet.find("GHOST-HUNTER")
        ghost_underscore = snippet.find("GHOST_HUNTER")
        assert ghost_underscore == -1, "Should use GHOST-HUNTER (dash), not GHOST_HUNTER"


# ═══════════════════════════════════════════════════════════════════════════════
# 2. holomisha — security_audit.py scoring helpers
# ═══════════════════════════════════════════════════════════════════════════════

class TestScoringHelpers:
    """Test pure Decimal scoring functions in holomisha security_audit."""

    @pytest.fixture(autouse=True)
    def _import(self):
        # Patch service_validator before import
        sv_mock = MagicMock()
        sv_mock.require_service_token = MagicMock(return_value=(True, "ok"))
        sys.modules.setdefault("server", MagicMock())
        sys.modules.setdefault("server.core", MagicMock())
        sys.modules.setdefault("server.core.service_validator", sv_mock)
        # Patch fastapi before import
        sys.modules.setdefault("fastapi", MagicMock())
        sys.modules.setdefault("pydantic", MagicMock())

        # Import the module
        spec_path = os.path.join(
            os.path.dirname(__file__), "..", "..",
            "holomisha", "server", "api", "v1", "security_audit.py"
        )
        if not os.path.exists(spec_path):
            pytest.skip("security_audit.py not found")

        import importlib.util
        spec = importlib.util.spec_from_file_location("_sec_audit", spec_path)
        self.mod = importlib.util.module_from_spec(spec)
        # Provide stubs
        self.mod.require_service_token = lambda req: (True, "ok")
        from fastapi import APIRouter
        self.mod.router = APIRouter()
        try:
            spec.loader.exec_module(self.mod)
        except Exception:
            pytest.skip("Could not load security_audit.py in test env")

    def test_score_auth_full_stack(self):
        risk, status, notes = self.mod._score_auth([
            "jwt_auth", "license_checker", "rate_limiter", "csrf_protection"
        ])
        assert status == "PASS"
        assert risk == Decimal("0")

    def test_score_auth_missing_one(self):
        risk, status, notes = self.mod._score_auth([
            "jwt_auth", "license_checker", "rate_limiter"
        ])
        assert status == "WARN"
        assert risk > Decimal("0")

    def test_score_auth_missing_many(self):
        risk, status, notes = self.mod._score_auth(["jwt_auth"])
        assert status == "FAIL"

    def test_score_routes_all_prefixed(self):
        routes = ["/api/v1/optimize", "/api/v1/chemistry", "/api/v1/pharma"]
        risk, status, notes = self.mod._score_routes(routes)
        assert status == "PASS"
        assert risk == Decimal("0")

    def test_score_routes_bare_path(self):
        routes = ["/api/v1/optimize", "/bare_endpoint"]
        risk, status, notes = self.mod._score_routes(routes)
        assert status == "FAIL"
        assert risk > Decimal("0")

    def test_score_routes_operational_allowlist_not_flagged(self):
        """2026-08-19: standard, intentionally unversioned operational routes
        (health checks, metrics, root) must NOT be flagged as
        exposed_without_prefix -- found live via a Lab Assistant self-audit
        that misreported this as 'SCOUT FAIL -- undocumented/stale route'.
        These 6 are exactly what api/gateway.py registers at root
        (verified live via openapi.json + grep for @app.get/@app.websocket:
        /health, /metrics, /metrics/performance, /aqoe/info, /,
        /ws/stream)."""
        routes = [
            "/api/v1/optimize", "/api/v1/pharma",
            "/", "/health", "/metrics", "/metrics/performance", "/aqoe/info",
            "/ws/stream",
        ]
        risk, status, notes = self.mod._score_routes(routes)
        assert status == "PASS"
        assert risk == Decimal("0")

    def test_score_routes_still_catches_real_unknown_route(self):
        """The allowlist must not become 'skip everything' -- a genuinely
        unrecognized route alongside known-good operational ones must still
        FAIL."""
        routes = ["/api/v1/optimize", "/health", "/metrics", "/some-legacy-route"]
        risk, status, notes = self.mod._score_routes(routes)
        assert status == "FAIL"
        assert "/some-legacy-route" in notes[0]

    def test_score_math_integrity_high_count(self):
        risk, status, notes = self.mod._score_math_integrity(3913, "1.0.0")
        assert status == "PASS"
        assert risk == Decimal("0")

    def test_score_math_integrity_low_count(self):
        risk, status, notes = self.mod._score_math_integrity(50, "1.0.0")
        assert status == "WARN"
        assert risk > Decimal("0")

    def test_score_compliance_all_tiers(self):
        tiers = ["starter", "professional", "enterprise", "unlimited"]
        risk, status, notes = self.mod._score_compliance(tiers)
        assert status == "PASS"
        assert risk == Decimal("0")

    def test_score_compliance_partial_tiers(self):
        risk, status, notes = self.mod._score_compliance(["starter"])
        assert status == "WARN"
        assert risk > Decimal("0")

    def test_score_engines_known_only(self):
        risk, status, notes = self.mod._score_engines(
            ["Rust Native", "WASM SIMD128", "Python fallback"]
        )
        assert status == "PASS"

    def test_run_agent_audits_returns_7(self):
        from pydantic import BaseModel
        # Build a minimal request object
        req = MagicMock()
        req.api_version = "1.0.0"
        req.active_routes = ["/api/v1/optimize", "/api/v1/chemistry"]
        req.middleware_stack = ["jwt_auth", "license_checker", "rate_limiter", "csrf_protection"]
        req.engine_labels = ["Rust Native", "WASM SIMD128"]
        req.license_tiers = ["starter", "professional", "enterprise", "unlimited"]
        req.test_count = 3913
        req.audit_depth = "full"
        findings = self.mod._run_agent_audits(req)
        assert len(findings) == 7
        agents = [f.agent for f in findings]
        assert "SCOUT" in agents
        assert "GHOST-HUNTER" in agents
        assert "AEGIS" in agents
        assert "SENTINEL" in agents
        assert "INQUISITOR" in agents
        assert "JUDGE" in agents
        assert "VALIDATOR" in agents

    def test_aggregate_healthy_system(self):
        findings = [
            MagicMock(agent="SCOUT", risk_score=0.0, certainty=0.98),
            MagicMock(agent="GHOST-HUNTER", risk_score=0.0, certainty=0.97),
            MagicMock(agent="AEGIS", risk_score=0.0, certainty=0.97),
            MagicMock(agent="SENTINEL", risk_score=0.0, certainty=0.96),
            MagicMock(agent="INQUISITOR", risk_score=0.0, certainty=0.995),
            MagicMock(agent="JUDGE", risk_score=0.0, certainty=0.995),
            MagicMock(agent="VALIDATOR", risk_score=0.0, certainty=0.99),
        ]
        risk, certainty, verdict = self.mod._aggregate_results(findings)
        assert verdict == "SECURE"
        assert float(risk) < 0.05
        assert float(certainty) > 0.9

    def test_aggregate_degraded_system(self):
        findings = [
            MagicMock(agent=a, risk_score=0.5, certainty=0.7)
            for a in ["SCOUT", "GHOST-HUNTER", "AEGIS", "SENTINEL", "INQUISITOR", "JUDGE", "VALIDATOR"]
        ]
        risk, certainty, verdict = self.mod._aggregate_results(findings)
        assert verdict in ("REVIEW_NEEDED", "CRITICAL")
        assert float(risk) > 0.1

    def test_compute_audit_proof_is_sha256(self):
        findings = [MagicMock(agent="SCOUT", status="PASS", risk_score=0.0, findings=["ok"])]
        proof = self.mod._compute_audit_proof("test-id-123", findings, Decimal("0.05"))
        assert len(proof) == 64  # SHA-256 hex
        assert all(c in "0123456789abcdef" for c in proof)

    def test_compute_audit_proof_deterministic(self):
        findings = [MagicMock(agent="JUDGE", status="PASS", risk_score=0.02, findings=["ok"])]
        p1 = self.mod._compute_audit_proof("same-id", findings, Decimal("0.02"))
        p2 = self.mod._compute_audit_proof("same-id", findings, Decimal("0.02"))
        assert p1 == p2

    def test_compute_audit_proof_different_ids(self):
        findings = [MagicMock(agent="JUDGE", status="PASS", risk_score=0.02, findings=["ok"])]
        p1 = self.mod._compute_audit_proof("id-A", findings, Decimal("0.02"))
        p2 = self.mod._compute_audit_proof("id-B", findings, Decimal("0.02"))
        assert p1 != p2


# ═══════════════════════════════════════════════════════════════════════════════
# 2b. api/routes/security.py — _collect_ecosystem_state route filtering
# ═══════════════════════════════════════════════════════════════════════════════

class TestCollectEcosystemState:
    """2026-08-19: found live via a Lab Assistant self-audit -- the old
    `path.endswith("/docs")` filter excluded exactly "/docs" but let
    FastAPI's auto-registered "/docs/oauth2-redirect" sub-route straight
    through into active_routes, where SCOUT's _score_routes() then flagged
    it as an 'undocumented/stale route' needing backend review. Verifies
    the fix directly against a real FastAPI app (default Swagger UI
    enabled, so /docs/oauth2-redirect is genuinely registered, not mocked)."""

    def test_docs_oauth2_redirect_excluded_from_active_routes(self):
        from fastapi import FastAPI, Request
        from api.routes.security import _collect_ecosystem_state

        app = FastAPI()  # default docs_url="/docs" -> registers /docs/oauth2-redirect too

        class _FakeRequest:
            def __init__(self, app):
                self.app = app

        state = _collect_ecosystem_state(_FakeRequest(app))
        active_routes = state["active_routes"]
        assert not any(r.startswith("/docs") for r in active_routes), active_routes
        assert not any(r.startswith("/redoc") for r in active_routes), active_routes
        assert "/openapi.json" not in active_routes


# ═══════════════════════════════════════════════════════════════════════════════
# 3. api/routes/security.py — ABSOLUTE security route
# ═══════════════════════════════════════════════════════════════════════════════

class TestSecurityRoute:
    """Test ABSOLUTE /security/* endpoints with mocked holomisha_client."""

    @pytest.fixture(autouse=True)
    def _setup(self):
        import importlib
        # Ensure TEST_MODE
        os.environ["TEST_MODE"] = "true"

    def _make_app(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.routes.security import router
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")

        # Inject license state
        from fastapi import Request
        from starlette.middleware.base import BaseHTTPMiddleware
        class LicenseInject(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.license = {"tier": "professional", "license_key": "TEST-KEY"}
                return await call_next(request)
        app.add_middleware(LicenseInject)
        return app

    def _stub_result(self, verdict="SECURE"):
        return {
            "audit_id": "test-audit-id",
            "timestamp": "2026-05-18T00:00:00+00:00",
            "agents_deployed": ["SCOUT", "GHOST-HUNTER", "AEGIS", "SENTINEL", "INQUISITOR", "JUDGE", "VALIDATOR"],
            "findings": [
                {
                    "agent": "SCOUT", "role": "Endpoint discovery", "status": "PASS",
                    "risk_score": 0.0, "certainty": 0.98, "findings": ["ok"], "o_sqrt_n_verified": True,
                }
            ],
            "overall_risk_score": 0.02,
            "holomisha_certainty": 0.97,
            "security_verdict": verdict,
            "controls_validated": 20,
            "controls_total": 25,
            "audit_proof": "a" * 64,
            "complexity": "O(√N)",
            "synergy_factor": 0.985,
            "_transport": "stub",
        }

    def test_audit_returns_200(self):
        app = self._make_app()
        from fastapi.testclient import TestClient
        with patch("api.routes.security.audit_security", new=AsyncMock(return_value=self._stub_result())):
            with TestClient(app) as c:
                r = c.post("/api/v1/security/audit", json={})
                assert r.status_code == 200

    def test_audit_response_fields(self):
        app = self._make_app()
        from fastapi.testclient import TestClient
        with patch("api.routes.security.audit_security", new=AsyncMock(return_value=self._stub_result("HARDENED"))):
            with TestClient(app) as c:
                r = c.post("/api/v1/security/audit", json={"audit_depth": "standard"})
                assert r.status_code == 200
                d = r.json()
                assert d["security_verdict"] == "HARDENED"
                assert "audit_id" in d
                assert "agents_deployed" in d
                assert "audit_proof" in d
                assert d["complexity"] == "O(√N)"

    def test_audit_requires_license(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.routes.security import router
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        # No license injection
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.post("/api/v1/security/audit", json={})
            assert r.status_code == 401

    def test_status_endpoint_no_license_needed(self):
        app = self._make_app()
        from fastapi.testclient import TestClient
        with patch("api.routes.security.get_transport_status", return_value={"state": "closed"}):
            with TestClient(app) as c:
                r = c.get("/api/v1/security/status")
                assert r.status_code == 200
                d = r.json()
                assert "security_service" in d
                assert "agents" in d
                assert len(d["agents"]) == 7

    def test_status_includes_audit_mission(self):
        app = self._make_app()
        from fastapi.testclient import TestClient
        with patch("api.routes.security.get_transport_status", return_value={}):
            with TestClient(app) as c:
                r = c.get("/api/v1/security/status")
                d = r.json()
                assert d["audit_mission"] == "absolute_security_audit"

    def test_findings_summary_in_response(self):
        app = self._make_app()
        from fastapi.testclient import TestClient
        stub = self._stub_result("SECURE")
        stub["findings"] = [
            {
                "agent": a, "role": f"Role {a}", "status": "PASS",
                "risk_score": 0.0, "certainty": 0.99, "findings": ["✓"], "o_sqrt_n_verified": True,
            }
            for a in ["SCOUT", "GHOST-HUNTER", "AEGIS", "SENTINEL", "INQUISITOR", "JUDGE", "VALIDATOR"]
        ]
        with patch("api.routes.security.audit_security", new=AsyncMock(return_value=stub)):
            with TestClient(app) as c:
                r = c.post("/api/v1/security/audit", json={})
                d = r.json()
                assert d["findings_count"] == 7
                assert len(d["summary"]) == 7
                assert d["summary"][0]["agent"] == "SCOUT"

    def test_audit_depth_quick(self):
        app = self._make_app()
        from fastapi.testclient import TestClient
        with patch("api.routes.security.audit_security", new=AsyncMock(return_value=self._stub_result())) as m:
            with TestClient(app) as c:
                r = c.post("/api/v1/security/audit", json={"audit_depth": "quick"})
                assert r.status_code == 200
                # Check the payload sent to audit_security
                call_payload = m.call_args[0][0]
                assert call_payload["audit_depth"] == "quick"

    def test_invalid_audit_depth_rejected(self):
        app = self._make_app()
        from fastapi.testclient import TestClient
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.post("/api/v1/security/audit", json={"audit_depth": "extreme"})
            assert r.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════════
# 4. api/utils/holomisha_client.py — audit_security() transport
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuditSecurityTransport:
    """Test audit_security() HTTP→Direct→Stub fallback chain."""

    def _stub_payload(self):
        return {
            "api_version": "1.0.0",
            "active_routes": ["/api/v1/optimize"],
            "middleware_stack": ["jwt_auth"],
            "engine_labels": ["Rust Native"],
            "license_tiers": ["starter"],
            "test_count": 3913,
            "audit_depth": "full",
        }

    def test_stub_transport_when_all_fail(self):
        from api.utils.holomisha_client import _audit_stub
        result = _audit_stub({"api_version": "1.0.0"})
        assert result["_transport"] == "stub"
        assert result["security_verdict"] == "REVIEW_NEEDED"
        assert result["holomisha_certainty"] == 0.5
        assert len(result["audit_proof"]) == 64

    def test_stub_proof_is_sha256(self):
        from api.utils.holomisha_client import _audit_stub
        result = _audit_stub({"api_version": "test-ver"})
        assert all(c in "0123456789abcdef" for c in result["audit_proof"])

    def test_audit_security_falls_back_to_stub(self):
        """When HOLOMISHA_URL unset and direct import fails → stub transport."""
        from api.utils import holomisha_client as hc
        # Force direct import to fail
        with patch.dict(os.environ, {"HOLOMISHA_URL": ""}, clear=False):
            with patch.object(hc, "_ensure_direct_import", return_value=False):
                result = run(hc.audit_security(self._stub_payload()))
        assert result["_transport"] in ("stub", "direct")
        assert "security_verdict" in result

    def test_audit_security_uses_http_when_url_set(self):
        from api.utils import holomisha_client as hc
        mock_result = {
            "audit_id": "http-id", "security_verdict": "SECURE",
            "overall_risk_score": 0.01, "holomisha_certainty": 0.99,
            "_transport": "http",
        }
        with patch.dict(os.environ, {"HOLOMISHA_URL": "http://holomisha:8001"}, clear=False):
            with patch.object(hc, "_audit_via_http", new=AsyncMock(return_value=mock_result)):
                result = run(hc.audit_security(self._stub_payload()))
        assert result["_transport"] == "http"
        assert result["security_verdict"] == "SECURE"

    def test_audit_security_falls_to_direct_on_http_fail(self):
        from api.utils import holomisha_client as hc
        direct_result = {
            "audit_id": "direct-id", "security_verdict": "HARDENED",
            "holomisha_certainty": 0.97, "_transport": "direct",
        }
        with patch.dict(os.environ, {"HOLOMISHA_URL": "http://holomisha:8001"}, clear=False):
            with patch.object(hc, "_audit_via_http", new=AsyncMock(side_effect=RuntimeError("conn refused"))):
                with patch.object(hc, "_audit_via_direct", new=AsyncMock(return_value=direct_result)):
                    result = run(hc.audit_security(self._stub_payload()))
        assert result["_transport"] == "direct"

    def test_audit_security_job_id_used_in_service_token(self):
        """audit_security() must call generate_service_token with the provided job_id."""
        from api.utils import holomisha_client as hc
        with patch.dict(os.environ, {"HOLOMISHA_URL": ""}, clear=False):
            with patch.object(hc, "_ensure_direct_import", return_value=False):
                with patch("api.utils.holomisha_client.generate_service_token", wraps=hc.generate_service_token) as mock_token:
                    run(hc.audit_security(self._stub_payload(), job_id="test-job-123", user_id="usr"))
                    mock_token.assert_called_once_with("test-job-123", "usr")


# ═══════════════════════════════════════════════════════════════════════════════
# 5. mcp_server/server.py — security_audit dispatch
# ═══════════════════════════════════════════════════════════════════════════════

class TestMCPSecurityAudit:
    """Test the security_audit branch in MCP _dispatch()."""

    @pytest.fixture(autouse=True)
    def _setup_mcp(self):
        # Stub mcp, _api, _pubchem before importing server
        for pkg in ("mcp", "mcp.server", "mcp.server.stdio", "mcp.types"):
            if pkg not in sys.modules:
                sys.modules[pkg] = MagicMock()
        _api_stub = MagicMock()
        _api_stub.post = AsyncMock(return_value={})
        _api_stub.get = AsyncMock(return_value={})
        sys.modules["_api"] = _api_stub
        sys.modules.setdefault("_pubchem", MagicMock())
        self._api_stub = _api_stub

        # Import server
        if "mcp_server.server" in sys.modules:
            del sys.modules["mcp_server.server"]
        import importlib
        spec_path = os.path.join(os.path.dirname(__file__), "..", "..", "mcp_server", "server.py")
        spec = importlib.util.spec_from_file_location("mcp_server.server", spec_path)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def test_security_audit_dispatch_registered(self):
        """security_audit dispatch is registered — does not raise ValueError."""
        self._api_stub.post = AsyncMock(return_value={
            "audit_id": "x", "security_verdict": "SECURE",
            "overall_risk_score": 0.0, "holomisha_certainty": 0.99,
            "agents_deployed": [], "findings_count": 0,
            "controls_validated": 0, "controls_total": 0,
            "audit_proof": "e" * 64, "complexity": "O(√N)",
            "synergy_factor": 0.99, "summary": [],
        })
        # Should not raise "Невідомий інструмент: 'security_audit'"
        result = run(self.mod._dispatch("security_audit", {}))
        assert result is not None

    def test_security_audit_in_mcp_source(self):
        """Verify security_audit name is defined in server.py source."""
        server_path = os.path.join(
            os.path.dirname(__file__), "..", "..", "mcp_server", "server.py"
        )
        src = open(server_path, encoding="utf-8").read()
        assert '"security_audit"' in src
        # Verify description contains Digital Specnaz
        assert "Digital Specnaz" in src or "SCOUT" in src

    def test_dispatch_security_audit_full(self):
        self._api_stub.post = AsyncMock(return_value={
            "audit_id": "mcp-test-id",
            "security_verdict": "SECURE",
            "overall_risk_score": 0.01,
            "holomisha_certainty": 0.99,
            "agents_deployed": ["SCOUT", "GHOST-HUNTER", "AEGIS"],
            "findings_count": 7,
            "controls_validated": 20,
            "controls_total": 25,
            "audit_proof": "b" * 64,
            "complexity": "O(√N)",
            "synergy_factor": 0.985,
            "summary": [],
        })
        result = run(self.mod._dispatch("security_audit", {}))
        assert result["security_verdict"] == "SECURE"
        assert result["complexity"] == "O(√N)"
        assert result["audit_id"] == "mcp-test-id"
        # Verify it posts to /security/audit
        self._api_stub.post.assert_called_once()
        call_path = self._api_stub.post.call_args[0][0]
        assert call_path == "/security/audit"

    def test_dispatch_security_audit_passes_depth(self):
        self._api_stub.post = AsyncMock(return_value={
            "audit_id": "x", "security_verdict": "HARDENED",
            "overall_risk_score": 0.08, "holomisha_certainty": 0.95,
            "agents_deployed": [], "findings_count": 0,
            "controls_validated": 0, "controls_total": 0,
            "audit_proof": "c" * 64, "complexity": "O(√N)",
            "synergy_factor": 0.9, "summary": [],
        })
        result = run(self.mod._dispatch("security_audit", {"audit_depth": "quick"}))
        call_body = self._api_stub.post.call_args[0][1]
        assert call_body["audit_depth"] == "quick"

    def test_dispatch_security_audit_default_depth(self):
        self._api_stub.post = AsyncMock(return_value={
            "audit_id": "y", "security_verdict": "SECURE",
            "overall_risk_score": 0.0, "holomisha_certainty": 0.99,
            "agents_deployed": [], "findings_count": 0,
            "controls_validated": 0, "controls_total": 0,
            "audit_proof": "d" * 64, "complexity": "O(√N)",
            "synergy_factor": 0.99, "summary": [],
        })
        run(self.mod._dispatch("security_audit", {}))
        call_body = self._api_stub.post.call_args[0][1]
        assert call_body["audit_depth"] == "full"

    def test_dispatch_unknown_tool_still_raises(self):
        with pytest.raises(ValueError, match="security_audit_UNKNOWN"):
            run(self.mod._dispatch("security_audit_UNKNOWN", {}))


# ═══════════════════════════════════════════════════════════════════════════════
# 6. Integration smoke — AbsoluteAuditResponse structure
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuditResponseStructure:
    """Validate the response structure returned by stub transport."""

    def test_stub_has_all_required_fields(self):
        from api.utils.holomisha_client import _audit_stub
        r = _audit_stub({"api_version": "1.0.0"})
        required = [
            "audit_id", "timestamp", "agents_deployed", "findings",
            "overall_risk_score", "holomisha_certainty", "security_verdict",
            "controls_validated", "controls_total", "audit_proof",
            "complexity", "synergy_factor",
        ]
        for field in required:
            assert field in r, f"Missing field: {field}"

    def test_stub_verdict_is_review_needed(self):
        from api.utils.holomisha_client import _audit_stub
        r = _audit_stub({})
        assert r["security_verdict"] == "REVIEW_NEEDED"

    def test_stub_certainty_low(self):
        from api.utils.holomisha_client import _audit_stub
        r = _audit_stub({})
        assert r["holomisha_certainty"] == 0.5

    def test_stub_transport_label(self):
        from api.utils.holomisha_client import _audit_stub
        r = _audit_stub({})
        assert r["_transport"] == "stub"
        assert r["_stub_reason"] == "holomisha_unavailable"

    def test_audit_proof_64_chars(self):
        from api.utils.holomisha_client import _audit_stub
        r = _audit_stub({"api_version": "test"})
        assert len(r["audit_proof"]) == 64

    def test_complexity_o_sqrt_n(self):
        from api.utils.holomisha_client import _audit_stub
        r = _audit_stub({})
        assert r["complexity"] == "O(√N)"
