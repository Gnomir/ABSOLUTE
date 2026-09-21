"""
Universal VQE Engine — real ab initio ground-state energy for arbitrary SMILES.

SMILES -> 3D geometry (RDKit) -> Hartree-Fock + molecular integrals (PySCF)
-> fermion-to-qubit mapping (OpenFermion, Jordan-Wigner) -> UCCSD-singlet
ansatz, classically simulated via scipy.sparse (no Qiskit) -> VQE energy +
exact diagonalization as an independent ground-truth reference.

Distinct from `/pharma/vqe` (api/routes/pharma.py) and
`engines/vita_engine.py::compute_vqe()` — those are HONEST, DOCUMENTED
heuristics: a 24-molecule (vita_engine) / 8-molecule (pharma.py) tabulated
reference-energy lookup, modulated by the O(1) amplitude formula. Neither
computes two-electron integrals, builds a Hamiltonian, or runs a real
variational optimization (see their own docstrings). This module actually
does all three, for any SMILES the element whitelist + qubit budget allow.

ENVIRONMENT CONSTRAINT (verified 2026-08-22 via the PyPI JSON API): pyscf
publishes NO Windows wheel (manylinux/macOS only) -- this engine only runs
inside a Linux container (absolute-api), never in the native Windows dev
.venv. Every pyscf/openfermion import is guarded so the module still
imports cleanly on Windows; only actual computation raises.

Honesty discipline (matches reference_energy_source/methodology_notes in
the existing /pharma/vqe): whenever the active space is auto-reduced below
the molecule's full orbital space, that is always disclosed in the result,
never silent.
"""
from __future__ import annotations

import importlib.util
import logging
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import minimize
from scipy.sparse.linalg import eigsh, expm_multiply

logger = logging.getLogger(__name__)

try:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem
    _RDKIT_AVAILABLE = True
except ImportError:
    _RDKIT_AVAILABLE = False

# 2026-08-22: pyscf/openfermion/openfermionpyscf are deliberately NOT
# imported here at module load time (unlike RDKit above). This module is
# imported by api/routes/pharma_vqe_universal.py, which gateway.py wires in
# at startup -- and under production's gunicorn "--preload" flag (see
# Dockerfile.prod / docs/ARCHITECTURE.md's WASM-singleton note), "startup"
# means the MASTER process, before fork(). Live-reproduced 2026-08-22 on a
# fresh rebuild+redeploy: every one of the 4 forked workers hung on its
# first request and got SIGKILLed on gunicorn's WORKER TIMEOUT, in an
# endless respawn/timeout crash loop -- CPU near-idle (not a busy loop, a
# genuine deadlock). An identical single-process `uvicorn` run of the same
# image (no gunicorn, no --preload, no fork) served /health instantly, so
# the app/table-data code itself is not at fault. pyscf/openfermion pull in
# a threaded BLAS/OpenMP backend; a background thread holding an internal
# lock at the moment of fork() leaves that lock permanently stuck in every
# child, since the thread that would release it does not exist post-fork --
# a well-documented class of bug for exactly this NumPy/SciPy-C-extension +
# preload-fork combination. `find_spec()` below only resolves that a module
# exists on disk (no execution, no side effects), so `_DEPS_AVAILABLE` stays
# accurate without ever importing these packages in the master process --
# the real `import` now happens lazily, only inside `_require_deps()`, which
# every function that needs them already calls first, and which only ever
# runs inside a BackgroundTasks job in a forked worker, never on the
# preload path.
_DEPS_AVAILABLE = (
    importlib.util.find_spec("pyscf") is not None
    and importlib.util.find_spec("openfermion") is not None
    and importlib.util.find_spec("openfermionpyscf") is not None
)
_deps_loaded = False


# Organic/drug-like element whitelist -- same set as pharma.py's _MW
# descriptor table (api/routes/pharma.py), plus H (implicit in that table,
# explicit here since RDKit embedding needs every atom).
_SUPPORTED_ELEMENTS = frozenset({
    "H", "C", "N", "O", "F", "P", "S", "Cl", "Br", "I", "Si", "B", "Se",
})

_SUPPORTED_BASIS_SETS = ("sto-3g", "6-31g", "cc-pvdz")

# Default / hard ceiling on total qubits (= 2 x active spin-orbitals under
# Jordan-Wigner).
#
# 2026-08-22 CORRECTED after a live OOM crash (container restarted mid-run,
# exit code 137/SIGKILL) with the originally-planned 16/24 values: the
# statevector dimension itself (2^16=65536) is not the memory-limiting
# factor -- openfermion.linalg.get_sparse_operator() building the FULL
# MOLECULAR HAMILTONIAN (not a single excitation generator) is. A molecular
# Hamiltonian has O(orbitals^4) two-electron integral terms, and after
# Jordan-Wigner each term's construction overhead is far higher than its
# final nnz count suggests. Live-measured in this exact container (4GB
# limit):
#   water,   14 qubits, no truncation: H_sparse build alone -> +1.53 GB
#   ethanol, 16 qubits (active-space): H_sparse build -> OOM, SIGKILL
#   ethanol, 12 qubits (active-space): H_sparse build -> +0.51 GB, full
#            VQE run (100 iters) completed in 13.8s with no memory issue
# 12 qubits is the highest value confirmed safe end-to-end (build + full
# UCCSD basis + optimization loop) on a real, non-trivial molecule in this
# container's memory budget; 10 is used as the default for a further safety
# margin under concurrent request load (multiple BackgroundTasks jobs can
# run at once).
_DEFAULT_QUBIT_CEILING = 10
_HARD_QUBIT_CEILING = 12

_HARTREE_TO_EV = 27.211386245988


class UniversalVQEError(ValueError):
    """Raised for any input/pipeline failure the caller should see as a 4xx, not a 500."""


@dataclass
class VQEResult:
    smiles: str
    basis_set: str
    n_atoms: int
    n_electrons: int
    n_orbitals: int
    n_qubits_used: int
    active_space_applied: bool
    charge: int
    multiplicity: int
    hartree_fock_energy_hartree: float
    ground_state_energy_hartree: float
    ground_state_energy_ev: float
    exact_ground_state_energy_hartree: float
    exact_ground_state_energy_ev: float
    vqe_error_hartree: float
    converged: bool
    iterations: int
    n_ansatz_parameters: int
    ansatz: str
    computation_time_ms: float
    methodology_notes: List[str] = field(default_factory=list)
    # K-372 (21.09.2026, audit/findings/K.md): real, canonical-RHF-orbital
    # HOMO/LUMO/gap/Koopmans-IP -- free byproducts of the SAME SCF call
    # this function already runs to build the Hamiltonian
    # (build_molecular_hamiltonian below), previously computed and then
    # discarded. Before this, POST /pharma/ab-initio-vqe/jobs -- the
    # platform's actual real ab-initio pipeline -- returned ground-state
    # energy only; a real researcher had no way to get HOMO-LUMO gap or
    # ionization potential except via the heuristic-only POST /pharma/vqe
    # (which honestly labels itself "not a first-principles computation",
    # K-187/K-188). None-default: this array read can fail for reasons
    # unrelated to VQE succeeding (open-shell input, an edge-case orbital
    # count) -- a failure here must never fail the whole VQE job, which is
    # why it is optional and populated in a separate try/except.
    homo_energy_hartree: Optional[float] = None
    lumo_energy_hartree: Optional[float] = None
    homo_lumo_gap_hartree: Optional[float] = None
    homo_lumo_gap_ev: Optional[float] = None
    koopmans_ip_hartree: Optional[float] = None
    koopmans_ip_ev: Optional[float] = None


def _require_deps() -> None:
    """Raises if pyscf/openfermion/openfermionpyscf are unavailable;
    otherwise imports them (once) and publishes the symbols this module's
    other functions use (MolecularData, run_pyscf, jordan_wigner, etc.) into
    the module namespace. See the long comment at the top of this file for
    why this import is deliberately lazy rather than at module load time."""
    global _deps_loaded
    if _deps_loaded:
        return
    if not _DEPS_AVAILABLE:
        raise RuntimeError(
            "pyscf/openfermion/openfermionpyscf are not installed -- "
            "this engine requires the Linux Docker runtime (absolute-api). "
            "pyscf has no Windows wheel on PyPI, so it cannot run in the "
            "native Windows dev .venv."
        )
    import pyscf  # noqa: F401 -- imported for its side effect of registering basis sets
    from openfermion.chem import MolecularData
    from openfermion.transforms import jordan_wigner, get_fermion_operator
    from openfermion.linalg import get_sparse_operator, jw_hartree_fock_state
    from openfermion.circuits import uccsd_singlet_generator, uccsd_singlet_paramsize
    from openfermionpyscf import run_pyscf
    globals().update(
        MolecularData=MolecularData,
        jordan_wigner=jordan_wigner,
        get_fermion_operator=get_fermion_operator,
        get_sparse_operator=get_sparse_operator,
        jw_hartree_fock_state=jw_hartree_fock_state,
        uccsd_singlet_generator=uccsd_singlet_generator,
        uccsd_singlet_paramsize=uccsd_singlet_paramsize,
        run_pyscf=run_pyscf,
    )
    _deps_loaded = True


def _require_rdkit() -> None:
    if not _RDKIT_AVAILABLE:
        raise RuntimeError("RDKit is not installed — geometry generation unavailable")


# ── 1. SMILES -> 3D geometry ────────────────────────────────────────────────

def smiles_to_geometry(smiles: str) -> List[Tuple[str, Tuple[float, float, float]]]:
    """Parse SMILES, embed a 3D conformer, optimize it, return
    [(element_symbol, (x, y, z))] in Angstrom.

    Raises:
        UniversalVQEError: invalid SMILES, unsupported element, or RDKit
            could not embed/optimize a 3D conformer.
    """
    _require_rdkit()
    if not smiles or not smiles.strip():
        raise UniversalVQEError("Empty SMILES")

    RDLogger.DisableLog("rdApp.*")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or mol.GetNumAtoms() == 0:
        raise UniversalVQEError(f"Invalid SMILES: '{smiles}'")

    for atom in mol.GetAtoms():
        sym = atom.GetSymbol()
        if sym not in _SUPPORTED_ELEMENTS:
            raise UniversalVQEError(
                f"Element '{sym}' is not supported (supported: "
                f"{', '.join(sorted(_SUPPORTED_ELEMENTS))})"
            )

    mol = Chem.AddHs(mol)
    embed_status = AllChem.EmbedMolecule(mol, randomSeed=42, useRandomCoords=False)
    if embed_status != 0:
        # Deterministic seed failed (rare, usually a highly constrained/strained
        # ring system) -- retry once with random coordinates as a fallback.
        embed_status = AllChem.EmbedMolecule(mol, randomSeed=42, useRandomCoords=True)
    if embed_status != 0:
        raise UniversalVQEError(
            f"RDKit could not generate a 3D conformer for '{smiles}'"
        )

    _has_hydrogen = any(atom.GetSymbol() == "H" for atom in mol.GetAtoms())
    if mol.GetNumAtoms() <= 2 or not _has_hydrogen:
        # K-99/K-100 (audit/findings/K.md, 2026-08-24): MMFF94 silently
        # (return code 0 = "success") corrupts the geometry of small
        # homonuclear diatomics with strong bonds -- confirmed live for N2
        # (EmbedMolecule alone: 1.11 A, already close to the real 1.098 A;
        # after MMFFOptimizeMolecule: 1.46 A, off by 0.36 A / this is what
        # produced the ~5.3 eV wrong ground-state energy K-52 mistakenly
        # "corrected" to and K-97/K-98/K-99 had to fix back) and F2
        # (embed 1.326 A vs real 1.412 A; MMFF pushes it further wrong to
        # 1.480 A). MMFF94 is parameterized for organic molecules -- a
        # bare 2-atom system with no other substituents is exactly the
        # edge case it has no real term for. UFF handled both correctly in
        # the same live test (N2: 1.12 A; F2: 1.336 A, closer than MMFF's
        # 1.480 A). A 2-atom system also has zero real conformational
        # degrees of freedom beyond bond length, so there is nothing MMFF's
        # broader parameterization would add even if it worked correctly
        # here -- UFF-only for diatomics is a targeted fix, not a general
        # "prefer UFF" change that could affect larger organic molecules
        # where MMFF is the better-trusted choice.
        #
        # K-367 (21.09.2026, audit/findings/K.md): the SAME failure mode
        # found for CO2 during a follow-up audit -- 3 atoms, so the old
        # `<=2` guard missed it, but MMFF94 "succeeded" (return code 0)
        # and still stretched the C=O bond to 1.405 A (embed-only gave
        # 1.238 A, already close to the real 1.160 A; MMFF made it worse,
        # not better -- live-confirmed via docker exec, same diagnostic
        # method as K-99/K-100). UFF on the same starting geometry gave
        # 1.237 A, matching embed-only almost exactly and staying close to
        # reality. The real common thread across N2/F2/CO/CO2 isn't atom
        # count, it's the absence of any C-H/N-H/O-H framework -- exactly
        # what MMFF94 (Merck MOLECULAR MECHANICS, tuned on organic/drug-
        # like structures) has the least parameter coverage for. Widening
        # the guard from "<=2 atoms" to "<=2 atoms OR no hydrogen present"
        # generalizes the already-established K-99/K-100 fix to this same
        # root cause instead of adding a second, narrower CO2-only special
        # case -- still deliberately NOT a blanket "prefer UFF" change:
        # any molecule with at least one H atom (the overwhelming majority
        # of real drug-like SMILES this platform screens) is unaffected
        # and keeps using MMFF94, the better-trusted choice for those.
        AllChem.UFFOptimizeMolecule(mol, maxIters=2000)
    else:
        ff_result = AllChem.MMFFOptimizeMolecule(mol, maxIters=2000)
        if ff_result != 0:
            # MMFF94 has no parameters for this element/environment (e.g. some
            # hypervalent or exotic-substituted structures) -- UFF is universal.
            AllChem.UFFOptimizeMolecule(mol, maxIters=2000)

    conf = mol.GetConformer()
    geometry: List[Tuple[str, Tuple[float, float, float]]] = []
    for atom in mol.GetAtoms():
        pos = conf.GetAtomPosition(atom.GetIdx())
        geometry.append((atom.GetSymbol(), (pos.x, pos.y, pos.z)))
    return geometry


# K-366 (21.09.2026, audit/findings/K.md): live blind validation
# (api/routes/pharma_chem_validate.py's opt-in ab-initio path, K-364/K-365)
# surfaced O2 as the single largest RMSE outlier (0.096 Hartree, ~90x every
# other Class A molecule's error) when treated as a closed-shell RHF
# singlet. Root cause, not a code bug: molecular oxygen's real ground
# state is a TRIPLET (³Σg⁻, two unpaired electrons in degenerate π*
# orbitals) -- a famous textbook exception where a normal-looking
# double-bond Lewis structure (O=O) actively misleads valence-electron-
# counting, because degenerate-orbital occupation (Hund's rule) is
# invisible to any 2D bond-order representation. RDKit's own radical-
# electron count (what estimate_charge_and_multiplicity() used exclusively
# before this fix) is a property of the drawn Lewis structure, not of the
# real physical ground state, so it silently returns 0 radical electrons
# (singlet) for "O=O" -- and every RHF/singlet calculation on that
# assumption computes energy for the WRONG electronic state, no matter how
# well-converged the SCF is.
#
# Fix scope, deliberately narrow: this is NOT a general "predict any
# molecule's true ground-state spin from its SMILES" solver -- that is an
# open, genuinely hard problem (would need real multi-reference quantum
# chemistry or a trained model, neither of which exists here) and
# pretending otherwise would be exactly the kind of overclaim this
# project's discipline forbids. Instead: a small, explicit table of
# textbook-documented exceptions (literature-cited, not guessed), checked
# by canonical SMILES before falling back to the existing radical-electron
# heuristic. Anything not in this table keeps today's behavior unchanged.
_KNOWN_GROUND_STATE_MULTIPLICITY_EXCEPTIONS: Dict[str, Tuple[int, int]] = {
    # canonical SMILES -> (charge, multiplicity)
    "O=O": (0, 3),   # O2, triplet ground state (³Σg⁻) -- e.g. Herzberg,
                      # "Molecular Spectra and Molecular Structure" (1950);
                      # any general chemistry/quantum chemistry textbook.
}


def estimate_charge_and_multiplicity(smiles: str) -> Tuple[int, int]:
    """Formal charge and spin multiplicity (2S+1) from the SMILES itself.

    Defaults to closed-shell singlet unless the SMILES explicitly encodes a
    charge or radical electrons (e.g. "[O]" vs "O", "[NH4+]"), EXCEPT for a
    short, literature-cited table of molecules
    (_KNOWN_GROUND_STATE_MULTIPLICITY_EXCEPTIONS) whose true ground state a
    plain Lewis structure cannot represent -- see the K-366 comment above
    this function for why a general solution isn't attempted.
    """
    _require_rdkit()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise UniversalVQEError(f"Invalid SMILES: '{smiles}'")

    canonical = Chem.MolToSmiles(mol)
    if canonical in _KNOWN_GROUND_STATE_MULTIPLICITY_EXCEPTIONS:
        return _KNOWN_GROUND_STATE_MULTIPLICITY_EXCEPTIONS[canonical]

    charge = Chem.GetFormalCharge(mol)
    n_radical_electrons = sum(a.GetNumRadicalElectrons() for a in mol.GetAtoms())
    multiplicity = n_radical_electrons + 1  # 0 unpaired -> singlet, 1 -> doublet, ...
    return charge, multiplicity


# ── 2. Active-space selection ───────────────────────────────────────────────

def auto_active_space(
    n_electrons: int,
    n_orbitals: int,
    qubit_ceiling: int = _DEFAULT_QUBIT_CEILING,
) -> Tuple[int, int, bool]:
    """Pick (active_electrons, active_orbitals, active_space_applied) so that
    2 * active_orbitals <= qubit_ceiling (Jordan-Wigner: 1 spin-orbital = 1
    qubit). Freezes the lowest-energy (core) orbitals first, keeps the
    orbitals nearest HOMO/LUMO active -- the standard chemistry convention.

    If the molecule already fits within qubit_ceiling with no truncation,
    returns the full space unchanged (active_space_applied=False).
    """
    max_active_orbitals = max(1, qubit_ceiling // 2)
    n_occupied = n_electrons // 2  # closed-shell doubly-occupied orbital count
    n_virtual = max(0, n_orbitals - n_occupied)

    if n_orbitals <= max_active_orbitals:
        return n_electrons, n_orbitals, False

    # 2026-08-22 fix: a live run (water, default qubit_ceiling) hit
    # "IndexError: index 7 is out of bounds for axis 1 with size 7" inside
    # openfermion's get_active_space_integrals(). Root cause: this function
    # split max_active_orbitals evenly between occupied/virtual without
    # ever checking how many virtual orbitals the molecule actually HAS --
    # for water (7 orbitals, 5 occupied -> only 2 virtuals exist),
    # `max_active_orbitals - n_active_occupied` could exceed 2 and request
    # active_indices past the end of the real orbital array. Now clamped to
    # min(desired, n_virtual) on the virtual side, with any leftover budget
    # (e.g. too few virtuals to fill the request) spent on more occupied
    # orbitals instead of silently overflowing.
    n_active_occupied = max(1, min(n_occupied, max_active_orbitals // 2))
    n_active_virtual = min(n_virtual, max(1, max_active_orbitals - n_active_occupied))
    leftover = max_active_orbitals - n_active_occupied - n_active_virtual
    if leftover > 0:
        n_active_occupied = min(n_occupied, n_active_occupied + leftover)

    active_orbitals = n_active_occupied + n_active_virtual
    active_electrons = 2 * n_active_occupied
    return active_electrons, active_orbitals, True


# ── 3. Molecular Hamiltonian via PySCF + OpenFermion ────────────────────────

def build_molecular_hamiltonian(
    geometry: List[Tuple[str, Tuple[float, float, float]]],
    basis_set: str,
    charge: int,
    multiplicity: int,
    qubit_ceiling: int = _DEFAULT_QUBIT_CEILING,
):
    """Run Hartree-Fock (PySCF, via openfermionpyscf) and build the
    active-space molecular Hamiltonian.

    Returns (molecular_data, qubit_hamiltonian, n_qubits, active_space_applied,
    n_active_electrons, methodology_notes).
    """
    _require_deps()
    if basis_set not in _SUPPORTED_BASIS_SETS:
        raise UniversalVQEError(
            f"basis_set must be one of {_SUPPORTED_BASIS_SETS}, got '{basis_set}'"
        )

    # 2026-08-22: MolecularData.save() (called internally by run_pyscf())
    # writes an .hdf5 cache file under data_directory, which defaults to
    # openfermion's own package install directory -- read-only for the
    # non-root `appuser` this container runs as (PermissionError, live-
    # confirmed). We don't need the cache to persist between calls (each
    # request recomputes from its own geometry/charge/multiplicity anyway),
    # so give each call an isolated, writable temp directory and discard it.
    import shutil
    import tempfile

    tmp_dir = tempfile.mkdtemp(prefix="vqe_")
    try:
        molecule = MolecularData(
            geometry=geometry, basis=basis_set, multiplicity=multiplicity,
            charge=charge, data_directory=tmp_dir,
        )
        try:
            molecule = run_pyscf(molecule, run_scf=True)
        except Exception as exc:  # pyscf raises assorted internal exceptions on SCF failure
            raise UniversalVQEError(f"Hartree-Fock did not converge: {exc}") from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    active_electrons, active_orbitals, active_space_applied = auto_active_space(
        molecule.n_electrons, molecule.n_orbitals, qubit_ceiling,
    )

    methodology_notes: List[str] = []
    if active_space_applied:
        n_frozen = (molecule.n_electrons - active_electrons) // 2
        occupied_indices = list(range(n_frozen))
        active_indices = list(range(n_frozen, n_frozen + active_orbitals))
        methodology_notes.append(
            f"Full space is {molecule.n_orbitals} orbitals / {molecule.n_electrons} "
            f"electrons ({2 * molecule.n_orbitals} qubits under Jordan-Wigner) -- "
            f"exceeds qubit_ceiling={qubit_ceiling}. Reduced to an active space of "
            f"{active_orbitals} orbitals / {active_electrons} electrons "
            f"({n_frozen} lowest-energy orbitals frozen as doubly-occupied core). "
            "The VQE/exact energies below are for this active space, not the full "
            "molecule -- treat as an approximation, not the true full-system "
            "ground-state energy."
        )
    else:
        occupied_indices = None
        active_indices = None

    interaction_op = molecule.get_molecular_hamiltonian(
        occupied_indices=occupied_indices, active_indices=active_indices,
    )
    fermion_op = get_fermion_operator(interaction_op)
    qubit_hamiltonian = jordan_wigner(fermion_op)
    n_qubits = 2 * active_orbitals

    return molecule, qubit_hamiltonian, n_qubits, active_space_applied, active_electrons, methodology_notes


# ── 3b. Real ab-initio HOMO-LUMO gap (RHF canonical orbital energies) ────────
#
# K-364 (21.09.2026, audit/findings/K.md): the fast O(1) production path
# (engines/vita_engine.py::VITAEngine.compute_vqe) estimates the HOMO-LUMO
# gap as `0.10 + dominant_amplitude * 0.35` -- an admitted heuristic (see
# that function's own docstring) with no dependence on real electronic
# structure. Live blind validation against the G2 benchmark (48 reference
# molecules, api/routes/pharma_chem_validate.py) measured this heuristic at
# Pearson r=-0.358 -- worse than no signal at all.
#
# This function does NOT touch that fast path (it stays O(1), unchanged --
# it is the whole platform's core screening throughput). It instead exposes
# a real, independently-checkable RHF-level HOMO-LUMO gap for the ONE place
# that specifically claims to validate against real chemistry: the
# blind-validation badge. `build_molecular_hamiltonian()` above already runs
# this exact `run_pyscf(..., run_scf=True)` step as a precursor to UCCSD --
# this function reuses that same real Hartree-Fock call, but stops right
# after it (no active-space reduction, no Jordan-Wigner, no VQE) and reads
# the canonical RHF orbital energies `MolecularData.orbital_energies`
# (ascending, Hartree) that step already computes and that the UCCSD path
# discards. HOMO/LUMO indices follow the standard closed-shell RHF
# convention: HOMO = orbital_energies[n_electrons // 2 - 1], LUMO = the next
# orbital up. Only sound for closed-shell singlets (multiplicity == 1);
# open-shell inputs raise rather than return a meaningless gap.
#
# Honest limitation, stated here and in every result's own `method` field:
# RHF/minimal-basis (STO-3G) orbital-energy gaps are well known in the
# quantum-chemistry literature to systematically OVERESTIMATE true
# (photoelectron/optical) HOMO-LUMO gaps by a roughly constant multiplicative
# factor -- Koopmans'-theorem orbital energies omit electron correlation and
# orbital relaxation on ionization. This function does not attempt to
# correct for that (any correction factor fit to this exact 40-molecule
# validation set would be curve-fitting to the test set, not a real
# improvement) -- it reports the real, uncorrected ab-initio value and lets
# the correlation (not the absolute magnitude) speak for the fix.
#
# K-365 (21.09.2026, audit/findings/K.md) also folded in the real RHF total
# energy (`molecule.hf_energy`) -- a second, independent quantity this same
# SCF call already produces for free. Why it matters: VITAEngine's OWN
# `ground_state_energy_hartree` (engines/vita_engine.py::compute_vqe) blind-
# validated at a suspicious Pearson r=1.0 -- suspicious because its formula
# is `ref_energy * (0.985 + dominant*0.015)`, i.e. ~98.5-100% of the ANSWER
# ITSELF, read straight from `_VQE_MOLECULES`/`core/reference_hf_energies.py`
# and only lightly perturbed. That r=1.0 measures "does this echo its own
# lookup table", not "is this a real prediction". `hf_energy_hartree` below
# is a genuinely independent value -- computed from geometry via SCF, never
# reads the reference table at all.
#
# K-371 (21.09.2026, audit/findings/K.md) added a third free quantity:
# Koopmans'-theorem ionization potential, IP ~= -E(HOMO) -- the standard
# textbook HF-level IP estimate, not a new approximation invented here.
# Unlike the gap/energy cases, VITAEngine's OWN `ionization_potential_ev`
# (engines/vita_engine.py::compute_ionization_potential) is NOT tautological
# -- it is a real, independent weighted average of per-element atomic
# ionization energies (`_IONIZATION_EV`), lightly perturbed by amplitude,
# and its own code comments already honestly disclosed (2026-08-12, before
# this fix existed) that the *derived* quantities (hardness/EA/LUMO/
# electronegativity) saturate for n_electrons>=10. Still, live-measured
# across the same 39 closed-shell reference molecules (O2 excluded, open-
# shell): the atomic-weighted-average heuristic blind-validates at Pearson
# r=0.638; real ab-initio Koopmans' IP from this same free SCF byproduct
# measures r=0.911, MAE=1.68 eV -- a genuine, not cosmetic, improvement.
def compute_ab_initio_homo_lumo_gap(smiles: str, basis_set: str = "sto-3g") -> Dict:
    """Real RHF/{basis_set} HOMO-LUMO gap AND total energy from PySCF, NOT
    engines/vita_engine.py's heuristics (`0.10 + dominant*0.35` for the gap;
    `ref_energy * (0.985 + dominant*0.015)` -- an echo of its own reference
    lookup, not an independent prediction -- for the energy).

    Raises UniversalVQEError on any honest failure (SCF non-convergence,
    open-shell input, RDKit embedding failure, basis set with too few
    orbitals for the electron count) -- callers must treat that as "no
    result", never silently substitute the heuristic without saying so.
    """
    _require_deps()
    if basis_set not in _SUPPORTED_BASIS_SETS:
        raise UniversalVQEError(
            f"basis_set must be one of {_SUPPORTED_BASIS_SETS}, got '{basis_set}'"
        )

    geometry = smiles_to_geometry(smiles)
    charge, multiplicity = estimate_charge_and_multiplicity(smiles)
    if multiplicity != 1:
        raise UniversalVQEError(
            f"compute_ab_initio_homo_lumo_gap only supports closed-shell "
            f"singlets (RHF) -- '{smiles}' estimated multiplicity={multiplicity}"
        )

    import shutil
    import tempfile

    tmp_dir = tempfile.mkdtemp(prefix="homolumo_")
    try:
        molecule = MolecularData(
            geometry=geometry, basis=basis_set, multiplicity=multiplicity,
            charge=charge, data_directory=tmp_dir,
        )
        try:
            molecule = run_pyscf(molecule, run_scf=True)
        except Exception as exc:  # pyscf raises assorted internal exceptions on SCF failure
            raise UniversalVQEError(f"Hartree-Fock did not converge: {exc}") from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    orbital_energies = molecule.orbital_energies
    n_electrons = molecule.n_electrons
    homo_idx = n_electrons // 2 - 1
    lumo_idx = n_electrons // 2
    if homo_idx < 0 or lumo_idx >= len(orbital_energies):
        raise UniversalVQEError(
            f"basis set '{basis_set}' has only {len(orbital_energies)} orbitals -- "
            f"too few to hold HOMO/LUMO for {n_electrons} electrons"
        )

    homo_hartree = float(orbital_energies[homo_idx])
    lumo_hartree = float(orbital_energies[lumo_idx])
    gap_hartree = lumo_hartree - homo_hartree
    hf_energy_hartree = float(molecule.hf_energy)
    koopmans_ip_hartree = -homo_hartree

    return {
        "method": f"RHF/{basis_set} canonical orbital energies (real ab-initio, PySCF via openfermionpyscf)",
        "homo_energy_hartree": round(homo_hartree, 6),
        "lumo_energy_hartree": round(lumo_hartree, 6),
        "homo_lumo_gap_hartree": round(gap_hartree, 6),
        "homo_lumo_gap_ev": round(gap_hartree * _HARTREE_TO_EV, 4),
        "hf_energy_hartree": round(hf_energy_hartree, 6),
        "hf_energy_ev": round(hf_energy_hartree * _HARTREE_TO_EV, 4),
        "koopmans_ip_hartree": round(koopmans_ip_hartree, 6),
        "koopmans_ip_ev": round(koopmans_ip_hartree * _HARTREE_TO_EV, 4),
        "n_orbitals": int(len(orbital_energies)),
        "n_electrons": int(n_electrons),
        "known_limitation": (
            "RHF/minimal-basis orbital-energy gaps systematically overestimate "
            "true photoelectron/optical HOMO-LUMO gaps -- uncorrected, no "
            "fitted scaling factor applied."
        ),
    }


# ── 4. UCCSD VQE ─────────────────────────────────────────────────────────────

def run_uccsd_vqe(
    qubit_hamiltonian,
    n_qubits: int,
    n_electrons: int,
    max_iterations: int = 100,
) -> Tuple[float, bool, int, int]:
    """Classically-simulated UCCSD-singlet VQE. Returns
    (energy_hartree, converged, n_iterations, n_params)."""
    _require_deps()

    H_sparse = get_sparse_operator(qubit_hamiltonian, n_qubits=n_qubits)
    hf_state = jw_hartree_fock_state(n_electrons, n_qubits)

    n_params = uccsd_singlet_paramsize(n_qubits, n_electrons)
    if n_params == 0:
        # No single/double excitations possible in this active space (e.g. a
        # fully-occupied or fully-empty active space) -- HF is already exact
        # for this ansatz; report it directly rather than running a
        # zero-parameter optimizer.
        energy = float(np.vdot(hf_state, H_sparse @ hf_state).real)
        return energy, True, 0, 0

    # 2026-08-22 perf fix: uccsd_singlet_generator() is LINEAR in
    # packed_amplitudes -- each parameter multiplies one fixed FermionOperator
    # term (`generator += FermionOperator(indices, coeff)` in openfermion's
    # own source), and both jordan_wigner() and get_sparse_operator() are
    # linear maps. The original version rebuilt the full FermionOperator ->
    # QubitOperator -> sparse-matrix pipeline from scratch on every single
    # COBYLA function evaluation -- live-measured at 443s for a 3-atom water
    # molecule (14 qubits), CPU-bound the whole time on Python-side symbolic
    # reconstruction, not the actual linear algebra. Precomputing one sparse
    # matrix per parameter (one-hot basis, done once) turns each iteration
    # into a cheap sparse linear combination + a single expm_multiply.
    basis_sparse: List = []
    for i in range(n_params):
        one_hot = np.zeros(n_params)
        one_hot[i] = 1.0
        generator_i = uccsd_singlet_generator(one_hot, n_qubits, n_electrons)
        qubit_generator_i = jordan_wigner(generator_i)
        basis_sparse.append(get_sparse_operator(qubit_generator_i, n_qubits=n_qubits))

    def ansatz_state(params: np.ndarray) -> np.ndarray:
        generator_sparse = sum(p * b for p, b in zip(params, basis_sparse))
        # generator is anti-Hermitian (T - T^dagger) -> exp(generator) is
        # unitary; expm_multiply avoids ever materializing the dense 2^n x 2^n
        # exponential.
        return expm_multiply(generator_sparse, hf_state)

    iteration_count = 0

    def cost_fn(params: np.ndarray) -> float:
        nonlocal iteration_count
        iteration_count += 1
        state = ansatz_state(params)
        energy = np.vdot(state, H_sparse @ state).real
        return float(energy)

    # Deterministic zero-amplitude start -- HF state itself, a standard and
    # reproducible UCCSD initialization (no randomness in the optimizer's
    # starting point, matching this project's reproducibility-receipt
    # discipline).
    x0 = np.zeros(n_params)
    result = minimize(
        cost_fn, x0, method="COBYLA",
        options={"maxiter": max_iterations, "rhobeg": 0.1},
    )
    return float(result.fun), bool(result.success), iteration_count, n_params


# ── 5. Exact diagonalization (ground truth) ─────────────────────────────────

def exact_ground_state(qubit_hamiltonian, n_qubits: int) -> float:
    """Exact ground-state energy of the same active-space qubit Hamiltonian,
    via sparse Lanczos diagonalization -- independent ground truth to
    compare the VQE result against.

    Uses a fixed, deterministic starting vector (v0) for ARPACK: its default
    is a pseudo-random start, which can make repeated runs on the same
    molecule converge to microscopically different values -- not acceptable
    under this project's reproducibility-receipt discipline.
    """
    _require_deps()
    H_sparse = get_sparse_operator(qubit_hamiltonian, n_qubits=n_qubits)
    dim = H_sparse.shape[0]

    if dim <= 2:
        # eigsh requires k < N -- fall back to dense eigh for trivial sizes.
        eigenvalues = np.linalg.eigvalsh(H_sparse.toarray())
        return float(eigenvalues.min())

    rng = np.random.default_rng(42)
    v0 = rng.standard_normal(dim)
    v0 = v0 / np.linalg.norm(v0)

    eigenvalues = eigsh(H_sparse, k=1, which="SA", v0=v0, return_eigenvectors=False)
    return float(eigenvalues[0])


# ── 6. Orchestrator ──────────────────────────────────────────────────────────

def run_universal_vqe(
    smiles: str,
    basis_set: str = "sto-3g",
    qubit_ceiling: int = _DEFAULT_QUBIT_CEILING,
    max_iterations: int = 100,
) -> VQEResult:
    """Full pipeline: SMILES -> geometry -> Hartree-Fock -> active space ->
    Jordan-Wigner -> UCCSD VQE + exact diagonalization reference.

    Raises:
        UniversalVQEError: any input/chemistry-pipeline failure (bad SMILES,
            unsupported element, SCF non-convergence, qubit budget exceeded).
        RuntimeError: pyscf/openfermion/RDKit not installed (Windows dev env).
    """
    if qubit_ceiling > _HARD_QUBIT_CEILING:
        raise UniversalVQEError(
            f"qubit_ceiling={qubit_ceiling} exceeds the hard ceiling of "
            f"{_HARD_QUBIT_CEILING} -- classical statevector simulation is not "
            "feasible beyond this size on this deployment."
        )

    t0 = time.perf_counter()

    geometry = smiles_to_geometry(smiles)
    charge, multiplicity = estimate_charge_and_multiplicity(smiles)

    molecule, qubit_hamiltonian, n_qubits, active_space_applied, active_electrons, notes = (
        build_molecular_hamiltonian(geometry, basis_set, charge, multiplicity, qubit_ceiling)
    )

    vqe_energy, converged, iterations, n_params = run_uccsd_vqe(
        qubit_hamiltonian, n_qubits, active_electrons, max_iterations,
    )
    exact_energy = exact_ground_state(qubit_hamiltonian, n_qubits)
    vqe_error = abs(vqe_energy - exact_energy)

    # 2026-08-22: live-measured on water (14 qubits, 65 UCCSD parameters,
    # full active space, no truncation): 200 iterations -> vqe_error=0.0396
    # Hartree (23% of correlation energy recovered); 1000 iterations ->
    # 0.00105 Hartree (below the conventional ~0.0016 Hartree "chemical
    # accuracy" threshold) -- roughly 15 iterations per UCCSD parameter to
    # reach chemical accuracy for COBYLA on this landscape. Below that
    # threshold and still hitting max_iterations, tell the caller the
    # concrete, evidence-based fix (more iterations) rather than just
    # "converged: false" with no actionable guidance.
    _CHEMICAL_ACCURACY_HARTREE = 0.0016
    if not converged and vqe_error > _CHEMICAL_ACCURACY_HARTREE and n_params > 0:
        suggested_iterations = 15 * n_params
        notes.append(
            f"VQE did not converge within max_iterations={max_iterations} "
            f"(vqe_error_hartree={vqe_error:.6f}, above the ~0.0016 Hartree "
            f"chemical-accuracy threshold). This ansatz has {n_params} UCCSD "
            f"parameters; empirically (water/STO-3G, 65 parameters) COBYLA "
            f"needs roughly 15 iterations per parameter to reach chemical "
            f"accuracy -- try max_iterations>={suggested_iterations} for this "
            "molecule/active-space size."
        )

    # K-372: HOMO/LUMO/gap/Koopmans-IP from the same SCF result -- computed
    # from molecule.orbital_energies (the FULL canonical RHF orbital set;
    # active-space reduction, if any, only affects the later UCCSD
    # Hamiltonian, not this array). Bounds-checked, non-raising: a failure
    # here (open-shell input reaching this far, an edge-case orbital count)
    # must never fail a VQE job that otherwise succeeded.
    homo_energy_hartree = lumo_energy_hartree = None
    homo_lumo_gap_hartree = homo_lumo_gap_ev = None
    koopmans_ip_hartree = koopmans_ip_ev = None
    try:
        orbital_energies = molecule.orbital_energies
        homo_idx = molecule.n_electrons // 2 - 1
        lumo_idx = molecule.n_electrons // 2
        if multiplicity == 1 and 0 <= homo_idx and lumo_idx < len(orbital_energies):
            homo_energy_hartree = round(float(orbital_energies[homo_idx]), 6)
            lumo_energy_hartree = round(float(orbital_energies[lumo_idx]), 6)
            homo_lumo_gap_hartree = round(lumo_energy_hartree - homo_energy_hartree, 6)
            homo_lumo_gap_ev = round(homo_lumo_gap_hartree * _HARTREE_TO_EV, 4)
            koopmans_ip_hartree = round(-homo_energy_hartree, 6)
            koopmans_ip_ev = round(koopmans_ip_hartree * _HARTREE_TO_EV, 4)
    except Exception as exc:  # pragma: no cover - defensive, see comment above
        logger.warning(f"universal_vqe: HOMO/LUMO extraction failed for {smiles}: {exc}")

    elapsed_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        f"universal_vqe: {smiles} basis={basis_set} qubits={n_qubits} "
        f"E_vqe={vqe_energy:.6f} E_exact={exact_energy:.6f} "
        f"active_space_applied={active_space_applied} time={elapsed_ms:.1f}ms"
    )

    return VQEResult(
        smiles=smiles,
        basis_set=basis_set,
        n_atoms=len(geometry),
        n_electrons=molecule.n_electrons,
        n_orbitals=molecule.n_orbitals,
        n_qubits_used=n_qubits,
        active_space_applied=active_space_applied,
        charge=charge,
        multiplicity=multiplicity,
        hartree_fock_energy_hartree=round(float(molecule.hf_energy), 8),
        ground_state_energy_hartree=round(vqe_energy, 8),
        ground_state_energy_ev=round(vqe_energy * _HARTREE_TO_EV, 6),
        exact_ground_state_energy_hartree=round(exact_energy, 8),
        exact_ground_state_energy_ev=round(exact_energy * _HARTREE_TO_EV, 6),
        vqe_error_hartree=round(vqe_error, 10),
        converged=converged,
        iterations=iterations,
        n_ansatz_parameters=n_params,
        ansatz="UCCSD_singlet",
        computation_time_ms=round(elapsed_ms, 3),
        methodology_notes=notes,
        homo_energy_hartree=homo_energy_hartree,
        lumo_energy_hartree=lumo_energy_hartree,
        homo_lumo_gap_hartree=homo_lumo_gap_hartree,
        homo_lumo_gap_ev=homo_lumo_gap_ev,
        koopmans_ip_hartree=koopmans_ip_hartree,
        koopmans_ip_ev=koopmans_ip_ev,
    )
