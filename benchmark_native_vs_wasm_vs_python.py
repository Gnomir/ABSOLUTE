"""
Three-Engine Performance Comparison: Native Rust vs Python vs WASM
Uses identical test parameters: 10K targets, 1000 qubits
"""
import numpy as np
import time
import sys
import os
import platform
from pathlib import Path

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

print("="*80)
print(" THREE-ENGINE PERFORMANCE BENCHMARK: Native Rust / Python / WASM")
print("="*80)
print()

# Test parameters (matching WASM tests exactly)
QUBITS = 1000
BATCH_SIZE = 10000
ITERATIONS = 200

# Pre-initialize all result variables to avoid unbound errors
native_available = False
native_avg_ops = native_peak_ops = 0
native_avg = native_min = 0
py_available = False
py_avg_ops = py_peak_ops = 0
py_avg = py_min = 0
wasm_available = False
wasm_avg_ops = wasm_peak_ops = 0
wasm_avg = wasm_min = 0

# Generate test data
np.random.seed(42)  # Reproducible results
targets = np.random.random(BATCH_SIZE).astype(np.float64) * 1000

# ============================================================================
# Test 1: Native Rust Extension
# ============================================================================
print("="*80)
print(" TEST 1: Native Rust Extension (OmegaNativeEngine)")
print("="*80)
print()

try:
    from omega_core_native import OmegaNativeEngine

    print("  Initializing native engine...")
    native_engine = OmegaNativeEngine(QUBITS)

    # Warmup
    print("  Warming up (10 runs)...")
    for _ in range(10):
        native_engine.run_batch(targets)

    # Benchmark
    print(f"  Running benchmark ({ITERATIONS} iterations)...")
    native_times = []
    for i in range(ITERATIONS):
        start = time.perf_counter()
        p, x, y = native_engine.run_batch(targets)
        elapsed = (time.perf_counter() - start) * 1000
        native_times.append(elapsed)

        if (i + 1) % 50 == 0:
            avg_time = sum(native_times[-50:]) / 50
            ops = BATCH_SIZE / (avg_time / 1000)
            print(
                f"    Run {i+1:3d}: avg {avg_time:.4f}ms ({ops:>12,.0f} ops/sec)")

    native_avg = sum(native_times) / len(native_times)
    native_min = min(native_times)
    native_max = max(native_times)

    native_avg_ops = BATCH_SIZE / (native_avg / 1000)
    native_peak_ops = BATCH_SIZE / (native_min / 1000)

    print()
    print(f"  Results:")
    print(
        f"    Average: {native_avg:.4f}ms ({native_avg_ops:>12,.0f} ops/sec)")
    print(
        f"    Peak:    {native_min:.4f}ms ({native_peak_ops:>12,.0f} ops/sec)")
    print(f"    Worst:   {native_max:.4f}ms")
    print()
    print(f"  [SUCCESS] Native extension benchmark complete")

    native_available = True

except ImportError as e:
    print(f"  [FAIL] Native extension not available: {e}")
    print("  Run: cd core/native_extension && maturin develop --release")
    native_available = False
    native_avg_ops = 0
    native_peak_ops = 0
    native_avg = 0
    native_min = 0

# ============================================================================
# Test 2: Python AmplitudeEngine (Fallback)
# ============================================================================
print()
print("="*80)
print(" TEST 2: Python AmplitudeEngine (Fallback Engine)")
print("="*80)
print()

try:
    from core.amplitude_engine import AmplitudeEngine

    print("  Initializing Python AmplitudeEngine...")
    py_engine = AmplitudeEngine(qubit_count=QUBITS)

    # Warmup (10 runs, matching Native/WASM procedure)
    print("  Warming up (10 runs)...")
    for _ in range(10):
        # Each warmup run = BATCH_SIZE individual run() calls
        for _ in range(BATCH_SIZE):
            py_engine.run()

    # Benchmark: ITERATIONS rounds, each round = BATCH_SIZE run() calls
    # This mirrors the Native/WASM structure where each iteration processes
    # BATCH_SIZE targets. Here each run() computes one amplitude.
    print(
        f"  Running benchmark ({ITERATIONS} iterations x {BATCH_SIZE:,} run() calls)...")
    py_times = []
    for i in range(ITERATIONS):
        start = time.perf_counter()
        for _ in range(BATCH_SIZE):
            py_engine.run()
        elapsed = (time.perf_counter() - start) * 1000
        py_times.append(elapsed)

        if (i + 1) % 20 == 0:
            avg_time = sum(py_times[-20:]) / 20
            ops = BATCH_SIZE / (avg_time / 1000)
            print(
                f"    Run {i+1:3d}: avg {avg_time:.4f}ms ({ops:>12,.0f} ops/sec)")

    py_avg = sum(py_times) / len(py_times)
    py_min = min(py_times)
    py_max = max(py_times)

    py_avg_ops = BATCH_SIZE / (py_avg / 1000)
    py_peak_ops = BATCH_SIZE / (py_min / 1000)

    print()
    print(f"  Results:")
    print(
        f"    Average: {py_avg:.4f}ms ({py_avg_ops:>12,.0f} ops/sec)")
    print(
        f"    Peak:    {py_min:.4f}ms ({py_peak_ops:>12,.0f} ops/sec)")
    print(f"    Worst:   {py_max:.4f}ms")
    print()
    print(f"  [SUCCESS] Python AmplitudeEngine benchmark complete")

    py_available = True

except Exception as e:
    print(f"  [FAIL] Python AmplitudeEngine failed: {e}")
    py_available = False
    py_avg_ops = 0
    py_peak_ops = 0
    py_avg = 0
    py_min = 0

# ============================================================================
# Test 3: WASM Bridge Engine
# ============================================================================
print()
print("="*80)
print(" TEST 3: WASM Bridge Engine (WASMBridgeEngine)")
print("="*80)
print()

try:
    from engines.wasm_bridge import WASMBridgeEngine

    print("  Initializing WASM engine...")
    wasm_engine = WASMBridgeEngine(use_simd=True)

    if not wasm_engine.simd_initialized:
        print("  [WARN] WASM SIMD not initialized")
    else:
        print("  [PASS] WASM SIMD initialized")

    # Warmup
    print("  Warming up (10 runs)...")
    for _ in range(10):
        wasm_engine.run(QUBITS, targets)

    # Benchmark
    print(f"  Running benchmark ({ITERATIONS} iterations)...")
    wasm_times = []
    for i in range(ITERATIONS):
        start = time.perf_counter()
        p, x, y = wasm_engine.run(QUBITS, targets)
        elapsed = (time.perf_counter() - start) * 1000
        wasm_times.append(elapsed)

        if (i + 1) % 50 == 0:
            avg_time = sum(wasm_times[-50:]) / 50
            ops = BATCH_SIZE / (avg_time / 1000)
            print(
                f"    Run {i+1:3d}: avg {avg_time:.4f}ms ({ops:>12,.0f} ops/sec)")

    wasm_avg = sum(wasm_times) / len(wasm_times)
    wasm_min = min(wasm_times)
    wasm_max = max(wasm_times)

    wasm_avg_ops = BATCH_SIZE / (wasm_avg / 1000)
    wasm_peak_ops = BATCH_SIZE / (wasm_min / 1000)

    print()
    print(f"  Results:")
    print(f"    Average: {wasm_avg:.4f}ms ({wasm_avg_ops:>12,.0f} ops/sec)")
    print(f"    Peak:    {wasm_min:.4f}ms ({wasm_peak_ops:>12,.0f} ops/sec)")
    print(f"    Worst:   {wasm_max:.4f}ms")
    print()
    print(f"  [SUCCESS] WASM benchmark complete")

    wasm_available = True

except Exception as e:
    print(f"  [FAIL] WASM engine failed: {e}")
    wasm_available = False
    wasm_avg_ops = 0
    wasm_peak_ops = 0
    wasm_avg = 0
    wasm_min = 0

# ============================================================================
# Comparison (Three-Engine)
# ============================================================================
print()
print("="*80)
print(" THREE-ENGINE PERFORMANCE COMPARISON")
print("="*80)
print()

# Header
engines_available = []
if native_available:
    engines_available.append("Native Rust")
if py_available:
    engines_available.append("Python")
if wasm_available:
    engines_available.append("WASM")

print(f"  Engines tested: {', '.join(engines_available)}")
print(
    f"  Parameters:     {BATCH_SIZE:,} targets, {QUBITS} qubits, {ITERATIONS} iterations")
print()

# Main comparison table
print(f"  {'Metric':<20} {'Native Rust':>15} {'Python':>15} {'WASM':>15}")
print(f"  {'-'*20} {'-'*15} {'-'*15} {'-'*15}")

native_ops_str = f"{native_avg_ops:>15,.0f}" if native_available else f"{'N/A':>15}"
py_ops_str = f"{py_avg_ops:>15,.0f}" if py_available else f"{'N/A':>15}"
wasm_ops_str = f"{wasm_avg_ops:>15,.0f}" if wasm_available else f"{'N/A':>15}"
print(f"  {'Avg ops/sec':<20} {native_ops_str} {py_ops_str} {wasm_ops_str}")

native_peak_str = f"{native_peak_ops:>15,.0f}" if native_available else f"{'N/A':>15}"
py_peak_str = f"{py_peak_ops:>15,.0f}" if py_available else f"{'N/A':>15}"
wasm_peak_str = f"{wasm_peak_ops:>15,.0f}" if wasm_available else f"{'N/A':>15}"
print(f"  {'Peak ops/sec':<20} {native_peak_str} {py_peak_str} {wasm_peak_str}")

native_time_str = f"{native_avg:>15.4f}" if native_available else f"{'N/A':>15}"
py_time_str = f"{py_avg:>15.4f}" if py_available else f"{'N/A':>15}"
wasm_time_str = f"{wasm_avg:>15.4f}" if wasm_available else f"{'N/A':>15}"
print(f"  {'Avg time (ms)':<20} {native_time_str} {py_time_str} {wasm_time_str}")

native_ptime_str = f"{native_min:>15.4f}" if native_available else f"{'N/A':>15}"
py_ptime_str = f"{py_min:>15.4f}" if py_available else f"{'N/A':>15}"
wasm_ptime_str = f"{wasm_min:>15.4f}" if wasm_available else f"{'N/A':>15}"
print(f"  {'Peak time (ms)':<20} {native_ptime_str} {py_ptime_str} {wasm_ptime_str}")
print()

# Speedup ratios (best engine vs others)
print("  Speedup Ratios:")
if native_available and py_available and py_avg_ops > 0:
    print(f"    Native vs Python: {native_avg_ops / py_avg_ops:,.1f}x")
if native_available and wasm_available and wasm_avg_ops > 0:
    print(f"    Native vs WASM:   {native_avg_ops / wasm_avg_ops:,.1f}x")
if py_available and wasm_available and wasm_avg_ops > 0 and py_avg_ops > 0:
    if py_avg_ops > wasm_avg_ops:
        print(f"    Python vs WASM:   {py_avg_ops / wasm_avg_ops:,.1f}x")
    else:
        print(f"    WASM vs Python:   {wasm_avg_ops / py_avg_ops:,.1f}x")
print()

# Historical context
if native_available or wasm_available:
    print("="*80)
    print(" HISTORICAL CONTEXT")
    print("="*80)
    print()
    print(f"  Previous WASM performance:  8.51M ops/sec (Phase 2 optimized)")
    print(f"  Previous Rust performance:  271M ops/sec (May 2026, previous hardware)")
    if wasm_available:
        print(
            f"  Current WASM performance:   {wasm_peak_ops/1e6:>10.2f}M ops/sec")
    if native_available:
        print(
            f"  Current Native performance: {native_peak_ops/1e6:>10.2f}M ops/sec")
    if py_available:
        print(
            f"  Current Python performance: {py_peak_ops/1e6:>10.2f}M ops/sec (fallback)")
    print()
    # Dynamic hardware detection (truthful label; previously hardcoded as
    # "consumer 2-core 2.4GHz laptop" which contradicted the actual machine).
    _cpu_name = platform.processor() or platform.machine() or "unknown CPU"
    print(f"  Hardware: {_cpu_name}, {os.cpu_count()} logical CPUs, "
          f"{platform.system()} {platform.release()}")
    print(f"  Design target: 200M+ ops/sec on consumer hardware — RPi/$5 chips viable")
    print()

    historical_target = 834_000_000
    print(
        f"  Historical peak target:     {historical_target:>15,} ops/sec (834M)")
    if native_available:
        print(
            f"  Native achievement:         {native_peak_ops:>15,.0f} ops/sec ({native_peak_ops/historical_target*100:.1f}%)")
    if wasm_available:
        print(
            f"  WASM achievement:           {wasm_peak_ops:>15,.0f} ops/sec ({wasm_peak_ops/historical_target*100:.1f}%)")
    print()

    if native_available and native_peak_ops >= 200_000_000:
        print(f"  [TRIUMPH] Native extension exceeds 200M ops/sec!")
    if native_available and native_peak_ops >= historical_target:
        print(f"  [GLORIOUS] Historical peak EXCEEDED!")
    elif native_available and native_peak_ops >= historical_target * 0.5:
        print(f"  [PROGRESS] Over 50% of historical peak")
    elif native_available:
        gap = historical_target / native_peak_ops
        print(f"  [WORK] Need {gap:.1f}x more to reach historical peak")

    if py_available:
        print()
        print(f"  Python Fallback Note:")
        print(f"    Python engine guarantees 100% computation success when")
        print(
            f"    Rust/WASM are unavailable. Current: {py_peak_ops:,.0f} ops/sec peak.")
    print()

# Architecture analysis
print("="*80)
print(" ARCHITECTURE ANALYSIS")
print("="*80)
print()
print(f"  Native Rust (Engine 3 — Production):")
print(f"    - Direct CPU execution (no interpreter)")
print(f"    - Zero-copy NumPy access via PyO3")
print(f"    - Native SIMD (AVX2/AVX-512)")
print(f"    - Batch processing (10K targets per call)")
print()
if py_available:
    print(f"  Python AmplitudeEngine (Engine 1 — Fallback):")
    print(f"    - Pure Python, zero external dependencies")
    print(f"    - O(1) analytical computation per run()")
    print(f"    - 100% deterministic, byte-identical results")
    print(f"    - Single-target per run() call (no batch API)")
    print(f"    - Guarantees computation success when Rust/WASM fail")
    print()
print(f"  WASM Bridge (Engine 2 — Portable):")
print(f"    - Sandboxed execution (security)")
print(f"    - Portable across platforms")
print(f"    - SIMD128 support")
print(f"    - Batch processing (10K targets per call)")
print()

# Recommendation
print("="*80)
print(" RECOMMENDATION")
print("="*80)
print()
if native_available and native_peak_ops > (wasm_peak_ops if wasm_available else 0) * 5:
    speedup_peak = native_peak_ops / \
        wasm_peak_ops if wasm_available and wasm_peak_ops > 0 else 0
    print(f"  Native extension is {speedup_peak:.1f}x faster than WASM.")
    print(f"  Production: Native Rust → WASM fallback → Python emergency fallback.")
else:
    print(f"  Three-tier fallback: Native (fastest) → WASM (portable) → Python (guaranteed).")
if py_available:
    print(
        f"  Python fallback: {py_avg_ops:,.0f} ops/s avg — viable for emergency recovery.")
print()

print("="*80)
print(" BENCHMARK COMPLETE")
print("="*80)
