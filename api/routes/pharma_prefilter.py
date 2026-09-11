"""
Batch Grover Pre-Filter — A.B.S.O.L.U.T.E. Medicine Platform.

K-249 (11.09.2026, audit/findings/K.md): partner spent ~2 months designing
a standalone "batch Grover pre-filter" prototype in a separate LLM session
(D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md — never physically
implemented; SQLite+Parquet, isolated from production Postgres, config
values hardcoded directly into Rust structs/Python dataclasses). This
module is the real integration: same O(1) amplitude formula (verified
identical to core/amplitude_engine.py), but reusing the ALREADY-LIVE
engine/cheminformatics/PAINS/Lipinski/license-gating/job-queue stack
instead of a duplicate reimplementation, with real Postgres persistence
(api/utils/prefilter_jobs.py) replacing the prototype's SQLite/Parquet
scheme, and every tunable parameter (min_score/top_k/pharmacophore_dim_n)
a real request field -- not a hardcoded module-level constant.

Explicitly NOT built this pass (documented, not silently dropped -- see
K-249): Hilbert-Tree O(log N) space partitioning, Zero-IO 16-byte binary
vectors, 64-byte cache alignment, branchless LUT, episodic memory,
adaptive decision engine, worker autoscaler, Arrow Flight gRPC, PyMOL
visualization. None of those were ever run; their claimed "204M
compounds/sec" throughput is not carried into this codebase as fact.
Endpoints:
  POST /pharma/prefilter/upload       — submit a CSV/CSV.gz batch (async job)
  GET  /pharma/prefilter/jobs         — job history for the caller
  GET  /pharma/prefilter/jobs/{job_id} — status + surviving candidates
"""
from __future__ import annotations

import csv
import gzip
import io
import time
from typing import List, Optional, Tuple

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from api.routes._engine_shared import _check_domain_license_or_credit
from api.utils.org_manager import resolve_account_id
from api.utils.prefilter_jobs import (
    create_job,
    get_job,
    list_jobs,
    run_prefilter_job,
)

router = APIRouter()

_MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB, same cap as pharma_library.py
_MAX_ROWS_PER_UPLOAD = 100_000


def _parse_prefilter_csv(content: bytes, filename: str) -> List[Tuple[str, str]]:
    """Returns a list of (compound_id, smiles). Auto-generates an id when
    the 'id' column is absent/blank -- same fallback as the prototype spec's
    own load_from_csv(). Accepts .gz transparently."""
    if filename.lower().endswith(".gz"):
        try:
            content = gzip.decompress(content)
        except OSError as exc:
            raise ValueError(f"Failed to decompress .gz file: {exc}")

    text_content = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text_content))
    if not reader.fieldnames:
        raise ValueError("Empty or invalid CSV file")

    fieldnames_lower = {fn.strip().lower(): fn for fn in reader.fieldnames if fn}
    smiles_key = fieldnames_lower.get("smiles")
    if smiles_key is None:
        raise ValueError("Missing required column: smiles")
    id_key = fieldnames_lower.get("id") or fieldnames_lower.get("compound_id")

    candidates: List[Tuple[str, str]] = []
    for idx, row in enumerate(reader, 1):
        if idx > _MAX_ROWS_PER_UPLOAD:
            break
        smiles = (row.get(smiles_key) or "").strip()
        if not smiles:
            continue
        compound_id = (row.get(id_key) or "").strip() if id_key else ""
        if not compound_id:
            compound_id = f"CMP_{idx:08d}"
        candidates.append((compound_id, smiles))

    if not candidates:
        raise ValueError("No valid rows with a non-empty 'smiles' column found")
    return candidates


class PrefilterUploadResponse(BaseModel):
    status: str
    job_id: str
    job_status: str
    total_input: int


@router.post("/pharma/prefilter/upload", status_code=202, response_model=PrefilterUploadResponse)
async def upload_prefilter_batch(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="CSV or CSV.gz with 'smiles' column (optional 'id')"),
    min_score: float = Form(0.85, ge=0.0, le=1.0, description="Minimum P score to retain a candidate"),
    top_k: Optional[int] = Form(100, ge=1, le=10_000, description="Max survivors to keep; null = unlimited"),
    pharmacophore_dim_n: float = Form(
        78.0, ge=1.0, le=1023.0,
        description="Search-space dimensionality n (mathematical parameter, "
                     "not physical qubits — same semantics as every other "
                     "A.B.S.O.L.U.T.E. endpoint's qubits field)",
    ),
):
    """Submit a batch of compounds for O(1) amplitude pre-filtering +
    Lipinski/PAINS structural screening. Async — poll GET .../jobs/{job_id}."""
    t0 = time.perf_counter()
    account_id = await resolve_account_id(request)

    if not file.filename or not file.filename.lower().endswith((".csv", ".csv.gz", ".gz", ".txt")):
        raise HTTPException(400, "Only .csv, .csv.gz, or .txt files are supported")

    content = await file.read()
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(400, f"File exceeds {_MAX_UPLOAD_BYTES // 1_048_576} MB limit")

    try:
        candidates = _parse_prefilter_csv(content, file.filename)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    # Gated after parsing (real row count, not a flat nominal value) --
    # same pattern as pharma_sdf.py's screen_sdf/admet_sdf (K-245 follow-up).
    qubits = min(len(candidates) * 5, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/pharma/prefilter/upload", tool="screening",
    )

    job_id = await create_job(
        account_id=account_id,
        source_filename=file.filename,
        min_score=min_score,
        top_k=top_k,
        pharmacophore_dim_n=pharmacophore_dim_n,
        request_params={
            "min_score": min_score, "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "filename": file.filename, "total_input": len(candidates),
        },
    )

    background_tasks.add_task(
        run_prefilter_job, job_id, candidates, min_score, top_k, pharmacophore_dim_n,
    )

    return PrefilterUploadResponse(
        status="ok", job_id=job_id, job_status="queued", total_input=len(candidates),
    )


@router.get("/pharma/prefilter/jobs")
async def list_prefilter_jobs(request: Request, limit: int = 20, offset: int = 0):
    """Job history for the caller's account, newest first."""
    account_id = await resolve_account_id(request)
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    jobs = await list_jobs(account_id, limit=limit, offset=offset)
    return {"status": "ok", "jobs": jobs, "count": len(jobs)}


@router.get("/pharma/prefilter/jobs/{job_id}")
async def get_prefilter_job(
    job_id: str, request: Request, results_limit: int = 200, results_offset: int = 0,
):
    account_id = await resolve_account_id(request)

    job = await get_job(job_id, results_limit=max(1, min(results_limit, 1000)),
                         results_offset=max(0, results_offset))
    if job is None:
        raise HTTPException(404, "Job not found")
    if job["account_id"] != account_id:
        raise HTTPException(403, "You do not have access to this job")

    return {"status": "ok", **job}
