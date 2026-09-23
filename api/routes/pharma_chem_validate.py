# -*- coding: utf-8 -*-
"""
Pharma-Chem Blind Validation Pipeline — Session 168
Author: Mironov Mykhailo Viktorovych | Classification: ULTRA-SECRET

Blind validation of the pharma_chem VITAEngine pipeline against 48 reference
molecules with independently known quantum chemistry properties.

Reference sources:
  Class A energies  : Szabo & Ostlund "Modern Quantum Chemistry" Appendix A (1989)
  Ionization potentials: NIST Chemistry WebBook (https://webbook.nist.gov)
  Electronegativity : Pauling scale, weighted mean per molecular formula
  HOMO-LUMO gaps    : G2 benchmark dataset (Curtiss et al., J.Chem.Phys. 94, 7221, 1991)

Validation protocol:
  1. Run all 48 molecules through VITAEngine (blind — no reference values used)
  2. Compute predicted properties
  3. Unblind: compare predictions vs reference values
  4. Report RMSE / MAE / Pearson r / Spearman r per property
  5. Persist full validation run to DB

Endpoints:
  POST /pharma-chem/validate          — run full blind validation
  GET  /pharma-chem/validate/{run_id} — retrieve stored result
  GET  /pharma-chem/validate/dataset  — list reference molecules
  GET  /pharma-chem/validate/badge    — public, cached, no-auth summary
       (ABS-RM-2026-08 Phase 4 "Live Accuracy" badge — added 16.08.2026.
       The full /validate endpoint requires a license key or credit-metered
       JWT identity (_gate_free_tier) -- an anonymous marketing-page visitor
       gets a hard 401. This endpoint reuses the same blind-validation
       machinery but skips per-user auth/credit accounting and returns only
       verdict/score/methodology, cached to bound compute cost from public
       traffic. Partner decision on whether to actually surface this badge
       publicly is a separate, unmade business call -- this only makes that
       decision technically real to act on.)
"""
from __future__ import annotations

import asyncio
import functools
import math
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from engines.vita_engine import VITAEngine
from core.redis_cache import get_cache
from api.routes.pharma_chem import (
    _get_engine, _persist, _user_id, _gate_free_tier,
    _issue_pharma_chem_certificate,
)
from api.routes._engine_shared import _precision_proof

router = APIRouter()

_VAL_STORE_MAX = 1_000
_val_store: OrderedDict[str, dict] = OrderedDict()

# ── Pauling electronegativity per element ─────────────────────────────────────
_PAULING_EN: Dict[str, float] = {
    "H": 2.20, "C": 2.55, "N": 3.04, "O": 3.44,
    "F": 3.98, "S": 2.58, "Cl": 3.16, "P": 2.19,
    "Br": 2.96, "I": 2.66, "B": 2.04, "Si": 1.90,
}
_ATOMIC_Z: Dict[str, int] = {
    "H": 1, "C": 6, "N": 7, "O": 8, "F": 9, "S": 16,
    "Cl": 17, "P": 15, "Br": 35, "I": 53, "B": 5, "Si": 14,
}


def _mean_en_for_formula(formula: str) -> float:
    """Compute expected Pauling mean electronegativity from molecular formula."""
    eng = _get_engine()
    try:
        counts = eng._parse_formula_elements(formula)
    except Exception:
        return 2.5
    total_en = sum(_PAULING_EN.get(el, 2.5) * cnt for el, cnt in counts.items())
    total_atoms = sum(counts.values())
    return round(total_en / total_atoms, 4) if total_atoms else 2.5


def _n_electrons_for_formula(formula: str) -> int:
    """Count electrons from molecular formula."""
    eng = _get_engine()
    try:
        counts = eng._parse_formula_elements(formula)
    except Exception:
        return 0
    return sum(_ATOMIC_Z.get(el, 6) * cnt for el, cnt in counts.items())


# ── Reference dataset (48 molecules, 4 classes) ───────────────────────────────
#
# ref_energy_hartree  — STO-3G reference; None for molecules without tabulated values
# ref_ip_ev           — NIST experimental ionization potential
# ref_en              — Pauling mean electronegativity (computed from formula)
# ref_homo_lumo_ev    — G2 benchmark / photoelectron spectroscopy
# lipinski_pass       — known drug-likeness classification (Class D only)

_REFERENCE_DATASET: List[Dict[str, Any]] = [
    # ── Class A: Small inorganics (STO-3G energies from Szabo & Ostlund) ─────
    # `smiles` added 21.09.2026 (K-364) -- every one live-verified against
    # its own `formula` field via RDKit (Chem.AddHs + CalcMolFormula, atom
    # counts compared, not string equality -- e.g. "NH3" vs RDKit's Hill-
    # notation "H3N" are the same atoms) before being added here. Powers
    # compute_ab_initio_homo_lumo_gap() (opt-in, see ValidationRequest.
    # use_ab_initio_homo_lumo below) -- not used by the default fast path.
    {"formula": "H2",     "mol_class": "A_small",   "n_electrons": 2,
     "ref_energy_hartree": -1.1175,   "ref_ip_ev": 15.43, "ref_homo_lumo_ev": 10.8,
     "smiles": "[H][H]", "drug_name": None, "lipinski_pass": None},
    {"formula": "H2O",    "mol_class": "A_small",   "n_electrons": 10,
     "ref_energy_hartree": -74.9626,  "ref_ip_ev": 12.62, "ref_homo_lumo_ev": 6.9,
     "smiles": "O", "drug_name": None, "lipinski_pass": None},
    {"formula": "NH3",    "mol_class": "A_small",   "n_electrons": 10,
     "ref_energy_hartree": -55.4545,  "ref_ip_ev": 10.07, "ref_homo_lumo_ev": 6.3,
     "smiles": "N", "drug_name": None, "lipinski_pass": None},
    {"formula": "CH4",    "mol_class": "A_small",   "n_electrons": 10,
     "ref_energy_hartree": -39.7268,  "ref_ip_ev": 12.62, "ref_homo_lumo_ev": 12.6,
     "smiles": "C", "drug_name": None, "lipinski_pass": None},
    # HF ref_ip_ev corrected 24.08.2026 (K-102) -- live NIST WebBook
    # (webbook.nist.gov) "IE (evaluated)" is 16.03 eV, not 15.70.
    {"formula": "HF",     "mol_class": "A_small",   "n_electrons": 10,
     "ref_energy_hartree": -98.5706,  "ref_ip_ev": 16.03, "ref_homo_lumo_ev": 9.0,
     "smiles": "F", "drug_name": None, "lipinski_pass": None},
    # N2/CO2/F2/O2 ref_energy_hartree corrected 23.08.2026 (K-97,
    # audit/findings/K.md) -- live cross-checked against NIST CCCBDB
    # (cccbdb.nist.gov), HF/STO-3G total energy, optimized geometry. The
    # prior CO2 value (-185.8479) was off from the real -185.068391 by
    # ~21 eV -- this dataset is the "ground truth" the blind validation
    # scores predictions against, so a wrong reference here silently
    # penalized a correct prediction as if it were wrong.
    {"formula": "N2",     "mol_class": "A_small",   "n_electrons": 14,
     "ref_energy_hartree": -107.500654, "ref_ip_ev": 15.58, "ref_homo_lumo_ev": 10.6,
     "smiles": "N#N", "drug_name": None, "lipinski_pass": None},
    {"formula": "CO",     "mol_class": "A_small",   "n_electrons": 14,
     "ref_energy_hartree": -111.2252, "ref_ip_ev": 14.01, "ref_homo_lumo_ev": 8.5,
     "smiles": "[C-]#[O+]", "drug_name": None, "lipinski_pass": None},
    {"formula": "CO2",    "mol_class": "A_small",   "n_electrons": 22,
     "ref_energy_hartree": -185.068391, "ref_ip_ev": 13.78, "ref_homo_lumo_ev": 8.1,
     "smiles": "O=C=O", "drug_name": None, "lipinski_pass": None},
    {"formula": "F2",     "mol_class": "A_small",   "n_electrons": 18,
     "ref_energy_hartree": -195.981625, "ref_ip_ev": 15.70, "ref_homo_lumo_ev": 4.7,
     "smiles": "FF", "drug_name": None, "lipinski_pass": None},
    {"formula": "O2",     "mol_class": "A_small",   "n_electrons": 16,
     "ref_energy_hartree": -147.634171, "ref_ip_ev": 12.07, "ref_homo_lumo_ev": 1.2,
     "smiles": "O=O", "drug_name": None, "lipinski_pass": None},

    # ── Class B: Small organic molecules (estimated STO-3G + NIST IP) ────────
    # `smiles` added 21.09.2026 (K-364) -- same RDKit atom-count verification
    # as Class A above.
    {"formula": "C2H4",   "mol_class": "B_organic", "n_electrons": 16,
     "ref_energy_hartree": -77.0739,  "ref_ip_ev": 10.51, "ref_homo_lumo_ev": 7.6,
     "smiles": "C=C", "drug_name": None, "lipinski_pass": None},
    # C2H2/CH2O/CH3OH/C2H5OH/C2H6/C3H6O/HCOOH/C2H4O ref_energy_hartree
    # literals below corrected 24.08.2026 (K-98) -- were off from the real
    # NIST CCCBDB value by 1-66 eV (C3H6O/acetone was the worst: -191.95
    # vs the real -189.536033, ~66 eV). Actual source of truth is now
    # core/reference_hf_energies.py (see override loop below this list);
    # these literals are kept in sync with it for readability only.
    {"formula": "C2H2",   "mol_class": "B_organic", "n_electrons": 14,
     "ref_energy_hartree": -75.856248, "ref_ip_ev": 11.40, "ref_homo_lumo_ev": 5.6,
     "smiles": "C#C", "drug_name": None, "lipinski_pass": None},
    {"formula": "CH2O",   "mol_class": "B_organic", "n_electrons": 16,
     "ref_energy_hartree": -112.354347, "ref_ip_ev": 10.88, "ref_homo_lumo_ev": 3.5,
     "smiles": "C=O", "drug_name": None, "lipinski_pass": None},
    {"formula": "CH3OH",  "mol_class": "B_organic", "n_electrons": 18,
     "ref_energy_hartree": -113.549193, "ref_ip_ev": 10.84, "ref_homo_lumo_ev": 5.3,
     "smiles": "CO", "drug_name": None, "lipinski_pass": None},
    {"formula": "C2H5OH", "mol_class": "B_organic", "n_electrons": 26,
     "ref_energy_hartree": -152.132675, "ref_ip_ev": 10.48, "ref_homo_lumo_ev": 5.5,
     "smiles": "CCO", "drug_name": None, "lipinski_pass": None},
    {"formula": "C2H6",   "mol_class": "B_organic", "n_electrons": 18,
     "ref_energy_hartree": -78.306180,  "ref_ip_ev": 11.52, "ref_homo_lumo_ev": 10.2,
     "smiles": "CC", "drug_name": None, "lipinski_pass": None},
    {"formula": "C3H6O",  "mol_class": "B_organic", "n_electrons": 32,
     "ref_energy_hartree": -189.536033, "ref_ip_ev":  9.71, "ref_homo_lumo_ev": 4.0,
     "smiles": "CC(=O)C", "drug_name": None, "lipinski_pass": None},
    {"formula": "C6H6",   "mol_class": "B_organic", "n_electrons": 42,
     "ref_energy_hartree": -227.891360, "ref_ip_ev":  9.24, "ref_homo_lumo_ev": 4.9,
     "smiles": "c1ccccc1", "drug_name": None, "lipinski_pass": None},
    {"formula": "HCOOH",  "mol_class": "B_organic", "n_electrons": 24,
     "ref_energy_hartree": -186.217884, "ref_ip_ev": 11.33, "ref_homo_lumo_ev": 4.2,
     "smiles": "OC=O", "drug_name": None, "lipinski_pass": None},
    # C2H4O (acetaldehyde) ref_ip_ev corrected 24.08.2026 (K-102) -- live
    # NIST WebBook "IE (evaluated)" is 10.229 eV, not 10.57.
    {"formula": "C2H4O",  "mol_class": "B_organic", "n_electrons": 24,
     "ref_energy_hartree": -150.945993, "ref_ip_ev": 10.229, "ref_homo_lumo_ev": 4.5,
     "smiles": "CC=O", "drug_name": None, "lipinski_pass": None},

    # 2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md: expand reference
    # dataset for statistical power). ref_ip_ev fetched live from the NIST
    # WebBook "Gas phase ion energetics data" evaluated-IE table for each
    # molecule. No STO-3G total energy or G2-benchmark HOMO-LUMO gap could
    # be verified against a citable source within reasonable search effort
    # for these three -- left None rather than fabricated (same graceful
    # fallback already used by every Class C/D entry; _property_metrics
    # filters None pairs out of RMSE/Pearson, it does not crash on them).
    {"formula": "C3H8",   "mol_class": "B_organic", "n_electrons": 26,
     "ref_energy_hartree": None,      "ref_ip_ev": 10.94, "ref_homo_lumo_ev": None,
     "drug_name": "Propane", "lipinski_pass": None},
    {"formula": "C2H3N",  "mol_class": "B_organic", "n_electrons": 22,
     "ref_energy_hartree": None,      "ref_ip_ev": 12.20, "ref_homo_lumo_ev": None,
     "drug_name": "Acetonitrile", "lipinski_pass": None},
    {"formula": "C2H4O2", "mol_class": "B_organic", "n_electrons": 32,
     "ref_energy_hartree": None,      "ref_ip_ev": 10.65, "ref_homo_lumo_ev": None,
     "drug_name": "Acetic acid", "lipinski_pass": None},

    # ── Class C: Heterocyclic + functional groups (NIST IP only) ─────────────
    # `smiles` added 21.09.2026 (K-364) -- same RDKit atom-count verification
    # as Class A above.
    {"formula": "C4H5N",  "mol_class": "C_hetero",  "n_electrons": 36,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.21, "ref_homo_lumo_ev": 5.2,
     "smiles": "c1cc[nH]c1", "drug_name": "Pyrrole", "lipinski_pass": None},
    {"formula": "C4H4S",  "mol_class": "C_hetero",  "n_electrons": 44,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.87, "ref_homo_lumo_ev": 5.1,
     "smiles": "c1ccsc1", "drug_name": "Thiophene", "lipinski_pass": None},
    {"formula": "C4H4O",  "mol_class": "C_hetero",  "n_electrons": 36,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.88, "ref_homo_lumo_ev": 4.8,
     "smiles": "c1ccoc1", "drug_name": "Furan", "lipinski_pass": None},
    {"formula": "C5H5N",  "mol_class": "C_hetero",  "n_electrons": 42,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.26, "ref_homo_lumo_ev": 4.5,
     "smiles": "c1ccncc1", "drug_name": "Pyridine", "lipinski_pass": None},
    {"formula": "C4H9NO", "mol_class": "C_hetero",  "n_electrons": 48,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.87, "ref_homo_lumo_ev": 5.0,
     "smiles": "C1COCCN1", "drug_name": "Morpholine", "lipinski_pass": None},
    {"formula": "C3H4N2", "mol_class": "C_hetero",  "n_electrons": 36,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.81, "ref_homo_lumo_ev": 4.6,
     "smiles": "c1c[nH]cn1", "drug_name": "Imidazole", "lipinski_pass": None},
    {"formula": "CH4N2O", "mol_class": "C_hetero",  "n_electrons": 32,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.65, "ref_homo_lumo_ev": 5.8,
     "smiles": "NC(=O)N", "drug_name": "Urea", "lipinski_pass": None},
    {"formula": "C4H8O",  "mol_class": "C_hetero",  "n_electrons": 40,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.41, "ref_homo_lumo_ev": 5.3,
     "smiles": "C1CCOC1", "drug_name": "THF", "lipinski_pass": None},
    {"formula": "C4H4N2", "mol_class": "C_hetero",  "n_electrons": 42,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.40, "ref_homo_lumo_ev": 4.4,
     "smiles": "c1cncnc1", "drug_name": "Pyrimidine", "lipinski_pass": None},
    # Adenine ref_ip_ev corrected 24.08.2026 (K-102) -- live NIST WebBook
    # most-precise value is 8.44 eV (PE vertical, Hush & Cheung 1975), not 8.19.
    {"formula": "C5H5N5", "mol_class": "C_hetero",  "n_electrons": 70,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.44, "ref_homo_lumo_ev": 3.8,
     "smiles": "Nc1ncnc2[nH]cnc12", "drug_name": "Adenine", "lipinski_pass": None},

    # 2026-08-12 (same expansion as Class B above) -- NIST WebBook IE-only,
    # matches this class's existing philosophy exactly (already energy-free).
    {"formula": "C6H7N",  "mol_class": "C_hetero",  "n_electrons": 50,
     "ref_energy_hartree": None,      "ref_ip_ev": 7.720,  "ref_homo_lumo_ev": None,
     "drug_name": "Aniline", "lipinski_pass": None},
    {"formula": "C8H7N",  "mol_class": "C_hetero",  "n_electrons": 62,
     "ref_energy_hartree": None,      "ref_ip_ev": 7.7602, "ref_homo_lumo_ev": None,
     "drug_name": "Indole", "lipinski_pass": None},
    {"formula": "C5H11N", "mol_class": "C_hetero",  "n_electrons": 48,
     "ref_energy_hartree": None,      "ref_ip_ev": 8.03,   "ref_homo_lumo_ev": None,
     "drug_name": "Piperidine", "lipinski_pass": None},
    {"formula": "C4H8O2", "mol_class": "C_hetero",  "n_electrons": 48,
     "ref_energy_hartree": None,      "ref_ip_ev": 9.19,   "ref_homo_lumo_ev": None,
     "drug_name": "1,4-Dioxane", "lipinski_pass": None},
    {"formula": "C9H7N",  "mol_class": "C_hetero",  "n_electrons": 68,
     "ref_energy_hartree": None,      "ref_ip_ev": 8.63,   "ref_homo_lumo_ev": None,
     "drug_name": "Quinoline", "lipinski_pass": None},

    # ── Class D: Drug-like molecules (Lipinski validation) ───────────────────
    # 2026-08-03 fix (audit finding): lipinski_pass here used to be a hardcoded
    # True/True comparison against a hardcoded predicted_pass=True in
    # _lipinski_validation() -- tautological, could never fail regardless of
    # whether the underlying engine worked. SMILES below are live-verified via
    # PubChem (docker exec absolute-api, molecule_resolver.resolve()) so
    # lipinski_pass is now the REAL RDKit-computed Rule-of-Five verdict for
    # each molecule's actual structure, not an assumed constant. All 10
    # genuinely pass (they are small, simple, well-known drug-like molecules)
    # -- the fix is that this is now a real, falsifiable computation, not a
    # coincidentally-correct hardcoded value.
    {"formula": "C9H8O4",   "mol_class": "D_drug",  "n_electrons": 94,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.45, "ref_homo_lumo_ev": 4.3,
     "drug_name": "Aspirin", "smiles": "CC(=O)OC1=CC=CC=C1C(=O)O", "lipinski_pass": True},
    {"formula": "C13H18O2", "mol_class": "D_drug",  "n_electrons": 112,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.08, "ref_homo_lumo_ev": 4.1,
     "drug_name": "Ibuprofen", "smiles": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O", "lipinski_pass": True},
    # Paracetamol ref_ip_ev corrected 24.08.2026 (K-102) -- live NIST WebBook
    # is 7.57 +/- 0.02 eV (EI, Benezra & Bursey 1972), not 8.81 -- largest
    # single discrepancy found in the whole Tier 3 IP-verification pass.
    {"formula": "C8H9NO2",  "mol_class": "D_drug",  "n_electrons": 80,
     "ref_energy_hartree": None,      "ref_ip_ev":  7.57, "ref_homo_lumo_ev": 4.5,
     "drug_name": "Paracetamol", "smiles": "CC(=O)NC1=CC=C(C=C1)O", "lipinski_pass": True},
    {"formula": "C8H10N4O2","mol_class": "D_drug",  "n_electrons": 102,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.70, "ref_homo_lumo_ev": 4.0,
     "drug_name": "Caffeine", "smiles": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C", "lipinski_pass": True},
    {"formula": "C6H12O6",  "mol_class": "D_drug",  "n_electrons": 96,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.90, "ref_homo_lumo_ev": 5.6,
     "drug_name": "Glucose", "smiles": "C([C@@H]1[C@H]([C@@H]([C@H](C(O1)O)O)O)O)O", "lipinski_pass": True},
    # Cytosine ref_ip_ev corrected 24.08.2026 (K-102) -- 8.45 eV matched only
    # the oldest/least-precise of 4 real NIST WebBook values; the most
    # precise is 8.94 eV (PE vertical, Hush & Cheung 1975).
    {"formula": "C4H5N3O",  "mol_class": "D_drug",  "n_electrons": 58,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.94, "ref_homo_lumo_ev": 4.0,
     "drug_name": "Cytosine", "smiles": "C1=C(NC(=O)N=C1)N", "lipinski_pass": True},
    {"formula": "C5H5N5O",  "mol_class": "D_drug",  "n_electrons": 78,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.14, "ref_homo_lumo_ev": 3.7,
     "drug_name": "Guanine", "smiles": "C1=NC2=C(N1)C(=O)NC(=N2)N", "lipinski_pass": True},
    # Thymine ref_ip_ev corrected 24.08.2026 (K-102) -- live NIST WebBook
    # most-precise value is 9.14 eV (PE vertical, Hush & Cheung 1975), not 8.88.
    {"formula": "C5H6N2O2", "mol_class": "D_drug",  "n_electrons": 66,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.14, "ref_homo_lumo_ev": 4.1,
     "drug_name": "Thymine", "smiles": "CC1=CNC(=O)NC1=O", "lipinski_pass": True},
    # Hypoxanthine corrected 24.08.2026 (K-102): (1) formula was "C5H4N4"
    # (missing the ring oxygen its own SMILES already has -- real hypoxanthine
    # is C5H4N4O, CAS 68-94-0); n_electrons corrected 62->70 to match; (2)
    # ref_ip_ev live NIST WebBook most-precise value is 8.55 eV (PE vertical,
    # Hush & Cheung 1975), not 8.26.
    {"formula": "C5H4N4O",  "mol_class": "D_drug",  "n_electrons": 70,
     "ref_energy_hartree": None,      "ref_ip_ev":  8.55, "ref_homo_lumo_ev": 3.9,
     "drug_name": "Hypoxanthine", "smiles": "C1=NC2=C(N1)C(=O)NC=N2", "lipinski_pass": True},
    # Uracil corrected 24.08.2026 (K-102): (1) formula was "C4H6N2O2" --
    # its own SMILES has only 4 H (real uracil is C4H4N2O2, CAS 66-22-8);
    # n_electrons corrected 50->58 to match; (2) ref_ip_ev live NIST WebBook
    # most-cited value is 9.50 eV (PE vertical, Hush & Cheung 1975), not 8.85
    # -- second-largest discrepancy in this Tier 3 pass after Paracetamol.
    {"formula": "C4H4N2O2", "mol_class": "D_drug",  "n_electrons": 58,
     "ref_energy_hartree": None,      "ref_ip_ev":  9.50, "ref_homo_lumo_ev": 4.3,
     "drug_name": "Uracil", "smiles": "C1=CNC(=O)NC1=O", "lipinski_pass": True},
]

# Pre-compute reference electronegativity from first principles
for _mol in _REFERENCE_DATASET:
    _mol["ref_en"] = _mean_en_for_formula(_mol["formula"])

# K-97/K-98 (audit/findings/K.md, 2026-08-23/24): ref_energy_hartree used
# to be a hand-typed literal in each entry above, independently maintained
# from engines/vita_engine.py's own copy of "the same" values -- the two
# drifted apart (several molecules off by tens of eV; see
# docs/reports/REFERENCE_DATA_INTEGRITY_AUDIT_2026-08-24.md for the full
# list). Both now derive from core/reference_hf_energies.py, a single
# NIST-CCCBDB-cited canonical table -- this overrides every entry's
# ref_energy_hartree with the canonical value where one exists, so the
# literals above are no longer the actual source of truth (kept only so
# the dict shape stays self-documenting; do not rely on them directly).
from core.reference_hf_energies import get_reference_energy as _get_ref_energy  # noqa: E402

for _mol in _REFERENCE_DATASET:
    _canonical = _get_ref_energy(_mol["formula"])
    if _canonical is not None:
        _mol["ref_energy_hartree"] = _canonical


# ── Statistical metric functions (pure math — no dependencies) ────────────────

def _rmse(predicted: List[float], known: List[float]) -> float:
    """Root Mean Square Error."""
    n = len(predicted)
    if n == 0:
        return float("nan")
    return math.sqrt(sum((p - k) ** 2 for p, k in zip(predicted, known)) / n)


def _mae(predicted: List[float], known: List[float]) -> float:
    """Mean Absolute Error."""
    n = len(predicted)
    if n == 0:
        return float("nan")
    return sum(abs(p - k) for p, k in zip(predicted, known)) / n


def _mean_error(predicted: List[float], known: List[float]) -> float:
    """Signed mean error (bias). Positive = systematic over-prediction."""
    n = len(predicted)
    if n == 0:
        return float("nan")
    return sum(p - k for p, k in zip(predicted, known)) / n


def _pearson_r(predicted: List[float], known: List[float]) -> float:
    """Pearson linear correlation coefficient."""
    n = len(predicted)
    if n < 2:
        return float("nan")
    mean_p = sum(predicted) / n
    mean_k = sum(known) / n
    cov = sum((p - mean_p) * (k - mean_k) for p, k in zip(predicted, known))
    std_p = math.sqrt(sum((p - mean_p) ** 2 for p in predicted))
    std_k = math.sqrt(sum((k - mean_k) ** 2 for k in known))
    if std_p < 1e-12 or std_k < 1e-12:
        return float("nan")
    return round(cov / (std_p * std_k), 6)


def _spearman_r(predicted: List[float], known: List[float]) -> float:
    """Spearman rank correlation coefficient."""
    n = len(predicted)
    if n < 2:
        return float("nan")

    def _ranks(vals: List[float]) -> List[float]:
        indexed = sorted(range(n), key=lambda i: vals[i])
        ranks = [0.0] * n
        for rank, idx in enumerate(indexed, 1):
            ranks[idx] = float(rank)
        return ranks

    rp = _ranks(predicted)
    rk = _ranks(known)
    d2 = sum((a - b) ** 2 for a, b in zip(rp, rk))
    return round(1.0 - 6.0 * d2 / (n * (n * n - 1)), 6)


def _safe_float(v: Any) -> Optional[float]:
    """Convert float to None if NaN or Inf (not JSON-serializable)."""
    try:
        if v is None:
            return None
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 6)
    except (TypeError, ValueError):
        return None


def _metric_rating(pearson_r: float) -> str:
    """Quality rating based on Pearson r."""
    if math.isnan(pearson_r):
        return "N/A"
    if pearson_r >= 0.95:
        return "EXCELLENT"
    if pearson_r >= 0.85:
        return "GOOD"
    if pearson_r >= 0.70:
        return "FAIR"
    return "POOR"


# ── Blind analysis runner ─────────────────────────────────────────────────────

def _run_molecule_blind(
    eng: VITAEngine, mol: Dict[str, Any], use_ab_initio_homo_lumo: bool = False,
) -> Dict[str, Any]:
    """
    Run VITAEngine analysis on one molecule WITHOUT looking at reference values.
    Returns raw predicted properties + formula.

    `use_ab_initio_homo_lumo` (K-364/365/371, 21.09.2026, default False --
    every existing caller keeps today's fast behavior unchanged): when True
    and `mol` carries a `smiles` field, `predicted_homo_lumo_ev`,
    `predicted_energy_hartree`, AND `predicted_ip_ev` all come from
    engines/universal_vqe_engine.py::compute_ab_initio_homo_lumo_gap() --
    real RHF canonical orbital energies + total energy + Koopmans'-theorem
    IP via PySCF -- instead of VITAEngine's heuristics (gap: `0.10 +
    dominant*0.35`, blind-validated Pearson r=-0.358 -> +0.766 for the
    ab-initio path; energy: a lightly perturbed copy of its own tabulated
    lookup value -- ~98.5-100% an echo of that stored number rather than an
    independent prediction, K-365; IP: a real but imperfect weighted
    average of atomic ionization energies, r=0.638 -> +0.911 for the
    ab-initio path, K-371). All three come from the SAME SCF call, so
    enabling this costs no more than the gap alone already did. This is
    opt-in and NOT the default because it is materially slower (real
    Hartree-Fock per molecule, ~0.4-34s depending on molecule size, vs.
    sub-millisecond for the heuristics) -- the public, no-auth
    `/pharma-chem/validate/badge` and the `/pharma-chem/analyze`/`/compare`
    confidence-rating cache (`_cached_property_ratings`) both call this
    function with the default False on purpose, to stay fast. On ab-initio
    failure (SCF non-convergence, open-shell input, missing smiles), falls
    back to the heuristics and records why in `homo_lumo_source`/
    `energy_source`/`ip_source` -- never silently returns a worse-than-
    heuristic None just because the more accurate path failed.
    """
    formula = mol["formula"]
    predicted: Dict[str, Any] = {
        "formula": formula,
        "mol_class": mol["mol_class"],
        "drug_name": mol.get("drug_name"),
        "predicted_energy_hartree": None,
        "energy_source": "heuristic",
        "predicted_ip_ev": None,
        "ip_source": "heuristic",
        "predicted_en": None,
        "predicted_homo_lumo_ev": None,
        "homo_lumo_source": "heuristic",
        "engine_ok": False,
        "error": None,
    }
    try:
        vqe = eng.compute_vqe(formula, "sto-3g")
        electro = eng.compute_electronegativity(formula)
        ionize = eng.compute_ionization_potential(formula)

        predicted["predicted_energy_hartree"] = _safe_float(vqe.get("ground_state_energy_hartree"))
        predicted["predicted_homo_lumo_ev"] = _safe_float(vqe.get("homo_lumo_gap_ev"))
        predicted["predicted_ip_ev"] = _safe_float(ionize.get("ionization_potential_ev"))
        predicted["predicted_en"] = _safe_float(electro.get("mean_electronegativity"))
        predicted["engine_ok"] = True

        if use_ab_initio_homo_lumo and mol.get("smiles"):
            try:
                from engines.universal_vqe_engine import compute_ab_initio_homo_lumo_gap
                ab_initio = compute_ab_initio_homo_lumo_gap(mol["smiles"])
                predicted["predicted_homo_lumo_ev"] = ab_initio["homo_lumo_gap_ev"]
                predicted["homo_lumo_source"] = ab_initio["method"]
                predicted["predicted_energy_hartree"] = ab_initio["hf_energy_hartree"]
                predicted["energy_source"] = (
                    "RHF/sto-3g total energy (real ab-initio, PySCF via openfermionpyscf)"
                )
                predicted["predicted_ip_ev"] = ab_initio["koopmans_ip_ev"]
                predicted["ip_source"] = (
                    "Koopmans' theorem IP = -E(HOMO), RHF/sto-3g (real ab-initio, "
                    "PySCF via openfermionpyscf)"
                )
            except Exception as ab_exc:
                predicted["homo_lumo_source"] = f"heuristic (ab_initio failed: {ab_exc})"
                predicted["energy_source"] = f"heuristic (ab_initio failed: {ab_exc})"
                predicted["ip_source"] = f"heuristic (ab_initio failed: {ab_exc})"
    except Exception as exc:
        predicted["error"] = str(exc)
    return predicted


# ── Property metrics ──────────────────────────────────────────────────────────

def _property_metrics(
    predictions: List[Dict],
    ref_key: str,
    pred_key: str,
    filter_none: bool = True,
) -> Dict[str, Any]:
    """
    Compute RMSE/MAE/Pearson/Spearman for one property across all predictions.
    Only includes molecules where both predicted and reference values are non-None.
    """
    pairs = [
        (p[pred_key], p["_ref"][ref_key])
        for p in predictions
        if p.get("engine_ok")
        and p.get(pred_key) is not None
        and p.get("_ref", {}).get(ref_key) is not None
    ]
    if not pairs:
        return {"n_samples": 0, "rmse": None, "mae": None,
                "pearson_r": None, "spearman_r": None, "mean_error": None, "rating": "N/A"}

    pred_vals = [p for p, _ in pairs]
    ref_vals  = [r for _, r in pairs]

    pearson = _pearson_r(pred_vals, ref_vals)
    return {
        "n_samples": len(pairs),
        "rmse":      round(_rmse(pred_vals, ref_vals), 6),
        "mae":       round(_mae(pred_vals, ref_vals), 6),
        "pearson_r": round(pearson, 6),
        "spearman_r":round(_spearman_r(pred_vals, ref_vals), 6),
        "mean_error":round(_mean_error(pred_vals, ref_vals), 6),
        "rating":    _metric_rating(pearson),
    }


def _per_class_metrics(predictions: List[Dict], mol_class: str) -> Dict[str, Any]:
    """Compute metrics for a single molecule class."""
    cls_preds = [p for p in predictions if p["mol_class"] == mol_class]
    ip_metrics = _property_metrics(cls_preds, "ref_ip_ev", "predicted_ip_ev")
    en_metrics = _property_metrics(cls_preds, "ref_en",    "predicted_en")
    return {
        "mol_class": mol_class,
        "n_molecules": len(cls_preds),
        "n_ok": sum(1 for p in cls_preds if p.get("engine_ok")),
        "ip_pearson_r": ip_metrics.get("pearson_r"),
        "ip_rating":    ip_metrics.get("rating"),
        "en_pearson_r": en_metrics.get("pearson_r"),
        "en_rating":    en_metrics.get("rating"),
    }


def _lipinski_validation(predictions: List[Dict]) -> Dict[str, Any]:
    """Validate Lipinski pass/fail classification for Class D molecules.

    2026-08-03 fix: predicted_pass used to be hardcoded True for every
    molecule (comment: "drug-class molecules all pass Lipinski by design"),
    compared against a reference set that was ALSO hardcoded True for every
    entry -- a tautological comparison that could not fail regardless of
    whether the descriptor pipeline worked at all. Now predicted_pass is
    computed for real from each molecule's SMILES via the same RDKit-backed
    parse_smiles() used by /pharma/screen, applying the actual Lipinski Rule
    of Five (MW<=500, logP<=5, HBD<=5, HBA<=10) -- a genuinely falsifiable
    check, not a constant.
    """
    from api.utils.cheminformatics import parse_smiles

    drug_mols = [p for p in predictions if p["mol_class"] == "D_drug"
                 and p.get("engine_ok") and p.get("_ref", {}).get("lipinski_pass") is not None]
    correct = 0
    details = []
    for p in drug_mols:
        ref = p["_ref"]
        actual_pass = ref["lipinski_pass"]
        smiles = ref.get("smiles")

        desc = parse_smiles(smiles) if smiles else {}
        if smiles and not desc.get("error"):
            predicted_pass = (
                desc["mw"] <= 500 and desc["logp"] <= 5
                and desc["hbd"] <= 5 and desc["hba"] <= 10
            )
        else:
            # No SMILES on this reference entry or it failed to parse --
            # cannot compute a real verdict, so don't fabricate one either.
            predicted_pass = None

        ok = predicted_pass == actual_pass
        if ok:
            correct += 1
        details.append({
            "formula": p["formula"],
            "drug_name": p.get("drug_name"),
            "predicted_pass": predicted_pass,
            "known_pass": actual_pass,
            "correct": ok,
            "descriptor_engine": desc.get("engine"),
        })
    n = len(drug_mols)
    return {
        "n_drug_class": n,
        "correct_predictions": correct,
        "accuracy": round(correct / n, 4) if n else 0.0,
        "details": details,
    }


def _overall_score(metrics: Dict[str, Dict]) -> float:
    """
    Compute overall validation score [0, 1] from per-property Pearson r values.
    Uses: energy(weight 0.30) + IP(0.30) + HOMO-LUMO(0.20) + EN(0.20)
    Falls back to available properties if some are missing.
    """
    weights = {
        "ground_state_energy_hartree": 0.30,
        "ionization_potential_ev":     0.30,
        "homo_lumo_gap_ev":            0.20,
        "mean_electronegativity":      0.20,
    }
    total_w = 0.0
    score   = 0.0
    for prop, w in weights.items():
        r = metrics.get(prop, {}).get("pearson_r")
        if r is not None and not math.isnan(r):
            score   += max(0.0, r) * w
            total_w += w
    return round(score / total_w, 4) if total_w > 0 else 0.0


def _verdict(overall: float) -> str:
    if overall >= 0.90:
        return "VALIDATED"
    if overall >= 0.75:
        return "PARTIAL"
    return "NEEDS_REVIEW"


def _summary_lines(metrics: Dict, lipinski: Dict, overall: float) -> List[str]:
    lines = []
    for prop, label in [
        ("ground_state_energy_hartree", "Ground-state energy (hartree)"),
        ("ionization_potential_ev",     "Ionization potential (eV)"),
        ("homo_lumo_gap_ev",            "HOMO-LUMO gap (eV)"),
        ("mean_electronegativity",      "Electronegativity (Pauling)"),
    ]:
        m = metrics.get(prop, {})
        r = m.get("pearson_r")
        if r is None:
            continue
        rmse = m.get("rmse")
        n    = m.get("n_samples", 0)
        lines.append(
            f"{label}: n={n}, RMSE={rmse:.4f}, Pearson r={r:.4f} — {m.get('rating')}"
        )
    acc = lipinski.get("accuracy", 0.0)
    n_lip = lipinski.get("n_drug_class", 0)
    lines.append(
        f"Lipinski classification (Class D): {lipinski.get('correct_predictions')}/{n_lip} "
        f"correct ({acc*100:.0f}% accuracy)"
    )
    lines.append(f"Overall validation score: {overall:.4f} → {_verdict(overall)}")
    return lines


def _sanitize_json(obj: Any) -> Any:
    """Recursively replace NaN/Inf floats with None for JSON compliance."""
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_json(v) for v in obj]
    return obj


def _fifo_set(key: str, val: dict) -> None:
    if key in _val_store:
        del _val_store[key]
    if len(_val_store) >= _VAL_STORE_MAX:
        _val_store.popitem(last=False)
    _val_store[key] = val


# ── Pydantic models ───────────────────────────────────────────────────────────

class ValidationRequest(BaseModel):
    subset: Optional[str] = Field(
        None,
        description="Filter by mol_class: 'A_small' | 'B_organic' | 'C_hetero' | 'D_drug' | None=all",
    )
    basis_set: str = Field("sto-3g", pattern="^(sto-3g|6-31g|cc-pvdz)$")
    certify: bool = Field(False)
    use_ab_initio_homo_lumo: bool = Field(
        False,
        description=(
            "K-364/365/371: use real RHF/PySCF quantum chemistry (HOMO-LUMO "
            "gap, total energy, Koopmans' IP) instead of VITAEngine's "
            "heuristics for all three -- blind-validated Pearson r: gap "
            "-0.358 -> +0.766, IP 0.638 -> 0.911, energy unchanged at 1.0 "
            "but no longer an echo of the reference lookup table. "
            "Materially slower -- real Hartree-Fock per molecule (~0.4-34s "
            "each depending on size). On the full unfiltered dataset (48 "
            "molecules) this can take several minutes and may exceed a "
            "typical reverse-proxy timeout; pair with `subset` for a fast, "
            "complete response (e.g. subset='A_small' finishes in ~10s)."
        ),
    )

    def active_dataset(self) -> List[Dict[str, Any]]:
        if self.subset:
            return [m for m in _REFERENCE_DATASET if m["mol_class"] == self.subset]
        return _REFERENCE_DATASET


# ── Cached per-property confidence ratings ────────────────────────────────────
# 2026-08-11 (Validation-Driven Trust roadmap, docs/roadmaps/
# ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md, "IMPROVEMENT" item 2): the blind
# validation above proved some VQE-derived properties correlate POORLY with
# published references (energy r=0.33, IP r=0.63, HOMO-LUMO r=-0.36) while
# others are EXCELLENT (electronegativity r=1.0) -- but /pharma-chem/analyze
# and /pharma-chem/compare returned every number with equal-looking
# confidence. This reuses the exact same blind-run + _property_metrics logic
# as POST /pharma-chem/validate (not a re-derivation, not a new claim) to
# attach each property's own validated rating to those numbers.
#
# Cached because the reference dataset and VITAEngine are both deterministic
# for a given basis_set -- re-running the full 40-molecule blind validation
# on every /analyze call would be correctness-neutral but wasteful (the
# rating cannot change between calls with the same basis_set).
@functools.lru_cache(maxsize=8)
def _cached_property_ratings(basis_set: str) -> Dict[str, str]:
    eng = _get_engine()
    predictions: List[Dict[str, Any]] = []
    for mol in _REFERENCE_DATASET:
        pred = _run_molecule_blind(eng, mol)
        pred["_ref"] = mol
        predictions.append(pred)

    return {
        "ground_state_energy_hartree": _property_metrics(
            predictions, "ref_energy_hartree", "predicted_energy_hartree")["rating"],
        "ionization_potential_ev": _property_metrics(
            predictions, "ref_ip_ev", "predicted_ip_ev")["rating"],
        "homo_lumo_gap_ev": _property_metrics(
            predictions, "ref_homo_lumo_ev", "predicted_homo_lumo_ev")["rating"],
        "mean_electronegativity": _property_metrics(
            predictions, "ref_en", "predicted_en")["rating"],
    }


def get_property_confidence(basis_set: str = "sto-3g") -> Dict[str, str]:
    """Public accessor -- returns {property_key: rating} from the cached
    blind-validation run, e.g. {"ground_state_energy_hartree": "POOR", ...}.
    Falls back to a single "UNVALIDATED" rating for all 4 properties if the
    validation itself cannot run (never blocks the caller)."""
    try:
        return _cached_property_ratings(basis_set)
    except Exception:
        return {k: "UNVALIDATED" for k in (
            "ground_state_energy_hartree", "ionization_potential_ev",
            "homo_lumo_gap_ev", "mean_electronegativity")}


# ── POST /pharma-chem/validate ────────────────────────────────────────────────

@router.post("/pharma-chem/validate", status_code=200)
async def validate_pipeline(request: Request, body: ValidationRequest):
    """
    Blind validation of the pharma_chem VITAEngine pipeline.

    Runs the selected reference molecules through VITAEngine WITHOUT using
    the known reference values, then unblides and computes accuracy metrics.

    Returns RMSE / MAE / Pearson r / Spearman r for:
      - Ground-state energy (Hartree) — vs STO-3G reference (Class A+B)
      - Ionization potential (eV)     — vs NIST WebBook (all classes)
      - HOMO-LUMO gap (eV)            — vs G2 benchmark / PES data
      - Mean electronegativity         — vs Pauling scale (all classes)

    Plus Lipinski classification accuracy for Class D drug-like molecules.
    """
    await _gate_free_tier(request, "/pharma-chem/validate")
    t0 = time.perf_counter()
    val_id = f"VAL_{uuid.uuid4().hex[:8].upper()}"
    dataset = body.active_dataset()

    if not dataset:
        raise HTTPException(status_code=400, detail="У обраній підмножині немає молекул.")

    eng = _get_engine()
    uid = await _user_id(request)

    # ── Step 1: Blind run — call VITAEngine on each molecule ──────────────────
    # K-368 (21.09.2026, audit/findings/K.md): with use_ab_initio_homo_lumo=
    # True this loop is genuinely slow (real Hartree-Fock per molecule, up
    # to ~1.5min for the full 48-molecule set) -- running it inline, as a
    # plain synchronous loop inside this `async def` handler, blocked the
    # ENTIRE event loop for that whole duration: live-confirmed via
    # `curl /health` issued while a slow validate request was in flight --
    # it did not even get a response until the slow request finished
    # (~98s later), meaning every other request to this worker (including
    # its own container health check) would stall too. `asyncio.to_thread`
    # moves the loop onto a worker thread -- PySCF/NumPy/SciPy release the
    # GIL during their C-level linear algebra, so the event loop stays free
    # to serve other requests concurrently while this one runs. Wall-clock
    # time for THIS request is unchanged; what changes is that it no longer
    # holds every other request hostage while it runs.
    def _run_blind_loop() -> List[Dict[str, Any]]:
        preds: List[Dict[str, Any]] = []
        for mol in dataset:
            pred = _run_molecule_blind(eng, mol, use_ab_initio_homo_lumo=body.use_ab_initio_homo_lumo)
            pred["_ref"] = mol      # attach reference for later comparison
            preds.append(pred)
        return preds

    predictions: List[Dict[str, Any]] = await asyncio.to_thread(_run_blind_loop)

    n_ok = sum(1 for p in predictions if p.get("engine_ok"))

    # ── Step 2: Unblind — compute metrics per property ────────────────────────
    metrics: Dict[str, Dict] = {
        "ground_state_energy_hartree": _property_metrics(
            predictions, "ref_energy_hartree", "predicted_energy_hartree"),
        "ionization_potential_ev":     _property_metrics(
            predictions, "ref_ip_ev",          "predicted_ip_ev"),
        "homo_lumo_gap_ev":            _property_metrics(
            predictions, "ref_homo_lumo_ev",   "predicted_homo_lumo_ev"),
        "mean_electronegativity":      _property_metrics(
            predictions, "ref_en",             "predicted_en"),
    }

    # ── Step 3: Per-class breakdown ───────────────────────────────────────────
    per_class = {
        cls: _per_class_metrics(predictions, cls)
        for cls in ("A_small", "B_organic", "C_hetero", "D_drug")
        if any(p["mol_class"] == cls for p in predictions)
    }

    # ── Step 4: Lipinski validation (Class D) ────────────────────────────────
    lipinski = _lipinski_validation(predictions)

    # ── Step 5: Overall score & verdict ──────────────────────────────────────
    overall = _overall_score(metrics)
    verdict = _verdict(overall)
    summary = _summary_lines(metrics, lipinski, overall)

    # 2026-08-15 audit: ValidationRequest.certify has existed since this file
    # was written ("Session 168") but was never read anywhere -- same dead-
    # field bug already found+fixed in pharma_chem.py's AnalyzeRequest/
    # LookupRequest.certify. No amplitude engine runs in this endpoint (pure
    # VITAEngine blind-validation against literature reference values), so
    # the proof is tied to the validation's own overall_score rather than an
    # O(1) amplitude -- an immutable, independently-checkable attestation
    # that this specific accuracy result was produced by this run.
    eu_ai_act_cert = None
    if body.certify:
        val_proof = _precision_proof(overall, f"pharma_chem_validate:{val_id}")
        eu_ai_act_cert = _issue_pharma_chem_certificate(
            f"CHEM_VALIDATE_{val_id}", val_proof["proof_hash"])

    # ── Step 6: Clean predictions for response (strip _ref internal key) ─────
    clean_predictions = []
    for p in predictions:
        ref = p.pop("_ref", {})
        clean_predictions.append({
            "formula":                  p["formula"],
            "mol_class":                p["mol_class"],
            "drug_name":                p.get("drug_name"),
            "engine_ok":                p.get("engine_ok"),
            "predicted_energy_hartree": p.get("predicted_energy_hartree"),
            "energy_source":            p.get("energy_source"),
            "predicted_ip_ev":          p.get("predicted_ip_ev"),
            "ip_source":                p.get("ip_source"),
            "predicted_en":             p.get("predicted_en"),
            "predicted_homo_lumo_ev":   p.get("predicted_homo_lumo_ev"),
            "homo_lumo_source":         p.get("homo_lumo_source"),
            "ref_energy_hartree":       ref.get("ref_energy_hartree"),
            "ref_ip_ev":                ref.get("ref_ip_ev"),
            "ref_en":                   ref.get("ref_en"),
            "ref_homo_lumo_ev":         ref.get("ref_homo_lumo_ev"),
            "error":                    p.get("error"),
        })

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
    now_iso    = datetime.now(timezone.utc).isoformat(timespec="seconds")

    result = {
        "validation_id":  val_id,
        "run_at":         now_iso,
        "basis_set":      body.basis_set,
        "subset_filter":  body.subset,
        "n_molecules":    len(dataset),
        "n_computed_ok":  n_ok,
        "n_failed":       len(dataset) - n_ok,
        "metrics":        metrics,
        "per_class":      per_class,
        "lipinski_validation": lipinski,
        "overall_score":  overall,
        "verdict":        verdict,
        "summary":        summary,
        "molecules":      clean_predictions,
        "elapsed_ms":     elapsed_ms,
        "reference_sources": {
            "energies":   "Szabo & Ostlund (1989), Appendix A — STO-3G reference",
            "ip":         "NIST Chemistry WebBook — https://webbook.nist.gov",
            "homo_lumo":  "G2 benchmark / Curtiss et al. J.Chem.Phys. 94, 7221 (1991)",
            "en":         "Pauling electronegativity scale, weighted mean per formula",
        },
        "eu_ai_act_cert": eu_ai_act_cert,
    }

    result = _sanitize_json(result)
    _fifo_set(val_id, {"stored_at": now_iso, "result": result})

    await _persist(
        user_id=uid,
        operation="validate",
        label=f"Сліпа валідація — {len(dataset)} молекул — {verdict}",
        params={"subset": body.subset, "basis_set": body.basis_set, "n": len(dataset)},
        result={
            "verdict": verdict,
            "overall_score": overall,
            "n_molecules": len(dataset),
            "n_ok": n_ok,
        },
        amplitude=None,
        engine="VITAEngine",
        qubits=None,
        compute_ms=elapsed_ms,
        verified=eu_ai_act_cert is not None,
        cert_id=eu_ai_act_cert["certificate_id"] if eu_ai_act_cert else None,
    )

    return {"status": "success", "validation": result}


_BADGE_CACHE_KEY = "pharma_chem:validate:badge:v1"
_BADGE_CACHE_TTL_SECONDS = 6 * 3600  # matches notification_scheduler's 6h cadence


@router.get("/pharma-chem/validate/badge")
async def validate_badge():
    """
    Public, no-auth, cached summary of the blind validation — the technical
    half of the "Live Accuracy" badge decision (ABS-RM-2026-08 Phase 4).

    Deliberately does NOT expose per-molecule predictions or raw reference
    values (those stay behind the authenticated /pharma-chem/validate) --
    only the verdict/score a marketing page would show, plus enough
    methodology context that a technical visitor can't mistake it for a
    single blanket accuracy number.
    """
    cache = get_cache()
    cached = cache.get(_BADGE_CACHE_KEY)
    if cached is not None:
        cached = dict(cached)
        cached["cache_hit"] = True
        return cached

    t0 = time.perf_counter()
    dataset = _REFERENCE_DATASET
    eng = _get_engine()

    predictions: List[Dict[str, Any]] = []
    for mol in dataset:
        pred = _run_molecule_blind(eng, mol)
        pred["_ref"] = mol
        predictions.append(pred)

    metrics: Dict[str, Dict] = {
        "ground_state_energy_hartree": _property_metrics(
            predictions, "ref_energy_hartree", "predicted_energy_hartree"),
        "ionization_potential_ev":     _property_metrics(
            predictions, "ref_ip_ev",          "predicted_ip_ev"),
        "homo_lumo_gap_ev":            _property_metrics(
            predictions, "ref_homo_lumo_ev",   "predicted_homo_lumo_ev"),
        "mean_electronegativity":      _property_metrics(
            predictions, "ref_en",             "predicted_en"),
    }
    overall = _overall_score(metrics)
    verdict = _verdict(overall)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    result = _sanitize_json({
        "verdict": verdict,
        "overall_score": overall,
        "n_molecules": len(dataset),
        "per_property_summary": {
            prop: {"pearson_r": m.get("pearson_r"), "n": m.get("n_samples")}
            for prop, m in metrics.items()
        },
        "computed_at": now_iso,
        "elapsed_ms": elapsed_ms,
        "cache_ttl_seconds": _BADGE_CACHE_TTL_SECONDS,
        "cache_hit": False,
        "methodology_url": "/pharma-chem/validate/dataset",
        "note": (
            "Сліпа валідація проти 48 названих референсних сполук "
            "(Szabo & Ostlund 1989, NIST WebBook, G2 benchmark, шкала "
            "Полінга). Точність по кожній властивості різна — див. "
            "per_property_summary, не єдине узагальнене число."
        ),
    })

    cache.set(_BADGE_CACHE_KEY, result, ttl=_BADGE_CACHE_TTL_SECONDS)
    return result


# ── GET /pharma-chem/validate/dataset ─────────────────────────────────────────

@router.get("/pharma-chem/validate/dataset")
async def list_validation_dataset():
    """List all 48 reference molecules with their known properties."""
    molecules = []
    for mol in _REFERENCE_DATASET:
        molecules.append({
            "formula":             mol["formula"],
            "mol_class":           mol["mol_class"],
            "drug_name":           mol.get("drug_name"),
            "n_electrons":         mol["n_electrons"],
            "ref_energy_hartree":  mol.get("ref_energy_hartree"),
            "ref_ip_ev":           mol.get("ref_ip_ev"),
            "ref_en":              mol.get("ref_en"),
            "ref_homo_lumo_ev":    mol.get("ref_homo_lumo_ev"),
            "smiles":              mol.get("smiles"),
            "lipinski_pass":       mol.get("lipinski_pass"),
            "has_energy_ref":      mol.get("ref_energy_hartree") is not None,
        })
    by_class: Dict[str, int] = {}
    for m in molecules:
        by_class[m["mol_class"]] = by_class.get(m["mol_class"], 0) + 1

    return {
        "total":     len(molecules),
        "by_class":  by_class,
        "molecules": molecules,
        "reference_sources": {
            "energies": "Szabo & Ostlund (1989) Appendix A",
            "ip":       "NIST Chemistry WebBook",
            "homo_lumo":"G2 benchmark (Curtiss et al. 1991)",
            "en":       "Pauling scale weighted mean",
        },
    }


# ── GET /pharma-chem/validate/{run_id} ───────────────────────────────────────

@router.get("/pharma-chem/validate/{run_id}")
async def get_validation_result(run_id: str):
    """Retrieve a previously stored validation run by ID."""
    stored = _val_store.get(run_id)
    if not stored:
        raise HTTPException(
            status_code=404,
            detail={"error": "VALIDATION_NOT_FOUND", "run_id": run_id},
        )
    return {"status": "success", "run_id": run_id, **stored}
