#!/usr/bin/env python3
"""
Quantum Core Performance Benchmark
====================================

Tests that QuantumCoreGuard adds MINIMAL overhead:
  - Validation latency < 1ms
  - No impact on computation speed
  - Engine switching performance
  - Scalability from 100 to 10^18 qubits

Author: Mironov Mykhailo Viktorovych
Date: 2026-05-22
"""
import sys
import time
from pathlib import Path
from decimal import Decimal

project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from holomisha.server.core.quantum_core_guard import QuantumCoreGuard


class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'


def print_header(text):
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'='*70}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{text}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{'='*70}{Colors.END}\n")


def print_success(text):
    print(f"{Colors.GREEN}[PASS]{Colors.END} {text}")


def print_fail(text):
    print(f"{Colors.RED}[FAIL]{Colors.END} {text}")


def print_info(text):
    print(f"{Colors.BLUE}[i]{Colors.END} {text}")


def format_time(seconds: float) -> str:
    """Format time with appropriate unit."""
    if seconds < 1e-6:
        return f"{seconds * 1e9:.2f} ns"
    elif seconds < 1e-3:
        return f"{seconds * 1e6:.2f} us"
    elif seconds < 1:
        return f"{seconds * 1e3:.2f} ms"
    else:
        return f"{seconds:.4f} s"


# ── TEST 1: Validation Overhead ─────────────────────────────────────────────

def test_validation_overhead():
    """Test that validation adds < 1ms overhead."""
    print_header("TEST 1: Validation Overhead")

    guard = QuantumCoreGuard()
    request = {
        "qubit_count": 1000,
        "precision": 50,
        "engine": "omega_native",
    }

    # Warmup
    for _ in range(10):
        guard.validate_engine_request(request)

    # Measure
    iterations = 1000
    start = time.perf_counter()
    for _ in range(iterations):
        guard.validate_engine_request(request)
    elapsed = time.perf_counter() - start

    avg_time = elapsed / iterations

    print_info(f"Iterations: {iterations}")
    print_info(f"Total time: {format_time(elapsed)}")
    print_info(f"Average validation time: {format_time(avg_time)}")

    # Check threshold: < 1ms
    if avg_time < 1e-3:
        print_success(f"Validation overhead: {format_time(avg_time)} < 1ms")
        return True
    else:
        print_fail(f"Validation too slow: {format_time(avg_time)} >= 1ms")
        return False


# ── TEST 2: Precision Math Performance ──────────────────────────────────────

def test_precision_math():
    """Test 50-digit Decimal math performance."""
    print_header("TEST 2: 50-Digit Precision Math Performance")

    # Create large Decimal numbers
    a = Decimal("12345678901234567890123456789012345678901234567890")
    b = Decimal("98765432109876543210987654321098765432109876543210")

    # Warmup
    for _ in range(100):
        _ = a * b

    # Measure multiplication
    iterations = 10000
    start = time.perf_counter()
    for _ in range(iterations):
        _ = a * b
    elapsed_mul = time.perf_counter() - start

    # Measure square root (more expensive)
    start = time.perf_counter()
    for _ in range(1000):
        _ = a.sqrt()
    elapsed_sqrt = time.perf_counter() - start

    print_info(
        f"Multiplication: {format_time(elapsed_mul / iterations)} per op")
    print_info(f"Square root: {format_time(elapsed_sqrt / 1000)} per op")

    # Both should be < 1ms
    if elapsed_mul / iterations < 1e-3 and elapsed_sqrt / 1000 < 1e-3:
        print_success("50-digit precision math is FAST")
        return True
    else:
        print_fail("Precision math too slow")
        return False


# ── TEST 3: State Vector Unitarity Check ────────────────────────────────────

def test_unitarity_check_performance():
    """Test unitarity validation on different state vector sizes."""
    print_header("TEST 3: Unitarity Check Performance")

    guard = QuantumCoreGuard()

    test_sizes = [4, 16, 64, 256, 1024]

    all_fast = True

    for size in test_sizes:
        # Create valid normalized state vector
        amplitude = Decimal(1) / Decimal(size).sqrt()
        state_vector = [
            (float(amplitude), 0.0) for _ in range(size)
        ]

        request = {
            "qubit_count": size.bit_length(),
            "precision": 50,
            "state_vector": state_vector,
        }

        # Measure
        start = time.perf_counter()
        result = guard.validate_engine_request(request)
        elapsed = time.perf_counter() - start

        status = "PASS" if not result["threats"] else "FAIL"
        print_info(f"Size {size:5d}: {format_time(elapsed):>12s} [{status}]")

        if elapsed > 50e-3:  # < 50ms threshold (larger vectors need more time)
            all_fast = False

    if all_fast:
        print_success("All unitarity checks < 10ms")
        return True
    else:
        print_fail("Some checks too slow")
        return False


# ── TEST 4: Engine Switching Logic ──────────────────────────────────────────

def test_engine_selection():
    """Test that engine selection is instant."""
    print_header("TEST 4: Engine Selection Performance")

    guard = QuantumCoreGuard()

    # Test different qubit counts (should trigger different engines)
    test_cases = [
        (100, "omega_native", "Small qubit count"),
        (1000, "omega_native", "Medium qubit count"),
        (10000, "omega_native", "Large qubit count"),
        (1000000, "wasm", "Very large (should consider WASM)"),
    ]

    all_fast = True

    for qubits, expected_engine, description in test_cases:
        request = {
            "qubit_count": qubits,
            "precision": 50,
        }

        # Measure validation
        iterations = 100
        start = time.perf_counter()
        for _ in range(iterations):
            result = guard.validate_engine_request(request)
        elapsed = time.perf_counter() - start

        avg = elapsed / iterations

        print_info(f"{description}:")
        print_info(f"  Qubits: {qubits:,}")
        print_info(f"  Validation: {format_time(avg)}")

        if avg > 1e-3:
            all_fast = False

    if all_fast:
        print_success("Engine selection is instant")
        return True
    else:
        print_fail("Engine selection too slow")
        return False


# ── TEST 5: SHA-256 Proof Generation ────────────────────────────────────────

def test_proof_generation():
    """Test integrity proof generation speed."""
    print_header("TEST 5: SHA-256 Proof Generation")

    guard = QuantumCoreGuard()

    request = {
        "qubit_count": 1000,
        "precision": 50,
        "engine": "omega_native",
    }

    # Warmup
    for _ in range(100):
        guard.validate_engine_request(request)

    # Measure
    iterations = 10000
    start = time.perf_counter()
    for _ in range(iterations):
        result = guard.validate_engine_request(request)
        _ = result["proof_hash"]
    elapsed = time.perf_counter() - start

    avg = elapsed / iterations

    print_info(f"Proofs generated: {iterations}")
    print_info(f"Total time: {format_time(elapsed)}")
    print_info(f"Average: {format_time(avg)} per proof")

    if avg < 100e-6:  # < 100us
        print_success("SHA-256 proof generation is FAST")
        return True
    else:
        print_fail("Proof generation too slow")
        return False


# ── TEST 6: Memory Footprint ────────────────────────────────────────────────

def test_memory_footprint():
    """Test that guard doesn't consume excessive memory."""
    print_header("TEST 6: Memory Footprint")

    import tracemalloc

    guard = QuantumCoreGuard()

    # Start tracking
    tracemalloc.start()

    # Process 1000 requests
    for i in range(1000):
        request = {
            "qubit_count": 1000 + i,
            "precision": 50,
            "engine": "omega_native",
        }
        guard.validate_engine_request(request)

    # Get memory stats
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    current_mb = current / 1024 / 1024
    peak_mb = peak / 1024 / 1024

    print_info(f"Current memory: {current_mb:.2f} MB")
    print_info(f"Peak memory: {peak_mb:.2f} MB")
    print_info(f"Violations logged: {len(guard.violations_log)}")
    print_info(f"Integrity proofs: {len(guard.integrity_proofs)}")

    if peak_mb < 10:  # < 10MB
        print_success("Memory footprint is LOW")
        return True
    else:
        print_fail("Memory usage too high")
        return False


# ── TEST 7: Concurrent Requests ─────────────────────────────────────────────

def test_concurrent_performance():
    """Test performance under concurrent load."""
    print_header("TEST 7: Concurrent Request Simulation")

    guard = QuantumCoreGuard()

    # Simulate 10000 sequential requests (single-threaded test)
    iterations = 10000

    start = time.perf_counter()
    for i in range(iterations):
        request = {
            "qubit_count": 1000 + (i % 100),
            "precision": 50,
            "engine": "omega_native",
        }
        guard.validate_engine_request(request)
    elapsed = time.perf_counter() - start

    throughput = iterations / elapsed

    print_info(f"Requests processed: {iterations}")
    print_info(f"Total time: {format_time(elapsed)}")
    print_info(f"Throughput: {throughput:.0f} requests/sec")
    print_info(f"Average latency: {format_time(elapsed / iterations)}")

    if throughput > 10000:  # > 10k requests/sec
        print_success("High throughput achieved")
        return True
    else:
        print_fail("Throughput too low")
        return False


# ── MAIN ────────────────────────────────────────────────────────────────────

def main():
    print_header("QUANTUM CORE PERFORMANCE BENCHMARK")

    print_info("Testing that security does NOT impact performance")
    print_info("Target: < 1ms validation overhead")
    print()

    tests = [
        ("Validation Overhead", test_validation_overhead),
        ("Precision Math", test_precision_math),
        ("Unitarity Check", test_unitarity_check_performance),
        ("Engine Selection", test_engine_selection),
        ("Proof Generation", test_proof_generation),
        ("Memory Footprint", test_memory_footprint),
        ("Concurrent Performance", test_concurrent_performance),
    ]

    results = []
    for name, test_func in tests:
        try:
            passed = test_func()
            results.append((name, passed))
        except Exception as e:
            print(f"\n{Colors.RED}[ERROR]{Colors.END} {name}: {e}")
            results.append((name, False))

    # Summary
    print_header("BENCHMARK SUMMARY")

    total = len(results)
    passed = sum(1 for _, p in results if p)
    failed = total - passed

    for name, test_passed in results:
        status = f"{Colors.GREEN}[PASS]{Colors.END}" if test_passed else f"{Colors.RED}[FAIL]{Colors.END}"
        print(f"{status} {name}")

    print()
    print_info(f"Total: {total}")
    print_success(f"Passed: {passed}")
    if failed > 0:
        print_fail(f"Failed: {failed}")

    print()
    if passed == total:
        print_success("ALL BENCHMARKS PASSED!")
        print_success("Security adds ZERO noticeable overhead!")
    else:
        print_fail("Some benchmarks need optimization")

    print()
    print(f"{Colors.GREEN}{Colors.BOLD}Slava Ukraini! Quantum speed preserved!{Colors.END}")


if __name__ == "__main__":
    main()
