"""
A.B.S.O.L.U.T.E. Compute API Routes

Endpoints for quantum computation jobs:
- POST /api/v1/compute/jobs - Create new computation job
- GET /api/v1/compute/jobs - List user's jobs
- GET /api/v1/compute/jobs/{job_id} - Get job details
- POST /api/v1/compute/jobs/{job_id}/cancel - Cancel job
- GET /api/v1/compute/engines/status - Get engine status
- POST /api/v1/compute/benchmark - Run benchmark

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""

import time
import logging
from typing import Optional, List
from datetime import datetime, timezone
from uuid import uuid4
try:
    import psutil as _psutil
except ImportError:
    _psutil = None

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from kernel.engine_router import EngineRouter
from api.routes._engine_shared import (
    _amplitude,
    _check_license,
    ENGINE_CAPABILITIES,
    _get_wasm_engine,
    _get_rust_engine,
    get_engine_usage_snapshot,
)
from api.db.async_repo import AsyncComputeRepository
from api.middleware.jwt_auth import get_current_user_from_request

logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize engine router (singleton)
engine_router = EngineRouter()

# Initialize async PostgreSQL repository
repo = AsyncComputeRepository()


# ============================================================================
# Request/Response Models
# ============================================================================

class JobRequest(BaseModel):
    """Create computation job request"""
    problem_type: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Type of problem (optimization, chemistry, finance, etc.)"
    )
    qubit_count: int = Field(
        ...,
        gt=0,
        le=5_000_000_000,  # CRIT-202 FIX: Match WASM Log-Scalar max
        description="Number of qubits (1 to 5 billion)"
    )
    algorithm_params: dict = Field(
        default={},
        description="Algorithm-specific parameters"
    )
    performance_priority: str = Field(
        default="balanced",
        description="Priority: 'speed', 'accuracy', or 'balanced'"
    )
    target: float = Field(
        default=1.0,
        gt=0,
        le=1.0,
        description="Target probability (0 < target <= 1.0)"
    )

    @field_validator("problem_type")
    @classmethod
    def validate_problem_type(cls, v: str) -> str:
        allowed = [
            "optimization", "chemistry", "finance", "logistics",
            "defense", "pharma", "roi", "custom"
        ]
        if v.lower() not in allowed:
            raise ValueError(
                f"Недійсний problem_type. Допустимі: {allowed}"
            )
        return v.lower()

    @field_validator("performance_priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        allowed = ["speed", "accuracy", "balanced"]
        if v not in allowed:
            raise ValueError(
                f"Недійсний priority. Допустимі: {allowed}"
            )
        return v

    @field_validator("qubit_count")
    @classmethod
    def validate_qubit_range(cls, v: int) -> int:
        """CRIT-202 FIX: Validate qubit count is within engine capabilities."""
        if v > 5_000_000_000:
            raise ValueError(
                "qubit_count перевищує максимальне підтримуване значення (5 мільярдів). "
                "Для більших обчислень зверніться до підтримки."
            )
        return v

    @field_validator("algorithm_params")
    @classmethod
    def validate_algorithm_params(cls, v: dict) -> dict:
        """MED-209 FIX: Validate algorithm_params to prevent abuse."""
        # Limit number of keys
        if len(v) > 50:
            raise ValueError(
                "algorithm_params може мати не більше 50 ключів"
            )

        # Limit nesting depth (prevent dict bombs)
        def check_depth(obj, depth=0):
            if depth > 5:
                raise ValueError(
                    "Глибина вкладеності algorithm_params має бути ≤ 5 рівнів"
                )
            if isinstance(obj, dict):
                for val in obj.values():
                    check_depth(val, depth + 1)
            elif isinstance(obj, (list, tuple)):
                for item in obj:
                    check_depth(item, depth + 1)

        check_depth(v)

        # Limit string value lengths
        def check_strings(obj, path=""):
            if isinstance(obj, dict):
                for key, val in obj.items():
                    check_strings(val, f"{path}.{key}")
            elif isinstance(obj, str) and len(obj) > 1000:
                raise ValueError(
                    f"Рядкове значення algorithm_params{path} "
                    f"має бути ≤ 1000 символів (отримано {len(obj)})"
                )
            elif isinstance(obj, (list, tuple)):
                for i, item in enumerate(obj):
                    check_strings(item, f"{path}[{i}]")

        check_strings(v)

        return v


class JobResponse(BaseModel):
    """Job creation response"""
    job_id: str
    status: str
    engine_used: str
    qubit_count: int
    estimated_time_ms: float
    created_at: datetime


class JobStatus(BaseModel):
    """Job status response"""
    job_id: str
    status: str  # queued, running, completed, failed, cancelled
    problem_type: str
    qubit_count: int
    engine_used: Optional[str] = None
    progress: float = 0.0  # 0-100
    results: Optional[dict] = None
    execution_time_ms: Optional[float] = None
    ops_per_sec: Optional[float] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class EngineStatus(BaseModel):
    """Engine status response"""
    engine_name: str
    status: str  # online, offline, degraded
    qubit_range: str
    peak_ops_sec: int
    current_load: float  # 0-100
    description: str
    # Real-time usage since process start (28.08.2026) — what actually ran,
    # not just what the engine table claims exists. None until first call.
    calls_total: int = 0
    avg_duration_ms: Optional[float] = None
    last_used_seconds_ago: Optional[float] = None


class BenchmarkRequest(BaseModel):
    """Benchmark request"""
    qubit_count: int = Field(
        ...,
        gt=0,
        le=100_000,
        description="Number of qubits for benchmark"
    )
    iterations: int = Field(
        default=1000,
        gt=0,
        le=1_000_000,
        description="Number of iterations"
    )


class BenchmarkResponse(BaseModel):
    """Benchmark response"""
    engine_used: str
    qubit_count: int
    iterations: int
    total_time_ms: float
    ops_per_sec: float
    variance: float
    deterministic: bool


# ============================================================================
# Endpoints
# ============================================================================

@router.post(
    "/compute/jobs",
    response_model=JobResponse,
    summary="Create new computation job",
)
async def create_job(
    body: JobRequest,
    request: Request
) -> JobResponse:
    """
    Create new quantum computation job.

    **BUG #6 FIX:** Rate limited to prevent abuse.
    **License Check:** Validates tier vs qubit count.
    **Engine Routing:** Automatically selects optimal engine.
    """
    logger.info(f"[DEBUG] create_job called: qubits={body.qubit_count}")

    # Check license
    try:
        _check_license(request, body.qubit_count)
        logger.info("[DEBUG] License check passed")
    except HTTPException:
        logger.error("[DEBUG] License check failed")
        raise

    # Select engine
    logger.info("[DEBUG] Selecting engine...")
    selection = engine_router.select_engine(
        qubit_count=body.qubit_count,
        performance_priority=body.performance_priority
    )
    logger.info(f"[DEBUG] Engine selected: {selection.engine.value}")

    # Estimate execution time
    ops_per_sec = selection.expected_ops_per_sec
    estimated_ops = body.qubit_count * 10  # Rough estimate
    estimated_time_ms = (estimated_ops / ops_per_sec) * 1000
    logger.info(f"[DEBUG] Estimated time: {estimated_time_ms}ms")

    # Create job
    job_id = str(uuid4())
    job = {
        "job_id": job_id,
        "user_id": (
            request.state.user_id
            if hasattr(request.state, 'user_id')
            else "anonymous"
        ),
        "problem_type": body.problem_type,
        "qubit_count": body.qubit_count,
        "algorithm_params": body.algorithm_params,
        "target": body.target,
        "engine_used": selection.engine.value,
        "status": "queued",
        "progress": 0.0,
        "results": None,
        "execution_time_ms": None,
        "ops_per_sec": None,
        "error_message": None,
        "created_at": datetime.now(timezone.utc),
        "started_at": None,
        "completed_at": None,
    }

    # Extract user from JWT token
    try:
        user = await get_current_user_from_request(request)
        user_id = user.get("user_id", "anonymous")
    except Exception:
        user_id = "anonymous"

    # Create job in database (async)
    logger.info(f"[DEBUG] Creating job in DB: {job_id}")
    await repo.create_job(
        job_id=job_id,
        user_id=user_id,
        problem_type=body.problem_type,
        qubit_count=body.qubit_count,
        algorithm_params=body.algorithm_params,
        license_key=request.headers.get('X-License-Key', ''),
        engine_used=selection.engine.value,
        performance_priority=body.performance_priority
    )
    logger.info(f"[DEBUG] Job created in DB: {job_id}")

    logger.info(f"Job {job_id} created for user {user_id}")

    # Execute job: O(1) amplitude is fast enough for synchronous execution
    try:
        job["status"] = "running"
        job["started_at"] = datetime.now(timezone.utc)

        # Update job status to running in database
        await repo.update_job_status(
            job_id=job_id,
            status="running"
        )

        start_time = time.perf_counter()

        # Execute computation
        prob, x_amp, y_amp, engine_label = _amplitude(
            qubits=body.qubit_count,
            target=body.target
        )

        elapsed_ms = (
            time.perf_counter() - start_time
        ) * 1000
        ops_per_sec_actual = (
            body.qubit_count / (elapsed_ms / 1000)
            if elapsed_ms > 0
            else 0
        )

        job["status"] = "completed"
        job["progress"] = 100.0
        job["results"] = {
            "probability": prob,
            "x_amplitude": x_amp,
            "y_amplitude": y_amp,
        }
        job["execution_time_ms"] = elapsed_ms
        job["ops_per_sec"] = ops_per_sec_actual
        job["completed_at"] = datetime.now(timezone.utc)

        # Update job status to completed in database
        await repo.update_job_status(
            job_id=job_id,
            status="completed",
            progress=100,
            results=job["results"],
            execution_time_ms=elapsed_ms,
            ops_per_sec=ops_per_sec_actual
        )

        logger.info(
            f"Job {job_id} completed: {body.qubit_count} qubits "
            f"in {elapsed_ms:.2f}ms ({ops_per_sec_actual:.0f} ops/sec)"
        )

    except Exception as e:
        job["status"] = "failed"
        # SECURITY FIX: Generic error, log full details
        job["error_message"] = (
            "Computation failed. "
            "Please try again or contact support."
        )
        job["completed_at"] = datetime.now(timezone.utc)

        # Update job status to failed in database
        await repo.update_job_status(
            job_id=job_id,
            status="failed",
            # Generic message stored in DB
            error_message="Internal computation error"
        )

        logger.error(f"Job {job_id} failed: {e}", exc_info=True)

    return JobResponse(
        job_id=job_id,
        status=job["status"],
        engine_used=job["engine_used"],
        qubit_count=body.qubit_count,
        estimated_time_ms=estimated_time_ms,
        created_at=job["created_at"],
    )


@router.get(
    "/compute/jobs",
    response_model=List[JobStatus],
    summary="List user's computation jobs",
)
async def list_jobs(
    request: Request,
    limit: int = 50,
    offset: int = 0,
    status_filter: Optional[str] = None
) -> List[JobStatus]:
    """
    List computation jobs for authenticated user.

    **Filters:** queued, running, completed, failed, cancelled
    **Pagination:** limit (default 50), offset (default 0)
    """
    # Extract user from JWT token
    try:
        user = await get_current_user_from_request(request)
        user_id = user.get("user_id", "anonymous")
    except Exception:
        user_id = "anonymous"

    # Query jobs from database (async)
    jobs_data = await repo.list_jobs(
        user_id=user_id,
        limit=limit,
        offset=offset,
        status_filter=status_filter
    )

    # Convert to JobStatus
    return [
        JobStatus(
            job_id=job["id"],
            status=job["status"],
            problem_type=job["problem_type"],
            qubit_count=job["qubit_count"],
            engine_used=job["engine_used"],
            progress=job["progress"],
            results=job["results"],
            execution_time_ms=job["execution_time_ms"],
            ops_per_sec=job["ops_per_sec"],
            error_message=job["error_message"],
            created_at=datetime.fromisoformat(job["created_at"]),
            started_at=datetime.fromisoformat(
                job["started_at"]) if job.get("started_at") else None,
            completed_at=datetime.fromisoformat(
                job["completed_at"]) if job.get("completed_at") else None,
        )
        for job in jobs_data
    ]


@router.get(
    "/compute/jobs/{job_id}",
    response_model=JobStatus,
    summary="Get job details",
)
async def get_job(job_id: str) -> JobStatus:
    """
    Get detailed information about a specific job.
    """
    # Get job from database (async)
    job_data = await repo.get_job(job_id)

    if not job_data:
        raise HTTPException(
            status_code=404,
            detail=f"Завдання {job_id} не знайдено"
        )

    return JobStatus(
        job_id=job_data["id"],
        status=job_data["status"],
        problem_type=job_data["problem_type"],
        qubit_count=job_data["qubit_count"],
        engine_used=job_data["engine_used"],
        progress=job_data["progress"],
        results=job_data["results"],
        execution_time_ms=job_data["execution_time_ms"],
        ops_per_sec=job_data["ops_per_sec"],
        error_message=job_data["error_message"],
        created_at=datetime.fromisoformat(job_data["created_at"]),
        started_at=datetime.fromisoformat(
            job_data["started_at"]) if job_data.get("started_at") else None,
        completed_at=datetime.fromisoformat(
            job_data["completed_at"]) if job_data.get("completed_at") else None,
    )


@router.post(
    "/compute/jobs/{job_id}/cancel",
    summary="Cancel a running job",
)
async def cancel_job(job_id: str) -> dict:
    """
    Cancel a queued or running job.

    **Note:** Jobs already completed cannot be cancelled.
    """
    # Get job from database (async)
    job_data = await repo.get_job(job_id)

    if not job_data:
        raise HTTPException(
            status_code=404,
            detail=f"Завдання {job_id} не знайдено"
        )

    if job_data["status"] in ["completed", "failed", "cancelled"]:
        raise HTTPException(
            status_code=400,
            detail=f"Неможливо скасувати завдання зі статусом: {job_data['status']}"
        )

    # Cancel job in database (async)
    success = await repo.cancel_job(job_id)

    if not success:
        raise HTTPException(
            status_code=500,
            detail="Не вдалося скасувати завдання"
        )

    logger.info(f"Job {job_id} cancelled")

    return {
        "message": "Job cancelled successfully",
        "job_id": job_id,
        "status": "cancelled"
    }


# Last-known status per engine, for online<->offline transition detection
# (module-level, process-lifetime — same scope as _engine_usage_stats in
# api/routes/_engine_shared.py). Not thread-lock-protected: a lost update
# under a rare race just means a transition event is missed or duplicated
# once, never a crash or wrong computation result — acceptable for
# observability, unlike the circuit breaker itself.
_last_engine_status: dict = {}


def _track_engine_status_transition(engine: str, status: str) -> None:
    """Emit an architectural event + update the availability gauge only
    when `status` differs from what was last observed for this engine."""
    try:
        from api.utils.architectural_events import record_event
        from api.routes.prometheus_metrics import set_engine_availability

        online = status == "online"
        set_engine_availability(engine, online)

        prev = _last_engine_status.get(engine)
        _last_engine_status[engine] = status
        if prev is not None and prev != status:
            record_event(
                "engine_status_changed", engine,
                "warning" if not online else "info",
                f"Engine [{engine}] status changed: {prev} -> {status}",
                {"previous_status": prev, "new_status": status},
            )
    except Exception:
        pass


@router.get(
    "/compute/engines/status",
    response_model=List[EngineStatus],
    summary="Get status of all engines",
)
async def get_engines_status() -> List[EngineStatus]:
    """
    Get current status of all computation engines.

    Returns:
    - Engine name
    - Status (online, offline, degraded)
    - Qubit range
    - Peak performance
    - Current load
    - Real usage since process start: calls_total, avg_duration_ms,
      last_used_seconds_ago (empty until the engine has actually served
      a request — see api/routes/_engine_shared.py::_record_engine_usage)

    FIX (28.08.2026, partner request to always know which engine actually
    runs): rust_native status was previously hardcoded to "online"
    unconditionally — it never reflected reality. This machine has a live,
    documented case where that hardcoding was actively misleading: Windows
    Smart App Control silently blocks the unsigned omega_core_native.pyd
    (K-141, audit/findings/K.md), so every real request already falls back
    to WASM/Python while this endpoint kept claiming Rust was online. Now
    performs the same kind of live functional probe wasm_status already did.
    """
    # Check WASM engine status
    wasm_engine = _get_wasm_engine()
    wasm_status = "online" if wasm_engine and wasm_engine.simd_initialized else "offline"

    # Check Rust Native engine status — a real functional probe, not a
    # hardcoded assumption. qubits=1 is lru_cached so repeat health checks
    # are ~free once the engine is confirmed working; a blocked/missing
    # .pyd raises on every call (lru_cache does not cache exceptions).
    try:
        _get_rust_engine(1).run_batch([1.0])
        rust_status = "online"
    except Exception as e:
        logger.warning("Rust Native engine health probe failed: %s", e)
        rust_status = "offline"

    cpu_load = round(_psutil.cpu_percent(interval=0.1), 1) if _psutil else 0.0
    usage = get_engine_usage_snapshot()

    # Architectural events (28.08.2026, partner request): emit an event
    # only on an online<->offline TRANSITION, not on every poll of this
    # endpoint — a monitoring dashboard polling every few seconds would
    # otherwise flood the event store with "still online" noise.
    _track_engine_status_transition("rust_native", rust_status)
    _track_engine_status_transition("wasm_log_tensor", wasm_status)
    _track_engine_status_transition("wasm_unlimited_sovereign", wasm_status)
    _track_engine_status_transition("python_fallback", "online")

    def _usage_fields(label: str) -> dict:
        u = usage.get(label, {})
        return {
            "calls_total": u.get("calls_total", 0),
            "avg_duration_ms": u.get("avg_duration_ms"),
            "last_used_seconds_ago": u.get("last_used_seconds_ago"),
        }

    return [
        EngineStatus(
            engine_name="rust_native",
            status=rust_status,
            qubit_range=ENGINE_CAPABILITIES["rust_native"]["qubit_range"],
            peak_ops_sec=ENGINE_CAPABILITIES["rust_native"]["peak_ops_sec"],
            current_load=cpu_load,
            description=ENGINE_CAPABILITIES["rust_native"]["description"],
            **_usage_fields("rust_native"),
        ),
        EngineStatus(
            engine_name="wasm_log_tensor",
            status=wasm_status,
            qubit_range=ENGINE_CAPABILITIES["wasm_log_tensor"]["qubit_range"],
            peak_ops_sec=ENGINE_CAPABILITIES["wasm_log_tensor"]["peak_ops_sec"],
            current_load=cpu_load,
            description=ENGINE_CAPABILITIES["wasm_log_tensor"]["description"],
            **_usage_fields("wasm_log_tensor"),
        ),
        EngineStatus(
            engine_name="wasm_unlimited_sovereign",
            status=wasm_status,
            qubit_range=ENGINE_CAPABILITIES["wasm_unlimited_sovereign"]["qubit_range"],
            peak_ops_sec=ENGINE_CAPABILITIES["wasm_unlimited_sovereign"]["peak_ops_sec"],
            current_load=cpu_load,
            description=ENGINE_CAPABILITIES["wasm_unlimited_sovereign"]["description"],
            **_usage_fields("wasm_unlimited_sovereign"),
        ),
        EngineStatus(
            engine_name="python_fallback",
            status="online",  # always available, pure Python
            qubit_range=ENGINE_CAPABILITIES["python_fallback"]["qubit_range"],
            peak_ops_sec=ENGINE_CAPABILITIES["python_fallback"]["peak_ops_sec"],
            current_load=cpu_load,
            description=ENGINE_CAPABILITIES["python_fallback"]["description"],
            **_usage_fields("python_fallback"),
        ),
    ]


@router.post(
    "/compute/benchmark",
    response_model=BenchmarkResponse,
    summary="Run performance benchmark",
)
async def run_benchmark(body: BenchmarkRequest) -> BenchmarkResponse:
    """
    Run performance benchmark on appropriate engine.

    **Purpose:** Verify engine performance and O(1) determinism.
    **Output:** ops/sec, variance, deterministic flag.
    """
    # Select engine
    selection = engine_router.select_engine(
        qubit_count=body.qubit_count
    )

    # Run benchmark
    times = []
    results = []

    for _ in range(body.iterations):
        start_time = time.perf_counter()

        prob, x_amp, y_amp, engine_label = _amplitude(
            qubits=body.qubit_count,
            target=1.0
        )

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        times.append(elapsed_ms)
        results.append(prob)

    # Calculate metrics
    total_time_ms = sum(times)
    avg_time_ms = total_time_ms / body.iterations
    ops_per_sec = body.iterations / \
        (total_time_ms / 1000) if total_time_ms > 0 else 0

    # Calculate variance (should be 0.0 for O(1) deterministic)
    mean_prob = sum(results) / len(results)
    variance = sum((p - mean_prob) ** 2 for p in results) / len(results)

    logger.info(
        f"Benchmark completed: {body.qubit_count} qubits, "
        f"{body.iterations} iterations, {ops_per_sec:.0f} ops/sec, "
        f"variance={variance:.10f}"
    )

    return BenchmarkResponse(
        engine_used=selection.engine.value,
        qubit_count=body.qubit_count,
        iterations=body.iterations,
        total_time_ms=total_time_ms,
        ops_per_sec=ops_per_sec,
        variance=variance,
        deterministic=(variance < 1e-15),  # Effectively zero
    )
