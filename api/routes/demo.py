"""
A.B.S.O.L.U.T.E. Demo Mode API Routes

Provides endpoints for potential customers to test
the system with safe, time-limited access.

Limits:
- Duration: 1 hour
- Max Qubits: 500
- Max Computations: 50
- Watermarked results

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import time
import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from kernel.demo_mode import demo_manager
from core.amplitude_engine import AmplitudeEngine

logger = logging.getLogger(__name__)

router = APIRouter()


# Request/Response models
class DemoStartRequest(BaseModel):
    """Request to start demo session"""
    # M-017 FIX: Use json_schema_extra instead of deprecated example= kwarg
    client_name: Optional[str] = Field(
        None,
        description="Optional client name for tracking",
        json_schema_extra={"example": "John Doe"}
    )


class DemoStartResponse(BaseModel):
    """Demo session started response"""
    success: bool
    session_id: str
    message: str
    limits: dict
    time_remaining_seconds: int


class DemoComputeRequest(BaseModel):
    """Demo computation request"""
    # M-017 FIX: Use json_schema_extra instead of deprecated example= kwarg
    qubit_count: int = Field(
        ...,
        ge=1,
        le=500,
        description="Number of qubits (1-500 for demo)",
        json_schema_extra={"example": 100}
    )
    target_values: Optional[List[float]] = Field(
        None,
        description="Optional target values",
        json_schema_extra={"example": [0.5, 0.3, 0.2]}
    )


class DemoComputeResponse(BaseModel):
    """Demo computation response"""
    success: bool
    session_id: str
    result: dict
    watermark: str
    time_remaining_seconds: int
    computations_remaining: int
    message: str


class DemoStatusResponse(BaseModel):
    """Demo session status response"""
    session_id: str
    is_expired: bool
    time_remaining_seconds: int
    time_remaining_minutes: float
    computations_used: int
    computations_remaining: int
    max_qubits_allowed: int
    watermark: str


@router.post("/demo/start", response_model=DemoStartResponse)
async def start_demo_session(request: Request):
    """
    Start a new demo session

    Creates a 1-hour demo session with limited access:
    - Max 500 qubits
    - Max 50 computations
    - Watermarked results
    """
    # Get client IP
    client_ip = request.client.host

    # Create demo session
    session = demo_manager.create_session(client_ip)

    logger.info(f"Demo session started: {session.session_id[:8]}...")

    return DemoStartResponse(
        success=True,
        session_id=session.session_id,
        message=(
            "Demo session started! "
            "You have 1 hour and 50 computations."
        ),
        limits={
            "max_duration_hours": 1,
            "max_qubits": 500,
            "max_computations": 50
        },
        time_remaining_seconds=session.time_remaining()
    )


@router.post("/demo/compute", response_model=DemoComputeResponse)
async def demo_compute(request: DemoComputeRequest):
    """
    Run computation in demo mode

    Limited to 500 qubits and 50 total computations.
    All results are watermarked with "DEMO" marker.
    """
    # Validate session
    allowed, reason, session = demo_manager.validate_session(
        request.session_id,
        request.qubit_count
    )

    if not allowed or not session:
        raise HTTPException(
            status_code=403,
            detail=reason
        )

    try:
        # Run computation
        start_time = time.perf_counter()

        engine = AmplitudeEngine(
            qubit_count=request.qubit_count,
            enable_simd=True
        )

        result = engine.run()

        elapsed = time.perf_counter() - start_time

        # Record computation and get watermark
        watermark = demo_manager.record_computation(
            session.session_id,
            request.qubit_count
        )

        # Add DEMO prefix to result for visibility
        demo_result = {
            "amplitude": result,
            "confidence": min(abs(result), 1.0),
            "qubits_processed": request.qubit_count,
            "execution_time_ms": round(elapsed * 1000, 2),
            "demo_watermark_visible": "DEMO",
            "note": (
                "This is a DEMO result. "
                "Register for full access to remove watermarks."
            )
        }

        logger.info(
            f"Demo computation: session={session.session_id[:8]}..., "
            f"qubits={request.qubit_count}, "
            f"time_ms={elapsed * 1000:.2f}"
        )

        return DemoComputeResponse(
            success=True,
            session_id=session.session_id,
            result=demo_result,
            watermark=watermark,
            time_remaining_seconds=session.time_remaining(),
            computations_remaining=(
                session.max_computations - session.computations_count
            ),
            message="Демонстраційне обчислення успішно завершено!"
        )

    except Exception as e:
        logger.error(f"Demo computation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Демонстраційне обчислення не вдалося. Спробуйте ще раз."
        )


@router.get("/demo/status/{session_id}", response_model=DemoStatusResponse)
async def get_demo_status(session_id: str):
    """
    Get demo session status

    Shows remaining time, computations used, and limits.
    """
    session = demo_manager.get_session(session_id)

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Демонстраційну сесію не знайдено"
        )

    status = session.get_status()

    return DemoStatusResponse(
        session_id=session_id,
        is_expired=status["is_expired"],
        time_remaining_seconds=status["time_remaining_seconds"],
        time_remaining_minutes=status["time_remaining_minutes"],
        computations_used=status["computations_used"],
        computations_remaining=status["computations_remaining"],
        max_qubits_allowed=status["max_qubits_allowed"],
        watermark=status["watermark"]
    )


@router.get("/demo/system-status")
async def get_demo_system_status():
    """
    Get demo mode system-wide status

    Shows active sessions and system limits.
    """
    return demo_manager.get_system_status()


@router.post("/demo/end/{session_id}")
async def end_demo_session(session_id: str):
    """
    End demo session early

    Optional - sessions expire automatically after 1 hour.
    """
    session = demo_manager.get_session(session_id)

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Демонстраційну сесію не знайдено"
        )

    # Remove session
    del demo_manager._sessions[session_id]

    logger.info(f"Demo session ended early: {session_id[:8]}...")

    return {
        "success": True,
        "message": "Demo session ended successfully",
        "session_id": session_id
    }
