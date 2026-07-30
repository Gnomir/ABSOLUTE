"""
Air-Gap Mode — sovereign offline operation without external services.

Activated when ABSOLUTE_AIR_GAP=true (env var) or explicitly via AirGapMode.enable().
In air-gap mode:
  - Redis: disabled (in-memory fallback only)
  - PostgreSQL: disabled (SQLite fallback only)
  - External HTTP calls: blocked
  - Telemetry/monitoring outbound: suppressed
  - Computation: Rust Native + Python fallback only (no WASM network calls)

Use cases:
  - ZSU / military field deployment (no connectivity)
  - Sensitive research environments (air-gapped networks)
  - Offline license verification (local key only)
"""

import os
import threading
import logging
from typing import Optional

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_air_gap_active: bool = False
_reason: Optional[str] = None


def is_active() -> bool:
    """Return True if air-gap mode is currently active."""
    global _air_gap_active
    if os.environ.get("ABSOLUTE_AIR_GAP", "").lower() in ("1", "true", "yes"):
        return True
    return _air_gap_active


def enable(reason: str = "manual") -> None:
    """Activate air-gap mode. Idempotent."""
    global _air_gap_active, _reason
    with _lock:
        if not _air_gap_active:
            _air_gap_active = True
            _reason = reason
            logger.warning(
                "AIR-GAP MODE ACTIVATED — reason: %s. "
                "Redis/PostgreSQL/HTTP disabled. Sovereign operation only.",
                reason,
            )


def disable() -> None:
    """Deactivate programmatic air-gap mode (env var override is unaffected)."""
    global _air_gap_active, _reason
    with _lock:
        _air_gap_active = False
        _reason = None
        logger.info("Air-gap mode deactivated.")


def get_reason() -> Optional[str]:
    """Return the reason air-gap was activated, or None."""
    if os.environ.get("ABSOLUTE_AIR_GAP", "").lower() in ("1", "true", "yes"):
        return "ABSOLUTE_AIR_GAP env var"
    return _reason


def assert_not_air_gap(service: str) -> None:
    """Raise RuntimeError if air-gap mode is active — call from network service initialisers."""
    if is_active():
        raise RuntimeError(
            f"Air-gap mode active: {service} is disabled. "
            f"Reason: {get_reason()}. "
            "Unset ABSOLUTE_AIR_GAP or call air_gap_mode.disable() to re-enable."
        )


def check_redis_allowed() -> bool:
    """Return False if Redis must be skipped in air-gap mode."""
    return not is_active()


def check_postgres_allowed() -> bool:
    """Return False if PostgreSQL must be skipped in air-gap mode."""
    return not is_active()


def check_http_allowed(url: str = "") -> bool:
    """Return False if outbound HTTP is blocked in air-gap mode."""
    return not is_active()


def status() -> dict:
    """Return current air-gap status dict."""
    active = is_active()
    return {
        "active": active,
        "reason": get_reason() if active else None,
        "env_forced": os.environ.get("ABSOLUTE_AIR_GAP", "").lower() in ("1", "true", "yes"),
        "services_disabled": ["redis", "postgresql", "http", "telemetry"] if active else [],
        "computation_engines": ["rust_native", "python_fallback"] if active else ["rust_native", "wasm", "python_fallback"],
    }


class AirGapMode:
    """Context manager for temporary air-gap activation."""

    def __init__(self, reason: str = "context_manager"):
        self._reason = reason
        self._was_active = False

    def __enter__(self):
        self._was_active = is_active()
        if not self._was_active:
            enable(self._reason)
        return self

    def __exit__(self, *_):
        if not self._was_active:
            disable()
