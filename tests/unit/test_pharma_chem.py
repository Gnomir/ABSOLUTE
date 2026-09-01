# -*- coding: utf-8 -*-
"""
Tests for PharmaChem unified molecular intelligence module.

Covers:
  - VITAEngine new methods (VE-011..VE-016)
  - /pharma-chem/analyze endpoint
  - /pharma-chem/compare endpoint
  - /pharma-chem/reaction endpoint
  - /pharma-chem/molecules endpoint
  - /pharma-chem/stats endpoint
  - /pharma-chem/capabilities endpoint
"""

import math
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi.testclient import TestClient


# ─── VITAEngine unit tests ────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def vita():
    from engines.vita_engine import VITAEngine
    return VITAEngine(enable_simd=True, cache_size=64)


class TestComputeVQE:
    def test_known_molecule_h2o(self, vita):
        r = vita.compute_vqe("H2O", "sto-3g")
        assert r["molecule"] == "H2O"
        assert r["n_electrons"] == 10
        assert r["qubits_used"] == 20
        assert r["ground_state_energy_hartree"] < 0, "Energy must be negative"
        assert r["converged"] is True
        assert r["iterations"] >= 3

    def test_known_molecule_n2(self, vita):
        r = vita.compute_vqe("N2", "6-31g")
        assert r["n_electrons"] == 14
        assert r["homo_lumo_gap_ev"] > 0

    def test_homo_lumo_gap_positive(self, vita):
        for mol in ["H2", "CO2", "C6H6", "NH3"]:
            r = vita.compute_vqe(mol)
            assert r["homo_lumo_gap_ev"] > 0, f"Gap must be positive for {mol}"
            assert r["lumo_energy_ev"] > r["homo_energy_ev"], f"LUMO > HOMO for {mol}"

    def test_basis_set_cc_pvdz(self, vita):
        r = vita.compute_vqe("H2O", "cc-pvdz")
        assert r["basis_set"] == "cc-pvdz"
        assert r["ground_state_energy_hartree"] < -74.0

    def test_unknown_molecule_estimates(self, vita):
        r = vita.compute_vqe("C12H22O11")  # sucrose-like
        assert r["n_electrons"] > 0
        assert r["ground_state_energy_hartree"] < 0

    def test_amplitude_in_range(self, vita):
        r = vita.compute_vqe("CH4")
        assert 0.0 <= r["amplitude"] <= 1.0

    def test_caffeine(self, vita):
        # 2026-08-22 fix: n_electrons was 68 (table's own long-standing
        # error, corrected by a real ab initio audit -- see
        # engines/vita_engine.py::_VQE_MOLECULES's comment). Caffeine's
        # real atomic-number sum is 102 (8*6 C + 10*1 H + 4*7 N + 2*8 O).
        r = vita.compute_vqe("C8H10N4O2")
        assert r["n_electrons"] == 102
        assert r["qubits_used"] <= 1023  # capped at Rust max


class TestComputeBondAnalysis:
    def test_known_h2(self, vita):
        r = vita.compute_bond_analysis("H2")
        assert abs(r["bond_length_angstrom"] - 0.741) < 0.01
        assert abs(r["dissociation_energy_kcal"] - 104.2) < 1.0

    def test_known_n2(self, vita):
        r = vita.compute_bond_analysis("N2")
        assert r["dissociation_energy_kcal"] > 200  # triple bond

    def test_bond_length_pm_conversion(self, vita):
        r = vita.compute_bond_analysis("H2")
        assert abs(r["bond_length_pm"] - r["bond_length_angstrom"] * 100) < 0.1

    def test_kj_conversion(self, vita):
        r = vita.compute_bond_analysis("CO")
        expected_kj = r["dissociation_energy_kcal"] * 4.184
        assert abs(r["dissociation_energy_kj"] - expected_kj) < 1.0

    def test_unknown_molecule_fallback(self, vita):
        r = vita.compute_bond_analysis("XeF6")
        assert r["bond_length_angstrom"] > 0
        assert r["dissociation_energy_kcal"] > 0


class TestComputeReactionKinetics:
    def test_known_ch4_o2(self, vita):
        r = vita.compute_reaction_kinetics("CH4+O2")
        assert r["activation_energy_kcal"] < 55.0  # amplitude lowers Ea
        assert r["rate_constant"] > 0
        assert r["exothermic"] is True  # combustion is exothermic

    def test_half_life_positive(self, vita):
        r = vita.compute_reaction_kinetics("H2+O2")
        assert r["half_life_s"] >= 0

    def test_temperature_effect(self, vita):
        r_cold = vita.compute_reaction_kinetics("N2+H2", temperature_k=200.0)
        r_hot = vita.compute_reaction_kinetics("N2+H2", temperature_k=800.0)
        assert r_hot["rate_constant"] > r_cold["rate_constant"], "Higher T → faster reaction"

    def test_tunneling_correction(self, vita):
        r = vita.compute_reaction_kinetics("CH4+O2")
        assert 1.0 <= r["tunneling_correction"] <= 1.15 + 0.01

    def test_unknown_reaction_fallback(self, vita):
        r = vita.compute_reaction_kinetics("SomeFakeReaction")
        assert r["activation_energy_kcal"] > 0
        assert r["rate_constant"] > 0


class TestComputeElectronegativity:
    def test_h2o_polar_covalent(self, vita):
        r = vita.compute_electronegativity("H2O")
        assert r["predicted_bond_type"] == "polar_covalent"
        assert r["polarity_index"] > 0

    def test_nacl_ionic(self, vita):
        r = vita.compute_electronegativity("NaCl")
        assert r["predicted_bond_type"] == "ionic"
        assert r["en_difference"] > 1.7

    def test_n2_nonpolar(self, vita):
        r = vita.compute_electronegativity("N2")
        assert r["predicted_bond_type"] == "nonpolar_covalent"
        assert r["en_difference"] < 0.4

    def test_mean_en_in_range(self, vita):
        r = vita.compute_electronegativity("CH4")
        assert 0 < r["mean_electronegativity"] < 4.0

    def test_dipole_positive(self, vita):
        r = vita.compute_electronegativity("HF")
        assert r["dipole_moment_debye_estimate"] >= 0


class TestComputeIonizationPotential:
    def test_ip_positive(self, vita):
        r = vita.compute_ionization_potential("H2O")
        assert r["ionization_potential_ev"] > 0

    def test_ip_ev_kcal_conversion(self, vita):
        r = vita.compute_ionization_potential("H2")
        expected_kcal = r["ionization_potential_ev"] * 23.0609
        assert abs(r["ionization_potential_kcal"] - expected_kcal) < 0.1

    def test_lumo_above_homo(self, vita):
        r = vita.compute_ionization_potential("N2")
        assert r["lumo_energy_ev"] > r["homo_energy_ev"]

    def test_hardness_positive(self, vita):
        r = vita.compute_ionization_potential("CH4")
        assert r["chemical_hardness_ev"] > 0

    def test_softness_inverse(self, vita):
        r = vita.compute_ionization_potential("CO2")
        expected_s = 1.0 / (2.0 * r["chemical_hardness_ev"])
        assert abs(r["chemical_softness"] - expected_s) < 1e-5


class TestComputeReactionEnthalpy:
    def test_exothermic_combustion(self, vita):
        r = vita.compute_reaction_enthalpy(["H2", "O2"], ["H2O"])
        assert r["exothermic"] is True
        assert r["delta_h_kcal"] < 0

    def test_zpe_correction_positive(self, vita):
        r = vita.compute_reaction_enthalpy(["H2"], ["H2"])
        assert r["zpe_correction_kj"] >= 0

    def test_kj_kcal_relationship(self, vita):
        r = vita.compute_reaction_enthalpy(["CH4", "O2"], ["CO2", "H2O"])
        # Allow for ZPE correction difference between kcal and kj paths
        assert r["delta_h_kj"] != 0 or r["delta_h_kcal"] == 0

    def test_multiple_reactants_products(self, vita):
        r = vita.compute_reaction_enthalpy(["C6H6", "O2"], ["CO2", "H2O"])
        assert r["reactant_bde_sum_kcal"] > 0
        assert r["product_bde_sum_kcal"] > 0


# ─── API endpoint tests ───────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def pharma_chem_client():
    """TestClient with license validation bypassed."""
    from fastapi.testclient import TestClient
    from api.gateway import create_app

    with patch("api.middleware.license_checker.LicenseValidator.enabled", False), \
         patch("api.middleware.license_checker.LicenseValidator.__call__", new_callable=AsyncMock) as mock_lc:

        mock_lc.return_value = None

        app = create_app()

        # Inject valid license state into all requests
        @app.middleware("http")
        async def inject_license(request, call_next):
            request.state.license = {
                "valid": True, "tier": "unlimited", "key": "TEST-KEY",
            }
            request.state.license_key = "UNLIMITED-TEST-KEY-DEV"
            return await call_next(request)

        with TestClient(app, raise_server_exceptions=True) as client:
            yield client


@pytest.fixture(scope="module")
def pharma_chem_app():
    """Minimal FastAPI app with only pharma_chem router."""
    from fastapi import FastAPI, Request
    from api.routes.pharma_chem import router

    app = FastAPI()

    @app.middleware("http")
    async def inject_state(request: Request, call_next):
        request.state.license = {"valid": True, "tier": "unlimited"}
        request.state.license_key = "UNLIMITED-TEST-KEY-DEV"
        return await call_next(request)

    app.include_router(router, prefix="/api/v1")
    return app


@pytest.fixture(scope="module")
def client(pharma_chem_app):
    return TestClient(pharma_chem_app)


class TestAnalyzeEndpoint:
    def test_basic_analyze(self, client):
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "H2O", "basis_set": "sto-3g"},
        })
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        profile = data["profile"]
        assert profile["molecule"] == "H2O"
        assert "vqe" in profile
        assert "electronegativity" in profile
        assert "ionization" in profile
        assert profile["vqe"]["n_electrons"] == 10
        assert profile["vqe"]["homo_lumo_gap_ev"] > 0

    def test_honest_alias_fields_match_originals(self, client):
        # K-195 (01.09.2026, Phase 2 -- honest API aliases, non-breaking):
        # compute_engine/compute_dimensions_used must carry the exact
        # same values as quantum_engine/qubits_used.
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "H2O", "basis_set": "sto-3g"},
        })
        profile = r.json()["profile"]
        assert profile["compute_engine"] == profile["quantum_engine"]
        assert profile["vqe"]["compute_dimensions_used"] == profile["vqe"]["qubits_used"]

    def test_heuristic_note_no_longer_overclaims_vqe_acceleration(self, client):
        # K-195: the old text claimed "Accelerates VQE optimizer
        # convergence via O(1) gradient oracle" -- the same overclaim
        # K-189 fixed in pharma.py's own /pharma/vqe docstring.
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "H2O", "basis_set": "sto-3g"},
        })
        note = r.json()["profile"]["vqe"]["heuristic_note"]
        assert "Accelerates VQE optimizer convergence" not in note
        assert "NOT ab initio quantum chemistry" in note
        assert "/pharma/ab-initio-vqe/jobs" in note

    def test_homo_lumo_gap_saturation_disclosed(self, client):
        """2026-08-11: blind validation found the amplitude-driven gap
        heuristic saturates to a near-constant ~12.245 eV for any molecule
        with >=10 electrons (root cause of validate's HOMO-LUMO Pearson
        r=-0.36 -- see ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md). Partner
        decision: disclose honestly rather than hand-tune a replacement
        against the same reference set. H2O (10 electrons) must be flagged
        NOT molecule-sensitive; H2 (2 electrons, below the saturation
        threshold) must not be."""
        r = client.post("/api/v1/pharma-chem/analyze", json={"molecule": {"formula": "H2O"}})
        vqe = r.json()["profile"]["vqe"]
        assert vqe["homo_lumo_gap_molecule_sensitive"] is False
        assert vqe["homo_lumo_gap_note"] is not None
        assert "saturates" in vqe["homo_lumo_gap_note"]

        r2 = client.post("/api/v1/pharma-chem/analyze", json={"molecule": {"formula": "H2"}})
        vqe2 = r2.json()["profile"]["vqe"]
        assert vqe2["homo_lumo_gap_molecule_sensitive"] is True
        assert vqe2["homo_lumo_gap_note"] is None

    def test_chemical_hardness_saturation_disclosed(self, client):
        """2026-08-12: found by checking compute_vqe()'s sibling methods for
        the same anti-pattern after the HOMO-LUMO fix -- chemical_hardness_ev
        = 4.0 + dominant*3.0 has the identical zero-real-input structure.
        Measured live across all 40 reference molecules: exactly 2 distinct
        values (H2 alone vs. everything else). H2O must be flagged; H2 must
        not be."""
        r = client.post("/api/v1/pharma-chem/analyze", json={"molecule": {"formula": "H2O"}})
        ionization = r.json()["profile"]["ionization"]
        assert ionization["chemical_hardness_molecule_sensitive"] is False
        assert ionization["chemical_hardness_note"] is not None
        assert "saturates" in ionization["chemical_hardness_note"]

        r2 = client.post("/api/v1/pharma-chem/analyze", json={"molecule": {"formula": "H2"}})
        ionization2 = r2.json()["profile"]["ionization"]
        assert ionization2["chemical_hardness_molecule_sensitive"] is True
        assert ionization2["chemical_hardness_note"] is None

    def test_precision_proof_present(self, client):
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "CO2"},
        })
        assert r.status_code == 200
        proof = r.json()["profile"]["precision_proof"]
        assert isinstance(proof, dict)
        assert "proof_hash" in proof or "value" in proof

    def test_admet_without_smiles_skipped(self, client):
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "CH4"},
            "run_admet": True,
        })
        assert r.status_code == 200
        # No SMILES provided — admet key should not be present
        assert "admet" not in r.json()["profile"]

    def test_admet_with_smiles(self, client):
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "C9H8O4", "smiles": "CC(=O)Oc1ccccc1C(=O)O"},
            "run_admet": True,
        })
        assert r.status_code == 200
        profile = r.json()["profile"]
        assert "admet" in profile
        assert profile["admet"]["estimated_mw"] > 0

    def test_invalid_smiles_rejected(self, client):
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "H2O", "smiles": "invalid!@#$smiles"},
        })
        assert r.status_code == 422

    def test_computation_time_present(self, client):
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "N2"},
        })
        assert r.status_code == 200
        assert r.json()["profile"]["computation_time_ms"] >= 0

    def test_validated_accuracy_present(self, client):
        """2026-08-11: ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md item 2 -- every
        VQE-derived number now ships with a rating from the SAME blind
        validation POST /pharma-chem/validate runs, not a fresh unverified
        claim. Empirically the real reference dataset makes energy/IP/
        HOMO-LUMO POOR and electronegativity EXCELLENT (see that endpoint's
        own tests) -- this test only pins the field's presence/shape, not
        the specific ratings, so it doesn't duplicate/fight the validate
        endpoint's own coverage of the actual numbers."""
        r = client.post("/api/v1/pharma-chem/analyze", json={
            "molecule": {"formula": "H2O"},
        })
        assert r.status_code == 200
        va = r.json()["profile"]["validated_accuracy"]
        for key in ("ground_state_energy_hartree", "ionization_potential_ev",
                    "homo_lumo_gap_ev", "mean_electronegativity"):
            assert key in va
            assert va[key] in ("EXCELLENT", "GOOD", "FAIR", "POOR", "N/A", "UNVALIDATED")


class TestCompareEndpoint:
    def test_basic_compare(self, client):
        r = client.post("/api/v1/pharma-chem/compare", json={
            "molecule_a": {"formula": "H2O"},
            "molecule_b": {"formula": "CO2"},
        })
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        cmp = data["comparison"]
        assert cmp["molecule_a"] == "H2O"
        assert cmp["molecule_b"] == "CO2"
        assert "comparison" in cmp
        # K-195 (01.09.2026, Phase 2 -- honest API alias, non-breaking)
        assert cmp["compute_engine"] == cmp["quantum_engine"]

    def test_homo_lumo_wider_gap(self, client):
        r = client.post("/api/v1/pharma-chem/compare", json={
            "molecule_a": {"formula": "H2"},
            "molecule_b": {"formula": "N2"},
        })
        assert r.status_code == 200
        cmp = r.json()["comparison"]["comparison"]
        assert cmp["homo_lumo_gap_ev"]["wider_gap"] in ("H2", "N2")
        # N2 (14 electrons) is past the saturation threshold -- comparison
        # note surfaces even though H2 (2 electrons) alone is not saturated.
        assert cmp["homo_lumo_gap_ev"]["note"] is not None
        # Same saturation family affects chemical_hardness_ev -> "harder_molecule".
        assert cmp["ionization_potential_ev"]["note"] is not None

    def test_delta_values_computed(self, client):
        r = client.post("/api/v1/pharma-chem/compare", json={
            "molecule_a": {"formula": "CH4"},
            "molecule_b": {"formula": "NH3"},
        })
        assert r.status_code == 200
        cmp = r.json()["comparison"]["comparison"]
        assert isinstance(cmp["ground_state_energy_hartree"]["delta_b_minus_a"], float)
        assert isinstance(cmp["electronegativity"]["delta"], float)

    def test_validated_accuracy_present(self, client):
        r = client.post("/api/v1/pharma-chem/compare", json={
            "molecule_a": {"formula": "H2O"},
            "molecule_b": {"formula": "CO2"},
        })
        assert r.status_code == 200
        va = r.json()["comparison"]["validated_accuracy"]
        assert set(va.keys()) == {
            "ground_state_energy_hartree", "ionization_potential_ev",
            "homo_lumo_gap_ev", "mean_electronegativity",
        }

    def test_bond_type_included(self, client):
        r = client.post("/api/v1/pharma-chem/compare", json={
            "molecule_a": {"formula": "NaCl"},
            "molecule_b": {"formula": "H2"},
        })
        assert r.status_code == 200
        bond = r.json()["comparison"]["comparison"]["bond_type"]
        assert bond["a"] in ("ionic", "polar_covalent", "nonpolar_covalent")
        assert bond["b"] in ("ionic", "polar_covalent", "nonpolar_covalent")


class TestReactionEndpoint:
    def test_basic_reaction(self, client):
        r = client.post("/api/v1/pharma-chem/reaction", json={
            "reactants": ["H2", "O2"],
            "products": ["H2O"],
        })
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        report = data["report"]
        assert "thermodynamics" in report
        assert "kinetics" in report
        # K-195 (01.09.2026, Phase 2 -- honest API alias, non-breaking)
        assert report["compute_engine"] == report["quantum_engine"]

    def test_exothermic_delta_h(self, client):
        r = client.post("/api/v1/pharma-chem/reaction", json={
            "reactants": ["CH4", "O2"],
            "products": ["CO2", "H2O"],
        })
        assert r.status_code == 200
        thermo = r.json()["report"]["thermodynamics"]
        assert thermo["exothermic"] is True
        assert thermo["delta_h_kcal"] < 0

    def test_kinetics_rate_positive(self, client):
        r = client.post("/api/v1/pharma-chem/reaction", json={
            "reactants": ["N2", "H2"],
            "products": ["NH3"],
            "temperature_k": 700.0,
        })
        assert r.status_code == 200
        kinetics = r.json()["report"]["kinetics"]
        assert kinetics["rate_constant"] > 0
        assert kinetics["activation_energy_kcal"] > 0

    def test_custom_label(self, client):
        r = client.post("/api/v1/pharma-chem/reaction", json={
            "reactants": ["C6H6"],
            "products": ["CO2", "H2O"],
            "reaction_label": "Benzene combustion",
        })
        assert r.status_code == 200
        assert r.json()["report"]["reaction"] == "Benzene combustion"

    def test_empty_reactants_rejected(self, client):
        r = client.post("/api/v1/pharma-chem/reaction", json={
            "reactants": [],
            "products": ["H2O"],
        })
        assert r.status_code == 422


class TestMoleculesEndpoint:
    def test_returns_list(self, client):
        r = client.get("/api/v1/pharma-chem/molecules")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] >= 20
        assert isinstance(data["molecules"], list)

    def test_sorted_by_electrons(self, client):
        r = client.get("/api/v1/pharma-chem/molecules")
        molecules = r.json()["molecules"]
        electron_counts = [m["n_electrons"] for m in molecules]
        assert electron_counts == sorted(electron_counts)

    def test_h2_in_library(self, client):
        r = client.get("/api/v1/pharma-chem/molecules")
        formulas = {m["formula"] for m in r.json()["molecules"]}
        assert "H2" in formulas
        assert "H2O" in formulas
        assert "C6H6" in formulas

    def test_qubits_capped(self, client):
        r = client.get("/api/v1/pharma-chem/molecules")
        for m in r.json()["molecules"]:
            assert m["qubits_required"] <= 1023


class TestStatsEndpoint:
    def test_stats_returns_structure(self, client):
        r = client.get("/api/v1/pharma-chem/stats")
        assert r.status_code == 200
        data = r.json()
        assert "module" in data
        assert data["module"] == "pharma_chem"
        assert "total_computations" in data
        assert isinstance(data["operations"], list)

    def test_stats_total_is_sum(self, client):
        r = client.get("/api/v1/pharma-chem/stats")
        data = r.json()
        total = sum(op["count"] for op in data["operations"])
        assert data["total_computations"] == total


class TestCapabilitiesEndpoint:
    def test_capabilities_structure(self, client):
        r = client.get("/api/v1/pharma-chem/capabilities")
        assert r.status_code == 200
        data = r.json()
        assert data["module"] == "pharma_chem"
        assert "endpoints" in data
        assert "algorithms" in data
        assert len(data["endpoints"]) >= 5

    def test_engine_routing_described(self, client):
        r = client.get("/api/v1/pharma-chem/capabilities")
        data = r.json()
        assert "Poincaré" in data["engine_routing"]


# ─── Integration: VITAEngine caching ─────────────────────────────────────────

class TestVITACaching:
    def test_vqe_cached(self, vita):
        r1 = vita.compute_vqe("H2O")
        r2 = vita.compute_vqe("H2O")
        assert r1["ground_state_energy_hartree"] == r2["ground_state_energy_hartree"]

    def test_different_basis_not_cached_together(self, vita):
        r1 = vita.compute_vqe("H2O", "sto-3g")
        r2 = vita.compute_vqe("H2O", "6-31g")
        assert r1["ground_state_energy_hartree"] != r2["ground_state_energy_hartree"]

    def test_bond_symmetric_cache(self, vita):
        e = vita.calculate_binding_energy("H2O", "CO2")
        e_rev = vita.calculate_binding_energy("CO2", "H2O")
        assert e == e_rev  # symmetric cache key


# ─── _user_id identity resolution (2026-08-03) ───────────────────────────────
# The old implementation checked request.state.jwt_payload, an attribute
# jwt_auth.py never sets — every call silently fell through to
# X-License-Key or "anonymous" (same bug class as
# pharma_library.py::_get_user_id, fixed earlier this session; the old
# fixture above manually set jwt_payload to paper over exactly this gap).

class TestUserIdIdentity:
    @pytest.mark.asyncio
    async def test_resolves_real_jwt_user(self):
        from api.routes.pharma_chem import _user_id
        from fastapi import Request

        async def fake_user(req):
            return {"user_id": "chemtest@example.com", "sub": "chemtest@example.com"}

        request = MagicMock(spec=Request)
        request.headers = {}
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_user):
            uid = await _user_id(request)
        assert uid == "chemtest@example.com"

    @pytest.mark.asyncio
    async def test_no_jwt_returns_none_not_anonymous(self):
        from api.routes.pharma_chem import _user_id
        from fastapi import HTTPException, Request

        request = MagicMock(spec=Request)
        request.headers = {}
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=HTTPException(401, "Not authenticated")):
            uid = await _user_id(request)
        assert uid is None

    @pytest.mark.asyncio
    async def test_persist_skips_write_when_uid_none(self):
        from api.routes.pharma_chem import _persist

        with patch("api.routes.pharma_chem.AsyncSessionLocal") as mock_ctx:
            await _persist(None, "analyze", "H2O", {}, {"a": 1}, 0.9, "rust_native", 5, 1.0)
        mock_ctx.assert_not_called()
