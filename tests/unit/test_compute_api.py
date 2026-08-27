# -*- coding: utf-8 -*-
"""
Tests for compute API — job creation, listing, status, cancellation, engine status.

Covers:
- user_id extracted from JWT (not request.state)
- job results persisted to DB after execution
- list_jobs returns correct user's jobs
- cancel job lifecycle
- engine status endpoint
- benchmark endpoint
- Pydantic model validation

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import sqlite3
import time
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_compute_db(tmp_path, monkeypatch):
    """Patch DATA_DIR to a temp dir so compute_db uses isolated storage."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    # Patch ENABLE_LICENSE_VALIDATION to false so tests skip license check
    monkeypatch.setenv("ENABLE_LICENSE_VALIDATION", "false")
    return tmp_path


@pytest.fixture
def mock_jwt_user():
    """Standard authenticated user returned by get_current_user_from_request."""
    return {"user_id": "alice@test.com", "role": "user"}


@pytest.fixture
def mock_request(mock_jwt_user):
    """FastAPI request mock with authorization header."""
    req = MagicMock()
    req.headers = {"X-License-Key": "TEST-KEY-001",
                   "Authorization": "Bearer faketoken"}
    req.state = MagicMock()
    return req


# ── Test create_job ───────────────────────────────────────────────────────────

class TestCreateJob:
    """Tests for POST /api/v1/compute/jobs"""

    @pytest.mark.asyncio
    async def test_user_id_from_jwt_not_state(self, tmp_compute_db, mock_request):
        """Bug #1 fix: user_id must come from JWT, not request.state."""
        from api.routes.compute import create_job, JobRequest

        mock_user = {"user_id": "alice@test.com", "role": "user"}
        body = JobRequest(
            problem_type="optimization",
            qubit_count=500,
            algorithm_params={},
        )

        with patch("api.routes.compute.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)), \
                patch("api.routes.compute._check_license"), \
                patch("api.routes.compute.engine_router") as mock_router, \
                patch("api.routes.compute.repo") as mock_repo:

            mock_engine = MagicMock()
            mock_engine.engine.value = "rust_native"
            mock_engine.expected_ops_per_sec = 100_000_000
            mock_router.select_engine.return_value = mock_engine
            mock_repo.create_job = AsyncMock(return_value=True)
            mock_repo.update_job_status = AsyncMock(return_value=True)

            with patch("api.routes.compute._amplitude",
                       return_value=(0.75, 0.866, 0.5, "rust_native")):
                result = await create_job(body=body, request=mock_request)

            # Verify create_job was called with correct user_id from JWT
            mock_repo.create_job.assert_called_once()
            call_kwargs = mock_repo.create_job.call_args.kwargs
            assert call_kwargs.get("user_id") == "alice@test.com"

    @pytest.mark.asyncio
    async def test_anonymous_fallback_when_no_jwt(self, tmp_compute_db, mock_request):
        """When JWT extraction fails, user_id falls back to 'anonymous'."""
        from api.routes.compute import create_job, JobRequest

        body = JobRequest(problem_type="optimization", qubit_count=100)

        with patch("api.routes.compute.get_current_user_from_request",
                   side_effect=Exception("No token")), \
                patch("api.routes.compute._check_license"), \
                patch("api.routes.compute.engine_router") as mock_router, \
                patch("api.routes.compute.repo") as mock_repo:

            mock_engine = MagicMock()
            mock_engine.engine.value = "rust_native"
            mock_engine.expected_ops_per_sec = 100_000_000
            mock_router.select_engine.return_value = mock_engine
            mock_repo.create_job = AsyncMock(return_value=True)
            mock_repo.update_job_status = AsyncMock(return_value=True)

            with patch("api.routes.compute._amplitude",
                       return_value=(0.75, 0.866, 0.5, "rust_native")):
                result = await create_job(body=body, request=mock_request)

            call_kwargs = mock_repo.create_job.call_args.kwargs
            assert call_kwargs.get("user_id") == "anonymous"

    @pytest.mark.asyncio
    async def test_results_persisted_to_db(self, tmp_compute_db, mock_request):
        """Bug #2 fix: results must be saved to DB via update_job_status."""
        from api.routes.compute import create_job, JobRequest

        mock_user = {"user_id": "alice@test.com", "role": "user"}
        body = JobRequest(problem_type="finance", qubit_count=1000)

        with patch("api.routes.compute.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)), \
                patch("api.routes.compute._check_license"), \
                patch("api.routes.compute.engine_router") as mock_router, \
                patch("api.routes.compute.repo") as mock_repo:

            mock_engine = MagicMock()
            mock_engine.engine.value = "rust_native"
            mock_engine.expected_ops_per_sec = 174_000_000
            mock_router.select_engine.return_value = mock_engine
            mock_repo.create_job = AsyncMock(return_value=True)
            mock_repo.update_job_status = AsyncMock(return_value=True)

            with patch("api.routes.compute._amplitude",
                       return_value=(0.9, 0.95, 0.31, "rust_native")):
                result = await create_job(body=body, request=mock_request)

            # Must have called update_job_status at least twice:
            # once for "running", once for "completed"
            assert mock_repo.update_job_status.call_count >= 2

            # The final call must have status="completed" with results
            final_call = mock_repo.update_job_status.call_args_list[-1]
            kwargs = final_call.kwargs if final_call.kwargs else {}
            args = final_call.args if final_call.args else []

            # Check status is 'completed' (positional arg 1 or kwarg)
            status_value = kwargs.get("status") or (
                args[1] if len(args) > 1 else None)
            assert status_value == "completed"

    @pytest.mark.asyncio
    async def test_failed_job_persisted(self, tmp_compute_db, mock_request):
        """When computation fails, status='failed' is persisted."""
        from api.routes.compute import create_job, JobRequest

        mock_user = {"user_id": "alice@test.com", "role": "user"}
        body = JobRequest(problem_type="chemistry", qubit_count=500)

        with patch("api.routes.compute.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)), \
                patch("api.routes.compute._check_license"), \
                patch("api.routes.compute.engine_router") as mock_router, \
                patch("api.routes.compute.repo") as mock_repo:

            mock_engine = MagicMock()
            mock_engine.engine.value = "rust_native"
            mock_engine.expected_ops_per_sec = 100_000_000
            mock_router.select_engine.return_value = mock_engine
            mock_repo.create_job = AsyncMock(return_value=True)
            mock_repo.update_job_status = AsyncMock(return_value=True)

            with patch("api.routes.compute._amplitude",
                       side_effect=RuntimeError("engine failure")):
                result = await create_job(body=body, request=mock_request)

            assert result.status == "failed"

            # Verify final status persisted as "failed"
            final_call = mock_repo.update_job_status.call_args_list[-1]
            kwargs = final_call.kwargs if final_call.kwargs else {}
            args = final_call.args if final_call.args else []
            status_value = kwargs.get("status") or (
                args[1] if len(args) > 1 else None)
            assert status_value == "failed"

    @pytest.mark.asyncio
    async def test_returns_job_response(self, tmp_compute_db, mock_request):
        """create_job returns a valid JobResponse with all required fields."""
        from api.routes.compute import create_job, JobRequest, JobResponse

        mock_user = {"user_id": "alice@test.com", "role": "user"}
        body = JobRequest(problem_type="logistics", qubit_count=512)

        with patch("api.routes.compute.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)), \
                patch("api.routes.compute._check_license"), \
                patch("api.routes.compute.engine_router") as mock_router, \
                patch("api.routes.compute.repo") as mock_repo:

            mock_engine = MagicMock()
            mock_engine.engine.value = "rust_native"
            mock_engine.expected_ops_per_sec = 100_000_000
            mock_router.select_engine.return_value = mock_engine
            mock_repo.create_job = AsyncMock(return_value=True)
            mock_repo.update_job_status = AsyncMock(return_value=True)

            with patch("api.routes.compute._amplitude",
                       return_value=(0.8, 0.89, 0.45, "rust_native")):
                result = await create_job(body=body, request=mock_request)

        assert isinstance(result, JobResponse)
        assert result.job_id  # non-empty UUID
        assert result.status in ("completed", "failed")
        assert result.qubit_count == 512
        assert result.engine_used == "rust_native"


# ── Test list_jobs ────────────────────────────────────────────────────────────

class TestListJobs:
    """Tests for GET /api/v1/compute/jobs"""

    @pytest.mark.asyncio
    async def test_list_jobs_uses_jwt_user_id(self, tmp_compute_db, mock_request):
        """list_jobs must query by user_id from JWT, not request.state."""
        from api.routes.compute import list_jobs

        mock_user = {"user_id": "alice@test.com", "role": "user"}

        with patch("api.routes.compute.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)), \
                patch("api.routes.compute.repo") as mock_repo:

            mock_repo.list_jobs = AsyncMock(return_value=[])

            await list_jobs(
                request=mock_request,
                limit=50,
                offset=0,
                status_filter=None
            )

            mock_repo.list_jobs.assert_called_once()
            call_kwargs = mock_repo.list_jobs.call_args.kwargs
            assert call_kwargs.get("user_id") == "alice@test.com"

    @pytest.mark.asyncio
    async def test_list_jobs_returns_empty_for_new_user(self, tmp_compute_db, mock_request):
        from api.routes.compute import list_jobs
        mock_user = {"user_id": "newuser@test.com", "role": "user"}

        with patch("api.routes.compute.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)), \
                patch("api.routes.compute.repo") as mock_repo:

            mock_repo.list_jobs = AsyncMock(return_value=[])
            result = await list_jobs(
                request=mock_request, limit=50, offset=0, status_filter=None
            )
            assert result == []

    @pytest.mark.asyncio
    async def test_list_jobs_pagination(self, tmp_compute_db, mock_request):
        """limit and offset are passed through correctly."""
        from api.routes.compute import list_jobs

        mock_user = {"user_id": "alice@test.com", "role": "user"}

        with patch("api.routes.compute.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)), \
                patch("api.routes.compute.repo") as mock_repo:

            mock_repo.list_jobs = AsyncMock(return_value=[])
            await list_jobs(
                request=mock_request, limit=10, offset=20, status_filter=None
            )
            call_kwargs = mock_repo.list_jobs.call_args.kwargs
            assert call_kwargs.get("limit") == 10
            assert call_kwargs.get("offset") == 20


# ── Test get_job ──────────────────────────────────────────────────────────────

class TestGetJob:
    """Tests for GET /api/v1/compute/jobs/{job_id}"""

    @pytest.mark.asyncio
    async def test_get_existing_job(self):
        from api.routes.compute import get_job

        mock_job = {
            "id": "test-uuid-123",
            "status": "completed",
            "problem_type": "finance",
            "qubit_count": 1000,
            "engine_used": "rust_native",
            "progress": 100,
            "results": {"probability": 0.9},
            "execution_time_ms": 5.2,
            "ops_per_sec": 192_307_692.0,
            "error_message": None,
            "created_at": "2026-04-19T10:00:00",
            "started_at": "2026-04-19T10:00:00",
            "completed_at": "2026-04-19T10:00:00",
        }

        with patch("api.routes.compute.repo") as mock_repo:
            mock_repo.get_job = AsyncMock(return_value=mock_job)
            result = await get_job("test-uuid-123")

        assert result.job_id == "test-uuid-123"
        assert result.status == "completed"
        assert result.results == {"probability": 0.9}

    @pytest.mark.asyncio
    async def test_get_missing_job_raises_404(self):
        from api.routes.compute import get_job
        from fastapi import HTTPException

        with patch("api.routes.compute.repo") as mock_repo:
            mock_repo.get_job = AsyncMock(return_value=None)
            with pytest.raises(HTTPException) as exc_info:
                await get_job("nonexistent-id")
            assert exc_info.value.status_code == 404


# ── Test cancel_job ───────────────────────────────────────────────────────────

class TestCancelJob:
    """Tests for POST /api/v1/compute/jobs/{job_id}/cancel"""

    @pytest.mark.asyncio
    async def test_cancel_queued_job(self):
        from api.routes.compute import cancel_job

        mock_job = {
            "id": "test-uuid-cancel",
            "status": "queued",
            "problem_type": "optimization",
            "qubit_count": 500,
        }

        with patch("api.routes.compute.repo") as mock_repo:
            mock_repo.get_job = AsyncMock(return_value=mock_job)
            mock_repo.cancel_job = AsyncMock(return_value=True)
            result = await cancel_job("test-uuid-cancel")

        assert result["status"] == "cancelled"
        mock_repo.cancel_job.assert_called_once_with("test-uuid-cancel")

    @pytest.mark.asyncio
    async def test_cancel_completed_job_raises_400(self):
        from api.routes.compute import cancel_job
        from fastapi import HTTPException

        mock_job = {
            "id": "done-job",
            "status": "completed",
            "problem_type": "finance",
            "qubit_count": 1000,
        }

        with patch("api.routes.compute.repo") as mock_repo:
            mock_repo.get_job = AsyncMock(return_value=mock_job)
            with pytest.raises(HTTPException) as exc_info:
                await cancel_job("done-job")
            assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    async def test_cancel_missing_job_raises_404(self):
        from api.routes.compute import cancel_job
        from fastapi import HTTPException

        with patch("api.routes.compute.repo") as mock_repo:
            mock_repo.get_job = AsyncMock(return_value=None)
            with pytest.raises(HTTPException) as exc_info:
                await cancel_job("missing-job")
            assert exc_info.value.status_code == 404


# ── Test engine status ────────────────────────────────────────────────────────

class TestEngineStatus:
    """Tests for GET /api/v1/compute/engines/status"""

    @pytest.mark.asyncio
    async def test_returns_four_engines(self):
        """FIX (28.08.2026): now includes python_fallback alongside rust_native/
        wasm_log_tensor/wasm_unlimited_sovereign — the partner explicitly asked
        to always be able to see when the Python fallback is the one running,
        not just the two hardware engines."""
        from api.routes.compute import get_engines_status

        with patch("api.routes.compute._get_wasm_engine") as mock_wasm, \
             patch("api.routes.compute._get_rust_engine") as mock_rust:
            mock_wasm.return_value = MagicMock(simd_initialized=True)
            mock_rust.return_value = MagicMock(run_batch=MagicMock(return_value=([1.0], [0.0], [1.0])))
            result = await get_engines_status()

        assert len(result) == 4

    @pytest.mark.asyncio
    async def test_engine_names_correct(self):
        from api.routes.compute import get_engines_status

        with patch("api.routes.compute._get_wasm_engine") as mock_wasm, \
             patch("api.routes.compute._get_rust_engine") as mock_rust:
            mock_wasm.return_value = MagicMock(simd_initialized=True)
            mock_rust.return_value = MagicMock(run_batch=MagicMock(return_value=([1.0], [0.0], [1.0])))
            result = await get_engines_status()

        names = {e.engine_name for e in result}
        assert "rust_native" in names
        assert "wasm_log_tensor" in names
        assert "wasm_unlimited_sovereign" in names
        assert "python_fallback" in names

    @pytest.mark.asyncio
    async def test_rust_online_when_probe_succeeds(self):
        """FIX (28.08.2026): status was previously hardcoded "online"
        unconditionally, regardless of whether the Rust engine could actually
        be reached — live-confirmed misleading on this machine, where Windows
        Smart App Control silently blocks the unsigned omega_core_native.pyd
        (K-141, audit/findings/K.md) while this endpoint kept claiming Rust
        was online. Now a real functional probe: online only when it
        actually succeeds."""
        from api.routes.compute import get_engines_status

        with patch("api.routes.compute._get_wasm_engine") as mock_wasm, \
             patch("api.routes.compute._get_rust_engine") as mock_rust:
            mock_wasm.return_value = None  # WASM unavailable
            mock_rust.return_value = MagicMock(run_batch=MagicMock(return_value=([1.0], [0.0], [1.0])))
            result = await get_engines_status()

        rust = next(e for e in result if e.engine_name == "rust_native")
        assert rust.status == "online"

    @pytest.mark.asyncio
    async def test_rust_offline_when_probe_fails(self):
        """The case the old hardcoded "online" could never express: a real
        probe failure (blocked/missing .pyd) must report offline."""
        from api.routes.compute import get_engines_status

        with patch("api.routes.compute._get_wasm_engine") as mock_wasm, \
             patch("api.routes.compute._get_rust_engine") as mock_rust:
            mock_wasm.return_value = MagicMock(simd_initialized=True)
            mock_rust.side_effect = RuntimeError("Application Control policy blocked this file")
            result = await get_engines_status()

        rust = next(e for e in result if e.engine_name == "rust_native")
        assert rust.status == "offline"

    @pytest.mark.asyncio
    async def test_wasm_offline_when_unavailable(self):
        from api.routes.compute import get_engines_status

        with patch("api.routes.compute._get_wasm_engine") as mock_wasm, \
             patch("api.routes.compute._get_rust_engine") as mock_rust:
            mock_wasm.return_value = None
            mock_rust.return_value = MagicMock(run_batch=MagicMock(return_value=([1.0], [0.0], [1.0])))
            result = await get_engines_status()

        wasm = next(e for e in result if e.engine_name == "wasm_log_tensor")
        assert wasm.status == "offline"

    @pytest.mark.asyncio
    async def test_usage_fields_populated_after_amplitude_call(self):
        """New (28.08.2026): calls_total/avg_duration_ms/last_used_seconds_ago
        reflect real _amplitude() calls via the shared usage tracker."""
        from api.routes.compute import get_engines_status
        from api.routes import _engine_shared

        with _engine_shared._engine_usage_lock:
            _engine_shared._engine_usage_stats.clear()

        with patch("api.routes.compute._get_wasm_engine") as mock_wasm, \
             patch("api.routes.compute._get_rust_engine") as mock_rust, \
             patch("api.routes._engine_shared._get_rust_engine") as mock_rust_core:
            mock_wasm.return_value = None
            mock_rust.return_value = MagicMock(run_batch=MagicMock(return_value=([1.0], [0.0], [1.0])))
            # _amplitude_core() (the actual dispatch _amplitude() wraps) has its
            # own _get_rust_engine reference — must be mocked separately from
            # compute.py's live-probe import.
            mock_rust_core.return_value = MagicMock(run_batch=MagicMock(return_value=([1.0], [0.0], [1.0])))
            # A real amplitude call through the tracked wrapper
            _engine_shared._amplitude(1)
            result = await get_engines_status()

        rust = next(e for e in result if e.engine_name == "rust_native")
        assert rust.calls_total >= 1
        assert rust.avg_duration_ms is not None
        assert rust.last_used_seconds_ago is not None


# ── Test benchmark ────────────────────────────────────────────────────────────

class TestBenchmark:
    """Tests for POST /api/v1/compute/benchmark"""

    @pytest.mark.asyncio
    async def test_benchmark_returns_response(self):
        from api.routes.compute import run_benchmark, BenchmarkRequest

        body = BenchmarkRequest(qubit_count=1000, iterations=10)

        with patch("api.routes.compute.engine_router") as mock_router, \
            patch("api.routes.compute._amplitude",
                  return_value=(0.75, 0.866, 0.5, "rust_native")):
            mock_engine = MagicMock()
            mock_engine.engine.value = "rust_native"
            mock_router.select_engine.return_value = mock_engine

            result = await run_benchmark(body)

        assert result.iterations == 10
        assert result.qubit_count == 1000
        assert result.ops_per_sec >= 0
        assert result.variance >= 0

    @pytest.mark.asyncio
    async def test_benchmark_deterministic_flag(self):
        """O(1) determinism: variance < 1e-15 → deterministic=True."""
        from api.routes.compute import run_benchmark, BenchmarkRequest

        body = BenchmarkRequest(qubit_count=500, iterations=5)

        with patch("api.routes.compute.engine_router") as mock_router, \
            patch("api.routes.compute._amplitude",
                  return_value=(0.75, 0.866, 0.5, "rust_native")):
            mock_engine = MagicMock()
            mock_engine.engine.value = "rust_native"
            mock_router.select_engine.return_value = mock_engine

            result = await run_benchmark(body)

        # Same inputs always produce same outputs → deterministic
        assert result.deterministic is True
        assert result.variance == 0.0


# ── Test Pydantic models ──────────────────────────────────────────────────────

class TestPydanticModels:
    """Test request/response model validation."""

    def test_job_request_valid(self):
        from api.routes.compute import JobRequest
        j = JobRequest(problem_type="optimization", qubit_count=1000)
        assert j.problem_type == "optimization"
        assert j.qubit_count == 1000
        assert j.performance_priority == "balanced"
        assert j.target == 1.0

    def test_job_request_problem_type_normalised(self):
        from api.routes.compute import JobRequest
        j = JobRequest(problem_type="FINANCE", qubit_count=100)
        assert j.problem_type == "finance"

    def test_job_request_invalid_problem_type(self):
        from api.routes.compute import JobRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            JobRequest(problem_type="unknown_type", qubit_count=100)

    def test_job_request_invalid_priority(self):
        from api.routes.compute import JobRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            JobRequest(problem_type="optimization", qubit_count=100,
                       performance_priority="ultra")

    def test_job_request_zero_qubits_rejected(self):
        from api.routes.compute import JobRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            JobRequest(problem_type="optimization", qubit_count=0)

    def test_benchmark_request_valid(self):
        from api.routes.compute import BenchmarkRequest
        b = BenchmarkRequest(qubit_count=1000, iterations=100)
        assert b.qubit_count == 1000
        assert b.iterations == 100

    def test_benchmark_request_defaults(self):
        from api.routes.compute import BenchmarkRequest
        b = BenchmarkRequest(qubit_count=500)
        assert b.iterations == 1000
