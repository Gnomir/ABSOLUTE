"""Tests for pharma SDF integration module (api/routes/pharma_sdf.py)."""

import io
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from api.routes.pharma_sdf import (
    parse_sdf_molecules,
    build_sdf_output,
    build_csv_output,
    _SMILES_KEYS,
    _MAX_SDF_BYTES,
    _MAX_MOLECULES,
)


# ── SDF fixtures ──────────────────────────────────────────────────────────────

SDF_WITH_SMILES = """\
Aspirin
  ACD/Labs

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CC(=O)Oc1ccccc1C(=O)O

> <MW>
180.16

$$$$
Caffeine


  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
Cn1cnc2c1c(=O)n(C)c(=O)n2C

> <MW>
194.19

$$$$
"""

SDF_CANONICAL_KEY = """\
Ibuprofen
  Source

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <Canonical_SMILES>
CC(C)Cc1ccc(cc1)C(C)C(=O)O

$$$$
"""

SDF_NO_SMILES = """\
Unknown


  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <MW>
200.0

$$$$
"""

SDF_NO_TERMINATOR = """\
Aspirin


  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CC(=O)Oc1ccccc1C(=O)O
"""

SDF_EMPTY_NAMES = """\



  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CCO

$$$$
"""


# ── parse_sdf_molecules ───────────────────────────────────────────────────────

class TestParseSdfMolecules:
    def test_empty_string_returns_empty(self):
        assert parse_sdf_molecules("") == []

    def test_whitespace_returns_empty(self):
        assert parse_sdf_molecules("   \n\n  ") == []

    def test_two_molecules_with_smiles(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert len(mols) == 2

    def test_first_molecule_name(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[0]["name"] == "Aspirin"

    def test_first_molecule_smiles(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[0]["smiles"] == "CC(=O)Oc1ccccc1C(=O)O"

    def test_second_molecule_name_and_smiles(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[1]["name"] == "Caffeine"
        assert "Cn1cnc2c1" in mols[1]["smiles"]

    def test_extra_properties_preserved(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[0]["properties"]["MW"] == "180.16"

    def test_canonical_smiles_key_accepted(self):
        mols = parse_sdf_molecules(SDF_CANONICAL_KEY)
        assert len(mols) == 1
        assert "CC(C)" in mols[0]["smiles"]

    def test_molecule_without_smiles_skipped(self):
        mols = parse_sdf_molecules(SDF_NO_SMILES)
        assert mols == []

    def test_no_terminator_still_parses(self):
        mols = parse_sdf_molecules(SDF_NO_TERMINATOR)
        assert len(mols) == 1
        assert mols[0]["smiles"] == "CC(=O)Oc1ccccc1C(=O)O"

    def test_empty_name_gets_auto_name(self):
        mols = parse_sdf_molecules(SDF_EMPTY_NAMES)
        assert len(mols) == 1
        assert mols[0]["name"]  # not empty

    def test_smiles_keys_coverage(self):
        for key in ("SMILES", "Canonical_SMILES", "IsomericSMILES"):
            assert key in _SMILES_KEYS


# ── build_sdf_output ──────────────────────────────────────────────────────────

class TestBuildSdfOutput:
    def _make(self, name="Aspirin", smiles="CC(=O)O", props=None):
        return {"name": name, "smiles": smiles, "properties": props or {}}

    def _score(self, prob=0.9, ic50=100.0, qed=0.8, engine="rust_native", admet="low"):
        return {"probability": prob, "ic50_nm": ic50, "qed": qed,
                "engine": engine, "admet_risk": admet}

    def test_terminates_with_dollar_signs(self):
        out = build_sdf_output([self._make()], [self._score()])
        assert "$$$$" in out

    def test_contains_molecule_name(self):
        out = build_sdf_output([self._make(name="Aspirin")], [self._score()])
        assert "Aspirin" in out

    def test_contains_smiles_property(self):
        out = build_sdf_output([self._make(smiles="CCO")], [self._score()])
        assert "CCO" in out

    def test_contains_aqoe_probability(self):
        out = build_sdf_output([self._make()], [self._score(prob=0.9375)])
        assert "AQOE_Probability" in out
        assert "0.937500" in out

    def test_contains_aqoe_ic50(self):
        out = build_sdf_output([self._make()], [self._score(ic50=250.5)])
        assert "AQOE_IC50_nM" in out
        assert "250.5000" in out

    def test_contains_aqoe_qed(self):
        out = build_sdf_output([self._make()], [self._score(qed=0.75)])
        assert "AQOE_QED" in out

    def test_original_props_passed_through(self):
        out = build_sdf_output([self._make(props={"MW": "180.16"})], [self._score()])
        assert "MW" in out
        assert "180.16" in out

    def test_multiple_molecules(self):
        mols   = [self._make("A", "CC"), self._make("B", "CCO")]
        scores = [self._score(), self._score()]
        out = build_sdf_output(mols, scores)
        assert out.count("$$$$") == 2

    def test_empty_molecules_returns_empty(self):
        assert build_sdf_output([], []) == ""


# ── build_csv_output ─────────────────────────────────────────────────────────

class TestBuildCsvOutput:
    def _mol(self, name="A", smiles="CC"):
        return {"name": name, "smiles": smiles, "properties": {"MW": "30.0"}}

    def _score(self):
        return {"probability": 0.9, "ic50_nm": 100.0, "qed": 0.8,
                "engine": "rust_native", "admet_risk": "low"}

    def test_empty_returns_empty(self):
        assert build_csv_output([], []) == ""

    def test_has_header_row(self):
        out = build_csv_output([self._mol()], [self._score()])
        lines = out.strip().splitlines()
        assert len(lines) >= 2  # header + at least 1 row
        assert "smiles" in lines[0].lower()

    def test_contains_aqoe_columns(self):
        out = build_csv_output([self._mol()], [self._score()])
        assert "aqoe_probability" in out
        assert "aqoe_ic50_nm" in out

    def test_contains_molecule_smiles(self):
        out = build_csv_output([self._mol(smiles="CCO")], [self._score()])
        assert "CCO" in out


# ── constants ────────────────────────────────────────────────────────────────

def test_max_sdf_bytes_is_50mb():
    assert _MAX_SDF_BYTES == 50 * 1024 * 1024

def test_max_molecules_is_100k():
    assert _MAX_MOLECULES == 100_000
