"""
A.B.S.O.L.U.T.E. License Validation Server
Production-ready license management system

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Protect the invention of the decade
"""

import os
import time
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from datetime import datetime, timedelta

from license_server.models import LicenseTier, LicenseStatus
from license_server.auth import validate_license_key, generate_session_token
from license_server.db import Database, create_database
from license_server.fingerprint import HardwareFingerprint
from license_server.threat_detector import ThreatDetector
from license_server.two_factor_auth import TwoFactorAuthenticator, TwoFactorConfig
from license_server.middleware.rate_limiter import AdaptiveRateLimiter


# Configuration
class LicenseServerConfig:
    """License server configuration from environment variables"""

    HOST: str = os.getenv("LICENSE_HOST", "0.0.0.0")
    PORT: int = int(os.getenv("LICENSE_PORT", "8001"))

    # Database
    # CRIT-005 FIX: Moved validation to validate() method
    # Previously: Validation at class definition blocked imports
    # Now: Validate during startup in lifespan()
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")

    # Redis
    # PRODUCTION: Must set REDIS_URL in .env
    REDIS_URL: str = os.getenv("REDIS_URL", "")

    # Security
    # CRITICAL: No default value - must be set via environment variable
    # Reads JWT_SECRET_KEY (same name as API gateway) for consistency.
    # docker-compose.prod.yml passes JWT_SECRET_KEY to this container.
    JWT_SECRET: str = os.getenv(
        "JWT_SECRET_KEY") or os.getenv("JWT_SECRET", "")
    JWT_EXPIRY_HOURS: int = int(os.getenv("JWT_EXPIRY_HOURS", "24"))

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT", "100"))

    # Environment
    ENV: str = os.getenv("LICENSE_ENV", "development")

    @classmethod
    def validate(cls) -> None:
        """
        Validate configuration - call during startup, not import.
        CRIT-005 FIX: Prevents blocking imports during module load.
        """
        if not cls.DATABASE_URL or "CHANGE_ME_IN_PRODUCTION" in cls.DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL environment variable not set or contains "
                "placeholder.\n\n"
                "Generate a secure PostgreSQL connection string:\n"
                "  postgresql://username:SECURE_PASSWORD@host:5432/"
                "database\n\n"
                "Add to your .env file:\n"
                "  DATABASE_URL=postgresql://absolute_user:"
                "your_secure_password@127.0.0.1:5432/absolute_licenses\n\n"
                "Generate secure password:\n"
                "  python -c \"import secrets, string; "
                "print(''.join(secrets.choice(string.ascii_letters + "
                "string.digits + '!@#$%^&*') for _ in range(24)))\""
            )

        if not cls.JWT_SECRET:
            raise RuntimeError(
                "JWT_SECRET_KEY environment variable not set.\n"
                "Generate a secure key with:\n"
                "  python -c 'import secrets; print(secrets.token_hex(64))'\n\n"
                "Add to your .env file:\n"
                "  JWT_SECRET_KEY=your_generated_key_here"
            )


config = LicenseServerConfig()

# Global instances
# unified DB (SQLite dev / Postgres prod)
db: Optional[Database] = None
hardware_fingerprint = HardwareFingerprint()
threat_detector: Optional[ThreatDetector] = None
rate_limiter: Optional[AdaptiveRateLimiter] = None
two_factor_auth: Optional[TwoFactorAuthenticator] = None

security = HTTPBearer()


# ── Dependency injection ───────────────────────────────────────────────────────

async def get_db() -> Database:
    """FastAPI dependency: inject live database into route handlers.
    Works for both SQLite (dev) and PostgreSQL (prod)."""
    if db is None:
        raise RuntimeError(
            "Database not initialised — "
            "server may still be starting up"
        )
    return db


async def get_threat_detector() -> ThreatDetector:
    """FastAPI dependency: inject threat detector."""
    if threat_detector is None:
        raise RuntimeError("Threat detector not initialised")
    return threat_detector


async def get_two_factor_auth() -> TwoFactorAuthenticator:
    """FastAPI dependency: inject the 2FA authenticator.

    Added 2026-08-04 audit (SEC-03 fix): routes/validation.py previously
    imported a nonexistent `TwoFactorAuth` class and constructed it with
    zero arguments — the real `TwoFactorAuthenticator` requires a
    `TwoFactorConfig` and a Redis client, both already live here.
    """
    if two_factor_auth is None:
        raise RuntimeError("Two-factor authenticator not initialised")
    return two_factor_auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager

    Initializes:
    - Database connection pool
    - Redis connection
    - Threat detection system
    - Rate limiter
    """
    global db, threat_detector, rate_limiter, two_factor_auth

    # CRIT-005 FIX: Validate configuration at startup, not import
    print("Validating configuration...")
    LicenseServerConfig.validate()
    print("[PASS] Configuration validated")

    # Startup
    print("=" * 80)
    print("A.B.S.O.L.U.T.E. License Validation Server")
    print("=" * 80)
    print(f"Environment : {config.ENV}")
    print(f"Server      : http://{config.HOST}:{config.PORT}")
    print(f"Database    : Initializing...")

    # Auto-detect backend: SQLite for dev, PostgreSQL for prod
    db = await create_database(config.DATABASE_URL)
    backend_name = "SQLite (dev)" if config.DATABASE_URL.startswith(
        "sqlite") or not config.DATABASE_URL.startswith("postgresql") else "PostgreSQL (prod)"
    print(f"[PASS] Database ready  ({backend_name})")

    # Initialize threat detector
    # 2026-08-04 audit fix (REPORT.md #8/#9): pass `db` so threat events
    # and threat-triggered suspensions actually persist instead of only
    # logging / setting a Redis key nothing reads.
    import redis.asyncio as redis
    redis_client = redis.from_url(config.REDIS_URL)
    threat_detector = ThreatDetector(redis_client, db=db)

    print("[PASS] Threat detection system active")

    # Initialize rate limiter
    rate_limiter = AdaptiveRateLimiter(redis_client)

    print("[PASS] Rate limiter active")

    # Initialize 2FA authenticator (SEC-03 fix, 2026-08-04 audit)
    two_factor_auth = TwoFactorAuthenticator(TwoFactorConfig(), redis_client)

    print("[PASS] Two-factor authenticator active")
    print("=" * 80)
    print("🚀 License server ready to protect your invention!")
    print("=" * 80)

    yield

    # Shutdown
    print("Shutting down license server...")
    if db:
        await db.close()
    print("[PASS] Database connections closed")


def create_app() -> FastAPI:
    """Create and configure FastAPI application"""

    app = FastAPI(
        title="A.B.S.O.L.U.T.E. License Validation Server",
        description=(
            "Production-ready license management system for "
            "A.B.S.O.L.U.T.E. quantum computing engine\n\n"
            "Features:\n"
            "- Hardware fingerprinting (10+ factors)\n"
            "- JWT token authentication\n"
            "- Threat detection & prevention\n"
            "- Adaptive rate limiting\n"
            "- Blockchain registry (Polygon)\n"
            "- Anti-piracy measures (7-layer defense)"
        ),
        version="1.0.0",
        lifespan=lifespan
    )

    # CORS middleware (explicit allowlist for all environments)
    # SECURITY: No wildcards in production
    allowed_origins = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://localhost:8001"
    ).split(",")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-License-Key",
            "X-Request-ID"
        ],
    )

    # Register routes
    from license_server.routes import validation, admin, billing

    app.include_router(
        validation.router, prefix="/api/v1", tags=["license-validation"]
    )
    app.include_router(
        admin.router, prefix="/api/v1/admin", tags=["admin"]
    )
    app.include_router(
        billing.router, prefix="/api/v1/billing", tags=["billing"]
    )

    # Health endpoint
    @app.get("/health")
    async def health_check():
        """Health check endpoint"""
        # H-013 FIX: Use 'db' instead of undefined 'db_pool'
        db_status = "disconnected"
        try:
            if db:
                # Attempt a simple query to verify connection
                await db.execute("SELECT 1")
                db_status = "connected"
        except Exception:
            db_status = "error"

        return {
            "status": "healthy" if db_status == "connected" else "degraded",
            "version": "1.0.0",
            "database": db_status,
            "threat_detection": "active" if threat_detector else "inactive",
            "rate_limiting": "active" if rate_limiter else "inactive",
            "timestamp": datetime.utcnow().isoformat()
        }

    # Root endpoint
    @app.get("/")
    async def root():
        """Root endpoint"""
        return {
            "name": "A.B.S.O.L.U.T.E. License Validation Server",
            "version": "1.0.0",
            "documentation": "/docs",
            "health": "/health"
        }

    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "license_server.main:app",
        host=config.HOST,
        port=config.PORT,
        reload=config.ENV == "development",
        log_level="info"
    )
