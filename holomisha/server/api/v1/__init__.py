'''holomisha ψ — v1 API Router

This file imports and includes all v1 API endpoints.
'''

from fastapi import APIRouter

# Import all v1 endpoints
from .verify_amplitude import router as verify_amplitude_router
from .verify_identity import router as verify_identity_router
from .security_audit import router as security_audit_router
from .coalition_guard import router as coalition_guard_router
from .self_healing import router as self_healing_router

# Create main v1 router
router = APIRouter()

# Include all endpoints
router.include_router(verify_amplitude_router)
router.include_router(verify_identity_router)
router.include_router(security_audit_router)
router.include_router(coalition_guard_router)
router.include_router(self_healing_router)

# Add health check endpoint


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "holomisha-psi", "version": "Ω-7 MAXIMA"}
