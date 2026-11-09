"""
Three-Engine Performance Comparison: Native Rust / WASM (primary) + Python (fallback)

Rust Native and WASM are the production engines; Python AmplitudeEngine is the
emergency fallback and is reported separately.

Each primary engine is measured in BOTH numerical regimes (docs/ARCHITECTURE.md
forbids blending them into one number):
  - qubits <= 53: real per-element computation (asin / cos²(2εθ) / Horner)
  - qubits  > 53: θ underflows, output is a constant fill (memory-bandwidth bound)
Rust and WASM outputs are cross-checked on the same targets in every regime.

Laptop hybrid CPUs (P-cores + E-cores) and battery power change results by ~2x,
so the process is pinned to the fastest logical CPU (calibrated at start) and
the power state is printed. Override with --pin N, disable with --no-pin.
"""
import argparse
import os
import platform
import sys
import time
import timeit
from pathlib import Path

import numpy as np

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

REGIMES = [(20, "compute"), (53, "compute"), (1000, "constant fill")]
BATCH_SIZE = 10_000
ITERATIONS = 200
WARMUP = 10
PY_ITERATIONS = 50
# Rust vs WASM may differ in the last bits at small N (different libm/SIMD paths)
CROSSCHECK_TOL = 1e-6

parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
parser.add_argument("--pin", type=int, default=None, help="pin to this logical CPU")
parser.add_argument("--no-pin", action="store_true", help="do not pin the process")
args = parser.parse_args()


def _trivial():
    return 1.0


def setup_cpu():
    """Pin to the fastest logical CPU; return a description string."""
    try:
        import psutil
    except ImportError:
        return "not pinned (psutil missing)"
    if args.no_pin:
        return "not pinned (--no-pin)"
    proc = psutil.Process()
    if args.pin is not None:
        proc.cpu_affinity([args.pin])
        return f"pinned to CPU {args.pin} (--pin)"
    cpus = proc.cpu_affinity()
    best_cpu, best_ns = cpus[0], float("inf")
    for cpu in cpus:
        proc.cpu_affinity([cpu])
        ns = min(timeit.repeat(_trivial, number=50_000, repeat=3)) / 50_000 * 1e9
        if ns < best_ns:
            best_cpu, best_ns = cpu, ns
    proc.cpu_affinity([best_cpu])
    return f"pinned to CPU {best_cpu} (fastest of {len(cpus)}, {best_ns:.0f} ns/call calibration)"


def power_state():
    try:
        import psutil
        b = psutil.sensors_battery()
    except Exception:
        b = None
    if b is None:
        return "AC / no battery info"
    src = "AC" if b.power_plugged else "BATTERY"
    return f"{src}, {b.percent:.0f}%" + ("  (battery: clocks reduced, results lower)" if not b.power_plugged else "")


def bench(fn):
    """Return (avg_ms, min_ms, max_ms) for ITERATIONS calls of fn after WARMUP."""
    for _ in range(WARMUP):
        fn()
    times = []
    for _ in range(ITERATIONS):
        start = time.perf_counter()
        fn()
        times.append((time.perf_counter() - start) * 1000)
    return sum(times) / len(times), min(times), max(times)


def ops(ms):
    return BATCH_SIZE / (ms / 1000) if ms > 0 else 0.0


print("=" * 80)
print(" THREE-ENGINE PERFORMANCE BENCHMARK: Native Rust / WASM / Python fallback")
print("=" * 80)
cpu_desc = setup_cpu()
print(f"  Hardware: {platform.processor() or platform.machine()}, {os.cpu_count()} logical CPUs, "
      f"{platform.system()} {platform.release()}")
print(f"  CPU:      {cpu_desc}")
print(f"  Power:    {power_state()}")
print(f"  Batch:    {BATCH_SIZE:,} targets, {ITERATIONS} iterations, {WARMUP} warmup")
print()

np.random.seed(42)  # Reproducible results
targets = np.random.random(BATCH_SIZE).astype(np.float64) * 1000

# ============================================================================
# Engines
# ============================================================================
try:
    from omega_core_native import OmegaNativeEngine
    native_ok = True
except ImportError as e:
    print(f"  [FAIL] Native extension not available: {e}")
    print("  Run: cd core/native_extension && maturin develop --release")
    native_ok = False

try:
    from engines.wasm_bridge import WASMBridgeEngine
    wasm_engine = WASMBridgeEngine(use_simd=True)
    wasm_ok = True
    if not wasm_engine.simd_initialized:
        print("  [WARN] WASM SIMD not initialized")
except Exception as e:
    print(f"  [FAIL] WASM engine failed: {e}")
    wasm_ok = False

# ============================================================================
# Primary engines: both regimes + cross-check
# ============================================================================
rows = []
mismatch = False
for qubits, regime in REGIMES:
    row = {"qubits": qubits, "regime": regime, "native": None, "wasm": None, "diff": None}
    out_n = out_w = None
    if native_ok:
        eng = OmegaNativeEngine(qubits)
        row["native"] = bench(lambda: eng.run_batch(targets))
        out_n = np.asarray(eng.run_batch(targets)[0])
    if wasm_ok:
        row["wasm"] = bench(lambda: wasm_engine.run(qubits, targets))
        out_w = np.asarray(wasm_engine.run(qubits, targets)[0])
    if out_n is not None and out_w is not None:
        row["diff"] = float(np.max(np.abs(out_n - out_w)))
        mismatch |= row["diff"] > CROSSCHECK_TOL
    rows.append(row)

print("=" * 80)
print(" PRIMARY ENGINES (ops/sec, avg / peak)")
print("=" * 80)
print(f"  {'qubits':>6} {'regime':<14} {'Native avg':>13} {'Native peak':>13} "
      f"{'WASM avg':>12} {'WASM peak':>12} {'N/W':>6} {'max|dP|':>9}")
print(f"  {'-'*6} {'-'*14} {'-'*13} {'-'*13} {'-'*12} {'-'*12} {'-'*6} {'-'*9}")
for r in rows:
    n, w = r["native"], r["wasm"]
    na = f"{ops(n[0])/1e6:11.1f}M" if n else f"{'N/A':>12}"
    npk = f"{ops(n[1])/1e6:11.1f}M" if n else f"{'N/A':>12}"
    wa = f"{ops(w[0])/1e6:10.1f}M" if w else f"{'N/A':>11}"
    wpk = f"{ops(w[1])/1e6:10.1f}M" if w else f"{'N/A':>11}"
    ratio = f"{ops(n[0])/ops(w[0]):5.1f}x" if n and w else f"{'-':>6}"
    diff = f"{r['diff']:9.1e}" if r["diff"] is not None else f"{'-':>9}"
    print(f"  {r['qubits']:>6} {r['regime']:<14} {na:>13} {npk:>13} {wa:>12} {wpk:>12} {ratio:>6} {diff}")
print()
print("  compute       = per-element computation (real engine speed)")
print("  constant fill = theta underflowed, P == 1.0 for every target (memory-bound)")
if native_ok and wasm_ok:
    status = "MISMATCH" if mismatch else "OK"
    print(f"  Rust vs WASM cross-check: {status} (tolerance {CROSSCHECK_TOL:g})")
print()

# ============================================================================
# Python fallback (reported separately)
# ============================================================================
print("=" * 80)
print(" PYTHON FALLBACK (AmplitudeEngine, emergency only)")
print("=" * 80)
try:
    from core.amplitude_engine import AmplitudeEngine

    for qubits, _ in REGIMES[:1] + REGIMES[-1:]:
        py_engine = AmplitudeEngine(qubit_count=qubits)
        run = py_engine.run
        for _ in range(WARMUP):
            for _ in range(BATCH_SIZE):
                run()
        py_times = []
        for _ in range(PY_ITERATIONS):
            start = time.perf_counter()
            for _ in range(BATCH_SIZE):
                run()
            py_times.append((time.perf_counter() - start) * 1000)
        avg, best = sum(py_times) / len(py_times), min(py_times)
        print(f"  qubits={qubits:<5} avg {ops(avg)/1e6:6.1f}M  peak {ops(best)/1e6:6.1f}M ops/sec  "
              f"(P={py_engine.run()!r})")
    print("  Note: run() returns the value precomputed in __init__ for qubit_count;")
    print("  it takes no targets, so this is call throughput, not per-target computation.")
except Exception as e:
    print(f"  [FAIL] Python AmplitudeEngine failed: {e}")
print()

print("=" * 80)
print(" BENCHMARK COMPLETE")
print("=" * 80)
sys.exit(1 if mismatch else 0)
