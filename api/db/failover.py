"""
K-328 (19.09.2026, audit/findings/K.md) — Postgres -> local SQLite
failover for the critical client tables: licenses, subscriptions, users,
module_results (history).

Context: partner asked for automatic failover so client data keeps
writing locally if Postgres becomes unreachable, syncing back once it
recovers. An investigation found a real, detailed implementation in
holomisha/server/utils/ (database_manager.py etc.) -- but it never
actually ran in the live deployment (psycopg2 missing in that
container, confirmed live via ModuleNotFoundError on import) and is
scoped to holomisha's own unrelated `nova_proof` database, not this
one. Partner's decision: abandon that code, build fresh here.

Honest limitation (unlike holomisha's doc, which claimed "zero
interruption" -- not re-making that claim): this can only pick the
right engine BEFORE a caller's session block starts. If Postgres dies
mid-transaction, that ONE call still fails -- there is no way to
transparently re-run a caller's own statements against SQLite once an
exception has already propagated out of an `async with` block. What
this DOES guarantee: the failure is recorded to the shared circuit
breaker (api/db/database.py::postgres_circuit_breaker), so every
subsequent call is routed straight to SQLite without attempting --
and failing against -- Postgres again.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator, Optional

from asyncpg.exceptions import PostgresConnectionError
from sqlalchemy import Column, DateTime, Integer, String, select
from sqlalchemy.event import listens_for
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

from api.db.database import AsyncSessionLocal, Base, postgres_circuit_breaker
from api.db.models import License, ModuleResult, Subscription, User

logger = logging.getLogger(__name__)

# ── The 4 tables the partner chose: "критичні для клієнта" ─────────────────
CRITICAL_MODELS = (License, Subscription, User, ModuleResult)
CRITICAL_TABLES_BY_NAME = {m.__tablename__: m for m in CRITICAL_MODELS}

# ── Local SQLite mirror engine (separate from the shared `Base`'s Postgres
# engine in api/db/database.py -- this is its OWN engine instance, reusing
# the SAME table/column definitions so the schema is provably identical) ──
_FALLBACK_DB_PATH = os.getenv("FAILOVER_DB_PATH", "data/failover_fallback.db")
_fallback_engine = create_async_engine(
    f"sqlite+aiosqlite:///{_FALLBACK_DB_PATH}",
    connect_args={"check_same_thread": False},
)
_FallbackSessionLocal = async_sessionmaker(
    _fallback_engine, class_=AsyncSession, expire_on_commit=False,
)

# ── Local-only bookkeeping table (never exists in Postgres -- separate
# declarative base so it's never picked up by Alembic/Base.metadata for
# the primary database). ────────────────────────────────────────────────
_FallbackBase = declarative_base()


class SyncQueueEntry(_FallbackBase):
    """One row per object written to the SQLite mirror while Postgres was
    down -- what the recovery sync (local -> Postgres) walks."""
    __tablename__ = "_sync_queue"

    id = Column(Integer, primary_key=True, autoincrement=True)
    table_name = Column(String(100), nullable=False, index=True)
    pk_value = Column(String(64), nullable=False)
    written_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    synced = Column(Integer, nullable=False, default=0)  # 0/1 -- sqlite has no real bool


_schema_ready = False


async def _ensure_fallback_schema() -> None:
    """Create the mirror's 4 critical tables + the sync queue, once."""
    global _schema_ready
    if _schema_ready:
        return
    async with _fallback_engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(
                sync_conn, tables=[m.__table__ for m in CRITICAL_MODELS],
            )
        )
        await conn.run_sync(_FallbackBase.metadata.create_all)
    _schema_ready = True
    logger.info("Failover mirror schema ready: %s", _FALLBACK_DB_PATH)


def _pk_value(obj) -> Optional[str]:
    """Best-effort primary key extraction -- all 4 critical models use a
    single `id` column (Uuid on License/ModuleResult, Integer autoincrement
    on User/Subscription), but this stays generic rather than hardcoding
    that, in case a future critical table doesn't."""
    try:
        pk = obj.__mapper__.primary_key
        if len(pk) != 1:
            return None
        val = getattr(obj, pk[0].name, None)
        return str(val) if val is not None else None
    except Exception:
        return None


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """SQLite has no real timezone type -- a `DateTime(timezone=True)`
    column round-trips as a NAIVE datetime once it comes back out of the
    SQLite mirror, even though the Postgres side of the same comparison
    stays timezone-AWARE. Comparing the two directly crashes with
    "can't compare offset-naive and offset-aware datetimes" (K-328,
    caught live via reconcile_fallback_to_primary()'s own test). Every
    value that ends up naive here was written as UTC in the first place
    (datetime.now(timezone.utc), or copied from a Postgres row), so it's
    safe to just stamp the UTC tzinfo back on."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _coerce_pk(pk_col, pk_str: str):
    """Convert a SyncQueueEntry.pk_value string back to the type the
    column actually needs for a WHERE comparison -- Uuid columns need a
    real uuid.UUID (SQLAlchemy's type processor calls .hex on the bound
    value), plain strings crash with 'str' object has no attribute 'hex'
    (K-328, caught live via reconcile_fallback_to_primary()'s own smoke
    test)."""
    import uuid as _uuid
    try:
        py_type = pk_col.type.python_type
    except NotImplementedError:
        return pk_str
    if py_type is _uuid.UUID:
        return _uuid.UUID(pk_str)
    if py_type is int:
        return int(pk_str)
    return pk_str


def _register_sync_queue_listener() -> None:
    """SQLAlchemy `before_commit` on fallback sessions: capture new/dirty
    critical-table objects AND insert their _sync_queue bookkeeping row in
    the SAME event, while the transaction is still open -- an `after_commit`
    split (tried first, K-328 live test caught it) fails outright: the
    session is already in 'committed' state by then and refuses to emit
    more SQL. flush() has already run by the time before_commit fires (part
    of commit()'s own machinery), so autoincrement PKs on freshly-inserted
    User/Subscription rows are already populated here."""

    @listens_for(AsyncSession.sync_session_class, "before_commit")
    def _snapshot_and_queue(session):
        if not session.info.get("failover_active"):
            return
        touched = list(session.new) + list(session.dirty)
        if not touched:
            return
        try:
            conn = session.connection()
            now = datetime.now(timezone.utc)
            for obj in touched:
                table_name = getattr(obj, "__tablename__", None)
                if table_name not in CRITICAL_TABLES_BY_NAME:
                    continue
                pk = _pk_value(obj)
                if pk is None:
                    continue
                conn.execute(
                    SyncQueueEntry.__table__.insert().values(
                        table_name=table_name, pk_value=pk,
                        written_at=now, synced=0,
                    )
                )
        except Exception as exc:  # pragma: no cover - best-effort bookkeeping
            logger.error("Failed to record sync-queue entry: %s", exc)


_register_sync_queue_listener()


@asynccontextmanager
async def get_resilient_session() -> AsyncIterator[AsyncSession]:
    """Drop-in replacement for `async with AsyncSessionLocal() as session:`
    used by the 4-5 route files that touch critical tables (license.py,
    subscriptions.py, compute_history.py, auth.py, admin_contracts.py).
    Caller manages commit/rollback exactly as before -- this only decides
    WHICH engine the session is bound to.
    """
    breaker = postgres_circuit_breaker
    if breaker is not None and breaker.state.name == "OPEN":
        await _ensure_fallback_schema()
        async with _FallbackSessionLocal() as session:
            session.info["failover_active"] = True
            yield session
        return

    session = AsyncSessionLocal()
    try:
        yield session
    except (OperationalError, DBAPIError, PostgresConnectionError) as e:
        # K-328 (19.09.2026, audit/findings/K.md), caught live via the
        # plan's own required stop-absolute-postgres verification: a
        # pgbouncer-relayed connection failure (backend down, pgbouncer
        # itself still up) surfaces as a RAW asyncpg.exceptions.
        # ProtocolViolationError -- a PostgresConnectionError subclass --
        # NOT wrapped in sqlalchemy.exc.OperationalError/DBAPIError the
        # way a normal query error would be. Without this branch, every
        # such failure silently skipped record_failure() entirely and the
        # breaker never opened, no matter how many requests failed.
        if breaker is not None:
            breaker.record_failure()
        logger.warning(
            "Postgres session failed (%s); circuit breaker updated -- "
            "next call routes to the SQLite mirror.",
            e.__class__.__name__,
        )
        raise
    else:
        if breaker is not None:
            breaker.record_success()
    finally:
        await session.close()


async def get_sync_queue_backlog() -> int:
    """How many local writes are still waiting to reach Postgres --
    surfaced by GET /admin/db-failover-status."""
    await _ensure_fallback_schema()
    async with _FallbackSessionLocal() as session:
        result = await session.execute(
            select(SyncQueueEntry).where(SyncQueueEntry.synced == 0)
        )
        return len(result.scalars().all())


async def reconcile_fallback_to_primary() -> dict:
    """Recovery sync (local -> Postgres), last-write-wins by `updated_at`.
    Call this once, right after the circuit breaker transitions back to
    CLOSED (see api/db/database.py's record_success() call sites) -- not on
    a timer. Returns a small summary dict for logging/the status endpoint.
    """
    await _ensure_fallback_schema()
    synced, skipped_newer_in_pg, failed = 0, 0, 0

    async with _FallbackSessionLocal() as fb_session:
        pending = (await fb_session.execute(
            select(SyncQueueEntry).where(SyncQueueEntry.synced == 0)
        )).scalars().all()

        for entry in pending:
            model = CRITICAL_TABLES_BY_NAME.get(entry.table_name)
            if model is None:
                entry.synced = 1
                continue
            pk_col = model.__mapper__.primary_key[0]
            pk_value = _coerce_pk(pk_col, entry.pk_value)
            local_row = (await fb_session.execute(
                select(model).where(pk_col == pk_value)
            )).scalar_one_or_none()
            if local_row is None:
                entry.synced = 1  # row no longer exists locally, nothing to push
                continue

            try:
                async with AsyncSessionLocal() as pg_session:
                    pg_row = (await pg_session.execute(
                        select(model).where(pk_col == pk_value)
                    )).scalar_one_or_none()

                    local_updated = _as_utc(getattr(local_row, "updated_at", None) or getattr(local_row, "created_at", None))
                    pg_updated = _as_utc(getattr(pg_row, "updated_at", None)) if pg_row else None

                    if pg_row is not None and pg_updated is not None and local_updated is not None:
                        # last-write-wins: if Postgres's own copy is newer,
                        # the local (during-outage) write loses -- partner's
                        # explicit, accepted trade-off (K-328 plan).
                        if pg_updated >= local_updated:
                            skipped_newer_in_pg += 1
                            entry.synced = 1
                            continue

                    values = {
                        c.name: getattr(local_row, c.name)
                        for c in model.__table__.columns
                        if c.name != pk_col.name
                    }
                    if pg_row is not None:
                        for k, v in values.items():
                            setattr(pg_row, k, v)
                    else:
                        pg_session.add(model(**{pk_col.name: getattr(local_row, pk_col.name), **values}))
                    await pg_session.commit()
                entry.synced = 1
                synced += 1
            except Exception as exc:
                logger.error(
                    "Reconciliation failed for %s pk=%s: %s",
                    entry.table_name, entry.pk_value, exc,
                )
                failed += 1

        await fb_session.commit()

    summary = {"synced": synced, "skipped_newer_in_pg": skipped_newer_in_pg, "failed": failed}
    logger.info("Fallback -> primary reconciliation: %s", summary)
    return summary


async def export_primary_to_fallback() -> dict:
    """Daily warm-mirror export (Postgres -> local): keeps the SQLite
    mirror from going stale by more than ~24h between real outages. Same
    APScheduler pattern as api/utils/notification_scheduler.py."""
    await _ensure_fallback_schema()
    counts: dict[str, int] = {}

    async with AsyncSessionLocal() as pg_session:
        async with _FallbackSessionLocal() as fb_session:
            for model in CRITICAL_MODELS:
                rows = (await pg_session.execute(select(model))).scalars().all()
                pk_col = model.__mapper__.primary_key[0]
                n = 0
                for row in rows:
                    pk_val = getattr(row, pk_col.name)
                    existing = (await fb_session.execute(
                        select(model).where(pk_col == pk_val)
                    )).scalar_one_or_none()
                    values = {c.name: getattr(row, c.name) for c in model.__table__.columns}
                    if existing is not None:
                        for k, v in values.items():
                            setattr(existing, k, v)
                    else:
                        fb_session.add(model(**values))
                    n += 1
                counts[model.__tablename__] = n
            await fb_session.commit()

    logger.info("Warm-mirror export (primary -> fallback): %s", counts)
    return counts


# ── Daily warm-mirror export scheduler (same APScheduler pattern as
# api/utils/notification_scheduler.py -- started/stopped from
# api/gateway.py's lifespan, guarded by the same TEST_MODE check). ─────────
_EXPORT_INTERVAL_HOURS = 24
_export_scheduler = None


def _try_acquire_export_lock() -> bool:
    """Same best-effort Redis SET-NX lock as notification_scheduler.py's
    _try_acquire_lock() -- Dockerfile.prod runs 4 gunicorn workers, each
    importing this module independently; only one worker's timer should
    actually run a given daily export."""
    try:
        from core.redis_cache import get_cache
        cache = get_cache()
        if cache.client is None:
            return True
        return bool(cache.client.set(
            "scheduler_lock:failover_export", "1", nx=True,
            ex=_EXPORT_INTERVAL_HOURS * 3600 - 60,
        ))
    except Exception as e:
        logger.warning("failover: export lock acquisition failed (%r), proceeding anyway", e)
        return True


async def _scheduled_export_job() -> None:
    if not _try_acquire_export_lock():
        return
    try:
        await export_primary_to_fallback()
    except Exception as e:
        logger.error("failover: scheduled warm-mirror export failed: %r", e, exc_info=True)


def start_failover_export_scheduler() -> None:
    global _export_scheduler
    if _export_scheduler is not None:
        return
    from datetime import datetime as _datetime
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    _export_scheduler = AsyncIOScheduler()
    _export_scheduler.add_job(
        _scheduled_export_job, "interval", hours=_EXPORT_INTERVAL_HOURS,
        id="failover_export_primary_to_fallback",
        next_run_time=_datetime.now(),  # warm the mirror immediately on
        # startup too, not just 24h later -- an outage minutes after boot
        # should still find a populated mirror, not an empty one.
    )
    _export_scheduler.start()
    logger.info("failover: warm-mirror export scheduler started (every %sh)", _EXPORT_INTERVAL_HOURS)


def shutdown_failover_export_scheduler() -> None:
    global _export_scheduler
    if _export_scheduler is not None:
        _export_scheduler.shutdown(wait=False)
        _export_scheduler = None
