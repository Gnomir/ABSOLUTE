"""
Benchmark Native Rust Extension vs WASM vs Python
"""
import time
import numpy as np

print("=" * 70)
print("NATIVE RUST EXTENSION BENCHMARK")
print("=" * 70)

# Test Native Extension
try:
    from omega_core_native import OmegaNativeEngine
    
    print("\n[PASS] Native Extension loaded successfully!")
    
    engine = OmegaNativeEngine(1000)
    targets = np.random.random(1000).astype(np.float64)
    
    # Warmup
    engine.run(targets)
    
    # Benchmark
    print("\nBenchmarking Native Extension...")
    iterations = 10000
    start = time.perf_counter()
    for _ in range(iterations):
        engine.run(targets)
    elapsed = time.perf_counter() - start
    
    throughput = iterations / elapsed
    print(f"  Iterations: {iterations:,}")
    print(f"  Time: {elapsed*1000:.2f} ms")
    print(f"  Throughput: {throughput:,.0f} ops/sec")
    print(f"  Per-op time: {elapsed/iterations*1000:.4f} ms")
    
    # Test different sizes
    print("\n" + "=" * 70)
    print("SCALING TEST:")
    print("=" * 70)
    
    for size in [100, 500, 1000, 5000, 10000]:
        targets = np.random.random(size).astype(np.float64)
        iterations = max(1000, 50000 // size)
        
        start = time.perf_counter()
        for _ in range(iterations):
            engine.run(targets)
        elapsed = time.perf_counter() - start
        
        throughput = iterations / elapsed
        print(f"  Size {size:,}: {throughput:,.0f} ops/sec")

except ImportError as e:
    print(f"\n[FAIL] Native Extension not available: {e}")
    print("   Run: maturin develop --release")

print("\n" + "=" * 70)
