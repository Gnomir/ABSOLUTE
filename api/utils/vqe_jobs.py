"""
Async job queue for engines/universal_vqe_engine.py's real ab initio VQE
pipeline (SMILES -> RDKit -> PySCF -> OpenFermion -> UCCSD VQE).

Async-only by design (no synchronous endpoint): Hartree-Fock + molecular
integral computation + an iterative UCCSD-VQE optimizer loop can take from
under a second (H2) to minutes (larger active spaces) — a fundamentally
different performance profile from the O(1)/O(√N) engines elsewhere in this
codebase, so it gets the same FastAPI BackgroundTasks job pattern already
established for screening_jobs.py/synthesis_jobs.py, not a request that
might time out.
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Optional

from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from core.reproducibility_receipt import compute_receipt

logger = logging.getLogger(__name__)


def _isoformat(dt) -> Optional[str]:
    return dt.isoformat() if dt else None


async def create_job(account_id: str, payload: Any) -> str:
    job_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            INSERT INTO vqe_jobs (id, account_id, status, smiles, basis_set, request_params)
            VALUES (:id, :account_id, 'queued', :smiles, :basis_set, :params)
        """), {
            "id": job_id,
            "account_id": account_id,
            "smiles": payload.smiles,
            "basis_set": payload.basis_set,
            "params": json.dumps(payload.model_dump()),
        })
        await session.commit()
    return job_id


async def get_job(job_id: str) -> Optional[dict]:
    """Not account-scoped in the query itself -- the route checks
    job['account_id'] against the caller (same IDOR discipline as
    GET /pharma/library/screen/jobs/{id})."""
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT id, account_id, status, smiles, basis_set, n_qubits_used,
                   ground_state_energy_hartree, exact_ground_state_energy_hartree,
                   vqe_error_hartree, request_params, result, error,
                   created_at, started_at, completed_at
            FROM vqe_jobs WHERE id = :id
        """), {"id": job_id})
        rec = row.fetchone()
    if not rec:
        return None

    m = rec._mapping
    return {
        "job_id": m["id"],
        "account_id": m["account_id"],
        "status": m["status"],
        "smiles": m["smiles"],
        "basis_set": m["basis_set"],
        "n_qubits_used": m["n_qubits_used"],
        "ground_state_energy_hartree": m["ground_state_energy_hartree"],
        "exact_ground_state_energy_hartree": m["exact_ground_state_energy_hartree"],
        "vqe_error_hartree": m["vqe_error_hartree"],
        "request_params": json.loads(m["request_params"]) if m["request_params"] else None,
        "result": json.loads(m["result"]) if m["result"] else None,
        "error": m["error"],
        "created_at": _isoformat(m["created_at"]),
        "started_at": _isoformat(m["started_at"]),
        "completed_at": _isoformat(m["completed_at"]),
    }


async def list_jobs(account_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    """Job history for one account, newest first -- excludes the full result
    blob (fine for a single-job GET via get_job(), wasteful for a list)."""
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT id, status, smiles, basis_set, n_qubits_used,
                   ground_state_energy_hartree, vqe_error_hartree,
                   created_at, started_at, completed_at, error
            FROM vqe_jobs
            WHERE account_id = :account_id
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"account_id": account_id, "limit": limit, "offset": offset})
        records = rows.fetchall()

    return [
        {
            "job_id": r._mapping["id"],
            "status": r._mapping["status"],
            "smiles": r._mapping["smiles"],
            "basis_set": r._mapping["basis_set"],
            "n_qubits_used": r._mapping["n_qubits_used"],
            "ground_state_energy_hartree": r._mapping["ground_state_energy_hartree"],
            "vqe_error_hartree": r._mapping["vqe_error_hartree"],
            "created_at": _isoformat(r._mapping["created_at"]),
            "started_at": _isoformat(r._mapping["started_at"]),
            "completed_at": _isoformat(r._mapping["completed_at"]),
            "error": r._mapping["error"],
        }
        for r in records
    ]


async def mark_running(job_id: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE vqe_jobs SET status = 'running', started_at = NOW()
            WHERE id = :id
        """), {"id": job_id})
        await session.commit()


async def mark_completed(job_id: str, result: dict) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE vqe_jobs
            SET status = 'completed', result = :result, completed_at = NOW(),
                n_qubits_used = :n_qubits_used,
                ground_state_energy_hartree = :ground_state_energy_hartree,
                exact_ground_state_energy_hartree = :exact_ground_state_energy_hartree,
                vqe_error_hartree = :vqe_error_hartree
            WHERE id = :id
        """), {
            "id": job_id,
            "result": json.dumps(result),
            "n_qubits_used": result.get("n_qubits_used"),
            "ground_state_energy_hartree": result.get("ground_state_energy_hartree"),
            "exact_ground_state_energy_hartree": result.get("exact_ground_state_energy_hartree"),
            "vqe_error_hartree": result.get("vqe_error_hartree"),
        })
        await session.commit()


async def mark_failed(job_id: str, error: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE vqe_jobs SET status = 'failed', error = :error, completed_at = NOW()
            WHERE id = :id
        """), {"id": job_id, "error": error[:2000]})
        await session.commit()


# ─── Background execution ───────────────────────────────────────────────────

async def run_vqe_job(job_id: str, account_id: str, payload: Any) -> None:
    """Runs as a FastAPI BackgroundTasks callback, after the 202 response was
    already sent. Never raises -- failures are recorded on the job row."""
    await mark_running(job_id)

    status = "failed"
    result: Optional[dict] = None
    try:
        # Imported lazily so the module (and this file's own import) never
        # requires pyscf/openfermion at import time -- only when a job
        # actually runs, matching engines/universal_vqe_engine.py's own
        # import-guard discipline (Windows dev env has neither installed).
        from engines.universal_vqe_engine import run_universal_vqe, UniversalVQEError
        from dataclasses import asdict

        try:
            vqe_result = run_universal_vqe(
                smiles=payload.smiles,
                basis_set=payload.basis_set,
                qubit_ceiling=payload.qubit_ceiling,
                max_iterations=payload.max_iterations,
            )
        except UniversalVQEError as exc:
            await mark_failed(job_id, str(exc))
        else:
            result = asdict(vqe_result)
            result["reproducibility_receipt"] = compute_receipt(
                method="universal_vqe",
                inputs={
                    "smiles": payload.smiles,
                    "basis_set": payload.basis_set,
                    "qubit_ceiling": payload.qubit_ceiling,
                    "max_iterations": payload.max_iterations,
                },
                output={
                    "ground_state_energy_hartree": vqe_result.ground_state_energy_hartree,
                    "exact_ground_state_energy_hartree": vqe_result.exact_ground_state_energy_hartree,
                },
                seed=42,
            )
            await mark_completed(job_id, result)
            status = "completed"
    except RuntimeError as exc:
        # pyscf/openfermion/RDKit not installed -- expected on a non-Docker
        # deployment, not a stack trace the caller needs to see raw.
        logger.error("VQE job %s: dependency unavailable: %s", job_id, exc)
        await mark_failed(job_id, str(exc))
    except Exception as exc:
        logger.error("VQE job %s failed: %s", job_id, exc, exc_info=True)
        await mark_failed(job_id, str(exc))

    # Universal VQE jobs run from seconds to minutes (see the module
    # docstring) -- the same long-tail-latency case that already justified
    # a webhook for pharma/library/screen jobs (api/utils/screening_jobs.py
    # ::run_screen_job). run_vqe_job already has payload in scope, so no
    # DB round-trip or callback_url column is needed to read it back.
    callback_url = getattr(payload, "callback_url", None)
    if not callback_url:
        return

    try:
        from api.utils.webhook_queue import WebhookQueue
        WebhookQueue().enqueue(
            event_type="pharma.vqe.universal.completed",
            key_id=account_id,
            payload={
                "job_id": job_id,
                "status": status,
                "ground_state_energy_hartree": (result or {}).get("ground_state_energy_hartree"),
                "vqe_error_hartree": (result or {}).get("vqe_error_hartree"),
                "converged": (result or {}).get("converged"),
            },
            webhook_url=callback_url,
        )
    except Exception as exc:
        logger.error("Webhook enqueue failed for job %s: %s", job_id, exc)
