"""A.B.S.O.L.U.T.E. — Architectural Event Store

Partner's explicit request (28.08.2026): "універсальний моніторинг-сервіс
для ядра, архітектурних подій, RAST, WASM, PYTHON як резервних
компонентів" — a discrete, queryable event log for architecture-level
occurrences (circuit breaker state transitions, engine online/offline
flips, WASM cold start, cross-engine consensus checks), distinct from
K-142's per-call usage counters (`api/routes/_engine_shared.py::
_record_engine_usage`), which only track "how many calls, how long" —
not "what happened, when".

Deliberately lives in api/, not core/ — this OBSERVES the three engines
(Rust/WASM/Python) from outside, the same direction K-142 already uses.
No core/ file needs modification (see plan discussion, 28.08.2026):
core/ stays hash-verified per core/CORE_FREEZE_CERTIFICATE.md.

Design: same principles as _record_engine_usage() —
  - Thread-safe (BoundedList already handles locking internally).
  - O(1) append, bounded memory (deque(maxlen=N), no manual eviction).
  - NEVER raises — observability must never break the request/transition
    it is observing.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from utils.bounded_collections import BoundedList

# Categories emitted by known call sites (not an enum — new categories
# can be added without touching this module; kept as a comment for
# discoverability):
#   circuit_breaker_open / circuit_breaker_half_open / circuit_breaker_closed
#   engine_status_changed   (online<->offline transition, not every poll)
#   wasm_cold_start
#   consensus_check         (I8 cross-engine consensus, from GET /health)
#   sentinel_check          (Mathematical Invariant Sentinel, from GET /health)

_MAX_EVENTS = 2000
_event_store: BoundedList = BoundedList(max_size=_MAX_EVENTS)


@dataclass
class ArchitecturalEvent:
    timestamp: float
    category: str
    engine: str
    severity: str  # "info" | "warning" | "critical"
    message: str
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "category": self.category,
            "engine": self.engine,
            "severity": self.severity,
            "message": self.message,
            "details": self.details,
        }


def record_event(
    category: str,
    engine: str,
    severity: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Record one architectural event. Thread-safe, O(1), never raises.

    Also best-effort increments the matching Prometheus counter — a
    metrics-layer failure (e.g. registry unavailable in a standalone
    script) must never propagate into the code path being observed,
    the same guard _record_engine_usage() already uses.
    """
    try:
        _event_store.append(
            ArchitecturalEvent(
                timestamp=time.time(),
                category=category,
                engine=engine,
                severity=severity,
                message=message,
                details=details or {},
            )
        )
    except Exception:
        return

    try:
        from api.routes.prometheus_metrics import record_architectural_event
        record_architectural_event(category=category, engine=engine, severity=severity)
    except Exception:
        pass


def get_recent_events(
    limit: int = 100,
    category: Optional[str] = None,
    engine: Optional[str] = None,
    severity: Optional[str] = None,
    since: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Return the most recent events, newest first, with optional filters.

    `limit` caps the RETURNED count (not the underlying store, which
    always retains up to _MAX_EVENTS regardless of what callers request).
    """
    events: List[ArchitecturalEvent] = list(_event_store)
    events.reverse()  # newest first

    out: List[Dict[str, Any]] = []
    for ev in events:
        if category is not None and ev.category != category:
            continue
        if engine is not None and ev.engine != engine:
            continue
        if severity is not None and ev.severity != severity:
            continue
        if since is not None and ev.timestamp < since:
            continue
        out.append(ev.to_dict())
        if len(out) >= limit:
            break
    return out


def clear_events() -> None:
    """Test-only helper to reset the store between test cases."""
    global _event_store
    _event_store = BoundedList(max_size=_MAX_EVENTS)
