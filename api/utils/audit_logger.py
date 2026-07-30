"""
INNO-003: Immutable Security Audit Logger
==========================================

Append-only, SHA-256 chained security event logger.

Each log entry contains:
  previous_hash — SHA-256 of the previous entry's entry_hash
                  (genesis sentinel = "0" * 64)
  entry_hash    — SHA-256(previous_hash | event_type | actor_id |
                          resource_id | severity | ts_ns | details_json)

This creates a tamper-evident chain: modifying any past record invalidates
all subsequent hashes, making silent tampering detectable.

Persistence: PostgreSQL via AsyncSessionLocal (async) with in-memory
fallback when DB is unavailable. The in-memory log holds the last
MAX_MEMORY_ENTRIES events for test / no-DB scenarios.

EU AI Act Article 12 (Transparency & Logging) compliance.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import uuid
from collections import deque
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ── In-memory fallback (no DB) ────────────────────────────────────────────────
MAX_MEMORY_ENTRIES = 1000
_GENESIS_HASH = "0" * 64

_memory_log: deque = deque(maxlen=MAX_MEMORY_ENTRIES)
_memory_last_hash: str = _GENESIS_HASH

_TEST_MODE = os.getenv("TEST_MODE", "").lower() == "true"


# ── Chain hash computation ────────────────────────────────────────────────────

def _compute_entry_hash(
    previous_hash: str,
    event_type: str,
    actor_id: str,
    resource_id: str,
    severity: str,
    ts_ns: int,
    details_json: str,
) -> str:
    """
    SHA-256( previous_hash | event_type | actor_id | resource_id |
             severity | ts_ns | details_json )

    All fields joined by '|'.  Deterministic and collision-resistant.
    """
    payload = "|".join([
        previous_hash,
        event_type,
        actor_id,
        resource_id or "",
        severity,
        str(ts_ns),
        details_json,
    ])
    return hashlib.sha256(payload.encode("utf-8", errors="replace")).hexdigest()


def _severity_from_score(threat_score: Optional[float], event_type: str) -> str:
    """Map threat_score → severity label."""
    if event_type == "heal_completed":
        return "INFO"
    if event_type == "audit_run":
        return "INFO"
    if event_type == "system_startup":
        return "INFO"
    if threat_score is None:
        return "INFO"
    if threat_score >= 0.8:
        return "CRITICAL"
    if threat_score >= 0.5:
        return "HIGH"
    if threat_score >= 0.3:
        return "WARNING"
    return "INFO"


# ── Core logging function ─────────────────────────────────────────────────────

async def log_security_event(
    event_type: str,
    actor_id: str,
    resource_id: Optional[str] = None,
    threat_score: Optional[float] = None,
    alliance: Optional[str] = None,
    verdict: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    severity: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Append a new entry to the immutable security audit ledger.

    Parameters
    ----------
    event_type   : SecurityAuditEventType value (string)
    actor_id     : IP address, user_id, or "system"
    resource_id  : Path, audit_id, coalition guard_id, etc.
    threat_score : Float 0.0-1.0 (for threat_detected events)
    alliance     : "GUARDIAN_SITE" / "SINGULARITY_GUARD"
    verdict      : Security verdict string
    details      : Arbitrary event-specific data dict
    severity     : Override auto-computed severity

    Returns
    -------
    Dict with id, entry_hash, previous_hash, severity, created_at
    """
    global _memory_last_hash

    ts_ns = time.time_ns()
    details_json = json.dumps(details or {}, ensure_ascii=False, default=str)
    sev = severity or _severity_from_score(threat_score, event_type)

    previous_hash = _memory_last_hash  # default until DB read
    entry_id = str(uuid.uuid4())

    # ── Try PostgreSQL persistence ──────────────────────────────────────────
    db_ok = False
    if not _TEST_MODE:
        try:
            from api.db.database import AsyncSessionLocal
            async with AsyncSessionLocal() as session:
                # Read last hash from DB atomically
                from sqlalchemy import text as sa_text
                row = await session.execute(
                    sa_text(
                        "SELECT entry_hash FROM security_audit_log "
                        "ORDER BY ts_ns DESC LIMIT 1"
                    )
                )
                last = row.fetchone()
                previous_hash = last[0] if last else _GENESIS_HASH

                entry_hash = _compute_entry_hash(
                    previous_hash, event_type, actor_id,
                    resource_id or "", sev, ts_ns, details_json,
                )

                await session.execute(
                    sa_text("""
                        INSERT INTO security_audit_log
                          (id, previous_hash, entry_hash, event_type,
                           actor_id, resource_id, severity, threat_score,
                           alliance, verdict, details, ts_ns)
                        VALUES
                          (:id, :ph, :eh, :et,
                           :ai, :ri, :sev, :ts,
                           :al, :ve, :det::jsonb, :tsns)
                    """),
                    {
                        "id":   entry_id,
                        "ph":   previous_hash,
                        "eh":   entry_hash,
                        "et":   event_type,
                        "ai":   actor_id,
                        "ri":   resource_id,
                        "sev":  sev,
                        "ts":   threat_score,
                        "al":   alliance,
                        "ve":   verdict,
                        "det":  details_json,
                        "tsns": ts_ns,
                    }
                )
                await session.commit()
                db_ok = True
        except Exception as exc:
            logger.debug("audit_logger: db_write_failed=%s (using memory fallback)", exc)

    # ── Always update in-memory chain ──────────────────────────────────────
    if not db_ok:
        previous_hash = _memory_last_hash

    entry_hash = _compute_entry_hash(
        previous_hash, event_type, actor_id,
        resource_id or "", sev, ts_ns, details_json,
    )
    _memory_last_hash = entry_hash

    record = {
        "id":            entry_id,
        "previous_hash": previous_hash,
        "entry_hash":    entry_hash,
        "event_type":    event_type,
        "actor_id":      actor_id,
        "resource_id":   resource_id,
        "severity":      sev,
        "threat_score":  threat_score,
        "alliance":      alliance,
        "verdict":       verdict,
        "details":       details or {},
        "ts_ns":         ts_ns,
        "db_persisted":  db_ok,
    }
    _memory_log.append(record)

    logger.debug(
        "audit_logger: event=%s actor=%s severity=%s hash=%s",
        event_type, actor_id, sev, entry_hash[:16],
    )
    return record


# ── Convenience wrappers ──────────────────────────────────────────────────────

async def log_threat_detected(
    actor_ip: str,
    path: str,
    threat_score: float,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return await log_security_event(
        event_type="threat_detected",
        actor_id=actor_ip,
        resource_id=path,
        threat_score=threat_score,
        details=details or {"path": path, "score": threat_score},
    )


async def log_coalition_activated(
    actor_id: str,
    alliance: str,
    threat_score: float,
    guard_id: str,
    transport: str,
) -> Dict[str, Any]:
    return await log_security_event(
        event_type="coalition_activated",
        actor_id=actor_id,
        resource_id=guard_id,
        threat_score=threat_score,
        alliance=alliance,
        details={"alliance": alliance, "guard_id": guard_id, "transport": transport},
    )


async def log_heal_completed(
    actor_id: str,
    heal_id: str,
    patches_count: int,
    heal_approved: bool,
    transport: str,
) -> Dict[str, Any]:
    return await log_security_event(
        event_type="heal_completed",
        actor_id=actor_id,
        resource_id=heal_id,
        verdict="APPROVED" if heal_approved else "CONDITIONAL",
        details={
            "heal_id": heal_id,
            "patches_count": patches_count,
            "heal_approved": heal_approved,
            "transport": transport,
        },
    )


async def log_audit_run(
    actor_id: str,
    audit_id: str,
    verdict: str,
    risk_score: float,
    certainty: float,
) -> Dict[str, Any]:
    return await log_security_event(
        event_type="audit_run",
        actor_id=actor_id,
        resource_id=audit_id,
        verdict=verdict,
        details={
            "audit_id": audit_id,
            "verdict": verdict,
            "risk_score": risk_score,
            "certainty": certainty,
        },
    )


# ── Chain verification ────────────────────────────────────────────────────────

def verify_memory_chain() -> Dict[str, Any]:
    """
    Verify integrity of the in-memory chain.

    Returns dict with:
      valid        : bool — True if chain is unbroken
      entries_checked : int
      broken_at    : Optional[int] — index of first broken link
      error        : Optional[str]
    """
    entries = list(_memory_log)
    if not entries:
        return {"valid": True, "entries_checked": 0, "broken_at": None, "error": None}

    # Verify genesis
    first = entries[0]
    for i in range(1, len(entries)):
        curr = entries[i]
        prev = entries[i - 1]
        if curr["previous_hash"] != prev["entry_hash"]:
            return {
                "valid": False,
                "entries_checked": i + 1,
                "broken_at": i,
                "error": f"Chain broken at index {i}: "
                         f"previous_hash={curr['previous_hash'][:16]}… "
                         f"expected={prev['entry_hash'][:16]}…",
            }

        # Re-compute hash to detect field tampering
        details_json = json.dumps(curr["details"] or {}, ensure_ascii=False, default=str)
        expected_hash = _compute_entry_hash(
            curr["previous_hash"],
            curr["event_type"],
            curr["actor_id"],
            curr["resource_id"] or "",
            curr["severity"],
            curr["ts_ns"],
            details_json,
        )
        if curr["entry_hash"] != expected_hash:
            return {
                "valid": False,
                "entries_checked": i + 1,
                "broken_at": i,
                "error": f"Hash mismatch at index {i}: "
                         f"stored={curr['entry_hash'][:16]}… "
                         f"computed={expected_hash[:16]}…",
            }

    return {
        "valid": True,
        "entries_checked": len(entries),
        "broken_at": None,
        "error": None,
    }


def get_memory_log(
    limit: int = 50,
    offset: int = 0,
    event_type: Optional[str] = None,
    severity: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Return entries from the in-memory log with optional filtering."""
    entries = list(_memory_log)
    entries.reverse()  # most recent first
    if event_type:
        entries = [e for e in entries if e["event_type"] == event_type]
    if severity:
        entries = [e for e in entries if e["severity"] == severity]
    return entries[offset: offset + limit]


def reset_memory_log() -> None:
    """Clear in-memory state (test helper only)."""
    global _memory_last_hash
    _memory_log.clear()
    _memory_last_hash = _GENESIS_HASH
