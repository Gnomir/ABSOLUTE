"""
A.B.S.O.L.U.T.E. - Production Database Configuration

Async SQLAlchemy engine with connection pooling for PostgreSQL.
Replaces SQLite-based ComputeDatabaseHandler for production deployment.

Production mode:  PostgreSQL (asyncpg driver)
Development mode: SQLite fallback for local development

IMPORTANT: Passwords with special characters (@, #, !, etc.)
are handled via URL.create() which escapes them properly.
Do NOT construct DATABASE_URL strings manually with such
passwords — the @ symbol breaks user:password@host parsing.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
"""

import os
import logging
from typing import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
    AsyncEngine,
)
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base
from sqlalchemy import text

# Import circuit breaker for PostgreSQL connection resilience
try:
    from utils.circuit_breaker import CircuitBreaker, CircuitBreakerError
    HAS_CIRCUIT_BREAKER = True
except ImportError:
    HAS_CIRCUIT_BREAKER = False
    logger.warning(
        "CircuitBreaker not available - PostgreSQL will lack failure protection")

logger = logging.getLogger(__name__)

# ============================================================================
# Environment Detection
# ============================================================================

APP_ENV = os.getenv("APP_ENV", "development").lower()
IS_PRODUCTION = APP_ENV == "production"

# ============================================================================
# PostgreSQL Connection Parameters
# ============================================================================
# Individual env vars are the PRIMARY source for connection config.
# DATABASE_URL env var is used as fallback only if individual vars
# are not set. URL.create() is used to safely handle passwords
# containing special characters (@, #, !, etc.)

PG_DB_USER = os.getenv("DB_USER", "absolute")
PG_DB_PASSWORD = os.getenv("DB_PASSWORD", "")
PG_DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
PG_DB_PORT = os.getenv("DB_PORT", "5432")
PG_DB_NAME = os.getenv("DB_NAME", "absolute")


def _build_database_url():
    """
    Build the database URL for SQLAlchemy.

    Strategy:
    1. Production: Build from individual env vars (DB_USER, DB_PASSWORD,
       etc.) using URL.create() to safely handle special characters.
    2. Fallback: Use DATABASE_URL env var if individual vars are not set.
    3. Development: Use SQLite if no PostgreSQL config is available.

    IMPORTANT: For PostgreSQL, returns a URL object (not string)
    to avoid re-parsing issues with special characters in passwords.
    SQLAlchemy's create_async_engine() accepts URL objects directly.

    Returns:
        URL | str: SQLAlchemy URL object for PostgreSQL,
            or string for SQLite
    """
    # If individual PostgreSQL vars are configured, build URL safely
    if PG_DB_PASSWORD or IS_PRODUCTION:
        url = URL.create(
            drivername="postgresql+asyncpg",
            username=PG_DB_USER,
            password=PG_DB_PASSWORD,
            host=PG_DB_HOST,
            port=int(PG_DB_PORT),
            database=PG_DB_NAME,
        )
        logger.info(
            f"PostgreSQL URL built from env vars: "
            f"{PG_DB_HOST}:{PG_DB_PORT}/{PG_DB_NAME}"
        )
        # Return URL object directly (not str) to preserve
        # password special characters without re-parsing issues
        return url

    # Check if DATABASE_URL is explicitly set
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        # Convert sync driver URLs to async
        if env_url.startswith("postgresql+psycopg2://"):
            async_url = env_url.replace(
                "postgresql+psycopg2://",
                "postgresql+asyncpg://",
                1,
            )
            logger.info(
                "Converted DATABASE_URL from psycopg2 "
                "to asyncpg driver"
            )
            return async_url
        if env_url.startswith("postgresql://"):
            async_url = env_url.replace(
                "postgresql://",
                "postgresql+asyncpg://",
                1,
            )
            logger.info(
                "Converted DATABASE_URL from default "
                "to asyncpg driver"
            )
            return async_url
        # Already async or custom driver
        return env_url

    # Development fallback: SQLite with aiosqlite async driver
    db_path = os.getenv(
        "SQLITE_DB_PATH", "data/realityforge.db"
    )
    sqlite_url = f"sqlite+aiosqlite:///{db_path}"
    # ISS-044: this used to be logger.info, i.e. invisible to any script
    # that does not configure logging -- which is exactly how a validation
    # run measured the empty dev SQLite file while reporting the figures as
    # the live pipeline's. The unit suite legitimately runs here, so this
    # stays a fallback rather than an error; it just stops being silent.
    logger.warning(
        f"No PostgreSQL config found (DB_PASSWORD unset and not production) -- "
        f"using the DEVELOPMENT SQLite fallback: {db_path}. A standalone script "
        f"that means to measure the real system must call "
        f"api.db.env_bootstrap.load_project_env() before importing api.db.*"
    )
    return sqlite_url


# ============================================================================
# Database URL & Engine
# ============================================================================

DATABASE_URL = _build_database_url()

# String representation for logging (masks password)
_DATABASE_URL_STR = (
    DATABASE_URL.render_as_string(hide_password=True)
    if isinstance(DATABASE_URL, URL)
    else DATABASE_URL
)

# Connection pooling configuration
# SPRINT 5 OPTIMIZATION (April 23, 2026):
# - Increased pool_size from 20 to 100 (5x capacity for load testing)
# - Increased max_overflow from 10 to 50 (5x overflow for peak loads)
# - Rationale: Sprint 4 revealed pool exhaustion at 1000 concurrent requests
# - Previous: 20 connections caused 39,692ms avg response times
# - Target: 100 connections to handle 1000+ concurrent requests
# - pool_timeout = 30s (wait time before timeout)
# - pool_recycle = 3600s (1 hour, prevent stale connections)
# - pool_pre_ping = True (detect dead connections)
POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "100"))
MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "50"))
POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "30"))
POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", "3600"))
POOL_PRE_PING = (
    os.getenv("DB_POOL_PRE_PING", "true").lower() == "true"
)

# Determine if using SQLite (SQLite needs different pool settings)
_IS_SQLITE = (
    (isinstance(DATABASE_URL, str) and DATABASE_URL.startswith("sqlite"))
    or (isinstance(DATABASE_URL, URL) and DATABASE_URL.drivername.startswith("sqlite"))
)

# Create async engine
_engine_kwargs = {
    "echo": False,  # Set True for SQL debugging
    "pool_pre_ping": POOL_PRE_PING,
}

# CTO ENHANCEMENT: Circuit breaker for PostgreSQL connection resilience
# When DB fails repeatedly, fast-fail instead of waiting for connection timeouts
def _trigger_failover_reconciliation() -> None:
    """K-328 (19.09.2026, audit/findings/K.md): fires the local SQLite
    mirror -> Postgres recovery sync event-driven, exactly when the
    breaker confirms Postgres is back (HALF_OPEN -> CLOSED), not on a
    timer. Lazy import -- api.db.failover imports FROM this module
    (AsyncSessionLocal/Base/postgres_circuit_breaker), so importing it
    back at module load time here would be circular."""
    import asyncio
    try:
        from api.db.failover import reconcile_fallback_to_primary
        asyncio.create_task(reconcile_fallback_to_primary())
    except RuntimeError:
        # No running event loop (e.g. called from sync test code) --
        # nothing to schedule onto; the next real request's own
        # record_success() will get another chance.
        pass


def _get_postgres_breaker_redis_client():
    """K-335 (20.09.2026, audit/findings/K.md): lets the postgresql
    breaker share its state via Redis across Dockerfile.prod's 4
    independent gunicorn workers -- see CircuitBreaker's own
    redis_client_factory docstring for why this was a real gap (each
    worker previously tracked failure_count in its own process memory).
    Lazy import, same reasoning as _trigger_failover_reconciliation
    above: avoid importing core.redis_cache at module load time."""
    from core.redis_cache import get_cache
    return get_cache().client


if HAS_CIRCUIT_BREAKER and not _IS_SQLITE:
    postgres_circuit_breaker = CircuitBreaker(
        name="postgresql",
        failure_threshold=5,        # Open after 5 consecutive failures
        recovery_timeout=30,         # Test recovery after 30s
        success_threshold=3,         # Close after 3 consecutive successes
        on_recovered=_trigger_failover_reconciliation,
        redis_client_factory=_get_postgres_breaker_redis_client,
    )
    logger.info("PostgreSQL Circuit Breaker initialized")
else:
    postgres_circuit_breaker = None

# PostgreSQL-specific pool settings
# (SQLite does not support connection pooling)
if not _IS_SQLITE:
    _engine_kwargs.update({
        "pool_size": POOL_SIZE,
        "max_overflow": MAX_OVERFLOW,
        "pool_timeout": POOL_TIMEOUT,
        "pool_recycle": POOL_RECYCLE,
        "pool_use_lifo": True,  # Better connection reuse
        # pgBouncer transaction-mode pool does not support prepared statements;
        # setting statement_cache_size=0 disables them at the asyncpg level.
        "connect_args": {"statement_cache_size": 0},
    })
else:
    # SQLite: single connection, no pooling
    _engine_kwargs["connect_args"] = {"check_same_thread": False}

engine: AsyncEngine = create_async_engine(
    DATABASE_URL,  # URL object or string; URL object preserves password
    **_engine_kwargs
)

logger.info(
    f"Database engine created: "
    f"{'PostgreSQL' if not _IS_SQLITE else 'SQLite'} "
    f"({'pool_size=' + str(POOL_SIZE) if not _IS_SQLITE else 'file-based'}) "
    f"[{_DATABASE_URL_STR}]"
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# Base class for models
Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency for database session.

    Usage:
        @app.get("/endpoint")
        async def endpoint(db: AsyncSession = Depends(get_db)):
            result = await db.execute(select(Model))
            return result.scalars().all()

    Yields:
        AsyncSession: Database session
    """
    # CTO ENHANCEMENT: Circuit breaker protection
    if postgres_circuit_breaker and postgres_circuit_breaker.state.name == "OPEN":
        logger.warning(
            "PostgreSQL circuit breaker OPEN - fast-failing request")
        raise CircuitBreakerError("PostgreSQL circuit breaker is open")

    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
            # Record success if circuit breaker exists
            if postgres_circuit_breaker:
                postgres_circuit_breaker.record_success()
        except Exception as e:
            # Record failure if circuit breaker exists
            if postgres_circuit_breaker:
                postgres_circuit_breaker.record_failure()
            await session.rollback()
            raise


@asynccontextmanager
async def get_db_context():
    """
    Context manager for database sessions (non-FastAPI usage).

    Usage:
        async with get_db_context() as session:
            result = await session.execute(select(Model))
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def test_connection() -> bool:
    """
    Test database connectivity.

    Returns:
        bool: True if connection successful
    """
    try:
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT 1"))
            return result.scalar() == 1
    except Exception as e:
        logger.error(f"Database connection test failed: {e}")
        return False


async def initialize_database():
    """
    Initialize database schema (create tables).
    Used in development/testing. Production should use Alembic migrations.
    """
    async with engine.begin() as conn:
        # Import all models to register them with Base
        # from api.db.models import License, Job, User, Subscription
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database schema initialized")


async def close_database():
    """
    Close all database connections.
    Called during application shutdown.
    """
    await engine.dispose()
    logger.info("Database connections closed")


async def get_pool_status() -> dict:
    """
    Get connection pool status for monitoring.

    Returns:
        dict: Pool statistics (empty for SQLite)
    """
    if _IS_SQLITE:
        return {
            "pool_size": 0,
            "backend": "sqlite",
            "checked_in": 0,
            "checked_out": 0,
            "overflow": 0,
            "invalid": 0,
        }

    pool = engine.pool
    return {
        "pool_size": pool.size(),  # type: ignore
        "backend": "postgresql",
        "checked_in": pool.checkedin(),  # type: ignore
        "checked_out": pool.checkedout(),  # type: ignore
        "overflow": pool.overflow(),  # type: ignore
        "invalid": (
            pool.invalidated_count  # type: ignore
            if hasattr(pool, 'invalidated_count')
            else 0
        ),
    }
