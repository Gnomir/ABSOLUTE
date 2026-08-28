# -*- coding: utf-8 -*-
"""
Tests for the universal architecture monitoring service (28.08.2026,
partner request: "універсальний моніторинг-сервіс для ядра,
архітектурних подій, RAST, WASM, PYTHON як резервних компонентів").

Covers:
- api/utils/architectural_events.py — event store (record/read/filter/bound)
- api/routes/_engine_shared.py::EngineCircuitBreaker — state transitions emit events
- api/routes/compute.py::_track_engine_status_transition — online<->offline detection
- api/routes/architecture_monitor.py — the two new endpoints
"""

import time
import pytest
from unittest.mock import MagicMock, patch

from api.utils.architectural_events import (
    record_event,
    get_recent_events,
    clear_events,
    _MAX_EVENTS,
)


@pytest.fixture(autouse=True)
def _reset_event_store():
    clear_events()
    yield
    clear_events()


class TestRecordAndReadEvents:
    def test_record_then_read_roundtrip(self):
        record_event("wasm_cold_start", "wasm_log_tensor", "info", "test message")
        events = get_recent_events(limit=10)
        assert len(events) == 1
        assert events[0]["category"] == "wasm_cold_start"
        assert events[0]["engine"] == "wasm_log_tensor"
        assert events[0]["severity"] == "info"
        assert events[0]["message"] == "test message"
        assert "timestamp" in events[0]

    def test_newest_first_order(self):
        record_event("a", "engine1", "info", "first")
        record_event("b", "engine2", "info", "second")
        record_event("c", "engine3", "info", "third")
        events = get_recent_events(limit=10)
        assert [e["category"] for e in events] == ["c", "b", "a"]

    def test_limit_caps_returned_count(self):
        for i in range(20):
            record_event("cat", "eng", "info", f"msg {i}")
        events = get_recent_events(limit=5)
        assert len(events) == 5

    def test_details_default_empty_dict(self):
        record_event("cat", "eng", "info", "msg")
        events = get_recent_events(limit=1)
        assert events[0]["details"] == {}

    def test_details_passed_through(self):
        record_event("cat", "eng", "info", "msg", {"key": "value"})
        events = get_recent_events(limit=1)
        assert events[0]["details"] == {"key": "value"}

    def test_never_raises_on_bad_input(self):
        # record_event must never propagate an exception into the caller —
        # observability must not break the code path it observes.
        record_event(None, None, None, None)  # type: ignore[arg-type]
        # should not raise


class TestFilters:
    def setup_method(self):
        clear_events()
        record_event("circuit_breaker_open", "wasm_log_tensor", "critical", "cb open")
        record_event("engine_status_changed", "rust_native", "warning", "rust down")
        record_event("wasm_cold_start", "wasm_log_tensor", "info", "cold start ok")

    def test_filter_by_category(self):
        events = get_recent_events(category="circuit_breaker_open")
        assert len(events) == 1
        assert events[0]["message"] == "cb open"

    def test_filter_by_engine(self):
        events = get_recent_events(engine="wasm_log_tensor")
        assert len(events) == 2

    def test_filter_by_severity(self):
        events = get_recent_events(severity="critical")
        assert len(events) == 1

    def test_filter_by_since(self):
        # time.time() resolution on this machine can return the identical
        # value for two calls a few microseconds apart, so force distinct
        # timestamps explicitly rather than relying on wall-clock spacing.
        clear_events()
        with patch("api.utils.architectural_events.time.time", return_value=1000.0):
            record_event("old", "eng", "info", "old event")
        cutoff = 1000.5
        with patch("api.utils.architectural_events.time.time", return_value=1001.0):
            record_event("new", "eng", "info", "new event")
        events = get_recent_events(since=cutoff)
        assert len(events) == 1
        assert events[0]["category"] == "new"

    def test_combined_filters_no_match(self):
        events = get_recent_events(category="circuit_breaker_open", engine="rust_native")
        assert events == []


class TestBoundedEviction:
    def test_store_never_exceeds_max_size(self):
        for i in range(_MAX_EVENTS + 50):
            record_event("cat", "eng", "info", f"msg {i}")
        events = get_recent_events(limit=_MAX_EVENTS + 100)
        assert len(events) == _MAX_EVENTS

    def test_oldest_evicted_first(self):
        for i in range(_MAX_EVENTS + 1):
            record_event("cat", "eng", "info", f"msg {i}")
        events = get_recent_events(limit=1)
        # the very first "msg 0" should have been evicted; newest is msg N
        assert events[0]["message"] == f"msg {_MAX_EVENTS}"


class TestCircuitBreakerEmitsEvents:
    """EngineCircuitBreaker state transitions must show up in the event store."""

    def test_open_transition_emits_event(self):
        from api.routes._engine_shared import EngineCircuitBreaker

        cb = EngineCircuitBreaker(name="test_engine", max_failures=2, window_seconds=60)
        cb.record_failure(weight=1.0)
        cb.record_failure(weight=1.0)  # crosses threshold -> OPEN

        events = get_recent_events(category="circuit_breaker_open")
        assert len(events) >= 1
        assert events[0]["engine"] == "test_engine"
        assert events[0]["severity"] == "critical"

    def test_half_open_transition_emits_event(self):
        from api.routes._engine_shared import EngineCircuitBreaker

        cb = EngineCircuitBreaker(
            name="test_engine2", max_failures=1, window_seconds=60, cooldown_seconds=0,
        )
        cb.record_failure(weight=1.0)  # -> OPEN
        assert cb.is_open() is False  # cooldown already elapsed -> flips to HALF_OPEN

        events = get_recent_events(category="circuit_breaker_half_open")
        assert len(events) >= 1
        assert events[0]["engine"] == "test_engine2"

    def test_closed_transition_emits_event(self):
        from api.routes._engine_shared import EngineCircuitBreaker

        cb = EngineCircuitBreaker(
            name="test_engine3", max_failures=1, window_seconds=60,
            cooldown_seconds=0, half_open_max_probes=1,
        )
        cb.record_failure(weight=1.0)  # -> OPEN
        cb.is_open()  # -> HALF_OPEN
        cb.record_success()  # -> CLOSED

        events = get_recent_events(category="circuit_breaker_closed")
        assert len(events) >= 1
        assert events[0]["engine"] == "test_engine3"


class TestEngineStatusTransitionTracking:
    """api/routes/compute.py::_track_engine_status_transition"""

    def test_no_event_on_first_observation(self):
        from api.routes.compute import _track_engine_status_transition, _last_engine_status

        _last_engine_status.clear()
        clear_events()
        _track_engine_status_transition("test_rust", "online")
        events = get_recent_events(category="engine_status_changed")
        assert events == []  # first observation is a baseline, not a transition

    def test_event_on_status_flip(self):
        from api.routes.compute import _track_engine_status_transition, _last_engine_status

        _last_engine_status.clear()
        clear_events()
        _track_engine_status_transition("test_rust2", "online")
        _track_engine_status_transition("test_rust2", "offline")

        events = get_recent_events(category="engine_status_changed")
        assert len(events) == 1
        assert events[0]["details"]["previous_status"] == "online"
        assert events[0]["details"]["new_status"] == "offline"
        assert events[0]["severity"] == "warning"

    def test_no_event_when_status_unchanged(self):
        from api.routes.compute import _track_engine_status_transition, _last_engine_status

        _last_engine_status.clear()
        clear_events()
        _track_engine_status_transition("test_rust3", "online")
        _track_engine_status_transition("test_rust3", "online")

        events = get_recent_events(category="engine_status_changed")
        assert events == []


class TestArchitectureMonitorEndpoints:
    @pytest.mark.asyncio
    async def test_status_endpoint_returns_four_engines(self):
        from api.routes.architecture_monitor import get_architecture_status

        with patch("api.routes.architecture_monitor._get_wasm_engine") as mock_wasm, \
             patch("api.routes.architecture_monitor._get_rust_engine") as mock_rust:
            mock_wasm.return_value = MagicMock(simd_initialized=True)
            mock_rust.return_value = MagicMock(
                run_batch=MagicMock(return_value=([1.0], [0.0], [1.0]))
            )
            result = await get_architecture_status()

        assert len(result.engines) == 4
        names = {e.engine_name for e in result.engines}
        assert names == {
            "rust_native", "wasm_log_tensor", "wasm_unlimited_sovereign", "python_fallback",
        }

    @pytest.mark.asyncio
    async def test_status_endpoint_reflects_offline_probe(self):
        from api.routes.architecture_monitor import get_architecture_status

        with patch("api.routes.architecture_monitor._get_wasm_engine") as mock_wasm, \
             patch("api.routes.architecture_monitor._get_rust_engine") as mock_rust:
            mock_wasm.return_value = None
            mock_rust.side_effect = RuntimeError("blocked")
            result = await get_architecture_status()

        rust = next(e for e in result.engines if e.engine_name == "rust_native")
        assert rust.online is False

    @pytest.mark.asyncio
    async def test_status_endpoint_python_fallback_always_online(self):
        from api.routes.architecture_monitor import get_architecture_status

        with patch("api.routes.architecture_monitor._get_wasm_engine") as mock_wasm, \
             patch("api.routes.architecture_monitor._get_rust_engine") as mock_rust:
            mock_wasm.return_value = None
            mock_rust.side_effect = RuntimeError("blocked")
            result = await get_architecture_status()

        py = next(e for e in result.engines if e.engine_name == "python_fallback")
        assert py.online is True

    @pytest.mark.asyncio
    async def test_status_endpoint_includes_recent_events(self):
        from api.routes.architecture_monitor import get_architecture_status

        record_event("wasm_cold_start", "wasm_log_tensor", "info", "test event for status")
        with patch("api.routes.architecture_monitor._get_wasm_engine") as mock_wasm, \
             patch("api.routes.architecture_monitor._get_rust_engine") as mock_rust:
            mock_wasm.return_value = MagicMock(simd_initialized=True)
            mock_rust.return_value = MagicMock(
                run_batch=MagicMock(return_value=([1.0], [0.0], [1.0]))
            )
            result = await get_architecture_status()

        assert any(e.message == "test event for status" for e in result.recent_events)

    @pytest.mark.asyncio
    async def test_events_endpoint_filters_by_category(self):
        from api.routes.architecture_monitor import get_architecture_events

        record_event("circuit_breaker_open", "wasm_log_tensor", "critical", "cb")
        record_event("wasm_cold_start", "wasm_log_tensor", "info", "cold")

        result = await get_architecture_events(
            limit=100, category="circuit_breaker_open", engine=None, severity=None,
        )
        assert len(result) == 1
        assert result[0].category == "circuit_breaker_open"

    @pytest.mark.asyncio
    async def test_events_endpoint_respects_limit(self):
        from api.routes.architecture_monitor import get_architecture_events

        for i in range(10):
            record_event("cat", "eng", "info", f"msg {i}")

        result = await get_architecture_events(
            limit=3, category=None, engine=None, severity=None,
        )
        assert len(result) == 3
