"""
A.B.S.O.L.U.T.E. License Server — Unified Database Abstraction
===============================================================
Auto-detects backend from DATABASE_URL:

  sqlite:///path/to/file.db   → SQLiteBackend  (development)
  postgresql://...            → PostgresBackend (production)

Both backends expose the same async interface:
  db.fetchrow(sql, *params)  → dict | None
  db.fetchval(sql, *params)  → scalar | None
  db.execute(sql, *params)   → None
  db.fetchall(sql, *params)  → list[dict]

Usage in FastAPI routes (via Depends):
  async def my_route(db: Database = Depends(get_db)): ...

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

from __future__ import annotations

import os
import re
import asyncio
import sqlite3
import logging
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Thread pool for running synchronous SQLite calls in async context
_sqlite_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="sqlite")


# ── Abstract interface ─────────────────────────────────────────────────────────

class Database(ABC):
    """Async database interface — same API for SQLite and PostgreSQL."""

    @abstractmethod
    async def fetchrow(self, sql: str, *params) -> Optional[Dict[str, Any]]:
        """Return first matching row as dict, or None."""

    @abstractmethod
    async def fetchval(self, sql: str, *params) -> Any:
        """Return single scalar value from first row, or None."""

    @abstractmethod
    async def execute(self, sql: str, *params) -> None:
        """Execute a statement (INSERT / UPDATE / DELETE)."""

    @abstractmethod
    async def fetchall(self, sql: str, *params) -> List[Dict[str, Any]]:
        """Return all matching rows as list of dicts."""

    @abstractmethod
    async def close(self) -> None:
        """Release resources."""


# ── SQLite backend (development) ──────────────────────────────────────────────

def _sqlite_path_from_url(url: str) -> str:
    """Extract file path from sqlite:///path/to/file.db URL."""
    # sqlite:///relative  or  sqlite:////absolute
    m = re.match(r"sqlite:///(.+)", url)
    if m:
        return m.group(1)
    # fallback: treat url as raw path
    return url


class SQLiteBackend(Database):
    """
    Async wrapper over synchronous sqlite3.
    Runs blocking calls in a ThreadPoolExecutor so FastAPI routes
    remain non-blocking while still using the standard library.
    """

    def __init__(self, db_path: str):
        self._path = db_path
        self._conn: Optional[sqlite3.Connection] = None
        self._lock = asyncio.Lock()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = self._connect()
        return self._conn

    async def _run(self, fn, *args):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(_sqlite_executor, fn, *args)

    def _to_dict(self, row) -> Optional[Dict[str, Any]]:
        if row is None:
            return None
        return dict(row)

    # Translate PostgreSQL $1/$2/... placeholders to SQLite ?/?/...
    @staticmethod
    def _adapt_sql(sql: str) -> str:
        return re.sub(r"\$\d+", "?", sql)

    async def fetchrow(self, sql: str, *params) -> Optional[Dict[str, Any]]:
        sql = self._adapt_sql(sql)

        def _do():
            cur = self._get_conn().cursor()
            cur.execute(sql, params)
            return self._to_dict(cur.fetchone())

        async with self._lock:
            return await self._run(_do)

    async def fetchval(self, sql: str, *params) -> Any:
        row = await self.fetchrow(sql, *params)
        if row is None:
            return None
        return next(iter(row.values()), None)

    async def execute(self, sql: str, *params) -> None:
        sql = self._adapt_sql(sql)

        def _do():
            conn = self._get_conn()
            conn.execute(sql, params)
            conn.commit()

        async with self._lock:
            await self._run(_do)

    async def fetchall(self, sql: str, *params) -> List[Dict[str, Any]]:
        sql = self._adapt_sql(sql)

        def _do():
            cur = self._get_conn().cursor()
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

        async with self._lock:
            return await self._run(_do)

    async def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None


# ── PostgreSQL backend (production) ───────────────────────────────────────────

class PostgresBackend(Database):
    """Thin async wrapper over asyncpg pool."""

    def __init__(self, pool):  # asyncpg.Pool
        self._pool = pool

    async def fetchrow(self, sql: str, *params) -> Optional[Dict[str, Any]]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(sql, *params)
            return dict(row) if row else None

    async def fetchval(self, sql: str, *params) -> Any:
        async with self._pool.acquire() as conn:
            return await conn.fetchval(sql, *params)

    async def execute(self, sql: str, *params) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(sql, *params)

    async def fetchall(self, sql: str, *params) -> List[Dict[str, Any]]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
            return [dict(r) for r in rows]

    async def close(self) -> None:
        await self._pool.close()


# ── Factory ───────────────────────────────────────────────────────────────────

async def create_database(database_url: Optional[str] = None) -> Database:
    """
    Auto-detect backend from DATABASE_URL and return a ready Database.

    SQLite  → immediate (no async init needed)
    Postgres → creates asyncpg connection pool
    """
    if database_url is None:
        database_url = os.getenv("DATABASE_URL", "")

    if not database_url or database_url.startswith("sqlite"):
        # Development: SQLite
        if database_url.startswith("sqlite"):
            path = _sqlite_path_from_url(database_url)
        else:
            # Fallback default path
            project_root = os.path.dirname(os.path.dirname(__file__))
            path = os.path.join(project_root, "data", "license_server.db")

        logger.info(f"[DB] Using SQLite backend: {path}")
        backend = SQLiteBackend(path)
        # Touch connection to surface errors early
        backend._get_conn()
        return backend

    # Production: PostgreSQL
    try:
        import asyncpg
        pool = await asyncpg.create_pool(
            dsn=database_url,
            min_size=5,
            max_size=20,
            command_timeout=60,
        )
        logger.info("[DB] Using PostgreSQL backend")
        return PostgresBackend(pool)
    except ImportError:
        raise RuntimeError(
            "asyncpg is required for PostgreSQL backend. "
            "Install with: pip install asyncpg"
        )
