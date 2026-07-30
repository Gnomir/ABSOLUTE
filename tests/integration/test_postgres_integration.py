# -*- coding: utf-8 -*-
"""
INT-10: PostgreSQL Integration Tests

Tests the database layer against a real (or SQLite fallback) connection.
PostgreSQL live tests auto-skip when the server is unreachable.

Usage:
  TEST_MODE=true PYTHONIOENCODING=utf-8 python -m pytest \
    tests/integration/test_postgres_integration.py -v
"""
import os
import sys
import asyncio
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def db_available(event_loop) -> bool:
    """True when a real database connection succeeds (PostgreSQL or reachable SQLite)."""
    async def _check():
        try:
            from api.db.database import test_connection
            return await test_connection()
        except Exception:
            return False
    return event_loop.run_until_complete(_check())


# ── Database module imports ───────────────────────────────────────────────────

class TestDatabaseModuleImport:
    def test_database_module_importable(self):
        from api.db import database
        assert database is not None

    def test_async_repo_importable(self):
        from api.db import async_repo
        assert async_repo is not None

    def test_models_importable(self):
        from api.db import models
        assert models is not None

    def test_base_declared(self):
        from api.db.database import Base
        assert Base is not None

    def test_engine_object_created(self):
        from api.db.database import engine as db_engine
        assert db_engine is not None

    def test_get_db_generator_exists(self):
        from api.db.database import get_db
        assert callable(get_db)

    def test_test_connection_callable(self):
        from api.db.database import test_connection
        assert callable(test_connection)

    def test_initialize_database_callable(self):
        from api.db.database import initialize_database
        assert callable(initialize_database)

    def test_close_database_callable(self):
        from api.db.database import close_database
        assert callable(close_database)


# ── SynergyCertificate model ──────────────────────────────────────────────────

class TestSynergyCertificateModel:
    def test_model_has_required_columns(self):
        from api.db.models import SynergyCertificate
        cols = {c.name for c in SynergyCertificate.__table__.columns}
        required = {"id", "user_id", "license_key", "endpoint", "created_at"}
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_model_tablename(self):
        from api.db.models import SynergyCertificate
        assert SynergyCertificate.__tablename__ == "synergy_certificates"

    def test_model_class_has_expected_columns(self):
        from api.db.models import SynergyCertificate
        table_cols = {c.name for c in SynergyCertificate.__table__.columns}
        for col in ("user_id", "license_key", "endpoint"):
            assert col in table_cols


# ── AsyncComputeRepository interface ─────────────────────────────────────────

class TestAsyncRepoInterface:
    def test_repository_class_exists(self):
        from api.db.async_repo import AsyncComputeRepository
        assert AsyncComputeRepository is not None

    def test_insert_certificate_method_exists(self):
        from api.db.async_repo import AsyncComputeRepository
        assert hasattr(AsyncComputeRepository, "insert_certificate")
        assert callable(getattr(AsyncComputeRepository, "insert_certificate"))

    def test_get_certificate_method_exists(self):
        from api.db.async_repo import AsyncComputeRepository
        assert hasattr(AsyncComputeRepository, "get_certificate")

    def test_list_user_certificates_method_exists(self):
        from api.db.async_repo import AsyncComputeRepository
        assert hasattr(AsyncComputeRepository, "list_user_certificates")

    def test_validate_certificate_integrity_method_exists(self):
        from api.db.async_repo import AsyncComputeRepository
        assert hasattr(AsyncComputeRepository, "validate_certificate_integrity")

    def test_repository_instantiable(self):
        from api.db.async_repo import AsyncComputeRepository
        repo = AsyncComputeRepository()
        assert repo is not None


# ── Live PostgreSQL tests (auto-skip when DB unavailable) ────────────────────

class TestPostgresConnection:
    @pytest.mark.asyncio
    async def test_connection_alive(self, db_available):
        if not db_available:
            pytest.skip("PostgreSQL not reachable")
        from api.db.database import test_connection
        ok = await test_connection()
        assert ok is True, "PostgreSQL connection test returned False"

    @pytest.mark.asyncio
    async def test_simple_select_one(self, db_available):
        if not db_available:
            pytest.skip("PostgreSQL not reachable")
        from api.db.database import get_db
        from sqlalchemy import text
        async for session in get_db():
            result = await session.execute(text("SELECT 1 AS val"))
            row = result.fetchone()
            assert row is not None
            assert row[0] == 1
            break

    @pytest.mark.asyncio
    async def test_synergy_table_exists(self, db_available):
        if not db_available:
            pytest.skip("Database not reachable")
        from api.db.database import get_db, engine as db_engine
        from sqlalchemy import text
        # Detect dialect: PostgreSQL uses to_regclass; SQLite uses sqlite_master
        dialect = db_engine.dialect.name
        async for session in get_db():
            if dialect == "postgresql":
                result = await session.execute(
                    text("SELECT to_regclass('public.synergy_certificates')")
                )
                row = result.fetchone()
                assert row and row[0] is not None, "synergy_certificates table not found"
            else:
                result = await session.execute(
                    text("SELECT name FROM sqlite_master WHERE type='table' AND name='synergy_certificates'")
                )
                row = result.fetchone()
                assert row is not None, "synergy_certificates table not found in SQLite"
            break

    @pytest.mark.asyncio
    async def test_insert_and_retrieve_certificate(self, db_available):
        if not db_available:
            pytest.skip("Database not reachable")
        import uuid
        from api.db.async_repo import AsyncComputeRepository
        repo = AsyncComputeRepository()
        cert_id = str(uuid.uuid4())
        job_id = str(uuid.uuid4())
        ok = await repo.insert_certificate(
            certificate_id=cert_id,
            job_id=job_id,
            certificate_data={"test": "int10"},
            user_id="test_int10",
            license_key="INT10-TEST",
            endpoint="/synergy/certified-nas",
        )
        assert ok is True


# ── EngineRouter lifespan ─────────────────────────────────────────────────────

class TestEngineRouterLifespan:
    def test_engine_router_importable(self):
        from kernel.engine_router import EngineRouter
        assert EngineRouter is not None

    def test_has_initialize_method(self):
        from kernel.engine_router import EngineRouter
        assert callable(getattr(EngineRouter, "initialize", None))

    def test_has_shutdown_method(self):
        from kernel.engine_router import EngineRouter
        assert callable(getattr(EngineRouter, "shutdown", None))

    def test_starts_not_ready(self):
        from kernel.engine_router import EngineRouter
        router = EngineRouter()
        assert router._ready is False

    @pytest.mark.asyncio
    async def test_initialize_sets_ready(self):
        from kernel.engine_router import EngineRouter
        router = EngineRouter()
        await router.initialize()
        assert router._ready is True

    @pytest.mark.asyncio
    async def test_shutdown_clears_ready(self):
        from kernel.engine_router import EngineRouter
        router = EngineRouter()
        await router.initialize()
        await router.shutdown()
        assert router._ready is False

    @pytest.mark.asyncio
    async def test_warms_all_three_tiers(self):
        from kernel.engine_router import EngineRouter
        from kernel.types import EngineType
        router = EngineRouter()
        await router.initialize()
        assert router.select_engine(10).engine == EngineType.RUST_NATIVE
        assert router.select_engine(1_000_000).engine in (
            EngineType.WASM_LOG_TENSOR, EngineType.WASM_UNLIMITED
        )
        assert router.select_engine(6_000_000_000).engine == EngineType.WASM_UNLIMITED


# ── CSRF Redis integration ────────────────────────────────────────────────────

class TestCSRFRedisIntegration:
    def test_csrf_module_importable(self):
        from api.middleware.csrf_protection import generate_csrf_token
        assert callable(generate_csrf_token)

    def test_generate_returns_dot_format(self):
        from api.middleware.csrf_protection import generate_csrf_token
        token = generate_csrf_token("test-session-123")
        assert isinstance(token, str) and "." in token

    def test_hmac_validation_correct_session(self):
        from api.middleware.csrf_protection import generate_csrf_token, _verify_csrf_token
        session = "int10-session"
        token = generate_csrf_token(session)
        assert _verify_csrf_token(token, session)

    def test_hmac_wrong_session_rejected(self):
        from api.middleware.csrf_protection import generate_csrf_token, _verify_csrf_token
        token = generate_csrf_token("session-A")
        assert not _verify_csrf_token(token, "session-B")

    def test_invalid_token_formats_rejected(self):
        from api.middleware.csrf_protection import _verify_csrf_token
        for bad in ["", "no-dot", "a.b.c.d"]:
            # empty and no-dot fail early; 'a.b.c.d' has wrong HMAC
            result = _verify_csrf_token(bad, "any")
            assert result is False or result is False  # always rejected

    def test_redis_nonce_one_time_use(self):
        from api.middleware.csrf_protection import (
            _csrf_redis, _redis_store_nonce, _redis_consume_nonce
        )
        if _csrf_redis() is None:
            pytest.skip("Redis not available")
        nonce = "test-nonce-int10"
        assert _redis_store_nonce(nonce) is True
        assert _redis_consume_nonce(nonce) is True   # consumed
        assert _redis_consume_nonce(nonce) is False  # replay rejected

    def test_token_replay_rejected_with_redis(self):
        from api.middleware.csrf_protection import (
            generate_csrf_token, _verify_csrf_token, _csrf_redis
        )
        if _csrf_redis() is None:
            pytest.skip("Redis not available")
        session = "replay-test"
        token = generate_csrf_token(session)
        assert _verify_csrf_token(token, session) is True
        assert _verify_csrf_token(token, session) is False  # replay blocked
