# -*- coding: utf-8 -*-
"""
Tests for api/utils/vqe_jobs.py — async job tracker for
engines/universal_vqe_engine.py's real ab initio VQE pipeline.

Same mocking pattern as tests/unit/test_synthesis_jobs.py /
test_screening_jobs.py's TestJobCrud.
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


class _FakePayload:
    def __init__(self, smiles="O", basis_set="sto-3g", qubit_ceiling=16,
                 max_iterations=100, callback_url=None):
        self.smiles = smiles
        self.basis_set = basis_set
        self.qubit_ceiling = qubit_ceiling
        self.max_iterations = max_iterations
        self.callback_url = callback_url

    def model_dump(self):
        return {
            "smiles": self.smiles, "basis_set": self.basis_set,
            "qubit_ceiling": self.qubit_ceiling, "max_iterations": self.max_iterations,
            "callback_url": self.callback_url,
        }


class TestCreateJob:
    @pytest.mark.asyncio
    async def test_inserts_and_returns_job_id(self):
        from api.utils import vqe_jobs

        session = _session_returning(MagicMock())
        with patch("api.utils.vqe_jobs.AsyncSessionLocal", return_value=session):
            job_id = await vqe_jobs.create_job("user@example.com", _FakePayload(smiles="CCO"))

        assert isinstance(job_id, str) and len(job_id) > 0
        params = session.execute.call_args[0][1]
        assert params["account_id"] == "user@example.com"
        assert params["smiles"] == "CCO"
        assert params["basis_set"] == "sto-3g"
        assert json.loads(params["params"])["smiles"] == "CCO"


class TestGetJob:
    @pytest.mark.asyncio
    async def test_not_found_returns_none(self):
        from api.utils import vqe_jobs

        result = MagicMock()
        result.fetchone.return_value = None
        session = _session_returning(result)
        with patch("api.utils.vqe_jobs.AsyncSessionLocal", return_value=session):
            job = await vqe_jobs.get_job("missing")
        assert job is None

    @pytest.mark.asyncio
    async def test_deserializes_json_fields(self):
        from api.utils import vqe_jobs

        row = {
            "id": "job-1", "account_id": "user@example.com", "status": "completed",
            "smiles": "O", "basis_set": "sto-3g", "n_qubits_used": 4,
            "ground_state_energy_hartree": -74.96, "exact_ground_state_energy_hartree": -74.96,
            "vqe_error_hartree": 0.0,
            "request_params": json.dumps({"smiles": "O"}),
            "result": json.dumps({"ground_state_energy_hartree": -74.96}),
            "error": None, "created_at": None, "started_at": None, "completed_at": None,
        }
        result = MagicMock()
        rec = MagicMock()
        rec._mapping = row
        result.fetchone.return_value = rec
        session = _session_returning(result)

        with patch("api.utils.vqe_jobs.AsyncSessionLocal", return_value=session):
            job = await vqe_jobs.get_job("job-1")

        assert job["smiles"] == "O"
        assert job["request_params"] == {"smiles": "O"}
        assert job["result"] == {"ground_state_energy_hartree": -74.96}


class TestListJobs:
    @pytest.mark.asyncio
    async def test_orders_newest_first_and_excludes_result_blob(self):
        from api.utils import vqe_jobs

        rows = [
            {"id": "job-2", "status": "completed", "smiles": "CCO", "basis_set": "sto-3g",
             "n_qubits_used": 8, "ground_state_energy_hartree": -150.0, "vqe_error_hartree": 0.0,
             "created_at": None, "started_at": None, "completed_at": None, "error": None},
            {"id": "job-1", "status": "queued", "smiles": "O", "basis_set": "sto-3g",
             "n_qubits_used": None, "ground_state_energy_hartree": None, "vqe_error_hartree": None,
             "created_at": None, "started_at": None, "completed_at": None, "error": None},
        ]
        result = MagicMock()
        result.fetchall.return_value = [MagicMock(_mapping=r) for r in rows]
        session = _session_returning(result)

        with patch("api.utils.vqe_jobs.AsyncSessionLocal", return_value=session):
            jobs = await vqe_jobs.list_jobs("user@example.com")

        assert len(jobs) == 2
        assert jobs[0]["job_id"] == "job-2"
        assert "result" not in jobs[0]


class TestMarkCompleted:
    @pytest.mark.asyncio
    async def test_writes_energy_fields_from_result_dict(self):
        from api.utils import vqe_jobs

        session = _session_returning(MagicMock())
        with patch("api.utils.vqe_jobs.AsyncSessionLocal", return_value=session):
            await vqe_jobs.mark_completed("job-1", {
                "n_qubits_used": 4,
                "ground_state_energy_hartree": -74.96,
                "exact_ground_state_energy_hartree": -74.96,
                "vqe_error_hartree": 0.0,
            })

        params = session.execute.call_args[0][1]
        assert params["n_qubits_used"] == 4
        assert params["ground_state_energy_hartree"] == -74.96
        assert params["vqe_error_hartree"] == 0.0


class TestRunVqeJob:
    @pytest.mark.asyncio
    async def test_marks_failed_on_universal_vqe_error(self):
        """UniversalVQEError (bad SMILES, unsupported element, etc.) is a
        4xx-shaped failure recorded on the job, not an unhandled exception."""
        from api.utils import vqe_jobs

        mark_running = AsyncMock()
        mark_failed = AsyncMock()
        mark_completed = AsyncMock()

        fake_engine = MagicMock()

        class _FakeError(ValueError):
            pass

        fake_engine.UniversalVQEError = _FakeError
        fake_engine.run_universal_vqe = MagicMock(side_effect=_FakeError("bad smiles"))

        with patch("api.utils.vqe_jobs.mark_running", mark_running), \
             patch("api.utils.vqe_jobs.mark_failed", mark_failed), \
             patch("api.utils.vqe_jobs.mark_completed", mark_completed), \
             patch.dict("sys.modules", {"engines.universal_vqe_engine": fake_engine}):
            await vqe_jobs.run_vqe_job("job-1", "user@example.com", _FakePayload(smiles="bad"))

        mark_running.assert_awaited_once_with("job-1")
        mark_failed.assert_awaited_once()
        assert "bad smiles" in mark_failed.call_args[0][1]
        mark_completed.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_marks_completed_with_receipt_on_success(self):
        from api.utils import vqe_jobs
        from dataclasses import dataclass, field
        from typing import List

        @dataclass
        class _FakeResult:
            smiles: str = "O"
            ground_state_energy_hartree: float = -74.96
            exact_ground_state_energy_hartree: float = -74.96
            vqe_error_hartree: float = 0.0
            methodology_notes: List[str] = field(default_factory=list)

        mark_running = AsyncMock()
        mark_failed = AsyncMock()
        mark_completed = AsyncMock()

        fake_engine = MagicMock()
        fake_engine.UniversalVQEError = ValueError
        fake_engine.run_universal_vqe = MagicMock(return_value=_FakeResult())

        with patch("api.utils.vqe_jobs.mark_running", mark_running), \
             patch("api.utils.vqe_jobs.mark_failed", mark_failed), \
             patch("api.utils.vqe_jobs.mark_completed", mark_completed), \
             patch.dict("sys.modules", {"engines.universal_vqe_engine": fake_engine}):
            await vqe_jobs.run_vqe_job("job-1", "user@example.com", _FakePayload(smiles="O"))

        mark_completed.assert_awaited_once()
        result_arg = mark_completed.call_args[0][1]
        assert result_arg["ground_state_energy_hartree"] == -74.96
        assert "reproducibility_receipt" in result_arg
        mark_failed.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_no_webhook_without_callback_url(self):
        """K-57: matches api/utils/screening_jobs.py's webhook pattern --
        no callback_url means no WebhookQueue call at all."""
        from api.utils import vqe_jobs
        from dataclasses import dataclass

        @dataclass
        class _FakeResult:
            smiles: str = "O"
            ground_state_energy_hartree: float = -74.96
            exact_ground_state_energy_hartree: float = -74.96
            vqe_error_hartree: float = 0.0
            converged: bool = True
            methodology_notes: list = None

        fake_engine = MagicMock()
        fake_engine.UniversalVQEError = ValueError
        fake_engine.run_universal_vqe = MagicMock(return_value=_FakeResult())

        with patch("api.utils.vqe_jobs.mark_running", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_failed", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_completed", AsyncMock()), \
             patch.dict("sys.modules", {"engines.universal_vqe_engine": fake_engine}), \
             patch("api.utils.webhook_queue.WebhookQueue") as mock_wq:
            await vqe_jobs.run_vqe_job(
                "job-1", "user@example.com", _FakePayload(smiles="O", callback_url=None))

        mock_wq.assert_not_called()

    @pytest.mark.asyncio
    async def test_callback_url_enqueues_webhook_on_success(self):
        from api.utils import vqe_jobs
        from dataclasses import dataclass

        @dataclass
        class _FakeResult:
            smiles: str = "O"
            ground_state_energy_hartree: float = -74.96
            exact_ground_state_energy_hartree: float = -74.9601
            vqe_error_hartree: float = 0.0001
            converged: bool = True
            methodology_notes: list = None

        fake_engine = MagicMock()
        fake_engine.UniversalVQEError = ValueError
        fake_engine.run_universal_vqe = MagicMock(return_value=_FakeResult())

        mock_queue_instance = MagicMock()
        with patch("api.utils.vqe_jobs.mark_running", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_failed", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_completed", AsyncMock()), \
             patch.dict("sys.modules", {"engines.universal_vqe_engine": fake_engine}), \
             patch("api.utils.webhook_queue.WebhookQueue", return_value=mock_queue_instance):
            await vqe_jobs.run_vqe_job(
                "job-1", "user@example.com",
                _FakePayload(smiles="O", callback_url="https://cb.example.com/hook"))

        mock_queue_instance.enqueue.assert_called_once()
        call_kwargs = mock_queue_instance.enqueue.call_args.kwargs
        assert call_kwargs["event_type"] == "pharma.vqe.universal.completed"
        assert call_kwargs["key_id"] == "user@example.com"
        assert call_kwargs["webhook_url"] == "https://cb.example.com/hook"
        assert call_kwargs["payload"]["job_id"] == "job-1"
        assert call_kwargs["payload"]["status"] == "completed"
        assert call_kwargs["payload"]["ground_state_energy_hartree"] == -74.96

    @pytest.mark.asyncio
    async def test_callback_url_enqueues_webhook_on_failure(self):
        """The caller is notified of a failed job too, not only success --
        matches screening_jobs.py's status field, which is always present
        in the webhook payload regardless of outcome."""
        from api.utils import vqe_jobs

        class _FakeError(ValueError):
            pass

        fake_engine = MagicMock()
        fake_engine.UniversalVQEError = _FakeError
        fake_engine.run_universal_vqe = MagicMock(side_effect=_FakeError("bad smiles"))

        mock_queue_instance = MagicMock()
        with patch("api.utils.vqe_jobs.mark_running", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_failed", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_completed", AsyncMock()), \
             patch.dict("sys.modules", {"engines.universal_vqe_engine": fake_engine}), \
             patch("api.utils.webhook_queue.WebhookQueue", return_value=mock_queue_instance):
            await vqe_jobs.run_vqe_job(
                "job-1", "user@example.com",
                _FakePayload(smiles="bad", callback_url="https://cb.example.com/hook"))

        mock_queue_instance.enqueue.assert_called_once()
        call_kwargs = mock_queue_instance.enqueue.call_args.kwargs
        assert call_kwargs["payload"]["status"] == "failed"
        assert call_kwargs["payload"]["ground_state_energy_hartree"] is None

    @pytest.mark.asyncio
    async def test_webhook_enqueue_failure_does_not_raise(self):
        """A broken webhook queue must not turn a completed job into an
        unhandled exception in the background task."""
        from api.utils import vqe_jobs
        from dataclasses import dataclass

        @dataclass
        class _FakeResult:
            smiles: str = "O"
            ground_state_energy_hartree: float = -74.96
            exact_ground_state_energy_hartree: float = -74.96
            vqe_error_hartree: float = 0.0
            converged: bool = True
            methodology_notes: list = None

        fake_engine = MagicMock()
        fake_engine.UniversalVQEError = ValueError
        fake_engine.run_universal_vqe = MagicMock(return_value=_FakeResult())

        with patch("api.utils.vqe_jobs.mark_running", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_failed", AsyncMock()), \
             patch("api.utils.vqe_jobs.mark_completed", AsyncMock()), \
             patch.dict("sys.modules", {"engines.universal_vqe_engine": fake_engine}), \
             patch("api.utils.webhook_queue.WebhookQueue", side_effect=RuntimeError("db locked")):
            await vqe_jobs.run_vqe_job(
                "job-1", "user@example.com",
                _FakePayload(smiles="O", callback_url="https://cb.example.com/hook"))
        # no exception raised -> test passes
