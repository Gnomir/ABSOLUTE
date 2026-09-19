"""
K-328 (19.09.2026, audit/findings/K.md) -- Postgres -> local SQLite
failover for the critical client tables (licenses, subscriptions,
users, module_results).

FAILOVER_DB_PATH is set to a dedicated test file BEFORE api.db.failover
is imported anywhere in the test run -- the module binds its SQLite
engine to this path once, at import time (module-level singleton), so
the env var must be in place first. Real-Postgres tests in this file
need DB_PASSWORD in the environment, same as test_billing_phase5.py's
TestSubscriptionRepoPlanUpdate.
"""
import os
import tempfile
import uuid

import pytest

_TEST_DB_PATH = os.path.join(tempfile.gettempdir(), "test_failover_mirror.db")
os.environ.setdefault("FAILOVER_DB_PATH", _TEST_DB_PATH)

from api.db import failover  # noqa: E402  (import after env var set above)
from api.db.models import License, PlanType  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def _fresh_mirror_db():
    """Start each test run with a clean mirror file (module-scoped --
    per-test cleanup happens via explicit DELETE inside the tests that
    need it, matching the real-Postgres tests' own convention)."""
    if os.path.exists(_TEST_DB_PATH):
        try:
            os.remove(_TEST_DB_PATH)
        except OSError:
            pass
    yield


class TestCoercePk:
    """_coerce_pk() -- the K-328 bug fix: SyncQueueEntry.pk_value is
    always a plain string, but a WHERE comparison against a Uuid-typed
    column needs a real uuid.UUID (SQLAlchemy's type processor calls
    .hex on the bound value; a plain str crashes with
    'str' object has no attribute 'hex', caught live via
    reconcile_fallback_to_primary()'s own smoke test)."""

    def test_uuid_column_coerces_to_uuid_object(self):
        pk_col = License.__mapper__.primary_key[0]
        raw = str(uuid.uuid4())
        result = failover._coerce_pk(pk_col, raw)
        assert isinstance(result, uuid.UUID)
        assert str(result) == raw

    def test_integer_column_coerces_to_int(self):
        from api.db.models import User
        pk_col = User.__mapper__.primary_key[0]
        result = failover._coerce_pk(pk_col, "42")
        assert result == 42
        assert isinstance(result, int)

    def test_bad_uuid_string_raises(self):
        pk_col = License.__mapper__.primary_key[0]
        with pytest.raises(ValueError):
            failover._coerce_pk(pk_col, "not-a-uuid")


class TestPkValue:
    """_pk_value() -- extracts the primary key as a plain string for
    SyncQueueEntry bookkeeping."""

    def test_extracts_uuid_pk_as_string(self):
        lic_id = uuid.uuid4()
        lic = License(id=lic_id, license_key="X", user_id="u@test.com",
                       plan_type=PlanType.STARTER, status="active")
        assert failover._pk_value(lic) == str(lic_id)

    def test_returns_none_for_unset_pk(self):
        lic = License(license_key="X", user_id="u@test.com",
                       plan_type=PlanType.STARTER, status="active")
        assert failover._pk_value(lic) is None


class TestGetResilientSessionRouting:
    """Confirms get_resilient_session() picks the engine based on the
    shared circuit breaker's state, not by actually attempting a
    Postgres connection each time (mocked breaker -- no real DB I/O
    for this routing decision itself)."""

    @pytest.mark.asyncio
    async def test_open_breaker_routes_to_sqlite_mirror(self, monkeypatch):
        class _FakeState:
            name = "OPEN"

        class _FakeBreaker:
            state = _FakeState()

        monkeypatch.setattr(failover, "postgres_circuit_breaker", _FakeBreaker())

        async with failover.get_resilient_session() as session:
            assert session.bind is failover._fallback_engine
            assert session.info.get("failover_active") is True

    @pytest.mark.asyncio
    async def test_closed_breaker_routes_to_postgres(self, monkeypatch):
        class _FakeState:
            name = "CLOSED"

        class _FakeBreaker:
            state = _FakeState()
            record_success_called = False

            def record_success(self):
                self.record_success_called = True

        fake_breaker = _FakeBreaker()
        monkeypatch.setattr(failover, "postgres_circuit_breaker", fake_breaker)

        async with failover.get_resilient_session() as session:
            assert session.bind is not failover._fallback_engine

        assert fake_breaker.record_success_called is True

    @pytest.mark.asyncio
    async def test_raw_asyncpg_protocol_error_records_failure(self, monkeypatch):
        """K-328 (19.09.2026, audit/findings/K.md): caught live via the
        approved plan's own required "stop absolute-postgres" verification
        step. When pgbouncer's upstream is down but pgbouncer itself is
        still accepting connections, it relays a Postgres-protocol ERROR
        that asyncpg raises as a RAW asyncpg.exceptions.ProtocolViolationError
        (a PostgresConnectionError subclass) -- NOT wrapped in
        sqlalchemy.exc.OperationalError/DBAPIError the way a normal query
        failure would be. Before this fix, `except (OperationalError,
        DBAPIError)` silently let this exception type through without ever
        calling record_failure() -- confirmed live: 30+ real failed
        requests against a stopped Postgres container, breaker stayed
        CLOSED with failure_count=0 the entire time."""
        from asyncpg.exceptions import ProtocolViolationError

        class _FakeState:
            name = "CLOSED"

        class _FakeBreaker:
            state = _FakeState()
            record_failure_called = False

            def record_failure(self):
                self.record_failure_called = True

        fake_breaker = _FakeBreaker()
        monkeypatch.setattr(failover, "postgres_circuit_breaker", fake_breaker)

        with pytest.raises(ProtocolViolationError):
            async with failover.get_resilient_session():
                raise ProtocolViolationError("pgbouncer cannot connect to server")

        assert fake_breaker.record_failure_called is True


class TestSyncQueueListener:
    """The before_commit event hook: a write to the SQLite mirror while
    failover_active=True must produce a _sync_queue row in the SAME
    transaction (an earlier after_commit design failed live -- 'session
    is in committed state', see failover.py's docstring)."""

    @pytest.mark.asyncio
    async def test_failover_write_queues_a_sync_entry(self):
        await failover._ensure_fallback_schema()
        lic_id = uuid.uuid4()

        async with failover._FallbackSessionLocal() as session:
            session.info["failover_active"] = True
            lic = License(id=lic_id, license_key=f"QUEUE-TEST-{lic_id}",
                          user_id="queue@test.com",
                          plan_type=PlanType.STARTER, status="active")
            session.add(lic)
            await session.commit()

        from sqlalchemy import select
        async with failover._FallbackSessionLocal() as session:
            rows = (await session.execute(
                select(failover.SyncQueueEntry).where(
                    failover.SyncQueueEntry.table_name == "licenses",
                    failover.SyncQueueEntry.pk_value == str(lic_id),
                )
            )).scalars().all()
            assert len(rows) == 1
            assert rows[0].synced == 0
            # Mark synced so this queue entry (and the mirror's own copy of
            # the row) never gets swept up by a LATER reconcile call in this
            # same module-scoped mirror db -- reconcile_fallback_to_primary()
            # processes the whole pending queue, not just one caller's rows.
            rows[0].synced = 1
            await session.commit()

    @pytest.mark.asyncio
    async def test_non_failover_write_does_not_queue(self):
        """A normal (non-outage) write to the mirror engine directly
        (session.info not marked failover_active) must NOT be queued --
        the listener is scoped to actual failover writes only."""
        await failover._ensure_fallback_schema()
        lic_id = uuid.uuid4()

        async with failover._FallbackSessionLocal() as session:
            lic = License(id=lic_id, license_key=f"NOFLAG-TEST-{lic_id}",
                          user_id="noflag@test.com",
                          plan_type=PlanType.STARTER, status="active")
            session.add(lic)
            await session.commit()

        from sqlalchemy import select
        async with failover._FallbackSessionLocal() as session:
            rows = (await session.execute(
                select(failover.SyncQueueEntry).where(
                    failover.SyncQueueEntry.pk_value == str(lic_id),
                )
            )).scalars().all()
        assert len(rows) == 0


class TestReconcileLastWriteWins:
    """Real Postgres test (per test_billing_phase5.py's
    TestSubscriptionRepoPlanUpdate precedent: a fully-mocked session
    hides exactly this class of bug). Proves reconcile_fallback_to_primary()
    actually pushes an outage-era write to real Postgres, and that a
    Postgres-side row that is newer than the local one wins instead."""

    @pytest.mark.asyncio
    async def test_local_write_reaches_real_postgres(self):
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text, select

        # Each pytest-asyncio test function gets its own event loop, but
        # AsyncSessionLocal's engine pool is a module-level singleton bound
        # to whichever loop created it first -- dispose() forces a fresh
        # pool on THIS test's loop (same pattern as test_billing_phase5.py's
        # TestSubscriptionRepoPlanUpdate).
        await engine.dispose()

        test_key = f"K328-RECONCILE-{uuid.uuid4()}"
        lic_id = uuid.uuid4()

        await failover._ensure_fallback_schema()
        async with failover._FallbackSessionLocal() as session:
            session.info["failover_active"] = True
            lic = License(id=lic_id, license_key=test_key,
                          user_id="reconcile-unit@test.com",
                          plan_type=PlanType.STARTER, status="active")
            session.add(lic)
            await session.commit()

        summary = await failover.reconcile_fallback_to_primary()
        assert summary["failed"] == 0
        assert summary["synced"] >= 1

        try:
            async with AsyncSessionLocal() as pg_session:
                row = (await pg_session.execute(
                    select(License).where(License.license_key == test_key)
                )).scalar_one_or_none()
                assert row is not None, "outage-era write never reached real Postgres"
                assert str(row.id) == str(lic_id)
        finally:
            async with AsyncSessionLocal() as pg_session:
                await pg_session.execute(
                    sql_text("DELETE FROM licenses WHERE license_key = :k"),
                    {"k": test_key},
                )
                await pg_session.commit()

    @pytest.mark.asyncio
    async def test_newer_postgres_row_wins_over_stale_local_write(self):
        """last-write-wins: if the SAME row already exists in Postgres
        with a NEWER updated_at than the local (outage-era) copy, the
        local write is discarded -- partner's explicit, accepted
        trade-off (no manual conflict queue)."""
        from datetime import datetime, timedelta, timezone
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text, select

        await engine.dispose()

        test_key = f"K328-LWW-{uuid.uuid4()}"
        lic_id = uuid.uuid4()
        old_time = datetime.now(timezone.utc) - timedelta(hours=2)
        new_time = datetime.now(timezone.utc)

        # Real Postgres already has a NEWER row (as if an admin edited
        # it there after the outage write happened locally).
        async with AsyncSessionLocal() as pg_session:
            pg_session.add(License(
                id=lic_id, license_key=test_key, user_id="pg-wins@test.com",
                plan_type=PlanType.PROFESSIONAL, status="active",
                updated_at=new_time,
            ))
            await pg_session.commit()

        try:
            await failover._ensure_fallback_schema()
            async with failover._FallbackSessionLocal() as session:
                session.info["failover_active"] = True
                lic = License(id=lic_id, license_key=test_key,
                              user_id="stale-local@test.com",
                              plan_type=PlanType.STARTER, status="active",
                              updated_at=old_time)
                session.add(lic)
                await session.commit()

            summary = await failover.reconcile_fallback_to_primary()
            assert summary["skipped_newer_in_pg"] >= 1

            async with AsyncSessionLocal() as pg_session:
                row = (await pg_session.execute(
                    select(License).where(License.license_key == test_key)
                )).scalar_one_or_none()
                assert row is not None
                assert row.user_id == "pg-wins@test.com", \
                    "the newer Postgres row should NOT have been overwritten by the stale local write"
        finally:
            async with AsyncSessionLocal() as pg_session:
                await pg_session.execute(
                    sql_text("DELETE FROM licenses WHERE license_key = :k"),
                    {"k": test_key},
                )
                await pg_session.commit()


class TestExportPrimaryToFallback:
    """Real Postgres -> real SQLite mirror. Confirms the daily
    warm-mirror export actually copies a known row across, not just
    that it runs without raising."""

    @pytest.mark.asyncio
    async def test_known_row_appears_in_mirror_after_export(self):
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text, select

        await engine.dispose()

        test_key = f"K328-EXPORT-{uuid.uuid4()}"
        lic_id = uuid.uuid4()

        async with AsyncSessionLocal() as pg_session:
            pg_session.add(License(
                id=lic_id, license_key=test_key, user_id="export-unit@test.com",
                plan_type=PlanType.STARTER, status="active",
            ))
            await pg_session.commit()

        try:
            counts = await failover.export_primary_to_fallback()
            assert counts.get("licenses", 0) >= 1

            async with failover._FallbackSessionLocal() as fb_session:
                row = (await fb_session.execute(
                    select(License).where(License.license_key == test_key)
                )).scalar_one_or_none()
                assert row is not None, "exported row not found in SQLite mirror"
                assert row.user_id == "export-unit@test.com"
        finally:
            async with AsyncSessionLocal() as pg_session:
                await pg_session.execute(
                    sql_text("DELETE FROM licenses WHERE license_key = :k"),
                    {"k": test_key},
                )
                await pg_session.commit()
