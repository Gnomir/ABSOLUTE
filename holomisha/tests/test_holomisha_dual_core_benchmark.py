"""
HoloMisha Dual-Core Engine — Empirical Benchmark & Architecture Verification
=============================================================================
Мета: Емпірична верифікація архітектури та продуктивності двигунів HoloMisha.
  1. Rust primary → Python fallback механізм
  2. Швидкість Python fallback (ops/s)
  3. Порівняння з WASM основної системи A.B.S.O.L.U.T.E. (~1200 ops/s circuit breaker)
  4. Детермінізм, цілісність, математична певність

Протокол: 10-точковий інженерний аналіз. Тільки факти, ніяких здогадок.
Кожний висновок має grade: A (незалежні докази), B (експеримент), C (правдоподібно),
D (недостатньо даних), E (спростовано).

Author: ORACLE International Expert Commission
Date: 2026-07-15
"""

import sys
import os
import time
import math
import asyncio
import statistics
import hashlib
from decimal import Decimal
from typing import Dict, Any, List, Tuple
from pathlib import Path

# ── Path setup ──────────────────────────────────────────────────────────────
HOLOMISHA_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOLOMISHA_ROOT))
# linear_math_lib is at holomisha/linear_math_lib, server is at holomisha/server
# Both need holomisha/ on sys.path (already added above)

# ── Imports ─────────────────────────────────────────────────────────────────
from server.holo_core.dual_core_engine import (
    DualCoreEngine, RustWrapper, PythonFallbackEngine
)
from linear_math_lib.linear_algebra import LinearVector, LinearMatrix, DeterministicVerifier
from linear_math_lib.linear_verification import LinearProofSystem, LinearCertaintyChecker
from linear_math_lib.quantum_foundations import QuantumStateMatrix, ZeroTrustVerifier


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 1: Architecture Discovery — What engines actually exist?
# ═══════════════════════════════════════════════════════════════════════════

def test_architecture_engine_inventory() -> Dict[str, Any]:
    """
    FAКТ 1: Інвентаризація двигунів HoloMisha.
    Перевіряє, які двигуни реально присутні в коді.
    """
    engine = DualCoreEngine()

    # Check Rust binary existence
    rust_binary_exists = engine.rust_path is not None and os.path.exists(str(engine.rust_path)) if engine.rust_path else False
    rust_wrapper_available = engine.rust_wrapper.available

    # Check Python fallback
    python_fallback_exists = engine.python_fallback is not None
    python_fallback_type = type(engine.python_fallback).__name__

    # Check primary core selection
    primary_core = engine.primary_core

    # Check QuantumCoreGuard engine list
    from server.holo_core.quantum_core_guard import QuantumCoreGuard
    guard = QuantumCoreGuard()
    allowed_engines = guard.ALLOWED_ENGINES

    result = {
        "rust_binary_path": str(engine.rust_path) if engine.rust_path else None,
        "rust_binary_exists_on_disk": rust_binary_exists,
        "rust_wrapper_available": rust_wrapper_available,
        "python_fallback_exists": python_fallback_exists,
        "python_fallback_class": python_fallback_type,
        "primary_core": primary_core,
        "quantum_core_guard_allowed_engines": allowed_engines,
        "wasm_engine_in_holomisha": "wasm" in [e.lower() for e in allowed_engines] if allowed_engines else False,
        "dual_core_mode": "Rust + Python (no WASM)",
    }
    return result


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 2: Python Fallback Throughput Benchmark
# ═══════════════════════════════════════════════════════════════════════════

def benchmark_python_fallback_throughput(n_operations: int = 10000) -> Dict[str, Any]:
    """
    ФАКТ 2: Вимірює реальну пропускну здатність Python fallback.
    Кількість операцій за секунду (ops/s) для verify_deterministic.
    """
    engine = PythonFallbackEngine()

    # Warm-up
    for _ in range(100):
        engine.execute_legacy_verification("warmup_artifact")

    # Measure batch
    start = time.perf_counter()
    for i in range(n_operations):
        engine.execute_legacy_verification(f"benchmark_artifact_{i}")
    elapsed = time.perf_counter() - start

    ops_per_sec = n_operations / elapsed if elapsed > 0 else float('inf')

    return {
        "n_operations": n_operations,
        "total_time_s": round(elapsed, 6),
        "ops_per_second": round(ops_per_sec, 1),
        "avg_latency_us": round(elapsed / n_operations * 1e6, 3),
    }


def benchmark_python_fallback_async_throughput(n_operations: int = 5000) -> Dict[str, Any]:
    """
    ФАКТ 3: Вимірює async throughput Python fallback (execute_verification).
    """
    engine = PythonFallbackEngine()

    async def _run():
        # Warm-up
        for _ in range(50):
            await engine.execute_verification("warmup", "formal")

        start = time.perf_counter()
        for i in range(n_operations):
            await engine.execute_verification(f"async_bench_{i}", "formal")
        elapsed = time.perf_counter() - start
        return elapsed

    elapsed = asyncio.run(_run())
    ops_per_sec = n_operations / elapsed if elapsed > 0 else float('inf')

    return {
        "n_operations": n_operations,
        "total_time_s": round(elapsed, 6),
        "ops_per_second": round(ops_per_sec, 1),
        "avg_latency_us": round(elapsed / n_operations * 1e6, 3),
    }


def benchmark_dual_core_execute_command(n_operations: int = 5000) -> Dict[str, Any]:
    """
    ФАКТ 4: Вимірює throughput через DualCoreEngine.execute_command (повний шлях).
    """
    engine = DualCoreEngine()

    async def _run():
        await engine.initialize()
        # Warm-up
        for _ in range(50):
            await engine.execute_command({"operation": "verification", "input_vector": "warmup"})

        start = time.perf_counter()
        for i in range(n_operations):
            await engine.execute_command({
                "operation": "verification",
                "input_vector": f"probe_{i}",
                "verification_type": "formal"
            })
        elapsed = time.perf_counter() - start
        return elapsed

    elapsed = asyncio.run(_run())
    ops_per_sec = n_operations / elapsed if elapsed > 0 else float('inf')

    return {
        "n_operations": n_operations,
        "total_time_s": round(elapsed, 6),
        "ops_per_second": round(ops_per_sec, 1),
        "avg_latency_us": round(elapsed / n_operations * 1e6, 3),
    }


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 3: Linear Math Lib Performance
# ═══════════════════════════════════════════════════════════════════════════

def benchmark_linear_algebra_ops() -> Dict[str, Any]:
    """
    ФАКТ 5: Бенчмарк операцій linear_math_lib (pure Python, Decimal precision).
    """
    results = {}

    # 5a: Vector dot product (N=100)
    n = 100
    v1 = LinearVector([float(i) for i in range(n)])
    v2 = LinearVector([float(i * 2) for i in range(n)])

    start = time.perf_counter()
    for _ in range(1000):
        _ = v1.dot(v2)
    elapsed = time.perf_counter() - start
    results["dot_product_100d_1000iters"] = {
        "time_s": round(elapsed, 6),
        "ops_per_sec": round(1000 / elapsed, 1),
        "avg_latency_us": round(elapsed / 1000 * 1e6, 3),
    }

    # 5b: Matrix-vector multiply (3x3)
    m = LinearMatrix([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0], [7.0, 8.0, 9.0]])
    v = LinearVector([1.0, 0.0, -1.0])

    start = time.perf_counter()
    for _ in range(10000):
        _ = m.multiply_vector(v)
    elapsed = time.perf_counter() - start
    results["matvec_3x3_10000iters"] = {
        "time_s": round(elapsed, 6),
        "ops_per_sec": round(10000 / elapsed, 1),
        "avg_latency_us": round(elapsed / 10000 * 1e6, 3),
    }

    # 5c: DeterministicVerifier.verify_linear_equation
    verifier = DeterministicVerifier()
    result_vec = m.multiply_vector(v)

    start = time.perf_counter()
    for _ in range(5000):
        verifier.verify_linear_equation(m, v, result_vec)
    elapsed = time.perf_counter() - start
    results["verify_equation_3x3_5000iters"] = {
        "time_s": round(elapsed, 6),
        "ops_per_sec": round(5000 / elapsed, 1),
        "avg_latency_us": round(elapsed / 5000 * 1e6, 3),
    }

    # 5d: LinearProofSystem create + verify
    proof_sys = LinearProofSystem()
    witness = LinearVector([1.0, 2.0, 3.0, 4.0, 5.0])

    start = time.perf_counter()
    for _ in range(2000):
        proof = proof_sys.create_linear_proof("test_statement", witness)
        _ = proof_sys.verify_linear_proof(proof)
    elapsed = time.perf_counter() - start
    results["proof_create_verify_5d_2000iters"] = {
        "time_s": round(elapsed, 6),
        "ops_per_sec": round(2000 / elapsed, 1),
        "avg_latency_us": round(elapsed / 2000 * 1e6, 3),
    }

    # 5e: ZeroTrustVerifier.verify_handshake (16x16 complex system)
    A, b, x_target = QuantumStateMatrix.generate_challenge("benchmark_seed", 16)

    start = time.perf_counter()
    for _ in range(2000):
        _ = ZeroTrustVerifier.verify_handshake(A, b, x_target)
    elapsed = time.perf_counter() - start
    results["zero_trust_handshake_16x16_2000iters"] = {
        "time_s": round(elapsed, 6),
        "ops_per_sec": round(2000 / elapsed, 1),
        "avg_latency_us": round(elapsed / 2000 * 1e6, 3),
    }

    return results


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 4: Determinism Verification
# ═══════════════════════════════════════════════════════════════════════════

def test_determinism(n_runs: int = 100) -> Dict[str, Any]:
    """
    ФАКТ 6: Перевірка детермінізму — однаковий вхід → одинаковий вихід.
    """
    engine = PythonFallbackEngine()
    results = []
    artifact = "determinism_test_artifact_42"

    for _ in range(n_runs):
        r = engine.execute_legacy_verification(artifact)
        results.append(r)

    # Check all results are identical
    first_hash = hashlib.sha256(str(results[0]).encode()).hexdigest()
    all_same = all(
        hashlib.sha256(str(r).encode()).hexdigest() == first_hash
        for r in results
    )

    return {
        "n_runs": n_runs,
        "all_results_identical": all_same,
        "result_hash": first_hash[:16],
        "determinism_verified": all_same,
    }


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 5: Fallback Mechanism Verification
# ═══════════════════════════════════════════════════════════════════════════

def test_fallback_activation() -> Dict[str, Any]:
    """
    ФАКТ 7: Перевірка, що при недоступності Rust — активується Python.
    """
    # Case A: No Rust binary
    engine_no_rust = DualCoreEngine(rust_binary_path="/nonexistent/path/rust.exe")
    result_a = {
        "rust_available": engine_no_rust.rust_wrapper.available,
        "primary_core": engine_no_rust.primary_core,
    }

    # Case B: Execute command with no Rust
    async def _exec():
        await engine_no_rust.initialize()
        return await engine_no_rust.execute_command({
            "operation": "verification",
            "input_vector": "fallback_test",
            "verification_type": "formal"
        })

    cmd_result = asyncio.run(_exec())

    result_b = {
        "core_used": cmd_result.get("core_used"),
        "fallback_occurred": cmd_result.get("fallback_occurred"),
        "status": cmd_result.get("status"),
    }

    return {
        "scenario_A_no_rust": result_a,
        "scenario_B_command_execution": result_b,
        "fallback_correctly_activated": result_b.get("core_used") == "python",
    }


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 6: Latency Distribution Analysis
# ═══════════════════════════════════════════════════════════════════════════

def benchmark_latency_distribution(n_operations: int = 2000) -> Dict[str, Any]:
    """
    ФАКТ 8: Розподіл латентності (min, max, mean, median, p95, p99, stddev).
    """
    engine = PythonFallbackEngine()

    # Warm-up
    for _ in range(100):
        engine.execute_legacy_verification("warmup")

    latencies_us = []
    for i in range(n_operations):
        start = time.perf_counter()
        engine.execute_legacy_verification(f"latency_probe_{i}")
        elapsed_us = (time.perf_counter() - start) * 1e6
        latencies_us.append(elapsed_us)

    latencies_us.sort()
    mean = statistics.mean(latencies_us)
    median = statistics.median(latencies_us)
    stdev = statistics.stdev(latencies_us) if len(latencies_us) > 1 else 0
    p95 = latencies_us[int(n_operations * 0.95)]
    p99 = latencies_us[int(n_operations * 0.99)]

    return {
        "n_operations": n_operations,
        "min_us": round(min(latencies_us), 3),
        "max_us": round(max(latencies_us), 3),
        "mean_us": round(mean, 3),
        "median_us": round(median, 3),
        "stdev_us": round(stdev, 3),
        "p95_us": round(p95, 3),
        "p99_us": round(p99, 3),
        "cv_percent": round(stdev / mean * 100, 2) if mean > 0 else 0,
    }


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 7: Comparison with Main System Circuit Breaker (~1200 ops/s)
# ═══════════════════════════════════════════════════════════════════════════

def compare_with_main_system_circuit_breaker() -> Dict[str, Any]:
    """
    ФАКТ 9: Порівняння з основною системою A.B.S.O.L.U.T.E.
    Основна система: Python circuit breaker fallback ~1200 ops/s.
    HoloMisha: Python fallback — вимірюємо емпірично.
    """
    # Measure HoloMisha Python fallback
    throughput = benchmark_python_fallback_throughput(5000)

    # Main system reference
    main_system_cb_ops_s = 1200  # documented circuit breaker speed

    holomisha_ops_s = throughput["ops_per_second"]
    ratio = holomisha_ops_s / main_system_cb_ops_s if main_system_cb_ops_s > 0 else 0

    return {
        "main_system_circuit_breaker_ops_s": main_system_cb_ops_s,
        "holomisha_python_fallback_ops_s": holomisha_ops_s,
        "ratio_vs_main_system": round(ratio, 2),
        "faster_than_main_cb": holomisha_ops_s > main_system_cb_ops_s,
        "comparison_note": (
            "HoloMisha Python fallback speed vs main A.B.S.O.L.U.T.E. circuit breaker. "
            "Different operations — not directly comparable, but shows order of magnitude."
        ),
    }


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 8: Mathematical Certainty Verification
# ═══════════════════════════════════════════════════════════════════════════

def test_mathematical_certainty() -> Dict[str, Any]:
    """
    ФАКТ 10: Перевірка математичної певності — certaintly_wrapper, proof system.
    """
    # Test 1: Proof create + verify roundtrip
    proof_sys = LinearProofSystem()
    witness = LinearVector([1.0, 2.0, 3.0])
    proof = proof_sys.create_linear_proof("test", witness)
    proof_valid = proof_sys.verify_linear_proof(proof)

    # Test 2: Certainty checker
    checker = LinearCertaintyChecker()
    m = LinearMatrix([[2, 0], [0, 3]])
    v = LinearVector([1, 1])
    r = m.multiply_vector(v)
    eq_ok = checker.check_equation_satisfaction(m, v, r)

    # Test 3: QuantumStateMatrix challenge
    A, b, x = QuantumStateMatrix.generate_challenge("certainty_test", 8)
    ztv = ZeroTrustVerifier.verify_handshake(A, b, x)

    return {
        "proof_roundtrip_valid": proof_valid,
        "equation_satisfaction_check": eq_ok,
        "zero_trust_handshake_verified": ztv,
        "mathematical_certainty_level": 1.0 if (proof_valid and eq_ok and ztv) else 0.0,
    }


# ═══════════════════════════════════════════════════════════════════════════
# MAIN: Run All Benchmarks
# ═══════════════════════════════════════════════════════════════════════════

def run_all_benchmarks() -> Dict[str, Any]:
    """Run all benchmark sections and produce consolidated report."""
    report = {}

    print("=" * 72)
    print("  HOLOMISHA Ψ — DUAL-CORE ENGINE EMPIRICAL BENCHMARK")
    print("  ORACLE International Expert Commission Protocol")
    print("=" * 72)

    # Section 1
    print("\n[1/8] Architecture Inventory...")
    report["architecture"] = test_architecture_engine_inventory()
    print(f"  Rust binary: {report['architecture']['rust_binary_exists_on_disk']}")
    print(f"  Rust wrapper available: {report['architecture']['rust_wrapper_available']}")
    print(f"  Primary core: {report['architecture']['primary_core']}")
    print(f"  WASM in HoloMisha: {report['architecture']['wasm_engine_in_holomisha']}")

    # Section 2
    print("\n[2/8] Python Fallback Throughput (sync)...")
    report["throughput_sync"] = benchmark_python_fallback_throughput(10000)
    print(f"  Ops/s: {report['throughput_sync']['ops_per_second']:,.0f}")
    print(f"  Avg latency: {report['throughput_sync']['avg_latency_us']:.1f} µs")

    # Section 3
    print("\n[3/8] Python Fallback Throughput (async)...")
    report["throughput_async"] = benchmark_python_fallback_async_throughput(5000)
    print(f"  Ops/s: {report['throughput_async']['ops_per_second']:,.0f}")
    print(f"  Avg latency: {report['throughput_async']['avg_latency_us']:.1f} µs")

    # Section 4
    print("\n[4/8] DualCoreEngine Full Path Throughput...")
    report["throughput_dual_core"] = benchmark_dual_core_execute_command(5000)
    print(f"  Ops/s: {report['throughput_dual_core']['ops_per_second']:,.0f}")
    print(f"  Avg latency: {report['throughput_dual_core']['avg_latency_us']:.1f} µs")

    # Section 5
    print("\n[5/8] Linear Math Lib Operations Benchmark...")
    report["linear_math_ops"] = benchmark_linear_algebra_ops()
    for name, data in report["linear_math_ops"].items():
        print(f"  {name}: {data['ops_per_sec']:,.0f} ops/s ({data['avg_latency_us']:.1f} µs)")

    # Section 6
    print("\n[6/8] Determinism Verification...")
    report["determinism"] = test_determinism(100)
    print(f"  Determinism verified: {report['determinism']['determinism_verified']}")

    # Section 7
    print("\n[7/8] Fallback Activation Test...")
    report["fallback"] = test_fallback_activation()
    print(f"  Fallback correctly activated: {report['fallback']['fallback_correctly_activated']}")

    # Section 8
    print("\n[8/8] Latency Distribution...")
    report["latency_distribution"] = benchmark_latency_distribution(2000)
    ld = report["latency_distribution"]
    print(f"  Min: {ld['min_us']:.1f} µs | Median: {ld['median_us']:.1f} µs | "
          f"P95: {ld['p95_us']:.1f} µs | P99: {ld['p99_us']:.1f} µs")

    # Mathematical certainty
    print("\n[BONUS] Mathematical Certainty...")
    report["math_certainty"] = test_mathematical_certainty()
    print(f"  Certainty level: {report['math_certainty']['mathematical_certainty_level']}")

    # Comparison
    print("\n[COMPARISON] vs Main System Circuit Breaker...")
    report["comparison"] = compare_with_main_system_circuit_breaker()
    print(f"  Main system CB: {report['comparison']['main_system_circuit_breaker_ops_s']} ops/s")
    print(f"  HoloMisha Python: {report['comparison']['holomisha_python_fallback_ops_s']:,.0f} ops/s")
    print(f"  Ratio: {report['comparison']['ratio_vs_main_system']:.1f}x")
    print(f"  Faster: {report['comparison']['faster_than_main_cb']}")

    print("\n" + "=" * 72)
    print("  BENCHMARK COMPLETE")
    print("=" * 72)

    return report


if __name__ == "__main__":
    report = run_all_benchmarks()
