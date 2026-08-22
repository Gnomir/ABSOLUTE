# -*- coding: utf-8 -*-
"""
Regression tests for PharmaModule / Pharma*Result (aqoe/modules.py,
aqoe/models.py).

2026-08-22: this code path (client.pharma.screen_compounds/admet/physchem/
fold_protein/vqe/export) had ZERO test coverage before this file -- the
existing test_aqoe_sdk.py mocks a screen response only to feed it into the
separate, generic-passthrough AqoeResult class (result.py), never into
PharmaScreenResult.from_dict() or PharmaModule itself. That coverage gap is
exactly why 6 real field-mapping bugs (total_compounds, engine/
execution_time_ms across 4 classes, secondary_structure/minimum_energy/
thermal_stability_tm_k in Fold, fictional homo/lumo fields in VQE, and a
POST /pharma/export call that always raised because the real endpoint
returns raw CSV, not JSON) sat undetected.

Mock response shapes below are copied from real, live POST calls made
against the running dev server during this fix (api/routes/pharma.py's
ScreenResponse/ADMETResponse/PhysChemResponse/FoldResponse/VQEResponse),
not guessed -- each test asserts on the field mapping that was actually
broken, not just "returns something".
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from aqoe.modules import PharmaModule


# ── AqoeClient wiring ────────────────────────────────────────────────────────

def test_client_pharma_is_wired_up(monkeypatch):
    """2026-08-22: client.pharma used to raise AttributeError -- PharmaModule
    was never instantiated in AqoeClient.__init__ despite every method in
    this file being fully built and (as of this fix) correct. Wired in after
    partner confirmation. Regression guard: if this ever silently breaks
    again, every test below still passes (they construct PharmaModule
    directly) but no real caller could ever reach it -- this is the only
    test that would catch that."""
    monkeypatch.setenv("AQOE_API_KEY", "aqoe_test_key")
    from aqoe.client import AqoeClient
    client = AqoeClient(base_url="http://localhost:8000")
    assert client.pharma is not None
    assert hasattr(client.pharma, "screen_compounds")
    assert hasattr(client.pharma, "fold_protein")
    assert hasattr(client.pharma, "vqe")
    assert hasattr(client.pharma, "admet")
    assert hasattr(client.pharma, "physchem")
    assert hasattr(client.pharma, "export")
    # Same transport instance as the simple client.screen()/.admet() methods
    # -- not a second, independently-configured connection.
    assert client.pharma._t is client._http


class FakeTransport:
    """Records the last (path, body) posted and returns a queued response."""

    def __init__(self, response=None, raw_response=None):
        self._response = response
        self._raw_response = raw_response
        self.last_post = None
        self.last_post_raw = None

    def post(self, path, body):
        self.last_post = (path, body)
        return self._response

    def post_raw(self, path, body):
        self.last_post_raw = (path, body)
        return self._raw_response

    def get(self, path, params=None):
        raise NotImplementedError


# ── screen_compounds() / PharmaScreenResult ─────────────────────────────────

def test_screen_compounds_total_compounds_reads_compounds_screened():
    # Real ScreenResponse field is "compounds_screened" -- the old code
    # read "total_compounds"/"compounds" (neither real), always 0.
    fake = FakeTransport(response={
        "status": "success", "quantum_engine": "rust_native",
        "compounds_screened": 3, "qubits_used": 15, "hits": [],
        "hit_rate_pct": 0.0, "best_binding_energy": -6.3,
        "best_ic50_nm": 1000.0, "best_pic50": 3.0,
        "potent_hits_count": 0, "computation_time_ms": 1.2,
    })
    pharma = PharmaModule(fake)
    result = pharma.screen_compounds(
        compounds=[{"id": "c0", "molecular_weight": 200.0, "logp": 2.0,
                    "hbd": 1, "hba": 2, "rotatable_bonds": 3}],
        target_protein="ACE2", binding_threshold_kcal=-8.0,
    )
    assert result.total_compounds == 3
    assert result.target_protein == "ACE2"
    assert result.binding_threshold_kcal == -8.0
    assert result.engine == "rust_native"
    assert result.execution_time_ms == 1.2


def test_screen_compounds_target_protein_not_fabricated_from_response():
    """target_protein/binding_threshold_kcal are request echoes, not real
    response fields -- must come from what the caller actually passed, not
    from a d.get() that would silently return "unknown"/-7.0 forever."""
    fake = FakeTransport(response={
        "quantum_engine": "wasm", "compounds_screened": 1, "hits": [],
        "computation_time_ms": 0.5,
    })
    pharma = PharmaModule(fake)
    result = pharma.screen_compounds(
        compounds=[{"id": "c0", "molecular_weight": 100.0, "logp": 1.0,
                    "hbd": 0, "hba": 1, "rotatable_bonds": 1}],
        target_protein="EGFR", binding_threshold_kcal=-9.5,
    )
    assert result.target_protein == "EGFR"
    assert result.binding_threshold_kcal == -9.5


# ── admet() / PharmaADMETResult ──────────────────────────────────────────────

def test_admet_engine_reads_quantum_engine():
    fake = FakeTransport(response={
        "status": "success", "quantum_engine": "rust_native",
        "compounds_analyzed": 2, "qubits_used": 8,
        "results": [{"id": "c0"}, {"id": "c1"}],
        "computation_time_ms": 0.8,
    })
    pharma = PharmaModule(fake)
    result = pharma.admet(compounds=[
        {"id": "c0", "molecular_weight": 200.0, "logp": 2.0,
         "hbd": 1, "hba": 2, "rotatable_bonds": 3},
    ])
    assert result.engine == "rust_native"
    assert result.execution_time_ms == 0.8
    assert result.compounds_analyzed == 2


# ── physchem() / PharmaPhysChemResult ────────────────────────────────────────

def test_physchem_engine_reads_quantum_engine():
    fake = FakeTransport(response={
        "status": "success", "quantum_engine": "wasm",
        "compounds_analyzed": 1, "qubits_used": 4, "ph_target": 7.4,
        "results": [{"id": "c0"}], "computation_time_ms": 0.3,
    })
    pharma = PharmaModule(fake)
    result = pharma.physchem(compounds=[
        {"id": "c0", "molecular_weight": 100.0, "logp": 1.0,
         "hbd": 0, "hba": 1, "rotatable_bonds": 1},
    ])
    assert result.engine == "wasm"
    assert result.execution_time_ms == 0.3
    assert result.ph_target == 7.4


# ── fold_protein() / PharmaFoldResult ───────────────────────────────────────

def test_fold_protein_reads_real_field_names():
    # Copied verbatim from a real POST /pharma/fold response (2026-08-22).
    fake = FakeTransport(response={
        "status": "success", "quantum_engine": "rust_native",
        "sequence_length": 139, "qubits_used": 12,
        "conformational_states_per_residue": 3,
        "backbone_resolution_deg": 10.0,
        "minimum_energy_kcal_mol": -42.7,
        "structure": {"alpha_helix": 0.5259, "beta_sheet": 0.2222,
                      "random_coil": 0.2519},
        "ramachandran_score": 0.91,
        "solvent_accessibility": 0.4,
        "thermal_stability_tm_k": 341.2,
        "ph_stability": {"optimal_ph": 8.4, "stable_range_low": 4.9,
                         "stable_range_high": 9.9},
        "computation_time_ms": 2.1,
        "confidence": 0.85,
    })
    pharma = PharmaModule(fake)
    result = pharma.fold_protein(sequence="MKTAYIAKQR")

    assert result.sequence_length == 139
    assert result.minimum_energy_kcal_mol == -42.7
    assert result.thermal_stability_tm_k == 341.2
    assert result.secondary_structure == {
        "alpha_helix": 0.5259, "beta_sheet": 0.2222, "random_coil": 0.2519}
    assert result.ph_stability == {
        "optimal_ph": 8.4, "stable_range_low": 4.9, "stable_range_high": 9.9}
    assert result.engine == "rust_native"
    assert result.execution_time_ms == 2.1


def test_fold_protein_no_fabricated_fields_survive():
    """radius_of_gyration_A/ph_correction/temperature_correction never
    existed on the real response under any name -- they must not appear
    on PharmaFoldResult at all (removed, not silently defaulted)."""
    from aqoe.models import PharmaFoldResult
    field_names = {f for f in PharmaFoldResult.__dataclass_fields__}
    assert "radius_of_gyration_A" not in field_names
    assert "ph_correction" not in field_names
    assert "temperature_correction" not in field_names


# ── vqe() / PharmaVQEResult ──────────────────────────────────────────────────

def test_vqe_reads_real_field_names():
    # Copied verbatim from a real POST /pharma/vqe response (2026-08-22).
    fake = FakeTransport(response={
        "status": "success", "quantum_engine": "rust_native",
        "molecule": "H2", "basis_set": "sto-3g", "qubits_used": 2,
        "ground_state_energy_hartree": -1.137,
        "ground_state_energy_ev": -30.94,
        "iterations_to_converge": 27,
        "converged": True,
        "energy_error_hartree": 0.0004,
        "computation_time_ms": 5.3,
    })
    pharma = PharmaModule(fake)
    result = pharma.vqe(molecule="H2")

    assert result.iterations == 27
    assert result.energy_error_hartree == 0.0004
    assert result.engine == "rust_native"
    assert result.execution_time_ms == 5.3
    assert result.converged is True


def test_vqe_no_fabricated_orbital_fields_survive():
    """homo_energy/lumo_energy/homo_lumo_gap never existed on the real
    response under any name -- must not appear on PharmaVQEResult."""
    from aqoe.models import PharmaVQEResult
    field_names = {f for f in PharmaVQEResult.__dataclass_fields__}
    assert "homo_energy" not in field_names
    assert "lumo_energy" not in field_names
    assert "homo_lumo_gap" not in field_names


# ── export() / PharmaExportResult ───────────────────────────────────────────

def test_export_uses_post_raw_not_post():
    """POST /pharma/export is a StreamingResponse (real text/csv body) --
    calling the JSON-decoding post() always raised AqoeError before this
    fix. export() must call post_raw() and never touch post() for this
    endpoint."""
    csv_body = (
        "id,binding_energy_kcal_mol,ic50_nm\n"
        "c0,-8.0,100.0\n"
        "c1,-7.5,200.0\n"
    )
    fake = FakeTransport(raw_response=csv_body)
    pharma = PharmaModule(fake)
    result = pharma.export(hits=[{"id": "c0"}, {"id": "c1"}], format="csv",
                           filename="hits")

    assert fake.last_post is None, "export() must not call post() at all"
    assert fake.last_post_raw is not None
    assert fake.last_post_raw[0] == "/pharma/export"
    assert result.content == csv_body
    assert result.row_count == 2  # 2 data rows, header line excluded
    assert result.columns == ["id", "binding_energy_kcal_mol", "ic50_nm"]


def test_export_result_no_fabricated_engine_fields():
    """engine/execution_time_ms never existed for a raw CSV response --
    must not appear on PharmaExportResult."""
    from aqoe.models import PharmaExportResult
    field_names = {f for f in PharmaExportResult.__dataclass_fields__}
    assert "engine" not in field_names
    assert "execution_time_ms" not in field_names


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))
