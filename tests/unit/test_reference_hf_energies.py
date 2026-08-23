"""
Tests for core.reference_hf_energies -- the canonical HF reference-energy
table, and its consumers (engines.vita_engine, api.routes.pharma_chem_validate).

K-97/K-98 (audit/findings/K.md, 2026-08-23/24): before this canonical
module existed, engines/vita_engine.py's _VQE_MOLECULES and
api/routes/pharma_chem_validate.py's _REFERENCE_DATASET each kept an
independently hand-typed copy of "the same" reference energies, which
silently drifted apart -- several molecules off by tens of eV, confirmed
against NIST CCCBDB. These tests are the structural guard against that
class of bug recurring: they assert the two consumers actually agree with
the canonical table and with each other, so a future hand-edited literal
that reintroduces drift fails CI immediately -- no network access needed,
since the correctness of the canonical values themselves was already
established by live external verification (see
docs/reports/REFERENCE_DATA_INTEGRITY_AUDIT_2026-08-24.md).
"""
import pytest

from core.reference_hf_energies import REFERENCE_HF_ENERGIES, get_reference_energy


class TestCanonicalTableShape:
    def test_every_entry_has_all_three_basis_sets(self):
        for formula, e in REFERENCE_HF_ENERGIES.items():
            assert isinstance(e.sto3g, float), formula
            assert isinstance(e.g6_31g, float), formula
            assert isinstance(e.cc_pvdz, float), formula
            assert isinstance(e.n_electrons, int) and e.n_electrons > 0, formula

    def test_energies_are_negative_and_monotonically_lower_with_bigger_basis(self):
        # A larger, more flexible basis set can only find an equal-or-lower
        # (more negative) HF energy for the same molecule -- this is a real
        # variational-principle guarantee, not a heuristic; violating it
        # would mean a value is simply wrong.
        for formula, e in REFERENCE_HF_ENERGIES.items():
            assert e.sto3g < 0, formula
            assert e.g6_31g <= e.sto3g, f"{formula}: 6-31G should be <= STO-3G"
            assert e.cc_pvdz <= e.g6_31g, f"{formula}: cc-pVDZ should be <= 6-31G"

    def test_get_reference_energy_known_formula(self):
        assert get_reference_energy("H2", "sto-3g") == pytest.approx(-1.117506)
        assert get_reference_energy("H2", "6-31g") == pytest.approx(-1.126828)
        assert get_reference_energy("H2", "cc-pvdz") == pytest.approx(-1.128746)

    def test_get_reference_energy_unknown_formula_returns_none(self):
        assert get_reference_energy("XeF9999") is None

    def test_get_reference_energy_unknown_basis_returns_none(self):
        assert get_reference_energy("H2", "aug-cc-pvtz") is None


class TestVitaEngineUsesCanonicalTable:
    def test_vqe_molecules_matches_canonical_for_every_shared_formula(self):
        from engines.vita_engine import _VQE_MOLECULES

        for formula, e in REFERENCE_HF_ENERGIES.items():
            assert formula in _VQE_MOLECULES, f"{formula} missing from _VQE_MOLECULES"
            entry = _VQE_MOLECULES[formula]
            assert entry["sto-3g"] == pytest.approx(e.sto3g), formula
            assert entry["6-31g"] == pytest.approx(e.g6_31g), formula
            assert entry["cc-pvdz"] == pytest.approx(e.cc_pvdz), formula
            assert entry["n_electrons"] == e.n_electrons, formula


class TestPharmaChemValidateUsesCanonicalTable:
    def test_reference_dataset_matches_canonical_for_every_shared_formula(self):
        from api.routes.pharma_chem_validate import _REFERENCE_DATASET

        by_formula = {m["formula"]: m for m in _REFERENCE_DATASET}
        for formula, e in REFERENCE_HF_ENERGIES.items():
            if formula not in by_formula:
                continue  # not every canonical molecule is in the 48-molecule validation set
            ref = by_formula[formula]["ref_energy_hartree"]
            assert ref is not None, formula
            assert ref == pytest.approx(e.sto3g), (
                f"{formula}: pharma_chem_validate ref_energy_hartree ({ref}) "
                f"disagrees with the canonical STO-3G value ({e.sto3g}) -- "
                f"the two must never drift apart again (K-97/K-98)."
            )

    def test_no_dataset_entry_has_a_stale_literal_that_differs_from_the_dict_value(self):
        # Guards specifically against the K-98 failure mode: a molecule's
        # dict-literal ref_energy_hartree written in the source file no
        # longer matching what the override loop actually installs at
        # import time (i.e. someone edits the visible literal but not the
        # canonical table, or vice versa, and they silently diverge again).
        import ast
        import inspect

        from api.routes import pharma_chem_validate as mod

        source = inspect.getsource(mod)
        tree = ast.parse(source)
        literal_energies = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                keys = [k.value if isinstance(k, ast.Constant) else None for k in node.keys]
                if "formula" in keys and "ref_energy_hartree" in keys:
                    formula_node = node.values[keys.index("formula")]
                    energy_node = node.values[keys.index("ref_energy_hartree")]
                    if isinstance(formula_node, ast.Constant) and isinstance(
                        energy_node, ast.Constant
                    ) and isinstance(energy_node.value, (int, float)):
                        literal_energies[formula_node.value] = float(energy_node.value)

        for formula, literal_value in literal_energies.items():
            canonical = get_reference_energy(formula)
            if canonical is None:
                continue
            assert literal_value == pytest.approx(canonical), (
                f"{formula}: the visible dict literal in pharma_chem_validate.py "
                f"({literal_value}) no longer matches core/reference_hf_energies.py "
                f"({canonical}) -- update the literal so the file stays "
                f"self-consistent for a human reader, even though the override "
                f"loop makes the canonical value the one actually used at runtime."
            )
