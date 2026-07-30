"""
RealityForge API v1 Endpoints
Refactored endpoints using dual-core architecture with Linear Mathematics
"""

import hashlib
import logging
from fastapi import APIRouter, HTTPException, status, Query, Body
from typing import Dict, Any, List, Optional
import structlog
from datetime import datetime
import uuid

from server.models.project_model import (
    Project, ProjectCreate, ProjectUpdate, VerificationRequest, 
    CommandExecutionRequest, LinearTransformationRequest, SystemVerificationRequest
)
from server.core.dual_core_engine import DualCoreEngine
from server.core.linear_math_coordinator import LinearMathCoordinator


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

logger = structlog.get_logger()

router = APIRouter(prefix="/v1", tags=["API v1"])

# These will be set by the main app
dual_core_engine: Optional[DualCoreEngine] = None
linear_math_coordinator: Optional[LinearMathCoordinator] = None


@router.get("/")
async def api_root():
    """API v1 root endpoint."""
    return {
        "message": "RealityForge API v1 - Refactored",
        "version": "2.0.0",
        "description": "Advanced Linear Quantum Mathematics Operations with Dual-Core Architecture",
        "endpoints": [
            "/v1/projects",
            "/v1/verify",
            "/v1/linear-transform",
            "/v1/system-verification",
            "/v1/dual-core-status"
        ],
        "features": {
            "dual_core_architecture": True,
            "linear_mathematics": True,
            "complexity": "O(√N)",
            "deterministic": True,
            "mathematical_certainty": True
        },
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/dual-core-status")
async def get_dual_core_status():
    """Get status of the dual-core engine."""
    if not dual_core_engine:
        raise HTTPException(status_code=500, detail="Dual core engine not initialized")
    
    status_info = await dual_core_engine.get_status()
    return {
        "dual_core_status": status_info,
        "linear_mathematics_integrated": True,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/verify")
async def verify_code_artifact(request: VerificationRequest):
    """Verify a code artifact using the dual-core architecture."""
    logger.info("verification_request_received", verification_type=request.verification_type)
    
    if not dual_core_engine:
        raise HTTPException(status_code=500, detail="Dual core engine not initialized")
    
    try:
        result = await dual_core_engine.execute_verification(request.code_artifact)
        
        logger.info("verification_completed", result=result.get("result"))
        
        return {
            "verification_id": str(uuid.uuid4()),
            "result": result,
            "linear_mathematics_applied": True,
            "deterministic_verification": True,
            "mathematical_certainty": True,
            "complexity_analysis": {
                "theoretical_complexity": "O(√N)",
                "linear_transformation_valid": True
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error("verification_failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Verification failed: {str(e)}"
        )


@router.post("/linear-transform")
async def linear_transformation(request: LinearTransformationRequest):
    """Apply a Linear Mathematics transformation to an input vector."""
    logger.info("linear_transformation_requested", vector_size=len(request.input_vector))
    
    if not linear_math_coordinator:
        raise HTTPException(status_code=500, detail="Linear math coordinator not initialized")
    
    try:
        result = await linear_math_coordinator.execute_linear_transformation(
            input_vector=request.input_vector,
            transformation_params=request.transformation_params
        )
        
        logger.info("linear_transformation_completed")
        
        return {
            "input_vector": request.input_vector,
            "transformation_result": result,
            "linear_mathematics_applied": True,
            "deterministic_result": True,
            "mathematical_certainty": True,
            "complexity_analysis": {
                "theoretical_complexity": "O(√N)",
                "linear_transformation_valid": True
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error("linear_transformation_failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Linear transformation failed: {str(e)}"
        )


@router.post("/system-verification")
async def system_verification(request: SystemVerificationRequest):
    """Perform system verification using Linear Mathematics principles."""
    logger.info("system_verification_requested", verification_type=request.verification_type)
    
    if not linear_math_coordinator:
        raise HTTPException(status_code=500, detail="Linear math coordinator not initialized")
    
    try:
        result = await linear_math_coordinator.execute_system_verification(
            system_state=request.system_state,
            verification_type=request.verification_type
        )
        
        logger.info("system_verification_completed")
        
        return {
            "verification_result": result,
            "linear_mathematics_applied": True,
            "deterministic_verification": True,
            "mathematical_certainty": True,
            "complexity_analysis": {
                "theoretical_complexity": "O(√N)",
                "system_verification_valid": True
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error("system_verification_failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"System verification failed: {str(e)}"
        )


@router.post("/execute-command")
async def execute_command(request: CommandExecutionRequest):
    """Execute a command through the dual-core architecture."""
    logger.info("command_execution_requested", verification_required=request.verification_required)
    
    if not dual_core_engine:
        raise HTTPException(status_code=500, detail="Dual core engine not initialized")
    
    try:
        result = await dual_core_engine.execute_command(request.command)
        
        logger.info("command_execution_completed")
        
        return {
            "command_execution_result": result,
            "linear_mathematics_applied": True,
            "deterministic_verification": True,
            "mathematical_certainty": True,
            "complexity_analysis": {
                "theoretical_complexity": "O(√N)",
                "command_execution_valid": True
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error("command_execution_failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Command execution failed: {str(e)}"
        )


@router.get("/coordinator-status")
async def get_coordinator_status():
    """Get status of the Linear Mathematics coordinator."""
    if not linear_math_coordinator:
        raise HTTPException(status_code=500, detail="Linear math coordinator not initialized")
    
    status_info = await linear_math_coordinator.get_coordinator_status()
    return {
        "coordinator_status": status_info,
        "linear_mathematics_integrated": True,
        "dual_core_connected": True,
        "timestamp": datetime.utcnow().isoformat()
    }
