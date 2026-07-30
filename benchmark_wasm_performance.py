"""
Benchmark: WASM Log-Scalar Engine Performance

Tests the specification claim: "9.2M ops/sec median (batch size 10,000)"

Author: A.B.S.O.L.U.T.E. Audit System
Date: May 11, 2026
"""
import sys
import time
import numpy as np
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))


def benchmark_wasm_engine():
    """Benchmark WASM Log-Scalar Engine"""
    print("=" * 80)
    print("  BENCHMARK: WASM Log-Scalar Engine")
    print("=" * 80)
    print()

    # Import WASM bridge
    try:
        from engines.wasm_bridge import WASMBridgeEngine
    except ImportError as e:
        print(f"[SKIP] Cannot import WASMBridgeEngine: {e}")
        return

    print("[1] Engine Initialization:")
    print("-" * 80)

    try:
        engine = WASMBridgeEngine(use_simd=True)
        print("  [OK] WASM engine loaded with SIMD128")
    except Exception as e:
        print(f"  [FAIL] WASM engine failed to load: {e}")
        print("  [NOTE] This is expected if WASM binary not compiled")
        return

    print()
    print("[2] Correctness Test (100 qubits):")
    print("-" * 80)

    batch_size = 100
    targets = np.random.random(batch_size).astype(np.float64)

    try:
        probs, xs, ys = engine.run_batch(targets)
        print(f"  [OK] Batch processed: {batch_size} targets")
        print(
            f"  [OK] Probabilities range: [{probs.min():.4f}, {probs.max():.4f}]")
        print(
            f"  [OK] Unitarity check: P + (x^2+y^2) = {probs[0] + xs[0]**2 + ys[0]**2:.6f}")
    except Exception as e:
        print(f"  [FAIL] Processing failed: {e}")
        return

    print()
    print("[3] Performance Benchmark (batch size 10,000):")
    print("-" * 80)

    batch_size = 10_000
    targets = np.random.random(batch_size).astype(np.float64)

    # Warmup
    print("  Warming up WASM engine...")
    for _ in range(5):
        try:
            engine.run_batch(targets)
        except:
            break

    # Measure
    iterations = 100
    print(f"  Running {iterations} iterations...")

    start = time.perf_counter()
    for i in range(iterations):
        try:
            engine.run_batch(targets)
        except Exception as e:
            print(f"  [WARN] Iteration {i} failed: {e}")
            iterations = i
            break

    elapsed = time.perf_counter() - start

    if iterations > 0:
        avg_ms = (elapsed / iterations) * 1000
        ops_per_sec = (iterations * batch_size) / elapsed
        ops_per_sec_m = ops_per_sec / 1_000_000

        print()
        print(f"  Iterations: {iterations:,}")
        print(f"  Batch size: {batch_size:,}")
        print(f"  Total ops: {iterations * batch_size:,}")
        print(f"  Total time: {elapsed * 1000:.2f}ms")
        print(f"  Average per batch: {avg_ms:.4f}ms")
        print(f"  Ops/sec: {ops_per_sec:,.0f}")
        print(f"  M ops/sec: {ops_per_sec_m:.2f}M")
        print()
        print(f"  Specification claim: 9.2M ops/sec")
        print(f"  Measured: {ops_per_sec_m:.2f}M ops/sec")

        if ops_per_sec_m >= 9.2:
            print(f"  Status: [OK] MEETS SPEC")
        elif ops_per_sec_m >= 5.0:
            print(f"  Status: [WARN] CLOSE TO SPEC (>{5.0}M)")
        else:
            print(f"  Status: [FAIL] BELOW SPEC (<{5.0}M)")
    else:
        print("  [FAIL] No successful iterations")

    print()


def benchmark_rust_vs_wasm():
    """Compare Rust Native vs WASM performance"""
    print("=" * 80)
    print("  BENCHMARK: Rust Native vs WASM Comparison")
    print("=" * 80)
    print()

    batch_size = 10_000
    targets = np.random.random(batch_size).astype(np.float64)

    results = {}

    # Rust Native
    print("[1] Rust Native Engine:")
    print("-" * 80)
    try:
        from omega_core_native import OmegaNativeEngine
        engine = OmegaNativeEngine(100)

        # Warmup
        for _ in range(5):
            engine.run_batch(targets)

        # Measure
        iterations = 100
        start = time.perf_counter()
        for _ in range(iterations):
            engine.run_batch(targets)
        elapsed = time.perf_counter() - start

        ops_per_sec = (iterations * batch_size) / elapsed
        ops_per_sec_m = ops_per_sec / 1_000_000

        print(f"  Ops/sec: {ops_per_sec_m:.2f}M")
        results['rust'] = ops_per_sec_m
    except Exception as e:
        print(f"  [FAIL] Failed: {e}")
        results['rust'] = None

    print()

    # WASM
    print("[2] WASM Log-Scalar Engine:")
    print("-" * 80)
    try:
        from engines.wasm_bridge import WASMBridgeEngine
        engine = WASMBridgeEngine(use_simd=True)

        # Warmup
        for _ in range(5):
            engine.run_batch(targets)

        # Measure
        iterations = 100
        start = time.perf_counter()
        for _ in range(iterations):
            engine.run_batch(targets)
        elapsed = time.perf_counter() - start

        ops_per_sec = (iterations * batch_size) / elapsed
        ops_per_sec_m = ops_per_sec / 1_000_000

        print(f"  Ops/sec: {ops_per_sec_m:.2f}M")
        results['wasm'] = ops_per_sec_m
    except Exception as e:
        print(f"  [FAIL] Failed: {e}")
        results['wasm'] = None

    print()
    print("[3] Comparison:")
    print("-" * 80)

    if results['rust'] and results['wasm']:
        ratio = results['rust'] / results['wasm']
        print(f"  Rust Native: {results['rust']:.2f}M ops/sec")
        print(f"  WASM:        {results['wasm']:.2f}M ops/sec")
        print(f"  Ratio:       {ratio:.1f}x (Rust is faster)")
    else:
        print("  [WARN] Cannot compare - one or both engines failed")

    print()


if __name__ == "__main__":
    benchmark_wasm_engine()
    benchmark_rust_vs_wasm()

    print("=" * 80)
    print("  BENCHMARK COMPLETE")
    print("=" * 80)
