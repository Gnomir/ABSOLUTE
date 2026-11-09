# -*- coding: utf-8 -*-
"""
decision_store.py — Persistent store for /v1/decide HTTP API artifacts.

NOT to be confused with :mod:`aqoe_engine.ledger`, which is the DDLA
closed-loop hash-chain (in-memory, blockchain-style, JSON-lines). This module
is the **operational** audit store for the Guardian HTTP endpoints — an
append-only SQLite database keyed by ``decision_id``, holding every decision
produced via ``POST /v1/decide``.

Why two stores
--------------
* The DDLA ``Ledger`` records *provenance + passport + attestation* for a
  closed-loop compute (internal architecture).
* The ``DecisionStore`` records *client requests and returned artifacts* for
  the HTTP API surface (product architecture). Both are required by EU AI Act
  Article 12 (Record-Keeping) but answer different audit questions:
  - "Was the compute reproducible against the kernel?"       -> DDLA ledger
  - "What did client X receive on date Y, and can we prove it?" -> Decision store

Schema
------
* One row per decision.
* ``decision_id`` is a stable identifier derived from the request; re-submitting
  the same inputs yields the same ``decision_id`` (idempotent).
* Both the sanitized *public* artifact (what the client saw over HTTP) and the
  unsanitized *internal* artifact (full identity chain — for authenticated
  auditor access) are stored.
* ``reproducibility_hash`` is bit-identical to what ``/v1/decide`` returned.

Stdlib-only. No SQLAlchemy, no ORM. Thread-safe via per-connection caching.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


DEFAULT_DB_PATH = "data/guardian_decisions.sqlite"


_SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
    decision_id            TEXT PRIMARY KEY,
    timestamp_utc          TEXT NOT NULL,
    domain                 TEXT NOT NULL,
    reproducibility_hash   TEXT NOT NULL,
    score                  REAL NOT NULL,
    n_eff                  REAL NOT NULL,
    engine_qubits          INTEGER NOT NULL,
    dominant_factor        TEXT NOT NULL,
    input_json             TEXT NOT NULL,
    public_decision_json   TEXT NOT NULL,
    internal_explain_json  TEXT NOT NULL,
    created_at             TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_dec_domain    ON decisions(domain);
CREATE INDEX IF NOT EXISTS idx_dec_timestamp ON decisions(timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_dec_hash      ON decisions(reproducibility_hash);

CREATE TABLE IF NOT EXISTS challenges (
    challenge_id     TEXT PRIMARY KEY,
    decision_id      TEXT NOT NULL,
    domain           TEXT NOT NULL,
    opened_at_utc    TEXT NOT NULL,
    opened_by        TEXT NOT NULL,
    feature_name     TEXT NOT NULL,
    proposed_value   REAL NOT NULL,
    rationale        TEXT NOT NULL,
    p_original       REAL NOT NULL,
    p_proposed       REAL NOT NULL,
    delta_p          REAL NOT NULL,
    valid            INTEGER NOT NULL,
    status           TEXT NOT NULL DEFAULT 'open',
    answered_at_utc  TEXT,
    answer_from      TEXT,
    answer_text      TEXT,
    closed_at_utc    TEXT,
    sla_days         INTEGER NOT NULL DEFAULT 14,
    escalated        INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT NOT NULL,
    FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
);

CREATE INDEX IF NOT EXISTS idx_ch_status ON challenges(status);
CREATE INDEX IF NOT EXISTS idx_ch_domain ON challenges(domain);
CREATE INDEX IF NOT EXISTS idx_ch_decision ON challenges(decision_id);
"""


class DecisionStore:
    """SQLite-backed persistent store for HTTP decision artifacts."""

    def __init__(self, db_path: str | os.PathLike = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        with self._conn() as c:
            c.executescript(_SCHEMA)
            c.commit()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self.db_path), timeout=15.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            self._local.conn = conn
        yield conn

    # ── Write ─────────────────────────────────────────────────────────────
    def save(
        self,
        *,
        decision_id: str,
        timestamp_utc: str,
        domain: str,
        reproducibility_hash: str,
        score: float,
        n_eff: float,
        engine_qubits: int,
        dominant_factor: str,
        input_payload: Dict[str, Any],
        public_decision: Dict[str, Any],
        internal_explanation: Dict[str, Any],
    ) -> None:
        """Insert one decision row (idempotent on decision_id)."""
        if not decision_id:
            raise ValueError("decision_id required")
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as c:
            c.execute(
                """
                INSERT OR IGNORE INTO decisions (
                    decision_id, timestamp_utc, domain, reproducibility_hash,
                    score, n_eff, engine_qubits, dominant_factor,
                    input_json, public_decision_json, internal_explain_json,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision_id,
                    timestamp_utc,
                    domain,
                    reproducibility_hash,
                    float(score),
                    float(n_eff),
                    int(engine_qubits),
                    dominant_factor,
                    json.dumps(input_payload, default=str, sort_keys=True),
                    json.dumps(public_decision, default=str, sort_keys=True),
                    json.dumps(internal_explanation, default=str, sort_keys=True),
                    now,
                ),
            )
            c.commit()

    # ── Read ──────────────────────────────────────────────────────────────
    def get(self, decision_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM decisions WHERE decision_id = ?", (decision_id,)
            ).fetchone()
        if row is None:
            return None
        return {
            "decision_id": row["decision_id"],
            "timestamp_utc": row["timestamp_utc"],
            "domain": row["domain"],
            "reproducibility_hash": row["reproducibility_hash"],
            "score": row["score"],
            "n_eff": row["n_eff"],
            "engine_qubits": row["engine_qubits"],
            "dominant_factor": row["dominant_factor"],
            "input_payload": json.loads(row["input_json"]),
            "public_decision": json.loads(row["public_decision_json"]),
            "internal_explanation": json.loads(row["internal_explain_json"]),
            "created_at": row["created_at"],
        }

    def list_recent(
        self,
        *,
        limit: int = 100,
        domain: Optional[str] = None,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        limit = max(1, min(int(limit), 1000))
        offset = max(0, int(offset))
        with self._conn() as c:
            if domain:
                rows = c.execute(
                    """
                    SELECT decision_id, timestamp_utc, domain,
                           reproducibility_hash, score, n_eff, engine_qubits,
                           dominant_factor
                    FROM decisions WHERE domain = ?
                    ORDER BY timestamp_utc DESC LIMIT ? OFFSET ?
                    """,
                    (domain, limit, offset),
                ).fetchall()
            else:
                rows = c.execute(
                    """
                    SELECT decision_id, timestamp_utc, domain,
                           reproducibility_hash, score, n_eff, engine_qubits,
                           dominant_factor
                    FROM decisions
                    ORDER BY timestamp_utc DESC LIMIT ? OFFSET ?
                    """,
                    (limit, offset),
                ).fetchall()
        return [dict(r) for r in rows]

    def stats(self) -> Dict[str, Any]:
        with self._conn() as c:
            total = c.execute("SELECT COUNT(*) FROM decisions").fetchone()[0]
            by_domain_rows = c.execute(
                "SELECT domain, COUNT(*) AS n FROM decisions GROUP BY domain"
            ).fetchall()
            oldest = c.execute(
                "SELECT MIN(timestamp_utc) FROM decisions"
            ).fetchone()[0]
            newest = c.execute(
                "SELECT MAX(timestamp_utc) FROM decisions"
            ).fetchone()[0]
        return {
            "total_decisions": int(total),
            "by_domain": {r["domain"]: int(r["n"]) for r in by_domain_rows},
            "oldest": oldest,
            "newest": newest,
        }

    def verify_reproducibility(self, decision_id: str) -> Optional[bool]:
        """Re-hash the stored internal explanation, compare to recorded hash."""
        rec = self.get(decision_id)
        if rec is None:
            return None
        import hashlib
        raw = json.dumps(rec["internal_explanation"], sort_keys=True).encode()
        return hashlib.sha256(raw).hexdigest() == rec["reproducibility_hash"]

    # ── Challenge lifecycle ─────────────────────────────────────────────────
    def open_challenge(
        self,
        *,
        challenge_id: str,
        decision_id: str,
        domain: str,
        opened_at_utc: str,
        opened_by: str,
        feature_name: str,
        proposed_value: float,
        rationale: str,
        p_original: float,
        p_proposed: float,
        delta_p: float,
        valid: bool,
        sla_days: int = 14,
    ) -> None:
        """Insert one challenge row (idempotent on challenge_id)."""
        if not challenge_id:
            raise ValueError("challenge_id required")
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as c:
            c.execute(
                """
                INSERT OR IGNORE INTO challenges (
                    challenge_id, decision_id, domain, opened_at_utc, opened_by,
                    feature_name, proposed_value, rationale,
                    p_original, p_proposed, delta_p, valid,
                    status, sla_days, escalated, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, 0, ?)
                """,
                (
                    challenge_id, decision_id, domain, opened_at_utc, opened_by,
                    feature_name, float(proposed_value), rationale,
                    float(p_original), float(p_proposed), float(delta_p),
                    int(valid), int(sla_days), now,
                ),
            )
            c.commit()

    def get_challenge(self, challenge_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM challenges WHERE challenge_id = ?", (challenge_id,)
            ).fetchone()
        if row is None:
            return None
        return dict(row)

    def list_challenges(
        self,
        *,
        status: Optional[str] = None,
        domain: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        params: List[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if domain:
            clauses.append("domain = ?")
            params.append(domain)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._conn() as c:
            rows = c.execute(
                f"SELECT * FROM challenges{where} ORDER BY opened_at_utc DESC",
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def answer_challenge(
        self, challenge_id: str, *, answer_from: str, answer_text: str
    ) -> None:
        """Mark a challenge as answered by the provenance source."""
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as c:
            c.execute(
                """
                UPDATE challenges
                SET status = 'answered', answered_at_utc = ?,
                    answer_from = ?, answer_text = ?
                WHERE challenge_id = ? AND status = 'open'
                """,
                (now, answer_from, answer_text, challenge_id),
            )
            c.commit()

    def close_challenge(self, challenge_id: str) -> None:
        """Close a challenge (resolved)."""
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as c:
            c.execute(
                """
                UPDATE challenges SET status = 'closed', closed_at_utc = ?
                WHERE challenge_id = ? AND status IN ('open', 'answered')
                """,
                (now, challenge_id),
            )
            c.commit()

    def escalate_challenge(self, challenge_id: str) -> None:
        """Mark a challenge as escalated (SLA breach)."""
        with self._conn() as c:
            c.execute(
                "UPDATE challenges SET escalated = 1 WHERE challenge_id = ?",
                (challenge_id,),
            )
            c.commit()

    def count_open_challenges(self, domain: Optional[str] = None) -> int:
        """Count unresolved (open) challenges, optionally per domain."""
        with self._conn() as c:
            if domain:
                row = c.execute(
                    "SELECT COUNT(*) FROM challenges WHERE status='open' AND domain=?",
                    (domain,),
                ).fetchone()
            else:
                row = c.execute(
                    "SELECT COUNT(*) FROM challenges WHERE status='open'"
                ).fetchone()
        return int(row[0]) if row else 0


# ── Module-level singleton ────────────────────────────────────────────────
_default_store: Optional[DecisionStore] = None
_default_lock = threading.Lock()


def get_default_store() -> DecisionStore:
    """Return a process-wide store; path from GUARDIAN_DECISION_STORE_PATH env."""
    global _default_store
    with _default_lock:
        if _default_store is None:
            path = os.environ.get("GUARDIAN_DECISION_STORE_PATH", DEFAULT_DB_PATH)
            _default_store = DecisionStore(path)
        return _default_store


def reset_default_store() -> None:
    """Test hook — force re-creation with a new path."""
    global _default_store
    with _default_lock:
        _default_store = None


__all__ = [
    "DecisionStore",
    "get_default_store",
    "reset_default_store",
    "DEFAULT_DB_PATH",
]
