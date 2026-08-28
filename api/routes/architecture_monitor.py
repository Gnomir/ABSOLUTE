"""A.B.S.O.L.U.T.E. — Universal Architecture Monitoring Service

Partner's explicit request (28.08.2026): "універсальний моніторинг-сервіс
для ядра, архітектурних подій, RAST, WASM, PYTHON як резервних
компонентів" — a single home for architecture-level observability that
K-142's per-call usage counters didn't cover: circuit breaker state,
discrete architectural events (state transitions, engine online/offline
flips, WASM cold start), not just call counts.

Endpoints:
  GET /monitoring/architecture/status  — unified snapshot: per-engine
    online/offline + circuit breaker state + usage stats + last 10 events.
  GET /monitoring/architecture/events  — filterable event history.

Deliberately reads-only from existing state (api/utils/architectural_events,
api/routes/_engine_shared, api/routes/compute) — does not duplicate any
tracking logic, per docs/AGENT_ONBOARDING_PIPELINE.md Stage 3 (search
before build).
"""
from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from api.routes._engine_shared import (
    get_engine_usage_snapshot,
    _get_wasm_engine,
    _get_rust_engine,
    _cb_wasm_log,
    _cb_wasm_unlimited,
)
from api.utils.architectural_events import get_recent_events

logger = logging.getLogger(__name__)
router = APIRouter()


class ArchitecturalEventResponse(BaseModel):
    timestamp: float
    category: str
    engine: str
    severity: str
    message: str
    details: dict = {}


class EngineArchitectureStatus(BaseModel):
    engine_name: str
    online: bool
    circuit_breaker_state: str  # CLOSED / HALF_OPEN / OPEN / N/A
    calls_total: int = 0
    avg_duration_ms: Optional[float] = None
    last_used_seconds_ago: Optional[float] = None


class ArchitectureStatusResponse(BaseModel):
    engines: List[EngineArchitectureStatus]
    recent_events: List[ArchitecturalEventResponse]


# Circuit breaker instances that actually gate a real engine path today
# (see api/routes/_engine_shared.py) — rust_native and python_fallback
# have no circuit breaker of their own (Rust probes fail fast per-call;
# Python fallback is the last resort and is never itself gated).
_CB_BY_ENGINE = {
    "wasm_log_tensor": _cb_wasm_log,
    "wasm_unlimited_sovereign": _cb_wasm_unlimited,
}


def _cb_state(engine: str) -> str:
    cb = _CB_BY_ENGINE.get(engine)
    if cb is None:
        return "N/A"
    # is_open() has a side effect (OPEN -> HALF_OPEN transition after
    # cooldown) that is exactly the live behavior we want reflected here.
    if cb.is_open():
        return "OPEN"
    return getattr(cb, "_state", "CLOSED")


@router.get(
    "/monitoring/architecture/status",
    response_model=ArchitectureStatusResponse,
    summary="Unified architecture status: engines, circuit breakers, recent events",
)
async def get_architecture_status() -> ArchitectureStatusResponse:
    """Single snapshot combining what GET /compute/engines/status and the
    circuit breaker internals show separately, plus the last 10
    architectural events — the "universal monitoring service" view.

    Online/offline is a real, live functional probe (same approach as
    GET /compute/engines/status, K-142) — not inferred from usage
    counters, which would be wrong (a call count of 0 does not mean
    "offline", and calls_total is never negative so a naive
    ">= 0" check would always read True regardless of real state)."""
    usage = get_engine_usage_snapshot()

    wasm_engine = _get_wasm_engine()
    wasm_online = bool(wasm_engine and wasm_engine.simd_initialized)
    try:
        _get_rust_engine(1).run_batch([1.0])
        rust_online = True
    except Exception as e:
        logger.warning("Rust Native engine health probe failed: %s", e)
        rust_online = False

    online_by_engine = {
        "rust_native": rust_online,
        "wasm_log_tensor": wasm_online,
        "wasm_unlimited_sovereign": wasm_online,
        "python_fallback": True,  # pure Python, always available
    }

    engines = []
    for engine_name in (
        "rust_native", "wasm_log_tensor", "wasm_unlimited_sovereign", "python_fallback",
    ):
        u = usage.get(engine_name, {})
        engines.append(EngineArchitectureStatus(
            engine_name=engine_name,
            online=online_by_engine[engine_name],
            circuit_breaker_state=_cb_state(engine_name),
            calls_total=u.get("calls_total", 0),
            avg_duration_ms=u.get("avg_duration_ms"),
            last_used_seconds_ago=u.get("last_used_seconds_ago"),
        ))

    events = [
        ArchitecturalEventResponse(**ev) for ev in get_recent_events(limit=10)
    ]

    return ArchitectureStatusResponse(engines=engines, recent_events=events)


@router.get(
    "/monitoring/architecture/events",
    response_model=List[ArchitecturalEventResponse],
    summary="Architectural event history (circuit breaker transitions, engine flips, cold starts)",
)
async def get_architecture_events(
    limit: int = Query(default=100, ge=1, le=1000),
    category: Optional[str] = Query(default=None),
    engine: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
) -> List[ArchitecturalEventResponse]:
    """Filterable event history. See api/utils/architectural_events.py
    for the full category list (circuit_breaker_open/half_open/closed,
    engine_status_changed, wasm_cold_start)."""
    events = get_recent_events(
        limit=limit, category=category, engine=engine, severity=severity,
    )
    return [ArchitecturalEventResponse(**ev) for ev in events]
