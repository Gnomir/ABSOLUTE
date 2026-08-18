"""
Unit tests for mcp_server/server.py — _dispatch() branches.

All external HTTP calls (api.post / api.get / pubchem.*) are mocked so the
tests run without Docker or any live services.

Coverage:
  - aqoe_compute         — routes to /optimize
  - pharma_screen        — IC50/pIC50/QED/hERG fields via setdefault (Reality Upgrade v2.0)
  - vqe_calculate        — BUG-01 fix: routes to /chemistry NOT /pharma-chem/analyze
    * standard molecule (vqe_compute / bond_analysis / electronegativity / …)
    * reaction_kinetics  → reaction + temperature_k fields
    * reaction_enthalpy  → reactants/products split via '->'
    * mol_properties
    * .result unwrap
    * basis_set passthrough
  - pubchem_search       — delegates to pubchem module, wraps result
  - pubchem_similar      — delegates to pubchem module, wraps result
  - optimize_logistics   — all 6 operations: route_optimize, vrptw, multimodal, cost_calc,
                           fleet_optimize, demand_forecast; unknown op → error dict
  - optimize_finance     — all 7 operations: portfolio_optimize, fraud_detect, risk_assess,
                           var_calculate, black_scholes, fixed_income, credit_risk;
                           unknown op → error dict
  - certify_result       — BUG-03 fix: calls /compliance/article9/assess → /certify;
                           auto-chains holomisha; holomisha failure handled non-fatally
  - holomisha_verify     — parametric task_type passed through
  - aqoe_benchmark       — fetches /benchmark/history + recent_runs; history failure handled
  - unknown tool         — raises ValueError
"""

import sys
import os
import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

# ── Add mcp_server/ to path so we can import _dispatch directly ──────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "mcp_server"))

# mcp package may not be installed in test env → stub it out before importing server
for _pkg in ("mcp", "mcp.server", "mcp.server.stdio", "mcp.types"):
    if _pkg not in sys.modules:
        _mod = MagicMock()
        sys.modules[_pkg] = _mod

# Now we can import _dispatch from the server module
import importlib
import types as _types

# Build a minimal stub for the mcp.server.Server decorator so the module loads
_mcp_stub = MagicMock()
_mcp_stub.Server.return_value = MagicMock()
sys.modules["mcp"] = _mcp_stub
sys.modules["mcp.server"] = _mcp_stub
sys.modules["mcp.server.stdio"] = _mcp_stub
sys.modules["mcp.types"] = _mcp_stub

# Stub _pubchem before importing server
_pubchem_stub = MagicMock()
_pubchem_stub.search_by_name = AsyncMock(return_value=[])
_pubchem_stub.get_similar = AsyncMock(return_value=[])
sys.modules["_pubchem"] = _pubchem_stub

# Stub _api before importing server
_api_stub = MagicMock()
_api_stub.post = AsyncMock(return_value={})
_api_stub.get = AsyncMock(return_value={})
sys.modules["_api"] = _api_stub

# Now import _dispatch (forces re-import to pick up stubs)
if "server" in sys.modules:
    del sys.modules["server"]

import server as _srv  # noqa: E402  (mcp_server/server.py)

_dispatch = _srv._dispatch


# ── Helpers ───────────────────────────────────────────────────────────────────

def run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def reset_mocks():
    _api_stub.post.reset_mock()
    _api_stub.get.reset_mock()
    _pubchem_stub.search_by_name.reset_mock()
    _pubchem_stub.get_similar.reset_mock()


# ══════════════════════════════════════════════════════════════════════════════
# aqoe_compute
# ══════════════════════════════════════════════════════════════════════════════

class TestAqoeCompute:

    def setup_method(self):
        reset_mocks()
        _api_stub.post.return_value = {"amplitude": 0.87, "engine": "rust_native"}

    def test_routes_to_optimize(self):
        run(_dispatch("aqoe_compute", {"qubits": 100, "targets": [0.5]}))
        call_path = _api_stub.post.call_args[0][0]
        assert call_path == "/optimize"

    def test_passes_qubit_count(self):
        run(_dispatch("aqoe_compute", {"qubits": 512, "targets": [0.3, 0.7]}))
        body = _api_stub.post.call_args[0][1]
        assert body["qubit_count"] == 512

    def test_targets_encoded_as_locations(self):
        run(_dispatch("aqoe_compute", {"qubits": 10, "targets": [0.1, 0.9]}))
        body = _api_stub.post.call_args[0][1]
        locs = body["locations"]
        assert locs[0][0] == pytest.approx(0.1)
        assert locs[1][0] == pytest.approx(0.9)

    def test_returns_api_response(self):
        result = run(_dispatch("aqoe_compute", {"qubits": 64, "targets": [0.5]}))
        assert result["engine"] == "rust_native"


# ══════════════════════════════════════════════════════════════════════════════
# pharma_screen
# ══════════════════════════════════════════════════════════════════════════════

class TestPharmaScreen:

    def setup_method(self):
        reset_mocks()

    def test_routes_to_pharma_screen(self):
        # /pharma/screen-smiles, not /pharma/screen -- fixed 2026-08-01 (see
        # server.py's own comment on the pharma_screen handler): routing
        # through /pharma/screen with hand-built Compound dicts gave every
        # compound in a batch an identical hardcoded molecular_weight=300.0
        # placeholder; screen-smiles estimates real per-SMILES descriptors
        # server-side instead. This test asserted the old, buggy endpoint.
        _api_stub.post.return_value = {"hits": [], "total_screened": 0}
        run(_dispatch("pharma_screen", {"smiles_list": ["CC(=O)O"]}))
        assert _api_stub.post.call_args[0][0] == "/pharma/screen-smiles"

    def test_ic50_field_added_to_hits(self):
        _api_stub.post.return_value = {
            "hits": [{"smiles": "CC(=O)O", "binding_energy": -9.1}]
        }
        result = run(_dispatch("pharma_screen", {"smiles_list": ["CC(=O)O"]}))
        hit = result["hits"][0]
        assert "ic50_nm" in hit
        assert "pic50" in hit
        assert "qed_score" in hit
        assert "drug_potency_class" in hit

    def test_ic50_field_preserved_if_already_set(self):
        _api_stub.post.return_value = {
            "hits": [{"smiles": "CC", "binding_energy": -8.5, "ic50_nm": 42.0}]
        }
        result = run(_dispatch("pharma_screen", {"smiles_list": ["CC"]}))
        assert result["hits"][0]["ic50_nm"] == 42.0  # setdefault should not overwrite

    def test_herg_risk_field_added(self):
        _api_stub.post.return_value = {
            "hits": [{"smiles": "C1CCCCC1", "herg_risk": "HIGH"}]
        }
        result = run(_dispatch("pharma_screen", {"smiles_list": ["C1CCCCC1"]}))
        assert result["hits"][0]["herg_risk"] == "HIGH"

    def test_default_target_protein(self):
        _api_stub.post.return_value = {"hits": []}
        run(_dispatch("pharma_screen", {"smiles_list": ["C"]}))
        body = _api_stub.post.call_args[0][1]
        assert body["target_protein"] == "ACE2"

    def test_custom_target_protein(self):
        _api_stub.post.return_value = {"hits": []}
        run(_dispatch("pharma_screen", {
            "smiles_list": ["C"],
            "target_protein": "SARS-CoV-2_protease",
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["target_protein"] == "SARS-CoV-2_protease"

    def test_no_hits_key_handled(self):
        _api_stub.post.return_value = {"total_screened": 0}
        result = run(_dispatch("pharma_screen", {"smiles_list": ["C"]}))
        assert "total_screened" in result  # no crash if hits key absent


# ══════════════════════════════════════════════════════════════════════════════
# vqe_calculate — BUG-01 fixes
# ══════════════════════════════════════════════════════════════════════════════

class TestVqeCalculate:

    def setup_method(self):
        reset_mocks()
        _api_stub.post.return_value = {
            "status": "success",
            "result": {
                "ground_state_energy_hartree": -75.01,
                "homo_lumo_gap_ev": 7.2,
                "qubits_used": 10,
            }
        }

    # ── BUG-01 core: must route to /chemistry, NOT /pharma-chem/analyze ───────

    def test_routes_to_chemistry_not_pharma_chem(self):
        run(_dispatch("vqe_calculate", {"molecule": "H2O", "operation": "vqe_compute"}))
        call_path = _api_stub.post.call_args[0][0]
        assert call_path == "/chemistry"
        assert "pharma-chem" not in call_path

    def test_never_routes_to_pharma_chem_analyze(self):
        for op in ("bond_analysis", "electronegativity", "ionization_potential", "mol_properties"):
            reset_mocks()
            _api_stub.post.return_value = {"result": {}}
            run(_dispatch("vqe_calculate", {"molecule": "CO2", "operation": op}))
            path = _api_stub.post.call_args[0][0]
            assert path == "/chemistry", f"Expected /chemistry for op={op}, got {path}"

    # ── result unwrap ─────────────────────────────────────────────────────────

    def test_unwraps_result_wrapper(self):
        result = run(_dispatch("vqe_calculate", {"molecule": "H2O", "operation": "vqe_compute"}))
        assert "ground_state_energy_hartree" in result
        assert "status" not in result  # top-level wrapper should be stripped

    def test_falls_back_if_no_result_key(self):
        _api_stub.post.return_value = {"custom_key": "value"}
        result = run(_dispatch("vqe_calculate", {"molecule": "N2", "operation": "vqe_compute"}))
        assert result.get("custom_key") == "value"

    # ── standard molecule operations ──────────────────────────────────────────

    def test_molecule_field_sent_for_vqe_compute(self):
        run(_dispatch("vqe_calculate", {"molecule": "H2O", "operation": "vqe_compute"}))
        body = _api_stub.post.call_args[0][1]
        assert body["molecule"] == "H2O"
        assert body["operation"] == "vqe_compute"

    def test_basis_set_passthrough(self):
        run(_dispatch("vqe_calculate", {
            "molecule": "C6H6", "operation": "vqe_compute", "basis_set": "6-31g"
        }))
        body = _api_stub.post.call_args[0][1]
        assert body.get("basis_set") == "6-31g"

    def test_no_basis_set_when_not_provided(self):
        run(_dispatch("vqe_calculate", {"molecule": "H2", "operation": "bond_analysis"}))
        body = _api_stub.post.call_args[0][1]
        assert "basis_set" not in body

    # ── reaction_kinetics ─────────────────────────────────────────────────────

    def test_reaction_kinetics_uses_reaction_field(self):
        run(_dispatch("vqe_calculate", {
            "molecule": "CH4+O2",
            "operation": "reaction_kinetics",
        }))
        body = _api_stub.post.call_args[0][1]
        assert body.get("reaction") == "CH4+O2"
        assert "molecule" not in body
        assert body["operation"] == "reaction_kinetics"

    def test_reaction_kinetics_default_temperature(self):
        run(_dispatch("vqe_calculate", {
            "molecule": "N2+H2",
            "operation": "reaction_kinetics",
        }))
        body = _api_stub.post.call_args[0][1]
        assert body.get("temperature_k") == pytest.approx(298.15)

    def test_reaction_kinetics_custom_temperature(self):
        run(_dispatch("vqe_calculate", {
            "molecule": "H2+O2",
            "operation": "reaction_kinetics",
            "temperature_k": 1200.0,
        }))
        body = _api_stub.post.call_args[0][1]
        assert body.get("temperature_k") == pytest.approx(1200.0)

    # ── reaction_enthalpy ─────────────────────────────────────────────────────

    def test_reaction_enthalpy_splits_arrow_notation(self):
        run(_dispatch("vqe_calculate", {
            "molecule": "CH4+2O2->CO2+2H2O",
            "operation": "reaction_enthalpy",
        }))
        body = _api_stub.post.call_args[0][1]
        assert "CH4" in body["reactants"]
        assert "CO2" in body["products"]
        assert "molecule" not in body

    def test_reaction_enthalpy_splits_multiple_reactants(self):
        run(_dispatch("vqe_calculate", {
            "molecule": "N2+3H2->2NH3",
            "operation": "reaction_enthalpy",
        }))
        body = _api_stub.post.call_args[0][1]
        assert "N2" in body["reactants"]
        assert "3H2" in body["reactants"]
        assert "2NH3" in body["products"]

    def test_reaction_enthalpy_no_arrow_fallback(self):
        run(_dispatch("vqe_calculate", {
            "molecule": "H2O",
            "operation": "reaction_enthalpy",
        }))
        body = _api_stub.post.call_args[0][1]
        # Without ->, both reactants and products contain the molecule
        assert "H2O" in body["reactants"]
        assert "H2O" in body["products"]

    # ── mol_properties ────────────────────────────────────────────────────────

    def test_mol_properties_sends_molecule_field(self):
        run(_dispatch("vqe_calculate", {"molecule": "C2H5OH", "operation": "mol_properties"}))
        body = _api_stub.post.call_args[0][1]
        assert body["molecule"] == "C2H5OH"
        assert body["operation"] == "mol_properties"


# ══════════════════════════════════════════════════════════════════════════════
# pubchem_search / pubchem_similar
# ══════════════════════════════════════════════════════════════════════════════

class TestPubChemTools:

    def setup_method(self):
        reset_mocks()

    def test_pubchem_search_delegates_to_module(self):
        _pubchem_stub.search_by_name.return_value = [
            {"name": "ibuprofen", "smiles": "CC(C)Cc1ccc(cc1)C(C)C(=O)O"}
        ]
        result = run(_dispatch("pubchem_search", {"query": "ibuprofen", "limit": 3}))
        _pubchem_stub.search_by_name.assert_called_once_with("ibuprofen", limit=3)
        assert result["query"] == "ibuprofen"
        assert result["found"] == 1

    def test_pubchem_search_default_limit(self):
        _pubchem_stub.search_by_name.return_value = []
        run(_dispatch("pubchem_search", {"query": "aspirin"}))
        _, kwargs = _pubchem_stub.search_by_name.call_args
        assert kwargs["limit"] == 5

    def test_pubchem_search_includes_source(self):
        _pubchem_stub.search_by_name.return_value = []
        result = run(_dispatch("pubchem_search", {"query": "glucose"}))
        assert "PubChem" in result.get("source", "")

    def test_pubchem_similar_delegates_to_module(self):
        _pubchem_stub.get_similar.return_value = ["CC(=O)O", "CC(=O)Oc1ccccc1"]
        result = run(_dispatch("pubchem_similar", {
            "smiles": "CC(=O)Oc1ccccc1C(=O)O",
            "similarity_threshold": 80,
            "limit": 10,
        }))
        _pubchem_stub.get_similar.assert_called_once_with(
            "CC(=O)Oc1ccccc1C(=O)O", threshold=80, limit=10
        )
        assert result["found"] == 2

    def test_pubchem_similar_default_params(self):
        _pubchem_stub.get_similar.return_value = []
        run(_dispatch("pubchem_similar", {"smiles": "C1CCCCC1"}))
        _, kwargs = _pubchem_stub.get_similar.call_args
        assert kwargs["threshold"] == 85
        assert kwargs["limit"] == 20


# ══════════════════════════════════════════════════════════════════════════════
# optimize_logistics
# ══════════════════════════════════════════════════════════════════════════════

class TestOptimizeLogistics:

    def setup_method(self):
        reset_mocks()
        _api_stub.post.return_value = {"status": "success", "total_distance_km": 300.0}

    def test_route_optimize_routes_to_logistics_route(self):
        run(_dispatch("optimize_logistics", {"operation": "route_optimize", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/logistics/route"

    def test_vrptw_routes_to_logistics_route(self):
        run(_dispatch("optimize_logistics", {
            "operation": "vrptw",
            "data": {"num_vehicles": 2, "avg_speed_kmh": 80.0},
        }))
        path = _api_stub.post.call_args[0][0]
        assert path == "/logistics/route"

    def test_vrptw_sends_vehicle_capacity(self):
        run(_dispatch("optimize_logistics", {
            "operation": "vrptw",
            "data": {"vehicle_capacity_kg": 5000.0},
        }))
        body = _api_stub.post.call_args[0][1]
        assert body.get("vehicle_capacity_kg") == pytest.approx(5000.0)

    def test_vrptw_default_optimize_for_time(self):
        run(_dispatch("optimize_logistics", {"operation": "vrptw", "data": {}}))
        body = _api_stub.post.call_args[0][1]
        assert body.get("optimize_for") == "time"

    def test_multimodal_routes_to_logistics_multimodal(self):
        run(_dispatch("optimize_logistics", {
            "operation": "multimodal",
            "data": {"origin": "Kyiv", "destination": "Warsaw"},
        }))
        assert _api_stub.post.call_args[0][0] == "/logistics/multimodal"

    def test_multimodal_passes_cargo_type(self):
        run(_dispatch("optimize_logistics", {
            "operation": "multimodal",
            "data": {"cargo_type": "hazmat", "weight_kg": 2500.0},
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["cargo_type"] == "hazmat"
        assert body["weight_kg"] == pytest.approx(2500.0)

    def test_cost_calc_routes_to_logistics_cost(self):
        run(_dispatch("optimize_logistics", {
            "operation": "cost_calc",
            "data": {"vehicle_type": "18t", "distance_km": 700.0, "toll_zone": "EU"},
        }))
        assert _api_stub.post.call_args[0][0] == "/logistics/cost"

    def test_cost_calc_passes_vehicle_type(self):
        run(_dispatch("optimize_logistics", {
            "operation": "cost_calc",
            "data": {"vehicle_type": "40t"},
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["vehicle_type"] == "40t"

    def test_fleet_optimize_routes_to_logistics_fleet(self):
        run(_dispatch("optimize_logistics", {"operation": "fleet_optimize", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/logistics/fleet"

    def test_demand_forecast_routes_to_logistics_forecast(self):
        run(_dispatch("optimize_logistics", {
            "operation": "demand_forecast",
            "data": {"history": [100, 110, 95], "horizon": 14},
        }))
        assert _api_stub.post.call_args[0][0] == "/logistics/forecast"

    def test_unknown_operation_returns_error_dict(self):
        result = run(_dispatch("optimize_logistics", {"operation": "quantum_teleport", "data": {}}))
        assert "error" in result
        assert "quantum_teleport" in result["error"]

    def test_missing_data_key_handled(self):
        run(_dispatch("optimize_logistics", {"operation": "route_optimize"}))
        assert _api_stub.post.call_args[0][0] == "/logistics/route"


# ══════════════════════════════════════════════════════════════════════════════
# optimize_finance
# ══════════════════════════════════════════════════════════════════════════════

class TestOptimizeFinance:

    def setup_method(self):
        reset_mocks()
        _api_stub.post.return_value = {"status": "success"}

    def test_portfolio_optimize_routes_to_finance_portfolio(self):
        run(_dispatch("optimize_finance", {"operation": "portfolio_optimize", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/finance/portfolio"

    def test_fraud_detect_routes_to_finance_fraud(self):
        run(_dispatch("optimize_finance", {"operation": "fraud_detect", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/finance/fraud"

    def test_risk_assess_routes_to_finance_risk(self):
        run(_dispatch("optimize_finance", {"operation": "risk_assess", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/finance/risk"

    # ── var_calculate ─────────────────────────────────────────────────────────

    def test_var_calculate_routes_to_finance_var(self):
        run(_dispatch("optimize_finance", {"operation": "var_calculate", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/finance/var"

    def test_var_calculate_default_confidence_levels(self):
        run(_dispatch("optimize_finance", {"operation": "var_calculate", "data": {}}))
        body = _api_stub.post.call_args[0][1]
        assert 0.95 in body["confidence_levels"]
        assert 0.99 in body["confidence_levels"]

    def test_var_calculate_default_10k_simulations(self):
        run(_dispatch("optimize_finance", {"operation": "var_calculate", "data": {}}))
        body = _api_stub.post.call_args[0][1]
        assert body["n_simulations"] == 10000

    def test_var_calculate_custom_portfolio_value(self):
        run(_dispatch("optimize_finance", {
            "operation": "var_calculate",
            "data": {"portfolio_value": 500000.0},
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["portfolio_value"] == pytest.approx(500000.0)

    def test_var_calculate_stress_test_enabled_by_default(self):
        run(_dispatch("optimize_finance", {"operation": "var_calculate", "data": {}}))
        body = _api_stub.post.call_args[0][1]
        assert body.get("include_stress_test") is True

    # ── black_scholes ─────────────────────────────────────────────────────────

    def test_black_scholes_routes_to_finance_blackscholes(self):
        run(_dispatch("optimize_finance", {"operation": "black_scholes", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/finance/blackscholes"

    def test_black_scholes_custom_params(self):
        run(_dispatch("optimize_finance", {
            "operation": "black_scholes",
            "data": {"spot": 150.0, "strike": 155.0, "volatility": 0.25, "option_type": "put"},
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["spot"] == pytest.approx(150.0)
        assert body["strike"] == pytest.approx(155.0)
        assert body["option_type"] == "put"

    def test_black_scholes_default_option_type_call(self):
        run(_dispatch("optimize_finance", {"operation": "black_scholes", "data": {}}))
        body = _api_stub.post.call_args[0][1]
        assert body.get("option_type") == "call"

    # ── fixed_income ──────────────────────────────────────────────────────────

    def test_fixed_income_routes_to_finance_fixed_income(self):
        run(_dispatch("optimize_finance", {"operation": "fixed_income", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/finance/fixed-income"

    def test_fixed_income_custom_params(self):
        run(_dispatch("optimize_finance", {
            "operation": "fixed_income",
            "data": {"face_value": 10000.0, "coupon_rate": 0.07, "periods": 20},
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["face_value"] == pytest.approx(10000.0)
        assert body["coupon_rate"] == pytest.approx(0.07)
        assert body["periods"] == 20

    def test_fixed_income_default_frequency(self):
        run(_dispatch("optimize_finance", {"operation": "fixed_income", "data": {}}))
        body = _api_stub.post.call_args[0][1]
        assert body.get("frequency") == 2  # semi-annual

    # ── credit_risk ───────────────────────────────────────────────────────────

    def test_credit_risk_routes_to_finance_credit_risk(self):
        run(_dispatch("optimize_finance", {"operation": "credit_risk", "data": {}}))
        assert _api_stub.post.call_args[0][0] == "/finance/credit-risk"

    def test_credit_risk_custom_params(self):
        run(_dispatch("optimize_finance", {
            "operation": "credit_risk",
            "data": {
                "borrower_name": "Acme Corp",
                "total_assets": 5000000.0,
                "total_liabilities": 2500000.0,
                "collateral_type": "equipment",
            },
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["borrower_name"] == "Acme Corp"
        assert body["collateral_type"] == "equipment"

    def test_credit_risk_default_collateral_real_estate(self):
        run(_dispatch("optimize_finance", {"operation": "credit_risk", "data": {}}))
        body = _api_stub.post.call_args[0][1]
        assert body.get("collateral_type") == "real_estate"

    # ── unknown operation ─────────────────────────────────────────────────────

    def test_unknown_operation_returns_error_dict(self):
        result = run(_dispatch("optimize_finance", {"operation": "moon_farming", "data": {}}))
        assert "error" in result
        assert "moon_farming" in result["error"]

    def test_missing_data_key_handled(self):
        run(_dispatch("optimize_finance", {"operation": "portfolio_optimize"}))
        assert _api_stub.post.call_args[0][0] == "/finance/portfolio"


# ══════════════════════════════════════════════════════════════════════════════
# certify_result — BUG-03 fix
# ══════════════════════════════════════════════════════════════════════════════

class TestCertifyResult:

    def setup_method(self):
        reset_mocks()

    def _setup_success(self):
        # assess returns assessment_id, certify returns certificate, holomisha returns verify
        def _post_side_effect(path, body):
            if path == "/compliance/article9/assess":
                return {"assessment_id": "asmt-123", "checks_passed": 12}
            if path == "/compliance/article9/certify":
                return {"certificate_id": "cert-abc", "immutable_hash": "sha256:abc"}
            if path == "/synergy/verify-architecture":
                return {"verified": True, "certainty": 0.995, "complexity": "O(√N)"}
            return {}

        async def _async_side(path, body):
            return _post_side_effect(path, body)

        _api_stub.post.side_effect = _async_side

    def test_calls_compliance_assess_first(self):
        self._setup_success()
        run(_dispatch("certify_result", {
            "computation_result": {"system_id": "test-sys", "amplitude": 0.9},
            "domain": "pharma",
        }))
        calls = [c[0][0] for c in _api_stub.post.call_args_list]
        assert calls[0] == "/compliance/article9/assess"

    def test_calls_compliance_certify_second(self):
        self._setup_success()
        run(_dispatch("certify_result", {
            "computation_result": {"system_id": "test-sys"},
            "domain": "general",
        }))
        calls = [c[0][0] for c in _api_stub.post.call_args_list]
        assert "/compliance/article9/certify" in calls

    def test_certify_body_has_assessment_id(self):
        self._setup_success()
        run(_dispatch("certify_result", {
            "computation_result": {"system_id": "test-sys"},
        }))
        certify_call = next(
            c for c in _api_stub.post.call_args_list
            if c[0][0] == "/compliance/article9/certify"
        )
        assert certify_call[0][1]["assessment_id"] == "asmt-123"

    def test_returns_certificate_with_holomisha_fields(self):
        self._setup_success()
        result = run(_dispatch("certify_result", {
            "computation_result": {"system_id": "s", "amplitude": 0.95, "qubits": 512},
            "domain": "finance",
        }))
        assert result.get("certificate_id") == "cert-abc"
        assert "holomisha_certainty" in result
        assert "holomisha_verified" in result

    def test_holomisha_certainty_set_from_verify(self):
        self._setup_success()
        result = run(_dispatch("certify_result", {
            "computation_result": {"amplitude": 0.95, "qubits": 100},
        }))
        assert result.get("holomisha_certainty") == pytest.approx(0.995)
        assert result.get("holomisha_verified") is True

    def test_holomisha_failure_non_fatal(self):
        """If holomisha fails, cert is still returned with holomisha_verified=False."""
        async def _post_side(path, body):
            if path == "/compliance/article9/assess":
                return {"assessment_id": "asmt-999"}
            if path == "/compliance/article9/certify":
                return {"certificate_id": "cert-xyz"}
            if path == "/synergy/verify-architecture":
                raise RuntimeError("holomisha down")
            return {}

        _api_stub.post.side_effect = _post_side
        result = run(_dispatch("certify_result", {
            "computation_result": {"amplitude": 0.9, "qubits": 50},
        }))
        assert result.get("certificate_id") == "cert-xyz"
        assert result.get("holomisha_verified") is False
        assert result.get("holomisha_certainty") is None

    def test_no_assessment_id_returns_assess_response(self):
        """If assess returns no assessment_id, return the assess response directly."""
        async def _post_side(path, body):
            if path == "/compliance/article9/assess":
                return {"error": "license required"}
            return {}

        _api_stub.post.side_effect = _post_side
        result = run(_dispatch("certify_result", {
            "computation_result": {"amplitude": 0.5},
        }))
        assert result.get("error") == "license required"
        # Should NOT have called /certify
        calls = [c[0][0] for c in _api_stub.post.call_args_list]
        assert "/compliance/article9/certify" not in calls

    def test_domain_passed_to_assess(self):
        self._setup_success()
        run(_dispatch("certify_result", {
            "computation_result": {"system_id": "s"},
            "domain": "defense",
        }))
        assess_body = _api_stub.post.call_args_list[0][0][1]
        assert assess_body["domain"] == "defense"


# ══════════════════════════════════════════════════════════════════════════════
# holomisha_verify — parametric task_type
# ══════════════════════════════════════════════════════════════════════════════

class TestHolomishaVerify:

    def setup_method(self):
        reset_mocks()
        _api_stub.post.return_value = {
            "verified": True,
            "certainty": 0.995,
            "complexity": "O(√N)",
        }

    def test_routes_to_synergy_verify_architecture(self):
        run(_dispatch("holomisha_verify", {"amplitude": 0.87, "qubits": 100}))
        assert _api_stub.post.call_args[0][0] == "/synergy/verify-architecture"

    def test_default_task_type_optimization(self):
        run(_dispatch("holomisha_verify", {"amplitude": 0.87, "qubits": 100}))
        body = _api_stub.post.call_args[0][1]
        assert body.get("task_type") == "optimization"

    def test_custom_task_type_pharma(self):
        run(_dispatch("holomisha_verify", {
            "amplitude": 0.92, "qubits": 512, "task_type": "pharma"
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["task_type"] == "pharma"

    def test_custom_task_type_defense(self):
        run(_dispatch("holomisha_verify", {
            "amplitude": 0.80, "qubits": 1000, "task_type": "defense"
        }))
        body = _api_stub.post.call_args[0][1]
        assert body["task_type"] == "defense"

    def test_all_supported_task_types(self):
        task_types = [
            "optimization", "pharma", "logistics", "finance",
            "defense", "government", "chemistry", "general",
        ]
        for tt in task_types:
            reset_mocks()
            _api_stub.post.return_value = {"verified": True, "certainty": 0.99}
            run(_dispatch("holomisha_verify", {
                "amplitude": 0.88, "qubits": 100, "task_type": tt
            }))
            body = _api_stub.post.call_args[0][1]
            assert body["task_type"] == tt

    def test_amplitude_and_qubits_passed(self):
        run(_dispatch("holomisha_verify", {"amplitude": 0.75, "qubits": 2048}))
        body = _api_stub.post.call_args[0][1]
        assert body["amplitude"] == pytest.approx(0.75)
        assert body["architecture"]["qubits"] == 2048

    def test_returns_verify_response(self):
        result = run(_dispatch("holomisha_verify", {"amplitude": 0.9, "qubits": 512}))
        assert result.get("verified") is True
        assert result.get("certainty") == pytest.approx(0.995)


# ══════════════════════════════════════════════════════════════════════════════
# aqoe_benchmark
# ══════════════════════════════════════════════════════════════════════════════

class TestAqoeBenchmark:

    def setup_method(self):
        reset_mocks()

    def _setup_benchmark(self, runs=None):
        _api_stub.get.side_effect = [
            {  # /benchmark/specs
                "rust_native_ops_per_sec": 363_600_000,
                "wasm_ops_per_sec": 14_600_000,
                "speedup": 24.9,
            },
            {  # /benchmark/history?limit=5
                "runs": runs or [
                    {"id": 1, "rust_peak_ops": 360_000_000},
                    {"id": 2, "rust_peak_ops": 355_000_000},
                ]
            }
        ]

    def test_fetches_benchmark_specs(self):
        self._setup_benchmark()
        run(_dispatch("aqoe_benchmark", {}))
        first_get = _api_stub.get.call_args_list[0]
        assert first_get[0][0] == "/benchmark/specs"

    def test_fetches_benchmark_history_limit_5(self):
        self._setup_benchmark()
        run(_dispatch("aqoe_benchmark", {}))
        history_call = _api_stub.get.call_args_list[1]
        assert history_call[0][0] == "/benchmark/history"
        assert history_call[0][1] == {"limit": 5}

    def test_recent_runs_in_response(self):
        self._setup_benchmark()
        result = run(_dispatch("aqoe_benchmark", {}))
        assert "recent_runs" in result
        assert len(result["recent_runs"]) > 0

    def test_recent_runs_capped_at_3(self):
        self._setup_benchmark(runs=[
            {"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}, {"id": 5}
        ])
        result = run(_dispatch("aqoe_benchmark", {}))
        assert len(result["recent_runs"]) <= 3

    def test_history_failure_returns_empty_recent_runs(self):
        async def _get_side(path, params=None):
            if path == "/benchmark/specs":
                return {"rust_native_ops_per_sec": 300_000_000}
            raise RuntimeError("history unavailable")

        _api_stub.get.side_effect = _get_side
        result = run(_dispatch("aqoe_benchmark", {}))
        assert result.get("recent_runs") == []
        assert result.get("rust_native_ops_per_sec") == 300_000_000

    def test_handles_history_key_as_runs(self):
        _api_stub.get.side_effect = [
            {"rust_native_ops_per_sec": 200_000_000},
            {"history": [{"id": 10}, {"id": 11}]},  # 'history' key instead of 'runs'
        ]
        result = run(_dispatch("aqoe_benchmark", {}))
        assert len(result["recent_runs"]) == 2

    def test_specs_values_in_response(self):
        self._setup_benchmark()
        result = run(_dispatch("aqoe_benchmark", {}))
        assert result.get("rust_native_ops_per_sec") == 363_600_000
        assert result.get("speedup") == pytest.approx(24.9)


# ══════════════════════════════════════════════════════════════════════════════
# Unknown tool
# ══════════════════════════════════════════════════════════════════════════════

class TestUnknownTool:

    def test_unknown_tool_raises_value_error(self):
        with pytest.raises(ValueError, match="Невідомий інструмент"):
            run(_dispatch("totally_fake_tool", {}))

    def test_unknown_tool_name_in_error_message(self):
        with pytest.raises(ValueError) as exc_info:
            run(_dispatch("quantum_entanglement_tool", {}))
        assert "quantum_entanglement_tool" in str(exc_info.value)
