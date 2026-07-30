#!/usr/bin/env python3
"""
A.B.S.O.L.U.T.E. - Application Entry Point

RealityForge Ω-7 MAXIMA
Analytical Binary System for Optimized Log-Scalar
Unified Transcendental Execution

Author: Inventor Mironov Mykhailo Viktorovych
"""

from api.gateway import config
import os
import uvicorn
from dotenv import load_dotenv

# CRITICAL FIX: Load .env file BEFORE any other imports
# This ensures JWT_SECRET_KEY, LICENSE_SECRET_KEY, etc. are available
# to all modules that read from os.environ
load_dotenv()


def main():
    """Start A.B.S.O.L.U.T.E. API server"""
    print("=" * 80)
    print("🚀 A.B.S.O.L.U.T.E. - RealityForge Ω-7 MAXIMA")
    print("=" * 80)
    print(f"📍 Environment: {config.PORT}")
    print(f"🌐 API Docs: http://localhost:{config.PORT}/docs")
    print("❤️  Mission: 60% to Come Back Alive Foundation")
    print("=" * 80)

    app_env = os.getenv("APP_ENV", "development")

    uvicorn.run(
        "api.gateway:app",
        host=config.HOST,
        port=config.PORT,
        reload=app_env == "development",
        log_level="info"
    )


if __name__ == "__main__":
    main()
