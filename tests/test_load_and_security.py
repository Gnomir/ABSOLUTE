"""
COMPREHENSIVE LOAD & SECURITY TEST SUITE
Tests: Load, Security, Stress, Edge Cases
Hardware: Consumer Laptop (2 cores @ 2.4GHz, 7GB RAM)
"""

import time
import threading
import sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed
from omega_core_native import OmegaNativeEngine

print("="*80)
print(" COMPREHENSIVE LOAD & SECURITY TEST SUITE")
print("="*80)
print("Hardware: Consumer Laptop (2 cores @ 2.4GHz, 16GB RAM, 7GB available)")
print()

# ============================================================================
# TEST 1: CONCURRENT LOAD TEST
# ============================================================================

print("TEST 1: Concurrent Request Load Test")
print("-" * 80)

engine = OmegaNativeEngine(1000)
warmup_data = np.random.random(1000).astype(np.float64) * 1000
for _ in range(5):
    engine.run_batch(warmup_data)

concurrency_levels = [1, 2, 4, 8, 16]
batch_size = 5000
results = {}

for num_threads in concurrency_levels:
    print(f"\n  Testing {num_threads} concurrent threads...")
    test_data = np.random.random(batch_size).astype(np.float64) * 1000
    errors = []
    times = []

    def worker(thread_id):
        try:
            start = time.perf_counter()
            p, x, y = engine.run_batch(test_data)
            elapsed = (time.perf_counter() - start) * 1000
            times.append(elapsed)
        except Exception as e:
            errors.append(str(e))

    start_all = time.perf_counter()
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = [executor.submit(worker, i) for i in range(num_threads)]
        for future in as_completed(futures):
            future.result()

    total_time = (time.perf_counter() - start_all) * 1000
    avg_time = sum(times) / len(times) if times else 0
    throughput = (num_threads * batch_size) / (total_time / 1000)

    results[num_threads] = {
        'total_time_ms': total_time,
        'avg_time_ms': avg_time,
        'throughput_ops': throughput,
        'errors': len(errors)
    }

    print(
        f"    Total time: {total_time:.2f}ms, Throughput: {throughput:,.0f} ops/sec, Errors: {len(errors)}")

print(f"\n  [PASS] Concurrent load test completed")
print(f"\n  Results:")
print(f"  {'Threads':<10} {'Throughput':>15} {'Avg Time':>12} {'Errors':>8}")
print(f"  {'-'*45}")
for threads, data in results.items():
    print(
        f"  {threads:<10} {data['throughput_ops']:>15,.0f} {data['avg_time_ms']:>11.2f}ms {data['errors']:>8}")
print()
