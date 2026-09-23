"""
Batch Processing API Endpoint

Purpose: High-volume batch operations for enterprise workloads
Use Case: Process thousands of optimizations in single request
Performance: Parallel execution, progress tracking

SECURITY FIXES (April 14, 2026):
- FIX #6: Added batch size limit (10,000 items max) to prevent DoS
- FIX #3: Added input validation for qubit_count
- FIX #10: Improved error handling with logging
- KERNEL INTEGRATION: Full license validation

Author: Inventor Mironov Mykhailo Viktorovych
"""

import hashlib
import time
import asyncio
import logging
from typing import List, Tuple
from fastapi import (
    APIRouter, HTTPException, Request
)
from pydantic import BaseModel, Field, field_validator

# CRITICAL FIX (NEW-P0): Use centralized engine routing with caching
# Previously used standalone AmplitudeEngine (no caching, Python only)
# Now uses _engine_shared._amplitude() for:
# - Rust Native engine (271M ops/sec) for qubits ≤ 1,023
# - WASM Log-Scalar (2.2M ops/sec) for qubits ≤ 5B
# - WASM Unlimited Sovereign for qubits > 5B
# - LRU cache for Rust engines (max 256 instances)
# - Singleton for WASM engine (initialized once)
from api.routes._engine_shared import _amplitude

logger = logging.getLogger(__name__)

router = APIRouter()

# License tier qubit limits
LICENSE_QUBIT_LIMITS = {
    "free":         100,
    "starter":      20_000,
    "professional": 200_000,
    "enterprise":   1_000_000,
    "unlimited":    5_000_000_000,
}

# SECURITY FIX #6: Batch size limits
MAX_BATCH_SIZE = 10_000  # Maximum 10,000 items per batch
MIN_BATCH_SIZE = 1  # Minimum 1 item


class BatchItem(BaseModel):
    """Single batch optimization item"""
    engine: str = "general"
    qubit_count: int = Field(
        256,
        ge=1,
        le=1_020,
        description="Number of qubits (1 to 1020, Rust Native max speed)"
    )


class BatchRequest(BaseModel):
    """Batch optimization request"""
    items: List[BatchItem]
    parallel: bool = True

    @field_validator('items')
    @classmethod
    def validate_batch_size(cls, v):
        """SECURITY FIX #6: Validate batch size limits"""
        if len(v) > MAX_BATCH_SIZE:
            raise ValueError(
                f"Розмір пакета {len(v)} перевищує максимальний ліміт {MAX_BATCH_SIZE}. "
                f"Розділіть на менші пакети."
            )
        if len(v) < MIN_BATCH_SIZE:
            raise ValueError(
                f"Пакет має містити щонайменше {MIN_BATCH_SIZE} елемент"
            )
        return v


class BatchResult(BaseModel):
    """Single batch result"""
    index: int
    status: str
    result: float
    computation_time: float


class BatchResponse(BaseModel):
    """Batch optimization response"""
    status: str
    total_items: int
    successful: int
    failed: int
    results: List[BatchResult]
    total_time: float
    avg_time_per_item: float


@router.post("/batch", response_model=BatchResponse)
async def run_batch_optimization(
    request: Request,
    batch_request: BatchRequest
):
    """
    Execute batch optimization operations

    Processes multiple optimization requests in parallel
    for high-throughput enterprise workloads.

    KERNEL INTEGRATION: Full license validation via middleware

    Args:
        request: FastAPI request object (contains license info)
        batch_request: Batch request with multiple items

    Returns:
        BatchResponse with all results
    """
    start_time = time.perf_counter()

    # KERNEL INTEGRATION: Verify license exists
    license_info = getattr(request.state, 'license', None)
    if not license_info:
        raise HTTPException(
            status_code=401,
            detail=(
                "Потрібна перевірка ліцензії. "
                "Надайте дійсний ліцензійний ключ."
            )
        )

    license_tier = license_info.get('tier', 'starter')
    license_key = getattr(request.state, 'license_key', 'unknown')
    max_qubits = LICENSE_QUBIT_LIMITS.get(license_tier, 1_023)


    license_key_hash = hashlib.sha256(license_key.encode()).hexdigest()[:8]
    logger.info(
        f"Batch request: license_hash={license_key_hash}, "
        f"tier={license_tier}, items={len(batch_request.items)}"
    )

    # Validate all items against license tier
    for idx, item in enumerate(batch_request.items):
        if item.qubit_count > max_qubits:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Елемент {idx}: кількість кубітів {item.qubit_count} перевищує "
                    f"ліміт тарифу {license_tier} у {max_qubits}"
                )
            )

    results = []
    successful = 0
    failed = 0

    if batch_request.parallel:
        # Parallel execution with Semaphore to prevent event-loop starvation.
        # Without a limit, asyncio.gather(10_000 tasks) creates 10K coroutines
        # simultaneously — each acquires the GIL for Python overhead, causing
        # p99 latency spikes and timeouts for other users on the same worker.
        # 64 concurrent tasks: enough for throughput, safe for the event loop.
        _PARALLEL_LIMIT = 64
        sem = asyncio.Semaphore(_PARALLEL_LIMIT)

        async def _guarded(idx: int, item):
            async with sem:
                return await process_batch_item(idx, item)

        tasks = [_guarded(idx, item) for idx, item in enumerate(batch_request.items)]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)

        for idx, result in enumerate(batch_results):
            if isinstance(result, Exception):
                failed += 1
                results.append(BatchResult(
                    index=idx,
                    status="error",
                    result=0.0,
                    computation_time=0.0
                ))
            else:
                successful += 1
                results.append(result)
    else:
        # Sequential execution
        for idx, item in enumerate(batch_request.items):
            try:
                result = await process_batch_item(idx, item)
                results.append(result)
                successful += 1
            except Exception as e:
                failed += 1
                logger.error(
                    f"Batch item {idx} failed: {e}",
                    exc_info=True,
                    extra={"item_index": idx}
                )
                results.append(BatchResult(
                    index=idx,
                    status="error",
                    result=0.0,
                    computation_time=0.0
                ))

    total_time = time.perf_counter() - start_time
    avg_time = total_time / \
        len(batch_request.items) if batch_request.items else 0.0

    return BatchResponse(
        status="complete",
        total_items=len(batch_request.items),
        successful=successful,
        failed=failed,
        results=results,
        total_time=round(total_time, 6),
        avg_time_per_item=round(avg_time, 6)
    )


async def process_batch_item(
    index: int,
    item: BatchItem
) -> BatchResult:
    """
    Process single batch item using centralized engine routing.

    CRITICAL FIX (NEW-P0): Now uses _engine_shared._amplitude() instead
    of standalone AmplitudeEngine. This provides:
    - Automatic engine selection (Rust/WASM/Python)
    - Engine caching (LRU for Rust, singleton for WASM)
    - Circuit breaker protection
    - 100-1000x performance improvement for large batches

    Args:
        index: Item index
        item: Batch item configuration

    Returns:
        BatchResult with computation result
    """
    start = time.perf_counter()

    # Use centralized amplitude computation with engine caching
    # Returns: (probability, x_amp, y_amp, engine_label)
    prob, x_amp, y_amp, engine_label = _amplitude(
        qubits=item.qubit_count,
        target=1.0
    )

    # Return probability as the optimization result
    result = prob

    elapsed = time.perf_counter() - start

    return BatchResult(
        index=index,
        status="success",
        result=result,
        computation_time=round(elapsed, 6)
    )
