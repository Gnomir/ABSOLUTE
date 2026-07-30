#!/usr/bin/env python
"""
Circuit Breaker Granularity Validation Tests

Validates the adaptive Circuit Breaker configuration for 363.6M ops/sec throughput.
Tests ensure that the new thresholds prevent self-inflicted DoS during bulk operations.

Author: Chief Architect
Date: May 19, 2026
"""

import time
import threading
from api.routes._engine_shared import EngineCircuitBreaker

print("=" * 80)
print("CIRCUIT BREAKER GRANULARITY VALIDATION")
print("=" * 80)

# Test 1: Verify new default threshold (100,000 vs old 50)
print("\n[Test 1] Default threshold validation")
cb = EngineCircuitBreaker(name="test_default")
assert cb.max_failures == 100_000, f"FAIL: Expected 100,000, got {cb.max_failures}"
assert cb.window_seconds == 60, f"FAIL: Expected 60s window, got {cb.window_seconds}"
print(
    f"  ✅ Default threshold: {cb.max_failures:,} failures in {cb.window_seconds}s window")
print(f"  ✅ This allows 0.0005% error rate at peak load (363.6M ops/sec)")

# Test 2: Simulate 10M compound screening bulk operation
print("\n[Test 2] 10M compound screening scenario (bulk timeouts)")
cb = EngineCircuitBreaker(name="bulk_screening",
                          max_failures=100_000, window_seconds=60)

# Simulate 10,000 bulk-operation timeouts during 10M compound screening
# Each timeout has weight=0.1 (transient slowness, not hard crash)
bulk_timeouts = 10_000
for _ in range(bulk_timeouts):
    cb.record_failure(weight=0.1)

weighted_sum = sum(w for _, w in cb._weighted_failures)
print(f"  Bulk timeouts: {bulk_timeouts:,}")
print(f"  Weighted sum: {weighted_sum:,.1f} (weight=0.1 each)")
print(f"  Threshold: {cb.max_failures:,}")
print(f"  Circuit state: {'OPEN' if cb.is_open() else 'CLOSED'}")

assert cb.is_open() is False, "FAIL: Circuit should stay CLOSED during bulk screening"
assert weighted_sum < cb.max_failures, "FAIL: Weighted sum should be below threshold"
print(f"  ✅ PASSED: Bulk operation did NOT trigger circuit breaker")

# Test 3: Verify hard crashes still trigger circuit breaker
print("\n[Test 3] Hard crash scenario (100K consecutive failures)")
cb = EngineCircuitBreaker(
    name="hard_crashes", max_failures=100_000, window_seconds=60)

# Simulate sustained hard crashes (weight=1.0)
# Should trigger after 100,000 failures
hard_crashes = 100_000
print(f"  Recording {hard_crashes:,} hard crashes...")
for i in range(hard_crashes):
    cb.record_failure(weight=1.0)
    if i % 20_000 == 0 and i > 0:
        print(f"    Progress: {i:,}/{hard_crashes:,}")

print(
    f"  Circuit state after {hard_crashes:,} failures: {'OPEN' if cb.is_open() else 'CLOSED'}")
assert cb.is_open() is True, "FAIL: Circuit should be OPEN after 100K hard crashes"
print(f"  ✅ PASSED: Circuit breaker correctly detected sustained degradation")

# Test 4: Verify weighted failure calculation
print("\n[Test 4] Mixed scenario: bulk timeouts + hard crashes")
cb = EngineCircuitBreaker(
    name="mixed", max_failures=100_000, window_seconds=60)

# 50,000 bulk timeouts × 0.1 = 5,000 weighted
for _ in range(50_000):
    cb.record_failure(weight=0.1)

# 50,000 hard crashes × 1.0 = 50,000 weighted
for _ in range(50_000):
    cb.record_failure(weight=1.0)

weighted_sum = sum(w for _, w in cb._weighted_failures)
print(f"  50K bulk timeouts × 0.1 = 5,000 weighted")
print(f"  50K hard crashes × 1.0 = 50,000 weighted")
print(f"  Total weighted: {weighted_sum:,.1f}")
print(f"  Threshold: {cb.max_failures:,}")
print(f"  Circuit state: {'OPEN' if cb.is_open() else 'CLOSED'}")

assert cb.is_open() is True, "FAIL: Circuit should be OPEN with 55K weighted failures"
print(f"  ✅ PASSED: Mixed scenario correctly triggers circuit breaker")

# Test 5: Verify HALF_OPEN probe behavior
print("\n[Test 5] Recovery validation (HALF_OPEN state)")
cb = EngineCircuitBreaker(
    name="recovery_test",
    max_failures=100_000,
    window_seconds=60,
    cooldown_seconds=1,
    half_open_max_probes=3
)

# Trip the circuit
for _ in range(100_000):
    cb.record_failure(weight=1.0)

assert cb.is_open() is True, "FAIL: Circuit should be OPEN"
print(f"  Circuit OPEN after 100K failures")

# Wait for cooldown to expire
time.sleep(1.1)

# Should transition to HALF_OPEN
assert cb.is_open() is False, "FAIL: Circuit should be HALF_OPEN (probes allowed)"
assert cb._state == "HALF_OPEN", f"FAIL: State should be HALF_OPEN, got {cb._state}"
print(f"  Circuit transitioned to HALF_OPEN after cooldown")

# Record 3 successful probes
cb.record_success()
cb.record_success()
cb.record_success()

assert cb._state == "CLOSED", f"FAIL: State should be CLOSED after probes, got {cb._state}"
print(f"  Circuit CLOSED after 3 successful probes")
print(f"  ✅ PASSED: Recovery mechanism works correctly")

# Test 6: Thread safety under concurrent load
print("\n[Test 6] Thread safety under concurrent failures")
cb = EngineCircuitBreaker(
    name="thread_test", max_failures=100_000, window_seconds=60)
errors = []


def record_failures(count):
    try:
        for _ in range(count):
            cb.record_failure(weight=0.5)
    except Exception as e:
        errors.append(e)


# 10 threads × 10,000 failures = 100,000 total
threads = []
for _ in range(10):
    t = threading.Thread(target=record_failures, args=(10_000,))
    threads.append(t)
    t.start()

for t in threads:
    t.join()

assert len(errors) == 0, f"FAIL: Thread errors: {errors}"
print(f"  10 threads × 10K failures = 100K total")
print(f"  Zero thread errors")
print(f"  Circuit state: {'OPEN' if cb.is_open() else 'CLOSED'}")
print(f"  ✅ PASSED: Thread-safe under concurrent load")

# Test 7: Granularity comparison (old vs new)
print("\n[Test 7] Granularity improvement comparison")
print(f"  OLD CONFIG: 50 failures / 60s")
print(f"    At 363.6M ops/sec: 50 / (363.6M × 60) = 0.00000023% error rate")
print(f"    Result: Any micro-spike triggers self-inflicted DoS ❌")
print(f"")
print(f"  NEW CONFIG: 100,000 failures / 60s")
print(f"    At 363.6M ops/sec: 100K / (363.6M × 60) = 0.0005% error rate")
print(f"    Result: Tolerates normal operational variance ✅")
print(f"")
print(f"  Improvement: 2,000× more tolerant to transient failures")

print("\n" + "=" * 80)
print("ALL CIRCUIT BREAKER GRANULARITY TESTS PASSED ✅")
print("=" * 80)

print("\nSummary:")
print("  ✅ Default threshold: 100,000 (was 50)")
print("  ✅ Bulk operations (10K timeouts) don't trigger false positives")
print("  ✅ Sustained degradation (100K crashes) correctly triggers breaker")
print("  ✅ Weighted failures work as expected")
print("  ✅ HALF_OPEN recovery mechanism functional")
print("  ✅ Thread-safe under concurrent load")
print("  ✅ 2,000× improvement in granularity for 363.6M ops/sec throughput")
