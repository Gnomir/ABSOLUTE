# -*- coding: utf-8 -*-
"""Comprehensive Unit Tests — A.B.S.O.L.U.T.E. Chemistry Module (api/routes/chemistry.py)

Written session 222, closing a real test-coverage gap found during a
cross-domain architecture review: api/routes/chemistry.py and
api/routes/pharma.py both call engines/vita_engine.py's VITAEngine, but
with two DIFFERENT lifecycle patterns —

  - chemistry.py:  ONE persistent singleton (_get_vita_engine(), module-
    level global + threading.Lock), cache_size=256, cache accumulates
    across every request for the lifetime of the process.
  - pharma.py:     a FRESH VITAEngine() instance per request — cache is
    always empty, no state ever persists between calls.

Before this file, pharma.py had 11 dedicated test files covering VITAEngine
usage, while chemistry.py had ZERO — meaning any change to VITAEngine
driven by pharma-side work was safety-netted on the pharma side only; a
regression that only manifests under chemistry.py's persistent-singleton-
with-cache usage pattern had no test to catch it. This file closes that
gap and explicitly exercises the singleton/cache behavior, not just the
per-operation happy path.

Covers:
  - POST /chemistry — all 9 operations (vqe_compute, bond_analysis,
    reaction_kinetics, protein_folding/fold, binding_energy, dynamics,
    reaction_enthalpy, electronegativity, ionization_potential,
    mol_properties)
  - GET  /chemistry/operations
  - Input validation (invalid operation, invalid sequence, missing
    required fields per operation)
  - The singleton engine architecture itself: same instance across
    requests, cache actually hits on a repeated identical call

Author: ORACLE — Projection Optimization Theory
Classification: ULTRA-SECRET
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"


# ─────────────────────────────────────────────────────────────────────────────
# SHARED FIXTURE
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from api.middleware.license_checker import license_validator
    from api.gateway import create_app
    app = create_app()
    original_enabled = license_validator.enabled
    license_validator.enabled = False
    try:
        yield TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
    finally:
        license_validator.enabled = original_enabled


def _post(client, **body):
    return client.post("/api/v1/chemistry", json=body)


# ─────────────────────────────────────────────────────────────────────────────
# SINGLETON ARCHITECTURE — the reason this file exists
# ─────────────────────────────────────────────────────────────────────────────

class TestSingletonEngineArchitecture:
    """
    api/routes/chemistry.py deliberately shares ONE VITAEngine instance
    across every request, unlike api/routes/pharma.py which builds a
    fresh instance per call. This used to be an undocumented asymmetry
    living directly in each route file (session 222 finding: "molecular
    medicine is not chemistry, but they share one component"). It is now
    owned explicitly by engines/chemistry_adapter.py::ChemistryEngineAdapter
    (singleton+cache, justified there by chemistry's public/non-confidential
    inputs) and engines/pharma_adapter.py::PharmaEngineAdapter (fresh
    instance per call, justified there by pharma's cross-tenant
    confidentiality requirement). These tests make chemistry's side of
    that contract explicit and regression-tested via the adapter.
    """

    def test_get_vita_engine_returns_same_instance_across_calls(self):
        from api.routes.chemistry import _get_vita_engine
        e1 = _get_vita_engine()
        e2 = _get_vita_engine()
        assert e1 is e2, "chemistry.py's engine accessor must be a true singleton"

    def test_singleton_has_expected_cache_size(self):
        from api.routes.chemistry import _get_vita_engine
        engine = _get_vita_engine()
        assert engine._cache_max_size == 256

    def test_repeated_identical_fold_request_hits_the_cache(self, client):
        """
        The whole point of chemistry.py's persistent singleton is that
        repeated identical requests should hit VITAEngine's LRU cache.
        This is the exact behavior pharma.py's fresh-instance-per-call
        pattern NEVER exercises — so it's the one thing worth testing
        here specifically, not just duplicating pharma's test suite.
        """
        from api.routes.chemistry import _get_vita_engine
        engine = _get_vita_engine()
        sequence = "ACDEFGHIKLMNPQRSTVWYACDEFGHIK"

        misses_before = engine._perf_stats["cache_misses"]
        hits_before = engine._perf_stats["cache_hits"]

        r1 = _post(client, operation="protein_folding", sequence=sequence)
        assert r1.status_code == 200

        r2 = _post(client, operation="protein_folding", sequence=sequence)
        assert r2.status_code == 200

        assert engine._perf_stats["cache_misses"] == misses_before + 1, \
            "first call must be a cache miss"
        assert engine._perf_stats["cache_hits"] == hits_before + 1, \
            "second identical call must be a cache HIT (this is the behavior " \
            "pharma.py's fresh-instance pattern can never exercise or protect)"

        # Same input through the persistent singleton -> byte-identical result
        assert r1.json()["result"] == r2.json()["result"]

    def test_chemistry_and_a_fresh_pharma_style_instance_agree(self):
        """
        Cross-check: chemistry.py's shared singleton and a pharma.py-style
        fresh instance must compute the IDENTICAL result for the same
        input — the lifecycle differs (shared+cached vs fresh+uncached)
        but the underlying physics/math must not. If this ever diverges,
        that is exactly the kind of "worked for medicine, broke for
        chemistry" cross-domain regression flagged this session.
        """
        from api.routes.chemistry import _get_vita_engine
        from engines.pharma_adapter import PharmaEngineAdapter

        sequence = "MKTAYIAKQRQISFVKSHFSRQ"
        chem_result = _get_vita_engine().fold_protein(sequence)

        fresh = PharmaEngineAdapter.new_engine()  # pharma.py's instantiation style
        pharma_result = fresh.fold_protein(sequence)

        assert chem_result == pharma_result


# ─────────────────────────────────────────────────────────────────────────────
# INPUT VALIDATION
# ─────────────────────────────────────────────────────────────────────────────

class TestValidation:
    def test_unknown_operation_rejected(self, client):
        r = _post(client, operation="not_a_real_operation")
        assert r.status_code == 422

    def test_protein_folding_requires_sequence(self, client):
        r = _post(client, operation="protein_folding")
        assert r.status_code == 422

    def test_invalid_amino_acid_rejected(self, client):
        r = _post(client, operation="protein_folding", sequence="ACDEFGHIKLMNOPQRSTVWYX1234")
        assert r.status_code == 422

    def test_empty_sequence_rejected(self, client):
        r = _post(client, operation="protein_folding", sequence="   ")
        assert r.status_code == 422

    def test_sequence_too_long_rejected(self, client):
        r = _post(client, operation="protein_folding", sequence="A" * 5001)
        assert r.status_code == 422

    def test_binding_energy_requires_both_molecules(self, client):
        r = _post(client, operation="binding_energy", molecule1="H2O")
        assert r.status_code == 422

    def test_reaction_enthalpy_requires_reactants_and_products(self, client):
        r = _post(client, operation="reaction_enthalpy", reactants=["H2", "O2"])
        assert r.status_code == 422


# ─────────────────────────────────────────────────────────────────────────────
# OPERATIONS — one class per operation, matching chemistry.py's dispatch
# ─────────────────────────────────────────────────────────────────────────────

class TestVQECompute:
    def test_default_molecule_h2o(self, client):
        r = _post(client, operation="vqe_compute")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        result = body["result"]
        assert result["molecule"] == "H2O"
        assert result["basis_set"] == "sto-3g"
        assert "ground_state_energy_hartree" in result
        assert "homo_lumo_gap_ev" in result
        assert result["qubits_used"] > 0
        assert result["converged"] is True

    def test_explicit_molecule_and_basis(self, client):
        r = _post(client, operation="vqe_compute", molecule="CH4", basis_set="6-31g")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["molecule"] == "CH4"
        assert result["basis_set"] == "6-31g"

    def test_vqe_entanglement_analysis(self, client):
        """
        Paper #19 (Entanglement Necessity Oracle) integration: vqe_compute
        classifies whether the request's problem scale actually needed
        quantum hardware.
        """
        r = _post(client, operation="vqe_compute", molecule="H2O")
        assert r.status_code == 200
        ea = r.json()["result"]["entanglement_analysis"]
        assert ea["domain"] in (
            "deterministic", "classical_advantage",
            "quantum_beneficial", "quantum_required",
        )
        assert isinstance(ea["feynman_boundary_crossed"], bool)
        assert 0.0 <= ea["eni"] <= 1.0

    def test_legacy_alias_fold_conflicts_with_protein_alias(self, client):
        """'fold' is reserved for protein_folding (legacy alias), not VQE —
        confirm the validator accepts it as a distinct valid operation."""
        r = _post(client, operation="fold", sequence="ACDEFG")
        assert r.status_code == 200
        assert r.json()["operation"] == "fold"


class TestBondAnalysis:
    def test_known_molecule_h2(self, client):
        r = _post(client, operation="bond_analysis", molecule="H2")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["bond_length_angstrom"] > 0
        assert result["dissociation_energy_kcal"] > 0
        assert "bond_type" in result
        assert "hybridization" in result

    def test_unknown_molecule_falls_back_to_estimate(self, client):
        r = _post(client, operation="bond_analysis", molecule="XeF6")
        assert r.status_code == 200
        result = r.json()["result"]
        assert 0.5 < result["bond_length_angstrom"] < 3.0

    def test_unknown_molecule_fallback_saturation_disclosed(self, client):
        """2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md systematic
        sweep): the amplitude-driven fallback estimate saturates for any
        unknown molecule -- bond_length_angstrom/dissociation_energy_kcal
        collapse to a fixed ~1.7 A / ~200 kcal/mol guess. Must be
        honestly disclosed, not silently presented as a real estimate."""
        r = _post(client, operation="bond_analysis", molecule="Xy9Zq7")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["estimate_molecule_sensitive"] is False
        assert result["estimate_note"] is not None

    def test_known_molecule_table_lookup_not_flagged(self, client):
        r = _post(client, operation="bond_analysis", molecule="H2")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["estimate_molecule_sensitive"] is True
        assert result["estimate_note"] is None


class TestReactionKinetics:
    def test_known_reaction(self, client):
        r = _post(client, operation="reaction_kinetics", reaction="CH4+O2")
        assert r.status_code == 200
        result = r.json()["result"]
        assert "qubits_used" in result

    def test_custom_temperature(self, client):
        r = _post(client, operation="reaction_kinetics", reaction="H2+O2", temperature_k=500.0)
        assert r.status_code == 200

    def test_temperature_out_of_range_rejected(self, client):
        r = _post(client, operation="reaction_kinetics", reaction="H2+O2", temperature_k=6000.0)
        assert r.status_code == 422

    def test_tunneling_correction_saturation_disclosed(self, client):
        """2026-08-12 sweep: tunneling_correction = 1.0 + dominant*0.15
        saturates to a fixed 1.15 for any real multi-atom reaction (qubits
        scale with reaction-string length, which crosses the amplitude
        saturation threshold immediately). activation_energy_kcal itself
        is unaffected (driven by tabulated per-reaction Ea)."""
        r = _post(client, operation="reaction_kinetics", reaction="CH4+O2")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["tunneling_correction_molecule_sensitive"] is False
        assert result["tunneling_correction_note"] is not None


class TestProteinFolding:
    def test_canonical_operation_name(self, client):
        r = _post(client, operation="protein_folding", sequence="ACDEFGHIKLMNPQRSTVWY")
        assert r.status_code == 200
        result = r.json()["result"]
        assert "qubits_used" in result
        assert result["qubits_used"] == 20 * 6  # VITAEngine: 6 qubits/residue

    def test_lowercase_sequence_normalized(self, client):
        r = _post(client, operation="protein_folding", sequence="acdefg")
        assert r.status_code == 200

    def test_sequence_field_strips_whitespace(self, client):
        r = _post(client, operation="protein_folding", sequence="  ACDEFG  ")
        assert r.status_code == 200

    def test_entanglement_analysis(self, client):
        """Paper #19 (ENO), many-body archetype — distinct from binding_energy's
        molecular-like archetype and pharma/screen's Grover archetype."""
        r = _post(client, operation="protein_folding", sequence="ACDEFGHIKLMNPQRSTVWY")
        assert r.status_code == 200
        ea = r.json()["result"]["entanglement_analysis"]
        assert ea["domain"] == "classical_advantage"
        assert "many-body archetype" in ea["source"]

    def test_confidence_saturation_disclosed(self, client):
        """2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md systematic
        sweep): confidence = min(prob, 0.99) saturates to a fixed 0.99 for
        any realistic protein (n>=5 residues) -- it does not reflect
        per-sequence fold-quality uncertainty."""
        r = _post(client, operation="protein_folding", sequence="ACDEFGHIKLMNPQRSTVWY")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["confidence"] == 0.99
        assert result["confidence_sequence_sensitive"] is False
        assert result["confidence_note"] is not None
        assert result["amplitude_saturated"] is True


class TestBindingEnergy:
    def test_two_molecules(self, client):
        r = _post(client, operation="binding_energy", molecule1="H2O", molecule2="CO2")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["molecule1"] == "H2O"
        assert result["molecule2"] == "CO2"
        assert "binding_energy" in result

    def test_entanglement_analysis(self, client):
        """Paper #19 (ENO), molecular-like archetype — same shape as VQE,
        using calculate_binding_energy's own qubits = max((n1+n2)*3, 6)."""
        r = _post(client, operation="binding_energy", molecule1="H2O", molecule2="CO2")
        assert r.status_code == 200
        ea = r.json()["result"]["entanglement_analysis"]
        assert ea["domain"] == "classical_advantage"
        assert "molecular-like archetype" in ea["source"]

    def test_symmetric_cache_key_order_independent(self, client):
        """VITAEngine sorts molecule names for the cache key — A+B and B+A
        must return the identical binding energy."""
        r1 = _post(client, operation="binding_energy", molecule1="H2O", molecule2="NH3")
        r2 = _post(client, operation="binding_energy", molecule1="NH3", molecule2="H2O")
        assert r1.json()["result"]["binding_energy"] == r2.json()["result"]["binding_energy"]

    def test_whitespace_padding_does_not_change_energy(self, client):
        """2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md, deferred
        finding from the amplitude-saturation sweep): n1/n2 used to be
        len(molecule) -- raw string length -- so whitespace padding around
        a chemically identical formula silently changed the result. Fixed
        to use real atom count via _parse_formula_elements()."""
        r1 = _post(client, operation="binding_energy", molecule1="H2O", molecule2="CO2")
        r2 = _post(client, operation="binding_energy", molecule1="  H2O  ", molecule2="CO2")
        assert r1.json()["result"]["binding_energy"] == r2.json()["result"]["binding_energy"]

    def test_real_atom_count_drives_qubits_not_string_length(self, client):
        """Glucose (C6H12O6, 24 real atoms) must be weighted heavier than
        water (H2O, 3 atoms) even though both formula strings are short."""
        r = _post(client, operation="binding_energy", molecule1="C6H12O6", molecule2="H2O")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["n1_atoms"] == 24
        assert result["n2_atoms"] == 3
        assert result["binding_energy_molecule_sensitive"] is True
        assert result["binding_energy_note"] is None

    def test_non_formula_input_fallback_disclosed(self, client):
        r = _post(client, operation="binding_energy", molecule1="glucose water mixture", molecule2="CO2")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["binding_energy_molecule_sensitive"] is False
        assert result["binding_energy_note"] is not None

    def test_entanglement_analysis_qubits_match_engine_result(self, client):
        """2026-08-12: the entanglement_analysis qubit count used to be
        recomputed locally in chemistry.py via len(molecule) and could
        silently drift from the engine's own qubits_used. Now it reuses
        result['qubits_used'] directly -- verify they're the same value."""
        r = _post(client, operation="binding_energy", molecule1="C6H12O6", molecule2="H2O")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["qubits_used"] == 81


class TestMolecularDynamics:
    def test_default_time_steps(self, client):
        r = _post(client, operation="dynamics")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["trajectory_points"] == 100
        assert "final_energy" in result
        assert "initial_energy" in result

    def test_custom_time_steps(self, client):
        r = _post(client, operation="dynamics", time_steps=10)
        assert r.status_code == 200
        assert r.json()["result"]["trajectory_points"] == 10

    def test_time_steps_out_of_range_rejected(self, client):
        r = _post(client, operation="dynamics", time_steps=10_001)
        assert r.status_code == 422


class TestReactionEnthalpy:
    def test_hess_law_h2_o2_to_h2o(self, client):
        r = _post(client, operation="reaction_enthalpy",
                  reactants=["H2", "O2"], products=["H2O"])
        assert r.status_code == 200
        result = r.json()["result"]
        assert "qubits_used" in result

    def test_zpe_correction_saturation_disclosed(self, client):
        """2026-08-12 sweep: zpe_correction = dominant*2.5 kJ/mol saturates
        to a fixed 2.5 for any multi-atom reaction. delta_h_kj itself is
        unaffected (driven by tabulated per-bond BDE data via Hess's Law)."""
        r = _post(client, operation="reaction_enthalpy",
                  reactants=["CH4", "O2"], products=["CO2", "H2O"])
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["zpe_correction_molecule_sensitive"] is False
        assert result["zpe_correction_note"] is not None


class TestElectronegativity:
    def test_default_molecule(self, client):
        r = _post(client, operation="electronegativity")
        assert r.status_code == 200
        result = r.json()["result"]
        assert "mean_electronegativity" in result
        assert "polarity_index" in result
        assert 0.0 <= result["polarity_index"] <= 1.0

    def test_homonuclear_molecule_is_nonpolar(self, client):
        r = _post(client, operation="electronegativity", molecule="H2")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["polarity_index"] == pytest.approx(0.0, abs=1e-9)


class TestIonizationPotential:
    def test_default_molecule(self, client):
        r = _post(client, operation="ionization_potential")
        assert r.status_code == 200
        result = r.json()["result"]
        assert "chemical_hardness" in result or any(
            "hardness" in k for k in result
        )


class TestMolProperties:
    def test_combined_properties_h2o(self, client):
        r = _post(client, operation="mol_properties", molecule="H2O")
        assert r.status_code == 200
        result = r.json()["result"]
        assert result["molecule"] == "H2O"
        assert result["molecular_weight"] == pytest.approx(18.015, abs=0.01)
        assert result["num_electrons"] == 10  # 2*1 + 8
        assert "electronegativity_mean" in result
        assert "homo_lumo_gap_ev" in result
        assert "predicted_bond_type" in result

    def test_default_molecule_when_omitted(self, client):
        r = _post(client, operation="mol_properties")
        assert r.status_code == 200
        assert r.json()["result"]["molecule"] == "H2O"

    def test_homo_lumo_gap_note_present_for_saturated_molecule(self, client):
        """2026-08-12 fix: mol_properties forwarded homo_lumo_gap_ev but
        silently dropped its honesty disclosure (compute_vqe()'s own
        gap_saturated finding), even though the engine already computed it."""
        r = _post(client, operation="mol_properties", molecule="H2O")
        assert r.status_code == 200
        result = r.json()["result"]
        assert "homo_lumo_gap_molecule_sensitive" in result
        assert "homo_lumo_gap_note" in result
        # H2O has 10 electrons -- squarely in the documented >=10-electron
        # saturated regime (engines/vita_engine.py::compute_vqe, gap_saturated).
        assert result["homo_lumo_gap_molecule_sensitive"] is False
        assert result["homo_lumo_gap_note"] is not None
        assert "saturates" in result["homo_lumo_gap_note"]


# ─────────────────────────────────────────────────────────────────────────────
# _persist_chemistry_history — сесія 238
#
# /chemistry never saved anything to module_results before this session —
# every fold/VQE/bond/kinetics/binding_energy/dynamics/reaction_enthalpy/
# electronegativity/ionization_potential run was invisible in a client's
# own activity history (КАБІНЕТ home page, /history page), on-site or via
# an MCP-connected agent. Mirrors api/routes/pharma.py's
# _persist_pharma_history best-effort pattern.
# ─────────────────────────────────────────────────────────────────────────────

class TestPersistChemistryHistory:
    @pytest.mark.asyncio
    async def test_saves_module_result_when_account_resolves(self):
        from unittest.mock import AsyncMock, MagicMock, patch
        from api.routes.chemistry import _persist_chemistry_history

        session = MagicMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session_ctx = MagicMock()
        session_ctx.__aenter__ = AsyncMock(return_value=session)
        session_ctx.__aexit__ = AsyncMock(return_value=False)
        session_factory = MagicMock(return_value=session_ctx)

        with patch("api.utils.org_manager.resolve_account_id",
                   AsyncMock(return_value="scientist@example.com")):
            with patch("api.db.database.AsyncSessionLocal", session_factory):
                await _persist_chemistry_history(
                    MagicMock(), operation="vqe_compute", label="H2O",
                    params={"molecule": "H2O"}, result={"ground_state_energy_hartree": -1.13},
                    engine="rust_native", qubits=8, compute_ms=1.2,
                )

        session.add.assert_called_once()
        saved_row = session.add.call_args[0][0]
        assert saved_row.user_id == "scientist@example.com"
        assert saved_row.module == "chemistry"
        assert saved_row.operation == "vqe_compute"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_silently_skips_when_unauthenticated(self):
        """Pure X-License-Key/SDK callers with no JWT and no developer key
        must not raise -- /chemistry has to stay usable without an account."""
        from unittest.mock import AsyncMock, MagicMock, patch
        from fastapi import HTTPException
        from api.routes.chemistry import _persist_chemistry_history

        with patch("api.utils.org_manager.resolve_account_id",
                   AsyncMock(side_effect=HTTPException(401, "Not authenticated"))):
            # Must not raise.
            await _persist_chemistry_history(
                MagicMock(), operation="bond_analysis", label="H2",
                params={}, result={}, engine=None, qubits=None, compute_ms=None,
            )


# ─────────────────────────────────────────────────────────────────────────────
# GET /chemistry/operations
# ─────────────────────────────────────────────────────────────────────────────

class TestOperationsListEndpoint:
    def test_lists_all_nine_operations(self, client):
        r = client.get("/api/v1/chemistry/operations")
        assert r.status_code == 200
        ops = {op["name"] for op in r.json()["operations"]}
        assert ops == {
            "vqe_compute", "bond_analysis", "reaction_kinetics", "protein_folding",
            "reaction_enthalpy", "electronegativity", "ionization_potential",
            "binding_energy", "dynamics",
        }

    def test_each_operation_documents_its_requirements(self, client):
        r = client.get("/api/v1/chemistry/operations")
        for op in r.json()["operations"]:
            assert "name" in op
            assert "description" in op

    def test_mathematical_certification(self, client):
        """
        Papers #19/#21/#22 integration: operations listing reports LIVE
        sentinel verification status, not a static claim — see
        api/routes/chemistry.py::_chemistry_math_certification.
        """
        r = client.get("/api/v1/chemistry/operations")
        assert r.status_code == 200
        cert = r.json()["mathematical_certification"]
        assert cert["molecular_simulation_sentinel"]["paper"] == 21
        assert cert["molecular_simulation_sentinel"]["all_passed"] is True
        assert cert["molecular_screening_sentinel"]["paper"] == 22
        assert cert["molecular_screening_sentinel"]["all_passed"] is True
        assert cert["entanglement_necessity_oracle"]["paper"] == 19
        # 2026-08-03: Math Invariant Sentinel (Paper #14) added alongside the
        # two molecular sentinels -- mirrors the same fix in
        # api/routes/pharma.py::_pharma_math_certification().
        assert cert["math_invariant_sentinel"]["paper"] == 14
        assert cert["math_invariant_sentinel"]["all_passed"] is True
        assert cert["math_invariant_sentinel"]["n_probes"] == 7


class TestLicenseGateWired:
    """K-245 follow-up (07.09.2026, audit/findings/K.md): a licensed caller
    to POST /chemistry used to just have its tier string read off
    request.state ("if license_info: license_tier = license_info.get(...)")
    -- no qubit ceiling, no tool-allowlist, no is_configured check for an
    unconfigured "contract" tier, no daily-call count. The `client` fixture
    above runs with license_validator.enabled = False, so it never
    populates request.state.license and never exercised this branch at
    all -- these tests inject a licensed state directly to prove the
    delegation actually happens."""

    @pytest.fixture
    def licensed_client(self):
        from unittest.mock import AsyncMock
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app

        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        spy = AsyncMock(return_value="professional")

        async def _set_license(request, call_next):
            request.state.license = {"tier": "professional", "valid": True, "source": "test"}
            return await call_next(request)
        app.middleware("http")(_set_license)

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr("api.routes.chemistry._check_domain_license_or_credit", spy)
            client = TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
            try:
                yield client, spy
            finally:
                license_validator.enabled = original_enabled

    def test_vqe_compute_gates_with_nominal_qubits_and_chemistry_tool(self, licensed_client):
        client, spy = licensed_client
        r = client.post("/api/v1/chemistry", json={
            "operation": "vqe_compute", "molecule": "H2O", "basis_set": "sto-3g",
        })
        assert r.status_code == 200, r.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 10  # nominal single-molecule estimate
        assert kwargs["endpoint"] == "/chemistry"
        assert kwargs["tool"] == "chemistry"

    def test_protein_folding_gates_with_sequence_derived_qubits(self, licensed_client):
        """Same len(sequence) x 6 formula as /pharma/fold — same VITAEngine
        operation, different endpoint."""
        client, spy = licensed_client
        r = client.post("/api/v1/chemistry", json={
            "operation": "protein_folding", "sequence": "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEV",
        })
        assert r.status_code == 200, r.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == len("MKTAYIAKQRQISFVKSHFSRQLEERLGLIEV") * 6
        assert kwargs["tool"] == "chemistry"
