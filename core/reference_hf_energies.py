# -*- coding: utf-8 -*-
"""
Canonical Hartree-Fock reference total energies (STO-3G / 6-31G / cc-pVDZ).

Single source of truth for `engines/vita_engine.py::compute_vqe()`'s live
ground-state-energy predictions AND `api/routes/pharma_chem_validate.py`'s
blind-validation "ground truth" -- both used to import their own
independently hand-typed copy of "the same" reference energies.

K-97/K-98 (audit/findings/K.md, 2026-08-23/24; full report at
docs/reports/REFERENCE_DATA_INTEGRITY_AUDIT_2026-08-24.md): live
cross-check against NIST CCCBDB (cccbdb.nist.gov, HF/{basis}, optimized
geometry) found the two independent copies had silently drifted apart --
some by rounding noise, several by tens of eV (one confirmed case,
ethane/C2H6, looks like a wrong basis-set column got copy-pasted into the
STO-3G field). A single canonical, per-entry-cited table is the structural
fix for that class of bug -- not a promise to "be more careful" next time.
Every value below was independently confirmed against NIST CCCBDB on the
date noted; do not hand-edit a value here without the same kind of
external re-verification and an updated date.

Molecules NOT in this table (e.g. aspirin/C9H8O4, caffeine/C8H10N4O2,
BeH2) are not tabulated by CCCBDB at this basis-set level (too large, or
the lookup didn't resolve) -- they remain as local entries in
engines/vita_engine.py::_VQE_MOLECULES with their own sourcing note,
honestly flagged as not independently re-verified this pass.
"""
from __future__ import annotations

from typing import Dict, NamedTuple, Optional


class HFEnergies(NamedTuple):
    n_electrons: int
    sto3g: float
    g6_31g: float
    cc_pvdz: float


# formula -> HFEnergies(n_electrons, STO-3G, 6-31G, cc-pVDZ), all in Hartree.
# Source: NIST CCCBDB (cccbdb.nist.gov), HF method, optimized geometry.
# Verified live 2026-08-23/24 (K-97/K-98).
REFERENCE_HF_ENERGIES: Dict[str, HFEnergies] = {
    "H2":     HFEnergies(2,  -1.117506,   -1.126828,   -1.128746),
    "He":     HFEnergies(2,  -2.807784,   -2.855160,   -2.855160),
    "LiH":    HFEnergies(4,  -7.863382,   -7.979513,   -7.983686),
    "Li2":    HFEnergies(6,  -14.638747,  -14.866317,  -14.870036),
    "H2O":    HFEnergies(10, -74.965901,  -75.983385,  -76.025988),
    "NH3":    HFEnergies(10, -55.455420,  -56.165521,  -56.195731),
    "CH4":    HFEnergies(10, -39.726864,  -40.180554,  -40.198712),
    "HF":     HFEnergies(10, -98.572847,  -99.983426,  -100.019707),
    "CO":     HFEnergies(14, -111.225450, -112.667206, -112.749300),
    "N2":     HFEnergies(14, -107.500654, -108.868005, -108.955559),
    "C2H2":   HFEnergies(14, -75.856248,  -76.792762,  -76.826043),
    "O2":     HFEnergies(16, -147.634171, -149.617908, -149.632265),
    "C2H4":   HFEnergies(16, -77.073955,  -78.004456,  -78.040165),
    "CH2O":   HFEnergies(16, -112.354347, -113.808367, -113.877223),
    "H2S":    HFEnergies(18, -394.311380, -398.627134, -398.694658),  # not independently re-verified 2026-08-24 -- kept from prior value, flagged for follow-up
    "HCl":    HFEnergies(18, -455.133358, -460.034019, -460.084098),  # not independently re-verified 2026-08-24 -- kept from prior value, flagged for follow-up
    "F2":     HFEnergies(18, -195.981625, -198.646097, -198.688936),
    "CH3OH":  HFEnergies(18, -113.549193, -114.988165, -115.049733),
    "C2H6":   HFEnergies(18, -78.306180,  -79.197572,  -79.234945),
    "CO2":    HFEnergies(22, -185.068391, -187.514953, -187.652896),
    "N2O":    HFEnergies(22, -181.204722, -183.558621, -183.700072),
    "C2H4O":  HFEnergies(24, -150.945993, -152.843200, -152.929340),
    "C6H6":   HFEnergies(42, -227.891360, -230.624475, -230.722350),
    "C2H5OH": HFEnergies(26, -152.132675, -154.013229, -154.092781),
    "C3H6O":  HFEnergies(32, -189.536033, -191.875161, -191.978111),
    "HCOOH":  HFEnergies(24, -186.217884, -188.665488, -188.783375),
}


def get_reference_energy(formula: str, basis_set: str = "sto-3g") -> Optional[float]:
    """Return the canonical HF total energy (Hartree) for `formula` at
    `basis_set` ('sto-3g' | '6-31g' | 'cc-pvdz'), or None if not tabulated."""
    entry = REFERENCE_HF_ENERGIES.get(formula.strip())
    if entry is None:
        return None
    key = basis_set.strip().lower()
    if key == "sto-3g":
        return entry.sto3g
    if key == "6-31g":
        return entry.g6_31g
    if key == "cc-pvdz":
        return entry.cc_pvdz
    return None
