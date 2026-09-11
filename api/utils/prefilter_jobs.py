"""
Async job queue for the Batch Grover Pre-Filter (api/routes/pharma_prefilter.py).

K-249 (11.09.2026, audit/findings/K.md): integrates a two-month-old design
spec (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md — never physically
implemented, SQLite+Parquet, isolated from production Postgres) using the
REAL, already-verified engine instead of a duplicate reimplementation:
api.routes._engine_shared._amplitude() for the O(1) score, api.utils.
cheminformatics.parse_smiles() for descriptors, api.routes.pharma._pains_alert
for structural alerts, api.routes.pharma_library._lipinski for Rule of Five.

Same BackgroundTasks job-queue shape as api/utils/vqe_jobs.py/screening_jobs.py
-- a batch of up to ~100k SMILES rows is not a sub-second operation, so this
never runs synchronously inside a request.
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import text

from api.db.database import AsyncSessionLocal

logger = logging.getLogger(__name__)


def _isoformat(dt) -> Optional[str]:
    return dt.isoformat() if dt else None


async def create_job(
    account_id: str,
    source_filename: Optional[str],
    min_score: float,
    top_k: Optional[int],
    pharmacophore_dim_n: float,
    request_params: Dict[str, Any],
) -> str:
    job_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            INSERT INTO prefilter_jobs
              (id, account_id, status, source_filename, min_score, top_k,
               pharmacophore_dim_n, request_params)
            VALUES
              (:id, :account_id, 'queued', :source_filename, :min_score, :top_k,
               :pharmacophore_dim_n, :params)
        """), {
            "id": job_id,
            "account_id": account_id,
            "source_filename": source_filename,
            "min_score": min_score,
            "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "params": json.dumps(request_params),
        })
        await session.commit()
    return job_id


async def mark_running(job_id: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE prefilter_jobs SET status = 'running', started_at = NOW()
            WHERE id = :id
        """), {"id": job_id})
        await session.commit()


async def mark_completed(
    job_id: str,
    stats: Dict[str, Any],
    results: List[Dict[str, Any]],
) -> None:
    """Persists the (already min_score/top_k-filtered) survivors and closes
    out the job row. Bulk insert, not one row at a time -- results is
    bounded by top_k (default 100), not the raw input size."""
    async with AsyncSessionLocal() as session:
        if results:
            await session.execute(text("""
                INSERT INTO prefilter_results
                  (job_id, compound_id, smiles, score_p, mw, logp, hbd, hba,
                   rotatable_bonds, pains_alert)
                VALUES
                  (:job_id, :compound_id, :smiles, :score_p, :mw, :logp, :hbd, :hba,
                   :rotatable_bonds, :pains_alert)
            """), [
                {
                    "job_id": job_id,
                    "compound_id": r["compound_id"],
                    "smiles": r.get("smiles"),
                    "score_p": r["score_p"],
                    "mw": r.get("mw"),
                    "logp": r.get("logp"),
                    "hbd": r.get("hbd"),
                    "hba": r.get("hba"),
                    "rotatable_bonds": r.get("rotatable_bonds"),
                    "pains_alert": json.dumps(r.get("pains_alert")) if r.get("pains_alert") is not None else None,
                }
                for r in results
            ])

        await session.execute(text("""
            UPDATE prefilter_jobs
            SET status = 'completed', completed_at = NOW(),
                total_input = :total_input, total_retained = :total_retained,
                mean_score = :mean_score, p50_score = :p50_score,
                p90_score = :p90_score, p99_score = :p99_score
            WHERE id = :id
        """), {
            "id": job_id,
            "total_input": stats.get("total_input"),
            "total_retained": stats.get("total_retained"),
            "mean_score": stats.get("mean_score"),
            "p50_score": stats.get("p50_score"),
            "p90_score": stats.get("p90_score"),
            "p99_score": stats.get("p99_score"),
        })
        await session.commit()


async def mark_failed(job_id: str, error: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE prefilter_jobs SET status = 'failed', error = :error, completed_at = NOW()
            WHERE id = :id
        """), {"id": job_id, "error": error[:2000]})
        await session.commit()


async def get_job(job_id: str, results_limit: int = 200, results_offset: int = 0) -> Optional[dict]:
    """Not account-scoped in the query itself -- the route checks
    job['account_id'] against the caller (same IDOR discipline as
    GET /pharma/vqe/universal/jobs/{id}/GET /pharma/library/screen/jobs/{id})."""
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT id, account_id, status, source_filename, min_score, top_k,
                   pharmacophore_dim_n, total_input, total_retained,
                   mean_score, p50_score, p90_score, p99_score,
                   request_params, error, created_at, started_at, completed_at
            FROM prefilter_jobs WHERE id = :id
        """), {"id": job_id})
        rec = row.fetchone()
        if not rec:
            return None

        results_rows = await session.execute(text("""
            SELECT compound_id, smiles, score_p, mw, logp, hbd, hba,
                   rotatable_bonds, pains_alert
            FROM prefilter_results
            WHERE job_id = :job_id
            ORDER BY score_p DESC, id ASC
            LIMIT :limit OFFSET :offset
        """), {"job_id": job_id, "limit": results_limit, "offset": results_offset})
        result_records = results_rows.fetchall()

    m = rec._mapping
    return {
        "job_id": m["id"],
        "account_id": m["account_id"],
        "status": m["status"],
        "source_filename": m["source_filename"],
        "min_score": m["min_score"],
        "top_k": m["top_k"],
        "pharmacophore_dim_n": m["pharmacophore_dim_n"],
        "total_input": m["total_input"],
        "total_retained": m["total_retained"],
        "mean_score": m["mean_score"],
        "p50_score": m["p50_score"],
        "p90_score": m["p90_score"],
        "p99_score": m["p99_score"],
        "request_params": json.loads(m["request_params"]) if m["request_params"] else None,
        "error": m["error"],
        "created_at": _isoformat(m["created_at"]),
        "started_at": _isoformat(m["started_at"]),
        "completed_at": _isoformat(m["completed_at"]),
        "results": [
            {
                "compound_id": r._mapping["compound_id"],
                "smiles": r._mapping["smiles"],
                "score_p": r._mapping["score_p"],
                "mw": r._mapping["mw"],
                "logp": r._mapping["logp"],
                "hbd": r._mapping["hbd"],
                "hba": r._mapping["hba"],
                "rotatable_bonds": r._mapping["rotatable_bonds"],
                # asyncpg/SQLAlchemy already decodes a `json`-typed column
                # into a native dict on read (unlike request_params/error,
                # which are plain TEXT columns storing a JSON-encoded
                # string) -- json.loads() here double-decoded and crashed
                # on any completed job with results, caught live via a real
                # upload (K-249 verification).
                "pains_alert": r._mapping["pains_alert"],
            }
            for r in result_records
        ],
    }


async def list_jobs(account_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    """Job history for one account, newest first -- excludes the results
    list (fine for a single-job GET via get_job(), wasteful for a list)."""
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT id, status, source_filename, min_score, top_k,
                   pharmacophore_dim_n, total_input, total_retained,
                   mean_score, created_at, started_at, completed_at, error
            FROM prefilter_jobs
            WHERE account_id = :account_id
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"account_id": account_id, "limit": limit, "offset": offset})
        records = rows.fetchall()

    return [
        {
            "job_id": r._mapping["id"],
            "status": r._mapping["status"],
            "source_filename": r._mapping["source_filename"],
            "min_score": r._mapping["min_score"],
            "top_k": r._mapping["top_k"],
            "pharmacophore_dim_n": r._mapping["pharmacophore_dim_n"],
            "total_input": r._mapping["total_input"],
            "total_retained": r._mapping["total_retained"],
            "mean_score": r._mapping["mean_score"],
            "created_at": _isoformat(r._mapping["created_at"]),
            "started_at": _isoformat(r._mapping["started_at"]),
            "completed_at": _isoformat(r._mapping["completed_at"]),
            "error": r._mapping["error"],
        }
        for r in records
    ]


# ─── Background execution ───────────────────────────────────────────────────

def _percentile(sorted_scores: List[float], pct: float) -> float:
    if not sorted_scores:
        return 0.0
    idx = min(int(len(sorted_scores) * pct), len(sorted_scores) - 1)
    return sorted_scores[idx]


async def run_prefilter_job(
    job_id: str,
    candidates: List[Tuple[str, str]],  # (compound_id, smiles)
    min_score: float,
    top_k: Optional[int],
    pharmacophore_dim_n: float,
) -> None:
    """Runs as a FastAPI BackgroundTasks callback, after the 202 response was
    already sent. Never raises -- failures are recorded on the job row.

    Reuses the REAL engine rather than reimplementing it (see module
    docstring): _amplitude(qubits) is called ONCE per job (qubits =
    round(pharmacophore_dim_n), matching CLAUDE.md's "qubits = mathematical
    dimensionality parameter, not physical qubits" and the identical
    single-call-per-batch pattern already used by api/routes/pharma_cascade.py's
    sector_prune stage) -- not once per compound. Per-compound differentiation
    comes from the real Lipinski/PAINS structural filters, exactly like the
    original prototype spec's own screen_batch() logic."""
    await mark_running(job_id)

    try:
        from api.routes._engine_shared import _amplitude, _dominant
        from api.utils.cheminformatics import parse_smiles
        from api.routes.pharma import _pains_alert
        from api.routes.pharma_library import _lipinski

        qubits = max(1, min(round(pharmacophore_dim_n), 1_000_000_000_000_000_000))
        _prob, x, y, _engine = _amplitude(qubits)
        score_p = _dominant(x, y)

        survivors: List[Dict[str, Any]] = []
        if score_p >= min_score:
            for compound_id, smiles in candidates:
                desc = parse_smiles(smiles)
                if desc.get("error"):
                    continue

                mw, logp = desc.get("mw"), desc.get("logp")
                hbd, hba = desc.get("hbd"), desc.get("hba")
                rot_bonds = desc.get("rot_bonds")

                passes = _lipinski(mw, logp, hbd, hba)
                if passes is False:
                    continue

                pains = (
                    _pains_alert(mw, logp, hbd, hba, rot_bonds)
                    if None not in (mw, logp, hbd, hba, rot_bonds)
                    else {"type": "NONE", "count": 0, "details": []}
                )

                survivors.append({
                    "compound_id": compound_id,
                    "smiles": smiles,
                    "score_p": score_p,
                    "mw": mw,
                    "logp": logp,
                    "hbd": hbd,
                    "hba": hba,
                    "rotatable_bonds": rot_bonds,
                    "pains_alert": pains,
                })

        # Stable score-descending sort (ties broken by input order) --
        # mirrors the prototype's own filtered.sort(key=..., reverse=True).
        survivors.sort(key=lambda c: c["score_p"], reverse=True)
        if top_k is not None:
            survivors = survivors[:top_k]

        scores = sorted(c["score_p"] for c in survivors)
        stats = {
            "total_input": len(candidates),
            "total_retained": len(survivors),
            "mean_score": (sum(scores) / len(scores)) if scores else 0.0,
            "p50_score": _percentile(scores, 0.50),
            "p90_score": _percentile(scores, 0.90),
            "p99_score": _percentile(scores, 0.99),
        }

        await mark_completed(job_id, stats, survivors)

    except Exception as exc:
        logger.error("Prefilter job %s failed: %s", job_id, exc, exc_info=True)
        await mark_failed(job_id, str(exc))
