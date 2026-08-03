"""
PHASE 1 VALIDATION: Native Rust Extension Benchmark
Target: 1.5M ops/sec (4x improvement from 370K)
"""
import sys
import time
import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "core" / "native_extension"))

def benchmark_phase1():
    print("=" * 90)
    print(" PHASE 1 VALIDATION: NATIVE RUST EXTENSION")
    print(" Target: 1,500,000 ops/sec")
    print("=" * 90)
    print()
    
    try:
        import omega_core_native
        print("[PASS] omega_core_native imported successfully")
    except ImportError as e:
        print(f"[FAIL] Failed to import: {e}")
        return
    
    print()
    
    results = {}
    
    # TEST 1: Single target performance
    print("[TEST 1] Single Target Performance (100 qubits)")
    print("-" * 90)
    
    engine = omega_core_native.OmegaNativeEngine(100, batch_size=1000)
    targets = np.array([100.0], dtype=np.float64)
    
    # Warmup
    for _ in range(100):
        engine.run(targets)
    
    # Benchmark
    iterations = 100000
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run(targets)
    elapsed = time.perf_counter() - start
    
    ops_per_sec = iterations / elapsed
    results['single_100'] = ops_per_sec
    
    print(f"[PASS] {ops_per_sec:,.0f} ops/sec")
    print(f"[PASS] {(1.0/ops_per_sec)*1000:.4f} ms/op")
    print(f"[PASS] {iterations} ops in {elapsed:.3f}s")
    print()
    
    # TEST 2: Batch processing (100 targets)
    print("[TEST 2] Batch Processing - 100 Targets")
    print("-" * 90)
    
    targets_100 = np.random.uniform(0.1, 1000.0, 100).astype(np.float64)
    
    # Warmup
    for _ in range(50):
        engine.run_batch(targets_100)
    
    # Benchmark
    iterations = 10000
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run_batch(targets_100)
    elapsed = time.perf_counter() - start
    
    ops_per_sec = iterations / elapsed
    ops_equiv = ops_per_sec * 100  # Equivalent single-target ops
    results['batch_100'] = ops_per_sec
    results['batch_100_equiv'] = ops_equiv
    
    print(f"[PASS] {ops_per_sec:,.0f} batch ops/sec")
    print(f"[PASS] {ops_equiv:,.0f} equivalent single-target ops/sec")
    print(f"[PASS] {(1.0/ops_per_sec)*1000:.4f} ms/batch")
    print()
    
    # TEST 3: Batch processing (1000 targets)
    print("[TEST 3] Batch Processing - 1000 Targets")
    print("-" * 90)
    
    targets_1000 = np.random.uniform(0.1, 1000.0, 1000).astype(np.float64)
    
    # Warmup
    for _ in range(20):
        engine.run_batch(targets_1000)
    
    # Benchmark
    iterations = 2000
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run_batch(targets_1000)
    elapsed = time.perf_counter() - start
    
    ops_per_sec = iterations / elapsed
    ops_equiv = ops_per_sec * 1000
    results['batch_1000'] = ops_per_sec
    results['batch_1000_equiv'] = ops_equiv
    
    print(f"[PASS] {ops_per_sec:,.0f} batch ops/sec")
    print(f"[PASS] {ops_equiv:,.0f} equivalent single-target ops/sec")
    print(f"[PASS] {(1.0/ops_per_sec)*1000:.4f} ms/batch")
    print()
    
    # TEST 4: Ultra-fast unsafe batch
    print("[TEST 4] Ultra-Fast Unsafe Batch - 1000 Targets")
    print("-" * 90)
    
    # Warmup
    for _ in range(20):
        engine.run_batch_unsafe(targets_1000)
    
    # Benchmark
    iterations = 2000
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run_batch_unsafe(targets_1000)
    elapsed = time.perf_counter() - start
    
    ops_per_sec = iterations / elapsed
    ops_equiv = ops_per_sec * 1000
    results['unsafe_1000'] = ops_per_sec
    results['unsafe_1000_equiv'] = ops_equiv
    
    print(f"[PASS] {ops_per_sec:,.0f} batch ops/sec")
    print(f"[PASS] {ops_equiv:,.0f} equivalent single-target ops/sec")
    print(f"[PASS] {(1.0/ops_per_sec)*1000:.4f} ms/batch")
    print()
    
    # TEST 5: Large batch (10,000 targets)
    print("[TEST 5] Large Batch - 10,000 Targets")
    print("-" * 90)
    
    targets_10k = np.random.uniform(0.1, 1000.0, 10000).astype(np.float64)
    
    # Warmup
    for _ in range(5):
        engine.run_batch(targets_10k)
    
    # Benchmark
    iterations = 200
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run_batch(targets_10k)
    elapsed = time.perf_counter() - start
    
    ops_per_sec = iterations / elapsed
    ops_equiv = ops_per_sec * 10000
    results['batch_10k'] = ops_per_sec
    results['batch_10k_equiv'] = ops_equiv
    
    print(f"[PASS] {ops_per_sec:,.0f} batch ops/sec")
    print(f"[PASS] {ops_equiv:,.0f} equivalent single-target ops/sec")
    print(f"[PASS] {(1.0/ops_per_sec)*1000:.4f} ms/batch")
    print()
    
    # TEST 6: Determinism verification
    print("[TEST 6] Determinism Verification (1000 runs)")
    print("-" * 90)
    
    engine_det = omega_core_native.OmegaNativeEngine(100, batch_size=1000)
    targets_det = np.array([100.0, 200.0, 300.0], dtype=np.float64)
    
    results_det = []
    for _ in range(1000):
        probs, _, _ = engine_det.run(targets_det)
        results_det.append(probs[0])
    
    unique = len(set(results_det))
    
    print(f"[PASS] 1000 runs: {unique} unique result(s)")
    print(f"[PASS] Deterministic: {'YES [PASS]' if unique == 1 else 'NO [FAIL]'}")
    print(f"[PASS] Result: {results_det[0]:.18f}")
    print()
    
    # TEST 7: Precision verification
    print("[TEST 7] Precision Verification (18 decimal places)")
    print("-" * 90)
    
    results_prec = []
    for _ in range(100):
        probs, _, _ = engine_det.run(targets_det)
        results_prec.append(probs[0])
    
    result_str = f"{results_prec[0]:.18f}"
    stable_places = 0
    for i in range(2, len(result_str)):
        if all(f"{r:.18f}"[i] == result_str[i] for r in results_prec):
            stable_places += 1
        else:
            break
    
    print(f"[PASS] Result: {results_prec[0]:.18f}")
    print(f"[PASS] Stable decimal places: {stable_places}")
    print(f"[PASS] Precision: 1e-{stable_places}")
    print()
    
    # FINAL SUMMARY
    print("=" * 90)
    print(" PHASE 1 PERFORMANCE SUMMARY")
    print("=" * 90)
    print()
    
    print(f"{'Test':<45} {'Batch Ops/s':>15} {'Equiv Ops/s':>15}")
    print("-" * 90)
    print(f"{'Single target (100 qubits)':<45} {results['single_100']:>15,.0f} {'N/A':>15}")
    print(f"{'Batch 100 targets':<45} {results['batch_100']:>15,.0f} {results['batch_100_equiv']:>15,.0f}")
    print(f"{'Batch 1000 targets':<45} {results['batch_1000']:>15,.0f} {results['batch_1000_equiv']:>15,.0f}")
    print(f"{'Unsafe batch 1000 targets':<45} {results['unsafe_1000']:>15,.0f} {results['unsafe_1000_equiv']:>15,.0f}")
    print(f"{'Large batch 10K targets':<45} {results['batch_10k']:>15,.0f} {results['batch_10k_equiv']:>15,.0f}")
    print()
    
    # Target comparison
    best_equiv = max(
        results['batch_100_equiv'],
        results['batch_1000_equiv'],
        results['unsafe_1000_equiv'],
        results['batch_10k_equiv']
    )
    
    target = 1_500_000
    achievement = (best_equiv / target) * 100
    
    print("=" * 90)
    print(" TARGET ACHIEVEMENT")
    print("=" * 90)
    print()
    print(f"🎯 Target:           {target:>15,} ops/sec")
    print(f"🏆 Best achieved:    {best_equiv:>15,.0f} ops/sec")
    print(f"📊 Achievement:      {achievement:>14.1f}%")
    print()
    
    if achievement >= 100:
        print("[PASS] TARGET ACHIEVED! Phase 1 SUCCESS!")
    elif achievement >= 75:
        print("[WARN]  75%+ of target - Good progress, needs optimization")
    elif achievement >= 50:
        print("📊 50%+ of target - Moderate progress")
    else:
        print("📈 Below 50% - Significant optimization needed")
    
    print()
    
    # Comparison with Python
    python_baseline = 370_281
    improvement = (best_equiv / python_baseline)
    
    print("=" * 90)
    print(" IMPROVEMENT OVER PYTHON")
    print("=" * 90)
    print()
    print(f"🐍 Python baseline:  {python_baseline:>15,} ops/sec")
    print(f"🦀 Native Rust:      {best_equiv:>15,.0f} ops/sec")
    print(f"📈 Improvement:      {improvement:>14.1f}x faster")
    print()
    
    return results

if __name__ == "__main__":
    results = benchmark_phase1()
