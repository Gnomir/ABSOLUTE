"""
Synthesis Executor -- worklist export + status polling (STUB)

Closes the loop from computational screening to physical synthesis at a
cloud robotic lab. See core/synthesis_executor.py's module docstring for
why this is deliberately a stub (no real Strateos/Emerald client exists,
and building a fake one would repeat a mistake this project already
caught and rejected once -- audit/findings/K.md K-16).

Endpoints:
  POST   /api/v1/pharma/synthesis/worklist              — build a worklist,
                                                            create a job
  GET    /api/v1/pharma/synthesis/worklist/{job_id}      — status polling
  GET    /api/v1/pharma/synthesis/worklist/{job_id}/export — download CSV
  GET    /api/v1/pharma/synthesis/jobs                   — job history
  POST   /api/v1/pharma/synthesis/credentials             — save a BYOK
                                                            provider API key
  GET    /api/v1/pharma/synthesis/credentials             — list configured
                                                            providers (never
                                                            the key itself)
  DELETE /api/v1/pharma/synthesis/credentials/{provider}  — remove a BYOK key

BYOK credentials (K-197, 01.09.2026, audit/findings/K.md): partner —
"API постачальника - це і є лабораторії в яких працюють науковці. Для
них потрібно створити поле для апі. Якщо не має то апі наше." Each
account can now register their own Strateos/Emerald API key
(api/utils/synthesis_credentials.py, same AES-256-GCM vault and
never-return-plaintext discipline as POST /lab/credentials); if they
haven't, POST /pharma/synthesis/worklist falls back to the platform's
own env-var-configured key (STRATEOS_API_KEY/EMERALD_API_KEY). Neither
provider has a real HTTP client in this deployment yet (see
core/synthesis_executor.py's module docstring for why) — this remains
honest either way: submitted is still always False, only WHICH
credential (byok/platform_default/none) is disclosed changes.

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
from api.utils import synthesis_credentials as _cred_store
from core.reproducibility_receipt import compute_receipt
from core.synthesis_executor import (
    generate_worklist,
    _try_submit_synthesis_order,
    SUPPORTED_SYNTHESIS_PROVIDERS,
)

logger = logging.getLogger(__name__)
router = APIRouter()


class SaveSynthesisCredentialRequest(BaseModel):
    provider: str = Field(..., pattern="^(strateos|emerald)$")
    api_key: str = Field(..., min_length=8, max_length=512)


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
            f"Жоден кандидат не мав придатного SMILES (пропущено "
            f"{built['n_skipped_no_smiles']}) — передайте сполуки з реального "
            f"скринінгу бібліотеки (pharma_discovery_screen з use_real_library=True, "
            f"або list_my_compounds), а не результат синтетичної демонстрації.",
        )

    receipt = compute_receipt(
        method="synthesis_executor_worklist",
        inputs={"provider": body.provider, "n_candidates": len(candidates_raw)},
        output={"n_entries": built["n_entries"], "rows": built["rows"]},
    )

    # K-197 (01.09.2026): the account's own BYOK key (if registered via
    # POST /pharma/synthesis/credentials) takes precedence; passing None
    # falls back to the platform-wide env var inside _try_submit_synthesis_
    # order() itself ("Якщо не має то апі наше" -- partner, 01.09.2026).
    byok_key = await _cred_store.get_decrypted_key(account_id, body.provider)
    submit_result = await _try_submit_synthesis_order(body.provider, built["rows"], byok_key)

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
        # K-197 (01.09.2026): "byok" | "platform_default" | None -- which
        # credential (if any) was actually used for this attempt.
        "credential_source": submit_result.get("credential_source"),
        "n_entries": built["n_entries"],
        "n_skipped_no_smiles": built["n_skipped_no_smiles"],
        "reproducibility_receipt": receipt,
    }


@router.get("/pharma/synthesis/worklist/{job_id}")
async def get_worklist_job(job_id: str, request: Request) -> Dict[str, Any]:
    account_id = await resolve_account_id(request)
    job = await get_job(job_id, account_id)
    if not job:
        raise HTTPException(404, "Завдання синтезу не знайдено")
    return {"status": "ok", "job": job}


@router.get("/pharma/synthesis/worklist/{job_id}/export")
async def export_worklist(job_id: str, request: Request) -> StreamingResponse:
    account_id = await resolve_account_id(request)
    job = await get_job(job_id, account_id)
    if not job:
        raise HTTPException(404, "Завдання синтезу не знайдено")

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


# ─── BYOK provider credentials (K-197, 01.09.2026) ─────────────────────────

@router.post("/pharma/synthesis/credentials")
async def save_synthesis_credential(body: SaveSynthesisCredentialRequest, request: Request) -> Dict[str, Any]:
    """
    Зберегти власний (BYOK) Strateos/Emerald API-ключ.

    Ключ шифрується (AES-256-GCM, api/utils/credential_vault.py) перед
    записом у БД — plaintext ніколи не логується і не повертається в
    жодній відповіді. Upsert по (account_id, provider): повторне
    збереження того самого провайдера замінює попередній ключ. Наступний
    POST /pharma/synthesis/worklist для цього провайдера автоматично
    використає цей ключ замість платформного дефолту.
    """
    account_id = await resolve_account_id(request)
    result = await _cred_store.save_credential(account_id, body.provider, body.api_key)
    return {"status": "ok", **result}


@router.get("/pharma/synthesis/credentials")
async def list_synthesis_credentials(request: Request) -> Dict[str, Any]:
    """Список налаштованих BYOK-провайдерів для цього акаунту — НІКОЛИ не сам ключ."""
    account_id = await resolve_account_id(request)
    credentials = await _cred_store.list_credentials(account_id)
    return {"status": "ok", "credentials": credentials,
            "supported_providers": sorted(SUPPORTED_SYNTHESIS_PROVIDERS)}


@router.delete("/pharma/synthesis/credentials/{provider}")
async def delete_synthesis_credential(provider: str, request: Request) -> Dict[str, Any]:
    """Видалити збережений BYOK-ключ для цього провайдера — наступний запит
    для нього автоматично відкотиться до платформного дефолту (якщо є)."""
    account_id = await resolve_account_id(request)
    deleted = await _cred_store.delete_credential(account_id, provider)
    if not deleted:
        raise HTTPException(404, f"Ключ для '{provider}' не знайдено.")
    return {"status": "ok", "provider": provider, "deleted": True}
