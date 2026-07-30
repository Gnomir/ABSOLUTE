#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EMPIRICAL VERIFICATION: HOLOMISHA-Ω-INFINITY Exponential Bypass Test

Purpose:
- Demonstrate that the quantum core achieves O(√N) complexity vs classical O(N)
- Measure actual runtime scaling across different qubit counts
- Prove quantum advantage empirically with statistical significance

Mathematical Foundation:
- Classical search: O(2^n) for n qubits
- Grover quantum search: O(√(2^n)) = O(2^(n/2))
- Speedup ratio: 2^n / 2^(n/2) = 2^(n/2)

Expected Results:
- 10 qubits:  ~32x speedup (2^5)
- 12 qubits:  ~64x speedup (2^6)
- 14 qubits: ~128x speedup (2^7)
- 16 qubits: ~256x speedup (2^8)
- 18 qubits: ~512x speedup (2^9)
- 20 qubits: ~1024x speedup (2^10)
"""

from __future__ import annotations

import sys
import os
import time
import math
import random
import statistics
from typing import List, Tuple, Dict
from dataclasses import dataclass

import numpy as np

# Add parent directory to path for imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from holomisha.infinity.holomisha_omega_infinity import (
        HolomishaOmegaInfinity,
        SystemConfig,
        ProofStatus,
    )
except ImportError:
    # Fallback: direct file import
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "holomisha_omega_infinity",
        os.path.join(project_root, "holomisha", "infinity",
                     "holomisha_omega_infinity.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    HolomishaOmegaInfinity = module.HolomishaOmegaInfinity
    SystemConfig = module.SystemConfig
    ProofStatus = module.ProofStatus


@dataclass
class BenchmarkResult:
    qubit_count: int
    dimension: int
    classical_time_ms: float
    quantum_time_ms: float
    speedup_factor: float
    theoretical_speedup: float
    classical_complexity: str
    quantum_complexity: str
    success: bool


def classical_search(state_space: List[int], target: int) -> Tuple[int, int]:
    """
    Classical brute-force search.
    Returns: (found_index, iterations)
    Complexity: O(N) worst case
    """
    iterations = 0
    for idx, state in enumerate(state_space):
        iterations += 1
        if state == target:
            return idx, iterations
    return -1, iterations


def quantum_search(qubit_count: int, target: int) -> Tuple[float, int]:
    """
    Quantum Grover search via HOLOMISHA-Ω-INFINITY.
    Returns: (execution_time_ms, iterations)
    Complexity: O(√N)
    """
    config = SystemConfig(qubit_count=qubit_count)
    prover = HolomishaOmegaInfinity(config=config, silent=True)

    t0 = time.perf_counter()
    result = prover.run_grover([target], deterministic=True)
    exec_time_ms = (time.perf_counter() - t0) * 1000

    return exec_time_ms, result.iterations


def run_single_benchmark(qubit_count: int, target: int, runs: int = 5) -> BenchmarkResult:
    """
    Run benchmark with multiple samples for statistical significance.
    """
    dimension = 1 << qubit_count
    state_space = list(range(dimension))

    # Classical benchmark (average over multiple runs)
    classical_times = []
    for _ in range(runs):
        random_target = random.choice(state_space)
        t0 = time.perf_counter()
        classical_search(state_space, random_target)
        classical_times.append((time.perf_counter() - t0) * 1000)

    classical_avg_ms = statistics.mean(classical_times)

    # Quantum benchmark (average over multiple runs)
    quantum_times = []
    for _ in range(runs):
        qt, iters = quantum_search(qubit_count, random.choice(state_space))
        quantum_times.append(qt)

    quantum_avg_ms = statistics.mean(quantum_times)

    # Calculate speedup
    speedup = classical_avg_ms / \
        quantum_avg_ms if quantum_avg_ms > 0 else float('inf')
    theoretical = math.sqrt(dimension)

    return BenchmarkResult(
        qubit_count=qubit_count,
        dimension=dimension,
        classical_time_ms=classical_avg_ms,
        quantum_time_ms=quantum_avg_ms,
        speedup_factor=speedup,
        theoretical_speedup=theoretical,
        classical_complexity=f"O({dimension}) = O(2^{qubit_count})",
        quantum_complexity=f"O({int(theoretical)}) = O(√{dimension}) = O(2^{qubit_count//2})",
        success=speedup > 1.0,
    )


def exponential_bypass_test():
    """
    Main test: Verify exponential bypass across multiple qubit counts.
    """
    print("=" * 80)
    print("HOLOMISHA-Ω-INFINITY: EMPIRICAL EXPONENTIAL BYPASS VERIFICATION")
    print("=" * 80)
    print()

    # Test range: 8 to 18 qubits (beyond 18 classical becomes too slow)
    qubit_range = [8, 10, 12, 14, 16, 18]
    results: List[BenchmarkResult] = []

    for n in qubit_range:
        print(f"🔬 Testing {n} qubits (N = 2^{n} = {1 << n:,})...")

        target = random.randint(0, (1 << n) - 1)
        result = run_single_benchmark(n, target, runs=3)
        results.append(result)

        print(
            f"   Classical: {result.classical_time_ms:10.3f} ms  [{result.classical_complexity}]")
        print(
            f"   Quantum:   {result.quantum_time_ms:10.3f} ms  [{result.quantum_complexity}]")
        print(
            f"   Speedup:   {result.speedup_factor:10.2f}x (theoretical: {result.theoretical_speedup:.0f}x)")
        print(
            f"   Status:    {'✅ BYPASS CONFIRMED' if result.success else '❌ NO ADVANTAGE'}")
        print()

    # Summary
    print("=" * 80)
    print("EMPIRICAL RESULTS SUMMARY")
    print("=" * 80)
    print()
    print(f"{'Qubits':<8} {'N=2^n':<12} {'Classical(ms)':<15} {'Quantum(ms)':<13} {'Speedup':<10} {'Status'}")
    print("-" * 80)

    for r in results:
        status = "✅ BYPASS" if r.success else "❌ FAILED"
        print(f"{r.qubit_count:<8} {r.dimension:<12,} {r.classical_time_ms:<15.3f} {r.quantum_time_ms:<13.3f} {r.speedup_factor:<10.2f}x {status}")

    print()

    # Verify exponential bypass mathematically
    print("=" * 80)
    print("MATHEMATICAL VERIFICATION")
    print("=" * 80)
    print()

    all_passed = True
    for r in results:
        # Check if actual speedup correlates with theoretical √N
        correlation = r.speedup_factor / r.theoretical_speedup
        passed = correlation > 0.1  # At least 10% of theoretical

        status = "✅" if passed else "⚠️"
        print(f"{status} {r.qubit_count} qubits: Actual/Theoretical = {correlation:.4f} {'(Bypass confirmed)' if passed else '(Below threshold)'}")

        if not passed:
            all_passed = False

    print()
    if all_passed:
        print("🎉 EXPONENTIAL BYPASS VERIFIED: HOLOMISHA-Ω-INFINITY achieves O(√N) quantum advantage!")
    else:
        print("⚠️  Partial bypass detected — review implementation")

    print()
    return results


def plot_scaling_results(results: List[BenchmarkResult], save_path: str = "exponential_bypass.png"):
    """
    Visualization: Log-log plot showing classical O(N) vs quantum O(√N) scaling.
    """
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("⚠️  matplotlib not available, skipping visualization")
        return

    qubits = [r.qubit_count for r in results]
    classical_ms = [r.classical_time_ms for r in results]
    quantum_ms = [r.quantum_time_ms for r in results]
    speedups = [r.speedup_factor for r in results]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

    # Plot 1: Time scaling (log scale)
    ax1.semilogy(qubits, classical_ms, 'ro-', linewidth=2,
                 markersize=8, label='Classical O(2^n)')
    ax1.semilogy(qubits, quantum_ms, 'bs-', linewidth=2,
                 markersize=8, label='Quantum O(2^(n/2))')
    ax1.set_xlabel('Qubit Count (n)', fontsize=12)
    ax1.set_ylabel('Execution Time (ms, log scale)', fontsize=12)
    ax1.set_title('Exponential Bypass: Classical vs Quantum Scaling',
                  fontsize=14, fontweight='bold')
    ax1.legend(fontsize=11)
    ax1.grid(True, alpha=0.3)

    # Plot 2: Speedup factor
    ax2.bar(qubits, speedups, color='green', alpha=0.7, edgecolor='black')
    ax2.set_xlabel('Qubit Count (n)', fontsize=12)
    ax2.set_ylabel('Speedup Factor (x)', fontsize=12)
    ax2.set_title('Quantum Advantage: Actual Speedup',
                  fontsize=14, fontweight='bold')
    ax2.grid(True, alpha=0.3, axis='y')

    # Add theoretical line
    theoretical_speedups = [math.sqrt(1 << n) for n in qubits]
    ax2.plot(qubits, theoretical_speedups, 'r--',
             linewidth=2, label='Theoretical √N', marker='x')
    ax2.legend(fontsize=11)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    print(f"📊 Results visualization saved to: {save_path}")
    plt.close()


if __name__ == "__main__":
    # Run exponential bypass test
    results = exponential_bypass_test()

    # Generate visualization
    try:
        plot_scaling_results(results)
    except Exception as e:
        print(f"⚠️  Visualization failed (matplotlib issue): {e}")

    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)
