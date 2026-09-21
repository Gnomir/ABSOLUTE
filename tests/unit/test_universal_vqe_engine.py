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

    def test_hydrogen_free_molecule_uses_uff_not_corrupted_mmff(self):
        """K-367 (21.09.2026, audit/findings/K.md): CO2 (3 atoms -- the
        pre-existing K-99/K-100 diatomic-only guard did not cover it)
        silently got a C=O bond stretched to 1.405 A by "successful"
        (return code 0) MMFF94 optimization -- the real value is ~1.16 A;
        raw ETKDG embedding alone (1.238 A) was already closer than MMFF's
        own optimization. Widening the existing UFF-for-diatomics guard to
        also cover any hydrogen-free molecule fixes this without touching
        the (much more common) case of organic molecules with real C-H/
        N-H/O-H content, which keep using MMFF94 unchanged."""
        import numpy as np
        geometry = smiles_to_geometry("O=C=O")
        coords = {i: np.array(xyz) for i, (_, xyz) in enumerate(geometry)}
        symbols = [sym for sym, _ in geometry]
        c_idx = symbols.index("C")
        o_idx = next(i for i, s in enumerate(symbols) if s == "O")
        bond_length = float(np.linalg.norm(coords[o_idx] - coords[c_idx]))
        # Real CO2 C=O bond length is ~1.16 A; MMFF94's corrupted result
        # was 1.405 A (0.24 A off). UFF's result stays much closer.
        assert 1.10 < bond_length < 1.35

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

    def test_o2_is_known_triplet_exception(self):
        """K-366 (21.09.2026, audit/findings/K.md): O=O's Lewis structure
        looks closed-shell (RDKit reports 0 radical electrons), but real
        molecular oxygen's ground state is a triplet -- this was silently
        computed as a wrong-electronic-state RHF singlet before this fix,
        the single largest error source (0.096 Hartree) in the K-364/K-365
        blind validation's ab-initio path. Regression pin: must stay 3, not
        fall back to the generic radical-electron count (which would give
        1 -- also wrong, just differently wrong)."""
        charge, mult = estimate_charge_and_multiplicity("O=O")
        assert (charge, mult) == (0, 3)

    def test_co2_unaffected_stays_singlet(self):
        """CO2 is genuinely closed-shell -- the O2 exception table must not
        over-fire on other double-bonded small molecules."""
        charge, mult = estimate_charge_and_multiplicity("O=C=O")
        assert (charge, mult) == (0, 1)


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

    def test_run_universal_vqe_now_returns_homo_lumo_and_ip(self):
        """K-372 (21.09.2026, audit/findings/K.md): POST /pharma/ab-initio-vqe/jobs
        -- the platform's actual real ab-initio pipeline -- used to return
        ground-state energy only; a real researcher had no way to get
        HOMO-LUMO gap or ionization potential from it at all (only from the
        heuristic-only POST /pharma/vqe, which honestly labels itself "not
        a first-principles computation"). Free byproduct of the same SCF
        call already made for the Hamiltonian -- live-verified end-to-end
        through the real HTTP job endpoint, 21.09.2026: water gives
        homo_lumo_gap_ev=26.8269, koopmans_ip_ev=10.6372, matching
        compute_ab_initio_homo_lumo_gap() exactly (same underlying SCF)."""
        from engines.universal_vqe_engine import run_universal_vqe

        result = run_universal_vqe("O", basis_set="sto-3g", qubit_ceiling=12, max_iterations=50)
        assert result.homo_energy_hartree is not None
        assert result.homo_energy_hartree < result.lumo_energy_hartree
        assert result.homo_lumo_gap_ev == pytest.approx(
            (result.lumo_energy_hartree - result.homo_energy_hartree) * 27.211386245988, abs=1e-3)
        assert result.koopmans_ip_ev == pytest.approx(
            -result.homo_energy_hartree * 27.211386245988, abs=1e-3)


class TestComputeAbInitioHomoLumoGap:
    """K-364 (21.09.2026, audit/findings/K.md): real RHF/PySCF orbital-energy
    HOMO-LUMO gap, replacing engines/vita_engine.py's `0.10 + dominant*0.35`
    heuristic for the opt-in validation path
    (ValidationRequest.use_ab_initio_homo_lumo). Live-verified end-to-end via
    docker exec against the real 40-molecule reference set: Pearson r
    improved from -0.358 (heuristic) to +0.756 (this function) -- see the
    K-364 journal entry for the full number and the live API transcript."""

    @_needs_pyscf
    def test_water_gap_is_positive_and_real(self):
        from engines.universal_vqe_engine import compute_ab_initio_homo_lumo_gap

        result = compute_ab_initio_homo_lumo_gap("O")
        # Live-measured value (docker exec, 21.09.2026): 26.8269 eV -- RHF/
        # STO-3G is known to overestimate gaps severalfold vs. the real 6.9
        # eV reference (G2 benchmark); this asserts "positive and roughly
        # this order of magnitude", not an exact-match regression pin.
        assert result["homo_lumo_gap_ev"] > 0
        assert 15.0 < result["homo_lumo_gap_ev"] < 40.0
        assert result["n_electrons"] == 10
        assert "RHF/sto-3g" in result["method"]
        assert "PySCF" in result["method"]

    @_needs_pyscf
    def test_water_koopmans_ip_matches_negative_homo(self):
        """K-371 (21.09.2026, audit/findings/K.md): Koopmans' theorem IP
        (= -E(HOMO)) is a free byproduct of the same SCF call, blind-
        validated (docker exec, all 39 closed-shell reference molecules
        with a real ab-initio path) at Pearson r=0.911 vs. the atomic-
        weighted-average heuristic's r=0.634 on the identical set -- real
        signal, not noise. Water's real reference IP is 12.62 eV; RHF/
        STO-3G Koopmans systematically overestimates (omits correlation/
        relaxation), live-measured at 10.64 eV for water specifically
        (an UNDER-estimate here -- direction isn't uniform per molecule,
        only the aggregate MAE/r improvement is the real claim)."""
        from engines.universal_vqe_engine import compute_ab_initio_homo_lumo_gap

        result = compute_ab_initio_homo_lumo_gap("O")
        assert result["koopmans_ip_ev"] == pytest.approx(
            -result["homo_energy_hartree"] * 27.211386245988, abs=1e-3)
        assert result["koopmans_ip_ev"] > 0
        assert 5.0 < result["koopmans_ip_ev"] < 20.0

    @_needs_pyscf
    def test_homo_below_lumo(self):
        from engines.universal_vqe_engine import compute_ab_initio_homo_lumo_gap

        result = compute_ab_initio_homo_lumo_gap("O")
        assert result["homo_energy_hartree"] < result["lumo_energy_hartree"]
        gap = result["lumo_energy_hartree"] - result["homo_energy_hartree"]
        assert gap == pytest.approx(result["homo_lumo_gap_hartree"], abs=1e-6)

    @_needs_pyscf
    def test_open_shell_rejected(self):
        from engines.universal_vqe_engine import (
            compute_ab_initio_homo_lumo_gap, estimate_charge_and_multiplicity, UniversalVQEError,
        )

        # Methyl radical -- RDKit/estimate_charge_and_multiplicity correctly
        # reports this as a doublet (multiplicity=2), live-confirmed via
        # docker exec. This function is RHF-only (closed-shell) and must
        # raise rather than return a meaningless gap for an open-shell system.
        assert estimate_charge_and_multiplicity("[CH3]") == (0, 2)
        with pytest.raises(UniversalVQEError):
            compute_ab_initio_homo_lumo_gap("[CH3]")

    @_needs_pyscf
    def test_invalid_basis_set_rejected(self):
        from engines.universal_vqe_engine import compute_ab_initio_homo_lumo_gap, UniversalVQEError

        with pytest.raises(UniversalVQEError):
            compute_ab_initio_homo_lumo_gap("O", basis_set="not-a-real-basis")

    @_needs_pyscf
    def test_o2_correctly_rejected_not_silently_wrong(self):
        """K-366: before the multiplicity fix, this silently ran RHF on
        the WRONG (singlet) electronic state for O2 and returned a
        plausible-looking but physically wrong energy (0.096 Hartree off
        the real ground state -- the single biggest error in the K-364/
        K-365 blind validation). Now correctly refuses rather than
        guessing."""
        from engines.universal_vqe_engine import compute_ab_initio_homo_lumo_gap, UniversalVQEError

        with pytest.raises(UniversalVQEError, match="closed-shell singlets"):
            compute_ab_initio_homo_lumo_gap("O=O")
