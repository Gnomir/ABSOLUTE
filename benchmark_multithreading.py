"""
Multi-Threading Performance Benchmark for Rust Native Extension

Tests the impact of Rayon thread pool on performance.
Expected: 6x improvement on 6-core CPU (189M → 1.13B ops/sec)

Usage:
    python benchmark_multithreading.py
    
Author: Chief Architect
Date: May 10, 2026
"""
import os
import sys
import time
import numpy as np
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))


def benchmark_thread_count(thread_count: int, batch_size: int = 10000, iterations: int = 1000):
    """
    Benchmark with specific thread count.

    Args:
        thread_count: Number of Rayon threads
        batch_size: Targets per batch
        iterations: Number of benchmark iterations

    Returns:
        dict: Performance metrics
    """
    # Set environment variable BEFORE importing engine
    os.environ["RAYON_NUM_THREADS"] = str(thread_count)

    # Force reimport to pick up new thread count
    if 'omega_core_native' in sys.modules:
        del sys.modules['omega_core_native']

    try:
        from omega_core_native import OmegaNativeEngine
    except ImportError as e:
        print(f"  [SKIP] Cannot import omega_core_native: {e}")
        return None

    # Initialize engine
    engine = OmegaNativeEngine(1000, batch_size)

    # Generate test data
    targets = np.random.random(batch_size).astype(np.float64) * 1000

    # Warmup (10 runs)
    for _ in range(10):
        engine.run_batch(targets)

    # Benchmark
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run_batch(targets)
    elapsed = time.perf_counter() - start

    # Calculate metrics
    total_ops = iterations * batch_size
    ops_per_sec = total_ops / elapsed
    avg_time_ms = (elapsed / iterations) * 1000

    return {
        'threads': thread_count,
        'batch_size': batch_size,
        'iterations': iterations,
        'elapsed_sec': elapsed,
        'ops_per_sec': ops_per_sec,
        'avg_time_ms': avg_time_ms,
    }


def run_benchmark_suite():
    """Run benchmark across multiple thread counts."""
    print("=" * 80)
    print(" RUST NATIVE MULTI-THREADING BENCHMARK")
    print("=" * 80)
    print()

    # Test configurations
    thread_counts = [1, 2, 4, 6, 8, 12]
    batch_size = 10000
    iterations = 1000

    print(f"Configuration:")
    print(f"  Batch size:     {batch_size:,} targets")
    print(f"  Iterations:     {iterations:,} runs")
    print(f"  Qubits:         1,000")
    print(f"  Thread counts:  {thread_counts}")
    print()
    print("=" * 80)
    print()

    results = []
    baseline_ops = None

    for threads in thread_counts:
        print(f"[{threads:2d} threads] Benchmarking...", end=" ", flush=True)

        result = benchmark_thread_count(threads, batch_size, iterations)

        if result is None:
            print("[SKIP]")
            continue

        results.append(result)

        # Track baseline (single-threaded)
        if threads == 1:
            baseline_ops = result['ops_per_sec']

        # Calculate speedup
        speedup = result['ops_per_sec'] / baseline_ops if baseline_ops else 1.0

        print(
            f"{result['ops_per_sec']:>12,.0f} ops/sec ({speedup:.2f}x speedup)")

    # Summary
    if results:
        print()
        print("=" * 80)
        print(" PERFORMANCE SUMMARY")
        print("=" * 80)
        print()
        print(
            f"  {'Threads':<10} {'Ops/sec':>15} {'Avg Time (ms)':>15} {'Speedup':>10}")
        print(f"  {'-'*10} {'-'*15} {'-'*15} {'-'*10}")

        for r in results:
            speedup = r['ops_per_sec'] / \
                results[0]['ops_per_sec'] if results[0]['ops_per_sec'] > 0 else 0
            print(
                f"  {r['threads']:<10} {r['ops_per_sec']:>15,.0f} {r['avg_time_ms']:>15.4f} {speedup:>9.2f}x")

        # Peak performance
        peak = max(results, key=lambda r: r['ops_per_sec'])
        print()
        print(
            f"  Peak Performance: {peak['ops_per_sec']:,.0f} ops/sec ({peak['threads']} threads)")
        print(f"  Baseline (1 th):  {results[0]['ops_per_sec']:,.0f} ops/sec")
        print(
            f"  Max Speedup:      {peak['ops_per_sec']/results[0]['ops_per_sec']:.2f}x")
        print()

        # Historical comparison
        historical_peak = 300_000_000  # 300M ops/sec
        print(f"  Historical Peak:  {historical_peak:,.0f} ops/sec")
        print(
            f"  Current vs Hist:  {peak['ops_per_sec']/historical_peak*100:.1f}%")

        if peak['ops_per_sec'] > historical_peak:
            excess = (peak['ops_per_sec'] - historical_peak) / \
                historical_peak * 100
            print(f"  ✅ EXCEEDS historical peak by {excess:.1f}%!")
        else:
            gap = (historical_peak -
                   peak['ops_per_sec']) / historical_peak * 100
            print(f"  ⚠️  Below historical peak by {gap:.1f}%")

        print()
        print("=" * 80)
        print(" BENCHMARK COMPLETE")
        print("=" * 80)

        return results
    else:
        print("[ERROR] No results collected")
        return None


if __name__ == "__main__":
    results = run_benchmark_suite()

    if results:
        peak = max(results, key=lambda r: r['ops_per_sec'])
        print(
            f"\n[RESULT] Peak: {peak['ops_per_sec']:,.0f} ops/sec with {peak['threads']} threads")
        sys.exit(0)
    else:
        print("\n[ERROR] Benchmark failed")
        sys.exit(1)
