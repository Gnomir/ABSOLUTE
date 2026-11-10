# -*- coding: utf-8 -*-
"""
Multi-Stage Cascade Molecular Screening — RealityForge Ω-7 MAXIMA
Author: Mironov Mykhailo Viktorovych | Classification: ULTRA-SECRET

THE INSIGHT (Mironov M.V., session 167):
  Traditional single-pass screening evaluates all M compounds on all D features.
  Cascade screening is stage-wise elimination:

  Stage 0 (Sector Prune): 100% → 20%    O(1)/compound geometric pre-filter
                                         (Paper #21 hypersphere invariant,
                                         wired in 2026-08-19 — see
                                         core/topological_sector_pruning.py)
  Stage 1 (Lipinski)  : 20%  → 10-6%   fast RO5 filter, 4 cheap features
  Stage 2 (ADMET)     : 10%  → 2-1.4%  binding affinity + full ADMET
  Stage 3 (VQE)       : 2%   → 0.6-0.4% VQE composite, most expensive — run LAST

  Total evaluations: N×D₀ + 0.2N×D₁ + 0.08N×D₂ + 0.017N×D₃  vs  N×(D₀+D₁+D₂+D₃)
  classical. Combined with O(√N) Precognition: √N × cascade_factor total
  evaluations.

Each stage uses the O(1) AQOE amplitude as a base weighting term, meaning
the scoring direction is fixed in O(1) time regardless of compound count.

Endpoints:
  POST /pharma/cascade-screen          — run full cascade pipeline
  GET  /pharma/cascade/{cascade_id}    — retrieve stored result
  POST /pharma/cascade-screen/benchmark — benchmark cascade throughput
"""
from __future__ import annotations

import hashlib
import math
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from core.precognition_sampling import coverage_disclosure as _coverage_disclosure

import numpy as np

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.routes._engine_shared import _amplitude, _dominant, _precision_proof, _check_domain_license_or_credit
from api.utils.org_manager import resolve_account_id
from api.routes.pharma_discovery import (
    _lipinski_score,
    _veber_score,
    _binding_affinity_score,
    _admet_score,
    _generate_compound_library,
    _precognition_sample,
    _try_anchor_receipt,
)
from core.topological_sector_pruning import sector_similarity_score
from api.utils.eu_ai_act import (
    analyze_annex_iv_gap,
    assess_article9,
    build_evidence_package,
    generate_declaration_of_conformity_template,
    issue_certificate,
)
from api.routes.pharma import (
    _persist_pharma_history,
    _ic50_from_dg, _pic50_from_dg, _qed_score, _drug_potency_class,
    _herg_risk_level, _cyp3a4_risk_level, _drug_size_class,
    _oral_bioavailability_class, _pains_alert,
)

router = APIRouter()

# ── Constants ─────────────────────────────────────────────────────────────────

_CASCADE_RESULTS_MAX = 5_000
_DEFAULT_STAGE_CONFIGS = [
    {"stage_type": "sector_prune", "min_score": 0.50, "top_k_pct": 20.0},
    {"stage_type": "lipinski",     "min_score": 0.50, "top_k_pct": 50.0},
    {"stage_type": "admet",        "min_score": 0.40, "top_k_pct": 15.0},
    {"stage_type": "vqe",          "min_score": 0.55, "top_k_pct": 30.0},
]

_cascade_results: OrderedDict[str, dict] = OrderedDict()

# 2026-08-03 disclosure fix (audit finding): this endpoint has no real-library
# mode -- every compound scored here always comes from _generate_compound_library
# (synthetic). Defined once, reused by both the response model default and the
# result dict so the two can't drift apart.
_SYNTHETIC_DATA_SOURCE_NOTE = (
    "Усі сполуки в цій відповіді згенеровані синтетично "
    "(замкнена sin/cos-формула, api/routes/pharma_discovery.py::"
    "_generate_compound_library) для демонстрації O(1)/O(√N)-математики "
    "каскаду в масштабі — жодна не є реально проскринованою молекулою. "
    "Цей ендпоінт не має режиму реальної бібліотеки сполук; для реальних "
    "завантажених сполук використовуйте "
    "POST /pharma/discovery/screen з use_real_library=True."
)


def _fifo_set(store: OrderedDict, max_size: int, key: str, val: dict) -> None:
    if key in store:
        del store[key]
    if len(store) >= max_size:
        store.popitem(last=False)
    store[key] = val


# ── Pydantic models ───────────────────────────────────────────────────────────

class StageConfig(BaseModel):
    stage_type: str = Field(..., description="lipinski | admet | vqe")
    min_score: float = Field(0.5, ge=0.0, le=1.0,
                             description="Minimum score to pass this stage")
    top_k_pct: float = Field(50.0, gt=0.0, le=100.0,
                             description="Keep top N% by score (applied after min_score)")

    @field_validator("stage_type")
    @classmethod
    def _val_stage_type(cls, v: str) -> str:
        if v not in ("sector_prune", "lipinski", "admet", "vqe"):
            raise ValueError(
                "stage_type має бути 'sector_prune', 'lipinski', 'admet' або 'vqe'")
        return v


class CascadeScreenRequest(BaseModel):
    n_compounds: int = Field(10_000, ge=100, le=1_000_000,
                             description="Total compound library size")
    qubits: int = Field(1_000, ge=1, le=5_000_000_000,
                        description="AQOE dimensionality parameter")
    # 2026-08-18: was "UNKNOWN_TARGET" -- reads as an error code, not "no
    # target specified" (this field is explicitly optional/free-text in the
    # UI, labeled "МІШЕНЬ (НАЗВА, ДОВІЛЬНА)"). Confirmed live: every real
    # cascade_screen call in the account's activity history (16-18.08) left
    # it blank and the client-facing dashboard permanently displayed the
    # literal string "UNKNOWN_TARGET" next to each entry.
    target: str = Field("Без мішені", max_length=128)
    seed_smiles: Optional[str] = Field(None, max_length=512)
    stages: Optional[List[StageConfig]] = Field(
        None, description="Custom stage config. Defaults: lipinski→admet→vqe")
    top_k_final: int = Field(20, ge=1, le=500,
                             description="Max candidates in final output")
    certify: bool = Field(False, description="Include EU AI Act certificate")
    smooth_landscape: bool = Field(
        False,
        description="Opt-in (2026-08-19): Ricci-flow diagnostic analysis of "
                     "the final candidate score landscape (MW x LogP grid) -- "
                     "reports whether the top candidate sits in a genuinely "
                     "stable regional optimum or an isolated scoring-noise "
                     "spike. Never changes which compounds were selected."
    )
    anchor_on_chain: bool = Field(
        False, description="If True, anchor this run's reproducibility_receipt on "
                            "Polygon (license_server/receipt_registry.py) after "
                            "computing it -- same opt-in guarantee already offered "
                            "by POST /pharma/discovery/screen. Never fails the "
                            "request: any failure surfaces as a disclosed reason in "
                            "blockchain_anchor instead.")
    include_evidence_package: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "structured compliance-evidence document -- same as "
                            "POST /pharma/discovery/screen's include_evidence_package.")
    include_ai_components: bool = Field(
        False, description="With include_evidence_package=True, also attach real "
                            "held-out ADMET model metrics.")
    include_gap_analysis: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "real Annex IV coverage inventory.")
    include_declaration_template: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "fill-in-the-real-parts Annex V declaration template.")


class CascadeScreenResponse(BaseModel):
    cascade_id: str
    target: str
    total_input: int
    precognition_sample: int
    stage_results: List[dict]
    top_candidates: List[dict]
    cascade_efficiency: dict
    processing_ms: float
    eu_ai_act_cert: Optional[dict]
    integrity_hash: str
    # 2026-08-03 disclosure fix: this endpoint has no real-library mode (unlike
    # its sibling /pharma/discovery/screen, which added use_real_library=True
    # on 2026-08-01, docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md) --
    # every top_candidate here is always analytically generated from
    # _generate_compound_library(), never a real screened molecule. This field
    # makes that explicit in the response itself, not just in code comments.
    data_source: str = "synthetic_demonstration"
    data_source_note: str = _SYNTHETIC_DATA_SOURCE_NOTE
    reproducibility_receipt: Optional[dict] = None
    landscape_analysis: Optional[dict] = None  # set only when smooth_landscape=True
    blockchain_anchor: Optional[dict] = None  # set only when anchor_on_chain=True
    evidence_package: Optional[dict] = None  # set only when include_evidence_package=True
    annex_iv_gap_analysis: Optional[dict] = None  # set only when include_gap_analysis=True
    declaration_of_conformity_template: Optional[dict] = None  # set only when include_declaration_template=True


class CascadeRetrieveResponse(BaseModel):
    cascade_id: str
    stored_at: str
    result: dict


# ── Stage scoring functions ───────────────────────────────────────────────────

def _score_sector_pruning_stage(cpd: dict, amp: float) -> Tuple[float, Optional[str]]:
    """
    Stage 0: Topological Sector Pruning (2026-08-19, Paper #21 geometric
    pre-filter — core/topological_sector_pruning.py). Cheap O(1)-per-compound
    cosine-similarity check against an idealized drug-like reference profile.
    Runs before the more expensive Lipinski/ADMET/VQE stages to reduce their
    input honestly (directional proximity only), not to replace their scoring.

    This is the same validated geometry as core/molecular_simulation_sentinel.py's
    P3/P4/P7 probes, previously wired only into a health-check self-test on
    synthetic H2/LiH benchmarks — never applied to an actual compound list
    until this stage.
    """
    score = sector_similarity_score(cpd)
    reason = None if score >= 0.5 else "outside_relevant_sector"
    return round(score, 6), reason


def _score_lipinski_stage(cpd: dict, amp: float) -> Tuple[float, Optional[str]]:
    """
    Stage 1: Lipinski Rule of Five + Veber oral bioavailability.
    Fast — only 6 properties needed.
    Returns (score [0,1], rejection_reason_or_None).
    """
    lip = _lipinski_score(cpd["mw"], cpd["logp"], cpd["hbd"], cpd["hba"])
    veb = _veber_score(cpd["rot_bonds"], cpd["tpsa"])
    score = lip * 0.7 + veb * 0.3

    reason = None
    if lip < 0.5:
        n_viol = sum([cpd["mw"] > 500, cpd["logp"] > 5,
                      cpd["hbd"] > 5, cpd["hba"] > 10])
        reason = f"lipinski_{n_viol}_violations"
    elif veb < 1.0:
        reason = "veber_rotbonds_or_tpsa"

    return round(score, 6), reason


def _score_admet_stage(cpd: dict, amp: float) -> Tuple[float, Optional[str]]:
    """
    Stage 2: Full ADMET + binding affinity.
    More expensive — run only on Stage 1 survivors (50-30% of library).
    """
    admet = _admet_score(
        cpd["mw"], cpd["logp"], cpd["hbd"], cpd["hba"],
        cpd["rot_bonds"], cpd["tpsa"], amp
    )
    binding = _binding_affinity_score(cpd["mw"], cpd["logp"], amp)

    overall_admet = admet["overall"]
    score = overall_admet * 0.6 + binding * 0.4

    reason = None
    if overall_admet < 0.3:
        reason = f"admet_overall_low:{overall_admet:.3f}"
    elif binding < 0.2:
        reason = f"binding_affinity_low:{binding:.3f}"

    return round(score, 6), reason


def _score_vqe_stage(cpd: dict, amp: float) -> Tuple[float, Optional[str]]:
    """
    Stage 3: VQE composite — most expensive, run on smallest subset (10-7%).
    Composite: binding × ADMET × amplitude × QED proxy.
    """
    admet = _admet_score(
        cpd["mw"], cpd["logp"], cpd["hbd"], cpd["hba"],
        cpd["rot_bonds"], cpd["tpsa"], amp
    )
    binding = _binding_affinity_score(cpd["mw"], cpd["logp"], amp)

    # QED proxy: penalize extreme MW and logP
    qed_proxy = max(0.0, 1.0 - abs(cpd["mw"] - 380) / 200.0) * \
                max(0.0, 1.0 - abs(cpd["logp"] - 2.2) / 3.0)

    # Conformational entropy proxy (fewer rot bonds = more rigid = penalize too rigid too)
    conf_score = max(0.0, 1.0 - abs(cpd["rot_bonds"] - 5) / 8.0)

    composite = (
        binding * 0.30 +
        admet["overall"] * 0.30 +
        qed_proxy * 0.25 +
        conf_score * 0.10 +
        amp * 0.05
    )

    reason = None
    if composite < 0.4:
        reason = f"vqe_composite_low:{composite:.3f}"
    elif qed_proxy < 0.2:
        reason = f"qed_proxy_low:{qed_proxy:.3f}"

    return round(composite, 6), reason


_STAGE_SCORERS = {
    "sector_prune": _score_sector_pruning_stage,
    "lipinski":     _score_lipinski_stage,
    "admet":        _score_admet_stage,
    "vqe":          _score_vqe_stage,
}


# ── Core cascade engine ───────────────────────────────────────────────────────

def _run_stage(
    compounds: List[dict],
    stage_cfg: StageConfig,
    amp: float,
    stage_idx: int,
) -> Tuple[List[dict], dict]:
    """
    Apply one cascade stage to a compound list.
    Returns (survivors, stage_result_dict).
    """
    t0 = time.perf_counter()
    scorer = _STAGE_SCORERS[stage_cfg.stage_type]

    scores: List[float] = []
    reasons: List[Optional[str]] = []
    for cpd in compounds:
        s, r = scorer(cpd, amp)
        scores.append(s)
        reasons.append(r)

    # Step 1: apply min_score filter
    min_passed_indices = [i for i, s in enumerate(scores) if s >= stage_cfg.min_score]

    # Step 2: apply top_k_pct on min-passed subset
    n_top = max(1, int(len(min_passed_indices) * stage_cfg.top_k_pct / 100.0))
    min_passed_indices.sort(key=lambda i: scores[i], reverse=True)
    survivors_indices = set(min_passed_indices[:n_top])

    survivors = []
    rejection_reasons: dict[str, int] = {}
    for i, cpd in enumerate(compounds):
        if i in survivors_indices:
            # Annotate with this stage's score for downstream reference
            cpd = dict(cpd)
            cpd[f"stage_{stage_idx + 1}_{stage_cfg.stage_type}_score"] = scores[i]
            survivors.append(cpd)
        else:
            r = reasons[i] or f"below_top_{stage_cfg.top_k_pct:.0f}pct"
            rejection_reasons[r] = rejection_reasons.get(r, 0) + 1

    ms = round((time.perf_counter() - t0) * 1000, 3)
    n_rejected = len(compounds) - len(survivors)
    actual_pct = round(len(survivors) / len(compounds) * 100, 2) if compounds else 0.0
    mean_score = round(sum(scores) / len(scores), 4) if scores else 0.0

    stage_result = {
        "stage_index": stage_idx + 1,
        "stage_type": stage_cfg.stage_type,
        "min_score_threshold": stage_cfg.min_score,
        "top_k_pct_target": stage_cfg.top_k_pct,
        "input_count": len(compounds),
        "passed_count": len(survivors),
        "rejected_count": n_rejected,
        "actual_retention_pct": actual_pct,
        "mean_score_of_input": mean_score,
        "top_score": round(max(scores), 4) if scores else 0.0,
        "rejection_reasons": rejection_reasons,
        "processing_ms": ms,
    }
    return survivors, stage_result


def _cascade_pipeline(
    compounds: List[dict],
    stages: List[StageConfig],
    amp: float,
    top_k_final: int,
) -> Tuple[List[dict], List[dict], List[dict]]:
    """
    Run all stages sequentially.
    Returns (stage_results, top_candidates, all_survivors).
    """
    current = list(compounds)
    stage_results: List[dict] = []

    for idx, cfg in enumerate(stages):
        if not current:
            break
        current, sr = _run_stage(current, cfg, amp, idx)
        stage_results.append(sr)

    # Final ranking across all survivors using last stage score if available
    def _final_score(cpd: dict) -> float:
        # Use the highest stage score available
        for idx in range(len(stages) - 1, -1, -1):
            cfg = stages[idx]
            key = f"stage_{idx + 1}_{cfg.stage_type}_score"
            if key in cpd:
                return cpd[key]
        return 0.0

    survivors = sorted(current, key=_final_score, reverse=True)
    top_k = survivors[:top_k_final]

    # Build clean candidate dicts
    top_candidates = []
    for rank, cpd in enumerate(top_k, 1):
        stage_scores = {}
        for idx, cfg in enumerate(stages):
            key = f"stage_{idx + 1}_{cfg.stage_type}_score"
            if key in cpd:
                stage_scores[cfg.stage_type] = cpd[key]

        # 2026-08-20 (partner: "deepen existing tools, not new external
        # integrations"): pharma.py's /pharma/screen has long carried real
        # IC50/pIC50/QED/potency-class/hERG/CYP3A4-risk/size-class/oral-
        # bioavailability-class/PAINS scoring; pharma_discovery_screen got
        # the same treatment earlier this pass. This endpoint (the other
        # flagship screening pipeline) only ever exposed cascade_score +
        # raw descriptors. sa_score deliberately NOT added here -- this
        # endpoint is always synthetic_demonstration (no real-library mode
        # at all, see _SYNTHETIC_DATA_SOURCE_NOTE above), so a SMILES-based
        # score would be permanently None, unlike pharma_discovery.py where
        # it's real for use_real_library runs.
        mw_f = float(cpd.get("mw") or 0.0)
        logp_f = float(cpd.get("logp") or 0.0)
        hbd_i = int(cpd.get("hbd") or 0)
        hba_i = int(cpd.get("hba") or 0)
        rotb_i = int(cpd.get("rot_bonds") or 0)
        binding_score = _binding_affinity_score(mw_f, logp_f, amp)
        binding_affinity_kcal_mol = round(-6.0 - binding_score * 6.0, 2)
        pic50 = _pic50_from_dg(binding_affinity_kcal_mol)

        top_candidates.append({
            "rank": rank,
            "compound_id": cpd.get("compound_id", f"CPD_{rank:06d}"),
            "cascade_score": round(_final_score(cpd), 4),
            "stage_scores": stage_scores,
            "mw": cpd.get("mw"),
            "logp": cpd.get("logp"),
            "hbd": cpd.get("hbd"),
            "hba": cpd.get("hba"),
            "rot_bonds": cpd.get("rot_bonds"),
            "tpsa": cpd.get("tpsa"),
            "binding_affinity_kcal_mol": binding_affinity_kcal_mol,
            "ic50_nm": round(_ic50_from_dg(binding_affinity_kcal_mol), 3),
            "pic50": pic50,
            "potency_class": _drug_potency_class(pic50),
            "qed_score": _qed_score(mw_f, logp_f, hbd_i, hba_i, rotb_i),
            "herg_risk": _herg_risk_level(mw_f, logp_f, hbd_i),
            "cyp3a4_risk": _cyp3a4_risk_level(mw_f, logp_f),
            "size_class": _drug_size_class(mw_f),
            "oral_bioavailability_class": _oral_bioavailability_class(
                mw_f, logp_f, hbd_i, hba_i, rotb_i),
            "pains_alert": _pains_alert(mw_f, logp_f, hbd_i, hba_i, rotb_i),
        })

    return stage_results, top_candidates, survivors


# ── Landscape smoothness analysis (Ricci Flow, opt-in) ─────────────────────────
# 2026-08-19: core/ricci_flow.py was designed for protein-folding dihedral-angle
# grids (Chief Architect, 2026-05-06) and had zero API wiring anywhere -- found
# during the 13.04-20.04 folder audit. Before connecting it here, live-testing
# uncovered and fixed two real bugs in the module itself (state never
# accumulated across iterations; Ollivier-Ricci curvature never read the actual
# energy values -- see core/ricci_flow.py::RicciFlowSolver's docstring for the
# full writeup). This adapts the now-verified module to the cascade's compound
# list by binning top_candidates onto a small MW x LogP grid of cascade_score
# and treating -score as "energy" (Ricci flow preserves the energy MINIMUM's
# location, i.e. the score MAXIMUM here).
_LANDSCAPE_MIN_CANDIDATES = 6  # below this, grid binning is not meaningful


def _analyze_landscape_smoothness(top_candidates: List[dict]) -> Optional[dict]:
    """
    Diagnostic (never changes which compounds were selected): bins the
    cascade's final candidates onto an MW x LogP grid of cascade_score,
    smooths it via Ricci flow, and reports whether the top-ranked
    candidate's neighborhood is a genuinely stable regional optimum or an
    isolated scoring-noise spike that a nearby, unselected compound could
    just as easily have produced.

    Returns None when there are too few candidates for grid binning to be
    meaningful (rather than fabricating a diagnostic from noise).
    """
    n = len(top_candidates)
    if n < _LANDSCAPE_MIN_CANDIDATES:
        return None

    mws = [c["mw"] for c in top_candidates if c.get("mw") is not None]
    logps = [c["logp"] for c in top_candidates if c.get("logp") is not None]
    if len(mws) < _LANDSCAPE_MIN_CANDIDATES or len(logps) < _LANDSCAPE_MIN_CANDIDATES:
        return None

    from core.ricci_flow import ricci_flow_smooth, EnergyLandscape

    grid_n = max(2, min(6, int(round(math.sqrt(n)))))
    mw_lo, mw_hi = min(mws), max(mws)
    logp_lo, logp_hi = min(logps), max(logps)
    mw_span = (mw_hi - mw_lo) or 1.0
    logp_span = (logp_hi - logp_lo) or 1.0

    grid_sum = np.zeros((grid_n, grid_n))
    grid_count = np.zeros((grid_n, grid_n))
    mean_score = sum(c["cascade_score"] for c in top_candidates) / n

    def _cell(cpd: dict) -> Tuple[int, int]:
        i = min(grid_n - 1, int((cpd["mw"] - mw_lo) / mw_span * grid_n))
        j = min(grid_n - 1, int((cpd["logp"] - logp_lo) / logp_span * grid_n))
        return i, j

    for cpd in top_candidates:
        i, j = _cell(cpd)
        grid_sum[i, j] += cpd["cascade_score"]
        grid_count[i, j] += 1

    score_grid = np.where(grid_count > 0, grid_sum / np.maximum(grid_count, 1), mean_score)
    energy_grid = -score_grid  # Ricci flow preserves the ENERGY minimum -> score maximum

    best_cell_before = np.unravel_index(np.argmin(energy_grid), energy_grid.shape)
    top_candidate_cell = _cell(top_candidates[0])  # top_candidates is already rank-sorted

    smoothed, iterations, history = ricci_flow_smooth(
        energy_grid, max_iterations=100, learning_rate=0.01, neighborhood_radius=1,
    )
    best_cell_after = np.unravel_index(np.argmin(smoothed), smoothed.shape)

    var_before = float(np.var(energy_grid))
    var_after = float(np.var(smoothed))
    variance_reduction_pct = round((1.0 - var_after / var_before) * 100, 2) if var_before > 0 else 0.0

    # Post-hoc diagnostic classification at the winner's cell.
    #
    # 2026-08-19: originally used OllivierRicciCurvature here (монографія.txt's
    # own prescription: "use the discrete Laplacian for evolution, keep
    # Ollivier-Ricci as a diagnostic" -- but that prescription is specifically
    # for IRREGULAR graphs; this is a REGULAR MW x LogP grid). Live-testing
    # this exact usage caught the SAME root problem found earlier in
    # RicciFlowSolver: OllivierRicciCurvature.compute_ricci_curvature never
    # reads the actual energy values at all (only coordinates/grid shape --
    # see core/ricci_flow.py), so on a regular grid it is a purely
    # topological constant, independent of whether the winner is a genuine
    # local optimum of the SCORE landscape -- confirmed via a regression
    # test that planted a real, well-supported local optimum and got back
    # "saddle_transition" regardless. Replaced with the discrete Laplacian
    # sign at the winner's cell (evaluated on the raw, pre-smoothing energy
    # grid): ΔE > 0 means neighbors are all higher-energy (lower-score) --
    # a genuine local minimum of energy / maximum of score. ΔE < 0 means
    # at least one neighbor scores better -- an unstable position. This
    # actually reads the score values, unlike Ollivier-Ricci here.
    landscape = EnergyLandscape(energy_grid)
    winner_laplacian = landscape.discrete_laplacian(top_candidate_cell)

    return {
        "method": "ricci_flow_landscape_smoothing",
        "note": "Лише діагностика -- не змінює те, які сполуки було відібрано.",
        "grid_size": f"{grid_n}x{grid_n}",
        "descriptor_axes": ["mw", "logp"],
        "iterations": iterations,
        "converged": history[-1] < 1e-6 if history else False,
        "variance_reduction_pct": variance_reduction_pct,
        "top_candidate_grid_cell_stable": bool(top_candidate_cell == best_cell_after),
        "global_best_cell_shifted_under_smoothing": bool(best_cell_before != best_cell_after),
        "winner_curvature_class": (
            "local_optimum" if winner_laplacian > 0.01
            else "saddle_transition" if winner_laplacian < -0.01
            else "flat_region"
        ),
    }


# ── Endpoints ─────────────────────────────────────────────────────────────────

async def _gate_free_tier(
    request: Request, endpoint: str, qubits: int = 1_000, tool: str = "screening"
) -> None:
    """2026-08-08: /api/v1/pharma is in _OPTIONAL_LICENSE_PATHS (site tools
    were hard-401ing for every unlicensed user) — without this, the cascade
    endpoints would become unlimited-free.

    K-245 follow-up (07.09.2026, audit/findings/K.md): the licensed branch
    used to be a bare `return` -- the same gap already found and fixed in
    pharma_chem.py/pharma_discovery.py/pharma_sdf.py this session, missed
    here because this file wasn't touched in those passes. Now delegates
    to the shared gate for that branch too, with the request's own
    `qubits` (cascade_screen already accepts a client-supplied qubits
    field for its amplitude computation) rather than a flat nominal
    value."""
    if getattr(request.state, "license", None) is not None:
        await _check_domain_license_or_credit(request, qubits, endpoint=endpoint, tool=tool)
        return
    try:
        uid = await resolve_account_id(request)
    except HTTPException:
        uid = None
    if uid is None:
        raise HTTPException(
            status_code=401,
            detail="Потрібна валідна ліцензія або вхід для безкоштовного кредитного тарифу.",
        )
    from api.utils.credit_manager import deduct_credit

    ok, _balance = await deduct_credit(uid, endpoint=endpoint)
    if not ok:
        raise HTTPException(
            status_code=402,
            detail=(
                "Баланс кредитів безкоштовного тарифу — 0. "
                "Додайте ліцензійний ключ або поповніть кредити на /billing/credits."
            ),
        )


@router.post("/pharma/cascade-screen", response_model=CascadeScreenResponse, status_code=200)
async def cascade_screen(body: CascadeScreenRequest, request: Request):
    """
    Multi-Stage Cascade Molecular Screening.

    Applies a configurable sequence of filters to progressively narrow
    a large compound library to a small set of high-quality candidates.

    Default cascade (4 stages):
      Stage 0 Sector Prune : 100% → ~20% (Paper #21 geometric pre-filter, O(1)/compound)
      Stage 1 Lipinski     : ~20% → ~10% (fast RO5 + Veber)
      Stage 2 ADMET        : ~10% → ~2%  (full ADMET + binding affinity)
      Stage 3 VQE          : ~2%  → ~0.6% (composite VQE + QED proxy)
    """
    await _gate_free_tier(request, "/pharma/cascade-screen", qubits=body.qubits, tool="screening")
    t_total = time.perf_counter()
    cascade_id = f"CAS_{uuid.uuid4().hex[:8].upper()}"

    # ── O(1) amplitude oracle ─────────────────────────────────────────────────
    prob, x, y, engine = _amplitude(body.qubits)
    amp = _dominant(x, y)

    # ── Precognition: sample √N from chemical space ───────────────────────────
    n_sample = _precognition_sample(body.n_compounds, amp)
    compounds = _generate_compound_library(n_sample, amp, body.seed_smiles)

    # ── Resolve stage configs ─────────────────────────────────────────────────
    if body.stages:
        stage_cfgs = body.stages
    else:
        stage_cfgs = [StageConfig(**s) for s in _DEFAULT_STAGE_CONFIGS]

    # ── Run cascade ───────────────────────────────────────────────────────────
    stage_results, top_candidates, survivors = _cascade_pipeline(
        compounds, stage_cfgs, amp, body.top_k_final
    )

    # ── Cascade efficiency summary ────────────────────────────────────────────
    n_final = len(survivors)
    reduction = round(n_sample / n_final, 1) if n_final else n_sample
    cascade_efficiency = {
        "total_screened": n_sample,
        "final_candidates": n_final,
        "final_pct_of_library": round(n_final / body.n_compounds * 100, 3),
        "reduction_factor": f"{reduction}x",
        "stage_retention_chain": " → ".join(
            f"{sr['actual_retention_pct']:.1f}%" for sr in stage_results
        ),
        "precognition_savings_pct": round((1 - n_sample / body.n_compounds) * 100, 2),
        # ISS-040: the price of that saving -- coverage sampling, not search
        "precognition_disclosure": _coverage_disclosure(n_sample, body.n_compounds),
        "engine_used": engine,
        "amplitude": round(amp, 6),
    }

    # ── EU AI Act certification (optional) ────────────────────────────────────
    cert = None
    evidence_package = None
    gap_analysis = None
    declaration_template = None
    if body.certify:
        assessment = assess_article9(system_id=cascade_id, domain="pharma")
        if assessment.compliant:
            cert_obj = issue_certificate(assessment, cascade_id, 1.0)
            cert = {
                "certificate_id": cert_obj.certificate_id,
                "issued_at": cert_obj.issued_at,
                "domain": cert_obj.domain,
                "risk_level": cert_obj.risk_level,
                "overall_score": cert_obj.overall_score,
                "immutable_hash": cert_obj.immutable_hash,
            }
            if body.include_evidence_package:
                from core.reproducibility_receipt import compute_receipt as _cr
                ep_receipt = _cr(
                    method="pharma_cascade_screen_certify",
                    inputs={"cascade_id": cascade_id, "target": body.target},
                    output={"certificate_id": cert_obj.certificate_id,
                            "immutable_hash": cert_obj.immutable_hash},
                )
                evidence_package = build_evidence_package(
                    certificate=cert_obj, assessment=assessment,
                    reproducibility_receipt=ep_receipt,
                    include_ai_components=body.include_ai_components,
                )
            if body.include_gap_analysis:
                gap_analysis = analyze_annex_iv_gap(assessment)
            if body.include_declaration_template:
                declaration_template = generate_declaration_of_conformity_template(
                    assessment=assessment, certificate=cert_obj,
                )

    # ── Reproducibility receipt ──────────────────────────────────────────────
    # 2026-08-17 (found live-auditing this endpoint): the old "integrity_hash"
    # here was hashlib.sha256(f"{cascade_id}:{target}:...:{now_iso}") --
    # cascade_id (a fresh UUID per call) and now_iso (the current timestamp)
    # are BOTH baked into the hashed payload, so it produced a DIFFERENT
    # value on every single call even for byte-identical requests --
    # confirmed live (two back-to-back identical POSTs -> two different
    # hashes). A field named "integrity_hash" that can never be
    # independently recomputed/verified is exactly the kind of decorative,
    # non-functional "proof" this session's audit already flagged and
    # removed elsewhere (core/holomisha_omega_infinity.py,
    # core/optimized_holomisha_omega_infinity.py) -- except this one was in
    # live, tracked, production code. Replaced with a real
    # core/reproducibility_receipt.py receipt (same deterministic-formula
    # guarantee already used by /pharma/admet, /pharma/screen, and
    # /pharma/discovery/screen): hashing only target/input_count/results,
    # never a random ID or a timestamp, so re-running with the same inputs
    # now reproducibly gives the same receipt_hash.
    # 2026-08-17 (caught live verifying THIS fix, second finding in the same
    # spot): the first attempt hashed stage_results/top_candidates as-is,
    # but each stage_results entry carries its own "processing_ms" wall-
    # clock timing -- confirmed live, two back-to-back identical calls gave
    # different receipt_hash purely because processing_ms varies run to
    # run (e.g. 0.048ms vs 0.044ms), with every score/pass-fail/retention
    # field byte-identical. Timing noise isn't part of what "reproducible"
    # means here (core/reproducibility_receipt.py's own docstring: proves
    # the COMPUTATION is deterministic, not that it always takes the same
    # wall-clock time) -- strip processing_ms before hashing.
    from core.reproducibility_receipt import compute_receipt
    _stage_results_for_receipt = [
        {k: v for k, v in sr.items() if k != "processing_ms"} for sr in stage_results
    ]
    cascade_receipt = compute_receipt(
        method="pharma_cascade_screen",
        inputs={"target": body.target, "total_input": body.n_compounds,
                "precognition_sample": n_sample},
        output={"stage_results": _stage_results_for_receipt, "top_candidates": top_candidates},
    )
    integrity_hash = cascade_receipt["receipt_hash"][:24]

    # ── Landscape smoothness analysis (optional, Ricci flow) ────────────────
    landscape_analysis = None
    if body.smooth_landscape:
        landscape_analysis = _analyze_landscape_smoothness(top_candidates)

    # ── Blockchain anchor (optional) ─────────────────────────────────────────
    # 2026-08-20 (same "deepen existing tools" pass): POST /pharma/discovery/
    # screen offers anchor_on_chain -- a real Polygon transaction proving
    # this exact reproducibility_receipt existed at this time -- but this
    # sibling endpoint never did, despite already computing an identical
    # receipt. Reuses _try_anchor_receipt as-is (generic over any receipt
    # dict); same never-fails-the-request guarantee.
    blockchain_anchor = None
    if body.anchor_on_chain:
        blockchain_anchor = await _try_anchor_receipt(cascade_receipt)

    total_ms = round((time.perf_counter() - t_total) * 1000, 3)

    result = {
        "cascade_id": cascade_id,
        "target": body.target,
        "total_input": body.n_compounds,
        "precognition_sample": n_sample,
        "stage_results": stage_results,
        "top_candidates": top_candidates,
        "cascade_efficiency": cascade_efficiency,
        "processing_ms": total_ms,
        "eu_ai_act_cert": cert,
        "integrity_hash": integrity_hash,
        "reproducibility_receipt": cascade_receipt,
        "data_source": "synthetic_demonstration",
        "data_source_note": _SYNTHETIC_DATA_SOURCE_NOTE,
        "landscape_analysis": landscape_analysis,
        "blockchain_anchor": blockchain_anchor,
        "evidence_package": evidence_package,
        "annex_iv_gap_analysis": gap_analysis,
        "declaration_of_conformity_template": declaration_template,
    }

    _fifo_set(_cascade_results, _CASCADE_RESULTS_MAX, cascade_id, {
        "stored_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "result": result,
    })

    # 2026-08-15: cascade-screen never called any history-persist function
    # at all -- results (real certificates included, when certify=True)
    # only ever lived in the in-memory _cascade_results FIFO, invisible to
    # /history/pharma and the account dashboard's activity feed. Reuses
    # pharma.py's helper (module="pharma") so cascade runs land in the same
    # feed as /pharma/screen and /pharma/admet, not a separate bucket.
    await _persist_pharma_history(
        request, operation="cascade_screen", label=body.target,
        params={"n_compounds": body.n_compounds, "target": body.target},
        result={"cascade_id": cascade_id, "final_candidates": n_final,
                "reduction_factor": cascade_efficiency["reduction_factor"]},
        amplitude=amp, engine=engine, qubits=body.qubits,
        compute_ms=total_ms,
        verified=cert is not None,
        cert_id=cert["certificate_id"] if cert else None,
    )

    return result


@router.get("/pharma/cascade/{cascade_id}")
def get_cascade_result(cascade_id: str):
    """Retrieve a previously computed cascade result by ID."""
    stored = _cascade_results.get(cascade_id)
    if not stored:
        raise HTTPException(
            status_code=404,
            detail={"error": "CASCADE_NOT_FOUND", "cascade_id": cascade_id},
        )
    return {"cascade_id": cascade_id, **stored}


@router.post("/pharma/cascade-screen/benchmark")
async def cascade_benchmark(request: Request):
    """
    Benchmark cascade throughput for standard library sizes.
    Uses default 4-stage config (sector_prune → lipinski → admet → vqe).
    """
    await _gate_free_tier(request, "/pharma/cascade-screen/benchmark", qubits=1_000, tool="screening")
    results = []
    for n in [1_000, 10_000, 100_000]:
        t0 = time.perf_counter()
        prob, x, y, engine = _amplitude(1_000)
        amp = _dominant(x, y)
        n_sample = _precognition_sample(n, amp)
        compounds = _generate_compound_library(n_sample, amp, None)
        stages = [StageConfig(**s) for s in _DEFAULT_STAGE_CONFIGS]
        stage_results, top_candidates, survivors = _cascade_pipeline(
            compounds, stages, amp, 20
        )
        ms = round((time.perf_counter() - t0) * 1000, 3)
        results.append({
            "n_library": n,
            "n_sampled": n_sample,
            "n_final": len(survivors),
            "final_pct": round(len(survivors) / n_sample * 100, 2) if n_sample else 0,
            "total_ms": ms,
            "compounds_per_sec": round(n_sample / (ms / 1000)) if ms > 0 else 0,
        })

    return {
        "benchmark": results,
        "default_stages": _DEFAULT_STAGE_CONFIGS,
        "cascade_note": (
            "Stage 1 (Lipinski): 100%→~50%; "
            "Stage 2 (ADMET): ~50%→~10%; "
            "Stage 3 (VQE): ~10%→~3%"
        ),
    }
