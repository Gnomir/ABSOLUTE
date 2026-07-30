"""
holomisha Verification Client (INT-06)
=======================================

Abstraction layer for calling holomisha's verify-amplitude endpoint.
Synergy.py calls this; the underlying transport is selected automatically:

  HTTP mode:    HOLOMISHA_URL env var set
                → POST {url}/api/v1/verify-amplitude
                → X-Service-Token HMAC headers (INT-03)
                → Used in Docker (INT-05) when holomisha is a separate container

  Direct mode:  HOLOMISHA_URL not set (dev / same-process import)
                → Calls holomisha verify_amplitude() Python function directly
                → Still enforces INT-01 string transport + INT-03 mock headers
                → Used in development and integration tests

BOUNDARY CONTRACT:
  Input payload comes from math_bridge.build_verify_request() — all strings.
  Output is a plain dict — no Decimal objects cross back.

GRACEFUL DEGRADATION:
  HTTP unavailable → direct import fallback
  Direct import unavailable → stub verification (certainty = 0.5, unverified)

CIRCUIT BREAKER PATTERN:
  Protects against cascading failures in HTTP transport mode.
  States: CLOSED (normal) → OPEN (failing) → HALF_OPEN (testing recovery)
  Configured via environment variables with production-safe defaults.
"""
from __future__ import annotations

import enum
import logging
import os
import sys
import time
import threading
from typing import Any, Dict, Optional, Tuple

from api.utils.service_auth import generate_service_token

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 10.0
_HOLOMISHA_ENDPOINT = "/v1/verify-amplitude"

# ── HTTP Client (lazy import for optional dependency) ──────────────────────
# httpx is only required when HTTP transport mode is used (HOLOMISHA_URL set).
# Import at module level with graceful fallback for test mocking and direct-import mode.
try:
    import httpx
except ImportError:
    httpx = None  # Will be caught at runtime if HTTP mode is attempted

# ── Prometheus Metrics for Circuit Breaker ───────────────────────────────────
# Optional dependency - metrics only collected if prometheus_client is installed.
# Metrics are defined in prometheus_metrics.py to avoid duplicate registration.
try:
    from prometheus_client import Gauge, Counter
    _PROMETHEUS_AVAILABLE = True
except ImportError:
    _PROMETHEUS_AVAILABLE = False
    Gauge = None  # type: ignore
    Counter = None  # type: ignore

# Circuit breaker state mapping for Prometheus
_CB_STATE_MAP = {
    "closed": 0,
    "open": 1,
    "half_open": 2,
}

# Prometheus metrics (imported from prometheus_metrics.py to avoid duplicates)
_cb_state_gauge: Optional[Any] = None
_cb_requests_total: Optional[Any] = None
_cb_failures_total: Optional[Any] = None
_cb_successes_total: Optional[Any] = None
_cb_rejections_total: Optional[Any] = None
_cb_transitions_total: Optional[Any] = None
_cb_failure_rate_gauge: Optional[Any] = None
_cb_retry_after_gauge: Optional[Any] = None


def _ensure_prometheus_metrics() -> None:
    """Initialize Prometheus metrics by importing from prometheus_metrics.py."""
    global _cb_state_gauge, _cb_requests_total, _cb_failures_total
    global _cb_successes_total, _cb_rejections_total, _cb_transitions_total
    global _cb_failure_rate_gauge, _cb_retry_after_gauge

    if not _PROMETHEUS_AVAILABLE or _cb_state_gauge is not None:
        return

    try:
        # Import from prometheus_metrics to use shared metrics
        from api.routes.prometheus_metrics import (
            HOLOMISHA_CB_STATE,
            HOLOMISHA_CB_REQUESTS_TOTAL,
            HOLOMISHA_CB_FAILURES_TOTAL,
            HOLOMISHA_CB_SUCCESSES_TOTAL,
            HOLOMISHA_CB_REJECTIONS_TOTAL,
            HOLOMISHA_CB_TRANSITIONS_TOTAL,
            HOLOMISHA_CB_FAILURE_RATE,
            HOLOMISHA_CB_RETRY_AFTER,
        )

        _cb_state_gauge = HOLOMISHA_CB_STATE
        _cb_requests_total = HOLOMISHA_CB_REQUESTS_TOTAL
        _cb_failures_total = HOLOMISHA_CB_FAILURES_TOTAL
        _cb_successes_total = HOLOMISHA_CB_SUCCESSES_TOTAL
        _cb_rejections_total = HOLOMISHA_CB_REJECTIONS_TOTAL
        _cb_transitions_total = HOLOMISHA_CB_TRANSITIONS_TOTAL
        _cb_failure_rate_gauge = HOLOMISHA_CB_FAILURE_RATE
        _cb_retry_after_gauge = HOLOMISHA_CB_RETRY_AFTER

        logger.info(
            "holomisha_circuit_breaker_prometheus_metrics: Using shared metrics"
        )
    except ImportError:
        logger.warning(
            "holomisha_circuit_breaker_prometheus_metrics: prometheus_metrics.py not available"
        )


# ── Circuit Breaker for HoloMisha HTTP Calls ─────────────────────────────────

class CircuitState(enum.Enum):
    """Circuit breaker states following HoloMisha error handling spec."""
    CLOSED = "closed"          # Normal operation, requests pass through
    OPEN = "open"              # Failing, requests blocked immediately
    HALF_OPEN = "half_open"    # Testing recovery, limited requests allowed


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is OPEN and request is rejected."""

    def __init__(self, state: CircuitState, retry_after_seconds: float):
        self.state = state
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Circuit breaker is {state.value}. "
            f"Retry after {retry_after_seconds:.1f} seconds."
        )


class HoloMishaCircuitBreaker:
    """
    Production-grade circuit breaker for HoloMisha HTTP calls.

    Implements CLOSED → OPEN → HALF_OPEN state transitions to prevent
    cascading failures when HoloMisha service is unavailable.

    Configuration via environment variables:
      HOLOMISHA_CB_FAILURE_THRESHOLD: Max failures before opening (default: 5)
      HOLOMISHA_CB_TIMEOUT_SECONDS: Time before HALF_OPEN transition (default: 30)
      HOLOMISHA_CB_WINDOW_SECONDS: Sliding window for failure counting (default: 60)
      HOLOMISHA_CB_HALF_OPEN_MAX_CALLS: Max concurrent test calls (default: 3)

    Thread-safe with comprehensive logging on state transitions.
    """

    def __init__(
        self,
        failure_threshold: Optional[int] = None,
        timeout_seconds: Optional[float] = None,
        window_seconds: Optional[int] = None,
        half_open_max_calls: Optional[int] = None,
    ):
        # Load configuration from environment with production-safe defaults
        self.failure_threshold = failure_threshold or int(
            os.getenv("HOLOMISHA_CB_FAILURE_THRESHOLD", "5")
        )
        self.timeout_seconds = timeout_seconds or float(
            os.getenv("HOLOMISHA_CB_TIMEOUT_SECONDS", "30")
        )
        self.window_seconds = window_seconds or int(
            os.getenv("HOLOMISHA_CB_WINDOW_SECONDS", "60")
        )
        self.half_open_max_calls = half_open_max_calls or int(
            os.getenv("HOLOMISHA_CB_HALF_OPEN_MAX_CALLS", "3")
        )

        # State management
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[float] = None
        self.last_state_change_time = time.time()
        self.half_open_calls = 0  # Track concurrent test calls in HALF_OPEN

        # Failure tracking with sliding window
        self.failure_timestamps: list[float] = []

        # Thread safety
        self._lock = threading.RLock()

        # Metrics for monitoring
        self.total_calls = 0
        self.total_failures = 0
        self.total_successes = 0
        self.total_rejected = 0
        self.state_transitions = 0

        logger.info(
            "holomisha_circuit_breaker_initialized: threshold=%d, timeout=%.1fs, window=%ds",
            self.failure_threshold,
            self.timeout_seconds,
            self.window_seconds,
        )

    def _update_prometheus_metrics(self) -> None:
        """Update Prometheus metrics with current circuit breaker state."""
        if not _PROMETHEUS_AVAILABLE or _cb_state_gauge is None:
            return

        try:
            # Update state gauge
            state_value = _CB_STATE_MAP.get(self.state.value, 0)
            _cb_state_gauge.labels(state=self.state.value).set(state_value)

            # Update failure rate gauge
            failure_rate = (self.total_failures /
                            max(1, self.total_calls)) * 100
            _cb_failure_rate_gauge.set(failure_rate)

            # Update retry-after gauge (only when OPEN)
            if self.state == CircuitState.OPEN and self.last_failure_time:
                retry_after = max(
                    0.0,
                    self.timeout_seconds -
                    (time.time() - self.last_failure_time)
                )
                _cb_retry_after_gauge.set(retry_after)
            else:
                _cb_retry_after_gauge.set(0)
        except Exception:
            # Don't let metrics errors break circuit breaker
            logger.debug("Failed to update Prometheus metrics", exc_info=True)

    def _record_prometheus_transition(
        self, from_state: CircuitState, to_state: CircuitState, reason: str
    ) -> None:
        """Record state transition in Prometheus metrics."""
        if not _PROMETHEUS_AVAILABLE or _cb_transitions_total is None:
            return

        try:
            _cb_transitions_total.labels(
                from_state=from_state.value,
                to_state=to_state.value,
                reason=reason[:100],  # Truncate long reasons
            ).inc()
        except Exception:
            logger.debug(
                "Failed to record Prometheus transition", exc_info=True)

    def export_prometheus_metrics(self) -> None:
        """Public method to export metrics (called by monitoring endpoints)."""
        self._update_prometheus_metrics()

    def _cleanup_old_failures(self, now: float) -> None:
        """Remove failures outside the sliding window."""
        cutoff = now - self.window_seconds
        self.failure_timestamps = [
            ts for ts in self.failure_timestamps if ts > cutoff
        ]

    def _transition_to(self, new_state: CircuitState, reason: str) -> None:
        """Transition to new state with logging and metrics."""
        old_state = self.state
        self.state = new_state
        self.last_state_change_time = time.time()
        self.state_transitions += 1

        if new_state == CircuitState.HALF_OPEN:
            self.half_open_calls = 0  # Reset test call counter

        # Record transition in Prometheus metrics
        self._record_prometheus_transition(old_state, new_state, reason)

        logger.warning(
            "circuit_breaker_state_transition: %s → %s (%s)",
            old_state.value,
            new_state.value,
            reason,
        )

    def can_execute(self) -> bool:
        """
        Check if request should be allowed through circuit breaker.

        Returns:
            True if request can proceed, False if circuit is OPEN.

        Raises:
            CircuitBreakerOpenError: If circuit is OPEN with retry_after info.
        """
        with self._lock:
            self.total_calls += 1
            now = time.time()

            if self.state == CircuitState.CLOSED:
                # Record in Prometheus
                if _PROMETHEUS_AVAILABLE and _cb_requests_total:
                    _cb_requests_total.labels(state="closed").inc()
                return True

            if self.state == CircuitState.OPEN:
                # Check if timeout expired → transition to HALF_OPEN
                if self.last_failure_time and (
                    now - self.last_failure_time >= self.timeout_seconds
                ):
                    self._transition_to(
                        CircuitState.HALF_OPEN,
                        f"Timeout expired ({self.timeout_seconds}s), testing recovery"
                    )
                    self.half_open_calls = 1
                    # Record in Prometheus
                    if _PROMETHEUS_AVAILABLE and _cb_requests_total:
                        _cb_requests_total.labels(state="half_open").inc()
                    return True
                else:
                    # Circuit still OPEN, reject request
                    retry_after = 0.0
                    if self.last_failure_time:
                        retry_after = max(
                            0.0,
                            self.timeout_seconds -
                            (now - self.last_failure_time)
                        )
                    self.total_rejected += 1

                    # Record rejection in Prometheus
                    if _PROMETHEUS_AVAILABLE and _cb_rejections_total:
                        _cb_rejections_total.inc()

                    logger.warning(
                        "circuit_breaker_rejecting_request: state=%s, retry_after=%.2fs",
                        self.state.value,
                        retry_after,
                    )
                    raise CircuitBreakerOpenError(
                        CircuitState.OPEN, retry_after
                    )

            if self.state == CircuitState.HALF_OPEN:
                # Allow limited test calls
                if self.half_open_calls < self.half_open_max_calls:
                    self.half_open_calls += 1
                    # Record in Prometheus
                    if _PROMETHEUS_AVAILABLE and _cb_requests_total:
                        _cb_requests_total.labels(state="half_open").inc()
                    return True
                else:
                    # Too many concurrent test calls, reject
                    self.total_rejected += 1

                    # Record rejection in Prometheus
                    if _PROMETHEUS_AVAILABLE and _cb_rejections_total:
                        _cb_rejections_total.inc()

                    logger.debug(
                        "circuit_breaker_half_open_max_calls_reached: %d/%d",
                        self.half_open_calls,
                        self.half_open_max_calls,
                    )
                    return False

            return False

    def record_success(self) -> None:
        """
        Record successful HTTP call.

        If in HALF_OPEN state, transitions back to CLOSED on success.
        """
        with self._lock:
            self.total_successes += 1
            self.success_count += 1

            # Record in Prometheus
            if _PROMETHEUS_AVAILABLE and _cb_successes_total:
                _cb_successes_total.inc()

            if self.state == CircuitState.HALF_OPEN:
                # Successful test call → close circuit
                self._transition_to(
                    CircuitState.CLOSED,
                    "Successful recovery test, circuit closed"
                )
                self.failure_count = 0
                self.failure_timestamps = []
                logger.info(
                    "circuit_breaker_recovery_successful: total_successes=%d, consecutive=%d",
                    self.total_successes,
                    self.success_count,
                )

            # Update Prometheus gauges
            self._update_prometheus_metrics()

    def record_failure(self, error: Optional[Exception] = None) -> None:
        """
        Record failed HTTP call.

        Transitions:
          CLOSED → OPEN: When failure_threshold reached in window
          HALF_OPEN → OPEN: On any failure during recovery test
        """
        with self._lock:
            now = time.time()
            self.total_failures += 1
            self.failure_count += 1
            self.last_failure_time = now
            self.failure_timestamps.append(now)

            # Record in Prometheus
            if _PROMETHEUS_AVAILABLE and _cb_failures_total:
                _cb_failures_total.inc()

            # Cleanup old failures outside window
            self._cleanup_old_failures(now)

            if self.state == CircuitState.HALF_OPEN:
                # Any failure during recovery test → reopen circuit
                self._transition_to(
                    CircuitState.OPEN,
                    f"Recovery test failed, circuit reopened"
                )
                logger.error(
                    "circuit_breaker_recovery_failed: %s - %s",
                    type(error).__name__ if error else "unknown",
                    str(error) if error else "",
                )

            elif self.state == CircuitState.CLOSED:
                # Check if threshold reached in sliding window
                recent_failures = len(self.failure_timestamps)
                if recent_failures >= self.failure_threshold:
                    self._transition_to(
                        CircuitState.OPEN,
                        f"Failure threshold reached ({recent_failures}/{self.failure_threshold} "
                        f"in {self.window_seconds}s window)"
                    )
                    logger.critical(
                        "circuit_breaker_opened: %d/%d failures in %ds window",
                        recent_failures,
                        self.failure_threshold,
                        self.window_seconds,
                    )

            # Update Prometheus gauges
            self._update_prometheus_metrics()

    def get_status(self) -> Dict[str, Any]:
        """Get circuit breaker status for monitoring and /synergy/status endpoint."""
        with self._lock:
            now = time.time()
            retry_after = 0.0
            if self.state == CircuitState.OPEN and self.last_failure_time:
                retry_after = max(
                    0.0,
                    self.timeout_seconds - (now - self.last_failure_time)
                )

            status = {
                "state": self.state.value,
                "failure_count": self.failure_count,
                "success_count": self.success_count,
                "failure_threshold": self.failure_threshold,
                "timeout_seconds": self.timeout_seconds,
                "window_seconds": self.window_seconds,
                "half_open_calls": self.half_open_calls,
                "half_open_max_calls": self.half_open_max_calls,
                "retry_after_seconds": round(retry_after, 2) if retry_after > 0 else None,
                "metrics": {
                    "total_calls": self.total_calls,
                    "total_failures": self.total_failures,
                    "total_successes": self.total_successes,
                    "total_rejected": self.total_rejected,
                    "state_transitions": self.state_transitions,
                    "failure_rate_percent": round(
                        (self.total_failures / max(1, self.total_calls)) * 100, 2
                    ),
                },
            }

            # Update Prometheus metrics
            self._update_prometheus_metrics()

            return status

    def reset(self) -> None:
        """Manually reset circuit breaker to CLOSED state."""
        with self._lock:
            old_state = self.state
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.success_count = 0
            self.last_failure_time = None
            self.failure_timestamps = []
            self.half_open_calls = 0
            self.state_transitions += 1

            logger.info(
                "circuit_breaker_manual_reset: %s → CLOSED",
                old_state.value,
            )


# Global circuit breaker instance for HTTP transport
_http_circuit_breaker = HoloMishaCircuitBreaker()

# ── Shared sentinel for direct-import state ───────────────────────────────────

_direct_verify_fn = None          # holomisha verify_amplitude() function
_direct_import_attempted = False


def _get_holomisha_url() -> Optional[str]:
    url = os.getenv("HOLOMISHA_URL", "").strip()
    return url or None


def _ensure_direct_import() -> bool:
    """
    Attempt to import holomisha's verify_amplitude function.
    Returns True if successful.
    """
    global _direct_verify_fn, _direct_import_attempted
    if _direct_import_attempted:
        return _direct_verify_fn is not None

    _direct_import_attempted = True

    import os as _os
    holomisha_path = _os.path.normpath(
        _os.path.join(_os.path.dirname(__file__), "..", "..", "holomisha")
    )
    if holomisha_path not in sys.path:
        sys.path.insert(0, holomisha_path)

    try:
        from server.api.v1.verify_amplitude import verify_amplitude as _fn
        from server.api.v1.verify_identity import verify_identity as _identity_fn
        _direct_verify_fn = _fn
        logger.info(
            "holomisha_client: direct import OK — verify_amplitude ready")
        return True
    except Exception as exc:
        logger.warning(
            "holomisha_client: direct import failed (%s) — stub mode", exc)
        return False


# ── Mock Request for direct-import mode ──────────────────────────────────────

class _MockRequest:
    """
    Minimal FastAPI-compatible Request for direct-import calls.
    Carries service token headers without needing a real HTTP request.
    """

    def __init__(self, headers: Dict[str, str]):
        # lowercase keys — FastAPI Headers are case-insensitive
        self.headers = {k.lower(): v for k, v in headers.items()}


# ── HTTP transport ─────────────────────────────────────────────────────────────

async def _verify_via_http(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """
    POST payload to holomisha over HTTP with service token headers.
    Requires httpx (available in project's venv).

    Protected by circuit breaker to prevent cascading failures.
    """
    if httpx is None:
        raise RuntimeError(
            "httpx is not installed. Install it with: pip install httpx"
        )

    # Check circuit breaker before making request
    try:
        _http_circuit_breaker.can_execute()
    except CircuitBreakerOpenError as e:
        logger.warning(
            "holomisha_http_circuit_breaker_open: retry_after=%.2fs",
            e.retry_after_seconds,
        )
        raise

    url = _get_holomisha_url()
    if url is None:
        raise RuntimeError("HOLOMISHA_URL environment variable not set")
    full_url = f"{url.rstrip('/')}{_HOLOMISHA_ENDPOINT}"

    # recommended_tolerance must be string for holomisha (Decimal conversion)
    payload_out = dict(payload)
    tol = payload_out.get("recommended_tolerance", 1e-9)
    payload_out["recommended_tolerance"] = str(tol)

    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                full_url,
                json=payload_out,
                headers=service_headers,
            )
            resp.raise_for_status()
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            result = resp.json()
            result["_transport"] = "http"
            result["_elapsed_ms"] = round(elapsed_ms, 3)

            # Record success in circuit breaker
            _http_circuit_breaker.record_success()

            return result
    except Exception as e:
        # Record failure in circuit breaker
        _http_circuit_breaker.record_failure(e)
        logger.error(
            "holomisha_http_call_failed: %s - %s",
            type(e).__name__,
            str(e),
        )
        raise


# ── Direct transport ──────────────────────────────────────────────────────────

async def _verify_via_direct(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """
    Call holomisha verify_amplitude() in-process with a mock Request.
    """
    if not _ensure_direct_import():
        raise RuntimeError("holomisha direct import not available")

    from server.api.v1.verify_amplitude import AmplitudeVerifyRequest

    mock_req = _MockRequest(service_headers)

    # Build AmplitudeVerifyRequest — convert tolerance to str
    tol = payload.get("recommended_tolerance", 1e-9)
    body = AmplitudeVerifyRequest(
        amplitude_str=payload["amplitude_str"],
        amplitude_ieee754=payload["amplitude_ieee754"],
        n_qubits=payload["n_qubits"],
        engine_label=payload["engine_label"],
        job_id=payload["job_id"],
        n_elements=payload.get("n_elements", 1),
        recommended_tolerance=str(tol),
        has_rounding_risk=payload.get("has_rounding_risk", False),
        absolute_proof=payload["absolute_proof"],
    )

    t0 = time.perf_counter()
    resp = await _direct_verify_fn(mock_req, body)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "verified":            resp.verified,
        "certainty":           resp.certainty,
        "verification_proof":  resp.verification_proof,
        "amplitude_decimal":   resp.amplitude_decimal,
        "complexity":          resp.complexity,
        "timestamp":           resp.timestamp,
        "predicate_results":   [p.model_dump() for p in resp.predicate_results],
        "_transport":          "direct",
        "_elapsed_ms":         round(elapsed_ms, 3),
    }


async def _verify_identity_via_http(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """
    POST payload to holomisha over HTTP with service token headers.
    Requires httpx (available in project's venv).

    Protected by circuit breaker to prevent cascading failures.
    """
    if httpx is None:
        raise RuntimeError(
            "httpx is not installed. Install it with: pip install httpx"
        )

    # Check circuit breaker before making request
    try:
        _http_circuit_breaker.can_execute()
    except CircuitBreakerOpenError as e:
        logger.warning(
            "holomisha_http_circuit_breaker_open: retry_after=%.2fs",
            e.retry_after_seconds,
        )
        raise

    url = _get_holomisha_url()
    if url is None:
        raise RuntimeError("HOLOMISHA_URL environment variable not set")
    full_url = f"{url.rstrip('/')}/api/v1/verify-identity"

    # recommended_tolerance must be string for holomisha (Decimal conversion)
    payload_out = dict(payload)
    tol = payload_out.get("recommended_tolerance", 1e-9)
    payload_out["recommended_tolerance"] = str(tol)

    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                full_url,
                json=payload_out,
                headers=service_headers,
            )
            resp.raise_for_status()
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            result = resp.json()
            result["_transport"] = "http"
            result["_elapsed_ms"] = round(elapsed_ms, 3)

            # Record success in circuit breaker
            _http_circuit_breaker.record_success()

            return result
    except Exception as e:
        # Record failure in circuit breaker
        _http_circuit_breaker.record_failure(e)
        logger.error(
            "holomisha_http_call_failed: %s - %s",
            type(e).__name__,
            str(e),
        )
        raise


async def _verify_identity_via_direct(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """
    Call holomisha verify_identity() in-process with a mock Request.
    """
    if not _ensure_direct_import():
        raise RuntimeError("holomisha direct import not available")

    from server.api.v1.verify_identity import IdentityVerifyRequest

    mock_req = _MockRequest(service_headers)

    # Build IdentityVerifyRequest — convert tolerance to str
    tol = payload.get("recommended_tolerance", 1e-9)
    body = IdentityVerifyRequest(
        amplitude_str=payload["amplitude_str"],
        amplitude_ieee754=payload["amplitude_ieee754"],
        n_attributes=payload["n_qubits"],
        engine_label=payload["engine_label"],
        job_id=payload["job_id"],
        n_elements=payload.get("n_elements", 1),
        recommended_tolerance=str(tol),
        has_rounding_risk=payload.get("has_rounding_risk", False),
        absolute_proof=payload["absolute_proof"],
    )

    t0 = time.perf_counter()
    resp = await _identity_fn(mock_req, body)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "verified":            resp.verified,
        "certainty":           resp.certainty,
        "verification_proof":  resp.verification_proof,
        "amplitude_decimal":   resp.amplitude_decimal,
        "complexity":          resp.complexity,
        "timestamp":           resp.timestamp,
        "predicate_results":   [p.model_dump() for p in resp.predicate_results],
        "_transport":          "direct",
        "_elapsed_ms":         round(elapsed_ms, 3),
    }


def _verify_identity_stub(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Stub verification when holomisha is completely unavailable.
    Returns UNVERIFIED with low certainty — clearly signals degraded mode.
    """
    import hashlib
    sig = hashlib.sha256(payload["amplitude_str"].encode()).hexdigest()
    return {
        "verified":           False,
        "certainty":          0.5,
        "verification_proof":  sig,
        "amplitude_decimal":  payload["amplitude_str"],
        "complexity":         "O(√N)",
        "timestamp":          "",
        "predicate_results":  [],
        "_transport":         "stub",
        "_elapsed_ms":        0.0,
        "_stub_reason":       "holomisha_unavailable",
    }


# ── Stub (last resort) ────────────────────────────────────────────────────────

def _verify_stub(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Stub verification when holomisha is completely unavailable.
    Returns UNVERIFIED with low certainty — clearly signals degraded mode.
    """
    import hashlib
    sig = hashlib.sha256(payload["amplitude_str"].encode()).hexdigest()
    return {
        "verified":           False,
        "certainty":          0.5,
        "verification_proof":  sig,
        "amplitude_decimal":  payload["amplitude_str"],
        "complexity":         "O(√N)",
        "timestamp":          "",
        "predicate_results":  [],
        "_transport":         "stub",
        "_elapsed_ms":        0.0,
        "_stub_reason":       "holomisha_unavailable",
    }


async def verify_identity(
    payload: Dict[str, Any],
    job_id: str = "",
    user_id: str = "",
) -> Dict[str, Any]:
    """
    Verify A.B.S.O.L.U.T.E. identity via holomisha.

    Selection order:
      1. HTTP   — HOLOMISHA_URL set → POST with HMAC service token
      2. Direct — same-process import → mock Request with HMAC headers
      3. Stub   — neither available → unverified (certainty=0.5)

    Args:
        payload:  Dict from math_bridge.build_verify_request() — all strings
        job_id:   UUID for service token binding (INT-03)
        user_id:  Optional user ID for audit trail

    Returns:
        Dict with: verified, certainty, verification_proof, complexity, _transport
    """
    # Generate service token for this call (INT-03)
    svc_headers = generate_service_token(job_id, user_id)

    # 1. HTTP mode
    holomisha_url = _get_holomisha_url()
    if holomisha_url:
        try:
            result = await _verify_identity_via_http(payload, svc_headers)
            logger.debug(
                "holomisha_verify_identity_http: job=%s verified=%s certainty=%.4f elapsed=%.1fms",
                job_id, result.get("verified"), result.get(
                    "certainty"), result.get("_elapsed_ms", 0),
            )
            return result
        except Exception as exc:
            logger.warning(
                "holomisha_verify_identity_http failed (%s) — falling back to direct import", exc
            )

    # 2. Direct mode
    if _ensure_direct_import():
        try:
            result = await _verify_identity_via_direct(payload, svc_headers)
            logger.debug(
                "holomisha_verify_identity_direct: job=%s verified=%s certainty=%.4f elapsed=%.1fms",
                job_id, result.get("verified"), result.get(
                    "certainty"), result.get("_elapsed_ms", 0),
            )
            return result
        except Exception as exc:
            logger.warning(
                "holomisha_verify_identity_direct failed (%s) — falling back to stub", exc
            )

    # 3. Stub
    logger.error(
        "holomisha_verify_identity_stub: ALL transports failed for job=%s — certainty=0.5 UNVERIFIED",
        job_id,
    )
    return _verify_identity_stub(payload)


# ── Public API ────────────────────────────────────────────────────────────────

async def verify_amplitude(
    payload: Dict[str, Any],
    job_id: str = "",
    user_id: str = "",
) -> Dict[str, Any]:
    """
    Verify A.B.S.O.L.U.T.E. amplitude via holomisha.

    Selection order:
      1. HTTP   — HOLOMISHA_URL set → POST with HMAC service token
      2. Direct — same-process import → mock Request with HMAC headers
      3. Stub   — neither available → unverified (certainty=0.5)

    Args:
        payload:  Dict from math_bridge.build_verify_request() — all strings
        job_id:   UUID for service token binding (INT-03)
        user_id:  Optional user ID for audit trail

    Returns:
        Dict with: verified, certainty, verification_proof, complexity, _transport
    """
    # Generate service token for this call (INT-03)
    svc_headers = generate_service_token(job_id, user_id)

    # 1. HTTP mode
    holomisha_url = _get_holomisha_url()
    if holomisha_url:
        try:
            result = await _verify_via_http(payload, svc_headers)
            logger.debug(
                "holomisha_verify_http: job=%s verified=%s certainty=%.4f elapsed=%.1fms",
                job_id, result.get("verified"), result.get(
                    "certainty"), result.get("_elapsed_ms", 0),
            )
            return result
        except Exception as exc:
            logger.warning(
                "holomisha_verify_http failed (%s) — falling back to direct import", exc
            )

    # 2. Direct mode
    if _ensure_direct_import():
        try:
            result = await _verify_via_direct(payload, svc_headers)
            logger.debug(
                "holomisha_verify_direct: job=%s verified=%s certainty=%.4f elapsed=%.1fms",
                job_id, result.get("verified"), result.get(
                    "certainty"), result.get("_elapsed_ms", 0),
            )
            return result
        except Exception as exc:
            logger.warning(
                "holomisha_verify_direct failed (%s) — falling back to stub", exc
            )

    # 3. Stub
    logger.error(
        "holomisha_verify_stub: ALL transports failed for job=%s — certainty=0.5 UNVERIFIED",
        job_id,
    )
    return _verify_stub(payload)


_HOLOMISHA_AUDIT_ENDPOINT = "/v1/security/audit"


async def _audit_via_http(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """POST audit request to holomisha over HTTP."""
    if httpx is None:
        raise RuntimeError("httpx is not installed")

    try:
        _http_circuit_breaker.can_execute()
    except CircuitBreakerOpenError as e:
        raise

    url = _get_holomisha_url()
    if url is None:
        raise RuntimeError("HOLOMISHA_URL environment variable not set")
    full_url = f"{url.rstrip('/')}{_HOLOMISHA_AUDIT_ENDPOINT}"

    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            resp = await client.post(full_url, json=payload, headers=service_headers)
            resp.raise_for_status()
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            result = resp.json()
            result["_transport"] = "http"
            result["_elapsed_ms"] = round(elapsed_ms, 3)
            _http_circuit_breaker.record_success()
            return result
    except Exception as e:
        _http_circuit_breaker.record_failure(e)
        raise


async def _audit_via_direct(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """Call holomisha security_audit.run_security_audit() in-process."""
    import os as _os, sys as _sys
    holomisha_path = _os.path.normpath(
        _os.path.join(_os.path.dirname(__file__), "..", "..", "holomisha")
    )
    if holomisha_path not in _sys.path:
        _sys.path.insert(0, holomisha_path)

    try:
        from server.api.v1.security_audit import run_security_audit, AbsoluteAuditRequest
        mock_req = _MockRequest(service_headers)
        body = AbsoluteAuditRequest(**payload)
        t0 = time.perf_counter()
        resp = await run_security_audit(mock_req, body)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        result = resp.model_dump()
        result["_transport"] = "direct"
        result["_elapsed_ms"] = round(elapsed_ms, 3)
        return result
    except Exception as exc:
        raise RuntimeError(f"holomisha direct audit import failed: {exc}") from exc


def _audit_stub(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Stub audit when holomisha is unavailable — returns REVIEW_NEEDED with low certainty."""
    import hashlib as _hl
    stub_proof = _hl.sha256(
        (payload.get("api_version", "unknown") + "|stub").encode()
    ).hexdigest()
    return {
        "audit_id": "stub-audit-00000000",
        "timestamp": "",
        "agents_deployed": ["STUB"],
        "findings": [],
        "overall_risk_score": 0.5,
        "holomisha_certainty": 0.5,
        "security_verdict": "REVIEW_NEEDED",
        "controls_validated": 0,
        "controls_total": 0,
        "audit_proof": stub_proof,
        "complexity": "O(√N)",
        "synergy_factor": 0.5,
        "_transport": "stub",
        "_stub_reason": "holomisha_unavailable",
    }


async def audit_security(
    payload: Dict[str, Any],
    job_id: str = "",
    user_id: str = "",
) -> Dict[str, Any]:
    """
    Run a 7-agent security audit of A.B.S.O.L.U.T.E. via holomisha Ψ.

    Transport waterfall: HTTP → Direct → Stub.

    Args:
        payload: AbsoluteAuditRequest fields (api_version, active_routes, etc.)
        job_id:  UUID for service token binding (INT-03)
        user_id: Optional user ID for audit trail
    """
    svc_headers = generate_service_token(job_id, user_id)

    # 1. HTTP mode
    holomisha_url = _get_holomisha_url()
    if holomisha_url:
        try:
            return await _audit_via_http(payload, svc_headers)
        except Exception as exc:
            logger.warning("holomisha_audit_http failed (%s) — falling back to direct", exc)

    # 2. Direct mode
    try:
        return await _audit_via_direct(payload, svc_headers)
    except Exception as exc:
        logger.warning("holomisha_audit_direct failed (%s) — falling back to stub", exc)

    # 3. Stub
    logger.error("holomisha_audit_stub: ALL transports failed for job=%s", job_id)
    return _audit_stub(payload)


# ── Coalition Guard transport ─────────────────────────────────────────────────

_HOLOMISHA_GUARD_ENDPOINT = "/v1/coalition/guard"


async def _guard_via_http(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """POST guard-coalition request to holomisha over HTTP."""
    if httpx is None:
        raise RuntimeError("httpx is not installed")

    url = _get_holomisha_url()
    if url is None:
        raise RuntimeError("HOLOMISHA_URL environment variable not set")
    full_url = f"{url.rstrip('/')}{_HOLOMISHA_GUARD_ENDPOINT}"

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        resp = await client.post(full_url, json=payload, headers=service_headers)
        resp.raise_for_status()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        result = resp.json()
        result["_transport"] = "http"
        result["_elapsed_ms"] = round(elapsed_ms, 3)
        return result


async def _guard_via_direct(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """Call holomisha coalition_guard.run_guard_activation() in-process."""
    import os as _os, sys as _sys
    holomisha_path = _os.path.normpath(
        _os.path.join(_os.path.dirname(__file__), "..", "..", "holomisha")
    )
    if holomisha_path not in _sys.path:
        _sys.path.insert(0, holomisha_path)

    from server.api.v1.coalition_guard import run_guard_activation
    t0 = time.perf_counter()
    result = await run_guard_activation(payload)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    result["_transport"] = "direct"
    result["_elapsed_ms"] = round(elapsed_ms, 3)
    return result


def _guard_stub(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Stub guard response when holomisha is unavailable."""
    import hashlib as _hl
    alliance  = str(payload.get("alliance", "GUARDIAN_SITE")).upper()
    guard_id  = "stub-guard-00000000"
    stub_proof = _hl.sha256(
        f"{guard_id}|{alliance}|stub".encode("utf-8")
    ).hexdigest()
    return {
        "guard_id":        guard_id,
        "alliance":        alliance,
        "agents_deployed": [],
        "threat_score":    float(payload.get("threat_score", 0.5)),
        "risk_score":      0.5,
        "certainty":       0.5,
        "actions_taken":   [],
        "proof":           stub_proof,
        "complexity":      "O(√N)",
        "duration_ms":     0.0,
        "success":         False,
        "_transport":      "stub",
        "_stub_reason":    "holomisha_unavailable",
    }


async def activate_guard_coalition(
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Activate a Digital Specnaz guard alliance via holomisha Ψ.

    Called by SpecnazGuardMiddleware when threat_score ≥ threshold.
    Transport waterfall: HTTP → Direct → Stub.

    Args:
        payload: dict with keys: alliance, threat_score, request_path,
                 client_ip, timestamp
    """
    guard_id = str(payload.get("guard_id", ""))
    svc_headers = generate_service_token(guard_id, "")

    # 1. HTTP mode
    holomisha_url = _get_holomisha_url()
    if holomisha_url:
        try:
            return await _guard_via_http(payload, svc_headers)
        except Exception as exc:
            logger.warning(
                "holomisha_guard_http failed (%s) — falling back to direct", exc
            )

    # 2. Direct mode
    try:
        return await _guard_via_direct(payload, svc_headers)
    except Exception as exc:
        logger.warning(
            "holomisha_guard_direct failed (%s) — falling back to stub", exc
        )

    # 3. Stub
    logger.debug("holomisha_guard_stub: all transports failed")
    return _guard_stub(payload)


# ── Self-Healing Pipeline transport ──────────────────────────────────────────

_HOLOMISHA_HEAL_ENDPOINT = "/v1/security/heal"


async def _heal_via_http(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """POST self-healing request to holomisha over HTTP."""
    if httpx is None:
        raise RuntimeError("httpx is not installed")

    url = _get_holomisha_url()
    if url is None:
        raise RuntimeError("HOLOMISHA_URL environment variable not set")
    full_url = f"{url.rstrip('/')}{_HOLOMISHA_HEAL_ENDPOINT}"

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        resp = await client.post(full_url, json=payload, headers=service_headers)
        resp.raise_for_status()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        result = resp.json()
        result["_transport"] = "http"
        result["_elapsed_ms"] = round(elapsed_ms, 3)
        return result


async def _heal_via_direct(
    payload: Dict[str, Any],
    service_headers: Dict[str, str],
) -> Dict[str, Any]:
    """Call holomisha self_healing.run_self_healing() in-process."""
    import os as _os, sys as _sys
    holomisha_path = _os.path.normpath(
        _os.path.join(_os.path.dirname(__file__), "..", "..", "holomisha")
    )
    if holomisha_path not in _sys.path:
        _sys.path.insert(0, holomisha_path)

    from server.api.v1.self_healing import run_self_healing as _run_heal
    t0 = time.perf_counter()
    result = await _run_heal(payload)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    result["_transport"] = "direct"
    result["_elapsed_ms"] = round(elapsed_ms, 3)
    return result


def _heal_stub(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Stub self-healing response when holomisha is unavailable."""
    import hashlib as _hl
    heal_id   = str(payload.get("heal_id", "stub-heal-00000000"))
    stub_hash = _hl.sha256(f"{heal_id}|stub".encode("utf-8")).hexdigest()
    return {
        "heal_id":          heal_id,
        "pipeline":         "SelfHealingPipeline",
        "pipeline_id":      heal_id,
        "started_at":       "",
        "elapsed_ms":       0.0,
        "phase1_judge":     {},
        "phase2_smith":     {},
        "phase3_exorcist":  {},
        "proof_chain_root": stub_hash,
        "heal_approved":    False,
        "verdict":          "UNKNOWN",
        "risk_score":       0.0,
        "patches_count":    0,
        "patches_approved": 0,
        "patches_rejected": 0,
        "overall_status":   "NOTHING_TO_VERIFY",
        "complexity":       "O(N)",
        "_transport":       "stub",
        "_stub_reason":     "holomisha_unavailable",
    }


async def run_self_healing(
    payload: Dict[str, Any],
    job_id: str = "",
    user_id: str = "",
) -> Dict[str, Any]:
    """
    Run Self-Healing Pipeline (Judge→Smith→Exorcist) via holomisha Ψ.

    Transport waterfall: HTTP → Direct → Stub.

    Args:
        payload: dict with keys:
          adapter_results    — list of adapter finding dicts
          findings_override  — list of findings (skip JudgeAdapter)
          heal_id            — UUID for tracing
        job_id:  UUID for service token binding (INT-03)
        user_id: Optional user ID for audit trail
    """
    if not job_id:
        import uuid as _uuid
        job_id = str(_uuid.uuid4())

    svc_headers = generate_service_token(job_id, user_id)
    if "heal_id" not in payload:
        payload = {**payload, "heal_id": job_id}

    # 1. HTTP mode
    holomisha_url = _get_holomisha_url()
    if holomisha_url:
        try:
            return await _heal_via_http(payload, svc_headers)
        except Exception as exc:
            logger.warning(
                "holomisha_heal_http failed (%s) — falling back to direct", exc
            )

    # 2. Direct mode
    try:
        return await _heal_via_direct(payload, svc_headers)
    except Exception as exc:
        logger.warning(
            "holomisha_heal_direct failed (%s) — falling back to stub", exc
        )

    # 3. Stub
    logger.error("holomisha_heal_stub: all transports failed for job=%s", job_id)
    return _heal_stub(payload)


def get_transport_status() -> Dict[str, Any]:
    """
    Report which transport is active. Used by /synergy/status.
    Includes circuit breaker status for monitoring.
    """
    url = _get_holomisha_url()
    direct_available = _ensure_direct_import(
    ) if not _direct_import_attempted else _direct_verify_fn is not None

    cb_status = _http_circuit_breaker.get_status()

    return {
        "http_url":         url or None,
        "http_enabled":     bool(url),
        "direct_available": direct_available,
        "active_transport": "http" if url else ("direct" if direct_available else "stub"),
        "circuit_breaker": cb_status,
    }
