"""Alembic environment configuration for A.B.S.O.L.U.T.E. database migrations."""

import importlib.util
import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import URL as _URL
from alembic import context

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import database module directly to avoid triggering api/__init__.py

# Load database.py directly without going through api package
db_path = os.path.join(os.path.dirname(__file__), '..',
                       'api', 'db', 'database.py')
spec = importlib.util.spec_from_file_location("database_module", db_path)
db_module = importlib.util.module_from_spec(spec)
sys.modules['api.db.database'] = db_module
spec.loader.exec_module(db_module)

Base = db_module.Base

# Import ALL models so that autogenerate detects every table
from api.db.models import (  # noqa: F401
    User,
    License,
    ComputeJob,
    Subscription,
    Invoice,
    CharityAllocation,
    Customer,
    UsageLog,
    BillingRecord,
    Mission,
    VerificationLog,
    SynergyCertificate,
    IdentityCertificate,
    BenchmarkRun,
    ModuleResult,
    EnginePreference,
    IndustrialModuleConfig,
    ScientistDashboardStats,
    ParameterHistory,
    ModuleUtilizationMetrics,
    CompoundLibrary,
    HybridPipelineJob,
)

# Alembic Config object
config = context.config

# Setup logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata for autogenerate
target_metadata = Base.metadata


def get_url():
    """Return a sync (psycopg2) database URL for Alembic.

    Alembic runs in a synchronous context — asyncpg cannot be used here.
    Individual DB_* env vars take priority; DATABASE_URL is used as
    fallback (with asyncpg driver swapped out for psycopg2).
    """
    db_user = os.getenv("DB_USER", "absolute")
    db_password = os.getenv("DB_PASSWORD", "")
    db_host = os.getenv("DB_HOST", "127.0.0.1")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "absolute")

    # Prefer explicit DATABASE_URL, but convert asyncpg → psycopg2
    env_url = os.getenv("DATABASE_URL", "")
    if env_url:
        return (
            env_url
            .replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
            .replace("postgresql+asyncpg:", "postgresql+psycopg2:", 1)
        )

    if db_password:
        # URL.create safely encodes passwords with special characters
        return _URL.create(
            drivername="postgresql+psycopg2",
            username=db_user,
            password=db_password,
            host=db_host,
            port=int(db_port),
            database=db_name,
        )

    # Dev fallback — works with peer/trust auth or when DB_PASSWORD not set
    return f"postgresql+psycopg2://{db_user}@{db_host}:{db_port}/{db_name}"


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (no DB connection required)."""
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (live DB connection)."""
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = get_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
