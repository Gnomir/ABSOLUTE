# -*- coding: utf-8 -*-
"""
Unit tests for engines/universal_vqe_engine.py.

RDKit-only functions (geometry, charge/multiplicity, active-space
arithmetic) run everywhere RDKit is installed (it is, per requirements.txt).
Real pyscf/openfermion computation (build_molecular_hamiltonian,
run_uccsd_vqe, exact_ground_state, run_universal_vqe) is skipped unless
those are installed -- they have no Windows wheel on PyPI (confirmed live
via the PyPI JSON API, 2026-08-22) and only run inside the Linux Docker
deployment. See docs/LAB_INTEGRATION_GUIDE.md for the live-verification
procedure via `docker exec absolute-api`.
"""
import os
import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from engines.universal_vqe_engine import (
    smiles_to_geometry,
    estimate_charge_and_multiplicity,
    auto_active_space,
    UniversalVQEError,
    _DEPS_AVAILABLE,
    _DEFAULT_QUBIT_CEILING,
    _HARD_QUBIT_CEILING,
)

_needs_pyscf = pytest.mark.skipif(
    not _DEPS_AVAILABLE, reason="pyscf/openfermion not installed (Windows dev env)"
)


class TestSmilesToGeometry:
    def test_water_has_three_atoms(self):
        geometry = smiles_to_geometry("O")
        assert len(geometry) == 3
        symbols = sorted(sym for sym, _ in geometry)
        assert symbols == ["H", "H", "O"]

    def test_coordinates_are_finite_floats(self):
        geometry = smiles_to_geometry("CCO")
        for _, (x, y, z) in geometry:
            assert all(isinstance(v, float) for v in (x, y, z))

    def test_deterministic_across_calls(self):
        # Fixed randomSeed=42 in EmbedMolecule -- same SMILES must give the
        # same geometry every time (reproducibility-receipt discipline).
        g1 = smiles_to_geometry("CCO")
        g2 = smiles_to_geometry("CCO")
        assert g1 == g2

    def test_empty_smiles_raises(self):
        with pytest.raises(UniversalVQEError, match="Empty SMILES"):
            smiles_to_geometry("")

    def test_invalid_smiles_raises(self):
        with pytest.raises(UniversalVQEError, match="Invalid SMILES"):
            smiles_to_geometry("not a smiles!!!")

    def test_unsupported_element_raises(self):
        with pytest.raises(UniversalVQEError, match="not supported"):
            smiles_to_geometry("C[Fe]C")

    def test_diatomic_bond_length_is_physically_plausible(self):
        # K-99/K-100 (audit/findings/K.md, 2026-08-24): MMFFOptimizeMolecule
        # silently (return code 0) corrupted small homonuclear diatomics'
        # geometry -- confirmed live for N2 (EmbedMolecule alone: 1.11 A,
        # close to the real 1.098 A; after MMFF: 1.46 A) and F2 (embed
        # 1.326 A vs real 1.412 A; MMFF pushed it to 1.480 A). This is what
        # produced the ~5.3 eV wrong ground-state energy K-52 introduced and
        # K-97/K-98/K-99 had to fix in the hand-typed reference tables --
        # the live pipeline itself was silently generating a bad geometry.
        # Fixed by skipping MMFF for 2-atom systems (UFF only, which does
        # not have this failure mode for either molecule in the same live
        # test). This test guards the live pipeline's own geometry output,
        # independent of any hand-typed reference table.
        import math

        cases = {
            "N#N": 1.098,   # N2
            "FF": 1.412,    # F2
            "O=O": 1.208,   # O2
            "[H][H]": 0.741,  # H2
        }
        for smiles, real_length in cases.items():
            geometry = smiles_to_geometry(smiles)
            assert len(geometry) == 2, smiles
            (_, p1), (_, p2) = geometry
            d = math.dist(p1, p2)
            assert abs(d - real_length) < 0.15, (
                f"{smiles}: bond length {d:.4f} A is implausibly far from "
                f"the real {real_length} A (MMFF-corruption regression?)"
            )


class TestChargeAndMultiplicity:
    def test_neutral_singlet_default(self):
        charge, mult = estimate_charge_and_multiplicity("O")
        assert charge == 0
        assert mult == 1

    def test_explicit_cation_charge(self):
        charge, mult = estimate_charge_and_multiplicity("[NH4+]")
        assert charge == 1

    def test_invalid_smiles_raises(self):
        with pytest.raises(UniversalVQEError):
            estimate_charge_and_multiplicity("not a smiles!!!")


class TestAutoActiveSpace:
    def test_small_molecule_no_reduction(self):
        # 5 orbitals -> 10 qubits, fits under the hard ceiling (12) without
        # truncation. Water's real 7-orbital/10-electron space does NOT fit
        # under the new (post-OOM-fix) ceilings any more -- see
        # test_water_hartree_fock_energy_is_plausible, which now expects
        # truncation instead.
        electrons, orbitals, applied = auto_active_space(
            6, 5, qubit_ceiling=_HARD_QUBIT_CEILING
        )
        assert applied is False
        assert electrons == 6
        assert orbitals == 5

    def test_large_molecule_reduced_within_ceiling(self):
        # Real, chemically self-consistent numbers (ethanol/STO-3G, live-
        # measured): 26 electrons -> 13 occupied orbitals, 21 orbitals total
        # -> 8 virtual orbitals available. (The previous version of this
        # test used made-up (68, 30) -- 68 electrons need 34 occupied
        # orbitals, more than the 30 orbitals given, which cannot happen for
        # a real molecule and masked the bug below.)
        electrons, orbitals, applied = auto_active_space(
            26, 21, qubit_ceiling=_DEFAULT_QUBIT_CEILING
        )
        assert applied is True
        assert 2 * orbitals <= _DEFAULT_QUBIT_CEILING
        assert electrons <= 26
        assert orbitals <= 21

    def test_never_selects_more_orbitals_than_exist(self):
        """Regression for a live IndexError (2026-08-22): water (10
        electrons, 7 orbitals -- 5 occupied, only 2 virtual) at the default
        qubit_ceiling requested more virtual orbitals than existed, which
        openfermion's get_active_space_integrals() read as an out-of-bounds
        array index. Every (electrons, orbitals) combination where occupied
        <= orbitals (the only chemically possible case) must return
        active_orbitals <= orbitals."""
        cases = [
            (10, 7),   # water/STO-3G
            (26, 21),  # ethanol/STO-3G
            (2, 1),    # H2/STO-3G
            (68, 68),  # a large molecule with equal orbitals/2*electrons
        ]
        for n_electrons, n_orbitals in cases:
            for ceiling in (2, 6, 10, 12):
                electrons, orbitals, applied = auto_active_space(
                    n_electrons, n_orbitals, qubit_ceiling=ceiling
                )
                assert orbitals <= n_orbitals, (
                    f"electrons={n_electrons} orbitals={n_orbitals} "
                    f"ceiling={ceiling} -> selected {orbitals} orbitals"
                )
                assert electrons <= n_electrons

    def test_active_space_always_has_at_least_one_orbital(self):
        electrons, orbitals, applied = auto_active_space(2, 1, qubit_ceiling=2)
        assert orbitals >= 1
        assert electrons >= 0

    def test_hard_ceiling_matches_documented_constant(self):
        assert _HARD_QUBIT_CEILING >= _DEFAULT_QUBIT_CEILING


@_needs_pyscf
class TestRealPipeline:
    """Only runs where pyscf/openfermion are actually installed (Docker)."""

    def test_water_hartree_fock_energy_is_plausible(self):
        from engines.universal_vqe_engine import build_molecular_hamiltonian

        geometry = smiles_to_geometry("O")
        # qubit_ceiling=12 -- the hard ceiling (see the module-level comment
        # on _HARD_QUBIT_CEILING: 16 qubits OOM-killed the container on a
        # real molecule's full Hamiltonian; 12 is the highest value
        # confirmed safe end-to-end). Water's full space is 14 qubits, so
        # this DOES apply active-space truncation -- HF energy itself is
        # unaffected (computed on the untruncated molecule before the qubit
        # Hamiltonian is built).
        molecule, qubit_ham, n_qubits, applied, active_e, notes = build_molecular_hamiltonian(
            geometry, "sto-3g", charge=0, multiplicity=1, qubit_ceiling=12,
        )
        # STO-3G water HF energy is well-known to be close to -74.96 Hartree;
        # RDKit's geometry differs slightly from the textbook equilibrium
        # geometry, so allow a modest tolerance rather than an exact match.
        assert -76.0 < molecule.hf_energy < -73.5
        assert applied is True
        assert n_qubits <= 12

    def test_run_universal_vqe_water_converges_toward_exact(self):
        from engines.universal_vqe_engine import run_universal_vqe

        # UCCSD equals full CI for a system this small in STO-3G, but COBYLA
        # needs real iteration budget to get there. Live measurement
        # (2026-08-22, full 14-qubit space, 65 UCCSD parameters) showed 200
        # iterations only recovers ~23% of the correlation energy
        # (vqe_error=0.040 Hartree); 1000 iterations reaches 0.0010 Hartree,
        # below chemical accuracy (~0.0016 Hartree). This test runs at the
        # hard qubit ceiling (12, see _HARD_QUBIT_CEILING) with fewer
        # parameters than that full-space case, so 300 iterations is a
        # reasonable (if not always fully converged) test-speed budget --
        # not a claim of guaranteed full convergence.
        result = run_universal_vqe("O", basis_set="sto-3g", qubit_ceiling=12, max_iterations=300)
        assert result.n_atoms == 3
        assert result.n_ansatz_parameters > 0
        assert result.vqe_error_hartree < 0.03
        # HF energy itself must be correct regardless of VQE convergence --
        # this is the real ab initio Hartree-Fock value, not a heuristic.
        assert -75.0 < result.hartree_fock_energy_hartree < -74.9

    def test_exact_ground_state_is_deterministic(self):
        from engines.universal_vqe_engine import build_molecular_hamiltonian, exact_ground_state

        geometry = smiles_to_geometry("O")
        _, qubit_ham, n_qubits, _, _, _ = build_molecular_hamiltonian(
            geometry, "sto-3g", charge=0, multiplicity=1, qubit_ceiling=12,
        )
        e1 = exact_ground_state(qubit_ham, n_qubits)
        e2 = exact_ground_state(qubit_ham, n_qubits)
        assert e1 == e2

    def test_h2_converges_essentially_exactly_and_fast(self):
        """H2/STO-3G has only 4 qubits / 2 UCCSD parameters -- small enough
        to fully converge quickly, unlike water's 65-parameter full space."""
        from engines.universal_vqe_engine import run_universal_vqe

        result = run_universal_vqe("[H][H]", basis_set="sto-3g", qubit_ceiling=12, max_iterations=300)
        assert result.converged is True
        assert result.vqe_error_hartree < 1e-4
        assert result.active_space_applied is False
