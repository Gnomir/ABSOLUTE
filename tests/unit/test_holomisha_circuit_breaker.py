"""
Unit tests for HoloMisha Circuit Breaker implementation.

Tests cover:
- State transitions (CLOSED → OPEN → HALF_OPEN → CLOSED)
- Failure threshold and sliding window behavior
- Recovery testing in HALF_OPEN state
- Thread safety
- Metrics tracking
- Integration with HTTP calls
"""
import pytest
import time
import threading
from unittest.mock import patch, AsyncMock, MagicMock

from api.utils.holomisha_client import (
    HoloMishaCircuitBreaker,
    CircuitState,
    CircuitBreakerOpenError,
    _http_circuit_breaker,
    verify_amplitude,
    _verify_via_http,
)


class TestCircuitBreakerInitialization:
    """Test circuit breaker initialization and configuration."""

    def test_default_configuration(self):
        """Test default configuration values."""
        cb = HoloMishaCircuitBreaker()

        assert cb.failure_threshold == 5
        assert cb.timeout_seconds == 30.0
        assert cb.window_seconds == 60
        assert cb.half_open_max_calls == 3
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0
        assert cb.total_calls == 0

    def test_custom_configuration(self):
        """Test custom configuration values."""
        cb = HoloMishaCircuitBreaker(
            failure_threshold=10,
            timeout_seconds=60.0,
            window_seconds=120,
            half_open_max_calls=5,
        )

        assert cb.failure_threshold == 10
        assert cb.timeout_seconds == 60.0
        assert cb.window_seconds == 120
        assert cb.half_open_max_calls == 5

    @patch.dict(
        "os.environ",
        {
            "HOLOMISHA_CB_FAILURE_THRESHOLD": "8",
            "HOLOMISHA_CB_TIMEOUT_SECONDS": "45",
            "HOLOMISHA_CB_WINDOW_SECONDS": "90",
            "HOLOMISHA_CB_HALF_OPEN_MAX_CALLS": "4",
        },
    )
    def test_environment_variable_configuration(self):
        """Test configuration from environment variables."""
        cb = HoloMishaCircuitBreaker()

        assert cb.failure_threshold == 8
        assert cb.timeout_seconds == 45.0
        assert cb.window_seconds == 90
        assert cb.half_open_max_calls == 4


class TestStateTransitions:
    """Test circuit breaker state transitions."""

    def test_initial_state_closed(self):
        """Circuit breaker starts in CLOSED state."""
        cb = HoloMishaCircuitBreaker()
        assert cb.state == CircuitState.CLOSED
        assert cb.can_execute() is True

    def test_closed_to_open_on_threshold(self):
        """Transition from CLOSED to OPEN when failure threshold reached."""
        cb = HoloMishaCircuitBreaker(failure_threshold=3, window_seconds=60)

        # Record failures up to threshold
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED

        cb.record_failure()
        assert cb.state == CircuitState.CLOSED

        cb.record_failure()  # Third failure triggers OPEN
        assert cb.state == CircuitState.OPEN

    def test_open_rejects_requests(self):
        """OPEN state rejects requests with CircuitBreakerOpenError."""
        cb = HoloMishaCircuitBreaker(failure_threshold=1, timeout_seconds=30)

        # Trigger OPEN state
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        # Attempt to execute should raise CircuitBreakerOpenError
        with pytest.raises(CircuitBreakerOpenError) as exc_info:
            cb.can_execute()

        assert exc_info.value.state == CircuitState.OPEN
        assert exc_info.value.retry_after_seconds > 0
        assert exc_info.value.retry_after_seconds <= 30.0

    def test_open_to_half_open_after_timeout(self):
        """Transition from OPEN to HALF_OPEN after timeout expires."""
        cb = HoloMishaCircuitBreaker(failure_threshold=1, timeout_seconds=0.1)

        # Trigger OPEN state
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        # Wait for timeout to expire
        time.sleep(0.15)

        # Next execution attempt should transition to HALF_OPEN
        assert cb.can_execute() is True
        assert cb.state == CircuitState.HALF_OPEN

    def test_half_open_to_closed_on_success(self):
        """Transition from HALF_OPEN to CLOSED on successful recovery."""
        cb = HoloMishaCircuitBreaker(failure_threshold=1, timeout_seconds=0.1)

        # Trigger OPEN state
        cb.record_failure()
        time.sleep(0.15)
        cb.can_execute()  # Transition to HALF_OPEN
        assert cb.state == CircuitState.HALF_OPEN

        # Record success
        cb.record_success()
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0

    def test_half_open_to_open_on_failure(self):
        """Transition from HALF_OPEN back to OPEN on failure."""
        cb = HoloMishaCircuitBreaker(failure_threshold=1, timeout_seconds=0.1)

        # Trigger OPEN state
        cb.record_failure()
        time.sleep(0.15)
        cb.can_execute()  # Transition to HALF_OPEN
        assert cb.state == CircuitState.HALF_OPEN

        # Record failure during recovery test
        cb.record_failure()
        assert cb.state == CircuitState.OPEN


class TestSlidingWindow:
    """Test sliding window failure tracking."""

    def test_old_failures_expire_from_window(self):
        """Failures outside window don't count toward threshold."""
        cb = HoloMishaCircuitBreaker(failure_threshold=3, window_seconds=1)

        # Record 2 failures
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED

        # Wait for window to expire
        time.sleep(1.1)

        # Record 1 more failure (shouldn't trigger OPEN because old ones expired)
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED

    def test_failures_within_window_accumulate(self):
        """Failures within window accumulate toward threshold."""
        cb = HoloMishaCircuitBreaker(failure_threshold=3, window_seconds=60)

        # Record failures quickly (within window)
        cb.record_failure()
        cb.record_failure()
        cb.record_failure()

        assert cb.state == CircuitState.OPEN


class TestHalfOpenState:
    """Test HALF_OPEN state behavior."""

    def test_half_open_limits_concurrent_calls(self):
        """HALF_OPEN allows only limited concurrent test calls."""
        cb = HoloMishaCircuitBreaker(
            failure_threshold=1,
            timeout_seconds=0.1,
            half_open_max_calls=2,
        )

        # Trigger OPEN state
        cb.record_failure()
        time.sleep(0.15)

        # First two calls should be allowed
        assert cb.can_execute() is True
        assert cb.can_execute() is True

        # Third call should be rejected
        assert cb.can_execute() is False

    def test_half_open_resets_call_counter_on_transition(self):
        """HALF_OPEN resets call counter when transitioning from OPEN."""
        cb = HoloMishaCircuitBreaker(
            failure_threshold=1,
            timeout_seconds=0.1,
            half_open_max_calls=2,
        )

        # First cycle
        cb.record_failure()
        time.sleep(0.15)
        cb.can_execute()  # HALF_OPEN
        cb.can_execute()  # Second call
        cb.record_success()  # Back to CLOSED

        # Second cycle
        cb.record_failure()
        time.sleep(0.15)
        assert cb.can_execute() is True  # Should allow calls again


class TestMetrics:
    """Test circuit breaker metrics tracking."""

    def test_total_calls_tracked(self):
        """Total calls counter increments correctly."""
        cb = HoloMishaCircuitBreaker()

        cb.can_execute()
        cb.can_execute()
        cb.can_execute()

        assert cb.total_calls == 3

    def test_success_and_failure_counters(self):
        """Success and failure counters track correctly."""
        cb = HoloMishaCircuitBreaker()

        cb.record_success()
        cb.record_success()
        cb.record_failure()

        assert cb.total_successes == 2
        assert cb.total_failures == 1

    def test_rejected_counter_increments(self):
        """Rejected counter increments when OPEN."""
        cb = HoloMishaCircuitBreaker(failure_threshold=1, timeout_seconds=30)

        cb.record_failure()  # OPEN
        assert cb.state == CircuitState.OPEN

        # Attempt execution (should be rejected)
        with pytest.raises(CircuitBreakerOpenError):
            cb.can_execute()

        assert cb.total_rejected == 1

    def test_state_transitions_counter(self):
        """State transitions counter tracks correctly."""
        cb = HoloMishaCircuitBreaker(failure_threshold=1, timeout_seconds=0.1)

        cb.record_failure()  # CLOSED → OPEN (1 transition)
        assert cb.state_transitions == 1

        time.sleep(0.15)
        cb.can_execute()  # OPEN → HALF_OPEN (2 transitions)
        assert cb.state_transitions == 2

        cb.record_success()  # HALF_OPEN → CLOSED (3 transitions)
        assert cb.state_transitions == 3

    def test_get_status_returns_complete_info(self):
        """get_status() returns comprehensive status dict."""
        cb = HoloMishaCircuitBreaker(failure_threshold=5, timeout_seconds=30)

        cb.record_failure()
        cb.record_success()
        cb.can_execute()

        status = cb.get_status()

        assert "state" in status
        assert "failure_count" in status
        assert "success_count" in status
        assert "metrics" in status
        assert status["metrics"]["total_calls"] == 1
        assert status["metrics"]["total_failures"] == 1
        assert status["metrics"]["total_successes"] == 1


class TestThreadSafety:
    """Test circuit breaker thread safety."""

    def test_concurrent_failures(self):
        """Thread-safe handling of concurrent failures."""
        cb = HoloMishaCircuitBreaker(failure_threshold=100, window_seconds=60)

        def record_failures():
            for _ in range(50):
                cb.record_failure()

        threads = [threading.Thread(target=record_failures) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert cb.failure_count == 200

    def test_concurrent_state_transitions(self):
        """Thread-safe state transitions under concurrent load."""
        cb = HoloMishaCircuitBreaker(failure_threshold=10, timeout_seconds=0.1)

        def stress_test():
            for _ in range(100):
                try:
                    cb.can_execute()
                    cb.record_success()
                except CircuitBreakerOpenError:
                    pass

                time.sleep(0.01)
                cb.record_failure()

        threads = [threading.Thread(target=stress_test) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Should not raise any exceptions
        assert cb.state in [CircuitState.CLOSED,
                            CircuitState.OPEN, CircuitState.HALF_OPEN]


class TestReset:
    """Test manual reset functionality."""

    def test_reset_clears_all_state(self):
        """Reset clears all counters and returns to CLOSED."""
        cb = HoloMishaCircuitBreaker(failure_threshold=1)

        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        cb.reset()

        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0
        assert cb.failure_timestamps == []
        assert cb.total_rejected == 0  # Metrics NOT reset

    def test_reset_increments_state_transitions(self):
        """Reset counts as a state transition."""
        cb = HoloMishaCircuitBreaker()
        initial_transitions = cb.state_transitions

        cb.reset()

        assert cb.state_transitions == initial_transitions + 1


class TestIntegrationWithHTTP:
    """Test circuit breaker integration with HTTP calls."""

    @pytest.mark.asyncio
    async def test_http_call_records_success(self):
        """Successful HTTP call records success in circuit breaker."""
        import httpx as mock_httpx
        with patch("api.utils.holomisha_client._get_holomisha_url", return_value="http://test:8000"), \
                patch("api.utils.holomisha_client.httpx.AsyncClient") as mock_client_class:

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "verified": True, "certainty": 0.99}
            mock_response.raise_for_status = MagicMock()

            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value.__aenter__ = AsyncMock(
                return_value=mock_client)
            mock_client_class.return_value.__aexit__ = AsyncMock(
                return_value=None)

            _http_circuit_breaker.reset()
            initial_successes = _http_circuit_breaker.total_successes

            await _verify_via_http({"amplitude_str": "0.5", "recommended_tolerance": 1e-9}, {})

            assert _http_circuit_breaker.total_successes == initial_successes + 1

    @pytest.mark.asyncio
    async def test_http_call_records_failure(self):
        """Failed HTTP call records failure in circuit breaker."""
        import httpx as mock_httpx
        with patch("api.utils.holomisha_client._get_holomisha_url", return_value="http://test:8000"), \
                patch("api.utils.holomisha_client.httpx.AsyncClient") as mock_client_class:

            mock_client = AsyncMock()
            mock_client.post.side_effect = Exception("Connection refused")
            mock_client_class.return_value.__aenter__ = AsyncMock(
                return_value=mock_client)
            mock_client_class.return_value.__aexit__ = AsyncMock(
                return_value=None)

            _http_circuit_breaker.reset()
            initial_failures = _http_circuit_breaker.total_failures

            with pytest.raises(Exception):
                await _verify_via_http({"amplitude_str": "0.5", "recommended_tolerance": 1e-9}, {})

            assert _http_circuit_breaker.total_failures == initial_failures + 1

    @pytest.mark.asyncio
    async def test_circuit_breaker_open_blocks_http(self):
        """OPEN circuit breaker prevents HTTP calls."""
        with patch("api.utils.holomisha_client._get_holomisha_url", return_value="http://test:8000"):
            # Force circuit breaker OPEN
            _http_circuit_breaker.reset()
            _http_circuit_breaker.failure_threshold = 1
            _http_circuit_breaker.record_failure()

            assert _http_circuit_breaker.state == CircuitState.OPEN

            with pytest.raises(CircuitBreakerOpenError):
                await _verify_via_http({"amplitude_str": "0.5", "recommended_tolerance": 1e-9}, {})


class TestCircuitBreakerOpenError:
    """Test CircuitBreakerOpenError exception."""

    def test_error_contains_retry_info(self):
        """Exception includes state and retry_after information."""
        error = CircuitBreakerOpenError(CircuitState.OPEN, 15.5)

        assert error.state == CircuitState.OPEN
        assert error.retry_after_seconds == 15.5
        assert "15.5" in str(error)
        # State value is lowercase in string representation
        assert "open" in str(error).lower()


class TestTransportStatus:
    """Test get_transport_status() includes circuit breaker info."""

    def test_status_includes_circuit_breaker(self):
        """get_transport_status() returns circuit breaker status."""
        from api.utils.holomisha_client import get_transport_status

        with patch("api.utils.holomisha_client._get_holomisha_url", return_value=None), \
                patch("api.utils.holomisha_client._ensure_direct_import", return_value=False):

            status = get_transport_status()

            assert "circuit_breaker" in status
            assert "state" in status["circuit_breaker"]
            assert "metrics" in status["circuit_breaker"]
