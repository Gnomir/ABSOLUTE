"""
Tests — Logistics Time Windows (VRPTW) — Reality Upgrade v2.1 (Session 43)

Covers:
  - Location model with time window fields
  - Time window compliance calculation
  - Schedule generation (arrival times)
  - Late stop detection
  - EU Regulation 561/2006 HoS compliance
  - Capacity utilisation calculation
  - POST /logistics/route — new VRPTW response fields
"""
import pytest
from fastapi.testclient import TestClient

from api.routes.logistics import Location, RouteRequest


# ─────────────────────────────────────────────────────────────────────────────
# Class 1 — Location model validation
# ─────────────────────────────────────────────────────────────────────────────

class TestLocationTimeWindowModel:
    def test_location_accepts_time_windows(self):
        loc = Location(lat=50.45, lon=30.52,
                       earliest_min=480, latest_min=720,
                       service_time_min=15, demand_kg=250.0)
        assert loc.earliest_min == 480
        assert loc.latest_min == 720
        assert loc.service_time_min == 15
        assert loc.demand_kg == 250.0

    def test_location_defaults_are_sane(self):
        loc = Location(lat=50.45, lon=30.52)
        assert loc.earliest_min is None
        assert loc.latest_min is None
        assert loc.service_time_min == 0
        assert loc.demand_kg == 0.0
        assert loc.priority == "normal"

    def test_invalid_priority_rejected(self):
        with pytest.raises(Exception):
            Location(lat=50.45, lon=30.52, priority="urgent")

    def test_valid_priorities_accepted(self):
        for p in ("high", "normal", "low"):
            loc = Location(lat=50.45, lon=30.52, priority=p)
            assert loc.priority == p

    def test_demand_kg_non_negative(self):
        with pytest.raises(Exception):
            Location(lat=50.45, lon=30.52, demand_kg=-100.0)

    def test_earliest_in_valid_range(self):
        with pytest.raises(Exception):
            Location(lat=50.45, lon=30.52, earliest_min=-1)

    def test_latest_min_max_1440(self):
        with pytest.raises(Exception):
            Location(lat=50.45, lon=30.52, latest_min=1441)

    def test_latest_must_be_after_earliest(self):
        with pytest.raises(Exception):
            Location(lat=50.45, lon=30.52, earliest_min=720, latest_min=480)


# ─────────────────────────────────────────────────────────────────────────────
# Class 2 — Route request new fields
# ─────────────────────────────────────────────────────────────────────────────

class TestRouteRequestNewFields:
    def _make_locations(self, n=3):
        return [Location(lat=50.0 + i * 0.1, lon=30.0 + i * 0.1) for i in range(n)]

    def test_route_request_accepts_avg_speed(self):
        req = RouteRequest(
            locations=self._make_locations(),
            avg_speed_kmh=80.0,
            start_time_min=480,
        )
        assert req.avg_speed_kmh == 80.0

    def test_route_request_accepts_vehicle_capacity(self):
        req = RouteRequest(
            locations=self._make_locations(),
            vehicle_capacity_kg=24000.0,
        )
        assert req.vehicle_capacity_kg == 24000.0

    def test_start_time_default_480(self):
        """Default depot departure is 08:00 (480 min)."""
        req = RouteRequest(locations=self._make_locations())
        assert req.start_time_min == 480

    def test_avg_speed_default_60(self):
        req = RouteRequest(locations=self._make_locations())
        assert req.avg_speed_kmh == 60.0


# ─────────────────────────────────────────────────────────────────────────────
# Class 3 — Route endpoint new response fields
# ─────────────────────────────────────────────────────────────────────────────

class TestRouteEndpointVRTW:

    @pytest.fixture(autouse=True)
    def setup(self):
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        original = license_validator.enabled
        license_validator.enabled = False
        app = create_app()
        self.client = TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
        yield
        license_validator.enabled = original

    def _basic_route(self, n=5, with_windows=False):
        locs = []
        for i in range(n):
            loc = {
                "lat": 50.0 + i * 0.05,
                "lon": 30.0 + i * 0.05,
                "label": f"Stop {i}",
                "service_time_min": 10,
                "demand_kg": 200.0,
            }
            if with_windows and i > 0:
                loc["earliest_min"] = 480 + i * 30
                loc["latest_min"]   = 480 + i * 30 + 60
            locs.append(loc)
        return {
            "locations": locs,
            "num_vehicles": 1,
            "avg_speed_kmh": 60.0,
            "start_time_min": 480,
            "vehicle_capacity_kg": 10000.0,
        }

    def test_route_returns_schedule(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        assert resp.status_code == 200
        data = resp.json()
        assert "schedule" in data
        assert isinstance(data["schedule"], list)

    def test_schedule_length_matches_stops(self):
        n = 5
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route(n))
        data = resp.json()
        assert len(data["schedule"]) == n

    def test_schedule_contains_arrival_hhmm(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        schedule = resp.json()["schedule"]
        for entry in schedule:
            assert "arrival_hhmm" in entry
            assert ":" in entry["arrival_hhmm"]

    def test_route_returns_total_time_h(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        data = resp.json()
        assert "total_time_h" in data
        assert data["total_time_h"] >= 0

    def test_route_returns_time_window_compliance(self):
        resp = self.client.post("/api/v1/logistics/route",
                                json=self._basic_route(with_windows=True))
        data = resp.json()
        assert "time_window_compliance_pct" in data
        assert 0.0 <= data["time_window_compliance_pct"] <= 100.0

    def test_route_returns_late_stops_list(self):
        resp = self.client.post("/api/v1/logistics/route",
                                json=self._basic_route(with_windows=True))
        data = resp.json()
        assert "late_stops" in data
        assert isinstance(data["late_stops"], list)

    def test_route_returns_hos_compliant(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        data = resp.json()
        assert "driver_hos_compliant" in data
        assert isinstance(data["driver_hos_compliant"], bool)

    def test_route_returns_required_breaks(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        data = resp.json()
        assert "required_breaks" in data
        assert data["required_breaks"] >= 0

    def test_route_returns_capacity_utilisation(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        data = resp.json()
        assert "capacity_utilisation_pct" in data
        assert 0.0 <= data["capacity_utilisation_pct"] <= 100.0

    def test_route_returns_total_demand_kg(self):
        n = 4
        route = self._basic_route(n)
        resp = self.client.post("/api/v1/logistics/route", json=route)
        data = resp.json()
        assert "total_demand_kg" in data
        # demand_kg=200 per stop
        assert data["total_demand_kg"] == pytest.approx(n * 200.0, abs=1.0)

    def test_no_windows_gives_100_compliance(self):
        """Without time windows, compliance should be 100%."""
        resp = self.client.post("/api/v1/logistics/route",
                                json=self._basic_route(with_windows=False))
        data = resp.json()
        assert data["time_window_compliance_pct"] == 100.0

    def test_schedule_window_status_values(self):
        resp = self.client.post("/api/v1/logistics/route",
                                json=self._basic_route(with_windows=True))
        schedule = resp.json()["schedule"]
        valid_statuses = {"ON_TIME", "LATE", "EARLY_WAIT", "NO_WINDOW"}
        for entry in schedule:
            assert entry["window_status"] in valid_statuses

    def test_details_contains_algorithm_name(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        data = resp.json()
        assert "VRPTW" in data["details"]["algorithm"]

    def test_details_contains_regulation_reference(self):
        resp = self.client.post("/api/v1/logistics/route", json=self._basic_route())
        data = resp.json()
        assert "561/2006" in data["details"]["regulation"]


# ─────────────────────────────────────────────────────────────────────────────
# Class 4 — HoS (Hours of Service) compliance logic
# ─────────────────────────────────────────────────────────────────────────────

class TestHoSCompliance:
    """Verify EU Regulation 561/2006 HoS logic.

    Rule: max 9h driving/day (extended 10h twice/week).
    Break: 45 min after 4h30min continuous driving.
    """

    @pytest.fixture(autouse=True)
    def setup(self):
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        original = license_validator.enabled
        license_validator.enabled = False
        app = create_app()
        self.client = TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
        yield
        license_validator.enabled = original

    def test_short_route_compliant(self):
        """5 stops, 60 km/h, 30km apart → under 1h → compliant."""
        locs = [{"lat": 50.0 + i * 0.3, "lon": 30.0 + i * 0.1,
                 "service_time_min": 5} for i in range(5)]
        resp = self.client.post("/api/v1/logistics/route", json={
            "locations": locs, "avg_speed_kmh": 60.0
        })
        assert resp.json()["driver_hos_compliant"] is True

    def test_required_breaks_zero_for_short_route(self):
        locs = [{"lat": 50.0 + i * 0.1, "lon": 30.0} for i in range(3)]
        resp = self.client.post("/api/v1/logistics/route", json={
            "locations": locs, "avg_speed_kmh": 80.0
        })
        assert resp.json()["required_breaks"] == 0
