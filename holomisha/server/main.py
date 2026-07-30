'''holomisha ψ — Main Server Application

This is the main entry point for the holomisha verification service.
'''

import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

# Import API router
from .api import router as api_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="holomisha ψ Verification Service",
    description="O(√N) formal verification service for A.B.S.O.L.U.T.E. quantum computations",
    version="Ω-7 MAXIMA",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add gzip compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Include API router
app.include_router(api_router, prefix="")

# Health check endpoint


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "holomisha-psi",
        "version": "Ω-7 MAXIMA",
        "timestamp": __import__('datetime').datetime.utcnow().isoformat() + "Z",
    }

# Root endpoint


@app.get("/")
async def root():
    return {
        "message": "holomisha ψ Verification Service",
        "status": "operational",
        "version": "Ω-7 MAXIMA",
        "endpoints": ["/v1/verify-amplitude", "/v1/verify-identity"],
        "documentation": ["/docs", "/redoc"],
    }

if __name__ == "__main__":
    import uvicorn

    # Get port from environment or use default
    port = int(os.getenv("PORT", "8001"))

    logger.info(f"Starting holomisha ψ server on port {port}")

    # Run with uvicorn
    uvicorn.run(
        "server.main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        workers=1,
        log_level="info",
        timeout_keep_alive=60,
    )
