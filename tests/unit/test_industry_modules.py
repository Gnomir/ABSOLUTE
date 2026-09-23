"""
Unit tests for industry modules: Pharma (Logistics/Finance/Defense removed,
medicine/pharma-only scope)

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
# LOGISTICS — removed from this repo (medicine/pharma-only scope, partner
# directive 23.09.2026); api/routes/logistics.py no longer exists.
# ──────────────────────────────────────────────────────────────────────────────


# ──────────────────────────────────────────────────────────────────────────────
# FINANCE — removed from this repo (medicine/pharma-only scope, partner
# directive 23.09.2026); api/routes/finance.py no longer exists.
# ──────────────────────────────────────────────────────────────────────────────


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
        ("api.routes.pharma",    "_RUST_MAX",        "_WASM_MAX"),
    ])
    def test_rust_threshold(self, module_name, rust_attr, wasm_attr):
        import importlib
        mod = importlib.import_module(module_name)
        assert getattr(mod, rust_attr) == 1_023

    @pytest.mark.parametrize("module_name,rust_attr,wasm_attr", [
        ("api.routes.pharma",    "_RUST_MAX",        "_WASM_MAX"),
    ])
    def test_wasm_threshold(self, module_name, rust_attr, wasm_attr):
        import importlib
        mod = importlib.import_module(module_name)
        assert getattr(mod, wasm_attr) == 5_000_000_000

    @pytest.mark.parametrize("module_name", [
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
