# -*- coding: utf-8 -*-
"""
Tests for api/utils/synthesis_jobs.py — job tracker for the
synthesis_executor worklist stub.

Same mocking pattern as tests/unit/test_screening_jobs.py's TestJobCrud.
"""
import os
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def _session_returning(result):
    session = AsyncMock()
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


class TestCreateJob:
    @pytest.mark.asyncio
    async def test_inserts_and_returns_job_id(self):
        from api.utils import synthesis_jobs

        session = _session_returning(MagicMock())
        with patch("api.utils.synthesis_jobs.AsyncSessionLocal", return_value=session):
            job_id = await synthesis_jobs.create_job(
                account_id="user@example.com",
                provider="strateos",
                status="not_configured",
                worklist_rows=[{"sample_id": "w0", "smiles": "CCO"}],
                n_entries=1,
                n_skipped_no_smiles=0,
                provider_configured=False,
                reproducibility_receipt={"receipt_hash": "abc123"},
                callback_url=None,
            )

        assert isinstance(job_id, str) and len(job_id) > 0
        params = session.execute.call_args[0][1]
        assert params["account_id"] == "user@example.com"
        assert params["provider"] == "strateos"
        assert params["status"] == "not_configured"
        assert params["provider_configured"] is False
        assert json.loads(params["worklist"]) == [{"sample_id": "w0", "smiles": "CCO"}]


class TestGetJob:
    @pytest.mark.asyncio
    async def test_not_found_returns_none(self):
        from api.utils import synthesis_jobs

        result = MagicMock()
        result.fetchone.return_value = None
        session = _session_returning(result)
        with patch("api.utils.synthesis_jobs.AsyncSessionLocal", return_value=session):
            job = await synthesis_jobs.get_job("missing", "user@example.com")
        assert job is None

    @pytest.mark.asyncio
    async def test_deserializes_json_fields(self):
        from api.utils import synthesis_jobs

        row = {
            "id": "job-1", "account_id": "user@example.com", "provider": "emerald",
            "status": "not_configured",
            "worklist": json.dumps([{"sample_id": "w0", "smiles": "CCO"}]),
            "n_entries": 1, "n_skipped_no_smiles": 0, "provider_configured": False,
            "reproducibility_receipt": json.dumps({"receipt_hash": "abc123"}),
            "callback_url": None, "created_at": None, "updated_at": None,
        }
        result = MagicMock()
        rec = MagicMock()
        rec._mapping = row
        result.fetchone.return_value = rec
        session = _session_returning(result)

        with patch("api.utils.synthesis_jobs.AsyncSessionLocal", return_value=session):
            job = await synthesis_jobs.get_job("job-1", "user@example.com")

        assert job["provider"] == "emerald"
        assert job["worklist"] == [{"sample_id": "w0", "smiles": "CCO"}]
        assert job["reproducibility_receipt"] == {"receipt_hash": "abc123"}
        assert job["provider_configured"] is False

    @pytest.mark.asyncio
    async def test_scoped_to_account_id(self):
        """Owner-scoped lookup -- account_id is a WHERE clause param, not
        just a display field (same IDOR discipline as compound_library)."""
        from api.utils import synthesis_jobs

        result = MagicMock()
        result.fetchone.return_value = None
        session = _session_returning(result)
        with patch("api.utils.synthesis_jobs.AsyncSessionLocal", return_value=session):
            await synthesis_jobs.get_job("job-1", "attacker@example.com")

        params = session.execute.call_args[0][1]
        assert params["account_id"] == "attacker@example.com"
        assert params["id"] == "job-1"


class TestListJobs:
    @pytest.mark.asyncio
    async def test_orders_newest_first_and_excludes_worklist_blob(self):
        from api.utils import synthesis_jobs

        rows = [
            {"id": "job-2", "provider": "strateos", "status": "not_configured",
             "n_entries": 3, "n_skipped_no_smiles": 0, "provider_configured": False,
             "created_at": None},
            {"id": "job-1", "provider": "emerald", "status": "not_configured",
             "n_entries": 1, "n_skipped_no_smiles": 1, "provider_configured": False,
             "created_at": None},
        ]
        result = MagicMock()
        result.fetchall.return_value = [MagicMock(_mapping=r) for r in rows]
        session = _session_returning(result)

        with patch("api.utils.synthesis_jobs.AsyncSessionLocal", return_value=session):
            jobs = await synthesis_jobs.list_jobs("user@example.com")

        assert len(jobs) == 2
        assert jobs[0]["job_id"] == "job-2"
        assert "worklist" not in jobs[0]
