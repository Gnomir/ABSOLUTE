# -*- coding: utf-8 -*-
"""
Real-Postgres round-trip tests for api/utils/prefilter_jobs.py (K-249,
11.09.2026, audit/findings/K.md).

Regression coverage for a bug caught live, not by a mocked test: get_job()
called json.loads() on the `pains_alert` column's value, but asyncpg/
SQLAlchemy already decodes a Postgres `json`-typed column into a native
dict on read (unlike request_params/error, which are plain TEXT columns
storing a JSON-encoded string) -- every completed job with at least one
surviving result crashed GET /pharma/prefilter/jobs/{id} with
"TypeError: the JSON object must be str, bytes or bytearray, not dict".
A fully-mocked test (patching get_job/mark_completed directly, as
test_pharma_prefilter.py's route-layer tests do) can never catch this --
it needs a real column round-trip, hence this separate, real-DB-gated file.
"""
from unittest.mock import AsyncMock

import pytest

from api.middleware.jwt_auth import _pg_connect


def _pg_available() -> bool:
    conn = _pg_connect()
    if conn is None:
        return False
    conn.close()
    return True


# Same loop_scope="module" rationale as test_notification_scheduler.py --
# api/db/database.py's async engine is a module-level connection-pool
# singleton; sharing one event loop across this file's tests keeps every
# connection consistent with the loop that opened it.
pytestmark = [
    pytest.mark.skipif(not _pg_available(), reason="requires real Postgres (DB_PASSWORD)"),
    pytest.mark.asyncio(loop_scope="module"),
]


@pytest.fixture
def cleanup_job():
    """Sync psycopg2 cleanup via _pg_connect() (not AsyncSessionLocal) --
    same reason as test_notification_scheduler.py's credit_account fixture:
    an async SQLAlchemy connection opened/closed by a function-scoped
    fixture conflicts with this file's module-scoped event loop
    (confirmed live: "attached to a different loop" / asyncpg
    InternalClientError). A plain sync DB-API connection has no loop
    affinity to conflict with."""
    job_ids = []
    yield job_ids
    if job_ids:
        conn = _pg_connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "DELETE FROM prefilter_jobs WHERE id = ANY(%s)", (job_ids,))
            conn.commit()
        finally:
            conn.close()


class TestGetJobRealRoundTrip:
    async def test_pains_alert_dict_survives_real_write_then_read(self, cleanup_job):
        from api.utils.prefilter_jobs import create_job, mark_completed, get_job

        job_id = await create_job(
            account_id="prefilter_roundtrip_test@example.com",
            source_filename="batch.csv",
            min_score=0.5, top_k=10, pharmacophore_dim_n=78.0,
            request_params={"min_score": 0.5},
        )
        cleanup_job.append(job_id)

        pains = {"type": "COLLOIDAL_AGGREGATOR", "count": 1, "details": ["COLLOIDAL_AGGREGATOR"]}
        await mark_completed(
            job_id,
            stats={"total_input": 1, "total_retained": 1, "mean_score": 1.0,
                   "p50_score": 1.0, "p90_score": 1.0, "p99_score": 1.0},
            results=[{
                "compound_id": "mol_1", "smiles": "CC(=O)Oc1ccccc1C(=O)O",
                "score_p": 1.0, "mw": 180.16, "logp": 1.19, "hbd": 1, "hba": 4,
                "rotatable_bonds": 3, "pains_alert": pains,
            }],
        )

        job = await get_job(job_id)
        assert job["status"] == "completed"
        assert len(job["results"]) == 1
        # Must be a dict (native, asyncpg-decoded), not a JSON string and
        # not a crash -- the exact bug this test regressions-guards.
        assert job["results"][0]["pains_alert"] == pains
        assert isinstance(job["results"][0]["pains_alert"], dict)

    async def test_null_pains_alert_survives_round_trip(self, cleanup_job):
        """A result with no PAINS data (pains_alert=None) must not crash
        get_job() either -- the `if ... else None` guard's other branch."""
        from api.utils.prefilter_jobs import create_job, mark_completed, get_job

        job_id = await create_job(
            account_id="prefilter_roundtrip_test@example.com",
            source_filename="batch.csv",
            min_score=0.5, top_k=10, pharmacophore_dim_n=78.0,
            request_params={},
        )
        cleanup_job.append(job_id)

        await mark_completed(
            job_id,
            stats={"total_input": 1, "total_retained": 1, "mean_score": 1.0,
                   "p50_score": 1.0, "p90_score": 1.0, "p99_score": 1.0},
            results=[{
                "compound_id": "mol_1", "smiles": "CCO",
                "score_p": 1.0, "mw": None, "logp": None, "hbd": None, "hba": None,
                "rotatable_bonds": None, "pains_alert": None,
            }],
        )

        job = await get_job(job_id)
        assert job["results"][0]["pains_alert"] is None


class TestIntegrityReceiptRealRoundTrip:
    """K-467 (08.10.2026, audit/findings/K.md): integrity_receipt is a new
    json-typed column -- same auto-decode behavior as eu_ai_act_certificate/
    pains_alert above. A dedicated round-trip test here (not only the
    mocked unit tests in test_pharma_prefilter.py) because that class of
    bug (json.loads on an already-decoded dict) can only be caught against
    a real Postgres column."""

    async def test_integrity_receipt_dict_survives_real_write_then_read(self, cleanup_job):
        from api.utils.prefilter_jobs import create_job, mark_completed, get_job

        job_id = await create_job(
            account_id="prefilter_roundtrip_test@example.com",
            source_filename="batch.csv",
            min_score=0.5, top_k=10, pharmacophore_dim_n=78.0,
            request_params={},
        )
        cleanup_job.append(job_id)

        receipt = {
            "method": "pharma_prefilter_cascade", "seed": None,
            "code_version": "abc1234", "input_hash": "x" * 64,
            "output_hash": "y" * 64, "receipt_hash": "z" * 64,
            "issued_at": "2026-10-08T00:00:00+00:00",
            "canary_delta": {"checks": 3, "violations": 0, "persistent_events_during_job": []},
        }
        await mark_completed(
            job_id,
            stats={"total_input": 1, "total_retained": 1, "mean_score": 1.0,
                   "p50_score": 1.0, "p90_score": 1.0, "p99_score": 1.0,
                   "integrity_receipt": receipt},
            results=[],
        )

        job = await get_job(job_id)
        assert job["integrity_receipt"] == receipt
        assert isinstance(job["integrity_receipt"], dict)

    async def test_null_integrity_receipt_survives_round_trip(self, cleanup_job):
        """integrity_receipt=False was requested (or the job predates this
        feature) -- stats has no 'integrity_receipt' key at all, same as
        eu_ai_act_certificate's own None-branch."""
        from api.utils.prefilter_jobs import create_job, mark_completed, get_job

        job_id = await create_job(
            account_id="prefilter_roundtrip_test@example.com",
            source_filename="batch.csv",
            min_score=0.5, top_k=10, pharmacophore_dim_n=78.0,
            request_params={},
        )
        cleanup_job.append(job_id)

        await mark_completed(
            job_id,
            stats={"total_input": 1, "total_retained": 1, "mean_score": 1.0,
                   "p50_score": 1.0, "p90_score": 1.0, "p99_score": 1.0},
            results=[],
        )

        job = await get_job(job_id)
        assert job["integrity_receipt"] is None
