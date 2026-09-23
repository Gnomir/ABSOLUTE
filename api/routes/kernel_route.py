"""
A.B.S.O.L.U.T.E. KERNEL API Route

Production endpoint that uses the full KERNEL orchestration layer.
This is the RECOMMENDED endpoint for all new integrations.

Features:
- Full license validation
- Resource management
- Intelligent engine routing
- Performance monitoring
- Session tracking

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, conlist

logger = logging.getLogger(__name__)

router = APIRouter()


class KERNELComputeRequest(BaseModel):
    """KERNEL computation request"""
    qubits: int = Field(
        ...,
        ge=1,
        le=18_446_744_073_709_551_615,
        description="Number of qubits (1 to u64::MAX)"
    )
    targets: conlist(float, min_length=1, max_length=10_000_000) = Field(  # noqa: E501
        description="Target amplitude values"
    )
    performance_priority: str = Field(
        "balanced",
        description="Optimization priority: speed, accuracy, or balanced"
    )


class KERNELComputeResponse(BaseModel):
    """KERNEL computation response"""
    success: bool
    engine_used: str
    qubits_processed: int
    execution_time_ms: float
    ops_per_sec: float
    results: dict
    metadata: dict
    error: Optional[str] = None


@router.post(
    "/kernel/compute",
    response_model=KERNELComputeResponse
)
async def kernel_compute(
    request: Request,
    compute_request: KERNELComputeRequest
):
    """
    Execute computation using full KERNEL orchestration

    This endpoint uses the complete KERNEL layer:
    1. License validation
    2. Resource checking
    3. Engine selection
    4. Computation execution
    5. Performance monitoring
    6. Session tracking

    This is the PRODUCTION-READY endpoint.
    """
    # Get KERNEL processor from app state
    kernel_processor = request.app.state.kernel_processor

    if not kernel_processor:
        raise HTTPException(
            status_code=503,
            detail="KERNEL не ініціалізовано"
        )

    # Get license info from middleware
    license_key = getattr(request.state, 'license_key', None)
    if not license_key:
        raise HTTPException(
            status_code=401,
            detail="Потрібен ліцензійний ключ у заголовку X-License-Key"
        )

    # Get or create session
    session_token = getattr(request.state, 'session_token', None)

    try:
        # Execute through KERNEL
        result = await kernel_processor.process(
            qubits=compute_request.qubits,
            targets=compute_request.targets,
            license_key=license_key,
            session_token=session_token,
            performance_priority=compute_request.performance_priority
        )

        return KERNELComputeResponse(
            success=result.success,
            engine_used=result.engine_used.value,
            qubits_processed=result.qubits_processed,
            execution_time_ms=result.execution_time_ms,
            ops_per_sec=result.ops_per_sec,
            results=result.results,
            metadata=result.metadata,
            error=result.error
        )

    except Exception as e:
        logger.error(
            f"KERNEL computation failed: {e}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail="Обчислення не вдалося"
        )


@router.get("/kernel/status")
async def kernel_status(request: Request):
    """Get comprehensive KERNEL status report"""
    kernel_processor = request.app.state.kernel_processor

    if not kernel_processor:
        raise HTTPException(
            status_code=503,
            detail="KERNEL не ініціалізовано"
        )

    return kernel_processor.get_kernel_status()
