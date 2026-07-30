"""
Unit tests — Open AQOE Developer Platform: Sandbox Mode

Tests:
  1.  _is_sandbox_key — aqoe_test_* → True
  2.  _is_sandbox_key — aqoe_live_* → False
  3.  _is_sandbox_key — empty string → False
  4.  _is_sandbox_key — partial prefix → False
  5.  GET /developer/sandbox/responses — returns 200
  6.  GET /developer/sandbox/responses — is public (no auth)
  7.  GET /developer/sandbox/responses — has catalog list
  8.  GET /developer/sandbox/responses — total matches catalog length
  9.  GET /developer/sandbox/responses — each entry has required keys
  10. GET /developer/sandbox/responses — compute_amplitude entry present
  11. GET /developer/sandbox/info — returns 200
  12. GET /developer/sandbox/info — requires developer key
  13. GET /developer/sandbox/info — has environment=sandbox
  14. GET /developer/sandbox/info — has engines list
  15. GET /developer/sandbox/info — has note about no credits
  16. POST /developer/sandbox/compute — returns 200
  17. POST /developer/sandbox/compute — sandbox=True in response
  18. POST /developer/sandbox/compute — has results list
  19. POST /developer/sandbox/compute — rejects invalid target > 1
  20. POST /developer/sandbox/run — returns 200 for valid slug
  21. POST /developer/sandbox/run — response contains slug
  22. POST /developer/sandbox/run — response.sandbox=True
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

_DEV_KEY_STATE = {
    "developer_key_id": "test-key-123",
    "developer_tier":   "developer",
}

_REQUIRED_CATALOG_KEYS = {"slug", "endpoint", "category", "description", "example_input", "mock_response"}


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: {"user_id": "sb_user", "sub": "sb_user", "role": "user"}

    # Inject developer key state via middleware bypass
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.requests import Request as StarRequest

    class _InjectDevKey(BaseHTTPMiddleware):
        async def dispatch(self, request: StarRequest, call_next):
            request.state.developer_key_id = _DEV_KEY_STATE["developer_key_id"]
            request.state.developer_tier   = _DEV_KEY_STATE["developer_tier"]
            return await call_next(request)

    _app.add_middleware(_InjectDevKey)
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


# ── _is_sandbox_key helper ────────────────────────────────────────────────────

class TestIsSandboxKey:
    def test_test_prefix_is_sandbox(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _is_sandbox_key
        assert _is_sandbox_key("aqoe_test_abc123def456") is True

    def test_live_prefix_not_sandbox(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _is_sandbox_key
        assert _is_sandbox_key("aqoe_live_abc123def456") is False

    def test_empty_string_not_sandbox(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _is_sandbox_key
        assert _is_sandbox_key("") is False

    def test_partial_prefix_not_sandbox(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _is_sandbox_key
        assert _is_sandbox_key("aqoe_") is False


# ── GET /developer/sandbox/responses ─────────────────────────────────────────

class TestSandboxResponses:
    def test_returns_200(self, unauthed_client):
        assert unauthed_client.get("/api/v1/developer/sandbox/responses").status_code == 200

    def test_is_public_no_auth(self, unauthed_client):
        data = unauthed_client.get("/api/v1/developer/sandbox/responses").json()
        assert "catalog" in data

    def test_has_catalog_list(self, unauthed_client):
        data = unauthed_client.get("/api/v1/developer/sandbox/responses").json()
        assert isinstance(data["catalog"], list)

    def test_total_matches_catalog_length(self, unauthed_client):
        data = unauthed_client.get("/api/v1/developer/sandbox/responses").json()
        assert data["total"] == len(data["catalog"])

    def test_each_entry_has_required_keys(self, unauthed_client):
        data = unauthed_client.get("/api/v1/developer/sandbox/responses").json()
        assert len(data["catalog"]) > 0
        for entry in data["catalog"]:
            assert _REQUIRED_CATALOG_KEYS <= set(entry.keys())

    def test_compute_amplitude_entry_present(self, unauthed_client):
        data = unauthed_client.get("/api/v1/developer/sandbox/responses").json()
        slugs = [e["slug"] for e in data["catalog"]]
        assert "compute_amplitude" in slugs


# ── GET /developer/sandbox/info ───────────────────────────────────────────────

class TestSandboxInfo:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/sandbox/info").status_code == 200

    def test_requires_developer_key(self, unauthed_client):
        # no dev key state injected → 401
        assert unauthed_client.get("/api/v1/developer/sandbox/info").status_code == 401

    def test_has_environment_sandbox(self, client):
        data = client.get("/api/v1/developer/sandbox/info").json()
        assert data["environment"] == "sandbox"

    def test_has_engines_list(self, client):
        data = client.get("/api/v1/developer/sandbox/info").json()
        assert isinstance(data["engines"], list)
        assert len(data["engines"]) > 0

    def test_has_note_about_credits(self, client):
        data = client.get("/api/v1/developer/sandbox/info").json()
        assert "credit" in data["note"].lower() or "credit" in data.get("description", "").lower()


# ── POST /developer/sandbox/compute ──────────────────────────────────────────

class TestSandboxCompute:
    def test_returns_200(self, client):
        resp = client.post("/api/v1/developer/sandbox/compute", json={"targets": [0.5]})
        assert resp.status_code == 200

    def test_sandbox_true_in_response(self, client):
        data = client.post("/api/v1/developer/sandbox/compute", json={"targets": [0.5]}).json()
        assert data["sandbox"] is True

    def test_has_results_list(self, client):
        data = client.post("/api/v1/developer/sandbox/compute", json={"targets": [0.3, 0.7]}).json()
        assert isinstance(data["results"], list)
        assert len(data["results"]) == 2

    def test_rejects_target_out_of_range(self, client):
        resp = client.post("/api/v1/developer/sandbox/compute", json={"targets": [1.5]})
        assert resp.status_code == 422


# ── POST /developer/sandbox/run ──────────────────────────────────────────────

class TestSandboxRun:
    def test_returns_200_for_valid_slug(self, client):
        resp = client.post(
            "/api/v1/developer/sandbox/run",
            json={"slug": "compute_amplitude", "params": {"qubits": 100}},
        )
        assert resp.status_code == 200

    def test_response_contains_slug(self, client):
        data = client.post(
            "/api/v1/developer/sandbox/run",
            json={"slug": "pharma_screen", "params": {}},
        ).json()
        assert data["slug"] == "pharma_screen"

    def test_response_sandbox_true(self, client):
        data = client.post(
            "/api/v1/developer/sandbox/run",
            json={"slug": "finance_risk", "params": {}},
        ).json()
        assert data["sandbox"] is True

    def test_rejects_unknown_slug(self, client):
        resp = client.post(
            "/api/v1/developer/sandbox/run",
            json={"slug": "xyzUnknownSlug999", "params": {}},
        )
        assert resp.status_code == 422
