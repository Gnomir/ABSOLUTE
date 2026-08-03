# -*- coding: utf-8 -*-
"""
CSR SpMV Benchmark — Performance Validation for Invention 2

═══════════════════════════════════════════════════════════════════════════════
 BENCHMARK: Dense O(n²) vs CSR SpMV O(V+E)
 Validates speedup claims from "Нова Ера Обчислювальної Свободи"
═══════════════════════════════════════════════════════════════════════════════

Measures:
    1. gradient computation: dense O(n²) vs CSR gradient_spmv O(V+E)
    2. flip_delta: dense O(n) vs CSR flip_delta_csr O(degree)
    3. compute_energy: dense O(n²) vs CSR compute_energy_csr O(nnz)
    4. Crystallization overhead vs locality benefit

Problem types:
    - MaxCut (sparse, density ~0.1): Expected 20× speedup
    - Random QUBO (dense, density ~0.8): Expected 2× speedup
    - MIS (very sparse, density ~0.03): Expected 200× speedup

Target sizes: n = {50, 100, 200, 500, 1000}

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import sys
import time
import random
import math
from pathlib import Path
from typing import List, Dict, Tuple

import numpy as np

# Project root
_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from core.csr_qubo import CSRQMatrix
from core.qubo_ops import compute_energy, flip_delta, swap_delta
from core.amplitude_variable_selector import AmplitudeVariableSelector
from core.theta_lut import fast_asin, compute_amplitude_lut, precompute_range


# ═══════════════════════════════════════════════════════════════════════════════
# PROBLEM GENERATORS
# ═══════════════════════════════════════════════════════════════════════════════


def generate_maxcut(n: int, density: float = 0.1, seed: int = 42) -> List[List[float]]:
    """Generate MaxCut QUBO (sparse graph)."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                w = rng.uniform(0.5, 2.0)
                Q[i][j] = -w
                Q[j][i] = -w
                Q[i][i] += w
                Q[j][j] += w
    return Q


def generate_random_qubo(n: int, density: float = 0.8, seed: int = 42) -> List[List[float]]:
    """Generate random dense QUBO."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-5.0, 5.0)
        for j in range(i + 1, n):
            if rng.random() < density:
                val = rng.uniform(-3.0, 3.0)
                Q[i][j] = val
                Q[j][i] = val
    return Q


def generate_mis(n: int, density: float = 0.03, seed: int = 42) -> List[List[float]]:
    """Generate Maximum Independent Set QUBO (very sparse)."""
    rng = random.Random(seed)
    penalty = 10.0
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -1.0  # Reward for including vertex
        for j in range(i + 1, n):
            if rng.random() < density:
                Q[i][j] = penalty
                Q[j][i] = penalty
    return Q


# ═══════════════════════════════════════════════════════════════════════════════
# BENCHMARK CORE
# ═══════════════════════════════════════════════════════════════════════════════


def benchmark_gradient(Q: List[List[float]], n: int, csr: CSRQMatrix,
                       x: List[float], iterations: int = 100) -> Tuple[float, float]:
    """Benchmark gradient computation: dense vs CSR."""
    # Dense gradient O(n²)
    t0 = time.perf_counter()
    for _ in range(iterations):
        grad_dense = [0.0] * n
        for i in range(n):
            val = 0.0
            for j in range(n):
                val += (Q[i][j] + Q[j][i]) * x[j]
            grad_dense[i] = val
    t_dense = (time.perf_counter() - t0) * 1000

    # CSR gradient O(V+E)
    t0 = time.perf_counter()
    for _ in range(iterations):
        grad_csr = csr.gradient_spmv(x)
    t_csr = (time.perf_counter() - t0) * 1000

    return t_dense, t_csr


def benchmark_flip_delta(Q: List[List[float]], n: int, csr: CSRQMatrix,
                         x: List[int], iterations: int = 100) -> Tuple[float, float]:
    """Benchmark flip_delta: dense vs CSR."""
    # Dense flip_delta O(n)
    t0 = time.perf_counter()
    for _ in range(iterations):
        for i in range(n):
            flip_delta(Q, x, n, i)
    t_dense = (time.perf_counter() - t0) * 1000

    # CSR flip_delta O(degree)
    t0 = time.perf_counter()
    for _ in range(iterations):
        for i in range(n):
            csr.flip_delta_csr(x, i)
    t_csr = (time.perf_counter() - t0) * 1000

    return t_dense, t_csr


def benchmark_energy(Q: List[List[float]], n: int, csr: CSRQMatrix,
                     x: List[int], iterations: int = 100) -> Tuple[float, float]:
    """Benchmark compute_energy: dense vs CSR."""
    # Dense energy O(n²)
    t0 = time.perf_counter()
    for _ in range(iterations):
        compute_energy(Q, x, n)
    t_dense = (time.perf_counter() - t0) * 1000

    # CSR energy O(nnz)
    t0 = time.perf_counter()
    for _ in range(iterations):
        csr.compute_energy_csr(x)
    t_csr = (time.perf_counter() - t0) * 1000

    return t_dense, t_csr


def benchmark_lut(iterations: int = 100000) -> Tuple[float, float]:
    """Benchmark LUT asin vs math.asin."""
    rng = random.Random(42)
    values = [rng.random() for _ in range(1000)]

    # math.asin
    t0 = time.perf_counter()
    for _ in range(iterations // 1000):
        for v in values:
            math.asin(v)
    t_math = (time.perf_counter() - t0) * 1000

    # LUT fast_asin
    t0 = time.perf_counter()
    for _ in range(iterations // 1000):
        for v in values:
            fast_asin(v)
    t_lut = (time.perf_counter() - t0) * 1000

    return t_math, t_lut


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN BENCHMARK
# ═══════════════════════════════════════════════════════════════════════════════


def run_benchmark():
    """Run complete CSR SpMV benchmark suite."""
    print("=" * 78)
    print("  CSR SpMV BENCHMARK -- Invention 2 Performance Validation")
    print("=" * 78)
    print()

    problem_types = [
        ("MaxCut (sparse)", generate_maxcut, 0.1),
        ("Random QUBO (dense)", generate_random_qubo, 0.8),
        ("MIS (very sparse)", generate_mis, 0.03),
    ]

    sizes = [50, 100, 200, 500]

    for prob_name, gen_func, density in problem_types:
        print(f"\n{'-' * 78}")
        print(f"  {prob_name} (density ~ {density})")
        print(f"{'-' * 78}")
        print(f"  {'n':>6} | {'Gradient':>25} | {'FlipDelta':>25} | {'Energy':>25}")
        print(f"  {'':>6} | {'Dense    CSR    Speedup':>25} | "
              f"{'Dense    CSR    Speedup':>25} | "
              f"{'Dense    CSR    Speedup':>25}")
        print(f"  {'-' * 6}-+-{'-' * 25}-+-{'-' * 25}-+-{'-' * 25}")

        for n in sizes:
            Q = gen_func(n, density=density)
            csr = CSRQMatrix.from_dense(Q, n)
            csr.crystallize()

            rng = random.Random(42)
            x_int = [rng.randint(0, 1) for _ in range(n)]
            x_float = [float(v) for v in x_int]

            iters = max(10, 500 // n)

            t_dense_g, t_csr_g = benchmark_gradient(Q, n, csr, x_float, iters)
            t_dense_f, t_csr_f = benchmark_flip_delta(Q, n, csr, x_int, iters)
            t_dense_e, t_csr_e = benchmark_energy(Q, n, csr, x_int, iters)

            speedup_g = t_dense_g / max(t_csr_g, 0.001)
            speedup_f = t_dense_f / max(t_csr_f, 0.001)
            speedup_e = t_dense_e / max(t_csr_e, 0.001)

            print(f"  {n:>6} | {t_dense_g:>6.1f}ms {t_csr_g:>6.1f}ms {speedup_g:>5.1f}x | "
                  f"{t_dense_f:>6.1f}ms {t_csr_f:>6.1f}ms {speedup_f:>5.1f}x | "
                  f"{t_dense_e:>6.1f}ms {t_csr_e:>6.1f}ms {speedup_e:>5.1f}x")

        # CSR stats for largest size
        Q = gen_func(sizes[-1], density=density)
        csr = CSRQMatrix.from_dense(Q, sizes[-1])
        print(f"\n  CSR stats (n={sizes[-1]}): nnz={csr.nnz}, "
              f"sparsity={csr.sparsity():.3f}, "
              f"avg_degree={csr.nnz / sizes[-1]:.1f}")

    # LUT Benchmark
    print(f"\n{'-' * 78}")
    print(f"  LUT Acceleration (Invention 1)")
    print(f"{'-' * 78}")

    t_math, t_lut = benchmark_lut(100000)
    print(f"  math.asin: {t_math:.1f}ms for 100K calls")
    print(f"  fast_asin (LUT): {t_lut:.1f}ms for 100K calls")
    print(f"  Speedup: {t_math / max(t_lut, 0.001):.1f}x")

    # Amplitude selector benchmark
    print(f"\n{'-' * 78}")
    print(f"  Amplitude Variable Selector (Phase 3)")
    print(f"{'-' * 78}")

    for n in [100, 500, 1000]:
        selector = AmplitudeVariableSelector(n)
        rng = random.Random(42)
        deltas = [rng.gauss(0.0, 2.0) for _ in range(n)]

        t0 = time.perf_counter()
        for _ in range(100):
            selector.select_best_flip(deltas)
        t_sel = (time.perf_counter() - t0) * 1000

        print(f"  n={n:>5}: select_best_flip x 100 = {t_sel:.1f}ms "
              f"({t_sel / 100 * 1000:.0f}us per call)")

    # Precompute theta cache benchmark
    print(f"\n{'-' * 78}")
    print(f"  Theta Cache Precompute")
    print(f"{'-' * 78}")

    t0 = time.perf_counter()
    added = precompute_range(1, 1000)
    t_pre = (time.perf_counter() - t0) * 1000
    print(f"  Precomputed {added} theta values in {t_pre:.1f}ms")

    print(f"\n{'=' * 78}")
    print(f"  BENCHMARK COMPLETE")
    print(f"{'=' * 78}")


if __name__ == "__main__":
    run_benchmark()
