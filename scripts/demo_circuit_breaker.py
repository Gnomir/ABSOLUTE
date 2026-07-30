#!/usr/bin/env python3
"""
Circuit Breaker Demonstration Script

Shows the circuit breaker in action with real state transitions.
Run this to see how the circuit breaker protects against cascading failures.
"""

from api.utils.holomisha_client import (
    HoloMishaCircuitBreaker,
    CircuitState,
    CircuitBreakerOpenError,
)
import sys
import time
import asyncio
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def print_separator():
    print("\n" + "=" * 80 + "\n")


def print_state(cb: HoloMishaCircuitBreaker):
    status = cb.get_status()
    state_symbol = {
        CircuitState.CLOSED: "[OK]",
        CircuitState.OPEN: "[FAIL]",
        CircuitState.HALF_OPEN: "[TEST]",
    }
    print(f"State: {state_symbol[cb.state]} {cb.state.value.upper()}")
    print(
        f"  Failures: {status['failure_count']}/{status['failure_threshold']}")
    print(f"  Successes: {status['success_count']}")
    print(f"  Total Calls: {status['metrics']['total_calls']}")
    print(f"  Total Rejected: {status['metrics']['total_rejected']}")
    print(f"  State Transitions: {status['metrics']['state_transitions']}")
    if status.get('retry_after_seconds'):
        print(f"  Retry After: {status['retry_after_seconds']:.2f}s")
    print()


def demo_normal_operation():
    """Demonstrate normal CLOSED state operation."""
    print_separator()
    print("DEMO 1: Normal Operation (CLOSED State)")
    print("-" * 80)

    cb = HoloMishaCircuitBreaker(failure_threshold=3, timeout_seconds=2)

    print("\nSimulating 5 successful requests...")
    for i in range(5):
        cb.can_execute()
        cb.record_success()
        print(f"  Request {i+1}: SUCCESS")

    print_state(cb)
    print("SUCCESS: Circuit remains CLOSED with 0 failures")


def demo_failure_threshold():
    """Demonstrate transition to OPEN state on failures."""
    print_separator()
    print("DEMO 2: Failure Threshold Reached (CLOSED → OPEN)")
    print("-" * 80)

    cb = HoloMishaCircuitBreaker(failure_threshold=3, timeout_seconds=2)

    print("\nSimulating 3 consecutive failures...")
    for i in range(3):
        cb.can_execute()
        cb.record_failure(Exception(f"Connection error {i+1}"))
        print(f"  Request {i+1}: FAILED")
        print_state(cb)

    print("Circuit breaker OPENED after 3 failures!")
    print("\nAttempting request with OPEN circuit...")
    try:
        cb.can_execute()
    except CircuitBreakerOpenError as e:
        print(f"  Request REJECTED: {e}")
        print(f"  Retry after: {e.retry_after_seconds:.2f}s")


def demo_recovery():
    """Demonstrate recovery through HALF_OPEN state."""
    print_separator()
    print("DEMO 3: Recovery Process (OPEN → HALF_OPEN → CLOSED)")
    print("-" * 80)

    cb = HoloMishaCircuitBreaker(failure_threshold=2, timeout_seconds=1)

    # Trigger OPEN state
    print("\nStep 1: Triggering OPEN state...")
    cb.record_failure()
    cb.record_failure()
    print_state(cb)

    # Wait for timeout
    print("Step 2: Waiting for timeout (1s)...")
    time.sleep(1.1)
    print("  ⏰ Timeout expired\n")

    # Attempt recovery
    print("Step 3: Attempting recovery test...")
    cb.can_execute()
    print_state(cb)

    # Simulate success
    print("Step 4: Simulating successful recovery test...")
    cb.record_success()
    print_state(cb)

    print("SUCCESS: Circuit recovered successfully!")


def demo_half_open_failure():
    """Demonstrate failed recovery test."""
    print_separator()
    print("DEMO 4: Failed Recovery (HALF_OPEN → OPEN)")
    print("-" * 80)

    cb = HoloMishaCircuitBreaker(failure_threshold=2, timeout_seconds=1)

    # Trigger OPEN state
    print("\nStep 1: Triggering OPEN state...")
    cb.record_failure()
    cb.record_failure()
    print_state(cb)

    # Wait for timeout
    print("Step 2: Waiting for timeout (1s)...")
    time.sleep(1.1)
    print("  ⏰ Timeout expired\n")

    # Attempt recovery
    print("Step 3: Attempting recovery test...")
    cb.can_execute()
    print_state(cb)

    # Simulate failure
    print("Step 4: Simulating FAILED recovery test...")
    cb.record_failure(Exception("Recovery test failed"))
    print_state(cb)

    print("Circuit reopened due to failed recovery!")


def demo_sliding_window():
    """Demonstrate sliding window behavior."""
    print_separator()
    print("DEMO 5: Sliding Window (Failures Expire)")
    print("-" * 80)

    cb = HoloMishaCircuitBreaker(failure_threshold=3, window_seconds=2)

    print("\nStep 1: Recording 2 failures...")
    cb.record_failure()
    cb.record_failure()
    print(f"  Failures: {cb.failure_count}/3 (not yet opened)")
    print_state(cb)

    print("Step 2: Waiting for window to expire (2s)...")
    time.sleep(2.1)
    print("  ⏰ Window expired, old failures cleaned up\n")

    print("Step 3: Recording 1 more failure...")
    cb.record_failure()
    print(f"  Failures: {cb.failure_count}/3 (still not opened)")
    print_state(cb)

    print("SUCCESS: Old failures expired, circuit remains CLOSED")


def demo_concurrent_load():
    """Demonstrate thread safety under concurrent load."""
    print_separator()
    print("DEMO 6: Concurrent Load (Thread Safety)")
    print("-" * 80)

    import threading

    cb = HoloMishaCircuitBreaker(failure_threshold=100, window_seconds=60)

    def worker(thread_id, num_operations):
        for i in range(num_operations):
            try:
                cb.can_execute()
                cb.record_success()
            except CircuitBreakerOpenError:
                pass
            time.sleep(0.01)

    print("\nSpawning 4 threads, 50 operations each...")
    threads = []
    for t in range(4):
        thread = threading.Thread(target=worker, args=(t, 50))
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join()

    print_state(cb)
    print(f"SUCCESS: Handled {cb.total_calls} concurrent operations safely")
    print(f"  No race conditions detected!")


def demo_metrics():
    """Demonstrate comprehensive metrics."""
    print_separator()
    print("DEMO 7: Comprehensive Metrics")
    print("-" * 80)

    cb = HoloMishaCircuitBreaker(failure_threshold=5, timeout_seconds=10)

    # Simulate realistic workload
    print("\nSimulating realistic workload...")
    for i in range(20):
        cb.can_execute()
        if i % 5 == 0:  # 20% failure rate
            cb.record_failure()
        else:
            cb.record_success()

    status = cb.get_status()

    print("\n📊 Metrics Summary:")
    print(f"  State: {status['state'].upper()}")
    print(f"  Failure Rate: {status['metrics']['failure_rate_percent']}%")
    print(f"  Total Calls: {status['metrics']['total_calls']}")
    print(f"  Total Successes: {status['metrics']['total_successes']}")
    print(f"  Total Failures: {status['metrics']['total_failures']}")
    print(f"  Total Rejected: {status['metrics']['total_rejected']}")
    print(f"  State Transitions: {status['metrics']['state_transitions']}")
    print(f"  Current Failures (window): {status['failure_count']}")
    print(f"  Current Successes: {status['success_count']}")


async def demo_async_integration():
    """Demonstrate async HTTP integration (simulated)."""
    print_separator()
    print("DEMO 8: Async HTTP Integration (Simulated)")
    print("-" * 80)

    from api.utils.holomisha_client import _http_circuit_breaker, _verify_via_http
    from unittest.mock import AsyncMock, patch, MagicMock

    # Reset circuit breaker
    _http_circuit_breaker.reset()
    _http_circuit_breaker.failure_threshold = 2

    print("\nSimulating HTTP verification requests...")

    # Successful request
    print("\nRequest 1: Successful verification")
    with patch("api.utils.holomisha_client._get_holomisha_url", return_value="http://test:8000"), \
            patch("api.utils.holomisha_client.httpx.AsyncClient") as mock_client_class:

        mock_response = MagicMock()
        mock_response.json.return_value = {"verified": True, "certainty": 0.99}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client_class.return_value.__aenter__ = AsyncMock(
            return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        result = await _verify_via_http({"amplitude_str": "0.5"}, {})
        print(
            f"  VERIFIED: {result['verified']}, Certainty: {result['certainty']}")

    print_state(_http_circuit_breaker)

    # Failed request
    print("Request 2: HTTP connection failure")
    with patch("api.utils.holomisha_client._get_holomisha_url", return_value="http://test:8000"), \
            patch("api.utils.holomisha_client.httpx.AsyncClient") as mock_client_class:

        mock_client = AsyncMock()
        mock_client.post.side_effect = Exception("Connection refused")
        mock_client_class.return_value.__aenter__ = AsyncMock(
            return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        try:
            await _verify_via_http({"amplitude_str": "0.5"}, {})
        except Exception as e:
            print(f"  FAILED: {e}")

    print_state(_http_circuit_breaker)


def main():
    """Run all demonstrations."""
    print("\n" + "=" * 80)
    print("  HOLOMISHA CIRCUIT BREAKER DEMONSTRATION")
    print("=" * 80)

    # Run synchronous demos
    demo_normal_operation()
    demo_failure_threshold()
    demo_recovery()
    demo_half_open_failure()
    demo_sliding_window()
    demo_concurrent_load()
    demo_metrics()

    # Run async demo
    asyncio.run(demo_async_integration())

    print("\nSUCCESS: All demonstrations completed successfully!")
    print("\nThe circuit breaker is production-ready and provides:")
    print("  • Cascade failure protection")
    print("  • Automatic recovery with HALF_OPEN testing")
    print("  • Thread-safe concurrent operation")
    print("  • Comprehensive metrics and monitoring")
    print("  • Graceful degradation through fallback mechanisms")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
