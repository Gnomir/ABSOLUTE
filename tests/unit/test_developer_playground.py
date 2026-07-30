"""
Unit tests — Open AQOE Developer Platform: Playground Endpoints

Tests:
  1.  GET /developer/playground/endpoints — returns 200
  2.  GET /developer/playground/endpoints — no auth required
  3.  GET /developer/playground/endpoints — has "endpoints" list
  4.  GET /developer/playground/endpoints — has "total" and "categories"
  5.  GET /developer/playground/endpoints — at least 8 endpoints
  6.  GET /developer/playground/endpoints — each endpoint has required fields
  7.  GET /developer/playground/endpoints — ?category=compute filter works
  8.  GET /developer/playground/endpoints — unknown category returns empty list
  9.  GET /developer/playground/endpoints — categories list is sorted
  10. POST /developer/playground/run — returns 200
  11. POST /developer/playground/run — requires auth
  12. POST /developer/playground/run — response has required fields
  13. POST /developer/playground/run — optimize slug returns probability/amplitude
  14. POST /developer/playground/run — benchmark_quick returns rust_native ops
  15. POST /developer/playground/run — status slug returns overall_status
  16. POST /developer/playground/run — analytics slug returns total_calls
  17. POST /developer/playground/run — unknown slug → 422
  18. POST /developer/playground/run — latency_ms > 0
  19. POST /developer/playground/run — engine field is present
  20. POST /developer/playground/run — timestamp field is present
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

_USER = {"user_id": "playground_user", "sub": "playground_user", "role": "user"}


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _USER
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


class TestPlaygroundEndpoints:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/playground/endpoints").status_code == 200

    def test_no_auth_required(self, unauthed_client):
        assert unauthed_client.get("/api/v1/developer/playground/endpoints").status_code == 200

    def test_has_endpoints_list(self, client):
        data = client.get("/api/v1/developer/playground/endpoints").json()
        assert "endpoints" in data
        assert isinstance(data["endpoints"], list)

    def test_has_total_and_categories(self, client):
        data = client.get("/api/v1/developer/playground/endpoints").json()
        assert "total" in data
        assert "categories" in data
        assert isinstance(data["categories"], list)

    def test_at_least_eight_endpoints(self, client):
        data = client.get("/api/v1/developer/playground/endpoints").json()
        assert data["total"] >= 8

    def test_endpoint_required_fields(self, client):
        data = client.get("/api/v1/developer/playground/endpoints").json()
        required = {"slug", "category", "method", "path", "label", "description", "params"}
        for ep in data["endpoints"]:
            assert required <= set(ep.keys()), f"Missing fields in: {ep}"

    def test_category_filter_compute(self, client):
        data = client.get("/api/v1/developer/playground/endpoints?category=compute").json()
        for ep in data["endpoints"]:
            assert ep["category"] == "compute"

    def test_unknown_category_empty(self, client):
        data = client.get("/api/v1/developer/playground/endpoints?category=unknown_xyz").json()
        assert data["endpoints"] == []

    def test_categories_sorted(self, client):
        data = client.get("/api/v1/developer/playground/endpoints").json()
        cats = data["categories"]
        assert cats == sorted(cats)


class TestPlaygroundRun:
    def _run(self, client, slug: str, params: dict = None):
        return client.post(
            "/api/v1/developer/playground/run",
            json={"slug": slug, "params": params or {}},
        )

    def test_returns_200(self, client):
        assert self._run(client, "optimize", {"qubits": 64, "target": 0.5}).status_code == 200

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.post("/api/v1/developer/playground/run", json={"slug": "optimize", "params": {}})
        assert r.status_code in (401, 403)

    def test_response_required_fields(self, client):
        data = self._run(client, "optimize").json()
        required = {"slug", "method", "path", "status_code", "latency_ms", "response", "engine", "timestamp"}
        assert required <= set(data.keys())

    def test_optimize_returns_probability(self, client):
        data = self._run(client, "optimize", {"qubits": 64, "target": 0.5}).json()
        resp = data["response"]
        assert "probability" in resp
        assert "amplitude" in resp
        assert 0.0 <= resp["probability"] <= 1.0

    def test_benchmark_quick_returns_ops(self, client):
        data = self._run(client, "benchmark_quick").json()
        resp = data["response"]
        assert "rust_native" in resp
        assert "speedup" in resp

    def test_status_returns_overall_status(self, client):
        data = self._run(client, "status").json()
        resp = data["response"]
        assert "overall_status" in resp
        assert resp["overall_status"] in {"operational", "degraded", "outage", "maintenance"}

    def test_analytics_returns_total_calls(self, client):
        data = self._run(client, "analytics", {"period": "week"}).json()
        resp = data["response"]
        assert "total_calls" in resp
        assert resp["total_calls"] >= 0

    def test_unknown_slug_422(self, client):
        r = client.post("/api/v1/developer/playground/run", json={"slug": "nonexistent_slug", "params": {}})
        assert r.status_code == 422

    def test_latency_positive(self, client):
        data = self._run(client, "optimize", {"qubits": 64}).json()
        assert data["latency_ms"] > 0

    def test_engine_present(self, client):
        data = self._run(client, "optimize", {"qubits": 64}).json()
        assert data["engine"]

    def test_timestamp_present(self, client):
        data = self._run(client, "optimize", {"qubits": 64}).json()
        assert data["timestamp"]
