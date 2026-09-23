"""
Unified Discovery + Batch Grover Pre-Filter pipeline — A.B.S.O.L.U.T.E.
Medicine Platform.

K-294 (15.09.2026, audit/findings/K.md): partner: "Потрібно об'єднати
діскавері з пре-фільтром." Clarified same turn: "це один інструмент з
єтапами" -- see api/utils/unified_pipeline_jobs.py's module docstring for
the full architectural rationale (what real gap each existing system had
that the other one fills, and why K-290/K-291's measured findings this
session motivated combining them).

ONE 9-stage job, CSV in (same ingestion as /pharma/prefilter/upload,
scales to arbitrary input via chunking), rich Discovery-grade output
(ADMET/IC50/pIC50/QED/potency-class/holomisha proof/EU AI Act cert) on
the narrowed survivor set:

  Stage 0  Zero-IO gate
  Stage 1  Hilbert-Tree pruning
  Stage 2  Entropic Tensor 3D refinement
  Stage 3  O(1) oracle amplitude
  Stage 4  Target-aware Tanimoto (curated target only)
  Stage 5  Composite scoring
  Stage 6  holomisha Ψ proof
  Stage 7  ADMET (rich)
  Stage 8  EU AI Act certification (optional)

Endpoints:
  POST /pharma/discovery/unified/upload        — submit a CSV/CSV.gz batch (async job)
  GET  /pharma/discovery/unified/jobs           — job history for the caller
  GET  /pharma/discovery/unified/jobs/{job_id}  — status + merged results

Neither /pharma/prefilter/* nor /pharma/discovery/* (the existing,
independent endpoints) is changed in behavior — this is a new, additive
entry point, not a replacement.
"""
from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from api.routes._engine_shared import _check_domain_license_or_credit
from api.routes.pharma_prefilter import _parse_prefilter_csv, _MAX_UPLOAD_BYTES
from api.utils.cheminformatics import FILTER_CATALOGS
from api.utils.org_manager import resolve_account_id
from api.utils.unified_pipeline_jobs import (
    create_job,
    get_job,
    list_jobs,
    run_unified_pipeline_job,
)
from core.target_reference_screening import known_targets

router = APIRouter()


class UnifiedPipelineUploadResponse(BaseModel):
    status: str
    job_id: str
    job_status: str
    total_input: int


@router.post("/pharma/discovery/unified/upload", status_code=202, response_model=UnifiedPipelineUploadResponse)
async def upload_unified_pipeline_batch(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="CSV or CSV.gz with 'smiles' column (optional 'id')"),
    target: Optional[str] = Form(
        None,
        description="OPTIONAL curated target (see GET /pharma/prefilter/curated-targets) "
                     "for Stage 4's Target-Aware Tanimoto ranking. Omit to skip target-aware "
                     "ranking entirely — Stage 5 then falls back to generic Lipinski/Veber/"
                     "binding-affinity scoring only, same as Discovery Pipeline's own "
                     "untargeted mode.",
    ),
    min_score: float = Form(0.85, ge=0.0, le=1.0, description="Minimum P score to survive Stage 0-2"),
    top_k: Optional[int] = Form(
        100, ge=1, le=10_000,
        description="Max Stage-2 survivors to carry into Discovery's Stage 3-8 (bounds "
                     "ADMET/holomisha/certification cost); null = unlimited (capped internally)",
    ),
    pharmacophore_dim_n: float = Form(
        78.0, ge=1.0, le=1023.0,
        description="Default search-space dimensionality n for Stage 1 (Hilbert-Tree) — "
                     "same semantics as /pharma/prefilter/upload's own parameter.",
    ),
    target_pocket_volume_angstrom3: float = Form(
        250.0, ge=1.0,
        description="Target binding-pocket volume for Stage 2's steric clash penalty (Å³)",
    ),
    qubits: int = Form(1023, ge=1, le=5_000_000_000, description="O(1) oracle qubits (Stage 3)"),
    certify: bool = Form(False, description="Issue a real EU AI Act Article 9 certificate (Stage 8)"),
    system_id: str = Form("pharma-unified-system", min_length=1, max_length=128),
    detailed_rejection_log: bool = Form(False, description="Same as /pharma/prefilter/upload"),
    structural_filter: str = Form("PAINS", description="Same as /pharma/prefilter/upload"),
    gate_on_structural_filter: bool = Form(False, description="Same as /pharma/prefilter/upload"),
    cascade_depth: str = Form(
        "full", pattern="^(stage0_only|stage0_1|full)$",
        description="Depth of Stage 0-2 (same as /pharma/prefilter/upload). A depth "
                     "shallower than 'full' means Stage 2's real ΔG/3D refinement never "
                     "runs, but Stage 3-8 still run on whatever survives.",
    ),
    precognition_presample: bool = Form(False, description="Same as /pharma/prefilter/upload"),
    soft_margin_gating: bool = Form(True, description="Same as /pharma/prefilter/upload (K-298/K-384) -- default TRUE since K-384"),
    soft_margin_threshold: float = Form(0.15, ge=0.0, le=1.0, description="Same as /pharma/prefilter/upload (K-298)"),
    pareto_select: bool = Form(False, description="Stage 5b: multi-parameter Pareto selection"),
    include_evidence_package: bool = Form(False, description="Stage 8 opt-in (requires certify=True)"),
    include_ai_components: bool = Form(False, description="Stage 8 opt-in (requires include_evidence_package)"),
    include_gap_analysis: bool = Form(False, description="Stage 8 opt-in (requires certify=True)"),
    include_declaration_template: bool = Form(False, description="Stage 8 opt-in (requires certify=True)"),
    anchor_on_chain: bool = Form(False, description="Opt-in Polygon anchor of the reproducibility receipt"),
):
    """Submit a batch of compounds for the unified 9-stage pipeline
    (Batch Grover Pre-Filter Stage 0-2 -> Discovery Pipeline Stage 3-8).
    Async — poll GET .../jobs/{job_id}."""
    account_id = await resolve_account_id(request)

    if not file.filename or not file.filename.lower().endswith((".csv", ".csv.gz", ".gz", ".txt")):
        raise HTTPException(400, "Підтримуються лише файли .csv, .csv.gz або .txt")

    content = await file.read()
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(400, f"Файл перевищує ліміт {_MAX_UPLOAD_BYTES // 1_048_576} МБ")

    try:
        candidates = _parse_prefilter_csv(content, file.filename, pharmacophore_dim_n)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    qubits_for_license = min(len(candidates) * 5, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, qubits_for_license, endpoint="/pharma/discovery/unified/upload", tool="screening",
    )

    target_clean = target.strip().lower() if target and target.strip() else None
    if target_clean and target_clean not in known_targets():
        raise HTTPException(400, f"Невідома курована мішень: '{target_clean}'. "
                                  f"Див. GET /pharma/prefilter/curated-targets.")
    if structural_filter not in FILTER_CATALOGS:
        raise HTTPException(400, f"Невідомий структурний фільтр: '{structural_filter}'. "
                                  f"Див. GET /pharma/prefilter/filter-catalogs.")

    job_id = await create_job(
        account_id=account_id,
        source_filename=file.filename,
        target=target_clean,
        min_score=min_score,
        top_k=top_k,
        pharmacophore_dim_n=pharmacophore_dim_n,
        qubits=qubits,
        request_params={
            "target": target_clean, "min_score": min_score, "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "target_pocket_volume_angstrom3": target_pocket_volume_angstrom3,
            "qubits": qubits, "certify": certify, "system_id": system_id,
            "detailed_rejection_log": detailed_rejection_log,
            "structural_filter": structural_filter,
            "gate_on_structural_filter": gate_on_structural_filter,
            "cascade_depth": cascade_depth,
            "precognition_presample": precognition_presample,
            "soft_margin_gating": soft_margin_gating,
            "soft_margin_threshold": soft_margin_threshold if soft_margin_gating else None,
            "pareto_select": pareto_select,
            "include_evidence_package": include_evidence_package,
            "include_ai_components": include_ai_components,
            "include_gap_analysis": include_gap_analysis,
            "include_declaration_template": include_declaration_template,
            "anchor_on_chain": anchor_on_chain,
            "filename": file.filename, "total_input": len(candidates),
        },
    )

    background_tasks.add_task(
        run_unified_pipeline_job, job_id, candidates, min_score, top_k,
        pharmacophore_dim_n, target_pocket_volume_angstrom3, target_clean,
        detailed_rejection_log, structural_filter, gate_on_structural_filter,
        cascade_depth, precognition_presample, qubits, certify, system_id,
        soft_margin_gating, soft_margin_threshold,
        pareto_select, include_evidence_package, include_ai_components,
        include_gap_analysis, include_declaration_template, anchor_on_chain,
    )

    return UnifiedPipelineUploadResponse(
        status="ok", job_id=job_id, job_status="queued", total_input=len(candidates),
    )


@router.get("/pharma/discovery/unified/jobs")
async def list_unified_pipeline_jobs(request: Request, limit: int = 20, offset: int = 0):
    account_id = await resolve_account_id(request)
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    jobs = await list_jobs(account_id, limit=limit, offset=offset)
    return {"status": "ok", "jobs": jobs, "count": len(jobs)}


@router.get("/pharma/discovery/unified/jobs/{job_id}")
async def get_unified_pipeline_job(
    job_id: str, request: Request, results_limit: int = 200, results_offset: int = 0,
):
    account_id = await resolve_account_id(request)

    job = await get_job(job_id, results_limit=max(1, min(results_limit, 1000)),
                         results_offset=max(0, results_offset))
    if job is None:
        raise HTTPException(404, "Завдання не знайдено")
    if job["account_id"] != account_id:
        raise HTTPException(403, "У вас немає доступу до цього завдання")

    return {"status": "ok", **job}
