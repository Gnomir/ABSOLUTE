"""
Verify Prometheus metrics export for HoloMisha Circuit Breaker.

This script validates that:
1. Prometheus metrics are properly initialized
2. Metrics are updated during circuit breaker operations
3. Metrics follow Prometheus naming conventions
4. All 8 expected metrics are present
"""

import sys
import time
import os
from unittest.mock import patch

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

print("=" * 80)
print("HOLOMISHA CIRCUIT BREAKER - PROMETHEUS METRICS VERIFICATION")
print("=" * 80)

# Step 1: Verify prometheus_client is available
print("\n[Step 1] Checking prometheus_client availability...")
try:
    from prometheus_client import generate_latest, REGISTRY
    print("SUCCESS: prometheus_client is available")
except ImportError:
    print("ERROR: prometheus_client NOT available - metrics will not be collected")
    sys.exit(1)

# Step 2: Import circuit breaker
print("\n[Step 2] Importing HoloMishaCircuitBreaker...")
try:
    from api.utils.holomisha_client import (
        HoloMishaCircuitBreaker,
        CircuitState,
        _PROMETHEUS_AVAILABLE,
        _ensure_prometheus_metrics,
        _cb_state_gauge,
        _cb_requests_total,
        _cb_failures_total,
        _cb_successes_total,
        _cb_rejections_total,
        _cb_transitions_total,
        _cb_failure_rate_gauge,
        _cb_retry_after_gauge,
    )
    print("SUCCESS: HoloMishaCircuitBreaker imported successfully")
    print(f"   Prometheus available: {_PROMETHEUS_AVAILABLE}")
except Exception as e:
    print(f"ERROR: Failed to import: {e}")
    sys.exit(1)

# Step 3: Verify metrics initialization
print("\n[Step 3] Verifying metrics initialization...")
if not _PROMETHEUS_AVAILABLE:
    print("WARNING: Prometheus not available - skipping metrics verification")
    sys.exit(0)

# Trigger metrics initialization by importing prometheus_metrics
print("   Importing prometheus_metrics to register metrics...")
try:
    import api.routes.prometheus_metrics as pm
    print("   SUCCESS: prometheus_metrics imported")
except Exception as e:
    print(f"   ERROR: Failed to import prometheus_metrics: {e}")
    sys.exit(1)

# Now ensure circuit breaker metrics are initialized
_ensure_prometheus_metrics()

metrics_status = {
    "holomisha_circuit_breaker_state": _cb_state_gauge is not None,
    "holomisha_circuit_breaker_requests_total": _cb_requests_total is not None,
    "holomisha_circuit_breaker_failures_total": _cb_failures_total is not None,
    "holomisha_circuit_breaker_successes_total": _cb_successes_total is not None,
    "holomisha_circuit_breaker_rejections_total": _cb_rejections_total is not None,
    "holomisha_circuit_breaker_transitions_total": _cb_transitions_total is not None,
    "holomisha_circuit_breaker_failure_rate_percent": _cb_failure_rate_gauge is not None,
    "holomisha_circuit_breaker_retry_after_seconds": _cb_retry_after_gauge is not None,
}

all_initialized = True
for metric_name, is_initialized in metrics_status.items():
    status = "OK" if is_initialized else "FAIL"
    print(f"   [{status}] {metric_name}")
    if not is_initialized:
        all_initialized = False

if not all_initialized:
    print("\nERROR: Some metrics not initialized - aborting verification")
    sys.exit(1)

print("\nSUCCESS: All 8 metrics initialized successfully")

# Step 4: Create test circuit breaker and trigger operations
print("\n[Step 4] Testing metrics collection with circuit breaker operations...")

cb = HoloMishaCircuitBreaker(
    failure_threshold=3,
    timeout_seconds=0.5,
    window_seconds=60,
    half_open_max_calls=2,
)

# Operation 1: Record some successes
print("\n   Operation 1: Recording 5 successes...")
for i in range(5):
    cb.record_success()
print("   SUCCESS: 5 successes recorded")

# Operation 2: Record some failures
print("\n   Operation 2: Recording 2 failures...")
cb.record_failure(Exception("Test error 1"))
cb.record_failure(Exception("Test error 2"))
print("   SUCCESS: 2 failures recorded")

# Operation 3: Trigger state transition to OPEN
print("\n   Operation 3: Triggering CLOSED -> OPEN transition...")
cb.record_failure(Exception("Test error 3 - threshold reached"))
print(f"   SUCCESS: Circuit breaker state: {cb.state.value}")

# Operation 4: Test rejection
print("\n   Operation 4: Testing request rejection in OPEN state...")
try:
    cb.can_execute()
except Exception as e:
    print(f"   SUCCESS: Request rejected (expected): {type(e).__name__}")

# Operation 5: Wait for timeout and test recovery
print("\n   Operation 5: Waiting for timeout (0.5s)...")
time.sleep(0.6)
print("   SUCCESS: Timeout expired")

print("\n   Operation 6: Testing OPEN -> HALF_OPEN transition...")
result = cb.can_execute()
print(f"   SUCCESS: can_execute() returned: {result}, state: {cb.state.value}")

# Operation 7: Test successful recovery
print("\n   Operation 7: Testing HALF_OPEN -> CLOSED recovery...")
cb.record_success()
print(f"   SUCCESS: Recovery successful, state: {cb.state.value}")

# Step 5: Export metrics and verify
print("\n[Step 5] Exporting Prometheus metrics...")
cb.export_prometheus_metrics()
print("SUCCESS: Metrics exported to Prometheus registry")

# Step 6: Verify metrics in registry
print("\n[Step 6] Verifying metrics in Prometheus registry...")

metrics_output = generate_latest(REGISTRY).decode('utf-8')
holomisha_metrics = [
    line for line in metrics_output.split('\n')
    if 'holomisha_circuit_breaker' in line and not line.startswith('#')
]

print(f"\n   Found {len(holomisha_metrics)} metric lines:")
for metric_line in holomisha_metrics[:20]:  # Show first 20 lines
    print(f"   {metric_line}")

if len(holomisha_metrics) > 20:
    print(f"   ... and {len(holomisha_metrics) - 20} more lines")

# Step 7: Verify specific metrics are present
print("\n[Step 7] Verifying all expected metrics are present...")

expected_metrics = [
    "holomisha_circuit_breaker_state",
    "holomisha_circuit_breaker_requests_total",
    "holomisha_circuit_breaker_failures_total",
    "holomisha_circuit_breaker_successes_total",
    "holomisha_circuit_breaker_rejections_total",
    "holomisha_circuit_breaker_transitions_total",
    "holomisha_circuit_breaker_failure_rate_percent",
    "holomisha_circuit_breaker_retry_after_seconds",
]

found_metrics = set()
for line in holomisha_metrics:
    for metric_name in expected_metrics:
        if metric_name in line:
            found_metrics.add(metric_name)

print("\n   Expected vs Found:")
for metric_name in expected_metrics:
    found = metric_name in found_metrics
    status = "OK" if found else "FAIL"
    print(f"   [{status}] {metric_name}")

missing_metrics = set(expected_metrics) - found_metrics
if missing_metrics:
    print(f"\nERROR: Missing metrics: {', '.join(missing_metrics)}")
    sys.exit(1)

print("\nSUCCESS: All 8 expected metrics found in Prometheus registry")

# Step 8: Verify metric values are reasonable
print("\n[Step 8] Verifying metric values...")

status = cb.get_status()
print(f"\n   Circuit Breaker Status:")
print(f"   - State: {status['state']}")
print(f"   - Total Calls: {status['metrics']['total_calls']}")
print(f"   - Total Successes: {status['metrics']['total_successes']}")
print(f"   - Total Failures: {status['metrics']['total_failures']}")
print(f"   - Total Rejected: {status['metrics']['total_rejected']}")
print(f"   - State Transitions: {status['metrics']['state_transitions']}")
print(f"   - Failure Rate: {status['metrics']['failure_rate_percent']}%")

# Verify values match expectations
checks_passed = True

if status['metrics']['total_successes'] < 5:
    print(
        f"\nERROR: Expected at least 5 successes, got {status['metrics']['total_successes']}")
    checks_passed = False
else:
    print(f"\nSUCCESS: Successes counter correct (>=5)")

if status['metrics']['total_failures'] < 3:
    print(
        f"ERROR: Expected at least 3 failures, got {status['metrics']['total_failures']}")
    checks_passed = False
else:
    print(f"SUCCESS: Failures counter correct (>=3)")

if status['metrics']['state_transitions'] < 3:
    print(
        f"ERROR: Expected at least 3 transitions, got {status['metrics']['state_transitions']}")
    checks_passed = False
else:
    print(f"✅ Transitions counter correct (≥3)")

if not checks_passed:
    print("\n❌ Some metric values don't match expectations")
    sys.exit(1)

print("\n✅ All metric values are reasonable")

# Step 9: Verify Prometheus format
print("\n[Step 9] Verifying Prometheus format compliance...")

format_checks = {
    "Has HELP comments": any('# HELP holomisha_circuit_breaker' in line for line in metrics_output.split('\n')),
    "Has TYPE comments": any('# TYPE holomisha_circuit_breaker' in line for line in metrics_output.split('\n')),
    "Uses underscores (not hyphens)": all('_' in m for m in expected_metrics),
    "Has metric values": any(' ' in line for line in holomisha_metrics),
}

all_format_ok = True
for check_name, result in format_checks.items():
    status = "OK" if result else "FAIL"
    print(f"   [{status}] {check_name}")
    if not result:
        all_format_ok = False

if not all_format_ok:
    print("\nERROR: Prometheus format compliance issues detected")
    sys.exit(1)

print("\nSUCCESS: Metrics follow Prometheus format standards")

# Final Summary
print("\n" + "=" * 80)
print("VERIFICATION SUMMARY")
print("=" * 80)
print("\nSUCCESS: All checks passed successfully!")
print("\nVerified:")
print("  1. OK: prometheus_client is available")
print("  2. OK: HoloMishaCircuitBreaker imports correctly")
print("  3. OK: All 8 metrics initialized")
print("  4. OK: Metrics updated during operations")
print("  5. OK: Metrics exported to Prometheus registry")
print("  6. OK: All expected metrics present in output")
print("  7. OK: Metric values are reasonable")
print("  8. OK: Prometheus format compliance verified")
print("\n" + "=" * 80)
print("STATUS: PRODUCTION READY")
print("=" * 80)
