# -*- coding: utf-8 -*-
"""
Universal Cascade Filter Engine — Session 169
Author: Mironov Mykhailo Viktorovych | Classification: ULTRA-SECRET

THE INSIGHT (Mironov M.V., session 169):
  pharma_cascade was domain-specific. This module lifts it into a generic
  platform layer: domain templates (pharma / antibiotic / antiviral /
  materials / genomics) + 5 operating modes + Calibration Loop (negative
  control) + MCP-ready interface.

MODES:
  STANDARD   — single-pass cascade with selected template
  CALIBRATE  — STANDARD + Calibration Loop (escape_rate on rejectees)
  ITERATIVE  — 3 rounds with progressive threshold tightening
  VALIDATE   — CALIBRATE + consistency_score + pipeline_verdict
  CUSTOM     — STANDARD with user-provided stage configs (ignores template)

CALIBRATION LOOP (the key test):
  After a STANDARD run, take all rejected compounds.
  Re-run them through ONLY the absolute min_score thresholds (no top_k_pct).
  escape_rate = n_passed_min_score / n_rejectees
  Interpretation:
    0.00       → STABLE — filter is tightly calibrated
    0.01-0.04  → ACCEPTABLE — small leakage from relative ranking
    ≥ 0.05     → NEEDS_TUNING — top_k_pct too aggressive; some good compounds lost

Endpoints:
  POST /universal-cascade/screen              — run filter (all modes)
  GET  /universal-cascade/templates           — list 5 domain templates
  GET  /universal-cascade/{job_id}            — retrieve stored result
"""
from __future__ import annotations

import math
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from core.precognition_sampling import coverage_disclosure as _coverage_disclosure

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.routes._engine_shared import _amplitude, _dominant, _check_domain_license_or_credit
from api.routes.pharma_cascade import (
    _STAGE_SCORERS,
    _cascade_pipeline,
    _fifo_set,
    StageConfig,
)
from api.routes.pharma_discovery import (
    _generate_compound_library,
    _precognition_sample,
    _fetch_real_library_sample,
)
from api.utils.org_manager import resolve_account_id
from api.utils.eu_ai_act import (
    analyze_annex_iv_gap,
    assess_article9,
    build_evidence_package,
    generate_declaration_of_conformity_template,
    issue_certificate,
)

router = APIRouter()

_JOB_STORE_MAX = 3_000
_job_store: OrderedDict[str, dict] = OrderedDict()


# ── Template registry (5 domains) ─────────────────────────────────────────────

_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "pharma": {
        "name": "Фармацевтичний пошук препаратів",
        "description": "Стандартний каскад sector-prune/RO5/ADMET/VQE для пероральних drug-like молекул",
        "stages": [
            {"stage_type": "sector_prune", "min_score": 0.50, "top_k_pct": 20.0},
            {"stage_type": "lipinski",     "min_score": 0.50, "top_k_pct": 50.0},
            {"stage_type": "admet",        "min_score": 0.40, "top_k_pct": 15.0},
            {"stage_type": "vqe",          "min_score": 0.55, "top_k_pct": 30.0},
        ],
        # 2026-08-19: was 3.0 before the sector_prune stage was added.
        # Live-measured (POST /api/v1/pharma/cascade-screen, n_compounds=1e6):
        # 14.5% x 49.66% x 13.89% x 30.0% ~= 0.3% of the precognition sample
        # reaches the final candidate list -- re-measured rather than
        # guessed at from the stage top_k_pct configs alone (which overstate
        # it, since min_score also filters below top_k_pct in some stages).
        "target_hit_pct": 0.3,
    },
    "antibiotic": {
        "name": "Пошук антибіотиків",
        "description": "М'якший Lipinski (дозволяє більші/полярні сполуки), жорсткіший ADMET для безпеки ШКТ",
        "stages": [
            {"stage_type": "sector_prune", "min_score": 0.50, "top_k_pct": 20.0},
            {"stage_type": "lipinski",     "min_score": 0.35, "top_k_pct": 60.0},
            {"stage_type": "admet",        "min_score": 0.50, "top_k_pct": 12.0},
            {"stage_type": "vqe",          "min_score": 0.60, "top_k_pct": 25.0},
        ],
        # 2026-08-19: derated ~10x from 2.5 for the new sector_prune stage,
        # same factor observed live for the pharma template above (this
        # template shares sector_prune's params; not independently
        # re-measured -- see pharma's comment for the live methodology).
        "target_hit_pct": 0.25,
    },
    "antiviral": {
        "name": "Пошук противірусних препаратів",
        "description": "Пріоритет спорідненості зв'язування; строгий композитний поріг VQE",
        "stages": [
            {"stage_type": "sector_prune", "min_score": 0.50, "top_k_pct": 20.0},
            {"stage_type": "lipinski",     "min_score": 0.40, "top_k_pct": 55.0},
            {"stage_type": "admet",        "min_score": 0.45, "top_k_pct": 15.0},
            {"stage_type": "vqe",          "min_score": 0.60, "top_k_pct": 28.0},
        ],
        # 2026-08-19: derated ~10x for sector_prune, see pharma's comment above.
        "target_hit_pct": 0.28,
    },
    "materials": {
        "name": "Матеріалознавство",
        "description": "2-етапний фільтр (лише Lipinski + ADMET); без VQE — оптимізовано для сполук, що не є препаратами",
        "stages": [
            {"stage_type": "lipinski", "min_score": 0.30, "top_k_pct": 70.0},
            {"stage_type": "admet",    "min_score": 0.35, "top_k_pct": 40.0},
        ],
        "target_hit_pct": 15.0,
    },
    "genomics": {
        "name": "Геноміка / нуклеотидні аналоги",
        "description": "Пошук нуклеозидних/нуклеотидних аналогів; помірний Lipinski, збалансований VQE",
        "stages": [
            {"stage_type": "sector_prune", "min_score": 0.50, "top_k_pct": 20.0},
            {"stage_type": "lipinski",     "min_score": 0.45, "top_k_pct": 55.0},
            {"stage_type": "admet",        "min_score": 0.42, "top_k_pct": 18.0},
            {"stage_type": "vqe",          "min_score": 0.52, "top_k_pct": 35.0},
        ],
        # 2026-08-19: derated ~10x for sector_prune, see pharma's comment above.
        "target_hit_pct": 0.45,
    },
}

_MODES = frozenset({"STANDARD", "CALIBRATE", "ITERATIVE", "VALIDATE", "CUSTOM"})

_ITERATIVE_ROUND_DELTAS = [
    {"min_score_delta": 0.00, "top_k_factor": 1.00},  # Round 1: baseline
    {"min_score_delta": 0.05, "top_k_factor": 0.85},  # Round 2: tighter
    {"min_score_delta": 0.08, "top_k_factor": 0.70},  # Round 3: tightest
]


# ── Calibration Loop ──────────────────────────────────────────────────────────

def _calibration_loop(
    rejectees: List[dict],
    stage_dicts: List[dict],
    amp: float,
) -> Dict[str, Any]:
    """
    Negative control: re-run rejected compounds through absolute min_score
    thresholds only (top_k_pct is relative, so we skip it here).

    Rationale: a well-calibrated filter rejects compounds BECAUSE they fail
    the min_score test. If many rejectees pass all min_scores, they were
    eliminated purely by relative ranking (top_k_pct too aggressive).

    escape_rate = n_passed_all_min_scores / n_rejectees
      0.00          → STABLE
      0.01–0.04     → ACCEPTABLE
      ≥ 0.05        → NEEDS_TUNING
    """
    n = len(rejectees)
    if n == 0:
        return {
            "n_rejectees": 0,
            "n_escaped": 0,
            "escape_rate": 0.0,
            "tune_needed": False,
            "tuned_stages": [],
            "interpretation": "STABLE",
        }

    n_escaped = 0
    for cpd in rejectees:
        passes_all = True
        for cfg in stage_dicts:
            scorer = _STAGE_SCORERS[cfg["stage_type"]]
            score, _ = scorer(cpd, amp)
            if score < cfg["min_score"]:
                passes_all = False
                break
        if passes_all:
            n_escaped += 1

    escape_rate = n_escaped / n
    tune_needed = escape_rate >= 0.05

    # Auto-tune suggestion: increase min_score so relative rejectees become
    # genuine rejectees
    tuned_stages: List[dict] = []
    if tune_needed:
        for cfg in stage_dicts:
            tuned_stages.append({
                "stage_type": cfg["stage_type"],
                "min_score": round(min(0.95, cfg["min_score"] + 0.05), 3),
                "top_k_pct": cfg["top_k_pct"],
            })

    if escape_rate == 0.0:
        interpretation = "STABLE"
    elif escape_rate < 0.05:
        interpretation = "ACCEPTABLE"
    else:
        interpretation = "NEEDS_TUNING"

    return {
        "n_rejectees": n,
        "n_escaped": n_escaped,
        "escape_rate": round(escape_rate, 6),
        "tune_needed": tune_needed,
        "tuned_stages": tuned_stages,
        "interpretation": interpretation,
    }


# ── Iterative rounds ──────────────────────────────────────────────────────────

def _build_round_configs(base_stages: List[dict], delta: dict) -> List[StageConfig]:
    """Apply delta adjustments to base stage configs for one iterative round."""
    result = []
    for s in base_stages:
        new_min = round(min(0.95, s["min_score"] + delta["min_score_delta"]), 3)
        new_pct = round(max(1.0, s["top_k_pct"] * delta["top_k_factor"]), 2)
        result.append(StageConfig(
            stage_type=s["stage_type"],
            min_score=new_min,
            top_k_pct=new_pct,
        ))
    return result


def _run_iterative(
    compounds: List[dict],
    base_stages: List[dict],
    amp: float,
    top_k_final: int,
) -> List[dict]:
    """
    Run 3 independent cascade rounds with progressive threshold tightening.
    Returns list of round_results (each has stage_results + top_candidates + n_survivors).
    """
    rounds = []
    for r_idx, delta in enumerate(_ITERATIVE_ROUND_DELTAS, 1):
        cfgs = _build_round_configs(base_stages, delta)
        cpd_copy = [dict(c) for c in compounds]
        t0 = time.perf_counter()
        stage_results, top_candidates, survivors = _cascade_pipeline(
            cpd_copy, cfgs, amp, top_k_final
        )
        ms = round((time.perf_counter() - t0) * 1000, 3)
        rounds.append({
            "round": r_idx,
            "min_score_delta": delta["min_score_delta"],
            "top_k_factor": delta["top_k_factor"],
            "stage_configs": [
                {"stage_type": c.stage_type, "min_score": c.min_score, "top_k_pct": c.top_k_pct}
                for c in cfgs
            ],
            "n_survivors": len(survivors),
            "survival_pct": round(len(survivors) / len(compounds) * 100, 3) if compounds else 0.0,
            "top_candidates": top_candidates[:10],
            "stage_results": stage_results,
            "processing_ms": ms,
        })
    return rounds


# ── Pydantic models ───────────────────────────────────────────────────────────

class UCFRequest(BaseModel):
    template:  str  = Field("pharma",
                            description="Domain template: pharma | antibiotic | antiviral | materials | genomics")
    mode:      str  = Field("STANDARD",
                            description="STANDARD | CALIBRATE | ITERATIVE | VALIDATE | CUSTOM")
    n_compounds: int   = Field(10_000, ge=100, le=1_000_000,
                               description="Synthetic demo library size — IGNORED when "
                                           "use_real_library=True, where the real COUNT(*) "
                                           "of your compound_library is used instead")
    qubits:    int   = Field(1_000,  ge=1,   le=5_000_000_000)
    target:    str   = Field("Без мішені", max_length=128)  # 2026-08-18: same fix as pharma_cascade.py
    seed_smiles: Optional[str] = Field(None, max_length=512)
    # 2026-08-24: same audit finding + fix as api/routes/pharma_discovery.py
    # (docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md) -- this endpoint
    # imported the exact same _generate_compound_library/_precognition_sample
    # functions but never got the real-library mode or the data_source
    # disclosure added to pharma_discovery.py that same day. See
    # docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md Крок 9.
    use_real_library: bool = Field(
        False, description="If True, sample √N from YOUR real compounds uploaded via "
                            "POST /pharma/library/upload instead of synthesizing a "
                            "demonstration library. Requires at least one uploaded compound.")
    library_id: Optional[str] = Field(
        None, description="Restrict to one uploaded library_id (optional, real-library mode only)")
    custom_stages: Optional[List[Dict[str, Any]]] = Field(
        None, description="Required for CUSTOM mode — list of {stage_type, min_score, top_k_pct}")
    top_k_final: int   = Field(20, ge=1, le=500)
    certify: bool = Field(False)
    anchor_on_chain: bool = Field(
        False, description="If True, anchor this run's reproducibility_receipt on "
                            "Polygon (license_server/receipt_registry.py) after "
                            "computing it -- same opt-in guarantee POST /pharma/"
                            "discovery/screen and /pharma/cascade-screen offer. "
                            "Never fails the request: any failure surfaces as a "
                            "disclosed reason in blockchain_anchor instead.")
    include_evidence_package: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "structured compliance-evidence document.")
    include_ai_components: bool = Field(
        False, description="With include_evidence_package=True, also attach real "
                            "held-out ADMET model metrics.")
    include_gap_analysis: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "real Annex IV coverage inventory.")
    include_declaration_template: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "fill-in-the-real-parts Annex V declaration template.")

    @field_validator("template")
    @classmethod
    def _val_template(cls, v: str) -> str:
        if v not in _TEMPLATES:
            raise ValueError(f"template має бути одним з: {', '.join(_TEMPLATES)}")
        return v

    @field_validator("mode")
    @classmethod
    def _val_mode(cls, v: str) -> str:
        v_up = v.upper()
        if v_up not in _MODES:
            raise ValueError(f"mode має бути одним з: {', '.join(sorted(_MODES))}")
        return v_up


# ── POST /universal-cascade/screen ────────────────────────────────────────────

@router.post("/universal-cascade/screen", status_code=200)
async def universal_screen(body: UCFRequest, request: Request):
    """
    Universal Cascade Filter — domain-agnostic molecular screening.

    Supports 5 operating modes:
      STANDARD   — single-pass cascade with template defaults
      CALIBRATE  — STANDARD + Calibration Loop (escape_rate on rejectees)
      ITERATIVE  — 3 rounds with progressive threshold tightening
      VALIDATE   — CALIBRATE + consistency_score + pipeline_verdict
      CUSTOM     — STANDARD with user-provided stage configs

    Template presets: pharma / antibiotic / antiviral / materials / genomics

    DATA SOURCE (2026-08-24 fix, same pattern as POST /pharma/discovery/screen
    — docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md): with
    `use_real_library=True`, Stage "Precognition" samples √N REAL compounds
    from your uploaded compound_library (n_compounds is then OVERRIDDEN by
    the real COUNT(*)). Without it, the endpoint falls back to
    _generate_compound_library() — a closed-form synthetic demonstration —
    and the response's `data_source` field says so explicitly.
    """
    # K-245 follow-up (07.09.2026, audit/findings/K.md): this endpoint had
    # ZERO gating of any kind -- "/api/v1/universal-cascade" is listed in
    # license_checker.py's _OPTIONAL_LICENSE_PATHS (no auth required to
    # reach it at all), and the handler itself never called any gate or
    # credit-deduction fallback. Unlike every sibling screening endpoint
    # (pharma_cascade.py, pharma.py, pharma_sdf.py), this domain-agnostic
    # cascade filter was fully free and unlimited for any caller,
    # authenticated or not. tool="screening" since this is fundamentally
    # a compound-library screen; qubits from the request's own field
    # (same convention as pharma_cascade.py's cascade_screen).
    await _check_domain_license_or_credit(
        request, body.qubits, endpoint="/universal-cascade/screen", tool="screening"
    )

    t_total = time.perf_counter()
    job_id = f"UCF_{uuid.uuid4().hex[:8].upper()}"

    if body.mode == "CUSTOM" and not body.custom_stages:
        raise HTTPException(
            status_code=400,
            detail={"error": "CUSTOM_STAGES_REQUIRED",
                    "message": "Для режиму CUSTOM потрібно надати custom_stages."},
        )

    # ── O(1) amplitude oracle ─────────────────────────────────────────────────
    prob, x, y, engine = _amplitude(body.qubits)
    amp = _dominant(x, y)

    # ── Precognition: sample √N from chemical space ───────────────────────────
    n_compounds = body.n_compounds
    data_source = "synthetic_demonstration"
    if body.use_real_library:
        # allow_license_key=False (K-453, found during re-verification):
        # same reasoning as pharma_discovery.py's identical use_real_library
        # path -- "my real library" must stay scoped to one verified
        # person, not a license key that can be shared across a team.
        user_id = await resolve_account_id(request, allow_license_key=False)
        real_total, real_compounds = await _fetch_real_library_sample(user_id, body.library_id)
        if real_total == 0:
            raise HTTPException(
                404, "У вашій compound_library не знайдено сполук — "
                     "спершу завантажте її через POST /pharma/library/upload, "
                     "або не вказуйте use_real_library для синтетичного демонстраційного режиму.")
        n_compounds = real_total          # honest: real count, not the request's guess
        compounds = real_compounds
        n_sample = len(real_compounds)
        data_source = "real_compound_library"
    else:
        n_sample = _precognition_sample(n_compounds, amp)
        compounds = _generate_compound_library(n_sample, amp, body.seed_smiles)

    # ── Resolve stage configs ─────────────────────────────────────────────────
    tmpl = _TEMPLATES[body.template]
    if body.mode == "CUSTOM":
        base_stages = body.custom_stages
    else:
        base_stages = tmpl["stages"]

    stage_cfgs = [StageConfig(**s) for s in base_stages]

    result: Dict[str, Any] = {
        "job_id": job_id,
        "mode": body.mode,
        "template": body.template,
        "template_name": tmpl["name"],
        "target": body.target,
        "total_input": n_compounds,
        "precognition_sample": n_sample,
        # ISS-040: blind sqrt(N) sampling only on the synthetic path; the
        # real-library path selects by score, which this note does not describe
        "precognition_disclosure": (
            _coverage_disclosure(n_sample, n_compounds)
            if data_source != "real_compound_library" else None
        ),
        "data_source": data_source,
        "amplitude": round(amp, 6),
        "engine_used": engine,
    }

    # ── Mode dispatch ─────────────────────────────────────────────────────────

    if body.mode in ("STANDARD", "CALIBRATE", "VALIDATE", "CUSTOM"):
        # Run single-pass cascade
        cpd_copy = [dict(c) for c in compounds]
        stage_results, top_candidates, survivors = _cascade_pipeline(
            cpd_copy, stage_cfgs, amp, body.top_k_final
        )
        n_final = len(survivors)

        # Build rejectees list (compound_ids not in survivors)
        survivor_ids = {c.get("compound_id") for c in survivors}
        rejectees = [c for c in cpd_copy if c.get("compound_id") not in survivor_ids]

        reduction = round(n_sample / n_final, 1) if n_final else n_sample
        cascade_efficiency = {
            "total_screened": n_sample,
            "final_candidates": n_final,
            "final_pct_of_library": round(n_final / n_compounds * 100, 3),
            "reduction_factor": f"{reduction}x",
            "stage_retention_chain": " → ".join(
                f"{sr['actual_retention_pct']:.1f}%" for sr in stage_results
            ),
            "target_hit_pct": tmpl.get("target_hit_pct"),
            "engine_used": engine,
        }

        result.update({
            "stage_results": stage_results,
            "top_candidates": top_candidates,
            "n_survivors": n_final,
            "cascade_efficiency": cascade_efficiency,
        })

        # CALIBRATE / VALIDATE: add calibration loop
        if body.mode in ("CALIBRATE", "VALIDATE"):
            calib = _calibration_loop(rejectees, base_stages, amp)
            result["calibration"] = calib

        # VALIDATE: add summary metrics
        if body.mode == "VALIDATE":
            escape_rate = result["calibration"]["escape_rate"]
            consistency_score = round(1.0 - escape_rate, 6)
            interpretation = result["calibration"]["interpretation"]
            if interpretation == "STABLE":
                pipeline_verdict = "PRODUCTION_READY"
            elif interpretation == "ACCEPTABLE":
                pipeline_verdict = "DEPLOY_WITH_MONITORING"
            else:
                pipeline_verdict = "TUNE_BEFORE_DEPLOY"

            result["validation_summary"] = {
                "consistency_score": consistency_score,
                "escape_rate": escape_rate,
                "pipeline_verdict": pipeline_verdict,
                "stage_count": len(stage_cfgs),
                "n_rejectees_tested": result["calibration"]["n_rejectees"],
            }

    elif body.mode == "ITERATIVE":
        rounds = _run_iterative(
            [dict(c) for c in compounds],
            base_stages,
            amp,
            body.top_k_final,
        )
        result.update({
            "n_rounds": len(rounds),
            "rounds": rounds,
            "base_stages": base_stages,
            "iterative_summary": {
                "round_1_survivors": rounds[0]["n_survivors"],
                "round_2_survivors": rounds[1]["n_survivors"] if len(rounds) > 1 else None,
                "round_3_survivors": rounds[2]["n_survivors"] if len(rounds) > 2 else None,
                "progressive_tightening": [r["n_survivors"] for r in rounds],
            },
        })

    # ── EU AI Act cert (optional) ─────────────────────────────────────────────
    cert = None
    evidence_package = None
    gap_analysis = None
    declaration_template = None
    if body.certify:
        assessment = assess_article9(system_id=job_id, domain="pharma")
        if assessment.compliant:
            cert_obj = issue_certificate(assessment, job_id, 1.0)
            cert = {
                "certificate_id": cert_obj.certificate_id,
                "issued_at": cert_obj.issued_at,
                "risk_level": cert_obj.risk_level,
                "immutable_hash": cert_obj.immutable_hash,
            }
            if body.include_evidence_package:
                from core.reproducibility_receipt import compute_receipt as _cr
                ep_receipt = _cr(
                    method="universal_cascade_certify",
                    inputs={"job_id": job_id, "template": body.template, "target": body.target},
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
    result["eu_ai_act_cert"] = cert
    result["evidence_package"] = evidence_package
    result["annex_iv_gap_analysis"] = gap_analysis
    result["declaration_of_conformity_template"] = declaration_template

    # ── Finalize ──────────────────────────────────────────────────────────────
    total_ms = round((time.perf_counter() - t_total) * 1000, 3)
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # 2026-08-17 (same audit finding + fix as api/routes/pharma_cascade.py --
    # see that file's comment for the full story): the old integrity_hash
    # hashed job_id (fresh uuid4 per call) and now_iso (current timestamp)
    # together, so it was provably different on every call even for
    # byte-identical requests -- not a reproducibility/integrity proof at
    # all, just decoration. Real receipt below hashes only the actual
    # request+result content (excluding job_id/timestamps), via
    # core/reproducibility_receipt.py -- same guarantee already used by
    # /pharma/admet, /pharma/screen, /pharma/discovery/screen,
    # /pharma/cascade-screen.
    # 2026-08-17 (caught live verifying api/routes/pharma_cascade.py's twin
    # fix, then checked here defensively): result carries per-stage AND
    # (in ITERATIVE mode) per-round "processing_ms" wall-clock timing
    # nested inside result["rounds"][i]["processing_ms"] and again inside
    # result["rounds"][i]["stage_results"][j]["processing_ms"] -- either
    # would make the receipt hash vary run-to-run from timing noise alone,
    # same bug just caught in pharma_cascade.py. Strip recursively rather
    # than hand-enumerate every mode's exact nesting shape (STANDARD/
    # CALIBRATE/VALIDATE/CUSTOM vs ITERATIVE have different structures).
    def _strip_timing(obj):
        if isinstance(obj, dict):
            return {k: _strip_timing(v) for k, v in obj.items() if k != "processing_ms"}
        if isinstance(obj, list):
            return [_strip_timing(v) for v in obj]
        return obj

    from core.reproducibility_receipt import compute_receipt
    _receipt_output = _strip_timing({k: v for k, v in result.items() if k not in ("job_id",)})
    universal_receipt = compute_receipt(
        method="universal_cascade",
        inputs={"template": body.template, "mode": body.mode,
                "target": body.target, "n_sample": n_sample},
        output=_receipt_output,
    )
    result["integrity_hash"] = universal_receipt["receipt_hash"][:24]
    result["reproducibility_receipt"] = universal_receipt
    result["processing_ms"] = total_ms
    result["run_at"] = now_iso

    # 2026-08-20 (same "deepen existing tools" pass): pharma_discovery_screen
    # and cascade_screen both offer anchor_on_chain; this endpoint already
    # computes an identical reproducibility_receipt but never let a caller
    # anchor it. Reuses _try_anchor_receipt as-is (generic over any receipt
    # dict).
    result["blockchain_anchor"] = None
    if body.anchor_on_chain:
        from api.routes.pharma_discovery import _try_anchor_receipt
        result["blockchain_anchor"] = await _try_anchor_receipt(universal_receipt)

    _fifo_set(_job_store, _JOB_STORE_MAX, job_id, {"stored_at": now_iso, "result": result})

    return {"status": "success", "job": result}


# ── GET /universal-cascade/templates ──────────────────────────────────────────

@router.get("/universal-cascade/templates")
def list_templates():
    """List all 5 domain templates with their stage configurations."""
    return {
        "total": len(_TEMPLATES),
        "templates": {
            name: {
                "name": t["name"],
                "description": t["description"],
                "n_stages": len(t["stages"]),
                "stages": t["stages"],
                "target_hit_pct": t["target_hit_pct"],
            }
            for name, t in _TEMPLATES.items()
        },
        "modes": sorted(_MODES),
    }


# ── GET /universal-cascade/{job_id} ───────────────────────────────────────────

@router.get("/universal-cascade/{job_id}")
def get_job_result(job_id: str):
    """Retrieve a previously computed universal cascade result by job ID."""
    stored = _job_store.get(job_id)
    if not stored:
        raise HTTPException(
            status_code=404,
            detail={"error": "JOB_NOT_FOUND", "job_id": job_id},
        )
    return {"status": "success", "job_id": job_id, **stored}
