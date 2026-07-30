'''holomisha ψ — Main API Router

This file sets up the main API router for holomisha services.
'''

from fastapi import APIRouter

# Import v1 router
from .v1 import router as v1_router

# Create main API router
router = APIRouter()

# Include v1 endpoints
router.include_router(v1_router, prefix="/v1")

# Add root health check


@router.get("/")
async def root_health_check():
    return {
        "status": "healthy",
        "service": "holomisha-psi",
        "version": "Ω-7 MAXIMA",
        "endpoints": ["/v1/verify-amplitude", "/v1/verify-identity"]
    }
