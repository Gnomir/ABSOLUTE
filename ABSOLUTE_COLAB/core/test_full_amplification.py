"""Test if new process_full_amplification works
"""
import time
import os
import numpy as np
from bridge_cython import OmegaBridgeCython

print("=" * 70)
print("TEST: Full Amplification (Single WASM Call)")
print("=" * 70)

wasm_path = os.path.join(os.path.dirname(__file__), 'omega_core.wasm')
engine = OmegaBridgeCython(path=wasm_path, use_simd=True)
targets = np.random.random(1000).astype(np.float64)

# Warmup
engine.run(1000, targets)

# Benchmark
print("\nBenchmarking 1000 iterations...")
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

# Test with different sizes
for size in [100, 500, 5000, 10000]:
    targets = np.random.random(size).astype(np.float64)
    iterations = max(100, 10000 // size)
    
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run(size, targets)
    elapsed = time.perf_counter() - start
    
    throughput = iterations / elapsed
    print(f"\nSize {size:,}: {throughput:,.0f} ops/sec ({iterations} iterations)")

print("\n" + "=" * 70)
