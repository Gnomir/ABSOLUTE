# -*- coding: utf-8 -*-
"""
Tests for core/cheap_smiles_proxy.py (K-258, 12.09.2026, audit/findings/K.md)
-- the Stage -1 raw-SMILES pre-screen that runs BEFORE parse_smiles()/RDKit.

The critical property under test is not "is the estimate close to the real
MW" (it is deliberately not) but "is the estimate NEVER an overestimate" --
i.e. is it a genuine mathematical lower bound. This is verified empirically
against real RDKit-computed MW for a real, chemically diverse panel (not
just aspirin/caffeine), because a lower-bound proof on paper is only as
good as its verification against the real reference implementation it is
meant to safely approximate.
"""
import pytest

from core.cheap_smiles_proxy import (
    heavy_atom_mass_lower_bound,
    provably_exceeds_lipinski_mw,
    smiles_syntax_error,
)

rdkit = pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")
from rdkit import Chem
from rdkit.Chem import Descriptors

# Real, chemically diverse molecules -- includes halogen-rich (chlorpromazine,
# atorvastatin has F), a phosphorus-containing compound, a sulfur-rich one,
# a small molecule, and a genuinely large one (>500 Da) to exercise both
# sides of the Lipinski MW cutoff with REAL compounds, not synthetic edge cases.
REAL_MOLECULES = {
    "aspirin": "CC(=O)Oc1ccccc1C(=O)O",
    "caffeine": "Cn1cnc2c1c(=O)n(c(=O)n2C)C",
    "ibuprofen": "CC(C)Cc1ccc(cc1)C(C)C(=O)O",
    "chlorpromazine": "CN(C)CCCN1c2ccccc2Sc2ccc(Cl)cc21",  # Cl-rich, real drug
    "atorvastatin": "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O",  # F, MW~558 (>500)
    "penicillin_g": "CC1(C)S[C@@H]2[C@H](NC(=O)Cc3ccccc3)C(=O)N2[C@H]1C(=O)O",  # S-rich
    "fosfomycin": "C[C@H]1O[C@@H]1P(=O)(O)O",  # P-containing
    "ethanol": "CCO",  # tiny
    "boronic_acid_example": "OB(O)c1ccccc1",  # boron, real (phenylboronic acid)
}


class TestHeavyAtomMassLowerBound:
    @pytest.mark.parametrize("name,smiles", list(REAL_MOLECULES.items()))
    def test_never_exceeds_real_rdkit_mw(self, name, smiles):
        """The mathematical property under test: for every real molecule,
        the heavy-atom-only sum must be <= RDKit's real MolWt (which
        includes all hydrogens). This is the actual safety guarantee the
        pre-filter's rejection logic depends on."""
        mol = Chem.MolFromSmiles(smiles)
        assert mol is not None, f"{name}: RDKit could not parse test SMILES"
        real_mw = Descriptors.MolWt(mol)
        lower_bound = heavy_atom_mass_lower_bound(smiles)
        assert lower_bound <= real_mw + 1e-6, (
            f"{name}: lower bound {lower_bound} exceeded real MW {real_mw} "
            f"-- this would make the pre-filter UNSAFE (false rejection risk)"
        )

    def test_ethanol_far_below_threshold(self):
        assert heavy_atom_mass_lower_bound("CCO") < 100.0

    def test_empty_string(self):
        assert heavy_atom_mass_lower_bound("") == 0.0

    def test_halogens_correctly_tokenized_not_double_counted(self):
        # "Cl" must be tokenized as ONE chlorine (35.45), not as a
        # carbon (12.011) plus a stray 'l' -- 'l' is not a valid atom
        # token and must contribute nothing on its own.
        bound = heavy_atom_mass_lower_bound("ClC")  # Cl + C
        assert abs(bound - (35.45 + 12.011)) < 1e-6

    def test_aromatic_lowercase_atoms_counted(self):
        # benzene: 6 aromatic carbons, no explicit H
        bound = heavy_atom_mass_lower_bound("c1ccccc1")
        assert abs(bound - 6 * 12.011) < 1e-6

    def test_ring_closure_digits_not_counted_as_atoms(self):
        # the '1' and '2' ring-closure labels must not be misread as atoms
        bound = heavy_atom_mass_lower_bound("C1CC2CCC12")
        assert abs(bound - 6 * 12.011) < 1e-6

    def test_bracket_atoms_still_counted(self):
        # stereo/charge-annotated atoms inside [...] must still be counted
        bound_plain = heavy_atom_mass_lower_bound("CC")
        bound_stereo = heavy_atom_mass_lower_bound("[C@@H](C)C")
        assert bound_stereo >= bound_plain


class TestProvablyExceedsLipinskiMw:
    def test_small_real_molecule_not_flagged(self):
        assert provably_exceeds_lipinski_mw(REAL_MOLECULES["aspirin"], mw_limit=500.0) is False

    def test_large_real_molecule_flagged(self):
        # atorvastatin real MW ~558.6 Da, well over the 500 Da Lipinski
        # cutoff -- its heavy-atom-only lower bound must already exceed
        # 500 for the pre-filter to be useful, not just theoretically safe.
        assert provably_exceeds_lipinski_mw(REAL_MOLECULES["atorvastatin"], mw_limit=500.0) is True

    def test_never_flags_a_real_compound_that_passes_lipinski_mw(self):
        """The end-to-end safety property: for every real molecule in the
        panel whose REAL MW is <= 500, the cheap pre-filter must never
        claim it provably exceeds 500 -- zero false rejections."""
        for name, smiles in REAL_MOLECULES.items():
            mol = Chem.MolFromSmiles(smiles)
            real_mw = Descriptors.MolWt(mol)
            flagged = provably_exceeds_lipinski_mw(smiles, mw_limit=500.0)
            if real_mw <= 500.0:
                assert not flagged, f"{name}: real MW {real_mw} <= 500 but was falsely flagged as exceeding it"


class TestSmilesSyntaxError:
    """K-262 (12.09.2026, audit/findings/K.md): adapted from 13.04-20.04/
    filter/ЖУРНАЛ АУДИТУ.md §3 (відсів-салоєд.md::validate_smiles_syntax).
    Gives a specific reason for the prefilter cascade's optional detailed
    rejection log -- never itself a Stage 0 accept/reject decision."""

    @pytest.mark.parametrize("name,smiles", list(REAL_MOLECULES.items()))
    def test_all_real_molecules_pass_clean(self, name, smiles):
        assert smiles_syntax_error(smiles) is None, f"{name}: real, valid SMILES flagged as broken"

    def test_valid_two_digit_ring_closure(self):
        assert smiles_syntax_error("C%12CCCCC%12") is None

    def test_empty_string_flagged(self):
        assert smiles_syntax_error("") is not None

    def test_unbalanced_open_paren(self):
        err = smiles_syntax_error("CC(=O)Oc1ccccc1C(O)=O(")
        assert err is not None and "дужк" in err

    def test_unbalanced_close_paren(self):
        err = smiles_syntax_error("CC(=O)Oc1ccccc1C(O)=O)")
        assert err is not None and "дужк" in err

    def test_unmatched_ring_closure_digit(self):
        err = smiles_syntax_error("c1ccccc")  # opens ring '1', never closes it
        assert err is not None and "цикл" in err

    def test_nested_bracket_flagged(self):
        err = smiles_syntax_error("C[N[C]]")
        assert err is not None and "[" in err

    def test_unmatched_closing_bracket_flagged(self):
        err = smiles_syntax_error("C]C")
        assert err is not None

    def test_malformed_percent_ring_notation(self):
        err = smiles_syntax_error("C%1CCCCC1")  # '%' needs exactly 2 digits
        assert err is not None and "%" in err
