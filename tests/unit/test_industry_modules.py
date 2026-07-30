"""
Unit tests for industry modules: Logistics, Finance, Defense, Pharma

Tests verify:
- Module imports and router registration
- Request/response model validation (using actual model structures)
- Core computation helpers (_amplitude, _dominant/_dom)
- Capabilities endpoints (no Request object needed)
- Engine routing constants

Author: Inventor Mironov Mykhailo Viktorovych
"""

import asyncio
import math
import pytest
from unittest.mock import patch

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ──────────────────────────────────────────────────────────────────────────────
# LOGISTICS
# ──────────────────────────────────────────────────────────────────────────────

class TestLogisticsModule:

    def test_import(self):
        from api.routes import logistics
        assert hasattr(logistics, "router")

    def test_router_paths(self):
        from api.routes.logistics import router
        paths = {r.path for r in router.routes}
        assert "/logistics/route" in paths
        assert "/logistics/fleet" in paths
        assert "/logistics/forecast" in paths
        assert "/logistics/capabilities" in paths

    def test_amplitude_helper_small(self):
        from api.routes.logistics import _amplitude
        prob, x, y, label = _amplitude(10)
        assert 0.0 <= prob <= 1.0
        assert isinstance(label, str)

    def test_amplitude_helper_medium(self):
        from api.routes.logistics import _amplitude
        prob, x, y, label = _amplitude(512)
        assert 0.0 <= prob <= 1.0

    def test_dominant_amp_y_dominated(self):
        from api.routes.logistics import _dominant
        result = _dominant(x=0.001, y=0.999)
        assert result == pytest.approx(0.999, abs=1e-9)

    def test_dominant_amp_x_dominated(self):
        from api.routes.logistics import _dominant
        result = _dominant(x=0.8, y=0.2)
        assert result == pytest.approx(0.8, abs=1e-9)

    def test_route_request_model(self):
        from api.routes.logistics import RouteRequest, Location
        req = RouteRequest(
            locations=[
                Location(lat=50.45, lon=30.52, label="Kyiv"),
                Location(lat=49.84, lon=24.03, label="Lviv"),
                Location(lat=46.97, lon=31.99, label="Mykolaiv"),
            ],
            num_vehicles=2,
            optimize_for="balanced",
        )
        assert req.num_vehicles == 2
        assert len(req.locations) == 3

    def test_fleet_request_model(self):
        from api.routes.logistics import FleetRequest, VehicleData
        req = FleetRequest(
            vehicles=[
                VehicleData(
                    vehicle_id="truck1",
                    mileage_km=150_000,
                    last_service_km=145_000,
                    fuel_consumption_l_100km=12.5,
                    avg_load_pct=80.0,
                )
            ],
            forecast_days=30,
        )
        assert len(req.vehicles) == 1
        assert req.forecast_days == 30

    def test_forecast_request_model(self):
        from api.routes.logistics import ForecastRequest, DemandPoint
        req = ForecastRequest(
            history=[
                DemandPoint(period="2026-01", value=120.0),
                DemandPoint(period="2026-02", value=135.0),
                DemandPoint(period="2026-03", value=110.0),
            ],
            horizon=7,
        )
        assert req.horizon == 7

    @patch("api.routes.logistics._amplitude", side_effect=_fake_amplitude)
    def test_capabilities_endpoint(self, _):
        from api.routes.logistics import logistics_capabilities
        result = asyncio.run(logistics_capabilities())
        assert "module" in result


# ──────────────────────────────────────────────────────────────────────────────
# FINANCE
# ──────────────────────────────────────────────────────────────────────────────

class TestFinanceModule:

    def test_import(self):
        from api.routes import finance
        assert hasattr(finance, "router")

    def test_router_paths(self):
        from api.routes.finance import router
        paths = {r.path for r in router.routes}
        assert "/finance/fraud" in paths
        assert "/finance/portfolio" in paths
        assert "/finance/risk" in paths
        assert "/finance/capabilities" in paths

    def test_amplitude_helper_large(self):
        from api.routes.finance import _amplitude
        prob, x, y, label = _amplitude(1000)
        assert 0.0 <= prob <= 1.0
        assert label in (
            "rust_native", "wasm_log_tensor",
            "wasm_unlimited_sovereign", "python_fallback",
            "asymptotic_crossover",
        )

    def test_dominant_amp(self):
        from api.routes.finance import _dominant
        assert _dominant(0.0, 1.0) == pytest.approx(1.0)
        assert _dominant(1.0, 0.0) == pytest.approx(1.0)
        assert _dominant(0.6, 0.8) == pytest.approx(0.8)

    def test_fraud_request_model(self):
        from api.routes.finance import FraudRequest, Transaction
        req = FraudRequest(
            transactions=[
                Transaction(
                    tx_id="tx001",
                    amount=1500.0,
                    merchant_category="electronics",
                    country_code="UA",
                    hour_of_day=2,
                    is_online=True,
                )
            ],
            sensitivity="balanced",
        )
        assert len(req.transactions) == 1

    def test_portfolio_request_model(self):
        from api.routes.finance import PortfolioRequest, Asset
        req = PortfolioRequest(
            assets=[
                Asset(symbol="AAPL", expected_return_pct=12.0,
                      volatility_pct=20.0),
                Asset(symbol="MSFT", expected_return_pct=15.0,
                      volatility_pct=22.0),
            ],
            budget=100_000.0,
            risk_tolerance="moderate",
        )
        assert len(req.assets) == 2

    def test_risk_request_model(self):
        from api.routes.finance import RiskRequest, RiskPosition
        req = RiskRequest(
            positions=[
                RiskPosition(symbol="BTC", weight_pct=30.0,
                             volatility_pct=80.0, beta=1.5),
                RiskPosition(symbol="ETH", weight_pct=70.0,
                             volatility_pct=90.0, beta=1.8),
            ],
            portfolio_value=1_000_000.0,
            confidence_level_pct=95.0,
        )
        assert req.confidence_level_pct == 95.0

    @patch("api.routes.finance._amplitude", side_effect=_fake_amplitude)
    def test_capabilities_endpoint(self, _):
        from api.routes.finance import finance_capabilities
        result = asyncio.run(finance_capabilities())
        assert "module" in result


# ──────────────────────────────────────────────────────────────────────────────
# DEFENSE — module spun off into a separate private repository (civilian split,
# see CLAUDE.md); api/routes/defense.py no longer exists in this repo.
# ──────────────────────────────────────────────────────────────────────────────


# ──────────────────────────────────────────────────────────────────────────────
# PHARMA
# ──────────────────────────────────────────────────────────────────────────────

class TestPharmaModule:

    def test_import(self):
        from api.routes import pharma
        assert hasattr(pharma, "router")

    def test_router_paths(self):
        from api.routes.pharma import router
        paths = {r.path for r in router.routes}
        assert "/pharma/screen" in paths
        assert "/pharma/fold" in paths
        assert "/pharma/vqe" in paths
        assert "/pharma/admet" in paths
        assert "/pharma/capabilities" in paths

    def test_amplitude_helper(self):
        from api.routes.pharma import _amplitude
        prob, x, y, label = _amplitude(100)
        assert 0.0 <= prob <= 1.0
        assert isinstance(label, str)

    def test_dom_y_dominated(self):
        """For large qubits y≈1, x≈0 — _dom must return y."""
        from api.routes.pharma import _dom
        assert _dom(x=0.001, y=0.999) == pytest.approx(0.999, abs=1e-9)

    def test_dom_x_dominated(self):
        from api.routes.pharma import _dom
        assert _dom(x=0.8, y=0.2) == pytest.approx(0.8, abs=1e-9)

    def test_screen_request_model(self):
        from api.routes.pharma import ScreenRequest, Compound
        req = ScreenRequest(
            compounds=[
                Compound(
                    id="aspirin",
                    smiles="CC(=O)Oc1ccccc1C(=O)O",
                    molecular_weight=180.16,
                    logp=1.19,
                    hbd=1,
                    hba=4,
                    rotatable_bonds=3,
                ),
                Compound(
                    id="ibuprofen",
                    molecular_weight=206.28,
                    logp=3.97,
                    hbd=1,
                    hba=2,
                    rotatable_bonds=4,
                ),
            ],
            target_protein="COX-2",
            binding_threshold_kcal=-7.0,
        )
        assert len(req.compounds) == 2
        assert req.target_protein == "COX-2"

    def test_fold_request_model(self):
        from api.routes.pharma import FoldRequest
        req = FoldRequest(
            sequence="ACDEFGHIKLMNPQRSTVWY",
            ph=7.4,
            temperature_k=310.0,
            include_dynamics=False,
        )
        assert req.ph == pytest.approx(7.4)
        assert req.temperature_k == pytest.approx(310.0)

    def test_vqe_request_model_h2(self):
        from api.routes.pharma import VQERequest
        req = VQERequest(molecule="H2")
        assert req.molecule == "H2"

    def test_vqe_request_model_lih(self):
        from api.routes.pharma import VQERequest
        req = VQERequest(molecule="LiH", basis_set="sto-3g",
                         max_iterations=100)
        assert req.molecule == "LiH"
        assert req.basis_set == "sto-3g"

    def test_reference_energies_all_negative(self):
        """All VQE reference ground state energies must be negative (Hartree)."""
        from api.routes.pharma import _REFERENCE_ENERGIES
        for mol, energy in _REFERENCE_ENERGIES.items():
            assert energy < 0, f"{mol} ground state energy must be negative"

    def test_reference_energies_h2_range(self):
        """H2 ground state energy ≈ -1.1175 Hartree."""
        from api.routes.pharma import _REFERENCE_ENERGIES
        e = _REFERENCE_ENERGIES.get("H2") or _REFERENCE_ENERGIES.get("h2")
        assert e is not None, "H2 must be in reference energies"
        assert -2.0 < e < -0.5

    def test_count_electrons(self):
        """_count_electrons returns positive int for valid sequences."""
        from api.routes.pharma import _count_electrons
        n = _count_electrons("H2")
        assert isinstance(n, int)
        assert n > 0

    @patch("api.routes.pharma._amplitude", side_effect=_fake_amplitude)
    def test_capabilities_endpoint(self, _):
        from api.routes.pharma import pharma_capabilities
        result = asyncio.run(pharma_capabilities())
        assert "module" in result


# ──────────────────────────────────────────────────────────────────────────────
# Cross-module: engine routing thresholds
# ──────────────────────────────────────────────────────────────────────────────

class TestEngineRouting:
    """Verify all modules use consistent engine thresholds."""

    @pytest.mark.parametrize("module_name,rust_attr,wasm_attr", [
        ("api.routes.logistics", "_RUST_MAX_QUBITS", "_WASM_MAX_QUBITS"),
        ("api.routes.finance",   "_RUST_MAX_QUBITS", "_WASM_MAX_QUBITS"),
        ("api.routes.pharma",    "_RUST_MAX",        "_WASM_MAX"),
    ])
    def test_rust_threshold(self, module_name, rust_attr, wasm_attr):
        import importlib
        mod = importlib.import_module(module_name)
        assert getattr(mod, rust_attr) == 1_023

    @pytest.mark.parametrize("module_name,rust_attr,wasm_attr", [
        ("api.routes.logistics", "_RUST_MAX_QUBITS", "_WASM_MAX_QUBITS"),
        ("api.routes.finance",   "_RUST_MAX_QUBITS", "_WASM_MAX_QUBITS"),
        ("api.routes.pharma",    "_RUST_MAX",        "_WASM_MAX"),
    ])
    def test_wasm_threshold(self, module_name, rust_attr, wasm_attr):
        import importlib
        mod = importlib.import_module(module_name)
        assert getattr(mod, wasm_attr) == 5_000_000_000

    @pytest.mark.parametrize("module_name", [
        "api.routes.logistics",
        "api.routes.finance",
        "api.routes.pharma",
    ])
    def test_amplitude_returns_tuple_of_4(self, module_name):
        import importlib
        mod = importlib.import_module(module_name)
        result = mod._amplitude(100)
        assert len(result) == 4
        prob, x, y, label = result
        assert 0.0 <= prob <= 1.0
        assert isinstance(label, str)
