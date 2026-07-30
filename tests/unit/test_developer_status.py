"""
Unit tests — Open AQOE Developer Platform: API Status Endpoint

Tests:
  1.  GET /developer/status — returns 200
  2.  GET /developer/status — no auth required (public endpoint)
  3.  GET /developer/status — has "overall_status" key
  4.  GET /developer/status — has "services" list
  5.  GET /developer/status — has "incidents" list
  6.  GET /developer/status — has "services_count" and "incidents_count"
  7.  GET /developer/status — services_count matches len(services)
  8.  GET /developer/status — incidents_count matches len(incidents)
  9.  GET /developer/status — at least 5 services
  10. GET /developer/status — at least 1 incident
  11. GET /developer/status — each service has required fields
  12. GET /developer/status — all service statuses are valid
  13. GET /developer/status — uptime_7d in [0, 100] for all services
  14. GET /developer/status — avg_response_ms > 0 for all services
  15. GET /developer/status — each incident has required fields
  16. GET /developer/status — all incident severities are valid
  17. GET /developer/status — all incident statuses are valid
  18. GET /developer/status — overall_status is a valid status value
  19. GET /developer/status — overall operational when all services operational
  20. GET /developer/status — has "last_updated" key
  21. _overall_status helper: all operational → "operational"
  22. _overall_status helper: one degraded → "degraded"
  23. _overall_status helper: one outage → "outage"
  24. _overall_status helper: maintenance only → "maintenance"
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


class TestStatusEndpoint:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/status").status_code == 200

    def test_no_auth_required(self, client):
        assert client.get("/api/v1/developer/status").status_code == 200

    def test_has_overall_status(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert "overall_status" in data

    def test_has_services(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert "services" in data
        assert isinstance(data["services"], list)

    def test_has_incidents(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert "incidents" in data
        assert isinstance(data["incidents"], list)

    def test_has_counts(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert "services_count" in data
        assert "incidents_count" in data

    def test_services_count_matches(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert data["services_count"] == len(data["services"])

    def test_incidents_count_matches(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert data["incidents_count"] == len(data["incidents"])

    def test_at_least_five_services(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert data["services_count"] >= 5

    def test_at_least_one_incident(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert data["incidents_count"] >= 1

    def test_service_required_fields(self, client):
        data = client.get("/api/v1/developer/status").json()
        required = {"id", "name", "status", "uptime_7d", "avg_response_ms", "description"}
        for svc in data["services"]:
            assert required <= set(svc.keys()), f"Missing fields in service: {svc}"

    def test_service_statuses_valid(self, client):
        valid = {"operational", "degraded", "outage", "maintenance"}
        data = client.get("/api/v1/developer/status").json()
        for svc in data["services"]:
            assert svc["status"] in valid

    def test_uptime_in_range(self, client):
        data = client.get("/api/v1/developer/status").json()
        for svc in data["services"]:
            assert 0.0 <= svc["uptime_7d"] <= 100.0

    def test_avg_response_positive(self, client):
        data = client.get("/api/v1/developer/status").json()
        for svc in data["services"]:
            assert svc["avg_response_ms"] > 0

    def test_incident_required_fields(self, client):
        data = client.get("/api/v1/developer/status").json()
        required = {"id", "date", "title", "severity", "affected",
                    "duration_min", "status", "description"}
        for inc in data["incidents"]:
            assert required <= set(inc.keys())

    def test_incident_severities_valid(self, client):
        valid = {"critical", "major", "minor", "maintenance"}
        data = client.get("/api/v1/developer/status").json()
        for inc in data["incidents"]:
            assert inc["severity"] in valid

    def test_incident_statuses_valid(self, client):
        valid = {"resolved", "investigating", "monitoring", "scheduled"}
        data = client.get("/api/v1/developer/status").json()
        for inc in data["incidents"]:
            assert inc["status"] in valid

    def test_overall_status_valid(self, client):
        valid = {"operational", "degraded", "outage", "maintenance"}
        data = client.get("/api/v1/developer/status").json()
        assert data["overall_status"] in valid

    def test_overall_operational_when_all_ok(self, client):
        import api.routes.developer as dev_mod
        orig = dev_mod._API_SERVICES
        dev_mod._API_SERVICES = [{"status": "operational"}]
        try:
            data = client.get("/api/v1/developer/status").json()
            assert data["overall_status"] == "operational"
        finally:
            dev_mod._API_SERVICES = orig

    def test_has_last_updated(self, client):
        data = client.get("/api/v1/developer/status").json()
        assert "last_updated" in data
        assert data["last_updated"]


class TestOverallStatusHelper:
    def test_all_operational(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _overall_status
        services = [{"status": "operational"}, {"status": "operational"}]
        assert _overall_status(services) == "operational"

    def test_one_degraded(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _overall_status
        services = [{"status": "operational"}, {"status": "degraded"}]
        assert _overall_status(services) == "degraded"

    def test_one_outage(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _overall_status
        services = [{"status": "operational"}, {"status": "outage"}]
        assert _overall_status(services) == "outage"

    def test_maintenance_only(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _overall_status
        services = [{"status": "maintenance"}]
        assert _overall_status(services) == "maintenance"
