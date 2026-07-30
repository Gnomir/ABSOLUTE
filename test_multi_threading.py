"""
Verify Multi-Threading Implementation
Tests correctness and performance before/after compilation
"""
import numpy as np
import time
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

print("="*80)
print(" MULTI-THREADING VERIFICATION TEST")
print("="*80)
print()

# Test parameters
QUBITS = 1000
BATCH_SIZE = 10000
TEST_ITERATIONS = 50

# Generate test data
np.random.seed(42)
targets = np.random.random(BATCH_SIZE).astype(np.float64) * 1000

# ============================================================================
# Test 1: Module Loading
# ============================================================================
print("TEST 1: Module Loading")
print("-" * 80)

try:
    from omega_core_native import OmegaNativeEngine
    print("  ✅ Native extension loaded successfully")
    module_loaded = True
except ImportError as e:
    print(f"  ❌ Failed to load: {e}")
    print("  → Multi-threading code is implemented but not compiled")
    print("  → Install Visual Studio Build Tools and run: maturin develop --release")
    sys.exit(1)

# ============================================================================
# Test 2: Correctness Validation
# ============================================================================
print()
print("TEST 2: Computational Correctness")
print("-" * 80)

engine = OmegaNativeEngine(QUBITS)

# Run computation
p, x, y = engine.run_batch(targets)

# Test 1: Unitarity (x² + y² = 1)
unitarity = x**2 + y**2
unitarity_error = np.max(np.abs(unitarity - 1.0))
print(f"  Unitarity check (x² + y² = 1):")
print(f"    Max error: {unitarity_error:.2e}")
if unitarity_error < 1e-10:
    print(f"    ✅ PASS (< 10⁻¹⁰)")
else:
    print(f"    ❌ FAIL (expected < 10⁻¹⁰)")

# Test 2: Probability consistency (p = y²)
prob_error = np.max(np.abs(p - y**2))
print(f"  Probability check (p = y²):")
print(f"    Max error: {prob_error:.2e}")
if prob_error < 1e-10:
    print(f"    ✅ PASS (< 10⁻¹⁰)")
else:
    print(f"    ❌ FAIL (expected < 10⁻¹⁰)")

# Test 3: Array shapes
print(f"  Array shapes:")
print(f"    p: {p.shape} (expected: ({BATCH_SIZE},))")
print(f"    x: {x.shape} (expected: ({BATCH_SIZE},))")
print(f"    y: {y.shape} (expected: ({BATCH_SIZE},))")
if p.shape == x.shape == y.shape == (BATCH_SIZE,):
    print(f"    ✅ PASS")
else:
    print(f"    ❌ FAIL")

# Test 4: Value ranges
print(f"  Value ranges:")
print(f"    p: [{p.min():.4f}, {p.max():.4f}] (expected: [0, 1])")
print(f"    x: [{x.min():.4f}, {x.max():.4f}] (expected: [-1, 1])")
print(f"    y: [{y.min():.4f}, {y.max():.4f}] (expected: [-1, 1])")
if (0 <= p.min() and p.max() <= 1 and
    -1 <= x.min() and x.max() <= 1 and
        -1 <= y.min() and y.max() <= 1):
    print(f"    ✅ PASS")
else:
    print(f"    ❌ FAIL")

# ============================================================================
# Test 3: Performance Benchmark
# ============================================================================
print()
print("TEST 3: Performance Benchmark")
print("-" * 80)

# Warmup
for _ in range(10):
    engine.run_batch(targets)

# Benchmark
print(f"  Running {TEST_ITERATIONS} iterations...")
times = []
for i in range(TEST_ITERATIONS):
    start = time.perf_counter()
    p, x, y = engine.run_batch(targets)
    elapsed = (time.perf_counter() - start) * 1000
    times.append(elapsed)

    if (i + 1) % 10 == 0:
        avg_time = sum(times[-10:]) / 10
        ops = BATCH_SIZE / (avg_time / 1000)
        print(
            f"    Iteration {i+1:3d}: avg {avg_time:.4f}ms ({ops:>12,.0f} ops/sec)")

avg_time = sum(times) / len(times)
min_time = min(times)
max_time = max(times)

avg_ops = BATCH_SIZE / (avg_time / 1000)
peak_ops = BATCH_SIZE / (min_time / 1000)

print()
print(f"  Results:")
print(f"    Average: {avg_time:.4f}ms ({avg_ops:>12,.0f} ops/sec)")
print(f"    Peak:    {min_time:.4f}ms ({peak_ops:>12,.0f} ops/sec)")
print(f"    Worst:   {max_time:.4f}ms")
print()

# Performance target
target_ops = 834_000_000
target_pct = (peak_ops / target_ops) * 100

print(f"  Performance Target: {target_ops:,} ops/sec (834M)")
print(f"  Current Achievement: {peak_ops:,.0f} ops/sec ({target_pct:.1f}%)")
print()

if peak_ops >= target_ops:
    print(f"  🎉 TARGET EXCEEDED! Multi-threading is working!")
elif peak_ops >= 500_000_000:
    print(f"  ✅ Excellent performance! Multi-threading likely active.")
elif peak_ops >= 150_000_000:
    print(f"  ⚠️  Good performance, but may be single-threaded.")
    print(f"  → Check if compiled with Rayon support")
else:
    print(f"  ❌ Performance below expected. Check compilation.")

# ============================================================================
# Test 4: Stability Test
# ============================================================================
print()
print("TEST 4: Stability Test (100 iterations)")
print("-" * 80)

errors = 0
for i in range(100):
    p, x, y = engine.run_batch(targets)

    # Quick correctness check
    if not np.allclose(x**2 + y**2, 1.0, atol=1e-10):
        errors += 1
        print(f"  ❌ Error at iteration {i+1}")

if errors == 0:
    print(f"  ✅ PASS (0 errors in 100 iterations)")
else:
    print(f"  ❌ FAIL ({errors} errors in 100 iterations)")

# ============================================================================
# Test 5: Multi-Threading Detection
# ============================================================================
print()
print("TEST 5: Multi-Threading Detection")
print("-" * 80)

# Heuristic: Multi-threaded version should be > 3x faster than single-threaded
single_thread_baseline = 189_000_000  # ops/sec (from previous benchmark)

if peak_ops > single_thread_baseline * 3:
    speedup = peak_ops / single_thread_baseline
    print(f"  ✅ Multi-threading DETECTED!")
    print(f"  Speedup: {speedup:.1f}x over single-threaded baseline")
    print(f"  Estimated active threads: {int(speedup * 1.1)}")
elif peak_ops > single_thread_baseline * 1.5:
    print(f"  ⚠️  Possible partial multi-threading")
    print(f"  Performance: {peak_ops/single_thread_baseline:.1f}x baseline")
else:
    print(f"  ❌ Multi-threading NOT detected")
    print(f"  Performance: {peak_ops/single_thread_baseline:.1f}x baseline")
    print(f"  → May need to recompile with Rayon support")

# ============================================================================
# Final Summary
# ============================================================================
print()
print("="*80)
print(" VERIFICATION SUMMARY")
print("="*80)
print()

tests_passed = 0
tests_total = 5

# Test 1: Module loaded
if module_loaded:
    tests_passed += 1
    print(f"  ✅ Test 1: Module Loading")
else:
    print(f"  ❌ Test 1: Module Loading")

# Test 2: Correctness
if unitarity_error < 1e-10 and prob_error < 1e-10:
    tests_passed += 1
    print(f"  ✅ Test 2: Computational Correctness")
else:
    print(f"  ❌ Test 2: Computational Correctness")

# Test 3: Performance
if peak_ops >= 150_000_000:
    tests_passed += 1
    print(f"  ✅ Test 3: Performance ({peak_ops/1e6:.0f}M ops/sec)")
else:
    print(f"  ❌ Test 3: Performance ({peak_ops/1e6:.0f}M ops/sec)")

# Test 4: Stability
if errors == 0:
    tests_passed += 1
    print(f"  ✅ Test 4: Stability (0 errors)")
else:
    print(f"  ❌ Test 4: Stability ({errors} errors)")

# Test 5: Multi-threading
if peak_ops > single_thread_baseline * 3:
    tests_passed += 1
    print(
        f"  ✅ Test 5: Multi-Threading Active ({peak_ops/single_thread_baseline:.1f}x speedup)")
else:
    print(f"  ⚠️  Test 5: Multi-Threading (may need recompilation)")

print()
print(f"  Tests Passed: {tests_passed}/{tests_total}")
print()

if tests_passed == tests_total:
    print("  🎉 ALL TESTS PASSED - Multi-threading implementation verified!")
elif tests_passed >= 4:
    print("  ✅ MOST TESTS PASSED - Implementation correct, may need optimization")
else:
    print("  ⚠️  SOME TESTS FAILED - Review issues above")

print()
print("="*80)
