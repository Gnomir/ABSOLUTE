# -*- coding: utf-8 -*-
"""
Unit tests — Pharma SDF Integration (api/routes/pharma_sdf.py)

Tests the pure Python helpers (no HTTP server required):
  - parse_sdf_molecules: SDF text → list of dicts
  - build_sdf_output:    molecules + scores → enriched SDF string
  - build_csv_output:    molecules + scores → CSV string
  - Module-level constants and router registration

Recreated in session 138 (E-01 fix: source file was missing, pyc existed).
"""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path so api.routes.pharma_sdf can be imported
_ROOT = Path(__file__).parent.parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pytest

from api.routes.pharma_sdf import (
    parse_sdf_molecules,
    build_sdf_output,
    build_csv_output,
    _SMILES_KEYS,
    _MAX_SDF_BYTES,
    _MAX_MOLECULES,
    router,
)

# ── SDF fixtures ──────────────────────────────────────────────────────────────

_SDF_SINGLE = """\
aspirin
  AQOE

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CC(=O)OC1=CC=CC=C1C(=O)O

> <MW>
180.16

$$$$
"""

_SDF_TWO_MOLECULES = """\
mol_a
  AQOE

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CCO

$$$$
mol_b
  AQOE

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
c1ccccc1

$$$$
"""

_SDF_CANONICAL = """\
paracetamol

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <Canonical_SMILES>
CC(=O)Nc1ccc(O)cc1

$$$$
"""

_SDF_NO_SMILES = """\
nomol

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <MolWeight>
250.0

$$$$
"""

_SDF_WITH_PROPS = """\
aspirin

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CC(=O)OC1=CC=CC=C1C(=O)O

> <Activity>
IC50=5.2uM

> <Source>
ChemDraw

$$$$
"""


# ── parse_sdf_molecules ───────────────────────────────────────────────────────

class TestParseSdfMolecules:
    def test_empty_sdf_returns_empty_list(self):
        assert parse_sdf_molecules("") == []

    def test_single_molecule_smiles_property(self):
        mols = parse_sdf_molecules(_SDF_SINGLE)
        assert len(mols) == 1
        assert mols[0]["smiles"] == "CC(=O)OC1=CC=CC=C1C(=O)O"

    def test_multiple_molecules_count(self):
        mols = parse_sdf_molecules(_SDF_TWO_MOLECULES)
        assert len(mols) == 2

    def test_molecule_name_preserved(self):
        mols = parse_sdf_molecules(_SDF_SINGLE)
        assert mols[0]["name"] == "aspirin"

    def test_molecule_missing_smiles_skipped(self):
        mols = parse_sdf_molecules(_SDF_NO_SMILES)
        assert len(mols) == 0

    def test_canonical_smiles_key_recognized(self):
        mols = parse_sdf_molecules(_SDF_CANONICAL)
        assert len(mols) == 1
        assert "CC(=O)Nc1ccc(O)cc1" in mols[0]["smiles"]

    def test_properties_dict_preserved(self):
        mols = parse_sdf_molecules(_SDF_WITH_PROPS)
        assert "Activity" in mols[0]["properties"]
        assert "Source" in mols[0]["properties"]

    def test_mw_property_preserved(self):
        mols = parse_sdf_molecules(_SDF_SINGLE)
        assert "MW" in mols[0]["properties"]
        assert "180" in mols[0]["properties"]["MW"]

    def test_two_molecules_smiles_distinct(self):
        mols = parse_sdf_molecules(_SDF_TWO_MOLECULES)
        smiles_set = {m["smiles"] for m in mols}
        assert len(smiles_set) == 2

    def test_only_separator_blocks_ignored(self):
        sdf = "$$$$\n$$$$\n$$$$\n"
        assert parse_sdf_molecules(sdf) == []


# ── build_sdf_output ──────────────────────────────────────────────────────────

class TestBuildSdfOutput:
    def _mol_and_score(self):
        mol = {"name": "aspirin",
               "smiles": "CC(=O)OC1=CC=CC=C1C(=O)O",
               "properties": {"MW": "180.16"}}
        score = {"probability": 0.923456789,
                 "ic50_nm": 52.3412,
                 "qed": 0.7812,
                 "engine": "rust_native",
                 "admet_risk": "low"}
        return mol, score

    def test_contains_molecule_name(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol], [score])
        assert "aspirin" in out

    def test_terminates_with_record_separator(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol], [score])
        assert "$$$$" in out

    def test_probability_six_decimal_places(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol], [score])
        assert "0.923457" in out

    def test_ic50_four_decimal_places(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol], [score])
        assert "52.3412" in out

    def test_engine_field_present(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol], [score])
        assert "rust_native" in out

    def test_admet_risk_field_present(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol], [score])
        assert "AQOE_ADMET_Risk" in out

    def test_original_property_passthrough(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol], [score])
        assert "MW" in out and "180.16" in out

    def test_two_molecules_two_terminators(self):
        mol, score = self._mol_and_score()
        out = build_sdf_output([mol, mol], [score, score])
        assert out.count("$$$$") == 2


# ── build_csv_output ──────────────────────────────────────────────────────────

class TestBuildCsvOutput:
    def _mol_and_score(self):
        mol = {"name": "etoh",
               "smiles": "CCO",
               "properties": {"Solubility": "high"}}
        score = {"probability": 0.75, "ic50_nm": 100.0,
                 "qed": 0.60, "engine": "wasm", "admet_risk": "medium"}
        return mol, score

    def test_empty_input_returns_empty_string(self):
        assert build_csv_output([], []) == ""

    def test_headers_present(self):
        mol, score = self._mol_and_score()
        csv_out = build_csv_output([mol], [score])
        assert "name" in csv_out
        assert "smiles" in csv_out

    def test_aqoe_probability_column_header(self):
        mol, score = self._mol_and_score()
        csv_out = build_csv_output([mol], [score])
        assert "aqoe_probability" in csv_out

    def test_row_count_matches_molecules(self):
        mol, score = self._mol_and_score()
        csv_out = build_csv_output([mol, mol], [score, score])
        # header line + 2 data lines (+ trailing newline)
        lines = [ln for ln in csv_out.splitlines() if ln.strip()]
        assert len(lines) == 3  # header + 2 rows

    def test_original_property_column_included(self):
        mol, score = self._mol_and_score()
        csv_out = build_csv_output([mol], [score])
        assert "Solubility" in csv_out


# ── Module structure ──────────────────────────────────────────────────────────

class TestModuleStructure:
    def test_max_sdf_bytes_is_50mb(self):
        assert _MAX_SDF_BYTES == 50 * 1024 * 1024

    def test_max_molecules_is_100k(self):
        assert _MAX_MOLECULES == 100_000

    def test_smiles_keys_contains_smiles_upper(self):
        assert "SMILES" in _SMILES_KEYS

    def test_smiles_keys_contains_smiles_lower(self):
        assert "smiles" in _SMILES_KEYS

    def test_smiles_keys_contains_canonical(self):
        assert "Canonical_SMILES" in _SMILES_KEYS

    def test_router_is_api_router(self):
        from fastapi import APIRouter
        assert isinstance(router, APIRouter)

    def test_router_has_screen_sdf_route(self):
        routes = [r.path for r in router.routes]
        assert any("screen" in p and "sdf" in p for p in routes)

    def test_router_has_admet_sdf_route(self):
        routes = [r.path for r in router.routes]
        assert any("admet" in p and "sdf" in p for p in routes)

    def test_router_has_capabilities_route(self):
        routes = [r.path for r in router.routes]
        assert any("capabilities" in p for p in routes)
