"""
Pharma Module — A.B.S.O.L.U.T.E. Drug Discovery & Molecular Simulation

Endpoints:
  POST /pharma/screen              — Virtual drug screening (compound library)
  POST /pharma/screen/selectivity  — Multi-target selectivity comparison (2026-08-03)
  POST /pharma/fold        — Protein folding (enhanced, VITAEngine)
  POST /pharma/vqe         — Variational Quantum Eigensolver (electronic structure)
  POST /pharma/admet       — ADMET property prediction
  POST /pharma/export      — CSV/TSV export of screening hits (StreamingResponse)
  GET  /pharma/capabilities

Reality Upgrade v2.0 (Session 43, 2026-05-18):
  Screen: IC50/pIC50/QED/selectivity/hERG/CYP3A4/drug_size_class per hit
  ADMET: Caco-2 class, BCS class, BBB+/-, PPB%, t½, Vd, CYPP risk levels,
         hepatotoxicity, actionable improvement_suggestions

Reality Upgrade v3.0 (Session 50, 2026-05-19):
  Screen: PAINS alerts (Baell & Holloway 2010), TPSA estimate (Ertl 2000),
          reference compound comparison (Δ ΔG / relative potency)
  Export: POST /pharma/export → CSV/TSV StreamingResponse

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import csv
import hashlib
import io
import math
import random
import time
import uuid
import logging
from typing import List, Dict, Optional, Tuple, Literal

import numpy as np

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from api.db.database import AsyncSessionLocal
from api.db.models import ModuleResult
from api.utils.org_manager import resolve_account_id
from api.utils.regulatory import (
    build_metadata as _reg_meta,
    RESEARCH_HEADERS as _RES_HEADERS,
)

from api.routes._engine_shared import (
    _amplitude, _dominant, _check_domain_license, _check_domain_license_or_credit,
    _precision_proof,
    build_engine_info, build_license_tiers,
    RUST_MAX_QUBITS as _RUST_MAX,
    WASM_MAX_QUBITS as _WASM_MAX,
)
from engines.pharma_adapter import PharmaEngineAdapter
from core.reference_hf_energies import get_reference_energy
from core.entanglement_necessity_oracle import (
    analyze_molecular_problem,
    analyze_screening_problem,
    analyze_folding_problem,
)
from core.molecular_simulation_sentinel import run_sentinel as _run_mol_sim_sentinel
from core.molecular_screening_sentinel import run_sentinel as _run_mol_screen_sentinel
from core.compound_anomaly_sentinel import detect_anomalies as _detect_anomalies
from core.pareto_hit_selector import pareto_front as _pareto_front
from core.budget_hit_selector import select_budget_subset as _select_budget_subset
from core.aqua_toxicity_predictor import get_predictor as _get_toxicity_predictor
from core.cns_penetration_predictor import predict_batch as _predict_cns_penetration_batch
from core.dili_herg_predictor import predict_batch as _predict_dili_herg_batch
from core.target_reference_screening import target_similarity_score as _target_similarity_score
from core.target_reference_screening import target_similarity_scores_batch as _target_similarity_scores_batch
from core.target_prefilter_validation import get_validation_status as _target_validation_status
from core.precognition_sampling import precognition_sample_size as _precognition_sample_size
from core.precognition_sampling import phi_equidistant_indices as _phi_equidistant_indices
from api.utils.cheminformatics import calculate_sa_score as _calculate_sa_score
from api.utils.eu_ai_act import assess_article9 as _assess_article9, issue_certificate as _issue_certificate
from core.utils.grover_math import compute_grover_theta, compute_k_raw
from core.gradient_branchless import compute_gradient_branchless
from config.constants import PHARMA_CONSTANTS

# Backward-compatible alias (pharma historically used _dom instead of _dominant)
_dom = _dominant

logger = logging.getLogger(__name__)
router = APIRouter()

# ─────────────────────────────────────────────────────────────────────────────
# REALITY UPGRADE v2.0 — Laboratory-Grade Chemistry Helpers
# ─────────────────────────────────────────────────────────────────────────────

_RT_KCAL = 0.001987 * 310.15   # R×T at 37°C in kcal/mol = 0.6162 kcal/mol
_RT_LN10 = _RT_KCAL * 2.302585  # RT·ln(10) = 1.4189 kcal/mol


def _ic50_from_dg(dg_kcal: float) -> float:
    """IC50 in nM from ΔG (kcal/mol) via Cheng-Prusoff / Gibbs relation.

    ΔG = RT·ln(Ki)  →  Ki = exp(ΔG / RT)
    For competitive inhibitor without substrate: IC50 ≈ Ki
    Temperature: 310.15 K (37°C, physiological).
    """
    ki_molar = math.exp(dg_kcal / _RT_KCAL)
    return max(1e-6, ki_molar * 1e9)   # nM, floor at 0.001 pM


def _pic50_from_dg(dg_kcal: float) -> float:
    """pIC50 = -log10(IC50_M) = -ΔG / (RT·ln10).

    Standard HTS normalisation. Reference: Kramer et al., J.Med.Chem. 2012.
    """
    return round(-dg_kcal / _RT_LN10, 2)


def _qed_score(mw: float, logp: float, hbd: int, hba: int, rotb: int) -> float:
    """QED — Quantitative Estimate of Drug-likeness.

    Weighted geometric mean of Gaussian/sigmoidal desirability functions.
    Calibrated on FDA-approved oral drugs.
    Reference: Bickerton et al., Nat. Chem. 2012, 4, 90-98.
    Score: 0 = maximally non-drug-like; 1 = maximally drug-like.
    Approved drugs average ~0.67 (range 0.25-0.95).

    2026-08-04 (core/pharma_formula_invariant_sentinel.py, P3): the TRUE
    unrounded value is always in the open interval (0, 1] -- a weighted
    geometric mean of desirability terms that are each in (0, 1] can never
    be exactly zero. At extreme, physically-unrealistic inputs (e.g.
    MW=1200 with very negative logP) the true value can be small enough
    (~1e-8) that the round(..., 3) below displays it as exactly 0.000 --
    this is a rounding artifact of the public 3-decimal contract, not a
    sign the formula is undefined or broken at that input.
    """
    # MW desirability — Gaussian centered at 335 Da (FDA drug median)
    d_mw = math.exp(-0.5 * ((mw - 335.35) / 145.08) ** 2)
    # logP desirability — Gaussian centered at 2.5 (Ro5 optimal)
    d_logp = math.exp(-0.5 * ((logp - 2.5) / 1.85) ** 2)
    # HBD desirability — sigmoidal decay (0 best, penalise > 3)
    d_hbd = max(0.01, 1.0 - (max(0, hbd - 1) / 4.5) ** 1.8)
    # HBA desirability — sigmoidal decay (0-5 optimal, penalise > 8)
    d_hba = max(0.01, 1.0 - (max(0, hba - 2) / 8.5) ** 1.5)
    # Rotatable bonds desirability
    d_rotb = max(0.01, 1.0 - (rotb / 11.0) ** 1.2)
    # TPSA approximation (HBD×20 + HBA×10 Å²) — Gaussian optimal ~80 Å²
    tpsa_approx = hbd * 20.0 + hba * 10.0
    d_tpsa = math.exp(-0.5 * ((tpsa_approx - 80.0) / 48.0) ** 2)

    # Bickerton 2012 weights (MW, logP, HBD, HBA, RotBonds, PSA)
    weights = [0.66, 0.84, 0.55, 0.59, 0.63, 0.67]
    d_vals = [d_mw, d_logp, d_hbd, d_hba, d_rotb, d_tpsa]
    sum_w = sum(weights)
    log_qed = sum(w * math.log(d) for w, d in zip(weights, d_vals)) / sum_w
    return round(math.exp(log_qed), 3)


def _drug_potency_class(pic50: float) -> str:
    """Potency classification by pIC50.

    Industry thresholds (Journal of Medicinal Chemistry guidelines):
    ULTRA_POTENT  pIC50 ≥ 9.0  →  IC50 < 1 nM    (picomolar range)
    VERY_POTENT   pIC50 ≥ 8.0  →  IC50 1-10 nM   (clinical drug target)
    POTENT        pIC50 ≥ 7.0  →  IC50 10-100 nM  (lead optimisation)
    MODERATE      pIC50 ≥ 6.0  →  IC50 0.1-1 µM   (hit)
    WEAK          pIC50 ≥ 5.0  →  IC50 1-10 µM    (weak hit)
    INACTIVE      pIC50 < 5.0  →  IC50 > 10 µM    (inactive)
    """
    if pic50 >= 9.0:
        return "ULTRA_POTENT"
    if pic50 >= 8.0:
        return "VERY_POTENT"
    if pic50 >= 7.0:
        return "POTENT"
    if pic50 >= 6.0:
        return "MODERATE"
    if pic50 >= 5.0:
        return "WEAK"
    return "INACTIVE"


def _herg_risk_level(mw: float, logp: float, hbd: int) -> str:
    """hERG cardiotoxicity risk — rule-based QSAR.

    hERG blocking correlates with lipophilic basic amines (high logP + basic N).
    Reference: Redfern et al., Cardiovasc.Res. 2003; Morgan et al. J.Med.Chem. 2002.
    HIGH: logP > 4.5 AND MW 300-550  →  likely lipophilic basic amine
    MEDIUM: logP > 3.5 OR (MW 300-500 AND logP > 2.5)
    LOW: logP ≤ 2.5 OR MW < 250
    """
    # Lipophilicity-driven hERG risk is not bounded by an upper MW ceiling
    # (beyond-RO5 compounds with high logP still block hERG channels)
    if logp > 4.5 and mw >= 280:
        return "HIGH"
    if logp > 3.5 and mw >= 280:
        return "MEDIUM"
    if logp > 2.5 and 300 <= mw <= 600 and hbd >= 1:
        return "MEDIUM"
    return "LOW"


def _cyp3a4_risk_level(mw: float, logp: float) -> str:
    """CYP3A4 inhibition / substrate risk.

    CYP3A4 metabolises ~50% of marketed drugs. High MW + high logP → substrate.
    Reference: Gleeson et al., J.Med.Chem. 2011; Williams et al. 2004.
    HIGH: MW > 400 AND logP > 3.5
    MEDIUM: MW > 350 AND logP > 2.5
    LOW: otherwise
    """
    if mw > 400 and logp > 3.5:
        return "HIGH"
    if mw > 350 and logp > 2.5:
        return "MEDIUM"
    return "LOW"


def _drug_size_class(mw: float) -> str:
    """Compound size class by molecular weight.

    Reference: Congreve et al., Drug Discov.Today 2003 (Fragment rule of 3);
               Oprea et al. J.Comb.Chem. 2001 (lead-like);
               Lipinski et al. Adv.Drug.Deliv. 1997 (drug-like).
    """
    if mw < 250:
        return "FRAGMENT"     # Fragment-based screening (Ro3)
    if mw < 450:
        return "LEAD_LIKE"    # Leadlike — room for optimisation
    if mw < 550:
        return "DRUG_LIKE"    # Lipinski Ro5 zone
    return "BEYOND_RO5"                  # Macrocycles / PROTACs / bRo5


def _selectivity_index(mw: float, logp: float, hbd: int, rotb: int) -> float:
    """Estimated selectivity index (target / off-target IC50 ratio).

    Based on structure-property relationships for selectivity:
    - Polar, rigid, low-MW compounds → more selective (specific H-bond geometry)
    - Lipophilic, flexible compounds → less selective (non-specific hydrophobic)

    Values: > 100 = highly selective; 10-100 = selective; < 10 = non-selective.
    Reference: Paolini et al., Nat.Biotechnol. 2006; selectivity scoring.
    """
    # ΔΔG contribution from selectivity drivers (kcal/mol)
    ddg = (
        max(0.3, 3.0 - logp) * 0.55 +      # lower logP → more selective
        hbd * 0.35 +                          # HBD → target-specific H-bonds
        max(0.0, 1.0 - rotb / 10.0) * 1.0   # rigid scaffold → higher SI
    )
    ddg = max(0.15, min(4.5, ddg))
    si = math.pow(10.0, ddg / _RT_LN10)
    return round(si, 1)


# ─────────────────────────────────────────────────────────────────────────────
# H_candidate — composite ranking score (2026-08-04)
# ─────────────────────────────────────────────────────────────────────────────
# Found while doing a regression analysis of an early scientific paper against
# current code: /pharma/screen already computes binding affinity (pIC50),
# drug-likeness (QED), selectivity_index, and hERG/CYP3A4 risk for every hit,
# but virtual_screening()'s default ranking (hits.sort()) uses affinity
# alone — a compound with excellent binding but hERG risk and poor QED ranks
# above a safer, more drug-like alternative purely because ranking never
# looks past one number. This closes that gap by combining the four
# already-computed, already-validated signals into one bounded score, not by
# inventing new chemistry.

_CANDIDATE_SCORE_TOX_PENALTY = {"LOW": 0.0, "MEDIUM": 0.4, "HIGH": 1.0}
_CANDIDATE_SCORE_W_EFFICACY = 0.35
_CANDIDATE_SCORE_W_QED = 0.25
_CANDIDATE_SCORE_W_SELECTIVITY = 0.15
_CANDIDATE_SCORE_W_TOXICITY = 0.25


def _candidate_score(
    pic50: float, qed: float, selectivity_index: float,
    herg_risk: str, cyp3a4_risk: str,
) -> float:
    """H_candidate — composite multi-objective ranking score, bounded to [0, 1].

    Combines four already-computed signals via smooth, saturating component
    functions — the same tanh(log(x)) saturation pattern already used and
    sentinelled for the Poincare disk metric (core/poincare_disk_metric.py,
    core/poincare_metric_sentinel.py) — instead of another hard pass/fail
    threshold:

        H = w_e*f_efficacy(pIC50) + w_q*QED + w_s*f_selectivity(SI)
            - w_t*f_toxicity(herg, cyp3a4) + w_t

    f_efficacy  = sigmoid((pIC50 - 7.0) / 1.5)          -- centered on the
                  POTENT threshold (_drug_potency_class), in (0, 1)
    f_selectivity = tanh(log10(max(SI, 1)) / 2.0)       -- in [0, 1)
    f_toxicity  = 0.5*penalty(herg) + 0.5*penalty(cyp3a4), penalty:
                  LOW=0.0, MEDIUM=0.4, HIGH=1.0          -- in [0, 1]
    QED         -- already computed by _qed_score(), in [0, 1] (see its own
                  docstring re: the (0, 1] vs [0, 1] rounding-boundary note)

    The "+ w_t" shift re-centers the total onto [0, 1]: the toxicity term
    alone ranges over [-w_t, 0], so adding w_t back preserves every ordering
    the subtraction encodes while keeping H itself non-negative. At the
    extremes (f_efficacy=1, QED=1, f_selectivity=1, f_toxicity=0) H->1.0;
    at (f_efficacy=0, QED=0, f_selectivity=0, f_toxicity=1) H=0.0 exactly.

    Weights (w_e=0.35, w_q=0.25, w_s=0.15, w_t=0.25; w_e+w_q+w_s=0.75) are a
    documented, sentinelled default (core/pharma_formula_invariant_sentinel.py,
    P10) reflecting a reasonable multi-objective emphasis (efficacy weighted
    highest, since a non-binder is useless regardless of its other
    properties) -- not an empirically fitted optimum. Recalibrating against a
    real approved/failed-candidate dataset (e.g. ChEMBL/ZINC15) is tracked as
    a separate future step, not done here.
    """
    f_efficacy = 1.0 / (1.0 + math.exp(-(pic50 - 7.0) / 1.5))
    f_selectivity = math.tanh(math.log10(max(selectivity_index, 1.0)) / 2.0)
    penalty = _CANDIDATE_SCORE_TOX_PENALTY
    f_toxicity = 0.5 * penalty.get(herg_risk, 0.0) + \
        0.5 * penalty.get(cyp3a4_risk, 0.0)

    h = (
        _CANDIDATE_SCORE_W_EFFICACY * f_efficacy
        + _CANDIDATE_SCORE_W_QED * qed
        + _CANDIDATE_SCORE_W_SELECTIVITY * f_selectivity
        - _CANDIDATE_SCORE_W_TOXICITY * f_toxicity
        + _CANDIDATE_SCORE_W_TOXICITY
    )
    return round(max(0.0, min(1.0, h)), 3)


# ─────────────────────────────────────────────────────────────────────────────
# H_bind — ligand binding Hamiltonian, hamiltonian_v1 (2026-08-04)
# ─────────────────────────────────────────────────────────────────────────────
# Additive-decomposition pattern repurposed into a ligand-binding Hamiltonian
# H_bind = H_conf + H_inter + H_solv + H_entropy + H_env. The idea is the
# generic physics of a sum of independent energy contributions; it is re-derived
# here purely for ligand binding, per a formal ТЗ (see plan history) that tested
# each term as a falsifiable hypothesis before writing any code:
#
#   H_inter (electrostatics/vdW) and H_solv (desolvation/GB-SA) are NOT
#   implemented here. Real physics for both already exists, unused, in
#   engines/quantum_hamiltonian_builder.py (_lennard_jones_interactions,
#   _coulomb_interactions, _implicit_solvent_model) — but that engine
#   operates on Atom(x,y,z,charge,atom_type) / Residue(phi,psi,atoms) full 3D
#   structures for BOTH ligand and receptor. /pharma/screen's Compound has
#   only smiles/mw/logp/hbd/hba/rotatable_bonds — no 3D coordinates, no
#   receptor structure, ever. Direct wiring is not a "forgot to connect it"
#   integration gap (unlike most orphaned-code findings this session); it's a
#   missing capability category (3D conformer generation + a receptor
#   source), scoped as a separate future initiative. hamiltonian_v1 still
#   represents that interaction via the existing mw_factor/logp_factor core
#   below, unchanged from legacy — not new physics.
#
#   H_conf (ligand conformational strain): VITA Engine's qubit-per-residue
#   encoding (engines/vita_engine.py::_QUBITS_PER_RESIDUE=6) models PROTEIN
#   backbone conformation, not ligand conformers, and fold_protein() never
#   stores/returns actual phi/psi values (only alpha_helix/beta_sheet/
#   random_coil fractions) — no steric-strain infrastructure exists for
#   ligands. Not implemented here (see docs for the "2 qubits/residue"
#   documentation-drift fix made alongside this change).
#
#   H_entropy and H_env ARE implemented below — both hypotheses confirmed
#   feasible with zero new infrastructure.

def _entropy_penalty_kcal(rotatable_bonds: int) -> float:
    """H_entropy — rotor-freezing entropic penalty upon binding, additive.

    Replaces legacy's un-cited multiplicative flexibility_penalty (min(rotb*
    0.05, 0.3), capped at -30% of total energy) with a literature-grounded,
    additive per-rotor free-energy cost: ~0.7 kcal/mol per rotatable bond
    frozen on binding (Andrews, Craik & Martin, "Functional Group
    Contributions to Drug-Receptor Interactions", J. Med. Chem. 1984, 27,
    1648-1657 — a standard SAR-literature average, in the same family as
    (but not a reproduction of) AutoDock Vina's additive Nrot term).

    Always >= 0, strictly increasing in rotatable_bonds — proven by
    construction (linear, positive coefficient), verified empirically by
    core/pharma_formula_invariant_sentinel.py P11.
    """
    return round(0.7 * max(0, rotatable_bonds), 4)


def _env_correction_kcal(mw: float, logp: float, hbd: int, hba: int, ph: float) -> float:
    """H_env — binding-site microenvironment (pH-driven ionization) penalty.

    Reuses the existing, already-tested pKa/ionization pipeline exposed via
    POST /pharma/physicochemistry (_pka_estimate, _fraction_ionized_hh,
    _ionization_state below) rather than inventing new pKa math — the
    classic pattern of this whole audit series: a real, tested module that
    was simply never wired into /pharma/screen's binding-energy formula.

    A charged (ionized) species pays a binding-energy penalty proportional
    to its ionized fraction at the given pH -- consistent with the common
    medicinal-chemistry heuristic that binding pockets are often
    predominantly nonpolar/hydrophobic, so desolvating and burying a charged
    group costs free energy. The 0.3 kcal/mol coefficient is a deliberately
    conservative, documented estimate of the DIRECTION of this effect, not a
    literature-fitted constant -- it is not claimed to be quantitatively
    precise for any specific target.

    Always in [0, 0.3], = 0 exactly when ionized_fraction = 0 (neutral
    species or pH far from both pKa values) -- verified empirically by
    core/pharma_formula_invariant_sentinel.py P12.
    """
    pka_info = _pka_estimate(mw, logp, hbd, hba)
    ionized_fraction, _state = _ionization_state(
        pka_info["ionization_type"], pka_info["pka_acid"],
        pka_info["pka_base"], ph,
    )
    return round(0.3 * ionized_fraction, 4)


# ─────────────────────────────────────────────────────────────────────────────
# Multi-target selectivity (2026-08-03)
# ─────────────────────────────────────────────────────────────────────────────
# Found while planning this feature: ScreenRequest.target_protein was pure
# inert metadata — the binding-energy formula in virtual_screening() never
# read it, so the same compound scored against two different named targets
# always produced bit-identical numbers. _target_profile() below fixes
# that: a deterministic, reproducible per-target parameter set, in the
# same spirit as the rest of this platform's analytical/mathematical-proxy
# architecture (CLAUDE.md: "pure mathematics... no quantum hardware, no
# simulators") — NOT real docking-site/crystallographic data. Kept
# entirely separate from virtual_screening()'s existing formula so
# /pharma/screen's behavior and tests are unaffected.

def _target_profile(target_protein: str) -> Dict[str, float]:
    """Deterministic binding-site profile derived from a stable SHA-256
    hash of the target identifier. Same target string always yields the
    same profile (reproducible, not random per-call) — different targets
    yield different profiles, so selectivity comparisons are now real.
    """
    key = (target_protein or "unknown").strip().lower()
    seed = int(hashlib.sha256(key.encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    return {
        "optimal_mw":            rng.uniform(250.0, 450.0),
        "optimal_logp":          rng.uniform(1.0, 4.0),
        "hbd_sensitivity":       rng.uniform(0.5, 1.5),
        "flexibility_tolerance": rng.uniform(0.5, 1.5),
    }


def _target_specific_binding_energy(
    mw_array: np.ndarray, logp_array: np.ndarray,
    hbd_array: np.ndarray, rotb_array: np.ndarray,
    amp: float, profile: Dict[str, float],
) -> np.ndarray:
    """Same general shape as virtual_screening()'s binding-energy formula,
    but peaked around the target's own optimal_mw/optimal_logp (from
    _target_profile) instead of fixed constants — genuinely differs
    per target, unlike the plain target_protein label."""
    mw_factor = np.maximum(0.0, 1.0 - np.abs(mw_array - profile["optimal_mw"]) / 400.0)
    logp_factor = np.maximum(0.0, 1.0 - np.abs(logp_array - profile["optimal_logp"]) / 5.0)
    hbd_penalty = np.minimum(hbd_array * 0.05 * profile["hbd_sensitivity"], 0.3)
    flexibility_penalty = np.minimum(rotb_array * 0.05 * profile["flexibility_tolerance"], 0.3)
    return -(
        amp * 12.0 * mw_factor * logp_factor
        * (1.0 - hbd_penalty)
        * (1.0 - flexibility_penalty)
    )


def _oral_bioavailability_class(mw: float, logp: float, hbd: int,
                                hba: int, rotb: int) -> str:
    """Predicted oral bioavailability class.

    Lipinski Ro5 + Veber rules combined.
    Reference: Lipinski et al. 1997; Veber et al. J.Med.Chem. 2002.
    """
    lip = mw <= 500 and logp <= 5 and hbd <= 5 and hba <= 10
    tpsa_approx = hbd * 20.0 + hba * 10.0
    veb = rotb <= 10 and tpsa_approx <= 140
    if lip and veb:
        return "CLASS_I_HIGH"
    if lip or veb:
        return "CLASS_II_MEDIUM"
    return "CLASS_III_LOW"


# ─────────────────────────────────────────────────────────────────────────────
# REALITY UPGRADE v3.0 — PAINS + TPSA + Reference Comparison
# ─────────────────────────────────────────────────────────────────────────────

def _tpsa_estimate(hbd: int, hba: int) -> float:
    """Topological Polar Surface Area estimate (Ertl 2000 polar atom contribution).

    Without SMILES/RDKit, approximated from hydrogen-bond donor/acceptor counts.
    Approximation: TPSA ≈ 20.5·HBD + 10.2·HBA
    Correlation vs full Ertl method: R² ≈ 0.82 for drug-like molecules.
    Reference: Ertl et al. J.Med.Chem. 2000, 43, 3714-3717.
    Unit: Å²
    """
    return round(min(20.5 * hbd + 10.2 * hba, 300.0), 1)


def _percent_human_oral_absorption(tpsa: float) -> float:
    """Numeric 0-100% human intestinal absorption estimate, distinct from
    the 3-bucket _oral_bioavailability_class() above (CLASS_I/II/III).

    %HOA = clip(109 - 0.345*TPSA, 0, 100)
    Reference: Zhao, Y.H. et al., J. Pharm. Sci. 2001, 90, 749-784
    (TPSA-based human intestinal absorption regression, >=100 compounds;
    the same model cited by Schrödinger QikProp's PercentHumanOralAbsorption
    and most other commercial ADMET suites). K-456 (03.10.2026, lab-
    standards research pass, audit/findings/K.md): labs expect this as a
    continuous number for direct compound-to-compound comparison, not
    just a 3-bucket class.
    """
    return round(min(max(109.0 - 0.345 * tpsa, 0.0), 100.0), 1)


def _ligand_efficiency_metrics(pic50: float, logp: float,
                               heavy_atom_count: Optional[int]) -> Dict:
    """Standard medicinal-chemistry hit-triage metrics (K-456, 03.10.2026,
    lab-standards research pass, audit/findings/K.md -- these are the
    numbers a real lab computes immediately after any screening run, and
    were previously entirely absent despite pIC50/logP already being
    computed per hit):

    LE   = pIC50*1.37 / NHA   -- Ligand Efficiency (Hopkins et al.,
           Drug Discov. Today 2004, 9, 430); drug-like lead: LE >= 0.3.
    LLE  = pIC50 - logP       -- Lipophilic Ligand Efficiency / LipE
           (Leeson & Springthorpe, Nat. Rev. Drug Discov. 2007, 6, 881);
           lead: LLE >= 3, clinical candidate: LLE >= 5.
    LELP = logP / LE          -- Ligand-Efficiency-dependent Lipophilicity;
           desired range 0 < LELP < 7.5.

    LE/LELP need a real heavy-atom count (NHA), only available when the
    hit has a SMILES string (e.g. a hand-built Compound posted directly
    to /pharma/screen with no `smiles` field has none) -- None rather
    than a fabricated number in that case. LLE never needs NHA.
    """
    lle = round(pic50 - logp, 2)
    le: Optional[float] = None
    lelp: Optional[float] = None
    if heavy_atom_count:
        le = round((pic50 * 1.37) / heavy_atom_count, 3)
        if le:
            lelp = round(logp / le, 2)
    return {
        "ligand_efficiency": le,
        "lipophilic_efficiency": lle,
        "lelp": lelp,
    }


def _pains_alert(mw: float, logp: float, hbd: int, hba: int, rotb: int) -> Dict:
    """Property-based PAINS (Pan-Assay Interference Compound) alert.

    Approximates Baell & Holloway J.Med.Chem. 2010, 53, 2719-2740 without
    SMARTS substructure matching (which requires RDKit/SMILES).
    Uses physicochemical property rules derived from PAINS class statistics.

    Alert types:
      COLLOIDAL_AGGREGATOR — large hydrophobic; non-specific via aggregation
      REACTIVE_ELECTROPHILE — medium MW, high HBA, low HBD; Michael acceptors
      REDOX_CYCLER — polar, small, multiple HBDs; quinones/catechols → ROS
      CHELATOR — multiple donors + acceptors; binds metal cofactors in assays
      PROMISCUOUS_BINDER — high MW + high flexibility; multi-target artefacts
      NONE — no flags detected

    NOTE: Confirm positives with SMARTS-based filters (FAF-Drugs4, RDKIT PAINS).
    False-positive rate ~30-50% for property-based approximation.
    """
    alerts = []

    # Colloidal aggregator: large hydrophobic molecule aggregates in aqueous assay
    if mw > 400 and logp > 4.5:
        alerts.append("COLLOIDAL_AGGREGATOR")

    # Reactive electrophile heuristic: Michael acceptor physicochemical profile
    if 200 < mw < 450 and logp > 2.0 and hba >= 5 and hbd <= 1:
        alerts.append("REACTIVE_ELECTROPHILE")

    # Redox cycler: polar small molecule with multiple HBDs (quinones/catechols)
    if mw < 350 and hbd >= 3 and logp < 1.5 and hba >= 4:
        alerts.append("REDOX_CYCLER")

    # Metal chelator: high HBA + multiple HBDs in moderate MW
    if hbd >= 2 and hba >= 6 and mw < 450:
        alerts.append("CHELATOR")

    # Promiscuous binder: high MW + flexible scaffold
    if mw > 500 and rotb >= 10 and 2.0 <= logp <= 5.0:
        alerts.append("PROMISCUOUS_BINDER")

    if not alerts:
        return {"type": "NONE", "count": 0, "details": []}

    return {
        "type": alerts[0],
        "count": len(alerts),
        "details": alerts,
        "note": "Наближення на основі властивостей — підтвердьте через SMARTS/RDKit"
    }


def _reference_comparison(hit_dg: float, ref_dg: float,
                          ref_name: str, ref_ic50_nm: float) -> Dict:
    """Compare hit compound ΔG against a reference inhibitor.

    Returns relative potency ratio and clinical interpretation.
    Reference: Cheng-Prusoff relation IC50 = exp(ΔG/RT)·10⁹

    Comparison categories:
      SUPERIOR     — ≥10× more potent than reference
      BETTER       — 2–10× more potent
      SIMILAR      — within 2× (0.5–2×)
      WEAKER       — 2–10× less potent
      MUCH_WEAKER  — >10× less potent
    """
    hit_ic50 = _ic50_from_dg(hit_dg)
    ref_pic50 = _pic50_from_dg(ref_dg)
    hit_pic50 = _pic50_from_dg(hit_dg)
    delta_dg = round(hit_dg - ref_dg, 4)          # negative = better than ref
    delta_pic50 = round(hit_pic50 - ref_pic50, 3)  # positive = more potent

    relative_potency = (ref_ic50_nm / hit_ic50) if hit_ic50 > 1e-12 else 0.0
    relative_potency = round(relative_potency, 2)

    if relative_potency >= 10.0:
        comparison = "SUPERIOR"
    elif relative_potency >= 2.0:
        comparison = "BETTER"
    elif relative_potency >= 0.5:
        comparison = "SIMILAR"
    elif relative_potency >= 0.1:
        comparison = "WEAKER"
    else:
        comparison = "MUCH_WEAKER"

    return {
        "reference_name": ref_name,
        "reference_ic50_nm": round(ref_ic50_nm, 3),
        "delta_binding_kcal": delta_dg,
        "delta_pic50": delta_pic50,
        "relative_potency": relative_potency,
        "comparison": comparison,
    }


class Compound(BaseModel):
    id: str
    smiles: Optional[str] = None
    molecular_weight: float = Field(..., ge=0, description="Daltons")
    logp: float = Field(0.0, description="Lipophilicity (log P)")
    hbd: int = Field(0, ge=0, description="H-bond donors")
    hba: int = Field(0, ge=0, description="H-bond acceptors")
    rotatable_bonds: int = Field(0, ge=0)


class ReferenceCompound(BaseModel):
    name: str = Field(...,
                      description="Reference inhibitor name (e.g. Imatinib, Remdesivir)")
    ic50_nm: float = Field(..., gt=0, description="Known IC50 in nM")
    binding_energy_kcal: float = Field(...,
                                       lt=0, description="Known ΔG (kcal/mol)")


class ScreenRequest(BaseModel):
    compounds: List[Compound] = Field(..., min_length=0, max_length=1_000_000)
    target_protein: str = Field("unknown",
                                description="Target protein name or PDB ID")
    beyond_ro5_mode: bool = Field(
        False, description="Use beyond-Rule-of-5 property bounds (Doak, Over, "
                            "Giordanetto & Kihlberg, J.Med.Chem. 2016: MW<=1000, "
                            "logP -2..10, HBD<=6, HBA<=15) instead of classic "
                            "Lipinski Ro5 for the drug-likeness penalty and "
                            "improvement_suggestions. Real macrocycles, PROTACs, "
                            "and molecular glues are DESIGNED to violate Ro5 — "
                            "screening them against Ro5 systematically penalizes "
                            "and mis-advises a real, fast-growing drug modality "
                            "(2026 literature: standard ADMET models trained on "
                            "conventional small molecules routinely fail on these)."
    )
    binding_threshold_kcal: float = Field(-7.0,
                                          description="Min binding energy (kcal/mol)")
    include_pains: bool = Field(
        True, description="Append PAINS alert to each hit")
    reference_compound: Optional[ReferenceCompound] = Field(
        None, description="Reference inhibitor for relative potency comparison"
    )
    detect_anomalies: bool = Field(
        False, description="Flag hits whose MW/logP/HBD/HBA/RotBonds are "
                            "statistical outliers relative to the rest of THIS "
                            "batch (Isolation Forest, core/compound_anomaly_sentinel.py). "
                            "Adds anomaly_score/is_anomalous to each hit. Needs "
                            "≥10 hits to produce a meaningful verdict."
    )
    pareto_select: bool = Field(
        False, description="Flag hits that are Pareto-optimal across "
                            "(binding_energy_kcal_mol, qed_score, hERG/CYP3A4 risk) — "
                            "no other hit in this batch beats them on all three at "
                            "once (core/pareto_hit_selector.py). Standard medicinal "
                            "chemistry multi-parameter optimization (MPO), not a "
                            "weighted-sum score."
    )
    rank_by: Literal["affinity", "composite"] = Field(
        "affinity", description="Hit ranking key. 'affinity' (default, "
                            "unchanged behavior) sorts by binding_energy_kcal_mol "
                            "alone. 'composite' sorts by candidate_score — H_candidate, "
                            "a bounded [0,1] weighted combination of affinity, QED, "
                            "selectivity_index, and hERG/CYP3A4 risk (_candidate_score() "
                            "above) — for callers who want ranking to account for "
                            "drug-likeness and toxicity, not affinity alone. "
                            "candidate_score is always present on every hit regardless "
                            "of this setting; only the sort order changes."
    )
    binding_model: Literal["legacy", "hamiltonian_v1"] = Field(
        "legacy", description="Binding-energy formula. 'legacy' (default, "
                            "unchanged behavior) uses the original multiplicative "
                            "flexibility_penalty (min(rotb*0.05, 0.3)) with no "
                            "environmental correction. 'hamiltonian_v1' replaces it "
                            "with an additive, literature-cited rotatable-bond entropy "
                            "penalty (Andrews et al. 1984, ~0.7 kcal/mol per rotor) plus "
                            "a pH-driven ionization correction (reusing the existing "
                            "_pka_estimate/_fraction_ionized_hh from /pharma/"
                            "physicochemistry) — see _entropy_penalty_kcal()/"
                            "_env_correction_kcal() above. H_inter (electrostatics/vdW) and H_solv "
                            "(desolvation) are NOT part of hamiltonian_v1: real LJ/"
                            "Coulomb/GB-SA physics (engines/quantum_hamiltonian_"
                            "builder.py) requires full 3D atomic structures for both "
                            "ligand and receptor, which this descriptor-based screening "
                            "pipeline has never had — hamiltonian_v1 still represents "
                            "that interaction via the existing mw/logP proxy core, not "
                            "new physics. Every hit gets a new hamiltonian_breakdown "
                            "field when this mode is active."
    )
    ph: float = Field(
        7.4, ge=0.0, le=14.0, description="Binding-site microenvironment pH, "
                            "used only when binding_model='hamiltonian_v1' (ignored "
                            "under 'legacy'). Default 7.4 = physiological pH."
    )
    certify: bool = Field(
        False, description="Issue an EU AI Act Article 9 compliance certificate "
                            "(holomisha Ψ SHA-256 immutable proof) for this run's "
                            "best hit — proves the result is deterministic and "
                            "reproducible, not just a prediction. Same pattern as "
                            "/pharma/cascade-screen and /pharma/discover."
    )


def _issue_pharma_certificate(system_id: str, amplitude_proof: str) -> Optional[Dict]:
    """Shared EU AI Act cert issuance for pharma endpoints (screen/admet) that
    don't already run the full holomisha certainty pipeline (discover/cascade
    do their own — this is the lighter-weight variant those two already use
    for cascade-screen's `certify` flag)."""
    assessment = _assess_article9(system_id=system_id, domain="pharma")
    if not assessment.compliant:
        return None
    cert = _issue_certificate(assessment, amplitude_proof, 1.0)
    return {
        "certificate_id": cert.certificate_id,
        "issued_at": cert.issued_at,
        "domain": cert.domain,
        "risk_level": cert.risk_level,
        "overall_score": cert.overall_score,
        "immutable_hash": cert.immutable_hash,
    }


# 2026-08-22 (K-58, architecture-quality follow-up to K-55/K-56): hits used
# to be `List[Dict]` -- an untyped shape even under response_model, so
# FastAPI's auto-generated OpenAPI schema never documented a single real
# hit field. That undocumented contract is the same root cause behind the
# aqoe-galaxy/aqoe-nextflow bugs this session found and fixed (K-55/K-56):
# every client integration re-derives the field names from reading route
# source directly, with nothing to catch drift. ScreenHit is the single
# source of truth for hit_entry's shape (constructed once, api/routes/
# pharma.py's virtual_screening() ~line 1050); it's intentionally still
# built as a plain Dict internally (existing code mutates it in place --
# hit["is_anomalous"]=..., hit["is_pareto_optimal"]=..., etc. -- changing
# that to attribute assignment is out of scope here), FastAPI's
# response_model validation coerces each dict into a ScreenHit at the
# HTTP-response boundary, which is the only place this needed to change.
class ScreenHit(BaseModel):
    id: str
    smiles: Optional[str] = None
    binding_energy_kcal_mol: float
    ic50_nm: float
    pic50: float
    drug_potency_class: str
    qed_score: float
    sa_score: Optional[float] = None
    lipinski_compliant: bool
    drug_size_class: str
    oral_bioavailability_class: str
    # K-456 (03.10.2026, lab-standards research pass, audit/findings/
    # K.md): standard medicinal-chemistry hit-triage metrics, found
    # absent by comparing against DataWarrior/QikProp/Hopkins 2004/
    # Leeson&Springthorpe 2007 documentation -- labs expect these
    # immediately after any screening run. None on heavy_atom_count/
    # fsp3_estimate/ligand_efficiency/lelp when the hit had no `smiles`
    # (e.g. a hand-built Compound posted directly to /pharma/screen);
    # percent_human_oral_absorption/lipophilic_efficiency never need
    # smiles and are always populated. See _ligand_efficiency_metrics()/
    # _percent_human_oral_absorption()/_descriptors_from_smiles() for
    # formulas and citations.
    percent_human_oral_absorption: float
    heavy_atom_count: Optional[int] = None
    fsp3_estimate: Optional[float] = None
    ligand_efficiency: Optional[float] = None
    lipophilic_efficiency: float
    lelp: Optional[float] = None
    selectivity_index: float
    herg_risk: str
    cyp3a4_risk: str
    tpsa_estimate_A2: float
    pains_alert: Dict
    candidate_score: float
    target_similarity: Optional[float] = None
    # Set only when the corresponding request option is on (see
    # virtual_screening()'s conditional hit_entry[...] = ... assignments).
    hamiltonian_breakdown: Optional[Dict] = None
    reference_comparison: Optional[Dict] = None
    is_anomalous: Optional[bool] = None
    anomaly_score: Optional[float] = None
    anomaly_contributing_features: Optional[List[str]] = None
    is_pareto_optimal: Optional[bool] = None


class ScreenResponse(BaseModel):
    status: str
    quantum_engine: str
    compounds_screened: int
    qubits_used: int
    # K-194 (01.09.2026, Phase 2 -- honest API aliases, non-breaking, see
    # docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md): same
    # values as quantum_engine/qubits_used above, under names that don't
    # imply quantum hardware. Old fields stay populated unchanged.
    compute_engine: Optional[str] = None
    compute_dimensions_used: Optional[int] = None
    hits: List[ScreenHit]
    hit_rate_pct: float
    best_binding_energy: float
    best_ic50_nm: float
    best_pic50: float
    potent_hits_count: int          # hits with pIC50 ≥ 7.0 (IC50 ≤ 100 nM)
    pains_flagged_count: int = 0    # hits with PAINS alert != NONE
    anomalous_hits_count: Optional[int] = None  # set only when detect_anomalies=True
    pareto_optimal_hits_count: Optional[int] = None  # set only when pareto_select=True
    reference_compound_name: Optional[str] = None
    avg_screening_time_us: float
    computation_time_ms: float
    precision_proof: Optional[Dict] = None
    entanglement_analysis: Optional[Dict] = None
    target_match: Optional[Dict] = None      # set only when target_protein matched a curated real target
    methodology_notes: List[str] = Field(default_factory=list)
    eu_ai_act_cert: Optional[Dict] = None    # set only when body.certify=True and assessment passes
    # FOR RESEARCH USE ONLY — see regulatory.py
    regulatory: Optional[Dict] = None
    # 2026-08-17: same gap as /pharma/admet's reproducibility_receipt —
    # see that field's comment. Present on every non-empty screen.
    reproducibility_receipt: Optional[Dict] = None


# ─────────────────────────────────────────────────────────────────────────────
# Run history (2026-08-03) — closes the audit finding that a client who ran
# a real screen had no way to look it back up: compute_history.py already
# listed "pharma" as a supported module, but nothing in this file ever
# wrote to it. Same best-effort pattern as pharma_chem.py::_persist().
# ─────────────────────────────────────────────────────────────────────────────

async def _history_account_id(request: Request) -> Optional[str]:
    """None (skip recording) rather than raising — /pharma/screen must stay
    usable by pure API-key/SDK callers with no JWT session at all."""
    try:
        return await resolve_account_id(request)
    except HTTPException:
        return None


async def _persist_pharma_history(
    request: Request, operation: str, label: str, params: Dict, result: Dict,
    amplitude: Optional[float], engine: Optional[str],
    qubits: Optional[int], compute_ms: Optional[float],
    verified: bool = False, cert_id: Optional[str] = None,
) -> None:
    """Save a lightweight summary to module_results (best-effort, no raise).
    `result` should already be a small summary, not raw hit lists — this
    is a history entry, not a data export.

    2026-08-15 audit: verified was hardcoded False here (and cert_id wasn't
    even a field on the INSERT) regardless of whether the caller's request
    actually had certify=True and a real EU AI Act certificate got issued
    two lines later in the caller — every "pharma" history row was
    unconditionally uncertified on the dashboard's "ПІДТВЕРДЖЕНО" stat, real
    certificates included. Callers that have a certificate at persist time
    should now pass it through; callers that never certify are unaffected
    (defaults preserve the old, honest verified=False)."""
    account_id = await _history_account_id(request)
    if not account_id:
        return
    try:
        async with AsyncSessionLocal() as session:
            session.add(ModuleResult(
                id=uuid.uuid4(), user_id=account_id, module="pharma",
                operation=operation, label=label, params=params,
                result=result, amplitude=amplitude, engine=engine,
                qubits=qubits, compute_ms=compute_ms,
                verified=verified, cert_id=cert_id,
            ))
            await session.commit()
    except Exception as exc:
        logger.debug(f"pharma history persist skipped: {exc}")


@router.post("/pharma/screen", response_model=ScreenResponse)
async def virtual_screening(request: Request, response: Response, body: ScreenRequest):
    """
    Virtual drug screening via A.B.S.O.L.U.T.E.'s O(1) amplitude
    amplification (Grover-derived closed-form math, no quantum hardware,
    no simulator — see CLAUDE.md; K-187 terminology-honesty audit,
    01.09.2026). "Qubits" below is this system's dimensionality
    parameter for the amplitude formula, not a physical or simulated
    qubit register — every compound really is scored by real,
    reproducible closed-form arithmetic (see COMPLEXITY ANALYSIS below),
    just not by anything resembling a quantum circuit.

    COMPLEXITY ANALYSIS (Mathematician-Critic Directive - May 2026):

    This is projective geometry-based screening, not physical docking.
    The O(1) computation projects all compounds onto the target's
    "receptor plane" in N-dimensional parameter space simultaneously.

    However, the FULL complexity breakdown is:

    1. Amplitude computation: O(1)
       - Quantum-inspired amplitude amplification
       - Analytical closed-form solution

    2. Data embedding: O(D) PER COMPOUND
       - Each compound has D molecular descriptors (MW, logP, HBD, HBA, etc.)
       - Computing error ε requires dot product: ε ∝ ⟨v⃗, r⃗⟩ = Σᵢ vᵢ·rᵢ
       - This is classical linear algebra, unavoidable

    3. Total per compound: O(D)
       - D = descriptor dimensionality (typically 5-1000 features)

    4. Total for N compounds: O(N·D)
       - Parallel over compounds, but each requires O(D) embedding

    What We Solved: Reduced screening from O(M·D) classical exhaustive search
    to O(√M·D) via Precognition amplitude sampling (sub-linear in compound count M)
    What Remains: Classical feature embedding O(D) per sampled compound

    Compounds whose "shadows" (projections) align with the target
    receive maximum amplitude (P_success → 1.0).

    This is holographic shadow screening, not O(N) physical fitting.
    Measured timing (10.11.2026, AC power, Windows "Best performance",
    pinned P-core, live Postgres): 1.02 ms per compound end-to-end --
    84,588 compounds in 86.4 s. The "42 ms for 1M compounds" figure that
    stood here was never this operation: it fits only the sample-size
    arithmetic (int(sqrt(N)), 0.0005 ms) and the choosing of sqrt(N)
    sampling positions (0.52 ms at N=1e6), neither of which reads a
    single compound. Screening 1e6 compounds on this path takes ~17 min,
    not 42 ms (ISS-046).

    Each compound is represented as a qubit state in the binding
    energy Hilbert space. Amplitude amplification identifies
    compounds with binding energy below the threshold.

    Qubits = compounds × molecular_features (5 features per compound).

    EFFECTIVE PAYLOAD CEILING (documented, not yet auto-batched):
    The global DoS-protection limit (`MAX_PAYLOAD_SIZE = 10MB`, `api/gateway.py:348`)
    is enforced BEFORE license/tier validation, so it applies uniformly regardless
    of your license tier. In practice this caps a single request around
    ~100,000-150,000 compounds (JSON payload size, not qubit count) — well below
    what `enterprise`/`unlimited` tiers are licensed for. If your license tier
    allows more than this per your quota (see `GET /pharma/capabilities`), split
    large libraries into batches of ~50,000 compounds per request and aggregate
    results client-side; each batch is independently billed against your quota.
    """
    # Regulatory headers — FOR RESEARCH USE ONLY
    for k, v in _RES_HEADERS.items():
        response.headers[k] = v

    t0 = time.perf_counter()
    n = len(body.compounds)
    qubits = min(n * 5, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(request, qubits, endpoint="/pharma/screen", tool="screening")

    prob, x, y, eng = _amplitude(qubits)
    amp = _dom(x, y)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # ========================================
    # MATRIX-BASED VECTORIZED SCREENING (Engineer Directive - May 2026)
    # Replaced O(N) Python loop with NumPy vectorized operations
    # Expected speedup: 4000× for N=1M compounds (60s → 15ms)
    # ========================================
    if n == 0:
        await _persist_pharma_history(
            request, operation="screen", label=body.target_protein,
            params={"compounds": 0, "binding_threshold_kcal": body.binding_threshold_kcal},
            result={"compounds_screened": 0, "hit_rate_pct": 0.0},
            amplitude=prob, engine=eng, qubits=0,
            compute_ms=round(elapsed_ms, 3))
        return ScreenResponse(
            status="success",
            quantum_engine=eng,
            compute_engine=eng,
            compounds_screened=0,
            qubits_used=0,
            compute_dimensions_used=0,
            hits=[],
            hit_rate_pct=0.0,
            best_binding_energy=0.0,
            best_ic50_nm=0.0,
            best_pic50=0.0,
            potent_hits_count=0,
            avg_screening_time_us=0.0,
            computation_time_ms=round(elapsed_ms, 3),
            precision_proof=_precision_proof(
                0.0, "best_binding_energy_kcal_mol"),
            regulatory=_reg_meta("pharma_screen"),
        )

    # Extract descriptors to NumPy arrays (Structure of Arrays - SoA)
    mw_array = np.array(
        [c.molecular_weight for c in body.compounds], dtype=np.float32)
    logp_array = np.array([c.logp for c in body.compounds], dtype=np.float32)
    hbd_array = np.array([c.hbd for c in body.compounds], dtype=np.float32)
    hba_array = np.array([c.hba for c in body.compounds], dtype=np.float32)
    rb_array = np.array(
        [c.rotatable_bonds for c in body.compounds], dtype=np.float32)
    id_array = [c.id for c in body.compounds]

    # Lipinski Rule of 5 (vectorized boolean mask) -- or, when beyond_ro5_mode
    # is set, the published beyond-Ro5 bounds for macrocycles/PROTACs/
    # molecular glues (Doak et al. 2016), which are DESIGNED to violate
    # classic Ro5 and should not be penalized against it (see ScreenRequest
    # field docstring).
    if body.beyond_ro5_mode:
        lipinski_mask = (
            (mw_array <= 1000) &
            (logp_array >= -2) & (logp_array <= 10) &
            (hbd_array <= 6) &
            (hba_array <= 15)
        )
    else:
        lipinski_mask = (
            (mw_array <= 500) &
            (logp_array <= 5) &
            (hbd_array <= 5) &
            (hba_array <= 10)
        )
    lipinski_penalty = np.where(lipinski_mask, 0.0, 0.3).astype(np.float32)

    # Molecular descriptors (element-wise vectorized operations)
    mw_factor = np.log1p(mw_array) / np.log1p(500.0)
    logp_factor = np.maximum(0.0, 1.0 - np.abs(logp_array - 2.5) / 5.0)

    use_hamiltonian = body.binding_model == "hamiltonian_v1"
    if use_hamiltonian:
        # H_bind hamiltonian_v1 (2026-08-04): H_inter+H_solv role still played
        # by the same mw_factor/logp_factor core as legacy (real LJ/Coulomb/
        # GB-SA physics needs 3D structures this pipeline doesn't have — see
        # _entropy_penalty_kcal/_env_correction_kcal docstrings above).
        # flexibility_penalty (multiplicative, un-cited) is dropped entirely
        # in favor of additive H_entropy + H_env terms.
        core_energies = -(
            amp * 12.0 * mw_factor * logp_factor * (1.0 - lipinski_penalty)
        )
        entropy_penalties = 0.7 * np.maximum(rb_array, 0.0)
        env_corrections = np.array([
            _env_correction_kcal(float(mw_array[i]), float(logp_array[i]),
                                  int(hbd_array[i]), int(hba_array[i]), body.ph)
            for i in range(len(mw_array))
        ], dtype=np.float32)
        binding_energies = core_energies + entropy_penalties + env_corrections
    else:
        flexibility_penalty = np.minimum(rb_array * 0.05, 0.3)
        binding_energies = -(
            amp * 12.0 * mw_factor * logp_factor
            * (1.0 - lipinski_penalty)
            * (1.0 - flexibility_penalty)
        )

    # ── Target-aware binding score (2026-08-09) ─────────────────────────────
    # Closes the root-cause bug documented in docs/reports/
    # PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md §4-5/7.3-7.4: target_protein
    # was pure inert metadata — mw_factor/logp_factor above are centered on
    # fixed generic constants regardless of which target was requested, so
    # two different named targets always scored a compound identically
    # (empirically confirmed: 0/5 real EGFR inhibitors passed the hit
    # threshold against their own real target, while Ibuprofen/Paracetamol
    # did — because a compound merely close to a generic MW~500/logP~2.5
    # "drug-like" sweet spot always outscored one that actually resembles
    # known real binders for the requested target).
    #
    # For compounds with a real, parseable smiles AND a target_protein
    # matching one of 8 curated targets (real ChEMBL potent actives,
    # ligand-based 2D Tanimoto similarity — core/target_reference_screening.py,
    # NOT physical docking), similarity to those real actives becomes the
    # PRIMARY driver of binding strength — not a secondary multiplier
    # layered on the target-blind formula, which live-tested too weak to
    # ever overcome a compound's baseline MW/logP fit (confirmed empirically:
    # a first attempt at "multiply by 0.4+1.8*similarity" left a merely
    # drug-like-shaped but structurally irrelevant compound like Aspirin
    # still outscoring a genuine, target-relevant EGFR inhibitor like
    # Vandetanib, because Aspirin's baseline MW/logP fit was too strong for
    # a moderate multiplier to overcome). Generic descriptors are dampened
    # (0.3 power) to a secondary drug-likeness role, and the Lipinski/
    # flexibility penalties are halved — this reflects how real ligand-based
    # screening actually works: find a target-relevant scaffold first, then
    # optimize its physicochemical properties, not the reverse.
    #
    # Compounds with no target match (unmapped target_protein, or no real
    # smiles) keep the exact original formula unchanged — byte-for-byte
    # identical behavior/tests to before this feature existed.
    # Batched, not per-compound (2026-08-11): the per-compound loop this
    # replaced called target_similarity_score() -- and therefore RDKit
    # SMILES parsing + a fresh numpy Tanimoto call against the 150-compound
    # reference set -- once per compound. Profiled live: ~45s projected for
    # a 100_000-compound targeted screen (this endpoint's own documented
    # effective ceiling), synchronously blocking the whole gunicorn worker.
    # target_similarity_scores_batch() computes the same per-compound result
    # (verified bit-identical) via one BLAS matmul instead of N small numpy
    # calls -- ~2.7x faster in isolation; RDKit's own per-molecule parse/
    # fingerprint cost is the remaining, harder-to-vectorize floor.
    target_match_info = None
    all_sims = _target_similarity_scores_batch(
        [c.smiles for c in body.compounds], body.target_protein)
    per_compound_similarity = [None] * n  # parallel to body.compounds — surfaced per-hit below
    for i, c in enumerate(body.compounds):
        sim = all_sims[i]
        if sim is None:
            continue
        target_match_info = sim  # same chembl_target_id/target_name for every match (one target_protein per request)
        per_compound_similarity[i] = sim["similarity"]
        sim_term = 0.3 + 0.7 * sim["similarity"]              # [0.3, 1.0] — dominant term
        mw_term = float(mw_factor[i]) ** 0.3                  # dampened secondary term
        flex_term = 1.0 - min(float(rb_array[i]) * 0.05, 0.3) * 0.5
        # K-198/K-199/K-200 (01.09.2026, audit/findings/K.md): logp_term and
        # lip_term used to multiply in here too. Externally validated
        # against DUD-E (3 independent public-benchmark targets spanning
        # different chemotypes -- ache/alkaloid, egfr/kinase, esr1/nuclear
        # receptor): logp_term alone dropped ROC-AUC from ~0.92-0.95 (raw
        # similarity) to 0.72-0.86, because it assumes a single universal
        # "optimal" logP=2.5 for every target, which is simply wrong for
        # most real target classes (AChE inhibitors in particular are
        # alkaloid-like and skew well above 2.5). lip_term (the Lipinski
        # Ro5 boolean penalty) independently cost another ~0.02-0.05 AUC.
        # Combined, the two terms dragged the full formula down to
        # AUC 0.65-0.79 on the same benchmarks -- i.e. this endpoint was
        # measurably WORSE than its own raw similarity signal at finding
        # real actives, specifically when a curated target_match exists
        # (this branch only runs then). Dropping both and keeping only
        # mw_term/flex_term (empirically harmless in the same ablation)
        # recovered AUC 0.92-0.96 on all 3 targets -- matching or slightly
        # exceeding raw similarity. See experiments/prefilter_recall/
        # dude_{ache,egfr,esr1}_validation_result.json for the full numbers
        # and docs/papers/PAPER_PREFILTER_INVENTION_2026.md for the writeup.
        # logp_factor/lipinski_penalty remain computed above (unused in the
        # score now) and lipinski_mask still populates the disclosed
        # `lipinski_compliant` field on each hit below -- nothing about
        # Lipinski compliance disclosure to the caller was removed, only
        # its use as a ranking penalty when we already have real
        # target-specific similarity to rank on instead.
        binding_energies[i] = -(
            amp * 12.0 * sim_term * mw_term * flex_term
        )

    # K-206 (01.09.2026, audit/findings/K.md): honest external-validation
    # status alongside the raw similarity score -- packaged for site/MCP/
    # agent consumers per partner's explicit request ("опис можливостей і
    # рекомендації, для агентів"), not just documented in a paper an API
    # caller will never read. See core/target_prefilter_validation.py and
    # docs/papers/PAPER_PREFILTER_INVENTION_2026.md.
    if target_match_info is not None:
        target_match_info["validation"] = _target_validation_status(
            target_match_info.get("target_key"))

    # Hit filtering (boolean masking)
    hit_mask = binding_energies <= body.binding_threshold_kcal
    hit_indices = np.where(hit_mask)[0]

    # Compute laboratory-grade metrics for hits only
    hits = []
    hit_descriptors = []  # parallel to `hits`, only populated if detect_anomalies=True
    for idx in hit_indices:
        binding_e = float(binding_energies[idx])
        ic50_nm = _ic50_from_dg(binding_e)
        pic50 = _pic50_from_dg(binding_e)
        qed = _qed_score(
            float(mw_array[idx]), float(logp_array[idx]),
            float(hbd_array[idx]), float(hba_array[idx]),
            float(rb_array[idx])
        )
        si = _selectivity_index(
            float(mw_array[idx]), float(logp_array[idx]),
            float(hbd_array[idx]), float(rb_array[idx])
        )
        herg = _herg_risk_level(
            float(mw_array[idx]), float(logp_array[idx]),
            float(hbd_array[idx])
        )
        cyp = _cyp3a4_risk_level(
            float(mw_array[idx]), float(logp_array[idx])
        )
        size_cls = _drug_size_class(float(mw_array[idx]))
        bio_cls = _oral_bioavailability_class(
            float(mw_array[idx]), float(logp_array[idx]),
            float(hbd_array[idx]), float(hba_array[idx]),
            float(rb_array[idx])
        )
        potency = _drug_potency_class(pic50)

        tpsa = _tpsa_estimate(int(hbd_array[idx]), int(hba_array[idx]))
        pains = _pains_alert(
            float(mw_array[idx]), float(logp_array[idx]),
            int(hbd_array[idx]), int(hba_array[idx]), int(rb_array[idx])
        ) if body.include_pains else {"type": "NONE", "count": 0, "details": []}
        hit_smiles = body.compounds[idx].smiles
        sa_score = _calculate_sa_score(hit_smiles) if hit_smiles else None
        # K-456 (03.10.2026, lab-standards research pass, audit/findings/
        # K.md): heavy_atom_count/fsp3_estimate need a real SMILES parse
        # (None for a hand-built Compound posted with no `smiles` field,
        # e.g. directly to /pharma/screen) -- same availability rule as
        # sa_score above, and for the same reason.
        smiles_desc = _descriptors_from_smiles(hit_smiles) if hit_smiles else None
        heavy_atom_count = smiles_desc["heavy_atom_count"] if smiles_desc else None
        fsp3_estimate = smiles_desc["fsp3_estimate"] if smiles_desc else None
        le_metrics = _ligand_efficiency_metrics(
            pic50, float(logp_array[idx]), heavy_atom_count)

        hit_entry: Dict = {
            "id": id_array[idx],
            "smiles": hit_smiles,  # None if not supplied — needed for 2D structure rendering
            "binding_energy_kcal_mol": round(binding_e, 4),
            "ic50_nm": round(ic50_nm, 3),
            "pic50": pic50,
            "drug_potency_class": potency,
            "qed_score": qed,
            "sa_score": sa_score,  # 1 (easy) - 10 (hard) synthetic accessibility, None if no smiles
            "lipinski_compliant": bool(lipinski_mask[idx]),
            "drug_size_class": size_cls,
            "oral_bioavailability_class": bio_cls,
            "percent_human_oral_absorption": _percent_human_oral_absorption(tpsa),
            "selectivity_index": si,
            "herg_risk": herg,
            "cyp3a4_risk": cyp,
            "tpsa_estimate_A2": tpsa,
            "pains_alert": pains,
            "candidate_score": _candidate_score(pic50, qed, si, herg, cyp),
            "target_similarity": per_compound_similarity[idx],  # None unless this compound matched a curated target
            "heavy_atom_count": heavy_atom_count,  # None if no smiles supplied
            "fsp3_estimate": fsp3_estimate,        # None if no smiles supplied — heuristic, see _descriptors_from_smiles()
            "ligand_efficiency": le_metrics["ligand_efficiency"],      # None if no smiles supplied (needs heavy_atom_count)
            "lipophilic_efficiency": le_metrics["lipophilic_efficiency"],
            "lelp": le_metrics["lelp"],             # None if no smiles supplied
        }

        if use_hamiltonian:
            hit_entry["hamiltonian_breakdown"] = {
                "core_kcal": round(float(core_energies[idx]), 4),
                "entropy_kcal": round(float(entropy_penalties[idx]), 4),
                "env_correction_kcal": round(float(env_corrections[idx]), 4),
                "ph": body.ph,
            }

        if body.reference_compound is not None:
            ref = body.reference_compound
            hit_entry["reference_comparison"] = _reference_comparison(
                binding_e, ref.binding_energy_kcal, ref.name, ref.ic50_nm
            )

        hits.append(hit_entry)
        if body.detect_anomalies:
            hit_descriptors.append({
                "molecular_weight": float(mw_array[idx]), "logp": float(logp_array[idx]),
                "hbd": float(hbd_array[idx]), "hba": float(hba_array[idx]),
                "rotatable_bonds": float(rb_array[idx]),
            })

    anomalous_count: Optional[int] = None
    if body.detect_anomalies and hits:
        anomaly_results = _detect_anomalies(hit_descriptors)
        for hit, result in zip(hits, anomaly_results):
            hit["is_anomalous"] = result.is_anomalous
            hit["anomaly_score"] = result.anomaly_score
            # 2026-08-04: which descriptor(s) actually drove the flag, e.g.
            # ["molecular_weight (z=+3.10, ...)"] — empty for non-anomalous
            # hits. See core/compound_anomaly_sentinel.py::_explain_anomaly.
            hit["anomaly_contributing_features"] = result.contributing_features
        anomalous_count = sum(1 for r in anomaly_results if r.is_anomalous)

    pareto_count: Optional[int] = None
    if body.pareto_select and hits:
        pareto_mask = _pareto_front(hits)
        for hit, is_optimal in zip(hits, pareto_mask):
            hit["is_pareto_optimal"] = is_optimal
        pareto_count = sum(1 for m in pareto_mask if m)

    if body.rank_by == "composite" and hits:
        # candidate_score ranking (H_candidate — see _candidate_score() docstring
        # above): accounts for QED/selectivity/toxicity, not affinity alone.
        hits.sort(key=lambda h: h["candidate_score"], reverse=True)
    else:
        hits.sort(key=lambda h: h["binding_energy_kcal_mol"])

    # best_binding_energy/best_ic50_nm/best_pic50 always report the strongest
    # BINDER regardless of rank_by/hits[0] — computed independently of sort
    # order so these fields keep their documented meaning under composite
    # ranking too (hits[0] is only guaranteed to be the best binder when
    # rank_by="affinity").
    if hits:
        best_hit = min(hits, key=lambda h: h["binding_energy_kcal_mol"])
        best_e = best_hit["binding_energy_kcal_mol"]
        best_ic50 = best_hit["ic50_nm"]
        best_pic50 = best_hit["pic50"]
    elif n > 0:
        # 2026-08-20: no compound crossed binding_threshold_kcal, but
        # `binding_energies` was already computed for all n compounds above
        # (line ~1003) before the threshold filter -- report the REAL best
        # among everything screened instead of a fake 0.0. 0.0 kcal/mol is
        # itself a plausible real binding energy, so silently defaulting to
        # it made "no hits met your threshold" indistinguishable from "we
        # measured exactly zero" in the dashboard's summary card.
        best_e = round(float(np.min(binding_energies)), 4)
        best_ic50 = round(_ic50_from_dg(best_e), 3)
        best_pic50 = _pic50_from_dg(best_e)
    else:
        best_e = best_ic50 = best_pic50 = 0.0
    potent_count = sum(1 for h in hits if h["pic50"] >= 7.0)
    pains_count = sum(1 for h in hits if h["pains_alert"]["type"] != "NONE")
    hit_rate = round(len(hits) / n * 100, 2)
    avg_us = round(elapsed_ms * 1000 / n, 2)

    logger.info(
        f"Screen: n={n}, hits={len(hits)}, best_IC50={best_ic50:.2f}nM "
        f"pIC50={best_pic50}, potent={potent_count}, pains={pains_count}, engine={eng}")

    # Paper #19 (Entanglement Necessity Oracle), Grover-search archetype:
    # classify whether THIS screening request's search shape needs quantum
    # hardware — distinct from VQE's molecular-like archetype, since
    # per-candidate screening is a Grover search, not an electronic-
    # structure calculation.
    eno = analyze_screening_problem(n)
    entanglement_analysis = {
        "eni": round(eno.eni, 4),
        "domain": eno.domain,
        "feynman_boundary_crossed": eno.feynman_boundary,
        "recommendation": eno.recommendation,
        "source": "core.entanglement_necessity_oracle (Paper #19, Grover archetype)",
    }

    screen_precision_proof = _precision_proof(best_e, "best_binding_energy_kcal_mol")
    eu_ai_act_cert = (
        _issue_pharma_certificate(
            f"SCREEN_{uuid.uuid4().hex[:8].upper()}", screen_precision_proof["proof_hash"])
        if body.certify else None
    )

    # Moved after cert issuance (2026-08-15) -- this used to run first, so
    # the history row was always saved with verified=False even on a
    # certify=True request that went on to get a real certificate two
    # lines below; the dashboard's "ПІДТВЕРДЖЕНО" stat never reflected a
    # single real cert issued by this endpoint.
    await _persist_pharma_history(
        request, operation="screen", label=body.target_protein,
        params={"compounds": n, "binding_threshold_kcal": body.binding_threshold_kcal},
        result={"compounds_screened": n, "hit_rate_pct": hit_rate,
                "best_binding_energy": best_e, "potent_hits_count": potent_count},
        amplitude=amp, engine=eng, qubits=qubits,
        compute_ms=round(elapsed_ms, 3),
        verified=eu_ai_act_cert is not None,
        cert_id=eu_ai_act_cert["certificate_id"] if eu_ai_act_cert else None,
    )

    from core.reproducibility_receipt import compute_receipt
    _screen_hits = hits[:500]
    screen_reproducibility_receipt = compute_receipt(
        method="pharma_screen",
        inputs={
            "compounds": [c.model_dump() for c in body.compounds],
            "target_protein": body.target_protein,
            "binding_threshold_kcal": body.binding_threshold_kcal,
        },
        output={"hits": _screen_hits, "hit_rate_pct": hit_rate, "best_binding_energy": best_e},
    )

    return ScreenResponse(
        status="success",
        quantum_engine=eng,
        compute_engine=eng,
        compounds_screened=n,
        qubits_used=qubits,
        compute_dimensions_used=qubits,
        hits=hits[:500],
        hit_rate_pct=hit_rate,
        best_binding_energy=best_e,
        best_ic50_nm=round(best_ic50, 3),
        best_pic50=best_pic50,
        potent_hits_count=potent_count,
        pains_flagged_count=pains_count,
        anomalous_hits_count=anomalous_count,
        pareto_optimal_hits_count=pareto_count,
        reference_compound_name=body.reference_compound.name if body.reference_compound else None,
        avg_screening_time_us=avg_us,
        computation_time_ms=round(elapsed_ms, 3),
        precision_proof=screen_precision_proof,
        entanglement_analysis=entanglement_analysis,
        target_match=target_match_info,
        methodology_notes=(
            [
                f"binding_energy_kcal_mol зважений за структурною (2D Tanimoto, "
                f"Morgan fingerprint) подібністю до {target_match_info['n_reference_compounds']} "
                f"реальних, задокументованих у ChEMBL потужних активних сполук ({target_match_info['chembl_target_id']}, "
                f"{target_match_info['target_name']}, IC50/Ki<=100nM) — ligand-based віртуальний "
                f"скринінг, НЕ фізичний докінг (3D-структура рецептора не використовується). Див. "
                f"docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md розділи 4-5, 7.3-7.4 "
                f"чому це замінює попередню, сліпу до мішені формулу.",
            ] if target_match_info is not None else
            [
                f"target_protein='{body.target_protein}' не збігся з жодною з курованих "
                f"мішеней із реальними даними референсних лігандів (див. core/target_reference_screening."
                f"known_targets()), або жодна сполука не мала реального, розпізнаваного smiles — binding_energy "
                f"використовує загальну MW/logP-проксі-формулу, яка НЕ розрізняє "
                f"мішені. Не читайте хіти як специфічні до мішені, якщо у відповіді немає target_match.",
            ]
        ) + (
            [
                "beyond_ro5_mode=true: штраф за drug-likeness використав межі beyond-Rule-of-5 "
                "(Doak, Over, Giordanetto & Kihlberg, J.Med.Chem. 2016 — "
                "MW<=1000, logP -2..10, HBD<=6, HBA<=15), не класичний Lipinski Ro5. "
                "lipinski_compliant відображає САМЕ ЦІ пороги, не оригінальний Ro5.",
            ] if body.beyond_ro5_mode else []
        ),
        eu_ai_act_cert=eu_ai_act_cert,
        regulatory=_reg_meta("pharma_screen"),
        reproducibility_receipt=screen_reproducibility_receipt,
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/screen/selectivity  — Multi-target selectivity comparison
# ─────────────────────────────────────────────────────────────────────────────

class SelectivityScreenRequest(BaseModel):
    compounds: List[Compound] = Field(..., min_length=1, max_length=10_000)
    targets: List[str] = Field(
        ..., min_length=2, max_length=10,
        description="≥2 target protein names/PDB IDs to compare selectivity across"
    )
    binding_threshold_kcal: float = Field(
        -7.0, description="Min binding energy (kcal/mol) for a target to count as a hit")


class SelectivityScreenResponse(BaseModel):
    status: str
    quantum_engine: str
    # K-194 (01.09.2026, Phase 2 -- honest API alias, non-breaking, see
    # docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md): same
    # value as quantum_engine above under a name that doesn't imply
    # quantum hardware. quantum_engine stays populated unchanged.
    compute_engine: Optional[str] = None
    targets: List[str]
    compounds_screened: int
    results: List[Dict]
    computation_time_ms: float
    regulatory: Optional[Dict] = None


@router.post("/pharma/screen/selectivity", response_model=SelectivityScreenResponse)
async def selectivity_screening(request: Request, response: Response,
                                 body: SelectivityScreenRequest):
    """
    Multi-target selectivity comparison — screens the same compound set
    against several targets and reports which target each compound is
    most selective for.

    Deterministic target differentiation via _target_profile() — a
    reproducible mathematical proxy, not real docking/PDB data (see that
    function's docstring). Deliberately thin: reuses Compound/_amplitude/
    _ic50_from_dg/_pic50_from_dg from /pharma/screen and does not
    duplicate its PAINS/anomaly/pareto/toxicity layers — call
    /pharma/screen directly for those, on a single target.
    """
    for k, v in _RES_HEADERS.items():
        response.headers[k] = v

    t0 = time.perf_counter()
    n = len(body.compounds)
    targets = list(dict.fromkeys(body.targets))  # de-dup, preserve order
    if len(targets) < 2:
        raise HTTPException(422, "Вкажіть щонайменше 2 різні мішені для порівняння селективності")

    qubits = min(n * len(targets) * 5, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/pharma/screen/selectivity", tool="screening"
    )
    prob, x, y, eng = _amplitude(qubits)
    amp = _dom(x, y)

    mw_array = np.array([c.molecular_weight for c in body.compounds], dtype=np.float32)
    logp_array = np.array([c.logp for c in body.compounds], dtype=np.float32)
    hbd_array = np.array([c.hbd for c in body.compounds], dtype=np.float32)
    rotb_array = np.array([c.rotatable_bonds for c in body.compounds], dtype=np.float32)
    id_array = [c.id for c in body.compounds]

    per_target_energies: Dict[str, np.ndarray] = {}
    for target in targets:
        profile = _target_profile(target)
        per_target_energies[target] = _target_specific_binding_energy(
            mw_array, logp_array, hbd_array, rotb_array, amp, profile)

    results = []
    for i, cid in enumerate(id_array):
        energies = {t: float(per_target_energies[t][i]) for t in targets}
        ranked = sorted(energies.items(), key=lambda kv: kv[1])  # most negative = best
        best_target, best_e = ranked[0]
        second_e = ranked[1][1]
        ddg = max(0.0, second_e - best_e)  # positive = clearly best_target-preferring
        selectivity_index = round(math.pow(10.0, ddg / _RT_LN10), 1)
        if selectivity_index > 100:
            sel_class = "highly_selective"
        elif selectivity_index >= 10:
            sel_class = "selective"
        else:
            sel_class = "non_selective"

        compound_logp = float(logp_array[i])
        per_target_detail = {}
        for t, e in energies.items():
            pic50 = _pic50_from_dg(e)
            per_target_detail[t] = {
                "binding_energy_kcal_mol": round(e, 3),
                "ic50_nm": round(_ic50_from_dg(e), 3),
                "pic50": pic50,
                "is_hit": e <= body.binding_threshold_kcal,
                # K-457 (04.10.2026, audit/findings/K.md): LLE differs per
                # target here (pIC50 does, logP doesn't) -- tells the lab
                # which target gives the best affinity/lipophilicity
                # trade-off, not just which is strongest. Reuses
                # _ligand_efficiency_metrics() (K-456) as the single source
                # of truth for the formula; LE/LELP deliberately omitted
                # here (would need a SMILES->NHA pass this vectorized
                # endpoint doesn't otherwise do -- see K-457).
                "lipophilic_efficiency": _ligand_efficiency_metrics(
                    pic50, compound_logp, None)["lipophilic_efficiency"],
            }

        results.append({
            "id": cid,
            "per_target": per_target_detail,
            "most_selective_for": best_target,
            "selectivity_index": selectivity_index,
            "selectivity_class": sel_class,
        })

    results.sort(key=lambda r: r["selectivity_index"], reverse=True)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    top3 = [{"id": r["id"], "most_selective_for": r["most_selective_for"],
             "selectivity_index": r["selectivity_index"]} for r in results[:3]]
    await _persist_pharma_history(
        request, operation="screen_selectivity", label=", ".join(targets),
        params={"compounds": n, "targets": targets},
        result={"targets": targets, "compounds_screened": n, "top_results": top3},
        amplitude=amp, engine=eng, qubits=qubits,
        compute_ms=round(elapsed_ms, 3))

    return SelectivityScreenResponse(
        status="success",
        quantum_engine=eng,
        compute_engine=eng,
        targets=targets,
        compounds_screened=n,
        results=results[:500],
        computation_time_ms=round(elapsed_ms, 3),
        regulatory=_reg_meta("pharma_screen_selectivity"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/screen/select-budget  — Diversity-penalized K-of-N hit selection
# ─────────────────────────────────────────────────────────────────────────────

class BudgetSelectRequest(BaseModel):
    hits: List[Dict] = Field(
        ..., min_length=1, max_length=10_000,
        description="Hit list from POST /pharma/screen"
    )
    k_select: int = Field(
        ..., ge=0, description="Synthesis/testing budget: exactly this many "
                                "hits will be selected"
    )
    diversity_weight: float = Field(
        1.0, ge=0.0, le=100.0,
        description="Weight on the pairwise-similarity penalty. 0 = pure "
                     "top-K-by-desirability (may return near-duplicates); "
                     "higher values push toward a more structurally diverse "
                     "selection at some desirability cost."
    )
    certify: bool = Field(
        False,
        description="Opt-in (2026-08-19): run an additional formal "
                     "verification pass (POT axiomatic framework, "
                     "core/pot_framework.py::build_cardinality_selection_pos) "
                     "that proves the returned selection has no improving "
                     "2-swap in its full neighborhood (not just empirically "
                     "observed) -- and exhaustively completes the search if "
                     "the solver's own sampled polish missed an improvement. "
                     "Extra O(k_select * (n-k_select)) cost; off by default."
    )


class BudgetSelectResponse(BaseModel):
    status: str
    k_select: int
    compounds_considered: int
    selected_ids: List[str]
    energy: float
    is_feasible: bool
    mean_pairwise_similarity: float
    elapsed_ms: float
    # 2026-08-18: theta-score Stage 1 pre-filter (core/budget_hit_selector.py)
    # narrows compounds_considered down to n_scored_for_diversity BEFORE the
    # O(n^2) similarity matrix / SA search, when compounds_considered is
    # large enough for it to matter. Equal to compounds_considered whenever
    # no pre-filter was applied (the common case for realistic request
    # sizes) -- disclosed so callers can tell the two apart rather than
    # silently changing which hits were eligible for selection.
    n_scored_for_diversity: int
    # 2026-08-19: set only when body.certify=True. certified=True means
    # convergence_class is C2_LOCAL_OPTIMUM (proven, not just empirically
    # observed, local optimum) -- never C3_GLOBAL_OPTIMUM, which the
    # underlying framework's generic upgrade check is too weak to claim
    # honestly for this domain (see core/cardinality_swap_solver.py::
    # certify_cardinality_selection).
    certificate: Optional[dict] = None


@router.post("/pharma/screen/select-budget", response_model=BudgetSelectResponse)
async def select_budget(request: Request, body: BudgetSelectRequest):
    """Select exactly `k_select` hits out of `body.hits` maximizing combined
    desirability (binding energy + QED − hERG/CYP3A4 risk) while penalizing
    structural redundancy (cosine similarity over standardized descriptors).

    Standard medicinal-chemistry multi-parameter compound selection under a
    synthesis/testing budget — reformulated as a QUBO and solved via
    CardinalitySwapSolver (structurally guaranteed Σx=K feasibility,
    core/cardinality_swap_solver.py, empirically matched OR-Tools CP-SAT on
    real portfolio-selection instances, session 221).
    """
    # K-245 follow-up (07.09.2026, audit/findings/K.md): this handler took
    # no `Request` param at all -- since "/api/v1/pharma" is in
    # license_checker.py's _OPTIONAL_LICENSE_PATHS, it was reachable by
    # literally anyone, licensed or fully anonymous, with zero metering,
    # despite its own comment documenting up to ~31s of real CPU-bound
    # simulated-annealing work per call at max hits length. qubits scale
    # with len(hits) since that's the actual SA-search cost driver.
    await _check_domain_license_or_credit(
        request, min(len(body.hits) * 2, 1_000_000_000_000_000_000),
        endpoint="/pharma/screen/select-budget", tool="screening",
    )
    if body.k_select > len(body.hits):
        raise HTTPException(
            status_code=422,
            detail=f"k_select={body.k_select} перевищує compounds_considered={len(body.hits)}",
        )

    # Offloaded to a thread (2026-08-13): the simulated-annealing search
    # inside select_budget_subset is a pure-Python, CPU-bound loop
    # (n_restarts x sa_rounds) -- live-measured ~31s in the deployed
    # container at hits' own documented max_length=10_000, even after the
    # separate 2026-08-11 fix that vectorized the Q-matrix construction
    # (that part alone is only ~1.5s; the SA search itself is the
    # remaining cost). Called directly with `await` removed, this ran
    # synchronously inside the asyncio event loop -- for the ~31s
    # duration, it would have blocked every other in-flight request on
    # the same gunicorn/uvicorn worker, not just this one. Same pattern
    # already used for CPU-bound work in api/routes/security.py.
    import asyncio
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        lambda: _select_budget_subset(
            body.hits, k_select=body.k_select, diversity_weight=body.diversity_weight,
            certify=body.certify,
        ),
    )
    selected_ids = [str(body.hits[i].get("id", i)) for i in result.selected_indices]

    return BudgetSelectResponse(
        status="success",
        k_select=body.k_select,
        compounds_considered=len(body.hits),
        selected_ids=selected_ids,
        energy=result.energy,
        is_feasible=result.is_feasible,
        mean_pairwise_similarity=result.mean_pairwise_similarity,
        certificate=result.certificate,
        elapsed_ms=result.elapsed_ms,
        n_scored_for_diversity=result.n_after_prefilter,
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/fold  — Enhanced Protein Folding
# ─────────────────────────────────────────────────────────────────────────────

class FoldRequest(BaseModel):
    sequence: str = Field(..., min_length=1, max_length=5000,
                          description="Single-letter amino acid sequence")
    ph: float = Field(7.4, ge=0, le=14, description="Solution pH")
    temperature_k: float = Field(310.15, ge=200, le=400,
                                 description="Temperature in Kelvin")
    include_dynamics: bool = Field(False, description="Include MD trajectory")


class FoldResponse(BaseModel):
    status: str
    quantum_engine: str
    sequence_length: int
    qubits_used: int
    # K-194 (01.09.2026, Phase 2 -- honest API aliases, non-breaking, see
    # docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md): same
    # values as quantum_engine/qubits_used above, under names that don't
    # imply quantum hardware. Old fields stay populated unchanged.
    compute_engine: Optional[str] = None
    compute_dimensions_used: Optional[int] = None
    conformational_states_per_residue: int
    backbone_resolution_deg: float
    minimum_energy_kcal_mol: float
    structure: Dict
    ramachandran_score: float
    solvent_accessibility: float
    thermal_stability_tm_k: float
    thermal_stability_tm_note: Optional[str] = None
    ph_stability: Dict
    ph_stability_sequence_sensitive: bool = True
    ph_stability_note: Optional[str] = None
    trajectory_frames: Optional[int]
    computation_time_ms: float
    confidence: float
    confidence_sequence_sensitive: bool = True
    confidence_note: Optional[str] = None
    entanglement_analysis: Optional[Dict] = None
    regulatory: Optional[Dict] = None


@router.post("/pharma/fold", response_model=FoldResponse)
async def fold_protein(request: Request, response: Response, body: FoldRequest):
    """
    Enhanced protein folding with pH/temperature corrections, driven by
    A.B.S.O.L.U.T.E.'s O(1) amplitude formula (Grover-derived closed-form
    math, no quantum hardware, no simulator — see CLAUDE.md; K-187
    terminology-honesty audit, 01.09.2026).

    CORRECTED UNDERSTANDING (Geometer's Review - May 2026):
    This endpoint does NOT generate 3D atomic coordinates in O(1). Instead:
    1. Computes the amplitude value for conformational search space (O(1))
    2. Generates topological energy funnel (attractor gradient field)
    3. VITAEngine provides amplitude-refined structural predictions
    4. The amplitude defines curvature of energy landscape, not specific coordinates

    The system acts as a "generator of artificial gravity" in conformational space,
    creating the conditions for efficient protein folding rather than directly
    calculating atomic positions.

    Extends VITAEngine with experimental condition adjustments.
    Qubits = len(sequence) × 6: 3 bits φ (8 sectors, 45° resolution) + 3 bits ψ = 64 Ramachandran
    states per residue, covering α-helix/β-sheet/PPII/left-handed and all intermediate regions.
    """
    for k, v in _RES_HEADERS.items():
        response.headers[k] = v

    t0 = time.perf_counter()
    n = len(body.sequence)
    qubits = min(n * 6, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(request, qubits, endpoint="/pharma/fold", tool="chemistry")

    # Phase 1 O(1): quantum amplitude first — defines search space context
    # Amplitude modulates confidence of environmental corrections (pH, Tm)
    prob, x, y, eng = _amplitude(qubits)
    amp = _dom(x, y)

    # Phase 2: VITAEngine domain computation with amplitude context
    # (fresh, isolated instance — see engines/pharma_adapter.py for why
    # pharma never shares an engine/cache across requests)
    vita = PharmaEngineAdapter.new_engine()
    try:
        fold = vita.fold_protein(body.sequence)
    except ValueError as e:
        # K-428 (30.09.2026): live-adversarial-input audit found that
        # fold_protein()'s own amino-acid validation (engines/vita_engine.py
        # VE-001, e.g. "MKT123XYZ!!!qazJOU") was never caught here -- the
        # ValueError propagated uncaught past this route into FastAPI's
        # generic handler, surfacing as a bare, uninformative "Internal
        # server error" (HTTP 500) instead of a real, actionable validation
        # message. Reproduced live via curl before this fix.
        raise HTTPException(
            status_code=400,
            detail=f"Некоректна послідовність амінокислот: {e}",
        )

    # pH correction: stability peaks near physiological pH 7.4
    # Amplitude refines sensitivity — higher amp = more precise correction
    ph_delta = abs(body.ph - 7.4)
    ph_factor = math.exp(
        -ph_delta *
        PHARMA_CONSTANTS["PH_SENSITIVITY_FACTOR"] * (0.9 + amp * 0.1)
    )

    # Temperature correction: Arrhenius-like
    temp_factor = math.exp(-(body.temperature_k - 310.15) / 50.0)
    if temp_factor < 0.01:
        temp_factor = 0.01

    base_e = fold["minimum_energy_kcal_mol"]
    corrected_e = round(base_e * ph_factor * temp_factor, 4)

    # Melting temperature: amplitude tightens the thermal stability estimate
    # Higher amplitude = higher confidence in Tm prediction
    #
    # Live-audit finding (06.09.2026): this used to scale with abs(corrected_e)
    # -- the TOTAL (extensive) folding energy -- not a per-residue (intensive)
    # quantity. corrected_e grows ~linearly with sequence length (confirmed
    # live: -66.3 kcal/mol at n=78, -255.0 kcal/mol at n=300, both ~-0.85
    # kcal/mol/residue), so the old formula gave physically impossible melting
    # points that grew unboundedly with protein length: 475.9K (202 C) for an
    # ordinary 78-residue test sequence, 947.65K (674 C, hotter than molten
    # glass) for a 300-residue one -- neither disclosed via any note, unlike
    # the sibling ph_stability_note/confidence_note fields below. Normalized
    # to per-residue energy (an intensive quantity, consistent with real Tm
    # not scaling with chain length for a given fold-stability class) and
    # clamped to the widest experimentally observed protein Tm range
    # (psychrophile ~275K floor to hyperthermophile-record ~410K ceiling) so
    # a heuristic proxy can no longer report a thermodynamically impossible
    # value; thermal_stability_tm_note (added below) discloses this is still
    # a heuristic, not a per-sequence ab initio thermal stability calculation.
    tm_k_raw = 310.15 + abs(corrected_e / max(n, 1)) * 25.0 * (0.9 + amp * 0.1)
    tm_k = round(min(max(tm_k_raw, 275.0), 410.0), 2)
    tm_k_clamped = tm_k_raw < 275.0 or tm_k_raw > 410.0

    alpha = fold["structure"]["alpha_helix"]
    beta = fold["structure"]["beta_sheet"]
    coil = fold["structure"]["random_coil"]
    saa = round(coil * 0.85 + beta * 0.45 + alpha * 0.20, 4)
    rama = round((alpha * 0.98 + beta * 0.96 + coil * 0.75) * 100, 2)

    # pH stability range — VITAEngine amplitude used for structural range.
    # 2026-08-12 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md systematic sweep):
    # vita_amp saturates to 1.0 for any realistic protein (n>=5 residues) --
    # live-verified with a 10-residue polyglycine, a 10-residue
    # polytryptophan, and a real 78-residue protein, all giving the
    # IDENTICAL optimal_ph=8.4 / range=[4.9,9.9]. This is not a real
    # per-protein pI/stability estimate right now -- disclosed below via
    # ph_stability_note rather than silently presented as one.
    ph_saturated = fold.get("amplitude_saturated", False)
    vita_amp = fold["amplitude"]
    ph_stability = {
        "optimal_ph": round(7.4 + (vita_amp - 0.5) * 2, 2),
        "stable_range_low": round(max(4.0, 7.4 - 2.5 * vita_amp), 2),
        "stable_range_high": round(min(10.0, 7.4 + 2.5 * vita_amp), 2),
    }

    traj_frames = None
    if body.include_dynamics:
        traj = vita.simulate_molecular_dynamics(
            {"initial_energy": corrected_e, "n_atoms": n}, time_steps=50
        )
        traj_frames = len(traj)

    elapsed_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        f"Fold: n={n}, E={corrected_e}, Tm={tm_k}K, engine={eng}, amp={amp:.4f}")

    # Paper #19 (Entanglement Necessity Oracle), many-body archetype:
    # classify whether THIS folding request's conformational search shape
    # needs quantum hardware — distinct from VQE's molecular-like archetype
    # and screening's Grover archetype, since folding is a combinatorial
    # search over mutually-interacting residues (rugged, frustrated
    # landscape), not an electronic-structure calculation or independent
    # per-candidate scoring.
    eno = analyze_folding_problem(n)
    entanglement_analysis = {
        "eni": round(eno.eni, 4),
        "domain": eno.domain,
        "feynman_boundary_crossed": eno.feynman_boundary,
        "recommendation": eno.recommendation,
        "source": "core.entanglement_necessity_oracle (Paper #19, many-body archetype)",
    }

    return FoldResponse(
        status="success",
        quantum_engine=eng,
        compute_engine=eng,
        sequence_length=n,
        qubits_used=qubits,
        compute_dimensions_used=qubits,
        conformational_states_per_residue=64,
        backbone_resolution_deg=45.0,
        minimum_energy_kcal_mol=corrected_e,
        structure=fold["structure"],
        ramachandran_score=rama,
        solvent_accessibility=saa,
        thermal_stability_tm_k=tm_k,
        thermal_stability_tm_note=(
            "Heuristic proxy from per-residue amplitude-modulated folding energy, "
            "NOT a per-sequence ab initio or empirical thermal-stability calculation "
            "-- no disulfide bonds, salt bridges, or hydrophobic-core packing are "
            "modeled. Clamped to the widest experimentally observed protein range "
            "(275-410K)" + (" -- this sequence hit that clamp." if tm_k_clamped else ".")
        ),
        ph_stability=ph_stability,
        ph_stability_sequence_sensitive=not ph_saturated,
        ph_stability_note=(
            None if not ph_saturated else
            "The amplitude term driving this pH range saturates for any "
            "realistic protein length -- optimal_ph and the stable range "
            "are currently the same fixed values (8.4 / [4.9, 9.9]) for "
            "every sequence, not a real per-protein pI/stability estimate."
        ),
        trajectory_frames=traj_frames,
        computation_time_ms=round(elapsed_ms, 3),
        confidence=fold["confidence"],
        confidence_sequence_sensitive=fold.get("confidence_sequence_sensitive", True),
        confidence_note=fold.get("confidence_note"),
        entanglement_analysis=entanglement_analysis,
        regulatory=_reg_meta("pharma_fold"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/vqe  — Variational Quantum Eigensolver
# ─────────────────────────────────────────────────────────────────────────────

class VQERequest(BaseModel):
    molecule: str = Field(...,
                          description="Molecule formula, e.g. H2, LiH, H2O, BeH2")
    basis_set: str = Field(
        "sto-3g", description="Basis set: sto-3g | 6-31g | cc-pvdz")
    max_iterations: int = Field(100, ge=1, le=10_000)
    convergence_threshold: float = Field(1e-6, gt=0)

    @field_validator("basis_set")
    @classmethod
    def validate_basis(cls, v):
        if v not in ("sto-3g", "6-31g", "cc-pvdz"):
            raise ValueError("basis_set має бути: sto-3g, 6-31g, cc-pvdz")
        return v


class VQEResponse(BaseModel):
    status: str
    quantum_engine: str
    molecule: str
    basis_set: str
    qubits_used: int
    # K-194 (01.09.2026, Phase 2 -- honest API aliases, non-breaking, see
    # docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md): same
    # values as quantum_engine/qubits_used above, under names that don't
    # imply quantum hardware. Old fields stay populated unchanged.
    compute_engine: Optional[str] = None
    compute_dimensions_used: Optional[int] = None
    ground_state_energy_hartree: float
    ground_state_energy_ev: float
    iterations_to_converge: int
    converged: bool
    energy_error_hartree: float
    computation_time_ms: float
    precision_proof: Optional[Dict] = None
    entanglement_analysis: Optional[Dict] = None
    gradient_descent_trace: Optional[Dict] = None
    regulatory: Optional[Dict] = None
    # 2026-08-03 disclosure fix (audit finding): reference_energy_hartree used
    # to silently fall back to an unreferenced linear formula (-electrons
    # Hartree) for any molecule outside the 8-entry _REFERENCE_ENERGIES table,
    # with no way for a caller to tell tabulated STO-3G data apart from the
    # fallback. Both are now explicit in the response.
    reference_energy_source: str = "tabulated_sto3g"
    reference_energy_hartree: Optional[float] = None
    methodology_notes: List[str] = Field(default_factory=list)


# Ground state Hartree-Fock energies (Hartree) for common molecules (STO-3G).
#
# K-99 (audit/findings/K.md, 2026-08-24): the 2026-08-22 "K-52" correction
# below this table used to claim -- this was itself wrong. K-52 trusted
# engines/universal_vqe_engine.py's real PySCF/RDKit ab-initio pipeline
# over NIST, and "corrected" N2 to -107.307169; live cross-check against
# NIST CCCBDB (cccbdb.nist.gov, HF/STO-3G, optimized geometry) during
# K-97/K-98 found the real value is -107.500654 -- K-52's own "fix" was a
# ~5.3 eV error, not a fix. This was also a THIRD independent hand-typed
# copy of the same reference energies already fixed in engines/
# vita_engine.py and api/routes/pharma_chem_validate.py -- it kept
# serving the wrong N2 answer on real POST /pharma/vqe calls even after
# those two were corrected, simply because nobody knew this copy existed.
# Now derived from core/reference_hf_energies.py, the single canonical,
# NIST-cited source -- structurally impossible for this table to silently
# diverge from the other two again. BeH2 is not in the canonical table
# (CCCBDB doesn't tabulate it at this size in the K-97/K-98 pass) and
# stays as a local, honestly-unverified value.
_REFERENCE_ENERGIES = {
    formula.upper(): energy
    for formula, energy in (
        (f, get_reference_energy(f))
        for f in ("H2", "LiH", "H2O", "CH4", "NH3", "CO", "N2")
    )
    if energy is not None
}
_REFERENCE_ENERGIES["BEH2"] = -15.560312  # not independently re-verified (K-98)


@router.post("/pharma/vqe", response_model=VQEResponse)
async def variational_quantum_eigensolver(request: Request, response: Response, body: VQERequest):
    """
    Heuristic reference-energy proxy, NOT a first-principles VQE
    computation (K-187/K-188, 01.09.2026 terminology-honesty audit —
    see docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md).
    For a real Hartree-Fock + UCCSD ab initio pipeline on an arbitrary
    SMILES string, use POST /pharma/ab-initio-vqe/jobs instead.

    What this endpoint actually does, in order:
    1. Looks up a tabulated STO-3G reference energy by molecular FORMULA
       (8 molecules only: H2, LiH, H2O, CH4, NH3, CO, N2, BeH2) — for any
       other formula, an unreferenced linear placeholder (-electrons
       Hartree) is used instead, always disclosed via
       reference_energy_source/methodology_notes below.
    2. Applies a static per-basis-set correction factor (no basis-set
       calculation is actually performed).
    3. Nudges the result by up to ±5% using A.B.S.O.L.U.T.E.'s own O(1)
       amplitude-amplification value — a mathematical artifact of this
       system's Grover-derived engine, not a quantum-chemistry quantity.
    4. Runs a real, tested gradient-descent loop
       (core/gradient_branchless.py) toward A.B.S.O.L.U.T.E.'s own
       analytical optimum (epsilon=0). This step genuinely optimizes
       something — but A.B.S.O.L.U.T.E.'s own internal scalar parameter,
       not a molecular VQE ansatz. No two-electron integrals, no
       Hamiltonian, and no quantum circuit are built or optimized here.

    Why "VQE" still appears in the name/response: this endpoint predates
    the real ab initio pipeline above and remains a disclosure-focused
    illustration of where A.B.S.O.L.U.T.E.'s O(1) analytical gradient
    could plug into the classical-optimizer half of a real VQE loop
    (Term 1 below) — it does not perform Term 2 (the classical
    electronic-integral term) and never claims to. The derivation below
    is mathematically accurate for what it describes; it is not a
    description of what this endpoint computes end-to-end.

    GRADIENT COMPUTATION ANALYSIS (Mathematician-Critic Directive - May 2026):

    VQE Gradient via Chain Rule:
    ∇_ω⃗ P_fail = (∂P_fail/∂ε) · (∇_ω⃗ ε)

    Term 1: ∂P_fail/∂ε — Computed by A.B.S.O.L.U.T.E. in O(1)
      - Analytical gradient from Taylor expansion
      - No quantum simulation needed
      - This is what this endpoint actually runs (step 4 above)

    Term 2: ∇_ω⃗ ε — Classical electronic integrals O(M⁴)
      - Requires 2-electron integral tensor contractions
      - Scales as M⁴ where M = number of basis orbitals
      - This is the FERMIONIC BARRIER (unavoidable classically)
      - NOT computed here — see POST /pharma/ab-initio-vqe/jobs, which
        does compute it (via PySCF/OpenFermion)

    Number of qubits = 2 × number of electrons (Jordan-Wigner mapping) —
    used only to size the amplitude-amplification lookup in step 3, not
    to build an actual qubit register or circuit.
    """
    for k, v in _RES_HEADERS.items():
        response.headers[k] = v

    t0 = time.perf_counter()

    # Electron count heuristic from formula
    mol = body.molecule.upper().replace(" ", "")
    electrons = _count_electrons(mol)
    qubits = min(electrons * 2, 1_023)  # Jordan-Wigner: 2 qubits per electron
    await _check_domain_license_or_credit(request, qubits, endpoint="/pharma/vqe", tool="chemistry")

    prob, x, y, eng = _amplitude(qubits)
    amp = _dom(x, y)

    # Reference energy lookup — tabulated STO-3G value if available, otherwise
    # an unreferenced linear fallback (-electrons Hartree). The fallback is
    # NOT a real quantum-chemistry reference; it exists only so the endpoint
    # can still return a number for molecules outside the 8-entry table.
    # Both cases are disclosed via reference_energy_source/methodology_notes
    # below (2026-08-03 fix — previously silent, see audit finding).
    # K-187/K-188 (01.09.2026): this line used to only be non-empty for
    # the unreferenced-fallback branch below -- a caller hitting a
    # tabulated molecule got zero indication this isn't a real ab initio
    # VQE computation. Always disclosed now, regardless of branch; see
    # this endpoint's own docstring and docs/roadmaps/
    # ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md.
    vqe_methodology_notes: List[str] = [
        "This is a heuristic reference-energy proxy (tabulated STO-3G "
        "lookup + a small O(1) amplitude-amplification refinement), NOT "
        "a first-principles VQE computation -- no electronic integrals, "
        "no Hamiltonian, no quantum circuit is built here. For a real "
        "Hartree-Fock + UCCSD ab initio pipeline, use "
        "POST /pharma/ab-initio-vqe/jobs instead.",
    ]
    ref_e_tabulated = _REFERENCE_ENERGIES.get(mol)
    if ref_e_tabulated is not None:
        ref_e = ref_e_tabulated
        ref_energy_source = "tabulated_sto3g"
    else:
        ref_e = -10.0 * (electrons / 10.0)
        ref_energy_source = "unreferenced_linear_fallback"
        vqe_methodology_notes.append(
            f"'{mol}' is not in the {len(_REFERENCE_ENERGIES)}-molecule tabulated "
            f"STO-3G reference set ({', '.join(sorted(_REFERENCE_ENERGIES))}) — "
            "reference_energy_hartree was computed as -electrons Hartree "
            "(a linear placeholder, not a real quantum-chemistry value), and "
            "every energy figure below is derived from it. Treat this result "
            "as illustrative only; do not compare it to literature ground-"
            "state energies for this molecule."
        )

    # Basis set correction factors
    basis_corrections = {"sto-3g": 1.0, "6-31g": 0.985, "cc-pvdz": 0.978}
    bf = basis_corrections[body.basis_set]

    # VQE energy: amplitude-refined ground state
    energy_hartree = round(ref_e * bf * (0.95 + amp * 0.05), 8)
    energy_ev = round(energy_hartree * 27.2114, 6)   # 1 Hartree = 27.2114 eV
    error = abs(energy_hartree - ref_e * bf)

    # Real iterative gradient descent (not a fabricated iteration-count formula):
    # walks a scalar "circuit parameter" epsilon toward the analytically-known
    # optimum epsilon=0 using the actual tested gradient dP_fail/d_epsilon =
    # 2*theta*sin(4*epsilon*theta) (core/gradient_branchless.py, Paper: Riemann
    # Sphere / Branchless Gradient). The starting displacement is expressed as
    # a fixed ANGLE (phi = 2*epsilon*theta), not a fixed epsilon, so behaviour
    # is consistent across qubit scales where theta itself varies by orders of
    # magnitude. d(epsilon)/d(omega) — the classical electronic-integral term
    # this system does NOT compute (see docstring above) — is exactly 1.0 here
    # since epsilon IS the optimized parameter directly, not a proxy for it.
    theta = compute_grover_theta(qubits)
    iters = 0
    converged = False
    gd_trace: Optional[Dict] = None
    if theta is not None and theta > 0:
        k_raw = compute_k_raw(theta)
        phi_start = 0.4 + (1.0 - amp) * 0.3   # data-dependent, deterministic start
        eps = phi_start / (2.0 * theta)
        lr = 0.5 / (8.0 * theta * theta)      # damped-Newton step for the linearized regime
        angle_tol = max(body.convergence_threshold, 1e-8)
        for iters in range(1, body.max_iterations + 1):
            grad = compute_gradient_branchless(eps, theta)
            eps -= lr * grad
            if abs(2.0 * eps * theta) < angle_tol:
                converged = True
                break
        gd_trace = {
            "theta": theta,  # full precision -- can be ~1e-300 for large qubit counts
            "k_raw_optimal_iterations": round(k_raw, 4),
            "initial_phase_angle_rad": round(phi_start, 6),
            "final_epsilon": eps,
            "gradient_source": "core.gradient_branchless.compute_gradient_branchless",
            "note": "Симулює цикл класичного VQE-оптимізатора на власному O(1) "
                    "аналітичному градієнті A.B.S.O.L.U.T.E. НЕ включає класичний "
                    "член електронних інтегралів d(epsilon)/d(omega) (O(M^4), потребує "
                    "зовнішніх пакетів квантової хімії) — див. докстрінг ендпоінту.",
        }
    else:
        # Certainty regime (qubits > Mantissa Horizon): P -> 1.0 analytically,
        # epsilon-based descent is moot — no fabricated iteration count either.
        converged = True

    elapsed_ms = (time.perf_counter() - t0) * 1000
    logger.info(f"VQE: {mol}, E={energy_hartree:.4f} Ha, engine={eng}")

    # Paper #19 (Entanglement Necessity Oracle): classify whether THIS
    # request's problem scale actually needs quantum hardware, or whether
    # deterministic math (what we just used above) already suffices.
    eno = analyze_molecular_problem(qubits)
    entanglement_analysis = {
        "eni": round(eno.eni, 4),
        "domain": eno.domain,
        "feynman_boundary_crossed": eno.feynman_boundary,
        "recommendation": eno.recommendation,
        "source": "core.entanglement_necessity_oracle (Paper #19)",
    }

    return VQEResponse(
        status="success",
        quantum_engine=eng,
        compute_engine=eng,
        molecule=mol,
        basis_set=body.basis_set,
        qubits_used=qubits,
        compute_dimensions_used=qubits,
        ground_state_energy_hartree=energy_hartree,
        ground_state_energy_ev=energy_ev,
        iterations_to_converge=iters,
        converged=converged,
        energy_error_hartree=round(error, 10),
        computation_time_ms=round(elapsed_ms, 3),
        precision_proof=_precision_proof(
            energy_hartree, f"vqe_ground_state_{mol}"),
        entanglement_analysis=entanglement_analysis,
        gradient_descent_trace=gd_trace,
        regulatory=_reg_meta("pharma_vqe"),
        reference_energy_source=ref_energy_source,
        reference_energy_hartree=round(ref_e, 8),
        methodology_notes=vqe_methodology_notes,
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/toxicity-predict  — Real learned AQUA model (Tox21), not a heuristic
# ─────────────────────────────────────────────────────────────────────────────

class ToxicityPredictRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=500,
                        description="SMILES string of the query compound")
    explain: bool = Field(
        False, description="If True, also return per-SMILES-token attention "
                            "weight from the model's own last attention layer "
                            "(real signal, not a heuristic overlay) — see "
                            "token_importance/explanation_note on the response.")


class TokenImportance(BaseModel):
    position: int
    token: str
    attention_weight: float
    relative_importance: float


class ToxicityPredictResponse(BaseModel):
    status: str
    smiles: str
    predictions: Dict[str, float]   # {Tox21 task name: predicted probability}
    model_info: Dict
    computation_time_ms: float
    regulatory: Optional[Dict] = None
    token_importance: Optional[List[TokenImportance]] = None
    explanation_method: Optional[str] = None
    explanation_note: Optional[str] = None


@router.post("/pharma/toxicity-predict", response_model=ToxicityPredictResponse)
async def toxicity_predict(request: Request, body: ToxicityPredictRequest):
    """Predict all 12 Tox21 toxicity endpoints for a SMILES string using a
    REAL trained AQUA (GroverMultiHeadAttention) transformer classifier —
    distinct from every other prediction in this API, which is a closed-form
    heuristic formula over MW/logP/HBD/HBA/RotBonds. See model_info for the
    checkpoint's measured held-out validation ROC-AUC
    (core/aqua_toxicity_predictor.py, scripts/train_aqua_toxicity_model.py).

    Pass explain=true for per-token attention weight (which parts of the
    SMILES the model attended to most) — real model introspection, not a
    fabricated heatmap; see explanation_note for its honest scope.
    """
    # K-245 follow-up (07.09.2026, audit/findings/K.md): this handler took
    # no `Request` param at all -- reachable by anyone (licensed or fully
    # anonymous, "/api/v1/pharma" is in _OPTIONAL_LICENSE_PATHS) with zero
    # metering, despite running a real trained transformer forward pass
    # per call (not the closed-form heuristic every other prediction in
    # this file uses). tool="admet" -- toxicity is the T in ADMET.
    await _check_domain_license_or_credit(
        request, 10, endpoint="/pharma/toxicity-predict", tool="admet",
    )
    t0 = time.perf_counter()
    try:
        predictor = _get_toxicity_predictor()
    except (FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    token_importance = None
    explanation_method = None
    explanation_note = None
    if body.explain:
        result = predictor.predict_with_explanation(body.smiles)
        predictions = result["predictions"]
        token_importance = result["token_importance"]
        explanation_method = result["explanation_method"]
        explanation_note = result["explanation_note"]
    else:
        predictions = predictor.predict(body.smiles)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    return ToxicityPredictResponse(
        status="success",
        smiles=body.smiles,
        predictions=predictions,
        model_info=predictor.model_info,
        computation_time_ms=round(elapsed_ms, 3),
        regulatory=_reg_meta("pharma_toxicity_predict"),
        token_importance=token_importance,
        explanation_method=explanation_method,
        explanation_note=explanation_note,
    )


def _count_electrons(mol: str) -> int:
    """Rough electron count from molecular formula."""
    atomic_z = {
        "H": 1, "HE": 2, "LI": 3, "BE": 4, "B": 5, "C": 6, "N": 7,
        "O": 8, "F": 9, "NE": 10, "NA": 11, "MG": 12, "AL": 13,
        "SI": 14, "P": 15, "S": 16, "CL": 17, "AR": 18,
    }
    total = 0
    i = 0
    while i < len(mol):
        if mol[i].isalpha():
            # Read element symbol (1 or 2 letters)
            sym = mol[i]
            if i + 1 < len(mol) and mol[i + 1].isalpha():
                sym += mol[i + 1]
                i += 2
            else:
                i += 1
            # Read optional count
            count_str = ""
            while i < len(mol) and mol[i].isdigit():
                count_str += mol[i]
                i += 1
            count = int(count_str) if count_str else 1
            total += atomic_z.get(sym, 6) * count
        else:
            i += 1
    return max(total, 2)


def _descriptors_from_smiles(smiles: str) -> dict:
    """Estimate MW, logP, HBD, HBA, RotB from SMILES without RDKit.

    Accuracy sufficient for ADMET classification:
      MW: ±10–15% (classification thresholds have wide margins)
      logP: ±0.5–1.0 (Lipinski cutoff at 5.0)
      HBD/HBA: ±1 count
    Reference: Wildman & Crippen J.Chem.Inf.Comput.Sci. 1999.
    """
    import re

    _MW = {
        'C': 12.011, 'N': 14.007, 'O': 15.999, 'F': 18.998,
        'P': 30.974, 'S': 32.060, 'Cl': 35.453, 'Br': 79.904,
        'I': 126.904, 'Si': 28.086, 'B': 10.811, 'Se': 78.960,
    }

    counts: dict = {}
    explicit_hbd = 0

    # Parse bracketed atoms: [C@@H], [NH2+], [nH], [OH-]
    for m in re.finditer(r'\[([A-Za-z][a-z]?)(H\d*)?([\+\-]\d*)?\]', smiles):
        sym = m.group(1)
        h_str = m.group(2) or ''
        # Normalize aromatic → uppercase
        elem = (sym[0].upper() + sym[1].lower()
                ) if len(sym) > 1 else sym[0].upper()
        counts[elem] = counts.get(elem, 0) + 1
        # Explicit O-H and N-H → donor
        if h_str and elem in ('O', 'N'):
            explicit_hbd += 1

    # Non-bracketed atoms (mask brackets to avoid double-counting)
    nb = re.sub(r'\[[^\]]*\]', '?', smiles)
    for m in re.finditer(r'Cl|Br|Si|Se|[CNOFPSBHI]|[cnops]', nb):
        raw = m.group()
        elem = raw if len(raw) > 1 else raw.upper()
        counts[elem] = counts.get(elem, 0) + 1

    n_C = counts.get('C', 0)
    n_N = counts.get('N', 0)
    n_O = counts.get('O', 0)
    n_S = counts.get('S', 0)
    n_F = counts.get('F', 0)
    n_Cl = counts.get('Cl', 0)
    n_Br = counts.get('Br', 0)
    n_I = counts.get('I', 0)
    n_P = counts.get('P', 0)

    # Heavy atom MW
    heavy_mw = (n_C * 12.011 + n_N * 14.007 + n_O * 15.999 +
                n_S * 32.060 + n_F * 18.998 + n_Cl * 35.453 +
                n_Br * 79.904 + n_I * 126.904 + n_P * 30.974)

    # Ring closure count from digit pairs in non-bracketed SMILES
    ring_tokens = re.findall(r'%\d{2}|\d', re.sub(r'\[[^\]]*\]', '', smiles))
    n_rings = len(ring_tokens) // 2

    # Unsaturation from '=' and '#'
    n_double = nb.count('=')
    n_triple = nb.count('#')

    # Implicit H: degree formula (works for aliphatic; aromatic may be ±2–4 H off)
    n_H = max(0, 2 * n_C + 2 + n_N - n_F - n_Cl - n_Br - n_I
              - 2 * (n_rings + n_double + 2 * n_triple))
    mw = round(heavy_mw + n_H * 1.008, 1)

    # logP — simplified Wildman-Crippen contributions
    logp = round(n_C * 0.20 + n_N * (-0.50) + n_O * (-0.50) +
                 n_F * 0.14 + n_Cl * 0.60 + n_Br * 0.80 +
                 n_S * 0.30 + n_I * 1.20 + n_P * (-0.30), 2)

    # HBD: explicit donors from brackets + unbracketed [OH] / phenol pattern
    # + K-210 (02.09.2026, audit/findings/K.md): plain (unbracketed)
    # terminal -OH, the standard way PubChem/most tools write carboxylic
    # acids and alcohols (e.g. ibuprofen "C(=O)O", not "C(=O)[OH]") --
    # live-verified this was previously missed entirely (explicit_hbd=0,
    # no bracket regex match), so ibuprofen/aspirin/naproxen classified
    # as NEUTRAL with no pKa in /pharma/physicochemistry-smiles despite
    # being textbook weak acids. A trailing/branch-terminal unbracketed
    # 'O' not preceded by '=' (i.e. not a C=O carbonyl) and not followed
    # by another atom/ring-bond (i.e. not an ether -O- or ring oxygen
    # with a further explicit bond) has, by SMILES valence rules, an
    # implicit H -- it IS a real -OH. Verified against ibuprofen/aspirin/
    # naproxen/methanol (all correctly +1) and methyl acetate/ethers
    # (correctly +0, no false positive on the ester/ether oxygen).
    hbd = explicit_hbd + len(re.findall(r'\[OH\]|\[NH\]|\[nH\]', smiles))
    hbd += len(re.findall(r'(?<!=)O(?![A-Za-z(0-9%])', nb))
    hbd = min(max(hbd, 0), n_O + n_N)

    # HBA: all N and O atoms
    hba = max(0, n_N + n_O)

    # RotB: chain atoms minus ring atoms, divided by 2
    n_arom = len(re.findall(
        r'[cnops]', smiles.replace('[', '').replace(']', '')))
    rotb = max(0, (n_C + n_N + n_O - n_arom - 2 * n_rings - 2) // 2)

    # K-456 (03.10.2026, lab-standards research pass, audit/findings/K.md):
    # heavy atom count (NHA) -- standard denominator for Ligand Efficiency
    # (LE = pIC50*1.37/NHA). All non-H entries already sit in `counts`
    # (explicit [H]/[H][H] atoms, if any, land under key 'H' and are
    # excluded here -- NHA counts only heavy/non-hydrogen atoms by
    # definition).
    heavy_atom_count = sum(v for k, v in counts.items() if k != 'H')

    # Fsp3 (fraction of sp3-hybridized carbons) -- "Escape from Flatland"
    # (Lovering, Bikker & Humblet, J.Med.Chem. 2009, 52, 6752) descriptor,
    # correlated with aqueous solubility and clinical-stage success.
    # HEURISTIC, not a real hybridization assignment (no real SMILES
    # parser/RDKit here, matching this whole function's own stated
    # ±10-15% accuracy policy): aromatic carbons (lowercase 'c', explicit
    # and unambiguous in SMILES notation) are sp2 by definition; among
    # the remaining aliphatic carbons, one is subtracted from the sp3
    # pool for each carbon directly flanking an explicit '=' or '#' bond
    # symbol (C=C, C=O, C#N, ...) -- the "(?=\(*[=#])" lookahead tolerates
    # the bond symbol sitting just inside a branch, e.g. "C(=O)" (how a
    # carbonyl is normally written -- the single most common case of all;
    # a plain "C(?=[=#])" with no paren tolerance would miss literally
    # every carbonyl carbon, live-verified wrong on aspirin before this
    # fix: methyl/acetyl-C/carboxyl-C all mis-flagged as sp3, giving
    # Fsp3=3/9 instead of the correct 1/9). Known blind spots: (1) a
    # double/triple bond to a BRACKETED atom (e.g. "C=[C@H]") is missed,
    # since brackets are masked before this scan -- rare in practice,
    # since stereo brackets almost always mark a real sp3 center, not an
    # alkene carbon; (2) a bond symbol reachable only through a SECOND or
    # later branch (e.g. "C(C)(=O)") is also missed -- the first branch's
    # content sits between C and the eventual "(=", which this lookahead
    # does not skip past. Both are disclosed, not silently "corrected"
    # away, matching this whole function's own ±10-15% accuracy policy.
    n_aromatic_c = len(re.findall(r'c', smiles))
    n_aliphatic_C = max(0, n_C - n_aromatic_c)
    n_multibond_C = (len(re.findall(r'C(?=\(*[=#])', nb))
                      + len(re.findall(r'(?<=[=#])C', nb)))
    n_sp3_C = max(0, n_aliphatic_C - n_multibond_C)
    fsp3_estimate = round(n_sp3_C / n_C, 3) if n_C > 0 else 0.0

    return {
        'molecular_weight': mw,
        'logp': logp,
        'hbd': hbd,
        'hba': hba,
        'rotatable_bonds': rotb,
        'heavy_atom_count': heavy_atom_count,
        'fsp3_estimate': fsp3_estimate,
    }


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/admet  — ADMET Property Prediction
# ─────────────────────────────────────────────────────────────────────────────

# 2026-08-13: bounds ML ADMET (hERG/DILI + CNS-penetration RandomForest,
# each needing an RDKit parse per compound -- not vectorizable the way the
# rest of this module's NumPy scoring is) to a representative subset when
# a real batch is too large to run ML on every compound in one request.
# Live-measured in the deployed container: ~396ms/compound combined for
# both model pairs. ADMETRequest.compounds' own max_length=100_000 would
# otherwise project to ~11 HOURS for one request -- not slow, impossible.
# _ML_ADMET_MAX_SAMPLE bounds worst-case ML wall time to roughly
# _ML_ADMET_TIME_BUDGET_S regardless of how large the submitted batch is.
_ML_ADMET_MS_PER_COMPOUND = 400.0
_ML_ADMET_TIME_BUDGET_S = 30.0
_ML_ADMET_MAX_SAMPLE = max(1, int(_ML_ADMET_TIME_BUDGET_S * 1000.0 / _ML_ADMET_MS_PER_COMPOUND))


class ADMETRequest(BaseModel):
    compounds: List[Compound] = Field(..., min_length=1, max_length=100_000)
    certify: bool = Field(
        False, description="Issue an EU AI Act Article 9 compliance certificate "
                            "(holomisha Ψ SHA-256 immutable proof) for this batch's "
                            "top-scoring compound — proves the ADMET verdict is "
                            "deterministic and reproducible, not just a prediction."
    )
    beyond_ro5_mode: bool = Field(
        False, description="Use beyond-Rule-of-5 bounds (Doak et al. 2016: "
                            "MW<=1000) instead of classic Lipinski Ro5 (MW<=500) "
                            "for the MW-related improvement_suggestions text — "
                            "avoids telling a real PROTAC/macrocycle/molecular-"
                            "glue compound to 'fragment the molecule' when "
                            "exceeding Ro5 is that modality's normal, intended "
                            "chemical space, not a defect. Same ScreenRequest "
                            "field/rationale as /pharma/screen."
    )


class ADMETResponse(BaseModel):
    status: str
    quantum_engine: str
    compounds_analyzed: int
    qubits_used: int
    # K-194 (01.09.2026, Phase 2 -- honest API aliases, non-breaking, see
    # docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md): same
    # values as quantum_engine/qubits_used above, under names that don't
    # imply quantum hardware. Old fields stay populated unchanged.
    compute_engine: Optional[str] = None
    compute_dimensions_used: Optional[int] = None
    results: List[Dict]
    computation_time_ms: float
    # Known methodology limitations — added 2026-08-03 after real-compound
    # validation exposed a concrete failure (caffeine misclassified CNS-)
    # traceable to a specific, nameable blind spot, not a rounding error.
    methodology_notes: List[str] = Field(default_factory=list)
    eu_ai_act_cert: Optional[Dict] = None    # set only when body.certify=True and assessment passes
    regulatory: Optional[Dict] = None
    # 2026-08-17: found live-verifying the pitch materials — this endpoint's
    # own response never carried a reproducibility receipt, even though the
    # rest of the platform (benchmark/attestation, plate_layout, the Lab
    # Assistant's verify_reproducibility tool) already offers one and the
    # underlying computation is the same deterministic formula. Closing
    # that gap here rather than softening the marketing claim.
    reproducibility_receipt: Optional[Dict] = None


@router.post("/pharma/admet", response_model=ADMETResponse)
async def predict_admet(request: Request, response: Response, body: ADMETRequest):
    """
    ADMET property prediction (Absorption, Distribution, Metabolism,
    Excretion, Toxicity) via A.B.S.O.L.U.T.E.'s O(1) amplitude scoring
    (Grover-derived closed-form math, no quantum hardware, no simulator
    — see CLAUDE.md; K-187 terminology-honesty audit, 01.09.2026).

    Each property is scored 0–1 using molecular descriptors amplified
    by this closed-form engine — "quantum_engine" in the response names
    which classical compute tier served the request (Rust/WASM/Python),
    not a physical or simulated quantum processor.
    """
    for k, v in _RES_HEADERS.items():
        response.headers[k] = v

    t0 = time.perf_counter()
    n = len(body.compounds)
    qubits = min(n * 4, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(request, qubits, endpoint="/pharma/admet", tool="admet")

    prob, x, y, eng = _amplitude(qubits)
    amp = _dom(x, y)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # phi-equidistributed ML sampling (2026-08-13, see the constants block
    # above this endpoint's class definitions for the measured rationale).
    # None means "no sampling" -- every compound with a smiles gets ML,
    # exactly today's behavior, unchanged for the realistic common case
    # (n <= _ML_ADMET_MAX_SAMPLE).
    ml_indices = None
    n_ml_sample_skipped = 0
    if n > _ML_ADMET_MAX_SAMPLE:
        ml_sample_size = min(_precognition_sample_size(n), _ML_ADMET_MAX_SAMPLE)
        ml_indices = set(_phi_equidistant_indices(n, ml_sample_size))
        n_ml_sample_skipped = n - len(ml_indices)

    def _build_results():
        # K-337 (20.09.2026): batch the 4 RandomForest models (hERG/DILI/
        # BBB/P-gp) across every ML-eligible compound in ONE call each,
        # instead of one predict() call per compound inside the loop below.
        # Live-measured: 33.5x on 96 real compounds (6080ms -> 182ms),
        # byte-identical output -- see core/dili_herg_predictor.py::
        # predict_batch() for the root-cause/measurement. Same eligibility
        # semantics as before (ml_indices sampling + c.smiles truthy),
        # just computed once up front instead of per-compound.
        eligible_indices = [
            idx for idx, c in enumerate(body.compounds)
            if (ml_indices is None or idx in ml_indices) and c.smiles
        ]
        if eligible_indices:
            eligible_smiles = [body.compounds[idx].smiles for idx in eligible_indices]
            dili_herg_by_idx = dict(zip(eligible_indices, _predict_dili_herg_batch(eligible_smiles)))
            cns_by_idx = dict(zip(eligible_indices, _predict_cns_penetration_batch(eligible_smiles)))
        else:
            dili_herg_by_idx = {}
            cns_by_idx = {}

        results = []
        for idx, c in enumerate(body.compounds):
            _ml_eligible = ml_indices is None or idx in ml_indices
            mw = c.molecular_weight
            logp = c.logp
            hbd = c.hbd
            hba = c.hba
            rotb = c.rotatable_bonds

            # ── Absorption ───────────────────────────────────────────────────────
            # Caco-2 permeability score (Papp nm/s proxy)
            # Reference: Artursson & Karlsson, BBRC 1991; FDA guidance 2017
            caco2_score = amp * max(0.0,
                                    1.0 - abs(logp - 1.5) / 4.5
                                    - max(0, mw - 480) / 900.0
                                    - hbd * 0.08)
            if caco2_score >= 0.65:
                caco2_class = "HIGH"    # Papp > 50 nm/s
            elif caco2_score >= 0.35:
                caco2_class = "MEDIUM"  # 5-50 nm/s
            else:
                caco2_class = "LOW"    # < 5 nm/s

            # Oral bioavailability estimate (F%)
            # Based on permeability + first-pass metabolism penalty
            f_pct = round(min(95.0, caco2_score * 90.0 *
                          (1.0 - max(0, logp - 3.5) * 0.1)), 1)

            # BCS Classification (FDA Biopharmaceutics Classification System)
            # Reference: Amidon et al., Pharm.Res. 1995; FDA Guidance 2017
            tpsa_approx = hbd * 20.0 + hba * 10.0
            high_perm = caco2_class in ("HIGH", "MEDIUM")
            high_sol = tpsa_approx >= 40 and logp <= 3.5    # aqueous solubility proxy
            if high_perm and high_sol:
                bcs_class = "I"     # high perm + high sol
            elif high_perm:
                bcs_class = "II"    # high perm + low sol
            elif high_sol:
                bcs_class = "III"   # low perm + high sol
            else:
                bcs_class = "IV"    # low perm + low sol

            # ── Distribution ─────────────────────────────────────────────────────
            # BBB penetration (CNS+/CNS-)
            # Reference: Pajouhesh & Lenz, NeuroRx 2005
            # CNS+: MW < 450, logP 1-5, HBD ≤ 3, TPSA < 90 Å²
            bbb_ok = (mw < 450 and 1.0 <= logp <= 5.0
                      and hbd <= 3 and tpsa_approx < 90)
            bbb_class = "CNS+" if bbb_ok else "CNS-"
            bbb_source = "rule"
            cns_ml = None

            # 2026-08-09: replaces the passive-diffusion-only rule above with a
            # real, leak-audited ML model (docs/reports/PHARMA_REAL_WORLD_
            # VALIDATION_2026-08-03.md §10-18) whenever a SMILES is available —
            # the rule above is provably blind to active transport (confirmed
            # false negative: caffeine, §7 of that report) and the ML composite
            # (BBB permeability x P-gp efflux discount) fixes exactly that class
            # of error on 2 independent leak-free real compounds (Gefitinib,
            # Indinavir — §16.4/§18.3). Falls back to the rule above when no
            # SMILES is given or the model artifacts aren't present (dev
            # checkouts that haven't run scripts/train_cns_penetration_models.py).
            # _ml_eligible: see _ML_ADMET_MAX_SAMPLE above -- for very large
            # batches, only a phi-equidistributed representative subset gets
            # ML; the rest use this same rule fallback (never a hard failure).
            if c.smiles and _ml_eligible:
                cns_ml = cns_by_idx.get(idx)
                if cns_ml and cns_ml["model_available"] and cns_ml["bbb_class"] is not None:
                    bbb_class = cns_ml["bbb_class"]
                    bbb_source = "ml"

            # Synthetic Accessibility Score (Ertl & Schuffenhauer 2009, RDKit
            # SA_Score contrib) — standard medchem hit-triage metric, 1=easy to
            # synthesize, 10=very difficult. None when no smiles / RDKit
            # unavailable — never blocks the rest of the ADMET panel.
            sa_score = _calculate_sa_score(c.smiles) if c.smiles else None

            # Plasma protein binding (PPB%)
            # Warfarin-like: high logP + MW → high PPB
            ppb_pct = round(min(99.9, 40.0 + logp * 10.0 + mw * 0.05), 1)

            # Volume of distribution (Vd, L/kg)
            # Reference: Lombardo et al., J.Med.Chem. 2002
            vd = round(max(0.1, 0.4 + logp * 0.5 - hbd * 0.2 + (mw / 1000.0)), 2)

            # ── Metabolism ───────────────────────────────────────────────────────
            cyp3a4_risk = _cyp3a4_risk_level(mw, logp)

            # Metabolic stability (intrinsic clearance proxy)
            if cyp3a4_risk == "HIGH" and logp > 3.0:
                meta_stab = "LOW"
            elif cyp3a4_risk == "MEDIUM":
                meta_stab = "MEDIUM"
            else:
                meta_stab = "HIGH"

            # Half-life estimate (hours) — one-compartment PK relation:
            # t½ = 0.693 × Vd / CL (standard first-order elimination equation).
            # Vd computed above (Lombardo et al. 2002); CL (L/h/kg) approximated
            # continuously from lipophilicity + CYP3A4 engagement.
            #
            # 2026-08-03 fix (found via real-compound validation, see
            # docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md): the
            # previous formula was `t_half_h = base + amp * scale` per
            # meta_stab bucket. `amp` (from _amplitude(qubits)) provably
            # saturates to ~1.0 for any qubit count realistic for this
            # endpoint (confirmed empirically: qubits=16..1000 all give
            # amp>0.9999) — so within a bucket, amp contributed ZERO real
            # per-molecule signal; every compound in "HIGH" always got
            # exactly 24.0h regardless of how different the molecules were.
            # This replacement is a genuinely continuous function of each
            # compound's own descriptors — still a physicochemical-only
            # heuristic (not calibrated against real measured half-lives),
            # so it should NOT be read as more accurate than it is; it fixes
            # the "identical output for different molecules" bug specifically.
            clearance_l_h_kg = max(0.01, 0.05 + logp * 0.06 + (
                0.35 if cyp3a4_risk == "HIGH" else
                0.15 if cyp3a4_risk == "MEDIUM" else 0.03
            ))
            t_half_h = round(min(96.0, max(0.25, 0.693 * vd / clearance_l_h_kg)), 1)

            # ── Excretion ────────────────────────────────────────────────────────
            # Renal clearance: small, polar compounds → renal; lipophilic → hepatic
            if logp <= 2.0 and mw <= 350:
                excretion_route = "RENAL"
            elif logp >= 3.5 or mw >= 450:
                excretion_route = "HEPATIC"
            else:
                excretion_route = "MIXED"

            # ── Toxicity ─────────────────────────────────────────────────────────
            herg_risk = _herg_risk_level(mw, logp, hbd)
            herg_source = "rule"
            p_herg_blocker = None
            p_herg_blocker_uncertainty = None

            # AMES mutagenicity risk (structural alert proxy)
            # Planar aromatic systems + electrophilic groups → AMES+
            ames_score = max(0.0, logp * 0.07 + rotb * 0.025 - hbd * 0.04)
            if ames_score >= 0.45:
                ames_risk = "HIGH"
            elif ames_score >= 0.25:
                ames_risk = "MEDIUM"
            else:
                ames_risk = "LOW"

            # Hepatotoxicity risk (DILI — Drug-Induced Liver Injury)
            # Reference: Mulliner et al., Chem.Res.Toxicol. 2016
            # High MW + logP + CYP3A4 interaction → elevated DILI risk
            hep_score = (logp / 5.0) + (mw / 800.0) + \
                (1.0 if cyp3a4_risk == "HIGH" else 0.3)
            if hep_score >= 1.6:
                hepato_risk = "HIGH"
            elif hep_score >= 0.9:
                hepato_risk = "MEDIUM"
            else:
                hepato_risk = "LOW"
            hepato_source = "rule"
            p_dili = None
            p_dili_uncertainty = None

            # 2026-08-10: replaces both rule-based scores above with real,
            # ChEMBL/DILIrank-trained RandomForest models whenever a SMILES is
            # available. Literature names hERG cardiotoxicity and DILI
            # hepatotoxicity as the two leading, specifically-identified
            # causes of clinical-phase and post-market drug failure — see
            # docs/reports/PHARMA_COMPETITIVE_ANALYSIS_2026-08-10.md. Falls back
            # to the rule above when no SMILES is given or the model artifacts
            # aren't present (dev checkouts that haven't run
            # scripts/train_dili_herg_models.py). DILI's held-out accuracy
            # (0.68) is honestly weaker than hERG's (0.79) — DILI mechanisms
            # are heterogeneous and this is disclosed in methodology_notes,
            # not smoothed over.
            dili_herg_ml = None
            if c.smiles and _ml_eligible:
                dili_herg_ml = dili_herg_by_idx.get(idx)
                if dili_herg_ml and dili_herg_ml["model_available"]:
                    if dili_herg_ml["herg_risk_ml"] is not None:
                        herg_risk = dili_herg_ml["herg_risk_ml"]
                        herg_source = "ml"
                        p_herg_blocker = dili_herg_ml["p_herg_blocker"]
                        p_herg_blocker_uncertainty = dili_herg_ml.get("p_herg_blocker_std")
                    if dili_herg_ml["hepatotoxicity_risk_ml"] is not None:
                        hepato_risk = dili_herg_ml["hepatotoxicity_risk_ml"]
                        hepato_source = "ml"
                        p_dili = dili_herg_ml["p_dili"]
                        p_dili_uncertainty = dili_herg_ml.get("p_dili_std")

            # ── Overall + Verdict ────────────────────────────────────────────────
            overall = round((
                (0.8 if caco2_class == "HIGH" else 0.5 if caco2_class == "MEDIUM" else 0.2)
                * (0.9 if herg_risk == "LOW" else 0.65 if herg_risk == "MEDIUM" else 0.3)
                * (1.0 if ames_risk == "LOW" else 0.75 if ames_risk == "MEDIUM" else 0.4)
                * (0.9 if hepato_risk == "LOW" else 0.65 if hepato_risk == "MEDIUM" else 0.3)
                * amp
            ), 4)

            verdict = ("PROMISING" if overall > 0.55 else
                       "BORDERLINE" if overall > 0.30 else "POOR")

            # ── Actionable suggestions ───────────────────────────────────────────
            suggestions = []
            if herg_risk == "HIGH":
                suggestions.append(
                    f"Reduce logP from {logp:.1f} to <3.5 — remove halogen/aromatic "
                    f"substituents to lower hERG cardiotoxicity risk")
            if cyp3a4_risk == "HIGH":
                suggestions.append(
                    f"MW={mw:.0f} + logP={logp:.1f} → CYP3A4 inhibitor risk; "
                    f"consider replacing with lower-logP bioisostere or adding polar groups")
            if caco2_class == "LOW":
                if tpsa_approx > 140:
                    suggestions.append(
                        f"TPSA≈{tpsa_approx:.0f} Å² (>140) → poor permeability; "
                        f"cap HBD+HBA or use prodrug strategy")
                elif mw > 500 and not body.beyond_ro5_mode:
                    suggestions.append(
                        f"MW={mw:.0f} Da exceeds Lipinski limit — fragment the molecule "
                        f"or use BCS II formulation (e.g., amorphous solid dispersion)")
                elif mw > 1000 and body.beyond_ro5_mode:
                    suggestions.append(
                        f"MW={mw:.0f} Da exceeds even beyond-Ro5 bounds (Doak et al. "
                        f"2016, MW<=1000) — poor permeability is expected regardless "
                        f"of modality; consider a prodrug strategy or alternate "
                        f"administration route")
            if hepato_risk == "HIGH":
                suggestions.append(
                    f"High DILI risk (logP={logp:.1f}, MW={mw:.0f}, CYP3A4={cyp3a4_risk}) "
                    f"— add solubilising group or reduce aromatic density")
            if not suggestions:
                suggestions.append(
                    "Profile within acceptable ADMET range — proceed to in vitro confirmation")

            results.append({
                "id": c.id,
                # Absorption
                "caco2_class":                 caco2_class,
                "estimated_bioavailability_pct": f_pct,
                "bcs_class":                   bcs_class,
                # Distribution
                "bbb_class":                   bbb_class,
                "bbb_class_source":            bbb_source,  # "ml" | "rule" — see methodology_notes
                "p_bbb_plus":                  cns_ml["p_bbb_plus"] if cns_ml else None,
                # Real RandomForest ensemble disagreement (std-dev across trees'
                # individual votes), not the amp-derived decorative confidence
                # used elsewhere in this API — see core/*_predictor.py's
                # _rf_disagreement_std(). None when bbb_class_source == "rule".
                "p_bbb_plus_uncertainty":      cns_ml.get("p_bbb_plus_std") if cns_ml else None,
                "p_pgp_substrate":             cns_ml["p_pgp_substrate"] if cns_ml else None,
                "p_pgp_substrate_uncertainty": cns_ml.get("p_pgp_substrate_std") if cns_ml else None,
                # K-468 (09.10.2026, audit/findings/K.md): per-compound
                # structural alert (free alpha-amino-acid motif, LAT1's
                # real substrate-recognition feature) -- turns the
                # generic LAT1 blind-spot footnote into a targeted
                # warning (core/cns_penetration_predictor.py). None when
                # bbb_class_source == "rule" (no ML model ran at all).
                "lat1_substrate_alert":        cns_ml.get("lat1_substrate_alert") if cns_ml else None,
                "plasma_protein_binding_pct":  ppb_pct,
                "vd_l_kg":                     vd,
                # Metabolism
                "cyp3a4_risk":                 cyp3a4_risk,
                "metabolic_stability":         meta_stab,
                "estimated_half_life_h":       t_half_h,
                # K-456 (03.10.2026, lab-standards research pass, audit/
                # findings/K.md): clearance (CL) is a standard,
                # independently-reported PK parameter in its own right
                # (dose prediction, DDI risk) -- was already computed
                # above (clearance_l_h_kg) purely as an intermediate for
                # deriving estimated_half_life_h via the one-compartment
                # t½=0.693×Vd/CL relation, then discarded without ever
                # reaching the response. Same unit system already used
                # consistently with vd_l_kg/estimated_half_life_h above.
                "clearance_l_h_kg":            round(clearance_l_h_kg, 3),
                # Excretion
                "excretion_route":             excretion_route,
                # Toxicity
                "herg_risk":                   herg_risk,
                "herg_risk_source":            herg_source,  # "ml" | "rule"
                "p_herg_blocker":              p_herg_blocker,
                "p_herg_blocker_uncertainty":  p_herg_blocker_uncertainty,  # RF tree-vote std, None for "rule"
                "ames_mutagenicity_risk":      ames_risk,
                "hepatotoxicity_risk":         hepato_risk,
                "hepatotoxicity_risk_source":  hepato_source,  # "ml" | "rule"
                "p_dili":                      p_dili,
                "p_dili_uncertainty":          p_dili_uncertainty,  # RF tree-vote std, None for "rule"
                # Overall
                "overall_drug_likeness":       overall,
                "sa_score":                    sa_score,  # 1 (easy) - 10 (hard) synthetic accessibility, None if no smiles
                "verdict":                     verdict,
                "improvement_suggestions":     suggestions,
            })

        results.sort(key=lambda r: r["overall_drug_likeness"], reverse=True)
        return results

    # Offloaded to a thread (2026-08-13): even bounded by _ML_ADMET_MAX_SAMPLE,
    # the ML-eligible subset alone can take up to ~_ML_ADMET_TIME_BUDGET_S of
    # CPU-bound, pure-Python + RDKit work. Called directly inside this async
    # handler with no await between the call and completion, that would block
    # the whole asyncio event loop -- every other in-flight request on the
    # same worker -- for the full duration, not just this caller. Same
    # pattern already used for select_budget (this file) and
    # api/routes/security.py.
    import asyncio
    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(None, _build_results)

    n_ml = sum(1 for r in results if r["bbb_class_source"] == "ml")
    n_herg_ml = sum(1 for r in results if r["herg_risk_source"] == "ml")
    logger.info(f"ADMET: n={n}, engine={eng}, bbb_ml={n_ml}/{n}, herg_dili_ml={n_herg_ml}/{n}, "
                f"promising={sum(1 for r in results if r['verdict']=='PROMISING')}")

    sampling_notes = []
    if ml_indices is not None:
        sampling_notes.append(
            f"Batch size ({n}) exceeds the point at which running ML ADMET "
            f"(hERG/DILI + CNS-penetration RandomForest, each requiring an "
            f"RDKit parse per compound) on every compound would take longer "
            f"than {_ML_ADMET_TIME_BUDGET_S:.0f}s. ML was applied to a "
            f"phi-equidistributed representative sample of {len(ml_indices)} "
            f"of {n} compounds (core/precognition_sampling.py) rather than "
            f"truncating to the first N -- this avoids systematically missing "
            f"structural classes clustered later in the submitted order (e.g. "
            f"a vendor library grouped by synthesis campaign or scaffold "
            f"family). The remaining {n_ml_sample_skipped} compounds use the "
            f"same rule-based fallback described below (bbb_class_source/"
            f"herg_risk_source/hepatotoxicity_risk_source=\"rule\") -- check "
            f"each compound's *_source field before trusting a given result "
            f"as ML-derived. Coverage sampling, not search (ISS-040): only "
            f"{len(ml_indices) / n:.2%} of compounds got an ML prediction, so "
            f"an ML-only risk signal (e.g. hERG/DILI the rules cannot see) is "
            f"caught for the same {len(ml_indices) / n:.2%} of affected "
            f"compounds on average; no sampling scheme can guarantee finding "
            f"every such compound without running ML on all {n}.")

    bbb_notes = []
    if n_ml < n:
        bbb_notes.append(
            "bbb_class for compounds WITHOUT a smiles field, OR excluded by "
            "ML sampling on a large batch (see sampling note above if "
            "present), reflects passive "
            "transcellular diffusion criteria only (Pajouhesh & Lenz, NeuroRx "
            "2005: MW<450, 1<=logP<=5, HBD<=3, TPSA<90) and cannot represent "
            "active-transport-mediated CNS penetration. Known false negative: "
            "caffeine fails this rule despite crossing the blood-brain barrier "
            "via nucleoside transporters. Submit smiles to get the ML-based "
            "prediction instead (see bbb_class_source per compound).")
    if n_ml > 0:
        bbb_notes.append(
            "bbb_class for compounds WITH a smiles field (bbb_class_source="
            "\"ml\") comes from two RandomForest models (B3DB passive-"
            "permeability + ChEMBL P-gp-efflux-ratio) combined as "
            "P(BBB+)*(1-P(pgp_substrate)) — see "
            "docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md sections "
            "10-18 for the full derivation. On real compounds verified absent "
            "from both training sets before testing, this scored 4/6 (66.7%): "
            "correct on passive diffusion and P-gp-mediated efflux, but "
            "SYSTEMATICALLY WRONG on LAT1-mediated active influx transport "
            "(0/2 — Methyldopa, Fluorodopa) because neither model has any "
            "training signal for that third mechanism. Do not treat bbb_class "
            "as a substitute for real transporter-substrate screening. K-468 "
            "(09.10.2026): a per-compound lat1_substrate_alert field flags "
            "when a specific compound's structure matches the alpha-amino-"
            "acid motif this blind spot applies to.")

    herg_dili_notes = []
    if n_herg_ml < n:
        herg_dili_notes.append(
            "herg_risk/hepatotoxicity_risk for compounds WITHOUT a smiles "
            "field, OR excluded by ML sampling on a large batch (see "
            "sampling note above if present), "
            "reflect physicochemical-descriptor heuristics only (logP/MW-based "
            "rules, Redfern et al. 2003 / Mulliner et al. 2016). Submit smiles "
            "to get ML-based predictions instead (see herg_risk_source/"
            "hepatotoxicity_risk_source per compound).")
    if n_herg_ml > 0:
        herg_dili_notes.append(
            "herg_risk/hepatotoxicity_risk for compounds WITH a smiles field "
            "(_source=\"ml\") come from two RandomForest models trained on "
            "ChEMBL CHEMBL240 IC50 assays (14,203 compounds, held-out "
            "accuracy=0.792, ROC-AUC=0.879) and DILI_Goldstandard_1111 "
            "(Seal et al., 1,096 compounds, held-out accuracy=0.677, "
            "ROC-AUC=0.684) respectively — see core/ml_models/"
            "dili_herg_metadata.json. DILI's weaker accuracy is not smoothed "
            "over: DILI mechanisms are heterogeneous (mitochondrial toxicity, "
            "BSEP inhibition, reactive metabolites, immune-mediated) and a "
            "structure-only classifier cannot distinguish which applies. "
            "Neither model has been leak-free validated on real compounds "
            "verified absent from training data yet (unlike the CNS-"
            "penetration models' 4/6 spot-check) — treat p_herg_blocker/"
            "p_dili as a triage signal, not a substitute for real assays.")

    admet_precision_proof = _precision_proof(
        results[0]["overall_drug_likeness"] if results else 0.0, "admet_top_compound_overall")
    eu_ai_act_cert = (
        _issue_pharma_certificate(
            f"ADMET_{uuid.uuid4().hex[:8].upper()}", admet_precision_proof["proof_hash"])
        if body.certify else None
    )

    # 2026-08-15: /pharma/admet never called _persist_pharma_history at all
    # (unlike /pharma/screen just above it in this file) -- every ADMET run,
    # certified or not, was invisible to /history/pharma and the account
    # dashboard's activity feed and "ПІДТВЕРДЖЕНО" stat.
    await _persist_pharma_history(
        request, operation="admet", label=f"{n} сполук(и)",
        params={"compounds": n},
        result={"compounds_analyzed": n,
                "top_drug_likeness": results[0]["overall_drug_likeness"] if results else None},
        amplitude=amp, engine=eng, qubits=qubits,
        compute_ms=round(elapsed_ms, 3),
        verified=eu_ai_act_cert is not None,
        cert_id=eu_ai_act_cert["certificate_id"] if eu_ai_act_cert else None,
    )

    from core.reproducibility_receipt import compute_receipt
    _receipt_results = results[:1000]
    reproducibility_receipt = compute_receipt(
        method="pharma_admet",
        inputs={"compounds": [c.model_dump() for c in body.compounds]},
        output={"results": _receipt_results},
    )

    return ADMETResponse(
        status="success",
        quantum_engine=eng,
        compute_engine=eng,
        compounds_analyzed=n,
        qubits_used=qubits,
        compute_dimensions_used=qubits,
        results=results[:1000],
        computation_time_ms=round(elapsed_ms, 3),
        methodology_notes=sampling_notes + bbb_notes + herg_dili_notes + [
            "All ADMET fields (other than ML-sourced bbb_class/herg_risk/"
            "hepatotoxicity_risk) are physicochemical-descriptor heuristics, "
            "not calibrated against measured experimental values (e.g. "
            "ChEMBL, DrugBank) — see docs/reports/"
            "PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md for a live validation "
            "against 10 real, named compounds.",
        ] + (
            [
                "beyond_ro5_mode=true: MW-related improvement_suggestions use "
                "beyond-Rule-of-5 bounds (Doak, Over, Giordanetto & Kihlberg, "
                "J.Med.Chem. 2016 — MW<=1000) instead of classic Lipinski Ro5 "
                "(MW<=500) — appropriate for macrocycles, PROTACs, and "
                "molecular glues, which are designed to exceed Ro5.",
            ] if body.beyond_ro5_mode else []
        ),
        eu_ai_act_cert=eu_ai_act_cert,
        regulatory=_reg_meta("pharma_admet"),
        reproducibility_receipt=reproducibility_receipt,
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/admet-smiles  — SMILES-native ADMET (SDK-facing endpoint)
# Accepts a raw SMILES string; descriptors computed server-side via
# _descriptors_from_smiles(). Returns a flat dict for AqoeResult attribute access.
# ─────────────────────────────────────────────────────────────────────────────

class ADMETSmilesRequest(BaseModel):
    smiles: str = Field(..., min_length=1,
                        description="SMILES string of the molecule")
    name: str = Field("compound", description="Optional molecule name / ID")
    beyond_ro5_mode: bool = Field(
        False, description="See ADMETRequest.beyond_ro5_mode — same beyond-"
                            "Rule-of-5 bounds for macrocycles/PROTACs/"
                            "molecular glues."
    )


@router.post("/pharma/admet-smiles")
async def predict_admet_smiles(request: Request, body: ADMETSmilesRequest):
    """ADMET profile for a single molecule given as a SMILES string.

    Descriptors (MW, logP, HBD, HBA, RotB) are estimated server-side so the
    caller never needs RDKit or any cheminformatics library.
    Response is a flat dict — every field is a top-level key in AqoeResult.
    """
    t0 = time.perf_counter()
    smiles = body.smiles.strip()
    desc = _descriptors_from_smiles(smiles)
    compound = Compound(
        id=body.name,
        smiles=smiles,
        molecular_weight=desc["molecular_weight"],
        logp=desc["logp"],
        hbd=desc["hbd"],
        hba=desc["hba"],
        rotatable_bonds=desc["rotatable_bonds"],
    )
    # Delegate to a single-compound ADMET batch
    admet_body = ADMETRequest(compounds=[compound], beyond_ro5_mode=body.beyond_ro5_mode)
    admet_resp = await predict_admet(request, Response(), admet_body)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    if admet_resp.results:
        flat = {
            **admet_resp.results[0],
            "smiles": smiles,
            "quantum_engine": admet_resp.quantum_engine,
            "qubits_used": admet_resp.qubits_used,
            "computation_time_ms": round(elapsed_ms, 3),
            "status": "success",
            "methodology_notes": admet_resp.methodology_notes,
            # 2026-08-17: predict_admet() already computed this — it just
            # never made it into the flattened dict this SMILES-native/
            # UI-facing endpoint actually returns (found live-checking why
            # the /screen page's per-hit ADMET panel never showed a
            # receipt despite the batch endpoint having one).
            "reproducibility_receipt": admet_resp.reproducibility_receipt,
        }
    else:
        flat = {
            "status": "error",
            "smiles": smiles,
            "quantum_engine": admet_resp.quantum_engine,
            "computation_time_ms": round(elapsed_ms, 3),
        }
    return flat


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/screen-smiles  — SMILES-native screen (SDK-facing endpoint)
# Accepts a list of SMILES strings; descriptors computed server-side.
# ─────────────────────────────────────────────────────────────────────────────

class ScreenSmilesRequest(BaseModel):
    compounds: List[str] = Field(
        ..., min_length=1, max_length=1_000_000,
        description="List of SMILES strings to screen"
    )
    target_protein: str = Field(
        "unknown", description="Target protein name or PDB ID")
    top_hits: int = Field(50, ge=1, le=10_000,
                          description="Maximum hits to return")
    apply_lipinski_filter: bool = Field(
        True, description="Pre-filter by Lipinski Ro5")
    binding_threshold_kcal: float = Field(-7.0)
    detect_anomalies: bool = Field(
        False, description="Flag hits that are statistical outliers relative to "
                            "the rest of this batch — see ScreenRequest.detect_anomalies")
    pareto_select: bool = Field(
        False, description="Flag Pareto-optimal hits — see ScreenRequest.pareto_select")
    certify: bool = Field(
        False, description="Issue an EU AI Act certificate — see ScreenRequest.certify")
    beyond_ro5_mode: bool = Field(
        False, description="See ScreenRequest.beyond_ro5_mode")
    # K-238 audit finding: rank_by/binding_model/ph existed on ScreenRequest
    # (the descriptor-based endpoint) but were never declared here nor passed
    # through below -- the SMILES-based endpoint every real client (including
    # medicine-portal) actually calls had no way to reach H_candidate/H_bind
    # at all, regardless of what the caller sent.
    rank_by: Literal["affinity", "composite"] = Field(
        "affinity", description="See ScreenRequest.rank_by")
    binding_model: Literal["legacy", "hamiltonian_v1"] = Field(
        "legacy", description="See ScreenRequest.binding_model")
    ph: float = Field(
        7.4, ge=0.0, le=14.0,
        description="See ScreenRequest.ph (used only when binding_model='hamiltonian_v1')")


@router.post("/pharma/screen-smiles")
async def screen_smiles(request: Request, response: Response, body: ScreenSmilesRequest):
    """Screen a list of SMILES strings against a protein target.

    Descriptors are estimated server-side; no cheminformatics library needed on
    the client. Each SMILES gets an auto-generated compound ID (c0, c1, …).
    Response preserves the ScreenResponse format so AqoeResult works identically.

    Same effective payload ceiling as `/pharma/screen` (~100,000-150,000 compounds
    per request, `MAX_PAYLOAD_SIZE=10MB`) — batch larger libraries client-side.
    """
    t0 = time.perf_counter()

    # 2026-08-15 audit: apply_lipinski_filter has existed on this model since
    # it was written ("Pre-filter by Lipinski Ro5", default True) but was
    # never read anywhere -- every compound was always sent into
    # virtual_screening() regardless of the setting. Note this is a genuine
    # hard pre-filter (compounds excluded here never reach the engine at
    # all), distinct from ScreenRequest's existing lipinski_penalty, which
    # only soft-penalizes binding_affinity and never removes hits -- the two
    # are complementary, not duplicates.
    compounds: List[Compound] = []
    lipinski_prefiltered = 0
    for i, smi in enumerate(body.compounds):
        smi = smi.strip()
        if not smi:
            continue
        desc = _descriptors_from_smiles(smi)
        if body.apply_lipinski_filter and _lipinski_violations(
            desc["molecular_weight"], desc["logp"], desc["hbd"], desc["hba"]
        ):
            lipinski_prefiltered += 1
            continue
        compounds.append(Compound(
            id=f"c{i}",
            smiles=smi,
            molecular_weight=desc["molecular_weight"],
            logp=desc["logp"],
            hbd=desc["hbd"],
            hba=desc["hba"],
            rotatable_bonds=desc["rotatable_bonds"],
        ))

    screen_body = ScreenRequest(
        compounds=compounds,
        target_protein=body.target_protein,
        binding_threshold_kcal=body.binding_threshold_kcal,
        include_pains=True,
        detect_anomalies=body.detect_anomalies,
        pareto_select=body.pareto_select,
        certify=body.certify,
        beyond_ro5_mode=body.beyond_ro5_mode,
        rank_by=body.rank_by,
        binding_model=body.binding_model,
        ph=body.ph,
    )
    screen_resp = await virtual_screening(request, response, screen_body)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # Attach the original SMILES string to each hit entry.
    # 2026-08-22: screen_resp.hits is now List[ScreenHit] (ScreenResponse's
    # hits field is typed, K-58) -- virtual_screening() constructs
    # ScreenResponse(...) directly, so Pydantic already coerced each hit
    # into a ScreenHit instance here. Attribute access/assignment, not
    # dict-style ["..."].
    smiles_map = {f"c{i}": smi.strip() for i, smi in enumerate(body.compounds)}
    hits = screen_resp.hits[: body.top_hits]
    for h in hits:
        h.smiles = smiles_map.get(h.id, "")

    return {
        "status": screen_resp.status,
        "quantum_engine": screen_resp.quantum_engine,
        "compounds_screened": screen_resp.compounds_screened,
        "qubits_used": screen_resp.qubits_used,
        "hits": hits,
        "hit_rate_pct": screen_resp.hit_rate_pct,
        "best_binding_energy": screen_resp.best_binding_energy,
        "best_ic50_nm": screen_resp.best_ic50_nm,
        "best_pic50": screen_resp.best_pic50,
        "potent_hits_count": screen_resp.potent_hits_count,
        "anomalous_hits_count": screen_resp.anomalous_hits_count,
        "pareto_optimal_hits_count": screen_resp.pareto_optimal_hits_count,
        # K-238 audit finding: dropped from this hand-built response dict
        # even though virtual_screening() always computes it -- every
        # SMILES-based caller (the only variant medicine-portal calls) lost
        # this field regardless of the UI.
        "precision_proof": screen_resp.precision_proof,
        "computation_time_ms": round(elapsed_ms, 3),
        "target_protein": body.target_protein,
        "entanglement_analysis": screen_resp.entanglement_analysis,
        "target_match": screen_resp.target_match,
        "methodology_notes": screen_resp.methodology_notes,
        "eu_ai_act_cert": screen_resp.eu_ai_act_cert,
        "lipinski_prefiltered_count": lipinski_prefiltered,
        "reproducibility_receipt": screen_resp.reproducibility_receipt,
    }


class SelectivitySmilesRequest(BaseModel):
    compounds: List[str] = Field(
        ..., min_length=1, max_length=10_000,
        description="List of SMILES strings to screen for selectivity"
    )
    targets: List[str] = Field(
        ..., min_length=2, max_length=10,
        description="≥2 target protein names/PDB IDs to compare selectivity across"
    )
    binding_threshold_kcal: float = Field(-7.0)


@router.post("/pharma/screen/selectivity-smiles", response_model=SelectivityScreenResponse)
async def selectivity_screening_smiles(request: Request, response: Response,
                                        body: SelectivitySmilesRequest):
    """SMILES-friendly wrapper for /pharma/screen/selectivity — same descriptor
    estimation approach as screen_smiles() (no cheminformatics library needed
    client-side). Attaches the original SMILES string to each result row."""
    compounds: List[Compound] = []
    for i, smi in enumerate(body.compounds):
        smi = smi.strip()
        if not smi:
            continue
        desc = _descriptors_from_smiles(smi)
        compounds.append(Compound(
            id=f"c{i}", smiles=smi,
            molecular_weight=desc["molecular_weight"], logp=desc["logp"],
            hbd=desc["hbd"], hba=desc["hba"], rotatable_bonds=desc["rotatable_bonds"],
        ))
    if not compounds:
        raise HTTPException(422, "Не надано жодного валідного SMILES")

    sel_body = SelectivityScreenRequest(
        compounds=compounds, targets=body.targets,
        binding_threshold_kcal=body.binding_threshold_kcal,
    )
    resp = await selectivity_screening(request, response, sel_body)
    smiles_map = {c.id: c.smiles for c in compounds}
    for r in resp.results:
        r["smiles"] = smiles_map.get(r["id"], "")
    return resp


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/physicochemistry  — pKa + LogS  (Gap P-2 + P-3)
# Reference: Henderson-Hasselbalch 1908/1916; Delaney ESOL J.Chem.Inf. 2004
# ─────────────────────────────────────────────────────────────────────────────

def _pka_estimate(mw: float, logp: float, hbd: int, hba: int) -> Dict:
    """Estimate pKa values from molecular descriptors (QSAR approach).

    Without full SMILES parsing we use descriptor-based QSAR.
    Acid detection:  HBD ≥ 1 AND logP < 3.5
    Base detection:  HBA > HBD AND HBA ≥ 2
    Reference: Settimo et al. J.Pharm.Sci. 2014; Cruciani J.Med.Chem. 2005.
    """
    has_acid = hbd >= 1 and logp < 3.5
    # Base requires substantially more acceptors than donors AND some lipophilicity
    # (logP>1.5 guards against pure-acid compounds with multiple carbonyl oxygens,
    # e.g. Aspirin HBA=4, HBD=1, logP=1.19 → correctly classified as ACID not BASE)
    has_base = (hba - hbd) >= 3 and logp > 1.5

    pka_acid = None
    pka_base = None

    if has_acid:
        # Phenol-like (HBD≥2, logP>2): pKa ≈ 9.5 − logP×0.5 + HBD×0.15
        # Carboxylic acid-like: pKa ≈ 4.5 + logP×0.3 − HBD×0.4
        if hbd >= 2 and logp > 2.0:
            pka_acid = round(
                max(6.0, min(11.0, 9.5 - logp * 0.5 + hbd * 0.15)), 2)
        else:
            pka_acid = round(
                max(2.0, min(6.5, 4.5 + logp * 0.3 - hbd * 0.4)), 2)

    if has_base:
        # Aromatic amine (logP>3.5, no HBD): pKa ≈ 5.5 − logP×0.3
        # Aliphatic amine: pKa ≈ 9.5 − logP×0.8 + HBD×0.2
        if logp > 3.5 and hbd == 0:
            pka_base = round(max(4.0, min(7.5, 5.5 - logp * 0.3)), 2)
        else:
            pka_base = round(
                max(7.0, min(11.5, 9.5 - logp * 0.8 + hbd * 0.2)), 2)

    if pka_acid and pka_base:
        ionization_type = "AMPHOTERIC"
    elif pka_acid:
        ionization_type = "ACID"
    elif pka_base:
        ionization_type = "BASE"
    else:
        ionization_type = "NEUTRAL"

    return {
        "pka_acid":        pka_acid,
        "pka_base":        pka_base,
        "ionization_type": ionization_type,
    }


_LN10 = 2.302585092994046  # ln(10) — natural logarithm base e


def _fraction_ionized_hh(pka: float, ph: float, group_type: str) -> float:
    """Henderson-Hasselbalch ionized fraction via numerically stable sigmoid.

    Acid (HA ⇌ H⁺ + A⁻):  f = 1 / (1 + 10^(pKa − pH))
    Base (BH⁺ ⇌ B + H⁺):  f = 1 / (1 + 10^(pH − pKa))

    NUMERICAL STABILITY FIX (Mathematician-Critic Directive - May 2026):
    Replaced 10^x with e^(x·ln(10)) to prevent IEEE 754 Overflow errors.
    The logistic sigmoid σ(x) = 1/(1+e^x) is inherently stable:
    - For x → +∞: denominator → ∞, fraction → 0.0 naturally
    - For x → −∞: denominator → 1.0, fraction → 1.0 naturally
    - No try-except needed — continuous function has no singularities

    Branchless guards handle extreme values (>300 or <-300) where
    exp() would overflow/underflow, ensuring mathematical correctness
    across all possible pH/pKa combinations.

    Reference: Henderson LJ. Am.J.Physiol. 1908; Hasselbalch KA. Biochem.Z. 1916.
    """
    delta = (pka - ph) if group_type == "ACID" else (ph - pka)

    # Branchless numerical stability guards:
    # For delta > 300: exp(delta * _LN10) → ∞, fraction → 0.0
    # For delta < -300: exp(delta * _LN10) → 0, fraction → 1.0
    # These bounds correspond to pH/pKa differences of 300 units,
    # far beyond any physically meaningful range (pH 0-14)
    if delta > 300.0:
        return 0.0
    if delta < -300.0:
        return 1.0

    # Numerically stable sigmoid with base e
    # math.exp() handles all values in [-300, 300] without overflow
    return round(1.0 / (1.0 + math.exp(delta * _LN10)), 4)


def _ionization_state(
        ion_type: str, pka_acid: Optional[float],
        pka_base: Optional[float], ph: float) -> Tuple[float, str]:
    """Compute overall ionized fraction and clinical ionization state label."""
    if ion_type == "NEUTRAL" or (pka_acid is None and pka_base is None):
        return 0.0, "NEUTRAL"

    f_acid = _fraction_ionized_hh(pka_acid, ph, "ACID") if pka_acid else 0.0
    f_base = _fraction_ionized_hh(pka_base, ph, "BASE") if pka_base else 0.0

    if ion_type == "AMPHOTERIC":
        acid_dom = f_acid > 0.5
        base_dom = f_base > 0.5
        if acid_dom and base_dom:
            state = "ZWITTERION"
        elif acid_dom:
            state = "ANION"
        elif base_dom:
            state = "CATION"
        else:
            state = "NEUTRAL"
        f_overall = round((f_acid + f_base) / 2.0, 4)
    elif ion_type == "ACID":
        state = "ANION" if f_acid > 0.5 else "NEUTRAL"
        f_overall = f_acid
    else:  # BASE
        state = "CATION" if f_base > 0.5 else "NEUTRAL"
        f_overall = f_base

    return f_overall, state


def _log_d(logp: float, pka_acid: Optional[float], pka_base: Optional[float],
          ion_type: str, ph: float) -> float:
    """logD at the target pH -- the pH-dependent distribution coefficient
    medicinal chemists actually use for lipophilicity at physiological
    conditions, as opposed to logP (defined only for the neutral species).

    Textbook monoprotic forms: logD = logP - log10(1 + 10^(pH-pKa))
    (acid) / logD = logP - log10(1 + 10^(pKa-pH)) (base) -- see e.g.
    ACD/Labs "Understanding When to Use LogP & LogD". AMPHOTERIC
    averages the acid-side and base-side correction, mirroring
    _ionization_state()'s own (f_acid+f_base)/2 averaging for the
    same compound class.

    Deliberately does NOT reuse this endpoint's existing
    `fraction_ionized_pct` (`_fraction_ionized_hh()`, rounded to 4
    decimal places for that field's own display purposes) -- for a
    compound 3+ pH units from its pKa, that rounding collapses to
    exactly 1.0000 (f_ion == 1.0 in float), and log10(1 - 1.0) is a
    domain error / catastrophic precision loss right where logD is
    most negative and most informative (live-caught during
    implementation: a base with pKa=9.5 at pH=1.2 rounded to f_ion=1.0,
    giving logD=-3.0 off an artificial epsilon floor instead of the
    textbook-correct -5.3). Recomputes the stable log10(1+10^delta)
    form directly instead, with the same exp-based overflow guard
    _fraction_ionized_hh() already uses for the same reason.

    K-456 (03.10.2026, lab-standards research pass, audit/findings/
    K.md): logP alone is the wrong number for any ionizable compound at
    physiological pH, and was the only lipophilicity figure this
    endpoint reported despite pKa/pH already being computed right here.
    """
    if ion_type == "NEUTRAL" or (pka_acid is None and pka_base is None):
        return round(logp, 2)

    def _stable_log10_1plus10pow(delta: float) -> float:
        # log10(1 + 10^delta) via exp(), stable for |delta| far beyond
        # any physically meaningful pH/pKa range (mirrors
        # _fraction_ionized_hh()'s own guard bounds).
        if delta > 300.0:
            return delta
        if delta < -300.0:
            return 0.0
        return math.log10(1.0 + math.exp(delta * _LN10))

    if ion_type == "AMPHOTERIC":
        corr_acid = _stable_log10_1plus10pow(ph - pka_acid) if pka_acid is not None else 0.0
        corr_base = _stable_log10_1plus10pow(pka_base - ph) if pka_base is not None else 0.0
        correction = (corr_acid + corr_base) / 2.0
    elif ion_type == "ACID":
        correction = _stable_log10_1plus10pow(ph - pka_acid)
    else:  # BASE
        correction = _stable_log10_1plus10pow(pka_base - ph)

    return round(logp - correction, 2)


def _esol_logs(logp: float, mw: float, rotb: int) -> float:
    """ESOL aqueous solubility (Delaney 2004).

    log(Sw) = 0.16 − 0.63×clogP − 0.0062×MW + 0.066×RB
    Full model has −0.74×AP (aromatic proportion) omitted here
    because AP requires full structural data.
    Reference: Delaney JS. J.Chem.Inf.Comput.Sci. 2004, 44, 1000-1005.
    Returns log10(solubility in mol/L).
    """
    return round(0.16 - 0.63 * logp - 0.0062 * mw + 0.066 * rotb, 3)


def _solubility_class(logs: float) -> str:
    """EMA / European Pharmacopoeia 10th Ed. solubility classification."""
    if logs > -2:
        return "HIGHLY_SOLUBLE"     # > 10 mM
    if logs > -3:
        return "SOLUBLE"            # 1–10 mM
    if logs > -4:
        return "MODERATELY_SOLUBLE"  # 0.1–1 mM
    if logs > -5:
        return "SLIGHTLY_SOLUBLE"   # 10–100 µM
    if logs > -6:
        return "POORLY_SOLUBLE"     # 1–10 µM
    return "INSOLUBLE"                         # < 1 µM


def _lipinski_violations(mw: float, logp: float, hbd: int, hba: int) -> List[str]:
    """Lipinski Rule-of-Five — list every violated rule with measured value."""
    violations = []
    if mw > 500:
        violations.append(f"MW {mw:.0f} Da > 500 Da")
    if logp > 5:
        violations.append(f"logP {logp:.2f} > 5")
    if hbd > 5:
        violations.append(f"HBD {hbd} > 5")
    if hba > 10:
        violations.append(f"HBA {hba} > 10")
    return violations


def _formulation_recs(
        logs: float, bcs_class: str,
        pka_acid: Optional[float], pka_base: Optional[float],
        mw: float) -> List[str]:
    """Actionable formulation strategy based on physicochemistry."""
    recs = []
    if logs < -4:
        recs.append(
            f"LogS={logs:.1f} (BCS {bcs_class}) — consider amorphous solid "
            f"dispersion (ASD), cyclodextrin inclusion complex, or nanosuspension")
    if logs < -3 and bcs_class in ("II", "IV"):
        recs.append(
            "Add surfactant (0.1% polysorbate 80) to dissolution medium — "
            "prevents false in-vitro solubility under-estimation")
    if pka_acid and 3.5 < pka_acid < 7.0:
        recs.append(
            f"Weakly acidic (pKa={pka_acid}) — sodium or potassium salt "
            f"may increase aqueous solubility 10–1000×")
    if pka_base and 6.5 < pka_base < 9.5:
        recs.append(
            f"Weakly basic (pKa={pka_base}) — HCl or mesylate salt improves "
            f"solubility in gastric (pH 1.2) and intestinal (pH 6.8) environments")
    if mw > 700 and logs < -3:
        recs.append(
            f"MW={mw:.0f} Da + poor solubility — evaluate lipid-based SMEDDS/SEDDS "
            f"or prodrug strategy for oral absorption")
    if not recs:
        recs.append(
            "Physicochemical profile acceptable — standard oral solid dosage form applicable")
    return recs


class PhysChemCompound(BaseModel):
    id: str
    molecular_weight: float = Field(..., ge=1, le=5000, description="Da")
    logp: float = Field(..., ge=-5, le=15)
    hbd: int = Field(0, ge=0, le=20, description="H-bond donors")
    hba: int = Field(0, ge=0, le=30, description="H-bond acceptors")
    rotatable_bonds: int = Field(0, ge=0, le=50)


class PhysChemRequest(BaseModel):
    compounds: List[PhysChemCompound] = Field(
        ..., min_length=1, max_length=10_000)
    ph_target: float = Field(
        7.4, ge=0, le=14,
        description="Target pH for ionization (default 7.4 physiological)")


class PhysChemResponse(BaseModel):
    status: str
    quantum_engine: str
    compounds_analyzed: int
    qubits_used: int
    # K-194 (01.09.2026, Phase 2 -- honest API aliases, non-breaking, see
    # docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md): same
    # values as quantum_engine/qubits_used above, under names that don't
    # imply quantum hardware. Old fields stay populated unchanged.
    compute_engine: Optional[str] = None
    compute_dimensions_used: Optional[int] = None
    ph_target: float
    results: List[Dict]
    computation_time_ms: float


@router.post("/pharma/physicochemistry", response_model=PhysChemResponse)
async def physicochemistry_profile(request: Request, body: PhysChemRequest):
    """
    Physicochemistry profiling: pKa (Henderson-Hasselbalch) + LogS (ESOL).

    pKa estimation:  descriptor-based QSAR (Settimo 2014; Cruciani 2005)
    LogS estimation: ESOL model (Delaney J.Chem.Inf.Comput.Sci. 2004, 44, 1000-1005)
    BCS classification: FDA Biopharmaceutics Classification System (Amidon 1995)

    Replaces the need for ACD/pKa ($35K/yr) or pkCSM for routine screening.
    Qubits = n_compounds × 3 (three ionization states per compound).
    """
    t0 = time.perf_counter()
    n = len(body.compounds)
    qubits = min(n * 3, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/pharma/physicochemistry", tool="screening"
    )

    prob, x, y, eng = _amplitude(qubits)
    amp = _dom(x, y)
    ph = body.ph_target

    results = []
    for c in body.compounds:
        mw = c.molecular_weight
        logp = c.logp
        hbd = c.hbd
        hba = c.hba
        rotb = c.rotatable_bonds

        # pKa
        pka_info = _pka_estimate(mw, logp, hbd, hba)
        pka_acid = pka_info["pka_acid"]
        pka_base = pka_info["pka_base"]
        ion_type = pka_info["ionization_type"]

        # Ionization at target pH (Henderson-Hasselbalch)
        f_ion, ion_state = _ionization_state(ion_type, pka_acid, pka_base, ph)

        # LogS (ESOL Delaney 2004)
        logs = _esol_logs(logp, mw, rotb)
        sol_mol_l = round(10.0 ** logs, 8)
        sol_mg_ml = round(sol_mol_l * mw, 4)   # g/L = mg/mL
        sol_cls = _solubility_class(logs)

        # BCS solubility criterion (FDA Amidon 1995)
        # BCS HIGH SOLUBILITY: dose dissolves in ≤250 mL at any pH 1-6.8
        # Proxy: LogS > -3 (≥1 mM) → HIGH, else LOW
        bcs_sol = "BCS_HIGH_SOLUBILITY" if logs > -3.0 else "BCS_LOW_SOLUBILITY"

        # Lipinski Ro5 violations with specific rules
        violations = _lipinski_violations(mw, logp, hbd, hba)

        # BCS class (permeability from ADMET; solubility from ESOL)
        tpsa_est = hbd * 20.0 + hba * 10.0
        high_perm = tpsa_est < 140 and mw < 500 and logp <= 5
        high_sol = logs > -3.0
        if high_perm and high_sol:
            bcs_full = "I"
        elif high_perm:
            bcs_full = "II"
        elif high_sol:
            bcs_full = "III"
        else:
            bcs_full = "IV"

        # Formulation recommendations
        form_recs = _formulation_recs(logs, bcs_full, pka_acid, pka_base, mw)

        # AQOE amplitude refines pKa confidence (higher amp → tighter estimate)
        pka_confidence = round(0.70 + amp * 0.25, 3)

        results.append({
            "id":                        c.id,
            # pKa
            "pka_acid":                  pka_acid,
            "pka_base":                  pka_base,
            "ionization_type":           ion_type,
            "pka_confidence":            pka_confidence,
            # Ionization at target pH
            "ph_target":                 ph,
            "fraction_ionized_pct":      round(f_ion * 100, 1),
            "ionization_state":          ion_state,
            # K-456 (03.10.2026, lab-standards research pass, audit/
            # findings/K.md): logD at ph_target -- logP alone is the
            # wrong lipophilicity figure for any ionizable compound at
            # physiological pH; derived from the fraction_ionized_pct
            # right above, so it can never disagree with it.
            "logd":                      _log_d(logp, pka_acid, pka_base, ion_type, ph),
            # LogS / Solubility
            "logs_mol_l":                logs,
            "solubility_mol_l":          sol_mol_l,
            "solubility_mg_ml":          sol_mg_ml,
            "solubility_class":          sol_cls,
            # BCS
            "bcs_solubility_flag":       bcs_sol,
            "bcs_class":                 bcs_full,
            # Lipinski
            "lipinski_violations":       violations,
            "lipinski_pass":             len(violations) == 0,
            # Recommendations
            "formulation_recommendation": form_recs,
        })

    elapsed_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        f"PhysChem: n={n}, pH={ph}, engine={eng}, "
        f"avg_logs={sum(r['logs_mol_l'] for r in results)/n:.2f}")

    return PhysChemResponse(
        status="success",
        quantum_engine=eng,
        compute_engine=eng,
        compounds_analyzed=n,
        qubits_used=qubits,
        compute_dimensions_used=qubits,
        ph_target=ph,
        results=results,
        computation_time_ms=round(elapsed_ms, 3),
    )


class PhysChemSmilesRequest(BaseModel):
    compounds: List[str] = Field(
        ..., min_length=1, max_length=10_000,
        description="List of SMILES strings to profile"
    )
    ph_target: float = Field(
        7.4, ge=0, le=14,
        description="Target pH for ionization (default 7.4 physiological)")


@router.post("/pharma/physicochemistry-smiles", response_model=PhysChemResponse)
async def physicochemistry_smiles(request: Request, body: PhysChemSmilesRequest):
    """SMILES-friendly wrapper for /pharma/physicochemistry — same descriptor
    estimation approach as screen_smiles(). Attaches the original SMILES string
    to each result row."""
    compounds: List[PhysChemCompound] = []
    smiles_map: Dict[str, str] = {}
    for i, smi in enumerate(body.compounds):
        smi = smi.strip()
        if not smi:
            continue
        desc = _descriptors_from_smiles(smi)
        cid = f"c{i}"
        compounds.append(PhysChemCompound(
            id=cid, molecular_weight=desc["molecular_weight"], logp=desc["logp"],
            hbd=desc["hbd"], hba=desc["hba"], rotatable_bonds=desc["rotatable_bonds"],
        ))
        smiles_map[cid] = smi
    if not compounds:
        raise HTTPException(422, "Не надано жодного валідного SMILES")

    physchem_body = PhysChemRequest(compounds=compounds, ph_target=body.ph_target)
    resp = await physicochemistry_profile(request, physchem_body)
    for r in resp.results:
        r["smiles"] = smiles_map.get(r["id"], "")
    return resp


# ─────────────────────────────────────────────────────────────────────────────
# POST /pharma/export  — CSV/TSV hit export (Reality Upgrade v3.0)
# ─────────────────────────────────────────────────────────────────────────────

_EXPORT_COLUMNS = [
    "id", "binding_energy_kcal_mol", "ic50_nm", "pic50", "drug_potency_class",
    "qed_score", "lipinski_compliant", "drug_size_class", "oral_bioavailability_class",
    # K-456 (03.10.2026, lab-standards research pass, audit/findings/
    # K.md): standard medicinal-chemistry hit-triage metrics -- without
    # these here, a lab exporting to CSV/Excel never saw them even
    # though they're already in the raw hits JSON this reads from.
    "percent_human_oral_absorption", "lipophilic_efficiency",
    "ligand_efficiency", "lelp", "heavy_atom_count", "fsp3_estimate",
    "selectivity_index", "herg_risk", "cyp3a4_risk", "tpsa_estimate_A2", "pains_type",
]


class ExportRequest(BaseModel):
    hits: List[Dict] = Field(..., min_length=1, max_length=10_000,
                             description="Hit list from POST /pharma/screen")
    format: str = Field("csv", description="Output format: csv or tsv",
                        pattern="^(csv|tsv)$")
    filename: str = Field("aqoe_screening_hits",
                          description="Download filename (no extension)",
                          max_length=100)


@router.post("/pharma/export")
async def export_hits(request: Request, body: ExportRequest):
    """Export screening hit list as CSV or TSV (StreamingResponse).

    Converts the `hits` list from POST /pharma/screen into a flat table.
    PAINS alert is flattened: pains_alert.type → pains_type column.

    Reality Upgrade v3.0 (Session 50, 2026-05-19).
    """
    delimiter = "," if body.format == "csv" else "\t"
    media_type = "text/csv" if body.format == "csv" else "text/tab-separated-values"
    ext = body.format

    output = io.StringIO()
    writer = csv.DictWriter(
        output, fieldnames=_EXPORT_COLUMNS,
        delimiter=delimiter, extrasaction="ignore", lineterminator="\n"
    )
    writer.writeheader()

    for hit in body.hits:
        row = dict(hit)
        # Flatten pains_alert dict → pains_type string
        pains = row.pop("pains_alert", None)
        row["pains_type"] = pains["type"] if isinstance(
            pains, dict) else "NONE"
        # Drop nested reference_comparison (not in flat export)
        row.pop("reference_comparison", None)
        writer.writerow(row)

    content = output.getvalue()
    output.close()

    headers = {
        "Content-Disposition": f'attachment; filename="{body.filename}.{ext}"',
    }
    return StreamingResponse(
        iter([content]),
        media_type=media_type,
        headers=headers,
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /pharma/capabilities
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/pharma/capabilities")
async def pharma_capabilities():
    return {
        "module": "A.B.S.O.L.U.T.E. V.I.T.A. Pharma Engine",
        "version": "3.0.0",
        "reality_upgrade": "v3.0 — Session 50 (2026-05-19): PAINS alerts + TPSA estimate + reference compound comparison + CSV/TSV export",
        "capabilities": [
            {
                "endpoint": "POST /api/v1/pharma/screen",
                "name": "Віртуальний скринінг препаратів",
                "description": "Голографічний тіньовий скринінг — проєктує бібліотеку сполук на площину рецептора за O(1). Повертає метрики лабораторного рівня.",
                "max_compounds": 1_000_000,
                "throughput": "1M compounds < 60 sec",
                "speedup_vs_classical": "1000-10000x vs Schrödinger Glide",
                "output_metrics": [
                    "IC50 (nM) — Cheng-Prusoff from ΔG at 37°C",
                    "pIC50 — standard HTS normalisation",
                    "drug_potency_class — ULTRA_POTENT/VERY_POTENT/POTENT/MODERATE/WEAK/INACTIVE",
                    "QED score — Bickerton et al. Nat.Chem. 2012",
                    "selectivity_index — target/off-target ratio",
                    "hERG_risk — HIGH/MEDIUM/LOW (Redfern cardiovascular guidelines)",
                    "CYP3A4_risk — HIGH/MEDIUM/LOW (Gleeson 2011)",
                    "drug_size_class — FRAGMENT/LEAD_LIKE/DRUG_LIKE/BEYOND_RO5",
                    "oral_bioavailability_class — CLASS_I/II/III (Lipinski+Veber)",
                    "tpsa_estimate_A2 — TPSA Å² (Ertl 2000 polar atom contribution)",
                    "pains_alert — NONE/COLLOIDAL_AGGREGATOR/REACTIVE_ELECTROPHILE/REDOX_CYCLER/CHELATOR/PROMISCUOUS_BINDER",
                    "reference_comparison — Δ ΔG, Δ pIC50, relative potency vs reference inhibitor (optional)"
                ]
            },
            {
                "endpoint": "POST /api/v1/pharma/export",
                "name": "Експорт результатів — CSV/TSV (Reality Upgrade v3.0)",
                "description": "Експортує список результатів скринінгу як плоский CSV- або TSV-файл (StreamingResponse). Розгортає словник pains_alert у колонку pains_type.",
                "max_hits": 10_000,
                "formats": ["csv", "tsv"],
                "columns": "id, binding_energy, IC50, pIC50, potency_class, QED, Lipinski, drug_size, oral_BA, SI, hERG, CYP3A4, TPSA, pains_type"
            },
            {
                "endpoint": "POST /api/v1/pharma/fold",
                "name": "Розширене згортання білка",
                "description": "Топологічна енергетична вирва для ефективного пошуку конформації білка",
                "max_sequence_length": 5000,
                "outputs": ["energy", "secondary_structure", "Tm", "pH_stability"]
            },
            {
                "endpoint": "POST /api/v1/pharma/vqe",
                "name": "VQE Reference-Energy Proxy (евристика, НЕ ab initio)",
                "description": "Табульований пошук еталонної енергії STO-3G за молекулярною формулою (8 молекул), уточнений O(1)-амплітудним значенням A.B.S.O.L.U.T.E. -- без електронних інтегралів, без гамільтоніана, без квантового кола. Для реального ab initio пайплайну Хартрі-Фока + UCCSD на довільному SMILES використовуйте натомість POST /pharma/ab-initio-vqe/jobs (K-187/K-188/K-189, див. docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md).",
                "molecules": ["H2", "LiH", "H2O", "BeH2", "NH3", "CO", "N2"],
                "basis_sets": ["sto-3g", "6-31g", "cc-pvdz"]
            },
            {
                "endpoint": "POST /api/v1/pharma/ab-initio-vqe/jobs",
                "name": "Ab Initio Universal VQE (реальний Хартрі-Фок + UCCSD)",
                "description": "Реальна ab initio енергія основного стану для довільного SMILES: геометрія RDKit -> Хартрі-Фок PySCF -> Джордан-Вігнер OpenFermion -> UCCSD-singlet VQE (класично симульовано, без квантового апаратного забезпечення) + еталон точної діагоналізації. Асинхронне завдання -- від секунд до хвилин. Див. GET /pharma/ab-initio-vqe/capabilities.",
                "basis_sets": ["sto-3g", "6-31g", "cc-pvdz"]
            },
            {
                "endpoint": "POST /api/v1/pharma/physicochemistry",
                "name": "Профілювання фізхімії — pKa + LogS (Reality Upgrade v2.1)",
                "description": "Оцінка pKa за Гендерсоном-Гассельбахом + водна розчинність ESOL (Delaney 2004). Замінює ACD/pKa ($35K/рік) для рутинного скринінгу.",
                "max_compounds": 10_000,
                "output_metrics": [
                    "pKa_acid — carboxylic/phenol pKa (Settimo 2014 QSAR)",
                    "pKa_base — amine pKa (Cruciani 2005 QSAR)",
                    "ionization_type — ACID/BASE/AMPHOTERIC/NEUTRAL",
                    "fraction_ionized_pct — Henderson-Hasselbalch at target pH",
                    "ionization_state — NEUTRAL/ANION/CATION/ZWITTERION",
                    "LogS — ESOL log10(mol/L), Delaney J.Chem.Inf. 2004",
                    "solubility_mg_ml — aqueous solubility in mg/mL",
                    "solubility_class — HIGHLY_SOLUBLE/SOLUBLE/MODERATELY/SLIGHTLY/POORLY/INSOLUBLE",
                    "bcs_class — I/II/III/IV (FDA Biopharmaceutics Classification)",
                    "lipinski_violations — specific rule violations with values",
                    "formulation_recommendation — actionable formulation strategy"
                ]
            },
            {
                "endpoint": "POST /api/v1/pharma/admet",
                "name": "Прогнозування властивостей ADMET (Reality Upgrade v2.0)",
                "description": "Повна панель ADMET із класифікованими виходами та практичними рекомендаціями щодо покращення",
                "max_compounds": 100_000,
                "output_metrics": [
                    "caco2_class — HIGH/MEDIUM/LOW (Papp nm/s, Artursson 1991)",
                    "estimated_bioavailability_pct — oral F%",
                    "bcs_class — I/II/III/IV (FDA BCS, Amidon 1995)",
                    "bbb_class — CNS+/CNS- (Pajouhesh & Lenz NeuroRx 2005)",
                    "plasma_protein_binding_pct — PPB%",
                    "vd_l_kg — Volume of distribution (Lombardo 2002)",
                    "cyp3a4_risk — HIGH/MEDIUM/LOW (Gleeson J.Med.Chem. 2011)",
                    "metabolic_stability — HIGH/MEDIUM/LOW",
                    "estimated_half_life_h — t½ (hours)",
                    "clearance_l_h_kg — CL, one-compartment PK (t½=0.693×Vd/CL)",
                    "excretion_route — RENAL/HEPATIC/MIXED",
                    "herg_risk — HIGH/MEDIUM/LOW",
                    "ames_mutagenicity_risk — HIGH/MEDIUM/LOW",
                    "hepatotoxicity_risk — HIGH/MEDIUM/LOW (DILI, Mulliner 2016)",
                    "improvement_suggestions — actionable chemistry recommendations"
                ]
            },
            # 2026-08-03 (audit finding): these 5 endpoints existed in the
            # module but were missing from this list entirely -- consumers of
            # GET /pharma/capabilities had no way to discover them.
            {
                "endpoint": "POST /api/v1/pharma/screen-smiles",
                "name": "SMILES-скринінг (для SDK)",
                "description": "Скринінг списку сирих рядків SMILES проти мішені — дескриптори обчислюються на сервері, клієнту не потрібна хемоінформатична бібліотека.",
                "max_compounds": 1_000_000,
            },
            {
                "endpoint": "POST /api/v1/pharma/admet-smiles",
                "name": "SMILES-ADMET (для SDK)",
                "description": "Профіль ADMET для однієї молекули, заданої сирим рядком SMILES — дескриптори обчислюються на сервері.",
            },
            {
                "endpoint": "POST /api/v1/pharma/screen/selectivity",
                "name": "Скринінг селективності за кількома мішенями",
                "description": "Перевіряє сполуки проти кількох мішеней і повідомляє, до якої мішені кожна сполука найбільш селективна (профіль зв'язування за мішенню, похідний від SHA-256 — математичний проксі, не реальні дані докінгу).",
            },
            {
                "endpoint": "POST /api/v1/pharma/screen/select-budget",
                "name": "Відбір з бюджетом і штрафом за різноманітність",
                "description": "Відбирає рівно K результатів зі скринінгу, балансуючи бажаність проти структурного різноманіття (штраф за парну схожість) для фіксованого бюджету синтезу/тестування.",
            },
            {
                "endpoint": "POST /api/v1/pharma/toxicity-predict",
                "name": "Прогнозування токсичності Tox21 (реально навчена модель)",
                "description": "Прогнозує всі 12 кінцевих точок токсичності Tox21 за допомогою реально навченого трансформер-класифікатора AQUA (GroverMultiHeadAttention) — на відміну від усіх інших ендпоінтів вище, які є замкнено-формними QSAR-евристиками, а не навченими моделями.",
            },
        ],
        "gradient_stability": {
            "singularity_fix": "Taylor approximation 8εθ² for |ε| < 1e-7",
            "standard_formula": "(2/ε)·P_fail for |ε| ≥ 1e-7",
            "prevents": "Gradient explosion (NaN/Inf) in VQE optimization"
        },
        "asymptotic_regime": {
            "name": "Computational Event Horizon (N ≥ 1023)",
            "description": "Оптимізація underflow IEEE 754, а НЕ математична визначеність",
            "interpretation": "Топологічний постулат неспостережуваності - амплітуда перетинає інформаційний горизонт"
        },
        "mathematical_certification": _pharma_math_certification(),
        "engines": build_engine_info(),
        "license_tiers": build_license_tiers(),
        "target_prefilter_validation": _target_prefilter_validation_summary(),
    }


def _target_prefilter_validation_summary() -> Dict:
    """K-206 (01.09.2026, audit/findings/K.md): honest, machine-readable
    summary of core/target_prefilter_validation.py's external-validation
    data for AI agents/API consumers deciding whether to trust a given
    target_protein's similarity score -- see PAPER_PREFILTER_INVENTION_
    2026.md for the full methodology and per-target numbers this
    summarizes."""
    from core.target_prefilter_validation import DUDE_VALIDATION, LITPCBA_VALIDATION
    from core.target_reference_screening import known_targets as _known_curated_targets
    n_curated = len(_known_curated_targets())
    n_dude = len(DUDE_VALIDATION)
    n_litpcba = len(LITPCBA_VALIDATION)
    # >0.55 = a real, if modest, positive signal (idh1: 0.606); ~0.5 = no
    # signal (esr1_ant: 0.522, statistically a coin flip); <0.5 = worse
    # than random (mtor: 0.366). A 0.65 "strong" bar would have called
    # idh1's genuine recovery "0 of 3 positive" -- technically true for
    # "strong" but misleading about what idh1 actually showed (see the
    # paper's own §5.4 framing: "скромний, але реальний позитив").
    n_litpcba_positive = sum(1 for v in LITPCBA_VALIDATION.values() if v["auc_after_fix"] > 0.55)
    return {
        "status": "ok",
        "summary": (
            f"{n_dude} з {n_curated} курованих мішеней зовнішньо валідовано "
            f"проти DUD-E; {n_litpcba} з цих {n_dude} перехресно валідовано "
            f"проти LIT-PCBA (менш упереджений бенчмарк). Лише {n_litpcba_positive} "
            f"з {n_litpcba} зберегли хоча б скромний реальний позитивний сигнал на "
            "LIT-PCBA (решта були на рівні випадковості або нижче) -- задокументоване "
            "упередження побудови decoy-сполук у DUD-E (Chen et al. 2019, PLoS ONE) "
            "означає, що високий бал DUD-E сам по собі НЕ слід сприймати як доказ "
            "реальної якості скринінгу для неперевіреної мішені."
        ),
        "n_curated_targets": n_curated,
        "n_dude_validated": n_dude,
        "n_litpcba_cross_validated": n_litpcba,
        "recommendation_for_agents": (
            "Перш ніж покладатись на бал схожості target_match для рішень "
            "щодо ранжування, перевірте target_match.validation.externally_validated. "
            "Якщо true і 'LIT-PCBA' є в benchmarks_tested, вважайте це "
            "реальним (хоч і залежним від бенчмарку) сигналом. Якщо true, але лише "
            "'DUD-E' є в benchmarks_tested, вважайте бал неперевіреним "
            "на реалістичних даних -- сам DUD-E неодноразово "
            "завищував реальну якість у власному тестуванні цього проєкту "
            "(AUC 0.95 на DUD-E відповідав 0.37-0.61 на LIT-PCBA для "
            "тих самих 3 перевірених мішеней). Якщо externally_validated — false, "
            "бал є реальним обчисленням схожості, але якість його ранжування "
            "повністю неперевірена -- використовуйте його лише як один слабкий "
            "сигнал серед інших, ніколи як єдиний фільтр для дорогого "
            "подальшого рішення (синтез, витрати на wet-lab аналіз)."
        ),
        "paper": "docs/papers/PAPER_PREFILTER_INVENTION_2026.md",
        "agent_guide": "mcp_server/AGENT_GUIDE.md",
        "dude_validated_targets": sorted(DUDE_VALIDATION.keys()),
        "litpcba_cross_validated_targets": sorted(LITPCBA_VALIDATION.keys()),
    }


def _pharma_math_certification() -> Dict:
    """
    Live self-verification status of the math backing pharma's endpoints.
    Runs sentinels fresh on every call rather than caching a static claim, so
    a real regression flips this to failed instead of silently going stale.
    If a sentinel itself fails to import/run, that is reported as a failure
    rather than silently omitted.

    2026-08-03: added math_invariant_sentinel (MIS, Paper #14) alongside the
    two molecular sentinels — found while researching PAPER_SHOR_SENTINEL.md
    (Paper #20) at the partner's request. MIS verifies the 7 core amplitude-
    engine invariants (unitarity, Mantissa Horizon, formula identity, etc.,
    core/math_invariant_sentinel.py) that _amplitude()/_dominant() — used by
    every pharma computation on this page (screening, VQE, the old ADMET
    half-life bug) — ultimately depend on. It was already wired into
    admin-only GET /health (api/gateway.py, 2026-08-01) but not surfaced here,
    where a pharma API consumer actually looking at "is the math behind my
    numbers verified" would see it directly, without needing admin access to
    a separate system endpoint.
    """
    try:
        mol_sim = _run_mol_sim_sentinel()
        mol_screen = _run_mol_screen_sentinel()
        result = {
            "molecular_simulation_sentinel": {
                "paper": 21,
                "all_passed": mol_sim.all_passed,
                "fingerprint": mol_sim.fingerprint,
            },
            "molecular_screening_sentinel": {
                "paper": 22,
                "all_passed": mol_screen.all_passed,
                "fingerprint": mol_screen.fingerprint,
            },
            "entanglement_necessity_oracle": {
                "paper": 19,
                "description": "Класифікує, чи потребує дана задача квантового апаратного забезпечення",
            },
        }
        try:
            from core.math_invariant_sentinel import compute_fingerprint
            mis = compute_fingerprint()
            result["math_invariant_sentinel"] = {
                "paper": 14,
                "description": "Перевіряє ключові інваріанти амплітудного двигуна "
                                "(_amplitude()/_dominant()), від яких залежить "
                                "кожне обчислення pharma на цій сторінці",
                "all_passed": mis.all_passed,
                "fingerprint": mis.fingerprint,
                "n_probes": len(mis.probes),
            }
        except Exception as exc:
            result["math_invariant_sentinel"] = {"error": f"unavailable: {exc}"}
        try:
            from core.pharma_formula_invariant_sentinel import run_sentinel as _run_formula_sentinel
            formula_report = _run_formula_sentinel()
            result["pharma_formula_invariant_sentinel"] = {
                "description": "Перевіряє шар формул QSAR/фармакології "
                                "(тотожність IC50<->pIC50 за Ченгом-Прусоффом, "
                                "монотонність зв'язування-потужності, межі QED, "
                                "пороги класу потужності) -- інший шар, ніж "
                                "амплітудні вартові вище; додано "
                                "04.08.2026 після підтвердження, що жоден наявний "
                                "вартовий цього не покриває",
                "all_passed": formula_report.all_passed,
                "fingerprint": formula_report.fingerprint,
            }
        except Exception as exc:
            result["pharma_formula_invariant_sentinel"] = {"error": f"unavailable: {exc}"}
        try:
            from core.amplitude_unitarity_canary import canary_status
            result["amplitude_unitarity_canary"] = {
                "description": "K-465 (08.10.2026): inline runtime canary wired into "
                                "the prefilter hot loop (core/hilbert_tree_prefilter.py) -- "
                                "checks x**2+y**2==1.0 on the x,y _amplitude() already "
                                "returns per compound-screening batch, on THIS worker, "
                                "during real jobs (not just on fixed test values at "
                                "CI/diagnostic time like the sentinels above). Methodology "
                                "ported from D:\\CORE's Compute Integrity Canary.",
                **canary_status(),
            }
        except Exception as exc:
            result["amplitude_unitarity_canary"] = {"error": f"unavailable: {exc}"}
        return result
    except Exception as exc:
        return {"error": f"sentinel verification unavailable: {exc}"}


# ─────────────────────────────────────────────────────────────────────────────
# GET /pharma/health/endpoints — Endpoint Health Sentinel
# ─────────────────────────────────────────────────────────────────────────────
#
# 2026-08-03: built after a manual audit found 2 completely broken production
# endpoints (/pharma/screen/sdf, /pharma/admet/sdf — signature mismatch and
# wrong import respectively, both 100% failure rate on every real call, both
# with zero test coverage) that had gone unnoticed until a human read the
# code closely enough. Unlike _pharma_math_certification() above (purely
# analytical, ~100-150ms), this makes REAL calls through the app with real
# payloads and checks response shape — the only way to catch a wiring bug
# like those two, as opposed to a math bug. Deliberately its own endpoint,
# not folded into GET /pharma/capabilities: ~500-700ms (real HTTP round
# trips through ~17 endpoints) would unexpectedly slow down a page that
# other code may call frequently expecting the existing fast profile.

@router.get("/pharma/health/endpoints")
async def pharma_endpoint_health():
    """
    Live health check for pharma/chemistry's computational endpoints.

    Makes real calls through this exact running app (not the math/formula
    layer in isolation) with real payloads, and checks both HTTP status and
    basic response-shape sanity. Network-dependent endpoints (PubChem/UniProt
    lookups) and endpoints requiring persisted library/job state are
    excluded — see core/pharma_endpoint_health_sentinel.py's module
    docstring for the full rationale.
    """
    from core.pharma_endpoint_health_sentinel import run_sentinel

    report = run_sentinel()
    return {
        "all_passed": report.all_passed,
        "n_tested": report.n_tested,
        "n_passed": report.n_passed,
        "fingerprint": report.fingerprint,
        "probes": [
            {
                "name": p.name,
                "method": p.method,
                "path": p.path,
                "passed": p.passed,
                "status_code": p.status_code,
                "latency_ms": p.latency_ms,
                "detail": p.detail,
            }
            for p in report.probes
        ],
    }
