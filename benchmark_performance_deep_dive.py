"""
Performance Deep Dive: OmegaNativeEngine
Systematic analysis of performance characteristics
"""
from omega_core_native import OmegaNativeEngine
import numpy as np
import time


def benchmark_detailed():
    print("="*80)
    print(" OmegaNativeEngine Performance Deep Dive")
    print("="*80)
    print()

    # Test configuration
    qubit_count = 1000
    batch_size = 10000

    print(f"Configuration:")
    print(f"  Qubits: {qubit_count}")
    print(f"  Batch Size: {batch_size:,}")
    print()

    # Initialize engine
    engine = OmegaNativeEngine(qubit_count)
    targets = np.random.random(batch_size).astype(np.float64)

    # Phase 1: Cold Start Analysis
    print("-"*80)
    print(" PHASE 1: Cold Start Analysis (20 runs)")
    print("-"*80)
    print()
    print(f"{'Run':<6} {'Time (ms)':<12} {'Ops/sec':<18} {'Cumulative Avg':<18}")
    print("-"*80)

    times = []
    for i in range(20):
        start = time.perf_counter()
        p, x, y = engine.run_batch(targets)
        elapsed = (time.perf_counter() - start) * 1000
        ops = batch_size / (elapsed / 1000)
        times.append(elapsed)

        cumulative_avg = sum(times) / len(times)
        cumulative_ops = batch_size / (cumulative_avg / 1000)

        print(f"{i+1:<6} {elapsed:<12.4f} {ops:<18,.0f} {cumulative_ops:<18,.0f}")

    # Phase 2: Stability Analysis
    print()
    print("-"*80)
    print(" PHASE 2: Stability Analysis (100 runs)")
    print("-"*80)
    print()

    all_times = []
    for i in range(100):
        start = time.perf_counter()
        p, x, y = engine.run_batch(targets)
        elapsed = (time.perf_counter() - start) * 1000
        all_times.append(elapsed)

    avg_time = sum(all_times) / len(all_times)
    min_time = min(all_times)
    max_time = max(all_times)
    avg_ops = batch_size / (avg_time / 1000)
    peak_ops = batch_size / (min_time / 1000)

    print(f"Statistics:")
    print(f"  Average: {avg_time:.4f}ms ({avg_ops:,.0f} ops/sec)")
    print(f"  Minimum: {min_time:.4f}ms ({peak_ops:,.0f} ops/sec) <-- PEAK")
    print(f"  Maximum: {max_time:.4f}ms")
    print(f"  Variance: {max_time - min_time:.4f}ms")
    print()

    # Phase 3: Different Qubit Counts
    print("-"*80)
    print(" PHASE 3: Qubit Count Scaling")
    print("-"*80)
    print()
    print(f"{'Qubits':<10} {'Time (ms)':<12} {'Ops/sec':<18} {'Engine Type':<20}")
    print("-"*80)

    for qubits in [10, 50, 100, 500, 1000]:
        eng = OmegaNativeEngine(qubits)
        targets_test = np.random.random(batch_size).astype(np.float64)

        # Warmup
        for _ in range(5):
            eng.run_batch(targets_test)

        # Benchmark
        start = time.perf_counter()
        p, x, y = eng.run_batch(targets_test)
        elapsed = (time.perf_counter() - start) * 1000
        ops = batch_size / (elapsed / 1000)

        print(f"{qubits:<10} {elapsed:<12.4f} {ops:<18,.0f} {'rust_native':<20}")

    # Phase 4: Different Batch Sizes
    print()
    print("-"*80)
    print(" PHASE 4: Batch Size Scaling (qubits=1000)")
    print("-"*80)
    print()
    print(f"{'Batch Size':<12} {'Time (ms)':<12} {'Ops/sec':<18} {'Speedup':<12}")
    print("-"*80)

    baseline_ops = None
    for bs in [1, 10, 100, 1000, 10000, 100000]:
        eng = OmegaNativeEngine(qubit_count)
        targets_test = np.random.random(bs).astype(np.float64)

        # Warmup
        for _ in range(5):
            eng.run_batch(targets_test)

        # Benchmark
        iterations = max(10, 100000 // bs)
        start = time.perf_counter()
        for _ in range(iterations):
            eng.run_batch(targets_test)
        elapsed = (time.perf_counter() - start) / iterations * 1000
        ops = bs / (elapsed / 1000)

        if baseline_ops is None:
            baseline_ops = ops
            speedup = 1.0
        else:
            speedup = ops / baseline_ops

        print(f"{bs:<12} {elapsed:<12.4f} {ops:<18,.0f} {speedup:<12.1f}x")

    # Final Summary
    print()
    print("="*80)
    print(" PERFORMANCE SUMMARY")
    print("="*80)
    print()
    print(f"Peak Performance: {peak_ops:,.0f} ops/sec")
    print(f"Average Performance: {avg_ops:,.0f} ops/sec")
    print(f"Warmup Factor: {peak_ops / avg_ops:.2f}x")
    print()

    # Compare to documented targets
    print("="*80)
    print(" COMPARISON TO DOCUMENTED TARGETS")
    print("="*80)
    print()

    documented_targets = {
        "Python Baseline": 370_281,
        "Phase 1 Target": 1_500_000,
        "Phase 2 Target (SIMD)": 50_000_000,
        "Phase 3 Target (AVX512)": 150_000_000,
        "Phase 4 Target (Production)": 271_739_157
    }

    for target_name, target_ops in documented_targets.items():
        achievement = (peak_ops / target_ops) * 100
        status = "[OK]" if achievement >= 100 else "[REF]"
        print(f"{status} {target_name:<35} {target_ops:>15,} ops/sec | "
              f"We are at {achievement:.1f}%")

    print()
    return peak_ops, avg_ops


if __name__ == "__main__":
    peak, avg = benchmark_detailed()
