"""SQLite-backed webhook event queue — pure stdlib, no external deps."""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class WebhookQueue:
    """Persistent webhook event queue backed by SQLite.

    Thread-safe via per-instance lock. Multiple workers can call
    get_pending / mark_delivered concurrently — SQLite WAL prevents corruption.

    Schema:
        id           INTEGER PRIMARY KEY AUTOINCREMENT
        event_type   TEXT        e.g. "key.usage", "sandbox.compute", "key.revoked"
        key_id       TEXT        developer API key that triggered the event
        webhook_url  TEXT        destination URL (HTTPS)
        webhook_secret TEXT      HMAC-SHA256 signing secret (may be NULL)
        payload      TEXT        JSON-encoded event payload
        status       TEXT        pending | delivered | failed
        retry_count  INTEGER     0-based, max = MAX_RETRIES
        next_retry_at TEXT       ISO-8601 UTC — only deliver after this time
        last_error   TEXT        last delivery error (if any)
        created_at   TEXT        ISO-8601 UTC
        delivered_at TEXT        ISO-8601 UTC (NULL until delivered)
    """

    MAX_RETRIES = 3

    def __init__(self, db_path: str | None = None) -> None:
        if db_path is None:
            db_path = str(Path(__file__).parent.parent.parent / "data" / "webhooks.db")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._path = db_path
        self._lock = threading.Lock()
        self._init_db()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS webhook_events (
                    id             INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type     TEXT    NOT NULL,
                    key_id         TEXT    NOT NULL,
                    webhook_url    TEXT    NOT NULL,
                    webhook_secret TEXT,
                    payload        TEXT    NOT NULL,
                    status         TEXT    NOT NULL DEFAULT 'pending',
                    retry_count    INTEGER NOT NULL DEFAULT 0,
                    next_retry_at  TEXT    NOT NULL,
                    last_error     TEXT,
                    created_at     TEXT    NOT NULL,
                    delivered_at   TEXT
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_status_retry ON webhook_events (status, next_retry_at)"
            )

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self._path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def enqueue(
        self,
        event_type: str,
        key_id: str,
        payload: dict[str, Any],
        webhook_url: str,
        webhook_secret: str | None = None,
    ) -> int:
        """Add an event to the queue. Returns the new event ID."""
        now = _utcnow()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO webhook_events
                    (event_type, key_id, webhook_url, webhook_secret,
                     payload, status, retry_count, next_retry_at, created_at)
                VALUES (?, ?, ?, ?, ?, 'pending', 0, ?, ?)
                """,
                (
                    event_type,
                    key_id,
                    webhook_url,
                    webhook_secret,
                    json.dumps(payload),
                    now,
                    now,
                ),
            )
            return cur.lastrowid

    def mark_delivered(self, event_id: int) -> None:
        now = _utcnow()
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE webhook_events SET status='delivered', delivered_at=? WHERE id=?",
                (now, event_id),
            )

    def mark_failed(self, event_id: int, error: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE webhook_events SET status='failed', last_error=? WHERE id=?",
                (error[:500], event_id),
            )

    def schedule_retry(self, event_id: int, delay_seconds: int, error: str = "") -> None:
        """Increment retry_count and schedule next attempt."""
        import time
        next_at = datetime.fromtimestamp(
            time.time() + delay_seconds, tz=timezone.utc
        ).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE webhook_events
                SET retry_count = retry_count + 1,
                    next_retry_at = ?,
                    last_error = ?
                WHERE id = ?
                """,
                (next_at, error[:500], event_id),
            )

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_pending(self, limit: int = 50) -> list[dict]:
        """Return events ready for delivery (status=pending, next_retry_at ≤ now)."""
        now = _utcnow()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM webhook_events
                WHERE status = 'pending'
                  AND next_retry_at <= ?
                  AND retry_count < ?
                ORDER BY created_at
                LIMIT ?
                """,
                (now, self.MAX_RETRIES, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def stats(self) -> dict:
        """Queue statistics for monitoring."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) FILTER (WHERE status='pending')   AS pending,
                    COUNT(*) FILTER (WHERE status='delivered') AS delivered,
                    COUNT(*) FILTER (WHERE status='failed')    AS failed
                FROM webhook_events
                """
            ).fetchone()
        return dict(row) if row else {"pending": 0, "delivered": 0, "failed": 0}

    def all_events(self, limit: int = 200) -> list[dict]:
        """Return all events (for testing / admin inspection)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM webhook_events ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()
