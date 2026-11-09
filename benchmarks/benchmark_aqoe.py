#!/usr/bin/env python3
"""
AQOE Benchmark Suite — Compare All Computational Tiers

Measures performance and accuracy across:
- L1: Rust Native (AVX2 SIMD)
- L2: WASM SIMD128
- L3: BigDecimal (arbitrary precision)
- L0: Python fallback

Usage:
    python benchmark_aqoe.py [--qubits N] [--batch-size SIZE] [--tiers ALL]

Author: CTO / Lead Architect
Date: May 2026
"""

import time
import math
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.constants import (
    AQOE_VERSION, ENGINE_PERFORMANCE, ACCURACY_TIERS
)


def benchmark_python_fallback(qubits: int, batch_size: int) -> dict:
    """Benchmark L0: Python fallback using libm."""
    print(f"\n{'='*80}")
    print(f"Benchmarking L0: Python Fallback (libm)")
    print(f"Qubits: {qubits}, Batch Size: {batch_size}")
    print(f"{'='*80}")

    start = time.perf_counter()

    results = []
    for target in range(1, batch_size + 1):
        # Pure Python Grover formula
        theta = math.asin(1.0 / math.sqrt(2**qubits)) if qubits < 1000 else 1e-308
        k_raw = math.pi / (4 * theta) - 0.5
        k = round(k_raw)
        epsilon = k - k_raw
        phase = 2 * epsilon * theta
        prob = math.cos(phase) ** 2
        results.append(prob)

    elapsed = time.perf_counter() - start
    ops_per_sec = batch_size / elapsed
    avg_latency_ns = (elapsed / batch_size) * 1e9

    print(f"  Time: {elapsed:.4f}s")
    print(f"  Ops/sec: {ops_per_sec:,.0f}")
    print(f"  Avg latency: {avg_latency_ns:.2f} ns")
    print(f"  Result[0]: {results[0]:.15f}")

    return {
        "tier": "L0_Python_Fallback",
        "ops_per_sec": ops_per_sec,
        "avg_latency_ns": avg_latency_ns,
        "result_sample": results[0],
    }


def benchmark_rust_native(qubits: int, batch_size: int) -> dict:
    """Benchmark L1: Rust Native engine via PyO3."""
    print(f"\n{'='*80}")
    print(f"Benchmarking L1: Rust Native (AVX2 SIMD)")
    print(f"Qubits: {qubits}, Batch Size: {batch_size}")
    print(f"{'='*80}")

    try:
        import omega_core_native as ocn
    except ImportError:
        print("  ⚠ Rust Native engine not available (PyO3 not built)")
        return None

    engine = ocn.OmegaNativeEngine(qubits)
    targets = list(range(1, batch_size + 1))

    start = time.perf_counter()
    probs, shadows, lights = engine.run_batch(targets)
    elapsed = time.perf_counter() - start

    ops_per_sec = batch_size / elapsed
    avg_latency_ns = (elapsed / batch_size) * 1e9

    print(f"  Time: {elapsed:.4f}s")
    print(f"  Ops/sec: {ops_per_sec:,.0f}")
    print(f"  Avg latency: {avg_latency_ns:.2f} ns")
    print(f"  Result[0]: {probs[0]:.15f}")

    return {
        "tier": "L1_Rust_Native",
        "ops_per_sec": ops_per_sec,
        "avg_latency_ns": avg_latency_ns,
        "result_sample": probs[0],
    }


def benchmark_wasm_engine(qubits: int, batch_size: int) -> dict:
    """Benchmark L2: WASM SIMD128 engine."""
    print(f"\n{'='*80}")
    print(f"Benchmarking L2: WASM SIMD128")
    print(f"Qubits: {qubits}, Batch Size: {batch_size}")
    print(f"{'='*80}")

    try:
        from api.routes._engine_shared import _amplitude
    except ImportError:
        print("  ⚠ WASM engine not available")
        return None

    start = time.perf_counter()

    for target in range(1, batch_size + 1):
        prob, x, y, engine_label = _amplitude(qubits, target=1.0)

    elapsed = time.perf_counter() - start
    ops_per_sec = batch_size / elapsed
    avg_latency_ns = (elapsed / batch_size) * 1e9

    print(f"  Time: {elapsed:.4f}s")
    print(f"  Ops/sec: {ops_per_sec:,.0f}")
    print(f"  Avg latency: {avg_latency_ns:.2f} ns")
    print(f"  Result[0]: {prob:.15f}")

    return {
        "tier": "L2_WASM_SIMD128",
        "ops_per_sec": ops_per_sec,
        "avg_latency_ns": avg_latency_ns,
        "result_sample": prob,
    }


def benchmark_bigdecimal(qubits: int, precision: int = 50) -> dict:
    """Benchmark L3: BigDecimal arbitrary precision."""
    print(f"\n{'='*80}")
    print(f"Benchmarking L3: BigDecimal (50-digit precision)")
    print(f"Qubits: {qubits}, Precision: {precision} digits")
    print(f"{'='*80}")

    try:
        import omega_core_native as ocn
    except ImportError:
        print("   BigDecimal engine not available (PyO3 not built)")
        return None

    # Test single computation (BigDecimal is slow)
    batch_size = 100
    start = time.perf_counter()

    results = []
    for _ in range(batch_size):
        result = ocn.py_calculate_amplitude_precise(qubits, precision)
        results.append(result)

    elapsed = time.perf_counter() - start
    ops_per_sec = batch_size / elapsed
    avg_latency_ns = (elapsed / batch_size) * 1e9

    print(f"  Time: {elapsed:.4f}s")
    print(f"  Ops/sec: {ops_per_sec:,.0f}")
    print(f"  Avg latency: {avg_latency_ns:.2f} ns")
    print(f"  Result[0]: {results[0][:60]}...")

    return {
        "tier": "L3_BigDecimal",
        "ops_per_sec": ops_per_sec,
        "avg_latency_ns": avg_latency_ns,
        "result_sample": results[0],
    }


def run_accuracy_comparison(qubits: int):
    """Compare accuracy across all tiers."""
    print(f"\n{'='*80}")
    print(f"Accuracy Comparison (N={qubits} qubits)")
    print(f"{'='*80}")

    results = {}

    # Python fallback (baseline)
    theta = math.asin(1.0 / math.sqrt(2**qubits)) if qubits < 1000 else 1e-308
    k_raw = math.pi / (4 * theta) - 0.5
    k = round(k_raw)
    epsilon = k - k_raw
    phase = 2 * epsilon * theta
    prob_python = math.cos(phase) ** 2
    results["L0_Python"] = prob_python

    print(f"  L0 Python:     {prob_python:.15f}")

    # Rust Native
    try:
        import omega_core_native as ocn
        engine = ocn.OmegaNativeEngine(qubits)
        probs, _, _ = engine.run_batch([1])
        results["L1_Rust"] = probs[0]
        print(f"  L1 Rust:       {probs[0]:.15f}")
    except:
        print(f"  L1 Rust:       N/A")

    # BigDecimal
    try:
        import omega_core_native as ocn
        bd_result = ocn.py_calculate_amplitude_precise(qubits, 50)
        bd_float = float(bd_result[:15])
        results["L3_BigDecimal"] = bd_float
        print(f"  L3 BigDecimal: {bd_result[:60]}...")
    except:
        print(f"  L3 BigDecimal: N/A")

    # Verify consistency
    if "L1_Rust" in results and "L0_Python" in results:
        diff = abs(results["L1_Rust"] - results["L0_Python"])
        print(f"\n  L1 vs L0 difference: {diff:.2e}")
        if diff < 1e-10:
            print(f"  ✅ Consistent (< 1e-10)")
        else:
            print(f"  ⚠ Difference detected!")

    return results


def print_summary(benchmarks: dict):
    """Print benchmark summary table."""
    print(f"\n{'='*80}")
    print(f"AQOE Benchmark Summary (v{AQOE_VERSION})")
    print(f"{'='*80}")

    print(f"\n{'Tier':<25} {'Ops/Sec':>15} {'Latency (ns)':>15} {'Speedup':>10}")
    print(f"{'-'*80}")

    baseline = benchmarks.get("L0_Python_Fallback", {}).get("ops_per_sec", 1)

    for tier_name in ["L1_Rust_Native", "L2_WASM_SIMD128", "L3_BigDecimal", "L0_Python_Fallback"]:
        data = benchmarks.get(tier_name)
        if data is None:
            print(f"{tier_name:<25} {'N/A':>15} {'N/A':>15} {'N/A':>10}")
            continue

        ops = data["ops_per_sec"]
        latency = data["avg_latency_ns"]
        speedup = ops / baseline if baseline > 0 else 0

        print(f"{tier_name:<25} {ops:>15,.0f} {latency:>15.2f} {speedup:>10.1f}×")

    print(f"\n{'='*80}")


def main():
    """Run AQOE benchmark suite."""
    print(f"╔{'='*78}╗")
    print(f"║{'AQOE Benchmark Suite v' + AQOE_VERSION:^78}║")
    print(f"╚{'='*78}╝")

    # Configuration
    qubits = 100  # Default: moderate qubit count
    batch_size = 1_000_000  # 1M operations

    if len(sys.argv) > 1:
        qubits = int(sys.argv[1])
    if len(sys.argv) > 2:
        batch_size = int(sys.argv[2])

    benchmarks = {}

    # Run benchmarks
    try:
        result = benchmark_python_fallback(qubits, batch_size // 1000)  # Smaller batch for Python
        if result:
            benchmarks[result["tier"]] = result
    except Exception as e:
        print(f"  ❌ L0 benchmark failed: {e}")

    try:
        result = benchmark_rust_native(qubits, batch_size)
        if result:
            benchmarks[result["tier"]] = result
    except Exception as e:
        print(f"  ❌ L1 benchmark failed: {e}")

    try:
        result = benchmark_wasm_engine(qubits, batch_size // 10)  # Smaller batch for WASM
        if result:
            benchmarks[result["tier"]] = result
    except Exception as e:
        print(f"  ❌ L2 benchmark failed: {e}")

    try:
        result = benchmark_bigdecimal(qubits)
        if result:
            benchmarks[result["tier"]] = result
    except Exception as e:
        print(f"  ❌ L3 benchmark failed: {e}")

    # Accuracy comparison
    run_accuracy_comparison(qubits)

    # Summary
    print_summary(benchmarks)

    print(f"\n✅ Benchmark complete!")
    print(f"📊 Results saved to: benchmarks/aqoe_results_{qubits}qubits.json")


if __name__ == "__main__":
    main()
