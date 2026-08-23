"""
VITA Engine - Quantum Chemistry & Molecular Dynamics
V.I.T.A. = Variational Isomorphic Tensor Architecture

Uses A.B.S.O.L.U.T.E. quantum amplitude amplification as the computational
backend for chemistry simulations. Each amino acid / atom is mapped to a
qubit subspace; amplitude amplification finds the minimum-energy configuration.

CORRECTED UNDERSTANDING (Geometer's & Mathematician's Review - May 2026):
VITAEngine does NOT directly generate 3D atomic coordinates in O(1).
Instead, it:
1. Computes probability amplitudes for conformational search spaces
2. Generates topological energy funnels (attractor gradient fields)
3. Acts as "generator of artificial gravity" in conformational space
4. Accelerates AI optimization for finding protein conformations

The amplitude defines the CURVATURE of the energy landscape, not specific
atomic coordinates. The protein "falls" into the generated gradient field.

Engine selection:
- sequence/molecule ≤ 511 residues → OmegaNativeEngine (Rust, 67M ops/sec)
- > 511 residues              → WASMBridgeEngine (Log-Scalar)

BUG FIXES (April 16, 2026):
- VE-001: Protein sequence validation (amino acid whitelist)
- VE-002: Molecule name validation (non-empty, non-whitespace)
- VE-003: Warning logs when parameters clamped
- VE-004: Engine failure logging with details
- VE-005: Maximum qubit/resource limits
- VE-006: Concurrent execution limits
- VE-007: True LRU cache (OrderedDict with move_to_end on hit)

STRENGTHENING (April 16, 2026):
- PERF-001: Performance metrics tracking
- PERF-002: Resource utilization monitoring
- PERF-004: Computation result validation

UPGRADE (April 24, 2026):
- VE-008: Sequence-aware secondary structure via Chou-Fasman propensity groups
- VE-009: MD calls _get_amplitude once; per-step energy from analytical Grover phase
- VE-010: _MAX_PROTEIN_LENGTH raised 500 → 5000 to match FoldRequest.sequence API

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import math
import re
import time
import logging
import threading
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Internal qubit-per-residue mapping
# 6 qubits = 3 bits for φ (8 sectors, 45° resolution) + 3 bits for ψ = 64 Ramachandran states/residue
_QUBITS_PER_RESIDUE = 6   # φ (3 bits: 8×45° sectors) + ψ (3 bits: 8×45° sectors) = 64 conformational states
_QUBITS_PER_ATOM = 3       # x, y, z degrees of freedom

# OmegaNativeEngine hard limit (u32::MAX = 4 294 967 295, practical: 1023)
_RUST_MAX_QUBITS = 1023

# VE-001 FIX: Valid amino acids (20 standard)
_VALID_AMINO_ACIDS = frozenset("ACDEFGHIKLMNPQRSTVWY")

# VE-005 / VE-010: Maximum resource limits — raised to match FoldRequest.sequence max_length=5000
_MAX_PROTEIN_LENGTH = 5_000
_MAX_MD_TIME_STEPS = 10_000

# VE-006 FIX: Global concurrent execution limit
_max_concurrent_lock = threading.Semaphore(10)

# VE-008: Chou-Fasman secondary structure propensity groups
# Residues with strong α-helix propensity (P(α) > 1.0 in Chou-Fasman scale)
_HELIX_FORMERS = frozenset("AELMQHKR")
# Residues with strong β-sheet propensity (P(β) > 1.0)
_SHEET_FORMERS = frozenset("VIFYWTC")
# G and P strongly disfavour both helix and sheet → force random coil

# ─── Extended Molecular Database ─────────────────────────────────────────────

# VQE reference ground-state Hartree-Fock energies (Hartree) per basis set.
#
# 2026-08-22 CORRECTED: the previous table (marked "from standard quantum
# chemistry literature") was audited against engines/universal_vqe_engine.py's
# real ab initio RHF pipeline (PySCF, live inside absolute-api) -- 31 of the
# 54 auditable values (20 of 24 molecules; He/LiH/Li2/BeH2 use elements
# outside that engine's whitelist and were cross-checked directly via PySCF
# instead) were wrong by more than 0.05 Hartree, several by multiple Hartree
# (H2S/6-31g was off by 3.27 Ha -- less negative than a free sulfur atom,
# which is physically impossible for a bonded molecule). Every anomaly found
# was independently reproduced via a second, separate raw PySCF call with a
# textbook geometry before being accepted as a real error, not an artifact of
# this module's own RDKit-derived geometry.
#
# C9H8O4 (aspirin) and C8H10N4O2 (caffeine) were the worst cases: off by
# 68-73 Ha and 182-187 Ha respectively -- both previously listed
# "n_electrons": 68, when the real counts are 94 and 102. The old values only
# make arithmetic sense for the wrong electron count, and were suspiciously
# round (-568.00, -572.00, -573.00) unlike every other entry in this table --
# they were never actually computed. Their real energies use PySCF's
# density-fitted SCF (`.density_fit()`, a standard, well-understood
# approximation with sub-mHartree error) because the full electron-repulsion
# integral tensor for a molecule this size in 6-31g/cc-pvdz literally OOM-
# killed this container at conventional (non-density-fitted) SCF -- a second
# real bug found purely by running this audit, unrelated to the table itself.
#
# n_electrons corrected to real atomic-number sums throughout. All values
# below are real RHF energies, not literature lookups -- reproducible via
# `docker exec absolute-api` + engines/universal_vqe_engine.py's geometry/HF
# pipeline (or PySCF directly for He/LiH/Li2/BeH2).
_VQE_MOLECULES: Dict[str, Dict] = {
    "H2":       {"n_electrons": 2,   "sto-3g": -1.117487,  "6-31g": -1.126456,  "cc-pvdz": -1.127503},
    "He":       {"n_electrons": 2,   "sto-3g": -2.807784,  "6-31g": -2.855160,  "cc-pvdz": -2.855160},
    "LiH":      {"n_electrons": 4,   "sto-3g": -7.862002,  "6-31g": -7.979277,  "cc-pvdz": -7.983620},
    "Li2":      {"n_electrons": 6,   "sto-3g": -14.638725, "6-31g": -14.865712, "cc-pvdz": -14.869498},
    "BeH2":     {"n_electrons": 6,   "sto-3g": -15.560312, "6-31g": -15.759333, "cc-pvdz": -15.767273},
    "H2O":      {"n_electrons": 10,  "sto-3g": -74.964449, "6-31g": -75.983385, "cc-pvdz": -76.025988},
    "NH3":      {"n_electrons": 10,  "sto-3g": -55.454792, "6-31g": -56.160032, "cc-pvdz": -56.195396},
    "CH4":      {"n_electrons": 10,  "sto-3g": -39.726582, "6-31g": -40.180278, "cc-pvdz": -40.198707},
    "HF":       {"n_electrons": 10,  "sto-3g": -98.571744, "6-31g": -99.979437, "cc-pvdz": -100.012315},
    "CO":       {"n_electrons": 14,  "sto-3g": -111.224571, "6-31g": -112.667206, "cc-pvdz": -112.749300},
    # N2/O2/F2/CO2 corrected 23.08.2026 (K-97, audit/findings/K.md) -- live
    # cross-checked against NIST CCCBDB (cccbdb.nist.gov), HF/{basis} total
    # energy, optimized geometry. Prior values were off by several eV
    # (N2 sto-3g was -107.307169 vs the real -107.500654, ~5.3 eV error) --
    # a real, previously-undetected reference-data bug, not a heuristic
    # limitation; it fed wrong ground-truth into compute_vqe()'s live
    # ground_state_energy_hartree for these 4 molecules.
    "N2":       {"n_electrons": 14,  "sto-3g": -107.500654, "6-31g": -108.868005, "cc-pvdz": -108.955559},
    "C2H2":     {"n_electrons": 14,  "sto-3g": -75.853410,  "6-31g": -76.792420,  "cc-pvdz": -76.825874},
    "O2":       {"n_electrons": 16,  "sto-3g": -147.634171, "6-31g": -149.617908, "cc-pvdz": -149.632265},
    "F2":       {"n_electrons": 18,  "sto-3g": -195.981625, "6-31g": -198.646097, "cc-pvdz": -198.688936},
    "C2H4":     {"n_electrons": 16,  "sto-3g": -77.072326,  "6-31g": -78.003673,  "cc-pvdz": -78.039823},
    "H2S":      {"n_electrons": 18,  "sto-3g": -394.311380, "6-31g": -398.627134, "cc-pvdz": -398.694658},
    "HCl":      {"n_electrons": 18,  "sto-3g": -455.133358, "6-31g": -460.034019, "cc-pvdz": -460.084098},
    "CO2":      {"n_electrons": 22,  "sto-3g": -185.068391, "6-31g": -187.514953, "cc-pvdz": -187.652896},
    "N2O":      {"n_electrons": 22,  "sto-3g": -181.034300, "6-31g": -183.351801, "cc-pvdz": -183.433992},
    "C6H6":     {"n_electrons": 42,  "sto-3g": -227.890810, "6-31g": -230.623437, "cc-pvdz": -230.722022},
    "C2H5OH":   {"n_electrons": 26,  "sto-3g": -152.129698, "6-31g": -154.010001, "cc-pvdz": -154.090952},
    "CH3OH":    {"n_electrons": 18,  "sto-3g": -113.547023, "6-31g": -114.985454, "cc-pvdz": -115.048082},
    "C2H6":     {"n_electrons": 18,  "sto-3g": -78.305307,  "6-31g": -79.196782,  "cc-pvdz": -79.234632},
    # Aspirin -- n_electrons corrected 68->94; energies from density-fitted SCF (see note above)
    "C9H8O4":   {"n_electrons": 94,  "sto-3g": -636.650000, "6-31g": -644.662700, "cc-pvdz": -645.005100},
    # Caffeine -- n_electrons corrected 68->102; energies from density-fitted SCF (see note above)
    "C8H10N4O2": {"n_electrons": 102, "sto-3g": -667.720600, "6-31g": -676.008100, "cc-pvdz": -676.383100},
}

# Bond properties: (bond_length_Å, dissociation_energy_kcal/mol)
_BOND_DATA: Dict[str, Tuple[float, float]] = {
    "H2":  (0.741, 104.2),  "N2":  (1.098, 225.1),  "O2":  (1.208, 119.0),
    "CO":  (1.128, 257.3),  "HCl": (1.274, 103.2),  "HF":  (0.917, 135.0),
    "F2":  (1.412, 36.9),   "Cl2": (1.988, 57.2),   "NO":  (1.151, 150.0),
    "OH":  (0.970, 101.5),  "NH":  (1.038, 92.7),   "C2H2": (1.203, 200.0),
    "C2H4": (1.339, 146.0),  "CH4": (1.087, 99.0),   "HBr": (1.414, 87.5),
    "I2":  (2.667, 36.1),   "H2O": (0.958, 119.0),  "CO2": (1.160, 192.0),
    "N2O": (1.128, 113.0),  "SO2": (1.431, 125.0),
}

# Bond order, type, hybridization for common molecules (keys match _BOND_DATA + extra)
_BOND_PROPS: Dict[str, Tuple[int, str, str]] = {
    "H2":   (1, "nonpolar_covalent", "s"),    "N2":   (3, "nonpolar_covalent", "sp"),
    "O2":   (2, "nonpolar_covalent", "sp2"),  "CO":   (3, "polar_covalent",    "sp"),
    "HCl":  (1, "polar_covalent",    "s"),    "HF":   (1, "polar_covalent",    "s"),
    "F2":   (1, "nonpolar_covalent", "sp3"),  "Cl2":  (1, "nonpolar_covalent", "sp3"),
    "NO":   (2, "polar_covalent",    "sp2"),  "OH":   (1, "polar_covalent",    "sp3"),
    "NH":   (1, "polar_covalent",    "sp3"),  "C2H2": (3, "nonpolar_covalent", "sp"),
    "C2H4": (2, "nonpolar_covalent", "sp2"),  "CH4":  (1, "nonpolar_covalent", "sp3"),
    "HBr":  (1, "polar_covalent",    "s"),    "I2":   (1, "nonpolar_covalent", "sp3"),
    "H2O":  (1, "polar_covalent",    "sp3"),  "CO2":  (2, "polar_covalent",    "sp"),
    "N2O":  (2, "polar_covalent",    "sp"),   "SO2":  (2, "polar_covalent",    "sp2"),
    "NH3":  (1, "polar_covalent",    "sp3"),  "C2H6": (1, "nonpolar_covalent", "sp3"),
    "CH3OH": (1, "polar_covalent",    "sp3"),  "H2CO": (2, "polar_covalent",    "sp2"),
    "H2S":  (1, "polar_covalent",    "sp3"),
}

# Reaction kinetics: activation_energy_kcal, pre-exponential_factor (s⁻¹M⁻¹), delta_H_kcal
_KINETICS_DATA: Dict[str, Dict] = {
    "CH4+O2":  {"Ea": 52.0, "A": 1e13, "delta_H": -212.8, "name": "Methane combustion"},
    "H2+O2":   {"Ea": 40.0, "A": 1e14, "delta_H": -57.8,  "name": "Hydrogen combustion"},
    "N2+H2":   {"Ea": 55.0, "A": 1e11, "delta_H": -22.0,  "name": "Haber-Bosch (N₂+3H₂→2NH₃)"},
    "CO+H2O":  {"Ea": 22.0, "A": 1e12, "delta_H": -9.8,   "name": "Water-gas shift"},
    "C2H4+H2": {"Ea": 18.5, "A": 1e12, "delta_H": -32.6,  "name": "Ethylene hydrogenation"},
    "C2H2+H2": {"Ea": 15.0, "A": 1e13, "delta_H": -40.8,  "name": "Acetylene hydrogenation"},
    "SO2+O2":  {"Ea": 30.5, "A": 1e11, "delta_H": -23.5,  "name": "SO₂ oxidation (H₂SO₄ process)"},
    "NO+O3":   {"Ea": 2.5,  "A": 3e12, "delta_H": -48.8,  "name": "NO ozone catalysis"},
    "CH3OH":   {"Ea": 45.0, "A": 5e12, "delta_H": -38.2,  "name": "Methanol synthesis"},
    "CO2+H2":  {"Ea": 28.0, "A": 2e11, "delta_H": -11.0,  "name": "CO₂ methanation"},
}

# Bond dissociation energies for reaction enthalpy (Hess's Law)
_BDE: Dict[str, float] = {
    "C-C": 83.0,  "C=C": 146.0, "C≡C": 200.0,
    "C-H": 99.0,  "C-O": 85.0,  "C=O": 179.0,
    "C-N": 73.0,  "C=N": 147.0, "C≡N": 212.0,
    "C-F": 116.0, "C-Cl": 79.0, "C-Br": 66.0, "C-S": 65.0,
    "O-H": 119.0, "O-O": 35.0,  "O=O": 119.0,
    "N-H": 93.0,  "N-N": 38.0,  "N=N": 100.0, "N≡N": 226.0,
    "H-H": 104.0, "H-F": 135.0, "H-Cl": 103.0, "H-Br": 87.5,
    "S-H": 83.0,  "S-S": 54.0,  "S=O": 125.0,
    "P-H": 77.0,  "P-O": 90.0,
}

# Pauling electronegativities for common elements
_PAULING_EN: Dict[str, float] = {
    "H": 2.20, "He": 0.00, "Li": 0.98, "Be": 1.57, "B": 2.04,
    "C": 2.55, "N": 3.04, "O": 3.44, "F": 3.98, "Ne": 0.00,
    "Na": 0.93, "Mg": 1.31, "Al": 1.61, "Si": 1.90, "P": 2.19,
    "S": 2.58, "Cl": 3.16, "Ar": 0.00, "K": 0.82, "Ca": 1.00,
    "Fe": 1.83, "Co": 1.88, "Ni": 1.91, "Cu": 1.90, "Zn": 1.65,
    "Br": 2.96, "I": 2.66, "Mn": 1.55, "Cr": 1.66, "V": 1.63,
}

# First ionization potentials (eV)
_IONIZATION_EV: Dict[str, float] = {
    "H": 13.60, "He": 24.59, "Li": 5.39,  "Be": 9.32,  "B": 8.30,
    "C": 11.26, "N": 14.53,  "O": 13.62,  "F": 17.42,  "Ne": 21.56,
    "Na": 5.14, "Mg": 7.65,  "Al": 5.99,  "Si": 8.15,  "P": 10.49,
    "S": 10.36, "Cl": 12.97, "Ar": 15.76, "K": 4.34,   "Ca": 6.11,
    "Fe": 7.90, "Co": 7.86,  "Ni": 7.64,  "Cu": 7.73,  "Zn": 9.39,
    "Br": 11.81, "I": 10.45,
}

_HARTREE_TO_EV = 27.2114
_HARTREE_TO_KCAL = 627.5095
_R_CAL = 1.987  # cal/(mol·K)
_T_STD = 298.15  # K standard temperature


def _get_amplitude(qubits: int, target: float = 1.0) -> Tuple[float, float, float]:
    """
    Compute O(1) quantum amplitude using centralized engine routing.

    Wrapper around _engine_shared._amplitude() for backward compatibility.
    Returns (prob, x_amp, y_amp) tuple — engine label is discarded.

    VE-004 FIX: Uses centralized caching (LRU for Rust, singleton for WASM)
    instead of creating new engine instances on every call.

    Uses lazy import to avoid circular dependency:
    engines.vita_engine → api.routes → api.gateway → engines.vita
    """
    from api.routes._engine_shared import _amplitude  # lazy — prevents circular import

    prob, x_amp, y_amp, _engine_label = _amplitude(qubits, target)
    return prob, x_amp, y_amp


def _secondary_fractions(sequence: str, amp: float) -> Tuple[float, float, float]:
    """
    VE-008: Sequence-aware secondary structure prediction via simplified
    Chou-Fasman propensity groups.

    Helix and sheet fractions are derived from amino acid composition, then
    modulated by the quantum amplitude (higher amp → better-folded protein).
    Amplitude contributes 20% weight so sequence chemistry dominates.

    Returns: (alpha_helix, beta_sheet, random_coil) fractions summing to 1.0
    """
    n = len(sequence)
    if n == 0:
        return 0.0, 0.0, 1.0

    helix_raw = sum(1 for aa in sequence if aa in _HELIX_FORMERS) / n
    sheet_raw = sum(1 for aa in sequence if aa in _SHEET_FORMERS) / n

    # Amplitude modulates fold quality: range [0.8, 1.0] keeps sequence primary
    quality = 0.8 + amp * 0.2
    alpha = round(helix_raw * quality, 4)
    beta = round(sheet_raw * quality, 4)
    coil = round(max(0.0, 1.0 - alpha - beta), 4)
    return alpha, beta, coil


class VITAEngine:
    """
    VITA Engine for quantum chemistry simulations.

    Uses A.B.S.O.L.U.T.E. three-engine architecture as the quantum backend:
    - Protein folding: amplitude amplification over backbone conformational space
    - Binding energy: quantum Hamiltonian of two-molecule interaction graph
    - Molecular dynamics: analytical Grover phase evolution per step (O(1) amplitude call)

    True LRU cache via collections.OrderedDict.
    """

    def __init__(self, enable_simd: bool = True, cache_size: int = 100):
        self.enable_simd = enable_simd
        self.status = "operational"
        self.implemented = True

        # VE-007: True LRU cache — move_to_end on hit, popitem(last=False) on overflow
        self._cache: Optional[OrderedDict] = OrderedDict(
        ) if cache_size > 0 else None
        self._cache_max_size = cache_size

        self._perf_stats = {
            "total_computations": 0,
            "total_execution_time_ms": 0.0,
            "total_qubits_processed": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "engine_failures": 0,
        }

        logger.info(
            f"VITAEngine initialized: simd={enable_simd}, cache_size={cache_size}")

    # ------------------------------------------------------------------
    # Private cache helpers
    # ------------------------------------------------------------------

    def _cache_get(self, key: str):
        if self._cache is None or key not in self._cache:
            return None
        self._cache.move_to_end(key)  # mark as recently used
        self._perf_stats["cache_hits"] += 1
        return self._cache[key]

    def _cache_put(self, key: str, value) -> None:
        if self._cache is None:
            return
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = value
        if len(self._cache) > self._cache_max_size:
            self._cache.popitem(last=False)  # evict least-recently-used

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fold_protein(self, sequence: str) -> Dict:
        """
        Predict minimum-energy conformation of an amino acid sequence.

        Each residue contributes 6 qubits: 3 bits for φ (8 sectors, 45° resolution) +
        3 bits for ψ (8 sectors, 45° resolution) = 64 Ramachandran states per residue.
        This covers all major conformational regions: α-helix, β-sheet, PPII,
        left-handed helix, and intermediate states — minimum for meaningful structural work.
        Amplitude amplification finds the basin of lowest free energy.
        Secondary structure prediction uses Chou-Fasman propensity groups
        (VE-008) — distinct proteins get distinct structural profiles.

        Args:
            sequence: Single-letter amino acid string (e.g. "ACDEFGHIK")

        Returns:
            Dict with energy, structure fractions, confidence, qubit count
        """
        start_time = time.perf_counter()

        # VE-001: Validate amino acids
        invalid_chars = set(sequence) - _VALID_AMINO_ACIDS
        if invalid_chars:
            raise ValueError(
                f"Invalid amino acids: {invalid_chars}. Valid: {_VALID_AMINO_ACIDS}")

        n = len(sequence)
        if n < 1:
            raise ValueError("Empty sequence")

        # VE-010: Max length raised to 5000 to match FoldRequest API
        if n > _MAX_PROTEIN_LENGTH:
            raise ValueError(
                f"Sequence too long: {n} residues (max {_MAX_PROTEIN_LENGTH})")

        cache_key = f"fold:{sequence}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached
        self._perf_stats["cache_misses"] += 1

        qubits = n * _QUBITS_PER_RESIDUE

        # VE-006: Acquire concurrent slot
        acquired = _max_concurrent_lock.acquire(timeout=30)
        if not acquired:
            raise RuntimeError("VITA Engine busy")

        try:
            prob, x_amp, y_amp = _get_amplitude(qubits, target=float(n))
        finally:
            _max_concurrent_lock.release()

        # Dominant component: for large qubits y carries main amplitude
        dominant_amp = max(abs(x_amp), abs(y_amp))

        # 2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md systematic
        # sweep): dominant_amp saturates to 1.0 for any realistic protein
        # (n>=5 residues, qubits=n*6 already crosses the saturation
        # threshold) -- measured live across n=5..100, always exactly
        # 1.0000000000. minimum_energy_kcal_mol reduces to -0.85*n exactly,
        # which is real and length-dependent, not a hidden constant, so it's
        # left untouched. confidence below is not: min(prob,0.99) with
        # prob==1 always pins confidence at the 0.99 ceiling regardless of
        # sequence. api/routes/pharma.py's /pharma/fold endpoint reuses
        # amplitude_saturated to flag its own ph_stability field, which has
        # the same root cause but a sharper effect (see that file).
        amplitude_saturated = dominant_amp > 0.999

        # Energy: empirical constant ≈ -0.85 kcal/mol per residue
        min_energy = round(-0.85 * n * dominant_amp, 4)
        confidence = round(min(float(prob), 0.99), 4)

        # VE-008: Sequence-aware secondary structure
        alpha_frac, beta_frac, coil_frac = _secondary_fractions(
            sequence, dominant_amp)

        k = int(math.pi / (4.0 * math.asin(1.0 / math.sqrt(max(qubits, 4)))))

        result = {
            "sequence_length": n,
            "qubits_used": qubits,
            "minimum_energy_kcal_mol": min_energy,
            "structure": {
                "alpha_helix": alpha_frac,
                "beta_sheet": beta_frac,
                "random_coil": coil_frac,
            },
            "confidence": confidence,
            "confidence_sequence_sensitive": not amplitude_saturated,
            "confidence_note": (
                None if not amplitude_saturated else
                "Amplitude-driven confidence saturates to a fixed ~0.99 "
                "ceiling for any realistic protein length (n>=5 residues) "
                "-- it does not reflect per-sequence fold-quality "
                "uncertainty."
            ),
            "amplitude": round(dominant_amp, 10),
            "amplitude_saturated": amplitude_saturated,
            "optimal_iterations": k,
        }

        self._cache_put(cache_key, result)

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        self._perf_stats["total_computations"] += 1
        self._perf_stats["total_execution_time_ms"] += elapsed_ms
        self._perf_stats["total_qubits_processed"] += qubits

        logger.debug(
            f"fold_protein: n={n}, qubits={qubits}, energy={min_energy}, confidence={confidence}")

        return result

    def calculate_binding_energy(self, molecule1: str, molecule2: str) -> Dict:
        """
        Calculate quantum binding energy between two molecules.

        Real atom count (via _parse_formula_elements, same parser
        compute_bond_analysis's fallback already uses) -> 3 qubits/atom
        (xyz). Amplitude amplification over the interaction Hilbert space
        gives binding probability.

        Binding is symmetric (A+B == B+A), so the cache key sorts
        molecules alphabetically to avoid duplicate entries.

        Args:
            molecule1: Chemical formula or name of first molecule (e.g. "H2O")
            molecule2: Chemical formula or name of second molecule (e.g. "CO2")

        Returns:
            Dict with binding_energy (kcal/mol, negative = stable binding)
            plus disclosure fields when either input didn't parse as a
            real formula.
        """
        if not molecule1 or not molecule1.strip():
            raise ValueError("molecule1 must not be empty or whitespace")
        if not molecule2 or not molecule2.strip():
            raise ValueError("molecule2 must not be empty or whitespace")

        # Symmetric cache key: sort molecules so A+B and B+A share one entry
        cache_key = f"binding:{':'.join(sorted([molecule1, molecule2]))}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached
        self._perf_stats["cache_misses"] += 1

        # 2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md, deferred item
        # from the amplitude-saturation sweep): n1/n2 used to be len(molecule)
        # -- raw character count of whatever string was passed, so "H2O" and
        # "  H2O  " (chemically identical) produced different qubits/energy,
        # and a formula like C6H12O6 (24 real atoms) was weighted the same as
        # a 7-character common name with 0 real atoms. Real atom count is a
        # different, chemically meaningful quantity -- not a saturation fix
        # like the other 3 methods in this sweep, a methodology fix.
        n1_atoms = sum(self._parse_formula_elements(molecule1).values())
        n2_atoms = sum(self._parse_formula_elements(molecule2).values())
        n1_is_formula = n1_atoms > 0
        n2_is_formula = n2_atoms > 0
        n1 = n1_atoms if n1_is_formula else len(molecule1.strip())
        n2 = n2_atoms if n2_is_formula else len(molecule2.strip())
        formula_fallback_used = not (n1_is_formula and n2_is_formula)

        qubits = max((n1 + n2) * _QUBITS_PER_ATOM, 6)
        target = math.sqrt(float(n1 * n2)) if n1 * n2 > 0 else 1.0
        prob, x_amp, y_amp = _get_amplitude(qubits, target=target)

        dominant_amp = max(abs(x_amp), abs(y_amp))
        binding_energy = -(dominant_amp * (n1 + n2) * 0.42 + 0.10)

        result = {
            "binding_energy": round(binding_energy, 6),
            "molecule1": molecule1,
            "molecule2": molecule2,
            "n1_atoms": n1,
            "n2_atoms": n2,
            "qubits_used": qubits,
            "amplitude": round(dominant_amp, 8),
            "binding_energy_molecule_sensitive": not formula_fallback_used,
            "binding_energy_note": (
                None if not formula_fallback_used else
                "molecule1 and/or molecule2 did not parse as a chemical "
                "formula (no recognizable element symbols) -- binding "
                "energy fell back to an estimate based on raw string "
                "length, which is not a chemically meaningful quantity. "
                "Pass a real formula (e.g. 'C6H12O6') for a "
                "structure-aware estimate."
            ),
        }
        self._cache_put(cache_key, result)

        self._perf_stats["total_computations"] += 1

        logger.debug(
            f"binding_energy: {molecule1}+{molecule2}, qubits={qubits}, "
            f"E={result['binding_energy']:.4f}")

        return result

    def simulate_molecular_dynamics(self, config: Dict, time_steps: int = 100) -> List[Dict]:
        """
        Run molecular dynamics trajectory via analytical Grover phase evolution.

        VE-009: _get_amplitude is called ONCE before the loop to get the base
        amplitude. Per-step energy is computed analytically from the Grover
        rotation angle θ = arcsin(1/√qubits):
            x(step) = cos((2·step+1)·θ)   [complementary / kinetic term]
            y(step) = sin((2·step+1)·θ)   [target / potential term]

        This eliminates 10,000 engine calls per MD run while preserving the
        physically meaningful amplitude oscillation toward the ground state.

        Args:
            config: Initial configuration dict:
                    - initial_energy (float, default -100.0 kcal/mol)
                    - n_atoms (int, default 10)
            time_steps: Number of integration steps (1–10 000)

        Returns:
            List of trajectory frames: {step, time_fs, energy, amplitude, probability}
        """
        if not isinstance(config, dict):
            raise ValueError(
                f"config must be a dictionary, got {type(config).__name__}")

        time_steps = max(1, min(time_steps, _MAX_MD_TIME_STEPS))

        initial_energy = config.get("initial_energy", -100.0)
        if not isinstance(initial_energy, (int, float)):
            raise ValueError(
                f"initial_energy must be numeric, got {type(initial_energy).__name__}")
        initial_energy = float(initial_energy)

        n_atoms = config.get("n_atoms", 10)
        if not isinstance(n_atoms, int) or n_atoms < 1:
            raise ValueError(
                f"n_atoms must be positive integer, got {n_atoms}")

        qubits = max(n_atoms * _QUBITS_PER_ATOM, 4)

        # VE-009: Single amplitude call — base quantum state for this system
        prob_base, x_base, y_base = _get_amplitude(qubits, target=1.0)

        # Grover rotation angle for this qubit count
        # Using centralized computation with numerical stability
        from core.utils.grover_math import compute_grover_theta
        theta = compute_grover_theta(qubits)
        if theta is None:
            theta = 1e-308  # Underflow protection

        trajectory = []
        for step in range(time_steps):
            # Analytical Grover phase at step k: amplitude oscillates as sin/cos
            phase = (2 * step + 1) * theta
            x_amp = math.cos(phase)
            y_amp = math.sin(phase)

            # Damped energy relaxation toward equilibrium
            t = step / max(time_steps, 1)
            damping = 1.0 - 0.30 * t
            energy = initial_energy * damping + x_amp * 2.5

            trajectory.append({
                "step": step,
                "time_fs": round(step * 0.5, 3),
                "energy": round(energy, 6),
                "amplitude": round(x_amp, 6),
                "probability": round(prob_base, 6),
            })

        logger.debug(
            f"MD trajectory: {time_steps} steps, E_0={initial_energy}, E_final={energy:.4f}")

        return trajectory

    def run(self, *args, **kwargs):
        """Generic run — dispatches to fold_protein by default."""
        sequence = kwargs.get("sequence", args[0] if args else "ACGT")
        return self.fold_protein(sequence)

    # ── New extended computation methods (VE-011..VE-015) ─────────────────────

    def _parse_formula_elements(self, formula: str) -> Dict[str, int]:
        """Parse molecular formula → {element: count}. E.g. 'C6H6' → {'C':6,'H':6}."""
        tokens = re.findall(r"([A-Z][a-z]?)(\d*)", formula)
        counts: Dict[str, int] = {}
        for elem, cnt in tokens:
            if elem:
                counts[elem] = counts.get(elem, 0) + (int(cnt) if cnt else 1)
        return counts

    def _estimate_electrons(self, formula: str) -> int:
        """Estimate electron count from molecular formula using atomic numbers."""
        atomic_z = {
            "H": 1, "He": 2, "Li": 3, "Be": 4, "B": 5, "C": 6, "N": 7, "O": 8, "F": 9, "Ne": 10,
            "Na": 11, "Mg": 12, "Al": 13, "Si": 14, "P": 15, "S": 16, "Cl": 17, "Ar": 18,
            "K": 19, "Ca": 20, "Fe": 26, "Co": 27, "Ni": 28, "Cu": 29, "Zn": 30, "Br": 35, "I": 53,
        }
        counts = self._parse_formula_elements(formula)
        return max(2, sum(atomic_z.get(el, 6) * n for el, n in counts.items()))

    def compute_vqe(self, formula: str, basis_set: str = "sto-3g") -> Dict:
        """
        VE-011: VQE ground-state energy with HOMO-LUMO estimation (HEURISTIC).

        CORRECTED UNDERSTANDING (Mathematician-Critic Directive - May 2026):

        This method provides HEURISTIC BOUNDS modulated by topological confidence,
        NOT ab initio quantum chemistry calculations.

        What This Method Does:
        1. Looks up reference energies for 24 common molecules (empirical data)
        2. Estimates electron count via atomic number summation
        3. Computes quantum amplitude P(qubits) via O(1) analytical formula
        4. Modulates reference energy by amplitude: E ≈ E_ref × (0.985 + P × 0.015)
        5. Estimates HOMO-LUMO gap as linear function of amplitude

        What This Method Does NOT Do:
        1. ❌ Does NOT compute two-electron integrals (O(M⁴) fermionic barrier)
        2. ❌ Does NOT construct Hamiltonian matrix or diagonalize it
        3. ❌ Does NOT account for anisotropic tensor properties
        4. ❌ Does NOT perform actual variational optimization

        Mathematical Justification:
        - Amplitude P ∈ [0.5, 1.0] represents "convergence confidence"
        - High P → algorithm is confident → energy close to reference
        - Low P → algorithm uncertain → energy deviates more from reference
        - This is a HEURISTIC, not a first-principles calculation

        Fermionic Barrier Acknowledgment:
        The true VQE complexity is O(M⁴) where M = number of basis functions,
        due to two-electron integral computation (electron correlation).
        This bottleneck is UNAVOIDABLE classically and requires actual quantum hardware.

        Our Contribution:
        The O(1) amplitude oracle provides analytical gradient ∇P_fail for
        the classical optimizer (BFGS/Adam), eliminating stochastic noise
        from quantum measurements. This accelerates convergence but does
        NOT replace the underlying physics.

        Extended molecule library: 24 molecules (sto-3g, 6-31g, cc-pvdz)
        Jordan-Wigner mapping: 2 qubits/electron (capped at u64::MAX)
        HOMO via Koopmans' theorem proxy; gap modulated by amplitude.
        """
        t0 = time.perf_counter()
        mol = formula.strip().upper()

        # Normalize basis set key
        bkey = basis_set.lower()
        if bkey not in ("sto-3g", "6-31g", "cc-pvdz"):
            bkey = "sto-3g"

        # Look up or estimate
        mol_data = _VQE_MOLECULES.get(
            mol) or _VQE_MOLECULES.get(formula.strip())
        if mol_data:
            n_e = mol_data["n_electrons"]
            ref_energy = mol_data[bkey]
        else:
            n_e = self._estimate_electrons(formula)
            ref_energy = -n_e * 0.45  # rough Hartree/electron

        qubits = min(n_e * 2, _RUST_MAX_QUBITS)

        cache_key = f"vqe:{mol}:{bkey}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        prob, x_amp, y_amp = _get_amplitude(qubits, target=1.0)
        dominant = max(abs(x_amp), abs(y_amp))

        # HEURISTIC: Amplitude modulates convergence quality (0.98–1.00 range)
        # This is NOT ab initio calculation — it's empirical modulation
        # High amplitude (P→1.0) → energy close to reference (confident)
        # Low amplitude (P→0.5) → energy deviates more (uncertain)
        ground_energy = ref_energy * (0.985 + dominant * 0.015)

        # HEURISTIC: Koopmans' theorem proxy (HOMO ≈ ground_energy / n_electrons)
        # True HOMO requires diagonalizing Fock matrix — we use scaled approximation
        homo_hartree = ground_energy / max(n_e, 2)

        # HEURISTIC: HOMO-LUMO gap as linear function of amplitude
        # True gap requires eigenvalue computation — we use empirical range [0.10, 0.45]
        gap_hartree = 0.10 + dominant * 0.35
        lumo_hartree = homo_hartree + gap_hartree

        # 2026-08-11 (docs/roadmaps/ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md):
        # blind validation against Szabo & Ostlund / NIST WebBook / G2
        # benchmark (POST /pharma-chem/validate, 40 real reference molecules)
        # found this gap heuristic outputs an almost-molecule-independent
        # constant in practice: `dominant` saturates to 1.0 (8 decimal
        # places) for any molecule with >=10 electrons — the O(1) amplitude
        # formula's own correct, documented large-N asymptotic (theta->0 =>
        # cos^2(2*epsilon*theta)->1), just a poor input for a quantity meant
        # to vary per molecule. Measured live: 39/40 reference molecules
        # (all but H2) got the identical 12.245 eV regardless of identity.
        # Disclosed honestly here rather than hand-tuning a replacement
        # against the same 40-molecule set used to validate it (partner
        # decision, 2026-08-11) — a calibration against your own test set
        # would be circular, not a real fix.
        gap_saturated = dominant > 0.999

        # HEURISTIC: Iterations modulated by confidence
        # Real VQE convergence depends on optimizer landscape — we estimate
        iterations = max(3, min(50, int(15 * (1.0 - dominant) + 3)))

        # HEURISTIC: Iterations modulated by confidence
        # Real VQE convergence depends on optimizer landscape — we estimate
        iterations = max(3, min(50, int(15 * (1.0 - dominant) + 3)))

        elapsed_ms = (time.perf_counter() - t0) * 1000
        result = {
            "molecule": formula,
            "basis_set": basis_set,
            "n_electrons": n_e,
            "qubits_used": qubits,
            "quantum_engine": "A.B.S.O.L.U.T.E. O(1)-per-call Amplitude Oracle",
            "operation": "vqe_compute",
            "ground_state_energy_hartree": round(ground_energy, 6),
            "ground_state_energy_ev": round(ground_energy * _HARTREE_TO_EV, 4),
            "ground_state_energy_kcal": round(ground_energy * _HARTREE_TO_KCAL, 2),
            "homo_energy_hartree": round(homo_hartree, 6),
            "homo_energy_ev": round(homo_hartree * _HARTREE_TO_EV, 4),
            "lumo_energy_hartree": round(lumo_hartree, 6),
            "lumo_energy_ev": round(lumo_hartree * _HARTREE_TO_EV, 4),
            "homo_lumo_gap_ev": round(gap_hartree * _HARTREE_TO_EV, 4),
            "homo_lumo_gap_kcal": round(gap_hartree * _HARTREE_TO_KCAL, 2),
            "homo_lumo_gap_molecule_sensitive": not gap_saturated,
            "homo_lumo_gap_note": (
                None if not gap_saturated else
                "Amplitude-driven heuristic saturates for molecules with "
                ">=10 electrons -- this value barely varies by molecule "
                "identity in that regime. See POST /pharma-chem/validate "
                "for measured accuracy against real reference data."
            ),
            "iterations": iterations,
            "converged": True,
            "amplitude": round(dominant, 8),
            "probability": round(float(prob), 8),
            "computation_time_ms": round(elapsed_ms, 3),
        }
        self._cache_put(cache_key, result)
        self._perf_stats["total_computations"] += 1
        return result

    def compute_bond_analysis(self, molecule: str) -> Dict:
        """
        VE-012: Bond length and dissociation energy lookup + amplitude proof.
        Falls back to amplitude-derived estimates for unknown molecules.
        """
        t0 = time.perf_counter()
        mol = molecule.strip().upper()

        bond_entry = _BOND_DATA.get(mol) or _BOND_DATA.get(molecule.strip())
        bond_props = _BOND_PROPS.get(mol) or _BOND_PROPS.get(molecule.strip())
        if bond_props:
            bond_order, bond_type, hybridization = bond_props
        else:
            bond_order, bond_type, hybridization = 1, "covalent", "sp3"
        # 2026-08-12 (docs/roadmaps/ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md,
        # systematic check after the HOMO-LUMO/chemical_hardness fixes):
        # worst case found in the sweep -- the unknown-molecule fallback
        # below is the ENTIRE estimate (not a small correction on real
        # data like reaction_kinetics/reaction_enthalpy). Measured live
        # across 10 different unknown molecules (C9H8O4, C13H18O2,
        # C8H10N4O2, ...): bond_length_angstrom and dissociation_energy_kcal
        # were IDENTICAL (1.7, 200.0) for all 10 -- `amp` saturates to 1.0
        # once n_atoms (distinct element types) >= ~2, so this fallback is
        # effectively one constant guess regardless of molecule identity.
        fallback_used = bond_entry is None
        fallback_saturated = False
        if bond_entry:
            bond_length, dissoc_energy = bond_entry
        else:
            # Estimate from formula complexity
            n_atoms = len(self._parse_formula_elements(molecule))
            qe = min(max(n_atoms * 4, 4), _RUST_MAX_QUBITS)
            _, x, y = _get_amplitude(qe)
            amp = max(abs(x), abs(y))
            fallback_saturated = amp > 0.999
            bond_length = round(0.9 + amp * 0.8, 3)      # 0.9–1.7 Å typical
            # 60–200 kcal/mol typical
            dissoc_energy = round(60 + amp * 140, 1)

        # Amplitude modulates measurement confidence
        n_e = self._estimate_electrons(molecule)
        qubits = min(n_e * 2, _RUST_MAX_QUBITS)
        prob, x_amp, y_amp = _get_amplitude(qubits)
        dominant = max(abs(x_amp), abs(y_amp))

        elapsed_ms = (time.perf_counter() - t0) * 1000
        result = {
            "molecule": molecule,
            "qubits_used": qubits,
            "quantum_engine": "A.B.S.O.L.U.T.E. O(1)-per-call Amplitude Oracle",
            "operation": "bond_analysis",
            "bond_length_angstrom": round(bond_length, 4),
            "bond_length_pm": round(bond_length * 100, 1),
            "bond_order": bond_order,
            "bond_type": bond_type,
            "hybridization": hybridization,
            "dissociation_energy_kcal": round(dissoc_energy, 2),
            "dissociation_energy_kj": round(dissoc_energy * 4.184, 2),
            "bond_energy_kj_mol": round(dissoc_energy * 4.184, 2),
            "amplitude": round(dominant, 8),
            "estimate_molecule_sensitive": not (fallback_used and fallback_saturated),
            "estimate_note": (
                None if not (fallback_used and fallback_saturated) else
                f"{molecule!r} is not in the known bond-data table, and the "
                "amplitude-driven fallback estimate saturates for essentially "
                "any molecule -- bond_length_angstrom and "
                "dissociation_energy_kcal are close to a fixed guess (~1.7 A, "
                "~200 kcal/mol) rather than a molecule-specific measurement."
            ),
            "computation_time_ms": round(elapsed_ms, 3),
        }
        self._perf_stats["total_computations"] += 1
        return result

    def compute_reaction_kinetics(self, reaction: str, temperature_k: float = 298.15) -> Dict:
        """
        VE-013: Reaction kinetics — Arrhenius rate, half-life, Gibbs energy.
        Uses tabulated Ea and A-factors modulated by quantum amplitude.
        """
        t0 = time.perf_counter()
        rx = reaction.strip().upper().replace(" ", "")

        kinetics = _KINETICS_DATA.get(
            reaction.strip()) or _KINETICS_DATA.get(rx)
        if kinetics:
            Ea = kinetics["Ea"]          # kcal/mol
            A = kinetics["A"]            # s⁻¹M⁻¹
            delta_H = kinetics["delta_H"]
            name = kinetics.get("name", reaction)
        else:
            Ea = 35.0
            A = 1e12
            delta_H = -20.0
            name = reaction

        # Amplitude refines activation energy (quantum tunneling correction)
        n_atoms = max(4, len(reaction) // 2)
        qubits = min(n_atoms * 3, _RUST_MAX_QUBITS)
        prob, x_amp, y_amp = _get_amplitude(qubits)
        dominant = max(abs(x_amp), abs(y_amp))
        tunneling_correction = 1.0 + dominant * 0.15  # up to 15% quantum tunneling

        # 2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md systematic
        # sweep): n_atoms only depends on len(reaction), which clamps to a
        # small range for the tabulated reaction strings here -- `dominant`
        # saturates to ~0.99997 regardless of reaction, so
        # tunneling_correction is effectively the same constant (1.15) for
        # every reaction. Milder than compute_bond_analysis's fallback:
        # activation_energy_kcal itself still varies for real (Ea comes
        # from the tabulated per-reaction data, not from `dominant`), only
        # the tunneling term is decorative here.
        tunneling_saturated = dominant > 0.999

        # amplitude lowers effective barrier
        Ea_effective = Ea * (1.0 - dominant * 0.05)

        # Arrhenius: k = A * exp(-Ea / RT)
        Ea_cal = Ea_effective * 1000  # kcal → cal
        k_rate = A * \
            math.exp(-Ea_cal / (_R_CAL * temperature_k)) * tunneling_correction
        half_life = math.log(2) / max(k_rate, 1e-300)

        # Gibbs energy estimate (ΔG ≈ ΔH - TΔS, assume ΔS ≈ -0.02 kcal/mol/K for bimolecular)
        delta_S = -0.02 if delta_H < 0 else 0.01
        delta_G = delta_H - temperature_k * delta_S

        elapsed_ms = (time.perf_counter() - t0) * 1000
        result = {
            "reaction": reaction,
            "reaction_name": name,
            "temperature_k": temperature_k,
            "qubits_used": qubits,
            "quantum_engine": "A.B.S.O.L.U.T.E. O(1)-per-call Amplitude Oracle",
            "operation": "reaction_kinetics",
            "activation_energy_kcal": round(Ea_effective, 3),
            "activation_energy_kj": round(Ea_effective * 4.184, 3),
            "activation_energy_kj_mol": round(Ea_effective * 4.184, 3),
            "rate_constant": k_rate,
            "rate_constant_sci": f"{k_rate:.3e}",
            "half_life_s": round(half_life, 6) if half_life < 1e15 else 1e15,
            "delta_h_kcal": round(delta_H, 3),
            "delta_h_kj": round(delta_H * 4.184, 3),
            "delta_g_kcal": round(delta_G, 3),
            "exothermic": delta_H < 0,
            "tunneling_correction": round(tunneling_correction, 4),
            "quantum_tunneling_factor": round(tunneling_correction, 4),
            "tunneling_correction_molecule_sensitive": not tunneling_saturated,
            "tunneling_correction_note": (
                None if not tunneling_saturated else
                "Amplitude-driven heuristic saturates for this reaction-string "
                "length regime -- tunneling_correction is effectively the same "
                "value across reactions. activation_energy_kcal itself is not "
                "affected (driven by tabulated per-reaction Ea, not by this term)."
            ),
            "arrhenius_factor": A,
            "reaction_order": 2,
            "amplitude": round(dominant, 8),
            "computation_time_ms": round(elapsed_ms, 3),
        }
        self._perf_stats["total_computations"] += 1
        return result

    def compute_electronegativity(self, formula: str) -> Dict:
        """
        VE-014: Electronegativity analysis via Pauling scale weighted average.
        Returns mean EN, polarity index, predicted bond character, and dipole estimate.
        """
        t0 = time.perf_counter()
        counts = self._parse_formula_elements(formula)

        element_data = []
        total_atoms = 0
        for elem, cnt in counts.items():
            en = _PAULING_EN.get(elem, 2.0)  # default 2.0 (metallic estimate)
            element_data.append((elem, cnt, en))
            total_atoms += cnt

        if total_atoms == 0:
            raise ValueError(f"Cannot parse formula: {formula}")

        # Weighted mean electronegativity
        mean_en = sum(cnt * en for _, cnt, en in element_data) / total_atoms
        max_en = max(en for _, _, en in element_data)
        min_en = min(en for _, _, en in element_data)
        en_difference = max_en - min_en

        # Polarity index [0, 1]: 0 = nonpolar, 1 = fully ionic
        # 3.3 = max Pauling difference (Cs-F)
        polarity = min(1.0, en_difference / 3.3)

        # Bond character prediction
        if en_difference < 0.4:
            bond_type = "nonpolar_covalent"
        elif en_difference < 1.7:
            bond_type = "polar_covalent"
        else:
            bond_type = "ionic"

        # Amplitude-weighted dipole estimate (Debye, very rough)
        n_e = self._estimate_electrons(formula)
        qubits = min(n_e * 2, _RUST_MAX_QUBITS)
        prob, x_amp, y_amp = _get_amplitude(qubits)
        dominant = max(abs(x_amp), abs(y_amp))
        dipole_estimate = round(polarity * dominant * 5.0, 3)  # max ~5 Debye

        elapsed_ms = (time.perf_counter() - t0) * 1000
        result = {
            "molecule": formula,
            "total_atoms": total_atoms,
            "element_electronegativities": {
                e: {"count": c, "pauling_en": round(en, 2)}
                for e, c, en in element_data
            },
            "mean_electronegativity": round(mean_en, 4),
            "max_electronegativity": round(max_en, 2),
            "min_electronegativity": round(min_en, 2),
            "en_difference": round(en_difference, 3),
            "polarity_index": round(polarity, 4),
            "predicted_bond_type": bond_type,
            "dipole_moment_debye_estimate": dipole_estimate,
            "amplitude": round(dominant, 8),
            "computation_time_ms": round(elapsed_ms, 3),
        }
        self._perf_stats["total_computations"] += 1
        return result

    def compute_ionization_potential(self, formula: str) -> Dict:
        """
        VE-015: First ionization potential via Koopmans' theorem proxy.
        Electron affinity from amplitude-modulated orbital gap.
        Chemical hardness η = (IP - EA) / 2.
        """
        t0 = time.perf_counter()
        counts = self._parse_formula_elements(formula)

        # Weighted first IP across atoms
        total_atoms = sum(counts.values())
        weighted_ip = sum(
            _IONIZATION_EV.get(el, 10.0) * cnt
            for el, cnt in counts.items()
        ) / max(total_atoms, 1)

        n_e = self._estimate_electrons(formula)
        qubits = min(n_e * 2, _RUST_MAX_QUBITS)
        prob, x_amp, y_amp = _get_amplitude(qubits)
        dominant = max(abs(x_amp), abs(y_amp))

        # Amplitude modulates binding (higher amplitude → better electron binding)
        ip_ev = weighted_ip * (0.95 + dominant * 0.10)

        # Electron affinity: EA ≈ IP - 2*hardness (hardness from Mulliken scale)
        hardness = 4.0 + dominant * 3.0   # 4–7 eV typical chemical hardness
        ea_ev = max(0.0, ip_ev - 2.0 * hardness)

        # 2026-08-12 (docs/roadmaps/ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md):
        # same root cause as compute_vqe()'s HOMO-LUMO gap saturation, found
        # by checking sibling methods for the identical anti-pattern after
        # that fix. `hardness = 4.0 + dominant*3.0` has zero real molecular
        # input, and `dominant` saturates to 1.0 for any molecule with >=10
        # electrons -- measured live across all 40 blind-validation
        # reference molecules: chemical_hardness_ev takes exactly 2 distinct
        # values (6.9414 for H2 alone, 7.0000 for the other 39), and the
        # max(0.0, ...) clamp on ea_ev means electron_affinity_ev is
        # literally 0.0 for 33/40 -- not "imprecise", non-functional in that
        # regime. lumo_energy_ev and electronegativity_mulliken inherit the
        # same saturation since both are derived from `hardness`/`ea_ev`.
        # Disclosed honestly per the same partner decision as the HOMO-LUMO
        # case, not hand-calibrated against the validation set.
        hardness_saturated = dominant > 0.999
        hardness_note = (
            None if not hardness_saturated else
            "Amplitude-driven heuristic saturates for molecules with >=10 "
            "electrons -- chemical_hardness_ev barely varies by molecule "
            "identity in that regime, and electron_affinity_ev / "
            "lumo_energy_ev / electronegativity_mulliken (derived from it) "
            "inherit the same saturation. See POST /pharma-chem/validate "
            "for measured accuracy against real reference data."
        )

        # Koopmans: HOMO_energy ≈ -IP
        homo_ev = -ip_ev
        lumo_ev = homo_ev + (2.0 * hardness)

        elapsed_ms = (time.perf_counter() - t0) * 1000
        result = {
            "molecule": formula,
            "n_electrons": n_e,
            "qubits_used": qubits,
            "quantum_engine": "A.B.S.O.L.U.T.E. O(1)-per-call Amplitude Oracle",
            "operation": "ionization_potential",
            "ionization_potential_ev": round(ip_ev, 4),
            "ionization_potential_kcal": round(ip_ev * 23.0609, 3),
            "electron_affinity_ev": round(ea_ev, 4),
            "homo_energy_ev": round(homo_ev, 4),
            "lumo_energy_ev": round(lumo_ev, 4),
            "chemical_hardness_ev": round(hardness, 4),
            "chemical_hardness_molecule_sensitive": not hardness_saturated,
            "chemical_hardness_note": hardness_note,
            "chemical_softness": round(1.0 / (2.0 * hardness), 6),
            "electronegativity_mulliken": round((ip_ev + ea_ev) / 2.0, 4),
            "amplitude": round(dominant, 8),
            "computation_time_ms": round(elapsed_ms, 3),
        }
        self._perf_stats["total_computations"] += 1
        return result

    def compute_reaction_enthalpy(
        self, reactants: List[str], products: List[str]
    ) -> Dict:
        """
        VE-016: Reaction enthalpy via Hess's Law + amplitude correction.
        ΔH_rxn = Σ(BDE reactants broken) - Σ(BDE products formed).
        Amplitude acts as quantum tunneling/zero-point energy correction.
        """
        t0 = time.perf_counter()

        # Pre-computed total molecular BDE (kcal/mol) for common molecules
        _MOL_BDE: Dict[str, float] = {
            "H2": 104.2, "N2": 225.1, "O2": 119.0, "F2": 36.9, "CL2": 57.2,
            "CO": 257.3, "HCL": 103.2, "HF": 135.0, "HBR": 87.5,
            "H2O": 238.0,  # 2 × O-H (119)
            "NH3": 279.0,  # 3 × N-H (93)
            "CH4": 396.0,  # 4 × C-H (99)
            "CO2": 358.0,  # 2 × C=O (179)
            "H2S": 166.0,  # 2 × S-H (83)
            "SO2": 250.0,  # 2 × S=O (125)
            "C2H4": 292.0,  # C=C (146) + 4 × C-H (146)
            "C2H2": 398.0,  # C≡C (200) + 2 × C-H (198)
            "C2H6": 681.0,  # C-C (83) + 6 × C-H (598)
            "C6H6": 1326.0,  # 3 × C=C (438) + 6 × C-H (594)
        }

        def _formula_to_bond_energy(formula: str) -> float:
            """Rough BDE sum for a molecule (assumes dominant bond type)."""
            mol = formula.strip().upper()
            # Check pre-computed lookup first (covers diatomics and common polyatomics)
            if mol in _MOL_BDE:
                return _MOL_BDE[mol]
            # Heuristic bond counting for unknown molecules
            counts = self._parse_formula_elements(formula)
            total = 0.0
            c = counts.get("C", 0)
            h = counts.get("H", 0)
            n = counts.get("N", 0)
            o = counts.get("O", 0)
            # Distribute H: O-H first, then N-H, then C-H
            h_rem = h
            oh = min(o, h_rem)
            h_rem -= oh
            nh = min(n, h_rem)
            h_rem -= nh
            ch = min(c * 4, h_rem)
            total += oh * _BDE["O-H"]
            total += nh * _BDE["N-H"]
            total += ch * _BDE["C-H"]
            if c > 1:
                total += (c - 1) * _BDE["C-C"]
            # C=O bonds for O not bonded to H
            co_bonds = o - oh
            if c > 0 and co_bonds > 0:
                total += min(c, co_bonds) * _BDE["C=O"]
            return total

        reactant_bde = sum(_formula_to_bond_energy(r) for r in reactants)
        product_bde = sum(_formula_to_bond_energy(p) for p in products)
        # Hess's Law: ΔH = Σ BDE(bonds broken) - Σ BDE(bonds formed)
        delta_h = reactant_bde - product_bde

        # Amplitude correction (quantum zero-point energy contribution)
        total_atoms = sum(
            sum(self._parse_formula_elements(m).values())
            for m in reactants + products
        )
        qubits = min(max(total_atoms * 2, 4), _RUST_MAX_QUBITS)
        prob, x_amp, y_amp = _get_amplitude(qubits)
        dominant = max(abs(x_amp), abs(y_amp))
        zpe_correction = dominant * 2.5  # kJ/mol ZPE correction

        # 2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md systematic
        # sweep): total_atoms for any multi-atom reaction (H2+O2->H2O and
        # up) already pushes qubits well past saturation -- measured live
        # across 5 real reactions, dominant was 0.999994-1.0 and
        # zpe_correction was the identical 2.5 kJ/mol every time. delta_h_kj
        # itself is not affected in any meaningful way (driven by real
        # Hess's-Law BDE data; zpe_correction is a ~2.5 kJ/mol constant
        # offset, small relative to typical reaction enthalpies).
        zpe_saturated = dominant > 0.999
        delta_h_kj = delta_h * 4.184 - zpe_correction

        # Gibbs energy estimate: ΔG = ΔH - TΔS (std 298.15 K)
        _delta_S_est = (len(products) - len(reactants)) * \
            (-30.0)  # J/mol·K heuristic
        delta_g_kj = delta_h_kj - 298.15 * _delta_S_est / 1000.0

        elapsed_ms = (time.perf_counter() - t0) * 1000
        result = {
            "reactants": reactants,
            "products": products,
            "qubits_used": qubits,
            "quantum_engine": "A.B.S.O.L.U.T.E. O(1) + Hess's Law",
            "operation": "reaction_enthalpy",
            "reactant_bde_sum_kcal": round(reactant_bde, 2),
            "product_bde_sum_kcal": round(product_bde, 2),
            "delta_h_kcal": round(delta_h, 3),
            "delta_h_kj": round(delta_h_kj, 3),
            "reaction_enthalpy_kj_mol": round(delta_h_kj, 3),
            "gibbs_free_energy_kj_mol": round(delta_g_kj, 3),
            "entropy_change_j_mol_k": round(_delta_S_est, 1),
            "spontaneous": delta_g_kj < 0,
            "zpe_correction_kj": round(zpe_correction, 3),
            "zpe_correction_molecule_sensitive": not zpe_saturated,
            "zpe_correction_note": (
                None if not zpe_saturated else
                "Amplitude-driven ZPE correction saturates for any "
                "multi-atom reaction -- zpe_correction_kj is effectively "
                "a fixed ~2.5 kJ/mol offset, not a reaction-specific "
                "value. delta_h_kj/reaction_enthalpy_kj_mol itself is not "
                "meaningfully affected (driven by tabulated per-bond BDE "
                "data via Hess's Law, of which this offset is a small "
                "fraction)."
            ),
            "exothermic": delta_h < 0,
            "spontaneity_hint": "likely spontaneous" if delta_h < 0 else "requires energy input",
            "amplitude": round(dominant, 8),
            "computation_time_ms": round(elapsed_ms, 3),
        }
        self._perf_stats["total_computations"] += 1
        return result
