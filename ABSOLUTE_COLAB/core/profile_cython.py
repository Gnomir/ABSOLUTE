"""
Profile Cython bridge to identify true bottleneck
"""
import time
import numpy as np
from bridge_cython import OmegaBridgeCython

print("=" * 70)
print("CYTHON BRIDGE DETAILED PROFILING")
print("=" * 70)

engine = OmegaBridgeCython(path="omega_core.wasm", use_simd=True)
targets = np.random.random(1000).astype(np.float64)

# Warmup
engine.run(1000, targets)

# Profile individual operations
iterations = 100

print(f"\nProfiling {iterations} iterations...")
print(f"Arena ptr: {engine.arena_ptr}")
print(f"Arena size: {engine.arena_size}")

# Measure WASM function call overhead
start = time.perf_counter()
for _ in range(iterations):
    engine._exports["reset_arena"](engine.store)
reset_time = time.perf_counter() - start
print(f"\nreset_arena() calls: {iterations}")
print(f"  Total: {reset_time*1000:.2f} ms")
print(f"  Per call: {reset_time/iterations*1000:.4f} ms")

# Measure full run
start = time.perf_counter()
for _ in range(iterations):
    engine.run(1000, targets)
full_time = time.perf_counter() - start
print(f"\nFull run() calls: {iterations}")
print(f"  Total: {full_time*1000:.2f} ms")
print(f"  Per call: {full_time/iterations*1000:.4f} ms")
print(f"  Throughput: {iterations/full_time:,.0f} ops/sec")

# Memory operations profiling
start = time.perf_counter()
for _ in range(iterations):
    # Just memory copy operations
    import ctypes
    wasmmemory = engine.memory.data_ptr(engine.store)
    ctypes.memmove(wasmmemory + 1000, targets.ctypes.data, 8000)
memmove_time = time.perf_counter() - start
print(f"\nMemmove operations: {iterations}")
print(f"  Total: {memmove_time*1000:.2f} ms")
print(f"  Per call: {memmove_time/iterations*1000:.4f} ms")

# WASM function call
start = time.perf_counter()
for _ in range(iterations):
    engine._exports["verify_unitarity"](engine.store, 1000, 1.0, 0.0)
verify_time = time.perf_counter() - start
print(f"\nverify_unitarity() calls: {iterations}")
print(f"  Total: {verify_time*1000:.2f} ms")
print(f"  Per call: {verify_time/iterations*1000:.4f} ms")

print("\n" + "=" * 70)
print("BOTTLENECK ANALYSIS:")
print("=" * 70)
print(f"reset_arena: {reset_time/full_time*100:.1f}% of total")
print(f"memmove: {memmove_time/full_time*100:.1f}% of total")
print(f"verify_unitarity: {verify_time/full_time*100:.1f}% of total")
print(f"WASM overhead: {(full_time - reset_time - memmove_time - verify_time)/full_time*100:.1f}%")
