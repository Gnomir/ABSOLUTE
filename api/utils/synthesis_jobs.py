"""
Job tracker for core/synthesis_executor.py's worklist-export stub.

Unlike screening_jobs.py's async BackgroundTasks jobs (which run a real,
possibly-slow computation after the response is sent), a synthesis worklist
resolves synchronously -- worklist generation and the (always-honest,
always-negative in this build) provider-submission attempt both complete
within the request. create_job() therefore inserts a row already in its
final status; there is no separate mark_running/mark_completed step. Same
table/CRUD shape as screening_jobs.py by convention, not because this needs
an async worker.
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Optional

from sqlalchemy import text

from api.db.database import AsyncSessionLocal


def _isoformat(dt) -> Optional[str]:
    return dt.isoformat() if dt else None


async def create_job(
    account_id: str,
    provider: str,
    status: str,
    worklist_rows: list[dict],
    n_entries: int,
    n_skipped_no_smiles: int,
    provider_configured: bool,
    reproducibility_receipt: dict,
    callback_url: Optional[str],
) -> str:
    job_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            INSERT INTO synthesis_jobs
              (id, account_id, provider, status, worklist, n_entries,
               n_skipped_no_smiles, provider_configured, reproducibility_receipt,
               callback_url)
            VALUES
              (:id, :account_id, :provider, :status, :worklist, :n_entries,
               :n_skipped_no_smiles, :provider_configured, :receipt, :callback_url)
        """), {
            "id": job_id,
            "account_id": account_id,
            "provider": provider,
            "status": status,
            "worklist": json.dumps(worklist_rows),
            "n_entries": n_entries,
            "n_skipped_no_smiles": n_skipped_no_smiles,
            "provider_configured": provider_configured,
            "receipt": json.dumps(reproducibility_receipt),
            "callback_url": callback_url,
        })
        await session.commit()
    return job_id


async def get_job(job_id: str, account_id: str) -> Optional[dict]:
    """Owner-scoped -- a job_id alone is not sufficient to read another
    account's worklist (same IDOR discipline as compound_library reads)."""
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT id, account_id, provider, status, worklist, n_entries,
                   n_skipped_no_smiles, provider_configured,
                   reproducibility_receipt, callback_url, created_at, updated_at
            FROM synthesis_jobs WHERE id = :id AND account_id = :account_id
        """), {"id": job_id, "account_id": account_id})
        rec = row.fetchone()
    if not rec:
        return None

    m = rec._mapping
    return {
        "job_id": m["id"],
        "account_id": m["account_id"],
        "provider": m["provider"],
        "status": m["status"],
        "worklist": json.loads(m["worklist"]) if m["worklist"] else [],
        "n_entries": m["n_entries"],
        "n_skipped_no_smiles": m["n_skipped_no_smiles"],
        "provider_configured": m["provider_configured"],
        "reproducibility_receipt": json.loads(m["reproducibility_receipt"]) if m["reproducibility_receipt"] else None,
        "callback_url": m["callback_url"],
        "created_at": _isoformat(m["created_at"]),
        "updated_at": _isoformat(m["updated_at"]),
    }


async def list_jobs(account_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    """Job history for one account, newest first -- mirrors
    screening_jobs.list_jobs(): excludes the full worklist blob (fine for a
    single-job GET via get_job(), wasteful for a list)."""
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT id, provider, status, n_entries, n_skipped_no_smiles,
                   provider_configured, created_at
            FROM synthesis_jobs
            WHERE account_id = :account_id
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"account_id": account_id, "limit": limit, "offset": offset})
        records = rows.fetchall()

    return [
        {
            "job_id": r._mapping["id"],
            "provider": r._mapping["provider"],
            "status": r._mapping["status"],
            "n_entries": r._mapping["n_entries"],
            "n_skipped_no_smiles": r._mapping["n_skipped_no_smiles"],
            "provider_configured": r._mapping["provider_configured"],
            "created_at": _isoformat(r._mapping["created_at"]),
        }
        for r in records
    ]
