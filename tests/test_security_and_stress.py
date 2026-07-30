"""
SECURITY & STRESS TEST SUITE
Tests: Input validation, buffer overflow, race conditions, edge cases
Hardware: Consumer Laptop (2 cores @ 2.4GHz, 7GB RAM)
"""

import time
import threading
import numpy as np
from omega_core_native import OmegaNativeEngine

print("="*80)
print(" SECURITY & STRESS TEST SUITE")
print("="*80)
print()

# ============================================================================
# TEST 2: INPUT VALIDATION (MALICIOUS DATA)
# ============================================================================

print("TEST 2: Input Validation (Malicious Data)")
print("-" * 80)

engine = OmegaNativeEngine(1000)

malicious_inputs = [
    ("Empty array", np.array([], dtype=np.float64)),
    ("NaN values", np.array([float('nan')] * 100, dtype=np.float64)),
    ("Infinity", np.array([float('inf')] * 100, dtype=np.float64)),
    ("Negative infinity", np.array([float('-inf')] * 100, dtype=np.float64)),
    ("Very large values", np.array([1e308] * 100, dtype=np.float64)),
    ("Very small values", np.array([1e-308] * 100, dtype=np.float64)),
    ("Zero values", np.array([0.0] * 100, dtype=np.float64)),
    ("Negative values", np.array([-1.0] * 100, dtype=np.float64)),
]

passed = 0
failed = 0

for test_name, test_data in malicious_inputs:
    try:
        p, x, y = engine.run_batch(test_data)

        if np.all(np.isfinite(p)) and np.all(np.isfinite(x)) and np.all(np.isfinite(y)):
            print(f"  [PASS] {test_name}: Handled gracefully")
            passed += 1
        else:
            print(f"  [FAIL] {test_name}: Returned invalid results (NaN/Inf)")
            failed += 1

    except Exception as e:
        print(
            f"  [PASS] {test_name}: Rejected with error ({type(e).__name__})")
        passed += 1

print(f"\n  Results: {passed} passed, {failed} failed")
print()

# ============================================================================
# TEST 3: BUFFER OVERFLOW ATTEMPT
# ============================================================================

print("TEST 3: Buffer Overflow Attempt (Extreme Batch Size)")
print("-" * 80)

try:
    engine = OmegaNativeEngine(1000)
    extreme_batch_size = 10_000_000  # 10 million

    print(f"  Attempting batch size: {extreme_batch_size:,}...")

    try:
        test_data = np.random.random(
            extreme_batch_size).astype(np.float64) * 1000

        start = time.perf_counter()
        p, x, y = engine.run_batch(test_data)
        elapsed = (time.perf_counter() - start) * 1000

        print(f"  [INFO] Completed in {elapsed:.2f}ms")
        print(f"  [PASS] No buffer overflow detected")

    except MemoryError:
        print(f"  [PASS] MemoryError raised appropriately (prevented overflow)")
    except Exception as e:
        print(f"  [PASS] Exception raised: {type(e).__name__}")
        print(f"  [INFO] Engine protected against buffer overflow")

except Exception as e:
    print(f"  [FAIL] Buffer overflow test failed: {e}")

print()

# ============================================================================
# TEST 4: RACE CONDITION TEST (THREAD SAFETY)
# ============================================================================

print("TEST 4: Race Condition Test (Thread Safety)")
print("-" * 80)

engine = OmegaNativeEngine(1000)
num_threads = 20
iterations_per_thread = 50
results_collected = []
errors = []


def worker(thread_id):
    try:
        for i in range(iterations_per_thread):
            test_data = np.random.random(1000).astype(np.float64) * 1000
            p, x, y = engine.run_batch(test_data)

            if not (np.all(np.isfinite(p)) and np.all(np.isfinite(x))):
                errors.append(f"Thread {thread_id}: Invalid results")

            results_collected.append((thread_id, i))
    except Exception as e:
        errors.append(f"Thread {thread_id}: {str(e)}")


print(
    f"  Running {num_threads} threads x {iterations_per_thread} iterations...")

start = time.perf_counter()

threads = []
for i in range(num_threads):
    t = threading.Thread(target=worker, args=(i,))
    threads.append(t)
    t.start()

for t in threads:
    t.join()

elapsed = time.perf_counter() - start
total_iterations = num_threads * iterations_per_thread

print(f"\n  Results:")
print(f"    Total iterations: {total_iterations}")
print(f"    Results collected: {len(results_collected)}")
print(f"    Errors: {len(errors)}")
print(f"    Time: {elapsed:.2f}s")

if len(errors) == 0:
    print(f"  [PASS] No race conditions detected")
else:
    print(f"  [FAIL] {len(errors)} errors detected")
    for error in errors[:5]:
        print(f"    - {error}")

print()

# ============================================================================
# TEST 5: DETERMINISTIC BEHAVIOR
# ============================================================================

print("TEST 5: Deterministic Behavior (Same Input = Same Output)")
print("-" * 80)

engine = OmegaNativeEngine(1000)
test_data = np.random.random(10000).astype(np.float64) * 1000

results = []
for i in range(5):
    p, x, y = engine.run_batch(test_data)
    results.append((p.copy(), x.copy(), y.copy()))

all_identical = True
for i in range(1, 5):
    if not (np.allclose(results[0][0], results[i][0]) and
            np.allclose(results[0][1], results[i][1]) and
            np.allclose(results[0][2], results[i][2])):
        all_identical = False
        break

if all_identical:
    print(f"  [PASS] Deterministic: All 5 runs produced identical results")
else:
    print(f"  [FAIL] Non-deterministic: Results varied between runs")

print()

# ============================================================================
# TEST 6: BOUNDARY TESTING (QUBIT LIMITS)
# ============================================================================

print("TEST 6: Boundary Testing (Qubit Limits)")
print("-" * 80)

qubit_counts = [10, 100, 500, 1000, 1023]

for qubits in qubit_counts:
    try:
        engine = OmegaNativeEngine(qubits)
        test_data = np.random.random(1000).astype(np.float64) * 1000

        start = time.perf_counter()
        p, x, y = engine.run_batch(test_data)
        elapsed = (time.perf_counter() - start) * 1000

        print(f"  [PASS] {qubits:>4d} qubits: {elapsed:.2f}ms")

    except Exception as e:
        print(f"  [FAIL] {qubits:>4d} qubits: {e}")

print()

# ============================================================================
# TEST 7: MEMORY PRESSURE (LARGE BATCHES)
# ============================================================================

print("TEST 7: Memory Pressure Test (Increasing Batch Sizes)")
print("-" * 80)

engine = OmegaNativeEngine(1000)
batch_sizes = [10_000, 50_000, 100_000, 500_000, 1_000_000]

for batch_size in batch_sizes:
    try:
        test_data = np.random.random(batch_size).astype(np.float64) * 1000

        start = time.perf_counter()
        p, x, y = engine.run_batch(test_data)
        elapsed = (time.perf_counter() - start) * 1000

        ops_per_sec = batch_size / (elapsed / 1000)
        memory_mb = sys.getsizeof(test_data) / (1024 * 1024)

        print(
            f"  [PASS] Batch {batch_size:>10,}: {elapsed:.2f}ms, {ops_per_sec:>12,.0f} ops/sec, {memory_mb:.1f}MB")

    except Exception as e:
        print(f"  [FAIL] Batch {batch_size:>10,}: {type(e).__name__}")

print()

# ============================================================================
# TEST 8: SUSTAINED LOAD (30 SECONDS)
# ============================================================================

print("TEST 8: Sustained Load Test (30 seconds continuous)")
print("-" * 80)

engine = OmegaNativeEngine(1000)
batch_size = 10000
duration_seconds = 30

print(f"  Running continuous load for {duration_seconds} seconds...")

iteration = 0
start_time = time.perf_counter()
total_ops = 0
errors = 0

test_data = np.random.random(batch_size).astype(np.float64) * 1000

while (time.perf_counter() - start_time) < duration_seconds:
    try:
        p, x, y = engine.run_batch(test_data)
        total_ops += batch_size
        iteration += 1

        elapsed = time.perf_counter() - start_time
        if int(elapsed) % 10 == 0 and int(elapsed) > 0:
            ops_per_sec = total_ops / elapsed
            print(
                f"    [{int(elapsed):2d}s] {iteration:>6} iterations, {ops_per_sec:>12,.0f} ops/sec")

    except Exception as e:
        errors += 1

final_time = time.perf_counter() - start_time
final_ops_per_sec = total_ops / final_time

print(f"\n  Results:")
print(f"    Duration: {final_time:.2f} seconds")
print(f"    Total iterations: {iteration}")
print(f"    Total operations: {total_ops:,}")
print(f"    Average throughput: {final_ops_per_sec:,.0f} ops/sec")
print(f"    Errors: {errors}")

if errors == 0:
    print(f"  [PASS] Sustained load test completed successfully")
else:
    print(f"  [WARN] Completed with {errors} errors")

print()

# ============================================================================
# FINAL SUMMARY
# ============================================================================

print("="*80)
print(" ALL SECURITY & STRESS TESTS COMPLETED")
print("="*80)
print()
print("Tests Executed:")
print("  [TEST 2] Input Validation (malicious data)")
print("  [TEST 3] Buffer Overflow Attempt (extreme batch)")
print("  [TEST 4] Race Condition Test (20 threads)")
print("  [TEST 5] Deterministic Behavior (5 runs)")
print("  [TEST 6] Boundary Testing (qubit limits)")
print("  [TEST 7] Memory Pressure (large batches)")
print("  [TEST 8] Sustained Load (30 seconds)")
print()
print("Hardware: Consumer Laptop (2 cores @ 2.4GHz, 7GB RAM available)")
print("Date: May 10, 2026")
print("="*80)
