"""
Holomisha vs A.B.S.O.L.U.T.E. Python Engine Empirical Performance Benchmark
=============================================================================
8-Phase Audit Protocol — Phase 5: Empirical Benchmarks

Measures actual operations/second for:
1. Holomisha DualCoreEngine.execute_command() — Python fallback path
2. Holomisha PythonFallbackEngine.execute_verification() — async verification
3. Holomisha AdvancedLinearMathematicsEngine.optimize_linear_complexity() — math engine
4. Holomisha UltraFastLinearMath.verify_deterministic() — ultra-fast engine
5. A.B.S.O.L.U.T.E. AmplitudeEngine — core amplitude computation (for comparison)

Author: Technical Director Audit
Date: 2026-07-15
"""
import sys
import os
import time
import asyncio
import statistics

# Ensure project root (holomisha.*) and holomisha root (linear_math_lib) are in path
HM_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HM_ROOT)
for _p in (ROOT, HM_ROOT):  # HM_ROOT ends up first: root has a stub linear_math_lib
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["TEST_MODE"] = "true"


def benchmark_holomisha_dual_core_engine(iterations: int = 10000):
    """Benchmark Holomisha DualCoreEngine.execute_command() — the hot path."""
    from holomisha.server.holo_core.dual_core_engine import DualCoreEngine

    engine = DualCoreEngine()
    command = {
        "operation": "verification",
        "input_vector": "test_artifact_string_for_benchmark",
        "verification_type": "formal"
    }

    # Warm-up
    loop = asyncio.new_event_loop()
    for _ in range(100):
        loop.run_until_complete(engine.execute_command(command))

    # Benchmark
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        loop.run_until_complete(engine.execute_command(command))
        elapsed = time.perf_counter() - start
        times.append(elapsed)

    loop.close()

    avg_time = statistics.mean(times)
    median_time = statistics.median(times)
    ops_per_sec = 1.0 / avg_time if avg_time > 0 else float('inf')
    return {
        "engine": "Holomisha DualCoreEngine.execute_command()",
        "iterations": iterations,
        "avg_time_s": avg_time,
        "median_time_s": median_time,
        "ops_per_sec": ops_per_sec,
        "min_time_s": min(times),
        "max_time_s": max(times),
        "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
        "core_used": engine.primary_core,
    }


def benchmark_holomisha_python_fallback(iterations: int = 10000):
    """Benchmark Holomisha PythonFallbackEngine.execute_verification() — async."""
    from holomisha.server.holo_core.dual_core_engine import PythonFallbackEngine

    engine = PythonFallbackEngine()
    artifact = "test_artifact_for_fallback_benchmark"

    loop = asyncio.new_event_loop()
    # Warm-up
    for _ in range(100):
        loop.run_until_complete(
            engine.execute_verification(artifact, "formal"))

    # Benchmark
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        loop.run_until_complete(
            engine.execute_verification(artifact, "formal"))
        elapsed = time.perf_counter() - start
        times.append(elapsed)

    loop.close()

    avg_time = statistics.mean(times)
    ops_per_sec = 1.0 / avg_time if avg_time > 0 else float('inf')
    return {
        "engine": "Holomisha PythonFallbackEngine.execute_verification()",
        "iterations": iterations,
        "avg_time_s": avg_time,
        "median_time_s": statistics.median(times),
        "ops_per_sec": ops_per_sec,
        "min_time_s": min(times),
        "max_time_s": max(times),
        "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
    }


def benchmark_holomisha_optimize_linear(iterations: int = 10000):
    """Benchmark Holomisha AdvancedLinearMathematicsEngine.optimize_linear_complexity()."""
    from holomisha.server.holo_core.advanced_linear_math import get_linear_math_engine

    engine = get_linear_math_engine()
    problem_size = 1000  # Medium problem

    # Warm-up
    for _ in range(100):
        engine.optimize_linear_complexity(problem_size)

    # Benchmark
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.optimize_linear_complexity(problem_size)
        elapsed = time.perf_counter() - start
        times.append(elapsed)

    avg_time = statistics.mean(times)
    ops_per_sec = 1.0 / avg_time if avg_time > 0 else float('inf')
    return {
        "engine": "Holomisha AdvancedLinearMath.optimize_linear_complexity(N=1000)",
        "iterations": iterations,
        "avg_time_s": avg_time,
        "median_time_s": statistics.median(times),
        "ops_per_sec": ops_per_sec,
        "min_time_s": min(times),
        "max_time_s": max(times),
        "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
    }


def benchmark_holomisha_ultra_fast(iterations: int = 10000):
    """Benchmark Holomisha UltraFastLinearMath.verify_deterministic()."""
    from holomisha.server.holo_core.ultra_fast_linear_math import UltraFastLinearMath

    engine = UltraFastLinearMath()
    problem_size = 1000

    # Warm-up
    for _ in range(100):
        engine.verify_deterministic(problem_size)

    # Benchmark
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.verify_deterministic(problem_size)
        elapsed = time.perf_counter() - start
        times.append(elapsed)

    avg_time = statistics.mean(times)
    ops_per_sec = 1.0 / avg_time if avg_time > 0 else float('inf')
    return {
        "engine": "Holomisha UltraFastLinearMath.verify_deterministic(N=1000)",
        "iterations": iterations,
        "avg_time_s": avg_time,
        "median_time_s": statistics.median(times),
        "ops_per_sec": ops_per_sec,
        "min_time_s": min(times),
        "max_time_s": max(times),
        "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
    }


def benchmark_absolute_amplitude_engine(iterations: int = 10000):
    """Benchmark A.B.S.O.L.U.T.E. AmplitudeEngine for comparison."""
    try:
        from holo_core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine()

        # Warm-up
        for _ in range(100):
            engine.compute_amplitude(qubits=10, target_count=1)

        # Benchmark
        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            engine.compute_amplitude(qubits=10, target_count=1)
            elapsed = time.perf_counter() - start
            times.append(elapsed)

        avg_time = statistics.mean(times)
        ops_per_sec = 1.0 / avg_time if avg_time > 0 else float('inf')
        return {
            "engine": "A.B.S.O.L.U.T.E. AmplitudeEngine.compute_amplitude(q=10)",
            "iterations": iterations,
            "avg_time_s": avg_time,
            "median_time_s": statistics.median(times),
            "ops_per_sec": ops_per_sec,
            "min_time_s": min(times),
            "max_time_s": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
        }
    except Exception as e:
        return {
            "engine": "A.B.S.O.L.U.T.E. AmplitudeEngine",
            "error": str(e),
            "ops_per_sec": 0,
        }


def benchmark_holomisha_dual_core_sync_path(iterations: int = 10000):
    """Benchmark Holomisha PythonFallbackEngine.execute_legacy_verification() — sync hot path."""
    from holomisha.server.holo_core.dual_core_engine import PythonFallbackEngine

    engine = PythonFallbackEngine()
    artifact = "test_artifact_sync_benchmark"

    # Warm-up
    for _ in range(100):
        engine.execute_legacy_verification(artifact)

    # Benchmark
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.execute_legacy_verification(artifact)
        elapsed = time.perf_counter() - start
        times.append(elapsed)

    avg_time = statistics.mean(times)
    ops_per_sec = 1.0 / avg_time if avg_time > 0 else float('inf')
    return {
        "engine": "Holomisha PythonFallbackEngine.execute_legacy_verification() [SYNC]",
        "iterations": iterations,
        "avg_time_s": avg_time,
        "median_time_s": statistics.median(times),
        "ops_per_sec": ops_per_sec,
        "min_time_s": min(times),
        "max_time_s": max(times),
        "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
    }


def print_result(result: dict):
    """Print a single benchmark result."""
    print(f"\n{'='*70}")
    print(f"Engine: {result['engine']}")
    print(f"{'='*70}")
    if "error" in result:
        print(f"  ERROR: {result['error']}")
        return
    print(f"  Iterations:    {result['iterations']}")
    print(f"  Avg time:      {result['avg_time_s']*1e6:.2f} us")
    print(f"  Median time:   {result['median_time_s']*1e6:.2f} us")
    print(f"  Min time:      {result['min_time_s']*1e6:.2f} us")
    print(f"  Max time:      {result['max_time_s']*1e6:.2f} us")
    print(f"  Std dev:       {result['std_dev']*1e6:.2f} us")
    print(f"  OPS/SEC:       {result['ops_per_sec']:,.0f}")
    if "core_used" in result:
        print(f"  Core used:     {result['core_used']}")


if __name__ == "__main__":
    N = 10000  # iterations per benchmark

    print("=" * 70)
    print("HOLOMISHA vs A.B.S.O.L.U.T.E. PYTHON ENGINE EMPIRICAL BENCHMARK")
    print(f"Iterations per test: {N}")
    print("=" * 70)

    results = []

    # 1. Holomisha DualCoreEngine (main hot path)
    r1 = benchmark_holomisha_dual_core_engine(N)
    print_result(r1)
    results.append(r1)

    # 2. Holomisha PythonFallbackEngine async
    r2 = benchmark_holomisha_python_fallback(N)
    print_result(r2)
    results.append(r2)

    # 3. Holomisha PythonFallbackEngine sync
    r6 = benchmark_holomisha_dual_core_sync_path(N)
    print_result(r6)
    results.append(r6)

    # 4. Holomisha AdvancedLinearMath optimize
    r3 = benchmark_holomisha_optimize_linear(N)
    print_result(r3)
    results.append(r3)

    # 5. Holomisha UltraFastLinearMath
    r4 = benchmark_holomisha_ultra_fast(N)
    print_result(r4)
    results.append(r4)

    # 6. A.B.S.O.L.U.T.E. AmplitudeEngine
    r5 = benchmark_absolute_amplitude_engine(N)
    print_result(r5)
    results.append(r5)

    # Summary
    print("\n\n" + "=" * 70)
    print("SUMMARY: OPERATIONS PER SECOND COMPARISON")
    print("=" * 70)
    for r in results:
        ops = r.get("ops_per_sec", 0)
        name = r["engine"][:60]
        if ops > 0:
            print(f"  {name:<60s} {ops:>12,.0f} ops/s")
        else:
            print(f"  {name:<60s} {'ERROR':>12s}")

    print("\n" + "=" * 70)
    print("EMPIRICAL VERDICT")
    print("=" * 70)
    holomisha_ops = r1.get("ops_per_sec", 0)
    absolute_ops = r5.get("ops_per_sec", 0)
    if holomisha_ops > 0 and absolute_ops > 0:
        ratio = holomisha_ops / absolute_ops
        print(f"  Holomisha DualCore: {holomisha_ops:,.0f} ops/s")
        print(f"  A.B.S.O.L.U.T.E.:  {absolute_ops:,.0f} ops/s")
        print(
            f"  Ratio: Holomisha is {ratio:.1f}x {'faster' if ratio > 1 else 'slower'}")
    print("=" * 70)
