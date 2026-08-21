"""
Synthesis Executor -- worklist export + status polling (STUB)

Closes the loop from computational screening to physical synthesis at a
cloud robotic lab. See core/synthesis_executor.py's module docstring for
why this is deliberately a stub (no real Strateos/Emerald client exists,
and building a fake one would repeat a mistake this project already
caught and rejected once -- audit/findings/K.md K-16).

Endpoints:
  POST /api/v1/pharma/synthesis/worklist              — build a worklist,
                                                          create a job
  GET  /api/v1/pharma/synthesis/worklist/{job_id}      — status polling
  GET  /api/v1/pharma/synthesis/worklist/{job_id}/export — download CSV
  GET  /api/v1/pharma/synthesis/jobs                   — job history

Auth: same as sibling pharma/library routes — resolve_account_id(request)
(JWT session or X-Organization-Id-scoped org account). No qubit-based
license gate — this is bookkeeping around a worklist file, not an O(1)
amplitude computation, matching GET /pharma/library/export's precedent.
"""
from __future__ import annotations

import csv
import io
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from api.utils.org_manager import resolve_account_id
from api.utils.synthesis_jobs import create_job, get_job, list_jobs
from core.reproducibility_receipt import compute_receipt
from core.synthesis_executor import generate_worklist, _try_submit_synthesis_order

logger = logging.getLogger(__name__)
router = APIRouter()


class SynthesisCandidate(BaseModel):
    """Same shape as a lead_compounds/hit entry from a real-library
    screening call (pharma_discovery_screen with use_real_library=True,
    execute_library_screen, or list_my_compounds) — smiles is the field
    that actually matters here; other fields are carried through for
    context on the exported worklist row."""
    compound_id: Optional[str] = None
    id: Optional[str] = None
    name: Optional[str] = None
    smiles: Optional[str] = None
    quantity_mg: Optional[float] = Field(None, ge=0)
    priority: Optional[str] = None
    protocol_reference: Optional[str] = None


class WorklistRequest(BaseModel):
    candidates: List[SynthesisCandidate] = Field(..., min_length=1, max_length=1000)
    provider: str = Field(..., pattern="^(strateos|emerald)$")
    callback_url: Optional[str] = None


@router.post("/pharma/synthesis/worklist")
async def submit_worklist(body: WorklistRequest, request: Request) -> Dict[str, Any]:
    account_id = await resolve_account_id(request)

    candidates_raw = [c.model_dump() for c in body.candidates]
    built = generate_worklist(candidates_raw, body.provider)

    if built["n_entries"] == 0:
        raise HTTPException(
            422,
            f"No candidate had a usable SMILES ({built['n_skipped_no_smiles']} "
            f"skipped) — pass compounds from a real-library screen "
            f"(pharma_discovery_screen with use_real_library=True, or "
            f"list_my_compounds), not a synthetic-demonstration result.",
        )

    receipt = compute_receipt(
        method="synthesis_executor_worklist",
        inputs={"provider": body.provider, "n_candidates": len(candidates_raw)},
        output={"n_entries": built["n_entries"], "rows": built["rows"]},
    )

    submit_result = await _try_submit_synthesis_order(body.provider, built["rows"])

    job_id = await create_job(
        account_id=account_id,
        provider=body.provider,
        status="submitted" if submit_result["submitted"] else "not_configured",
        worklist_rows=built["rows"],
        n_entries=built["n_entries"],
        n_skipped_no_smiles=built["n_skipped_no_smiles"],
        provider_configured=submit_result["submitted"],
        reproducibility_receipt=receipt,
        callback_url=body.callback_url,
    )

    return {
        "status": "ok",
        "job_id": job_id,
        "job_status": "submitted" if submit_result["submitted"] else "not_configured",
        "provider": body.provider,
        "provider_configured": submit_result["submitted"],
        "provider_note": submit_result["reason"],
        "n_entries": built["n_entries"],
        "n_skipped_no_smiles": built["n_skipped_no_smiles"],
        "reproducibility_receipt": receipt,
    }


@router.get("/pharma/synthesis/worklist/{job_id}")
async def get_worklist_job(job_id: str, request: Request) -> Dict[str, Any]:
    account_id = await resolve_account_id(request)
    job = await get_job(job_id, account_id)
    if not job:
        raise HTTPException(404, "Synthesis job not found")
    return {"status": "ok", "job": job}


@router.get("/pharma/synthesis/worklist/{job_id}/export")
async def export_worklist(job_id: str, request: Request) -> StreamingResponse:
    account_id = await resolve_account_id(request)
    job = await get_job(job_id, account_id)
    if not job:
        raise HTTPException(404, "Synthesis job not found")

    rows = job["worklist"]
    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    output.seek(0)

    filename = f"synthesis_worklist_{job['provider']}_{job_id[:8]}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/pharma/synthesis/jobs")
async def list_worklist_jobs(
    request: Request,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    account_id = await resolve_account_id(request)
    jobs = await list_jobs(account_id, limit=limit, offset=offset)
    return {"status": "ok", "jobs": jobs, "count": len(jobs)}
