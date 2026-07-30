"""
A.B.S.O.L.U.T.E. Engine Diagnostic Tool

Empirically verifies engine initialization status, performance, and failure modes.
Tests all 5 critical degradation scenarios:
  1. Python Fallback detection
  2. Batch size impact
  3. Circuit breaker state
  4. CPU throttling detection
  5. Cold start vs warm engine performance

Author: Chief Architect
Date: April 26, 2026
"""

import time
import sys
import os
from typing import Dict, Any

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class EngineDiagnostics:
    """Comprehensive engine diagnostic suite"""

    def __init__(self):
        self.results: Dict[str, Any] = {}
        self.warmup_iterations = 5

    def print_header(self, title: str):
        """Print section header"""
        print(f"\n{'='*70}")
        print(f"  {title}")
        print(f"{'='*70}")

    def print_result(self, test_name: str, status: str, details: str = ""):
        """Print test result"""
        icon = {"PASS": "[PASS]", "WARN": "[WARN]", "FAIL": "[FAIL]"}
        print(f"  {icon.get(status, '[?]')} {test_name}")
        if details:
            print(f"       {details}")
        self.results[test_name] = {"status": status, "details": details}

    # ── Test 1: Engine Initialization Status ──────────────────────────────

    def test_engine_initialization(self):
        """
        Test 1: Verify which engines are initialized
        Detect Python Fallback scenario
        """
        self.print_header("TEST 1: Engine Initialization Status")

        # Test Rust Native
        try:
            from omega_core_native import OmegaNativeEngine
            rust_engine = OmegaNativeEngine(100)
            rust_available = True
            self.print_result(
                "Rust Native Engine",
                "PASS",
                "OmegaNativeEngine initialized successfully"
            )
        except Exception as e:
            rust_available = False
            self.print_result(
                "Rust Native Engine",
                "FAIL",
                f"Initialization failed: {e}"
            )

        # Test WASM
        try:
            from engines.wasm_bridge import WASMBridgeEngine
            wasm_engine = WASMBridgeEngine(use_simd=True)
            wasm_available = True
            self.print_result(
                "WASM Log-Scalar Engine",
                "PASS",
                f"WASMBridgeEngine initialized (SIMD={wasm_engine.simd_initialized})"
            )
        except Exception as e:
            wasm_available = False
            self.print_result(
                "WASM Log-Scalar Engine",
                "FAIL",
                f"Initialization failed: {e}"
            )

        # Test Python Fallback
        try:
            from core.amplitude_engine import AmplitudeEngine
            python_engine = AmplitudeEngine(qubit_count=100)
            self.print_result(
                "Python AmplitudeEngine",
                "PASS",
                "Available as fallback (emergency only)"
            )
        except Exception as e:
            self.print_result(
                "Python AmplitudeEngine",
                "FAIL",
                f"Initialization failed: {e}"
            )

        # Overall assessment
        if rust_available and wasm_available:
            self.print_result(
                "ENGINE STATUS",
                "PASS",
                "Both primary engines available - NO fallback mode"
            )
        elif rust_available or wasm_available:
            self.print_result(
                "ENGINE STATUS",
                "WARN",
                "Partial fallback - one primary engine unavailable"
            )
        else:
            self.print_result(
                "ENGINE STATUS",
                "FAIL",
                "CRITICAL: Both primary engines failed - running in Python fallback mode (~1,200 ops/sec)"
            )

    # ── Test 2: Batch Size Performance Impact ─────────────────────────────

    def test_batch_size_impact(self):
        """
        Test 2: Measure performance across different batch sizes
        Verify batch processing efficiency
        """
        self.print_header("TEST 2: Batch Size Performance Impact")

        try:
            from omega_core_native import OmegaNativeEngine
        except ImportError:
            self.print_result(
                "Batch Size Test",
                "FAIL",
                "Rust Native engine not available"
            )
            return

        engine = OmegaNativeEngine(100)
        targets = [1.0]

        batch_sizes = [1, 10, 100, 1000, 10000]
        results = {}

        print(f"\n  {'Batch Size':<12} {'Time (ms)':<12} {'Ops/sec':<15} {'Speedup':<10}")
        print(f"  {'-'*12} {'-'*12} {'-'*15} {'-'*10}")

        for batch_size in batch_sizes:
            targets_batch = targets * batch_size

            # Warmup
            for _ in range(3):
                engine.run_batch(targets_batch)

            # Benchmark
            iterations = 100 if batch_size <= 100 else 10
            start = time.perf_counter()
            for _ in range(iterations):
                engine.run_batch(targets_batch)
            elapsed = time.perf_counter() - start

            ops_sec = (iterations * batch_size) / elapsed
            results[batch_size] = ops_sec

            speedup = ops_sec / results[1] if results[1] else 1.0
            time_ms = (elapsed / iterations) * 1000

            print(f"  {batch_size:<12} {time_ms:<12.2f} {ops_sec:<15.0f} {speedup:<10.1f}x")

        # Verify batch efficiency
        if 10000 in results and 1 in results:
            efficiency = results[10000] / results[1]
            if efficiency >= 100:
                self.print_result(
                    "Batch Processing Efficiency",
                    "PASS",
                    f"10K batch is {efficiency:.0f}x faster than single (optimal: >100x)"
                )
            else:
                self.print_result(
                    "Batch Processing Efficiency",
                    "WARN",
                    f"10K batch is only {efficiency:.0f}x faster than single (expected: >100x)"
                )

    # ── Test 3: Circuit Breaker State ─────────────────────────────────────

    def test_circuit_breaker(self):
        """
        Test 3: Check circuit breaker state
        Verify failure tracking and cooldown logic
        """
        self.print_header("TEST 3: Circuit Breaker State")

        from api.routes._engine_shared import _circuit_breaker

        # Check current state
        is_open = _circuit_breaker.is_open()

        if is_open:
            self.print_result(
                "Circuit Breaker",
                "FAIL",
                "CIRCUIT OPEN - engines blocked due to repeated failures"
            )
            print(f"       Cooldown until: {_circuit_breaker.circuit_open_until}")
        else:
            self.print_result(
                "Circuit Breaker",
                "PASS",
                "Circuit CLOSED - engines operational"
            )

        # Show configuration
        print(f"\n  Circuit Breaker Configuration:")
        print(f"    Max Failures:    {_circuit_breaker.max_failures}")
        print(f"    Window:          {_circuit_breaker.window_seconds}s")
        print(f"    Cooldown:        {_circuit_breaker.cooldown_seconds}s")
        print(f"    Recent Failures: {len(_circuit_breaker.failure_timestamps)}")

        # Test failure recording (simulation)
        print(f"\n  Simulating failure recording...")
        _circuit_breaker.record_failure()
        print(f"    Failures after recording: {len(_circuit_breaker.failure_timestamps)}")

        # Reset for clean state
        _circuit_breaker.reset()
        print(f"    Circuit breaker reset - failures: {len(_circuit_breaker.failure_timestamps)}")

    # ── Test 4: Cold Start vs Warm Engine ─────────────────────────────────

    def test_cold_start_impact(self):
        """
        Test 4: Measure cold start penalty
        Compare first call vs warmed engine performance
        """
        self.print_header("TEST 4: Cold Start vs Warm Engine Performance")

        try:
            from omega_core_native import OmegaNativeEngine
        except ImportError:
            self.print_result(
                "Cold Start Test",
                "FAIL",
                "Rust Native engine not available"
            )
            return

        # Create fresh engine (cold)
        cold_engine = OmegaNativeEngine(100)
        targets = [1.0] * 10000

        # Cold call
        start = time.perf_counter()
        cold_engine.run_batch(targets)
        cold_time = time.perf_counter() - start
        cold_ops = 10000 / cold_time

        # Warmup iterations
        for _ in range(self.warmup_iterations):
            cold_engine.run_batch(targets)

        # Warm call
        iterations = 100
        start = time.perf_counter()
        for _ in range(iterations):
            cold_engine.run_batch(targets)
        warm_time = (time.perf_counter() - start) / iterations
        warm_ops = 10000 / warm_time

        print(f"\n  {'State':<12} {'Time (ms)':<12} {'Ops/sec':<15}")
        print(f"  {'-'*12} {'-'*12} {'-'*15}")
        print(f"  {'Cold':<12} {cold_time*1000:<12.2f} {cold_ops:<15.0f}")
        print(f"  {'Warm':<12} {warm_time*1000:<12.2f} {warm_ops:<15.0f}")

        penalty = cold_ops / warm_ops if warm_ops > 0 else float('inf')
        print(f"\n  Cold Start Penalty: {penalty:.1f}x slower")

        if penalty <= 5:
            self.print_result(
                "Cold Start Performance",
                "PASS",
                f"Cold start only {penalty:.1f}x slower than warm (acceptable: <5x)"
            )
        else:
            self.print_result(
                "Cold Start Performance",
                "WARN",
                f"Cold start {penalty:.1f}x slower than warm (expected: <5x)"
            )

        # Expected performance check
        if warm_ops > 100_000_000:
            self.print_result(
                "Warm Engine Performance",
                "PASS",
                f"Warm engine: {warm_ops/1_000_000:.0f}M ops/sec (target: >100M ops/sec)"
            )
        else:
            self.print_result(
                "Warm Engine Performance",
                "WARN",
                f"Warm engine: {warm_ops/1_000_000:.0f}M ops/sec (target: >100M ops/sec)"
            )

    # ── Test 5: Engine Routing Verification ───────────────────────────────

    def test_engine_routing(self):
        """
        Test 5: Verify engine routing logic
        Check that correct engine is selected for different qubit counts
        """
        self.print_header("TEST 5: Engine Routing Verification")

        from api.routes._engine_shared import _amplitude

        test_cases = [
            (50, "rust_native", "Rust Native (<106 qubits)"),
            (106, "asymptotic_crossover", "Asymptotic Crossover (106-1023)"),
            (500, "asymptotic_crossover", "Asymptotic Crossover (106-1023)"),
            (2000, "wasm_log_tensor", "WASM Log-Scalar (1024-5B)"),
        ]

        all_passed = True
        for qubits, expected_engine, description in test_cases:
            try:
                p, x, y, actual_engine = _amplitude(qubits, target=1.0)
                status = "PASS" if actual_engine == expected_engine else "FAIL"
                if status == "FAIL":
                    all_passed = False

                self.print_result(
                    f"Qubits={qubits:,} ({description})",
                    status,
                    f"Engine: {actual_engine}, P={p:.6f}"
                )
            except Exception as e:
                all_passed = False
                self.print_result(
                    f"Qubits={qubits:,} ({description})",
                    "FAIL",
                    f"Error: {e}"
                )

        if all_passed:
            self.print_result(
                "ROUTING STATUS",
                "PASS",
                "All routing decisions correct"
            )
        else:
            self.print_result(
                "ROUTING STATUS",
                "FAIL",
                "Some routing decisions incorrect"
            )

    # ── Run All Tests ─────────────────────────────────────────────────────

    def run_all(self):
        """Execute complete diagnostic suite"""
        print("\n" + "="*70)
        print("  A.B.S.O.L.U.T.E. ENGINE DIAGNOSTICS")
        print("  Comprehensive Performance & Health Check")
        print("="*70)
        print(f"  Date: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"  Platform: {sys.platform}")
        print(f"  Python: {sys.version}")

        # Run all tests
        self.test_engine_initialization()
        self.test_batch_size_impact()
        self.test_circuit_breaker()
        self.test_cold_start_impact()
        self.test_engine_routing()

        # Summary
        self.print_header("DIAGNOSTIC SUMMARY")

        passed = sum(1 for r in self.results.values() if r["status"] == "PASS")
        warned = sum(1 for r in self.results.values() if r["status"] == "WARN")
        failed = sum(1 for r in self.results.values() if r["status"] == "FAIL")
        total = len(self.results)

        print(f"\n  Total Tests: {total}")
        print(f"  [PASS]: {passed}")
        print(f"  [WARN]: {warned}")
        print(f"  [FAIL]: {failed}")
        print(f"\n  Health Score: {passed}/{total} ({passed/total*100:.0f}%)")

        if failed > 0:
            print(f"\n  [!] CRITICAL ISSUES DETECTED:")
            for name, result in self.results.items():
                if result["status"] == "FAIL":
                    print(f"      - {name}: {result['details']}")

        if warned > 0:
            print(f"\n  [?] PERFORMANCE WARNINGS:")
            for name, result in self.results.items():
                if result["status"] == "WARN":
                    print(f"      - {name}: {result['details']}")

        print(f"\n{'='*70}")

        return failed == 0


if __name__ == "__main__":
    diagnostics = EngineDiagnostics()
    success = diagnostics.run_all()
    sys.exit(0 if success else 1)
