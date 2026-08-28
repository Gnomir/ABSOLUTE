"""A.B.S.O.L.U.T.E. - Prometheus Metrics & Monitoring

Production-grade monitoring with Prometheus metrics collection.
Tracks performance, errors, engine usage, and business metrics.

Author: Chief Architect
Date: 18 квітня 2026
Status: PRODUCTION READY
"""

import time
import logging
from typing import Dict, Any

from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
    REGISTRY,
)
from fastapi import Request, Response
from fastapi.responses import PlainTextResponse

logger = logging.getLogger(__name__)


# ============================================================================
# Prometheus Metrics Definitions
# ============================================================================

# HTTP Request Metrics
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "HTTP requests currently in progress",
    ["method", "endpoint"],
)

# Error Metrics
ERRORS_TOTAL = Counter(
    "errors_total",
    "Total errors by type",
    ["error_type", "endpoint"],
)

# Authentication Metrics
AUTH_ATTEMPTS_TOTAL = Counter(
    "auth_attempts_total",
    "Total authentication attempts",
    ["result"],  # success, failure
)

AUTH_TOKEN_REFRESHES = Counter(
    "auth_token_refreshes_total",
    "Total token refresh operations",
)

# Engine Metrics
ENGINE_COMPUTATIONS_TOTAL = Counter(
    "engine_computations_total",
    "Total computations by engine",
    ["engine_type", "status"],
)

ENGINE_COMPUTATION_DURATION = Histogram(
    "engine_computation_duration_seconds",
    "Engine computation duration",
    ["engine_type"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)

ENGINE_OPS_PER_SECOND = Gauge(
    "engine_ops_per_second",
    "Current operations per second by engine",
    ["engine_type"],
)

ENGINE_ACTIVE_JOBS = Gauge(
    "engine_active_jobs",
    "Number of active jobs by engine",
    ["engine_type"],
)

# Architectural Event Metrics (28.08.2026, partner request: universal
# monitoring service for core/architecture/Rust/WASM/Python) — see
# api/utils/architectural_events.py for the underlying event store.
ARCHITECTURAL_EVENTS_TOTAL = Counter(
    "architectural_events_total",
    "Total architectural events (circuit breaker transitions, engine "
    "status flips, cold starts, consensus/sentinel checks)",
    ["category", "engine", "severity"],
)

ENGINE_CIRCUIT_BREAKER_STATE = Gauge(
    "engine_circuit_breaker_state",
    "Circuit breaker state per engine (0=CLOSED, 1=HALF_OPEN, 2=OPEN)",
    ["engine"],
)

ENGINE_AVAILABILITY = Gauge(
    "engine_availability",
    "Live engine availability probe result (1=online, 0=offline)",
    ["engine"],
)

# License Metrics
LICENSE_VALIDATIONS_TOTAL = Counter(
    "license_validations_total",
    "Total license validations",
    ["result"],  # valid, invalid, expired
)

LICENSES_BY_TIER = Gauge(
    "licenses_by_tier",
    "Active licenses by tier",
    ["tier"],
)

# Rate Limiting Metrics
RATE_LIMIT_VIOLATIONS = Counter(
    "rate_limit_violations_total",
    "Total rate limit violations",
    ["tier"],
)

# Subscription & Billing Metrics
SUBSCRIPTION_EVENTS = Counter(
    "subscription_events_total",
    "Subscription lifecycle events",
    ["event_type"],  # created, upgraded, downgraded, cancelled
)

REVENUE_TOTAL = Counter(
    "revenue_total_cents",
    "Total revenue in cents",
    ["plan", "billing_cycle"],
)

# System Metrics
ACTIVE_WEBSOCKET_CONNECTIONS = Gauge(
    "active_websocket_connections",
    "Number of active WebSocket connections",
)

CACHE_HIT_RATE = Gauge(
    "cache_hit_rate",
    "Cache hit rate percentage",
    ["cache_type"],  # redis, lru
)

DATABASE_QUERY_DURATION = Histogram(
    "database_query_duration_seconds",
    "Database query duration",
    ["operation"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25),
)

# ============================================================================
# Phase 6: Enterprise Metrics (Multi-Tenant & RLS)
# ============================================================================

# Multi-tenant metrics
ACTIVE_TENANTS = Gauge(
    "active_tenants_total",
    "Number of unique active users in last 24h"
)

TENANT_COMPUTATIONS = Counter(
    "tenant_computations_total",
    "Computations per tenant",
    ["tenant_id", "engine_type"]
)

# RLS security metrics
RLS_VIOLATIONS_TOTAL = Counter(
    "rls_violations_total",
    "Row-level security violation attempts",
    ["table", "violation_type"]
)

RLS_ENFORCEMENT_TOTAL = Counter(
    "rls_enforcement_total",
    "RLS enforcement actions",
    ["user_id", "table", "operation"]
)

# SQLite performance metrics
SQLITE_QUERY_DURATION = Histogram(
    "sqlite_query_duration_seconds",
    "SQLite query execution time",
    ["table", "operation"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0)
)

SQLITE_CONNECTION_POOL = Gauge(
    "sqlite_active_connections",
    "Number of active SQLite connections"
)

# Job lifecycle metrics
JOB_STATUS_TRANSITIONS = Counter(
    "job_status_transitions_total",
    "Job status changes",
    ["from_status", "to_status"]
)

# Web platform metrics
WEB_PLATFORM_API_CALLS = Counter(
    "web_platform_api_calls_total",
    "API calls from web platform",
    ["endpoint", "method", "status"]
)

WEB_PLATFORM_PAGE_VIEWS = Counter(
    "web_platform_page_views_total",
    "Page views in web platform",
    ["page_path"]
)

# HoloMisha Circuit Breaker Metrics
HOLOMISHA_CB_STATE = Gauge(
    "holomisha_circuit_breaker_state",
    "Current circuit breaker state (0=closed, 1=open, 2=half_open)",
    ["state"]
)

HOLOMISHA_CB_REQUESTS_TOTAL = Counter(
    "holomisha_circuit_breaker_requests_total",
    "Total requests processed by circuit breaker",
    ["state"]
)

HOLOMISHA_CB_FAILURES_TOTAL = Counter(
    "holomisha_circuit_breaker_failures_total",
    "Total failures recorded by circuit breaker"
)

HOLOMISHA_CB_SUCCESSES_TOTAL = Counter(
    "holomisha_circuit_breaker_successes_total",
    "Total successes recorded by circuit breaker"
)

HOLOMISHA_CB_REJECTIONS_TOTAL = Counter(
    "holomisha_circuit_breaker_rejections_total",
    "Total requests rejected while circuit breaker is OPEN"
)

HOLOMISHA_CB_TRANSITIONS_TOTAL = Counter(
    "holomisha_circuit_breaker_transitions_total",
    "Total state transitions",
    ["from_state", "to_state", "reason"]
)

HOLOMISHA_CB_FAILURE_RATE = Gauge(
    "holomisha_circuit_breaker_failure_rate_percent",
    "Current failure rate percentage"
)

HOLOMISHA_CB_RETRY_AFTER = Gauge(
    "holomisha_circuit_breaker_retry_after_seconds",
    "Seconds until retry when circuit breaker is OPEN"
)


# ============================================================================
# FastAPI Middleware for Automatic Metrics Collection
# ============================================================================


async def prometheus_metrics_middleware(
    request: Request, call_next
) -> Response:
    """
    FastAPI middleware to automatically collect Prometheus metrics.

    This middleware tracks:
    - Request count by method/endpoint/status
    - Request duration (histogram)
    - Requests in progress
    - Error count
    """
    method = request.method
    endpoint = request.url.path

    # Track requests in progress
    HTTP_REQUESTS_IN_PROGRESS.labels(
        method=method, endpoint=endpoint
    ).inc()

    # Start timer
    start_time = time.time()

    try:
        # Process request
        response = await call_next(request)

        # Calculate duration
        duration = time.time() - start_time

        # Record metrics
        HTTP_REQUESTS_TOTAL.labels(
            method=method,
            endpoint=endpoint,
            status=response.status_code,
        ).inc()

        HTTP_REQUEST_DURATION.labels(
            method=method, endpoint=endpoint
        ).observe(duration)

        # Track errors (5xx status codes)
        if response.status_code >= 500:
            ERRORS_TOTAL.labels(
                error_type="server_error", endpoint=endpoint
            ).inc()

        return response

    except Exception as e:
        # Record exception
        duration = time.time() - start_time

        HTTP_REQUESTS_TOTAL.labels(
            method=method, endpoint=endpoint, status=500
        ).inc()

        HTTP_REQUEST_DURATION.labels(
            method=method, endpoint=endpoint
        ).observe(duration)

        ERRORS_TOTAL.labels(
            error_type=type(e).__name__, endpoint=endpoint
        ).inc()

        # Re-raise exception
        raise

    finally:
        # Decrement in-progress counter
        HTTP_REQUESTS_IN_PROGRESS.labels(
            method=method, endpoint=endpoint
        ).dec()


# ============================================================================
# Prometheus Metrics Endpoint
# ============================================================================


async def metrics_endpoint() -> PlainTextResponse:
    """
    Prometheus metrics endpoint.

    This endpoint should be exposed at /metrics and scraped
    by Prometheus server.

    Example Prometheus configuration:
        scrape_configs:
          - job_name: 'absolute-api'
            static_configs:
              - targets: ['localhost:8000']
            metrics_path: '/metrics'
    """
    metrics_data = generate_latest(REGISTRY)
    return PlainTextResponse(
        content=metrics_data.decode("utf-8"),
        media_type=CONTENT_TYPE_LATEST,
    )


# ============================================================================
# Helper Functions for Manual Metrics Recording
# ============================================================================


def record_auth_attempt(success: bool):
    """Record authentication attempt."""
    result = "success" if success else "failure"
    AUTH_ATTEMPTS_TOTAL.labels(result=result).inc()


def record_engine_computation(
    engine_type: str,
    duration: float,
    success: bool = True,
    ops_per_sec: float = 0,
):
    """Record engine computation metrics."""
    status = "success" if success else "failure"

    ENGINE_COMPUTATIONS_TOTAL.labels(
        engine_type=engine_type, status=status
    ).inc()

    ENGINE_COMPUTATION_DURATION.labels(
        engine_type=engine_type
    ).observe(duration)

    if ops_per_sec > 0:
        ENGINE_OPS_PER_SECOND.labels(
            engine_type=engine_type
        ).set(ops_per_sec)


def record_architectural_event(category: str, engine: str, severity: str):
    """Increment the architectural-event counter. Called from
    api/utils/architectural_events.py::record_event() — kept as a thin
    wrapper so the event store itself has no direct prometheus_client
    import (mirrors the _record_engine_usage -> record_engine_computation
    split already established for engine usage tracking).
    """
    ARCHITECTURAL_EVENTS_TOTAL.labels(
        category=category, engine=engine, severity=severity
    ).inc()


_CB_STATE_VALUES = {"CLOSED": 0, "HALF_OPEN": 1, "OPEN": 2}


def set_circuit_breaker_state(engine: str, state: str):
    """Set the circuit breaker state gauge. `state` must be one of
    CLOSED/HALF_OPEN/OPEN (EngineCircuitBreaker's own state strings)."""
    value = _CB_STATE_VALUES.get(state)
    if value is not None:
        ENGINE_CIRCUIT_BREAKER_STATE.labels(engine=engine).set(value)


def set_engine_availability(engine: str, online: bool):
    """Set the live engine-availability gauge (1=online, 0=offline)."""
    ENGINE_AVAILABILITY.labels(engine=engine).set(1 if online else 0)


def record_license_validation(valid: bool, expired: bool = False):
    """Record license validation attempt."""
    if expired:
        result = "expired"
    elif valid:
        result = "valid"
    else:
        result = "invalid"

    LICENSE_VALIDATIONS_TOTAL.labels(result=result).inc()


def record_subscription_event(event_type: str):
    """Record subscription lifecycle event."""
    SUBSCRIPTION_EVENTS.labels(event_type=event_type).inc()


def record_revenue(plan: str, billing_cycle: str, amount_cents: int):
    """Record revenue from subscription."""
    REVENUE_TOTAL.labels(
        plan=plan, billing_cycle=billing_cycle
    ).inc(amount_cents)


def record_rate_limit_violation(tier: str):
    """Record rate limit violation."""
    RATE_LIMIT_VIOLATIONS.labels(tier=tier).inc()


def set_active_jobs(engine_type: str, count: int):
    """Set active jobs count for engine."""
    ENGINE_ACTIVE_JOBS.labels(engine_type=engine_type).set(count)


def set_cache_hit_rate(cache_type: str, hit_rate: float):
    """Set cache hit rate percentage."""
    CACHE_HIT_RATE.labels(cache_type=cache_type).set(hit_rate)


def record_database_query(operation: str, duration: float):
    """Record database query duration."""
    DATABASE_QUERY_DURATION.labels(operation=operation).observe(duration)


def set_holomisha_cb_state(state: str, state_value: int):
    """Set HoloMisha circuit breaker state."""
    HOLOMISHA_CB_STATE.labels(state=state).set(state_value)


def record_holomisha_cb_request(state: str):
    """Record circuit breaker request."""
    HOLOMISHA_CB_REQUESTS_TOTAL.labels(state=state).inc()


def record_holomisha_cb_failure():
    """Record circuit breaker failure."""
    HOLOMISHA_CB_FAILURES_TOTAL.inc()


def record_holomisha_cb_success():
    """Record circuit breaker success."""
    HOLOMISHA_CB_SUCCESSES_TOTAL.inc()


def record_holomisha_cb_rejection():
    """Record circuit breaker rejection."""
    HOLOMISHA_CB_REJECTIONS_TOTAL.inc()


def record_holomisha_cb_transition(from_state: str, to_state: str, reason: str):
    """Record circuit breaker state transition."""
    HOLOMISHA_CB_TRANSITIONS_TOTAL.labels(
        from_state=from_state,
        to_state=to_state,
        reason=reason[:100]  # Truncate long reasons
    ).inc()


def set_holomisha_cb_failure_rate(rate: float):
    """Set circuit breaker failure rate."""
    HOLOMISHA_CB_FAILURE_RATE.set(rate)


def set_holomisha_cb_retry_after(seconds: float):
    """Set circuit breaker retry-after countdown."""
    HOLOMISHA_CB_RETRY_AFTER.set(seconds)


# ============================================================================
# Health Check with Metrics
# ============================================================================


def get_system_health_metrics() -> Dict[str, Any]:
    """
    Get system health metrics for /health endpoint.

    Returns current metrics summary for monitoring dashboards.
    """
    # Collect metrics from registry
    metrics = {
        "timestamp": time.time(),
        "active_requests": sum(
            sample.value
            for sample in HTTP_REQUESTS_IN_PROGRESS._metrics.values()
        ),
        "total_requests": sum(
            sample.value
            for sample in HTTP_REQUESTS_TOTAL._metrics.values()
        ),
        "total_errors": sum(
            sample.value
            for sample in ERRORS_TOTAL._metrics.values()
        ),
        "engine_stats": {
            "total_computations": sum(
                sample.value
                for sample in ENGINE_COMPUTATIONS_TOTAL._metrics.values()
            ),
        },
        "license_stats": {
            "total_validations": sum(
                sample.value
                for sample in LICENSE_VALIDATIONS_TOTAL._metrics.values()
            ),
        },
    }

    return metrics
