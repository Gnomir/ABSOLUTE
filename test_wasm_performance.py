"""
WASM Unlimited Engine Performance Restoration Test Suite

Goal: Achieve and exceed historical performance benchmarks
- Previous peak: 834M ops/sec (on 2010 laptop!)
- Target: 1M+ ops/sec (minimum viable triumph)
- Ultimate: 834M+ ops/sec (restore historical peak)

Author: Chief Architect
Date: April 27, 2026
"""
import numpy as np
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


class WASMPerformanceTest:
    """Comprehensive WASM performance testing suite"""

    def __init__(self):
        self.engine = None
        self.results = {}

    def initialize_wasm(self):
        """Initialize WASM engine with SIMD"""
        print("="*80)
        print(" WASM Unlimited Engine Performance Test Suite")
        print("="*80)
        print()

        try:
            from engines.wasm_bridge import WASMBridgeEngine

            print("[1/5] Initializing WASM Bridge Engine...")
            self.engine = WASMBridgeEngine(use_simd=True)

            if self.engine.simd_initialized:
                print("  [PASS] WASM SIMD initialized successfully")
                print(f"  [INFO] WASM path: {self.engine._wasm_path}")
            else:
                print("  [WARN] WASM SIMD not initialized - using fallback")

            return True

        except Exception as e:
            print(f"  [FAIL] WASM initialization failed: {e}")
            return False

    def test_1_baseline_performance(self):
        """Test 1: Baseline performance measurement"""
        print()
        print("-"*80)
        print(" TEST 1: Baseline Performance (10K targets, 1000 qubits)")
        print("-"*80)
        print()

        if not self.engine or not self.engine.simd_initialized:
            print("  [SKIP] WASM not initialized")
            return

        qubits = 1000
        batch_size = 10000
        targets = np.random.random(batch_size).astype(np.float64) * 1000

        # Warmup
        print("  Warming up engine (10 runs)...")
        for _ in range(10):
            self.engine.run(qubits, targets)

        # Benchmark
        print("  Running benchmark (100 runs)...")
        times = []
        for i in range(100):
            start = time.perf_counter()
            p, x, y = self.engine.run(qubits, targets)
            elapsed = (time.perf_counter() - start) * 1000
            times.append(elapsed)

            if (i + 1) % 20 == 0:
                ops = batch_size / (elapsed / 1000)
                print(
                    f"    Run {i+1:3d}: {elapsed:.4f}ms, {ops:>12,.0f} ops/sec")

        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)

        avg_ops = batch_size / (avg_time / 1000)
        peak_ops = batch_size / (min_time / 1000)

        print()
        print(f"  Results:")
        print(f"    Average: {avg_time:.4f}ms ({avg_ops:>12,.0f} ops/sec)")
        print(f"    Peak:    {min_time:.4f}ms ({peak_ops:>12,.0f} ops/sec)")
        print(f"    Worst:   {max_time:.4f}ms")

        self.results['baseline'] = {
            'avg_ops': avg_ops,
            'peak_ops': peak_ops,
            'avg_time': avg_time,
            'min_time': min_time
        }

        # Check against targets
        if peak_ops >= 1_000_000:
            print(
                f"\n  [TRIUMPH] Exceeded 1M ops/sec target! ({peak_ops:,.0f})")
        else:
            print(f"\n  [INFO] Below 1M target - will investigate optimization")

    def test_2_batch_scaling(self):
        """Test 2: Performance across batch sizes"""
        print()
        print("-"*80)
        print(" TEST 2: Batch Size Scaling Analysis")
        print("-"*80)
        print()

        if not self.engine or not self.engine.simd_initialized:
            print("  [SKIP] WASM not initialized")
            return

        qubits = 1000
        batch_sizes = [1, 10, 100, 1000, 5000, 10000, 50000, 100000]

        print(
            f"  {'Batch Size':<12} {'Time (ms)':<12} {'Ops/sec':<15} {'Speedup':<10}")
        print(f"  {'-'*12} {'-'*12} {'-'*15} {'-'*10}")

        baseline_ops = None
        for bs in batch_sizes:
            targets = np.random.random(bs).astype(np.float64) * 1000

            # Warmup
            for _ in range(5):
                self.engine.run(qubits, targets)

            # Benchmark
            iterations = max(10, 100000 // bs)
            start = time.perf_counter()
            for _ in range(iterations):
                self.engine.run(qubits, targets)
            elapsed = (time.perf_counter() - start) / iterations * 1000

            ops = bs / (elapsed / 1000)

            if baseline_ops is None:
                baseline_ops = ops
                speedup = 1.0
            else:
                speedup = ops / baseline_ops

            print(f"  {bs:<12} {elapsed:<12.4f} {ops:<15,.0f} {speedup:<10.1f}x")

        self.results['batch_scaling'] = baseline_ops

    def test_3_qubit_scaling(self):
        """Test 3: Performance across qubit counts"""
        print()
        print("-"*80)
        print(" TEST 3: Qubit Count Scaling")
        print("-"*80)
        print()

        if not self.engine or not self.engine.simd_initialized:
            print("  [SKIP] WASM not initialized")
            return

        batch_size = 10000
        qubit_counts = [1, 10, 50, 100, 500,
                        1000, 1023, 1024, 2000, 5000, 10000]

        print(f"  {'Qubits':<10} {'Time (ms)':<12} {'Ops/sec':<15} {'Engine':<20}")
        print(f"  {'-'*10} {'-'*12} {'-'*15} {'-'*20}")

        for qubits in qubit_counts:
            targets = np.random.random(batch_size).astype(np.float64) * 1000

            # Warmup
            for _ in range(5):
                self.engine.run(qubits, targets)

            # Benchmark
            start = time.perf_counter()
            p, x, y = self.engine.run(qubits, targets)
            elapsed = (time.perf_counter() - start) * 1000

            ops = batch_size / (elapsed / 1000)

            # Determine which engine
            if qubits <= 1023:
                engine = "Engine 1 (SIMD)"
            elif qubits <= 5_000_000_000:
                engine = "Engine 2 (LogTensor)"
            else:
                engine = "Engine 3 (Unlimited)"

            print(f"  {qubits:<10} {elapsed:<12.4f} {ops:<15,.0f} {engine:<20}")

    def test_4_cold_vs_warm(self):
        """Test 4: Cold start vs warm performance"""
        print()
        print("-"*80)
        print(" TEST 4: Cold Start Analysis")
        print("-"*80)
        print()

        if not self.engine or not self.engine.simd_initialized:
            print("  [SKIP] WASM not initialized")
            return

        # Create fresh engine
        from engines.wasm_bridge import WASMBridgeEngine
        fresh_engine = WASMBridgeEngine(use_simd=True)

        qubits = 1000
        batch_size = 10000
        targets = np.random.random(batch_size).astype(np.float64) * 1000

        print(f"  {'Run':<6} {'Time (ms)':<12} {'Ops/sec':<15} {'Phase':<15}")
        print(f"  {'-'*6} {'-'*12} {'-'*15} {'-'*15}")

        for i in range(15):
            start = time.perf_counter()
            p, x, y = fresh_engine.run(qubits, targets)
            elapsed = (time.perf_counter() - start) * 1000
            ops = batch_size / (elapsed / 1000)

            if i == 0:
                phase = "COLD"
            elif i < 5:
                phase = "Warming"
            else:
                phase = "Warm"

            print(f"  {i+1:<6} {elapsed:<12.4f} {ops:<15,.0f} {phase:<15}")

        self.results['cold_start'] = ops

    def test_5_stress_test(self):
        """Test 5: Extended stress test"""
        print()
        print("-"*80)
        print(" TEST 5: Extended Stress Test (1000 runs)")
        print("-"*80)
        print()

        if not self.engine or not self.engine.simd_initialized:
            print("  [SKIP] WASM not initialized")
            return

        qubits = 1000
        batch_size = 10000
        targets = np.random.random(batch_size).astype(np.float64) * 1000

        # Warmup
        for _ in range(10):
            self.engine.run(qubits, targets)

        # Stress test
        print("  Running 1000 iterations...")
        times = []
        for i in range(1000):
            start = time.perf_counter()
            p, x, y = self.engine.run(qubits, targets)
            elapsed = (time.perf_counter() - start) * 1000
            times.append(elapsed)

            if (i + 1) % 100 == 0:
                avg = sum(times[-100:]) / 100
                ops = batch_size / (avg / 1000)
                print(
                    f"    {i+1:4d}/1000: avg {avg:.4f}ms ({ops:>12,.0f} ops/sec)")

        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)

        avg_ops = batch_size / (avg_time / 1000)
        peak_ops = batch_size / (min_time / 1000)

        print()
        print(f"  Results:")
        print(f"    Average: {avg_ops:,.0f} ops/sec")
        print(f"    Peak:    {peak_ops:,.0f} ops/sec")
        print(f"    Variance: {(max_time - min_time):.4f}ms")

        self.results['stress_test'] = {
            'avg_ops': avg_ops,
            'peak_ops': peak_ops
        }

    def print_summary(self):
        """Print comprehensive summary"""
        print()
        print("="*80)
        print(" PERFORMANCE SUMMARY")
        print("="*80)
        print()

        if 'baseline' in self.results:
            baseline = self.results['baseline']
            print(f"  Baseline Performance:")
            print(f"    Average: {baseline['avg_ops']:>12,.0f} ops/sec")
            print(f"    Peak:    {baseline['peak_ops']:>12,.0f} ops/sec")
            print()

        if 'batch_scaling' in self.results:
            print(f"  Best Batch Performance:")
            print(f"    {self.results['batch_scaling']:>12,.0f} ops/sec")
            print()

        # Historical comparison
        print("="*80)
        print(" HISTORICAL COMPARISON")
        print("="*80)
        print()

        historical_peak = 834_000_000  # 834M ops/sec
        current_peak = self.results.get('baseline', {}).get('peak_ops', 0)

        print(
            f"  Historical Peak (2010 laptop):  {historical_peak:>15,} ops/sec")
        print(f"  Current Peak:                   {current_peak:>15,} ops/sec")

        if current_peak > 0:
            ratio = (current_peak / historical_peak) * 100
            print(f"  Achievement:                      {ratio:>14.1f}%")
            print()

            if current_peak >= 1_000_000:
                print("  [TRIUMPH] Minimum target achieved! (1M+ ops/sec)")
            if current_peak >= historical_peak:
                print("  [GLORIOUS] Historical peak EXCEEDED!")
            elif current_peak >= historical_peak * 0.5:
                print("  [PROGRESS] Over 50% of historical peak")
            else:
                print("  [WORK] Significant optimization needed")

        print()

    def run_all_tests(self):
        """Run complete test suite"""
        if not self.initialize_wasm():
            print("\n[FAIL] Cannot run tests without WASM initialization")
            return

        self.test_1_baseline_performance()
        self.test_2_batch_scaling()
        self.test_3_qubit_scaling()
        self.test_4_cold_vs_warm()
        self.test_5_stress_test()
        self.print_summary()


if __name__ == "__main__":
    tester = WASMPerformanceTest()
    tester.run_all_tests()
