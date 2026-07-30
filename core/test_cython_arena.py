"""Quick benchmark to test if arena reuse optimization works
Tests the existing compiled Cython module
"""
import time
import os
import numpy as np

print("=" * 70)
print("CYTHON BRIDGE ARENA REUSE TEST")
print("=" * 70)

try:
    from bridge_cython import OmegaBridgeCython
    
    print("\nInitializing Cython bridge...")
    wasm_path = os.path.join(os.path.dirname(__file__), 'omega_core.wasm')
    engine = OmegaBridgeCython(path=wasm_path, use_simd=True)
    
    print(f"SIMD initialized: {engine.simd_initialized}")
    print(f"Buffer capacity: {engine.buffer_capacity:,}")
    print(f"SIMD enabled: {engine.use_simd}")
    
    targets = np.random.random(1000).astype(np.float64)
    
    # Warmup
    print("\nWarmup...")
    engine.run(1000, targets)
    
    # Benchmark
    print("\nBenchmarking...")
    iterations = 1000
    start = time.perf_counter()
    for i in range(iterations):
        engine.run(1000, targets)
    elapsed = time.perf_counter() - start
    
    throughput = iterations / elapsed
    print(f"\nResults:")
    print(f"  Iterations: {iterations:,}")
    print(f"  Time: {elapsed*1000:.2f} ms")
    print(f"  Throughput: {throughput:,.0f} ops/sec")
    print(f"  Per-op time: {elapsed/iterations*1000:.4f} ms")
    
    print("\n" + "=" * 70)
    print("TEST COMPLETE")
    print("=" * 70)
    
except Exception as e:
    print(f"\n[FAIL] ERROR: {e}")
    import traceback
    traceback.print_exc()
