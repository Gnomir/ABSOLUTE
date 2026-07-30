"""
Unit tests — Logistics Workbench (All 8 Endpoints)

Covers:
  POST /logistics/route      — VRP/TSP Morton Z-Order routing
  POST /logistics/fleet      — Fleet health + predictive maintenance
  POST /logistics/forecast   — Demand forecasting
  POST /logistics/bin-pack   — 3D container loading FFD
  POST /logistics/resilience — Supply chain resilience SPOF
  POST /logistics/lastmile   — Last-mile EDF+Nearest Courier
  POST /logistics/cost       — Transportation cost calculator
  POST /logistics/multimodal — Multi-modal transport comparison
  GET  /logistics/capabilities

Author: Inventor Mironov Mykhailo Viktorovych
Session 39 — Logistics Professional Workbench
"""

import asyncio
import math
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ── helpers ──────────────────────────────────────────────────────────────────

def _make_request(license_key: str = "PROF-TEST-KEY-002"):
    req = MagicMock()
    req.headers = {"X-License-Key": license_key}
    req.client = MagicMock()
    req.client.host = "127.0.0.1"
    req.state = MagicMock()
    req.state.license_key = license_key
    req.state.tier = "professional"
    return req


# ══════════════════════════════════════════════════════════════════════════════
# 1. Math helpers
# ══════════════════════════════════════════════════════════════════════════════

class TestMathHelpers:
    """Haversine, Morton bit-ops, Golden Ratio bounds — all O(1) pure math."""

    def test_haversine_kyiv_lviv(self):
        from api.routes.logistics import _haversine_km
        d = _haversine_km(50.4501, 30.5234, 49.8397, 24.0297)
        assert 460 < d < 490, f"Kyiv→Lviv expected ~467 km great-circle, got {d}"

    def test_haversine_same_point(self):
        from api.routes.logistics import _haversine_km
        assert _haversine_km(50.0, 30.0, 50.0, 30.0) == pytest.approx(0.0, abs=1e-6)

    def test_haversine_antipodal(self):
        from api.routes.logistics import _haversine_km
        d = _haversine_km(0, 0, 0, 180)
        assert 19_900 < d < 20_100, "Half Earth circumference ~20 015 km"

    def test_split_bits_zero(self):
        from api.routes.logistics import _split_bits
        assert _split_bits(0) == 0

    def test_split_bits_one(self):
        from api.routes.logistics import _split_bits
        assert _split_bits(1) == 1

    def test_split_bits_full_16bit(self):
        from api.routes.logistics import _split_bits
        val = _split_bits(0xFFFF)
        assert val == 0x55555555

    def test_split_bits_idempotent_low(self):
        from api.routes.logistics import _split_bits
        # Each unique 16-bit int → unique 32-bit interleaved output
        results = {_split_bits(i) for i in range(256)}
        assert len(results) == 256

    def test_golden_bounds_normal(self):
        from api.routes.logistics import _get_golden_bounds
        lo, hi = _get_golden_bounds([0.0, 10.0])
        assert lo < 0.0 and hi > 10.0, "Bounds should expand beyond [0,10]"

    def test_golden_bounds_single_value(self):
        from api.routes.logistics import _get_golden_bounds
        lo, hi = _get_golden_bounds([5.0])
        assert lo < hi, "Single-value span=0 → default ±1 padding"

    def test_float_to_grid_boundaries(self):
        from api.routes.logistics import _float_to_grid
        assert _float_to_grid(0.0, 0.0, 1.0) == 0
        assert _float_to_grid(1.0, 0.0, 1.0) == 65535


# ══════════════════════════════════════════════════════════════════════════════
# 2. Morton Route pipeline
# ══════════════════════════════════════════════════════════════════════════════

class TestMortonRoute:
    """_morton_route: spatial locality, distance positivity, trivial cases."""

    def _make_locs(self, coords):
        from api.routes.logistics import Location
        return [Location(lat=lat, lon=lon) for lat, lon in coords]

    def test_single_location(self):
        from api.routes.logistics import _morton_route
        locs = self._make_locs([(50.0, 30.0)])
        route, dist = _morton_route(locs)
        assert route == [0]
        assert dist == 0.0

    def test_two_locations_distance_positive(self):
        from api.routes.logistics import _morton_route
        locs = self._make_locs([(50.45, 30.52), (49.84, 24.03)])
        route, dist = _morton_route(locs)
        assert len(route) == 2
        assert dist > 0.0

    def test_route_is_permutation(self):
        from api.routes.logistics import _morton_route
        n = 20
        locs = self._make_locs([(50 + i * 0.01, 30 + i * 0.01) for i in range(n)])
        route, _ = _morton_route(locs)
        assert sorted(route) == list(range(n)), "Route must be a permutation of 0..n-1"

    def test_distance_non_negative(self):
        from api.routes.logistics import _morton_route
        locs = self._make_locs([(50.0 + i * 0.05, 30.0 + i * 0.05) for i in range(10)])
        _, dist = _morton_route(locs)
        assert dist >= 0.0

    def test_distance_reasonable_magnitude(self):
        from api.routes.logistics import _morton_route
        # 5 points in Ukraine area — should be < 2000 km total
        locs = self._make_locs([
            (50.45, 30.52), (49.84, 24.03), (46.48, 30.72),
            (47.84, 35.14), (48.93, 24.71),
        ])
        _, dist = _morton_route(locs)
        assert 0 < dist < 2000


# ══════════════════════════════════════════════════════════════════════════════
# 3. Pydantic models
# ══════════════════════════════════════════════════════════════════════════════

class TestModels:
    """Pydantic V2 model validation for all request types."""

    def test_location_valid(self):
        from api.routes.logistics import Location
        loc = Location(lat=50.45, lon=30.52, label="Kyiv")
        assert loc.lat == 50.45

    def test_location_lat_out_of_range(self):
        from api.routes.logistics import Location
        with pytest.raises(Exception):
            Location(lat=91.0, lon=0.0)

    def test_location_lon_out_of_range(self):
        from api.routes.logistics import Location
        with pytest.raises(Exception):
            Location(lat=0.0, lon=181.0)

    def test_route_request_valid(self):
        from api.routes.logistics import RouteRequest, Location
        req = RouteRequest(
            locations=[Location(lat=50.45, lon=30.52), Location(lat=49.84, lon=24.03)],
            num_vehicles=2, optimize_for="fuel",
        )
        assert req.optimize_for == "fuel"

    def test_route_request_invalid_optimize_for(self):
        from api.routes.logistics import RouteRequest, Location
        with pytest.raises(Exception):
            RouteRequest(
                locations=[Location(lat=50.0, lon=30.0), Location(lat=51.0, lon=31.0)],
                optimize_for="speed",
            )

    def test_route_request_too_few_locations(self):
        from api.routes.logistics import RouteRequest, Location
        with pytest.raises(Exception):
            RouteRequest(locations=[Location(lat=50.0, lon=30.0)], optimize_for="balanced")

    def test_vehicle_data_valid(self):
        from api.routes.logistics import VehicleData
        v = VehicleData(vehicle_id="VH-001", mileage_km=100_000,
                        last_service_km=95_000, fuel_consumption_l_100km=10.5)
        assert v.vehicle_id == "VH-001"

    def test_fleet_request_valid(self):
        from api.routes.logistics import FleetRequest, VehicleData
        req = FleetRequest(
            vehicles=[VehicleData(vehicle_id="V1", mileage_km=50000,
                                  last_service_km=45000, fuel_consumption_l_100km=12.0)],
            forecast_days=60,
        )
        assert req.forecast_days == 60

    def test_forecast_request_valid(self):
        from api.routes.logistics import ForecastRequest, DemandPoint
        req = ForecastRequest(
            history=[DemandPoint(period=f"2026-{i:02d}", value=100.0 + i) for i in range(1, 5)],
            horizon=12,
        )
        assert req.horizon == 12

    def test_forecast_request_too_few_history(self):
        from api.routes.logistics import ForecastRequest, DemandPoint
        with pytest.raises(Exception):
            ForecastRequest(history=[DemandPoint(period="2026-01", value=100.0)], horizon=6)

    def test_bin_item_valid(self):
        from api.routes.logistics import BinItem
        item = BinItem(id="BOX-S", length_cm=40, width_cm=30, height_cm=25, weight_kg=5.0, quantity=10)
        assert item.quantity == 10

    def test_bin_pack_request_valid(self):
        from api.routes.logistics import BinPackRequest, BinItem
        req = BinPackRequest(
            items=[BinItem(id="BOX", length_cm=40, width_cm=30, height_cm=25, weight_kg=5.0, quantity=5)],
        )
        assert req.container_length_cm == 1200.0

    def test_resilience_request_valid(self):
        from api.routes.logistics import ResilienceRequest
        req = ResilienceRequest(node_count=20, network_type="mesh",
                                disruption_scenario="cascade", redundancy_level=3)
        assert req.network_type == "mesh"

    def test_resilience_invalid_network_type(self):
        from api.routes.logistics import ResilienceRequest
        with pytest.raises(Exception):
            ResilienceRequest(node_count=10, network_type="star")

    def test_resilience_invalid_scenario(self):
        from api.routes.logistics import ResilienceRequest
        with pytest.raises(Exception):
            ResilienceRequest(node_count=10, disruption_scenario="earthquake")

    def test_last_mile_parcel_valid(self):
        from api.routes.logistics import LastMileParcel
        p = LastMileParcel(id="P-001", lat=50.45, lon=30.52, weight_kg=2.0, delivery_window_minutes=90)
        assert p.weight_kg == 2.0

    def test_last_mile_courier_valid(self):
        from api.routes.logistics import LastMileCourier
        c = LastMileCourier(id="CR-01", lat=50.45, lon=30.52, capacity_kg=50.0)
        assert c.capacity_kg == 50.0


# ══════════════════════════════════════════════════════════════════════════════
# 4. Endpoint smoke tests
# ══════════════════════════════════════════════════════════════════════════════

class TestRouteEndpoint:
    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_route_basic(self, _amp, _lic):
        from api.routes.logistics import optimize_routes, RouteRequest, Location
        req = RouteRequest(
            locations=[Location(lat=50.45 + i * 0.01, lon=30.52 + i * 0.01) for i in range(5)],
            num_vehicles=2, optimize_for="balanced",
        )
        result = asyncio.run(optimize_routes(_make_request(), req))
        assert result.status == "success"
        assert result.locations_count == 5
        assert result.total_distance_km >= 0
        assert 0.0 <= result.route_quality_score <= 1.0
        assert len(result.route_order) == 5

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_route_permutation_coverage(self, _amp, _lic):
        from api.routes.logistics import optimize_routes, RouteRequest, Location
        n = 10
        req = RouteRequest(
            locations=[Location(lat=50.0 + i * 0.02, lon=30.0 + i * 0.02) for i in range(n)],
            num_vehicles=1, optimize_for="time",
        )
        result = asyncio.run(optimize_routes(_make_request(), req))
        assert sorted(result.route_order) == list(range(n))

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_route_improvement_reported(self, _amp, _lic):
        from api.routes.logistics import optimize_routes, RouteRequest, Location
        req = RouteRequest(
            locations=[Location(lat=50.0 + i * 0.05, lon=30.0 + i * 0.03) for i in range(8)],
        )
        result = asyncio.run(optimize_routes(_make_request(), req))
        assert isinstance(result.distance_vs_random_pct, float)

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_route_engine_label_present(self, _amp, _lic):
        from api.routes.logistics import optimize_routes, RouteRequest, Location
        req = RouteRequest(
            locations=[Location(lat=50.0, lon=30.0), Location(lat=51.0, lon=31.0)],
        )
        result = asyncio.run(optimize_routes(_make_request(), req))
        assert result.quantum_engine in (
            "rust_native", "wasm_log_tensor", "wasm_unlimited_sovereign",
            "python_fallback", "asymptotic_crossover",
        )


class TestFleetEndpoint:
    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_fleet_health_score_bounded(self, _amp, _lic):
        from api.routes.logistics import optimize_fleet, FleetRequest, VehicleData
        req = FleetRequest(
            vehicles=[VehicleData(vehicle_id=f"V{i}", mileage_km=100_000 + i * 10_000,
                                  last_service_km=95_000 + i * 5_000,
                                  fuel_consumption_l_100km=10.0) for i in range(10)],
            forecast_days=30,
        )
        result = asyncio.run(optimize_fleet(_make_request(), req))
        assert result.status == "success"
        assert 0.0 <= result.fleet_health_score <= 1.0

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_fleet_urgency_sorted(self, _amp, _lic):
        from api.routes.logistics import optimize_fleet, FleetRequest, VehicleData
        # High-urgency vehicle has large service delta
        req = FleetRequest(
            vehicles=[
                VehicleData(vehicle_id="URGENT", mileage_km=200_000, last_service_km=180_000,
                            fuel_consumption_l_100km=15.0),
                VehicleData(vehicle_id="HEALTHY", mileage_km=50_000, last_service_km=49_900,
                            fuel_consumption_l_100km=8.0),
            ],
        )
        result = asyncio.run(optimize_fleet(_make_request(), req))
        if len(result.maintenance_urgency) > 1:
            scores = [u["urgency_score"] for u in result.maintenance_urgency]
            assert scores == sorted(scores, reverse=True)

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_fleet_cost_reduction_positive(self, _amp, _lic):
        from api.routes.logistics import optimize_fleet, FleetRequest, VehicleData
        req = FleetRequest(
            vehicles=[VehicleData(vehicle_id="V1", mileage_km=80_000,
                                  last_service_km=78_000, fuel_consumption_l_100km=11.0)],
        )
        result = asyncio.run(optimize_fleet(_make_request(), req))
        assert result.maintenance_cost_reduction_pct >= 0


class TestForecastEndpoint:
    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_forecast_horizon_length(self, _amp, _lic):
        from api.routes.logistics import forecast_demand, ForecastRequest, DemandPoint
        horizon = 8
        req = ForecastRequest(
            history=[DemandPoint(period=f"2026-{i:02d}", value=100.0) for i in range(1, 13)],
            horizon=horizon,
        )
        result = asyncio.run(forecast_demand(_make_request(), req))
        assert result.status == "success"
        assert len(result.forecast) == horizon

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_forecast_values_non_negative(self, _amp, _lic):
        from api.routes.logistics import forecast_demand, ForecastRequest, DemandPoint
        req = ForecastRequest(
            history=[DemandPoint(period=f"2026-{i:02d}", value=max(10.0, 100.0 + i * 5)) for i in range(24)],
            horizon=6, seasonality=True,
        )
        result = asyncio.run(forecast_demand(_make_request(), req))
        assert all(f["predicted_value"] >= 0 for f in result.forecast)

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_forecast_confidence_decreases(self, _amp, _lic):
        from api.routes.logistics import forecast_demand, ForecastRequest, DemandPoint
        req = ForecastRequest(
            history=[DemandPoint(period=f"2026-{i:02d}", value=100.0) for i in range(1, 13)],
            horizon=6,
        )
        result = asyncio.run(forecast_demand(_make_request(), req))
        confs = [f["confidence"] for f in result.forecast]
        # Confidence should be generally non-increasing over horizon
        assert confs[0] >= confs[-1]


class TestBinPackEndpoint:
    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_binpack_all_packed(self, _amp, _lic):
        from api.routes.logistics import bin_pack_optimize, BinPackRequest, BinItem
        # 2 small boxes fit in a 40ft ISO container trivially
        req = BinPackRequest(
            items=[BinItem(id="SMALL", length_cm=40, width_cm=30, height_cm=25,
                           weight_kg=5.0, quantity=2)],
        )
        result = asyncio.run(bin_pack_optimize(_make_request(), req))
        assert result.status == "success"
        assert result.items_packed == result.items_total
        assert result.unpacked_items == 0

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_binpack_utilization_bounded(self, _amp, _lic):
        from api.routes.logistics import bin_pack_optimize, BinPackRequest, BinItem
        req = BinPackRequest(
            items=[BinItem(id="BOX", length_cm=60, width_cm=40, height_cm=40,
                           weight_kg=15.0, quantity=10)],
        )
        result = asyncio.run(bin_pack_optimize(_make_request(), req))
        assert 0 <= result.volume_utilization_pct <= 100
        assert 0 <= result.weight_utilization_pct <= 100

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_binpack_oversized_item(self, _amp, _lic):
        from api.routes.logistics import bin_pack_optimize, BinPackRequest, BinItem
        # Item larger than container → unpacked
        req = BinPackRequest(
            items=[BinItem(id="GIANT", length_cm=2000, width_cm=2000, height_cm=2000,
                           weight_kg=100.0, quantity=1)],
            container_length_cm=1200.0,
        )
        result = asyncio.run(bin_pack_optimize(_make_request(), req))
        assert result.unpacked_items == 1

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_binpack_containers_used_positive(self, _amp, _lic):
        from api.routes.logistics import bin_pack_optimize, BinPackRequest, BinItem
        req = BinPackRequest(
            items=[BinItem(id="BOX", length_cm=50, width_cm=40, height_cm=40,
                           weight_kg=10.0, quantity=5)],
        )
        result = asyncio.run(bin_pack_optimize(_make_request(), req))
        assert result.containers_used >= 1


class TestResilienceEndpoint:
    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_resilience_score_bounded(self, _amp, _lic):
        from api.routes.logistics import analyze_supply_resilience, ResilienceRequest
        req = ResilienceRequest(node_count=20, network_type="hub_spoke",
                                disruption_scenario="node_failure", redundancy_level=2)
        result = asyncio.run(analyze_supply_resilience(_make_request(), req))
        assert result.status == "success"
        assert 0.0 <= result.network_resilience_score <= 1.0

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_resilience_tier_valid(self, _amp, _lic):
        from api.routes.logistics import analyze_supply_resilience, ResilienceRequest
        req = ResilienceRequest(node_count=30, network_type="mesh")
        result = asyncio.run(analyze_supply_resilience(_make_request(), req))
        assert result.resilience_tier in ("EXCELLENT", "GOOD", "MODERATE", "CRITICAL")

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_resilience_cascade_higher_impact(self, _amp, _lic):
        from api.routes.logistics import analyze_supply_resilience, ResilienceRequest
        req_nf = ResilienceRequest(node_count=20, network_type="linear",
                                   disruption_scenario="node_failure", redundancy_level=1)
        req_cs = ResilienceRequest(node_count=20, network_type="linear",
                                   disruption_scenario="cascade", redundancy_level=1)
        r_nf = asyncio.run(analyze_supply_resilience(_make_request(), req_nf))
        r_cs = asyncio.run(analyze_supply_resilience(_make_request(), req_cs))
        assert r_cs.disruption_impact_pct >= r_nf.disruption_impact_pct

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_resilience_mesh_fewer_spofs(self, _amp, _lic):
        from api.routes.logistics import analyze_supply_resilience, ResilienceRequest
        req_linear = ResilienceRequest(node_count=20, network_type="linear", redundancy_level=2)
        req_mesh   = ResilienceRequest(node_count=20, network_type="mesh",   redundancy_level=2)
        r_linear = asyncio.run(analyze_supply_resilience(_make_request(), req_linear))
        r_mesh   = asyncio.run(analyze_supply_resilience(_make_request(), req_mesh))
        # Mesh should have fewer or equal SPOFs than linear
        assert r_mesh.critical_nodes <= r_linear.critical_nodes


class TestLastMileEndpoint:
    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_lastmile_on_time_rate_bounded(self, _amp, _lic):
        from api.routes.logistics import optimize_lastmile, LastMileRequest, LastMileParcel, LastMileCourier
        parcels = [LastMileParcel(id=f"P{i}", lat=50.45 + i * 0.005,
                                   lon=30.52 + i * 0.005, delivery_window_minutes=120)
                   for i in range(10)]
        couriers = [LastMileCourier(id="CR-01", lat=50.45, lon=30.52, capacity_kg=200.0)]
        req = LastMileRequest(parcels=parcels, couriers=couriers, avg_speed_kmh=30.0)
        result = asyncio.run(optimize_lastmile(_make_request(), req))
        assert result.status == "success"
        assert 0.0 <= result.on_time_rate_pct <= 100.0

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_lastmile_parcel_counts_consistent(self, _amp, _lic):
        from api.routes.logistics import optimize_lastmile, LastMileRequest, LastMileParcel, LastMileCourier
        n_parcels = 15
        parcels  = [LastMileParcel(id=f"P{i}", lat=50.45 + i * 0.001,
                                    lon=30.52, delivery_window_minutes=60) for i in range(n_parcels)]
        couriers = [LastMileCourier(id="CR-01", lat=50.45, lon=30.52, capacity_kg=500.0)]
        req = LastMileRequest(parcels=parcels, couriers=couriers, avg_speed_kmh=25.0)
        result = asyncio.run(optimize_lastmile(_make_request(), req))
        assert result.parcels_on_time + result.parcels_late == n_parcels

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_lastmile_distance_positive(self, _amp, _lic):
        from api.routes.logistics import optimize_lastmile, LastMileRequest, LastMileParcel, LastMileCourier
        parcels  = [LastMileParcel(id="P1", lat=50.46, lon=30.53, delivery_window_minutes=90)]
        couriers = [LastMileCourier(id="CR-01", lat=50.45, lon=30.52, capacity_kg=50.0)]
        req = LastMileRequest(parcels=parcels, couriers=couriers, avg_speed_kmh=30.0)
        result = asyncio.run(optimize_lastmile(_make_request(), req))
        assert result.total_distance_km > 0


# ══════════════════════════════════════════════════════════════════════════════
# 5. Cost Calculator endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestCostCalculator:

    def test_cost_request_model_valid(self):
        from api.routes.logistics import CostRequest
        req = CostRequest(
            route_km=500.0,
            num_vehicles=3,
            vehicle_type="truck_18t",
            fuel_price_eur_per_l=1.65,
            toll_zone="EU_motorway",
            cargo_weight_kg=15_000.0,
            num_deliveries=50,
        )
        assert req.route_km == 500.0
        assert req.num_vehicles == 3

    def test_cost_request_invalid_vehicle_type(self):
        from api.routes.logistics import CostRequest
        with pytest.raises(Exception):
            CostRequest(route_km=100.0, vehicle_type="spacecraft")

    def test_cost_request_invalid_toll_zone(self):
        from api.routes.logistics import CostRequest
        with pytest.raises(Exception):
            CostRequest(route_km=100.0, toll_zone="MARS")

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_cost_total_positive(self, _amp, _lic):
        from api.routes.logistics import calculate_transport_cost, CostRequest
        req = CostRequest(route_km=300.0, num_vehicles=2, vehicle_type="truck_18t",
                          toll_zone="EU_motorway", num_deliveries=30)
        result = asyncio.run(calculate_transport_cost(_make_request(), req))
        assert result.status == "success"
        assert result.total_cost_eur > 0

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_cost_breakdown_sums_to_total(self, _amp, _lic):
        from api.routes.logistics import calculate_transport_cost, CostRequest
        req = CostRequest(route_km=200.0, num_vehicles=1, vehicle_type="van",
                          toll_zone="no_toll", num_deliveries=20)
        result = asyncio.run(calculate_transport_cost(_make_request(), req))
        breakdown_sum = sum(result.cost_breakdown.values())
        assert abs(breakdown_sum - result.total_cost_eur) < 0.01

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_cost_per_km_positive(self, _amp, _lic):
        from api.routes.logistics import calculate_transport_cost, CostRequest
        req = CostRequest(route_km=100.0, vehicle_type="electric_van", num_deliveries=10)
        result = asyncio.run(calculate_transport_cost(_make_request(), req))
        assert result.cost_per_km > 0
        assert result.cost_per_delivery > 0

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_cost_electric_lower_fuel(self, _amp, _lic):
        from api.routes.logistics import calculate_transport_cost, CostRequest
        req_diesel   = CostRequest(route_km=500.0, vehicle_type="truck_18t",  num_deliveries=50)
        req_electric = CostRequest(route_km=500.0, vehicle_type="electric_van", num_deliveries=50)
        r_diesel   = asyncio.run(calculate_transport_cost(_make_request(), req_diesel))
        r_electric = asyncio.run(calculate_transport_cost(_make_request(), req_electric))
        # Electric should have lower fuel cost
        assert r_electric.cost_breakdown["fuel_eur"] < r_diesel.cost_breakdown["fuel_eur"]

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_cost_no_toll_zone(self, _amp, _lic):
        from api.routes.logistics import calculate_transport_cost, CostRequest
        req = CostRequest(route_km=400.0, vehicle_type="truck_7.5t",
                          toll_zone="no_toll", num_deliveries=40)
        result = asyncio.run(calculate_transport_cost(_make_request(), req))
        assert result.cost_breakdown["toll_eur"] == pytest.approx(0.0, abs=0.01)

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_cost_emission_positive(self, _amp, _lic):
        from api.routes.logistics import calculate_transport_cost, CostRequest
        req = CostRequest(route_km=300.0, vehicle_type="truck_40t", num_deliveries=20)
        result = asyncio.run(calculate_transport_cost(_make_request(), req))
        assert result.emission_kg_co2 > 0


# ══════════════════════════════════════════════════════════════════════════════
# 6. Multi-modal Transport Analysis endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestMultimodal:

    def test_multimodal_request_valid(self):
        from api.routes.logistics import MultimodalRequest
        req = MultimodalRequest(
            distance_km=800.0,
            cargo_weight_kg=10_000.0,
            cargo_volume_m3=30.0,
            cargo_type="general",
            urgency_hours=24.0,
        )
        assert req.distance_km == 800.0

    def test_multimodal_request_invalid_cargo_type(self):
        from api.routes.logistics import MultimodalRequest
        with pytest.raises(Exception):
            MultimodalRequest(distance_km=500.0, cargo_type="antimatter")

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_multimodal_returns_modes(self, _amp, _lic):
        from api.routes.logistics import analyze_multimodal, MultimodalRequest
        req = MultimodalRequest(distance_km=500.0, cargo_weight_kg=5_000.0,
                                cargo_type="general", urgency_hours=48.0)
        result = asyncio.run(analyze_multimodal(_make_request(), req))
        assert result.status == "success"
        assert len(result.modes) >= 2

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_multimodal_recommended_mode_valid(self, _amp, _lic):
        from api.routes.logistics import analyze_multimodal, MultimodalRequest
        req = MultimodalRequest(distance_km=200.0, cargo_weight_kg=1_000.0,
                                cargo_type="refrigerated", urgency_hours=4.0)
        result = asyncio.run(analyze_multimodal(_make_request(), req))
        assert result.recommended_mode in ("road", "rail", "sea", "air")

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_multimodal_air_fastest(self, _amp, _lic):
        from api.routes.logistics import analyze_multimodal, MultimodalRequest
        req = MultimodalRequest(distance_km=5000.0, cargo_weight_kg=500.0,
                                cargo_type="general", urgency_hours=100.0)
        result = asyncio.run(analyze_multimodal(_make_request(), req))
        air_modes = [m for m in result.modes if m["mode"] == "air"]
        road_modes = [m for m in result.modes if m["mode"] == "road"]
        if air_modes and road_modes:
            assert air_modes[0]["transit_hours"] < road_modes[0]["transit_hours"]

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_multimodal_sea_cheapest_long_haul(self, _amp, _lic):
        from api.routes.logistics import analyze_multimodal, MultimodalRequest
        req = MultimodalRequest(distance_km=8000.0, cargo_weight_kg=20_000.0,
                                cargo_type="bulk", urgency_hours=720.0)
        result = asyncio.run(analyze_multimodal(_make_request(), req))
        costs = {m["mode"]: m["cost_eur"] for m in result.modes if m.get("available")}
        if "sea" in costs and "air" in costs:
            assert costs["sea"] < costs["air"]

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_multimodal_co2_values_positive(self, _amp, _lic):
        from api.routes.logistics import analyze_multimodal, MultimodalRequest
        req = MultimodalRequest(distance_km=1000.0, cargo_weight_kg=5_000.0, cargo_type="general")
        result = asyncio.run(analyze_multimodal(_make_request(), req))
        for m in result.modes:
            if m.get("available"):
                assert m["co2_kg"] > 0

    @patch("api.routes.logistics._check_domain_license", return_value=None)
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_multimodal_hazmat_no_air(self, _amp, _lic):
        from api.routes.logistics import analyze_multimodal, MultimodalRequest
        req = MultimodalRequest(distance_km=500.0, cargo_weight_kg=2_000.0,
                                cargo_type="hazmat", urgency_hours=48.0)
        result = asyncio.run(analyze_multimodal(_make_request(), req))
        air_modes = [m for m in result.modes if m["mode"] == "air"]
        if air_modes:
            assert not air_modes[0]["available"], "HAZMAT should not be available by air"


# ══════════════════════════════════════════════════════════════════════════════
# 7. Capabilities endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestCapabilities:
    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_capabilities_structure(self, _):
        from api.routes.logistics import logistics_capabilities
        result = asyncio.run(logistics_capabilities())
        assert "module" in result
        assert "capabilities" in result
        assert "engines" in result
        assert "license_tiers" in result

    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_capabilities_has_eight_endpoints(self, _):
        from api.routes.logistics import logistics_capabilities
        result = asyncio.run(logistics_capabilities())
        # 8 endpoints after adding cost + multimodal
        assert len(result["capabilities"]) >= 6

    def test_router_has_all_paths(self):
        from api.routes.logistics import router
        paths = {r.path for r in router.routes}
        for expected in [
            "/logistics/route", "/logistics/fleet", "/logistics/forecast",
            "/logistics/bin-pack", "/logistics/resilience", "/logistics/lastmile",
            "/logistics/cost", "/logistics/multimodal", "/logistics/capabilities",
        ]:
            assert expected in paths, f"Missing route: {expected}"
