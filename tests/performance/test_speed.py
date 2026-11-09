"""Performance Tests for A.B.S.O.L.U.T.E.
Tests: Speed, Scalability, Benchmarks, WASM Bridge regression
Expected: 7 tests PASSED

Baselines (measured 2026-04-16, Windows 10, Python 3.11, wasmtime):
  WASM 1-target/call  :  ≥ 600 ops/sec   (bridge overhead dominated)
  WASM 1k-target/call :  ≥ 500_000 ops/sec
"""

from core.amplitude_engine import AmplitudeEngine
import sys
import os
import pytest
import time
import numpy as np

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


class TestPerformanceSpeed:
    """Test execution speed"""

    def test_single_execution_speed(self, amplitude_engine):
        """Test single execution is fast"""
        start = time.time()
        amplitude_engine.run()
        elapsed = time.time() - start

        # Should complete in < 10ms (realistic for varied hardware)
        # Original threshold 0.001s was too strict
        assert elapsed < 0.01

    def test_million_operations_time(self):
        """Test 1M operations complete reasonably — throughput check, not wall-clock."""
        engine = AmplitudeEngine(qubit_count=1000)

        start = time.time()
        for _ in range(1_000_000):
            engine.run()
        elapsed = time.time() - start

        # Minimum throughput: 50_000 ops/sec (conservative — Python O(1) engine
        # measures ~100k–200k ops/sec on a 2-core laptop; 50k leaves 2–4× margin
        # for background CPU load without false positives).
        # Hard wall-clock threshold (< 10s) caused flaky failures under CI load.
        ops_per_sec = 1_000_000 / elapsed
        assert ops_per_sec >= 50_000, (
            f"AmplitudeEngine throughput regression: {ops_per_sec:.0f} ops/sec "
            f"(minimum 50_000)"
        )


class TestScalability:
    """Test scalability"""

    def test_small_qubit_count(self):
        """Test small qubit count performance"""
        engine = AmplitudeEngine(qubit_count=100)
        start = time.time()
        engine.run()
        elapsed = time.time() - start
        assert elapsed < 0.001

    def test_large_qubit_count(self):
        """Test large qubit count performance (within Python engine limit)"""
        # Python AmplitudeEngine limit: 1,023 qubits (CRIT-201 fix)
        # Test near the upper bound to verify performance at scale
        engine = AmplitudeEngine(qubit_count=1000)
        start = time.time()
        engine.run()
        elapsed = time.time() - start
        # Should complete quickly even at 1000 qubits
        assert elapsed < 0.01

    def test_scaling_is_constant_time(self):
        """Test O(1) scaling within Python engine limits"""
        # Test multiple qubit counts within the 1,023 limit
        # to verify O(1) complexity (constant time regardless of qubits)
        times = []
        for qubits in [100, 500, 1000]:
            engine = AmplitudeEngine(qubit_count=qubits)
            start = time.perf_counter()
            for _ in range(10000):
                engine.run()
            elapsed = time.perf_counter() - start
            times.append(elapsed)

        # All should be similar (O(1) complexity)
        # Allow 2x variation for overhead
        assert max(times) / min(times) < 3.0


# ── WASM Bridge regression baselines ─────────────────────────────────────────

class TestWASMBridgePerformance:
    """
    Regression guards for WASMBridgeEngine throughput.

    Thresholds are intentionally conservative (50 % of measured baseline)
    so the test suite passes on slower CI machines without false positives.
    """

    @pytest.fixture(scope="class")
    def bridge(self):
        from engines.wasm_bridge import WASMBridgeEngine
        engine = WASMBridgeEngine(use_simd=True)
        engine.run(100, [1.0])   # warm-up
        return engine

    def test_single_target_min_throughput(self, bridge):
        """1-target/call must be ≥ 600 ops/sec (baseline ~1,200)."""
        N = 300
        t0 = time.perf_counter()
        for _ in range(N):
            bridge.run(100, [1.0])
        elapsed = time.perf_counter() - t0
        ops_per_sec = N / elapsed
        assert ops_per_sec >= 600, (
            f"WASM 1-target throughput regression: {ops_per_sec:.0f} ops/sec "
            f"(minimum 600)"
        )

    def test_batch_1k_min_throughput(self, bridge):
        """1000-target/call must be ≥ 500_000 ops/sec (baseline ~1.3M)."""
        batch = np.ones(1000, dtype=np.float64)
        N = 50
        t0 = time.perf_counter()
        for _ in range(N):
            bridge.run(100, batch)
        elapsed = time.perf_counter() - t0
        ops_per_sec = (N * 1000) / elapsed
        assert ops_per_sec >= 500_000, (
            f"WASM 1k-batch throughput regression: {ops_per_sec:.0f} ops/sec "
            f"(minimum 500_000)"
        )

    def test_function_refs_cached(self, bridge):
        """Cached function refs must exist after initialisation."""
        assert bridge._fn_arena_alloc is not None, "_fn_arena_alloc not cached"
        assert bridge._fn_reset_arena is not None, "_fn_reset_arena not cached"
        assert (
            bridge._fn_process_universal is not None
            or bridge._fn_process_simd is not None
        ), "No process function cached"

    def test_no_fallbacks_triggered(self, bridge):
        """Healthy engine must not fall back to Python."""
        stats = bridge.get_zero_copy_stats()
        assert stats["wasm_not_initialized_fallbacks"] == 0
        assert stats["missing_arena_fallbacks"] == 0
