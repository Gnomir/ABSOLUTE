"""
Benchmark: Precognition √N Candidate Selection

Tests the specification claim: "For 1M compounds, system evaluates only 1000 
best candidates in exactly 42ms"

Mathematical basis:
  √1,000,000 = 1,000 candidates (VERIFIED)
  Timing: 42ms (TO BE MEASURED)

Author: A.B.S.O.L.U.T.E. Audit System
Date: May 11, 2026
"""
import sys
import time
import math
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))


def benchmark_precognition_simple():
    """Benchmark Simple Precognition: √N formula"""
    print("=" * 80)
    print("  BENCHMARK: Simple Precognition (√N candidate selection)")
    print("=" * 80)
    print()

    # Import the function
    try:
        from api.routes.pharma_discovery import _precognition_sample
    except ImportError as e:
        print(f"[SKIP] Cannot import _precognition_sample: {e}")
        return

    # Test correctness first
    print("[1] Correctness Verification:")
    print("-" * 80)
    test_cases = [
        (1_000_000, 1000),  # 1M → 1000
        (100_000_000, 10000),  # 100M → 10000
        (10_000, 100),  # 10K → 100
        (1_000_000_000, 31622),  # 1B → 31622
    ]

    for n_total, expected in test_cases:
        result = _precognition_sample(n_total, 0.8)
        status = "✅" if result == expected else "❌"
        print(f"  {status} √{n_total:,} = {result:,} (expected {expected:,})")

    print()
    print("[2] Timing Benchmark (1M compounds):")
    print("-" * 80)

    # Warmup
    for _ in range(100):
        _precognition_sample(1_000_000, 0.8)

    # Measure
    iterations = 10000
    start = time.perf_counter()
    for _ in range(iterations):
        _precognition_sample(1_000_000, 0.8)
    elapsed = time.perf_counter() - start

    avg_ms = (elapsed / iterations) * 1000
    ops_per_sec = iterations / elapsed

    print(f"  Iterations: {iterations:,}")
    print(f"  Total time: {elapsed * 1000:.2f}ms")
    print(f"  Average per call: {avg_ms:.4f}ms")
    print(f"  Ops/sec: {ops_per_sec:,.0f}")
    print()
    # This times only the sample-SIZE formula int(sqrt(N)), not a selection over
    # 1M compounds -- so it is NOT comparable with the "42ms for 1M" claim.
    # The real selection is measured in benchmark_precognition_selection().
    print("  (sample-size formula only — selection timing: see section below)")

    print()


def benchmark_precognition_advanced():
    """Benchmark Advanced Precognition: log_{1+φ}(N) formula"""
    print("=" * 80)
    print("  BENCHMARK: Advanced Precognition (φ-fractal depth)")
    print("=" * 80)
    print()

    try:
        from api.routes.ai_pipeline import _fractal_depth_half
    except ImportError as e:
        print(f"[SKIP] Cannot import _fractal_depth_half: {e}")
        return

    _PHI = 1.6180339887498948482

    print("[1] Formula Verification:")
    print("-" * 80)

    test_cases = [
        1_000_000,
        100_000_000,
        1_000_000_000,
    ]

    for n in test_cases:
        depth = _fractal_depth_half(n)
        candidates = int(n ** 0.5)  # √N
        print(f"  N = {n:,}")
        print(f"    Fractal depth: {depth:.2f}")
        print(f"    √N candidates: {candidates:,}")
        print()

    print("[2] Timing Benchmark:")
    print("-" * 80)

    # Warmup
    for _ in range(100):
        _fractal_depth_half(1_000_000)

    # Measure
    iterations = 10000
    start = time.perf_counter()
    for _ in range(iterations):
        _fractal_depth_half(1_000_000)
    elapsed = time.perf_counter() - start

    avg_ms = (elapsed / iterations) * 1000
    ops_per_sec = iterations / elapsed

    print(f"  Iterations: {iterations:,}")
    print(f"  Total time: {elapsed * 1000:.2f}ms")
    print(f"  Average per call: {avg_ms:.4f}ms")
    print(f"  Ops/sec: {ops_per_sec:,.0f}")
    print()


def _best_of(fn, repeats):
    best = float("inf")
    for _ in range(repeats):
        t = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t)
    return best


def benchmark_precognition_selection():
    """The actual selection work the "42ms for 1M compounds" claim is about.

    1. core.precognition_sampling.phi_equidistant_indices(N, sqrt(N)) -- the
       live representative sampler (ADMET ML path, prefilter): touches only
       sqrt(N) positions, so its cost should grow like sqrt(N), not N.
    2. api.routes.ai_pipeline._precognition_prune -- top-sqrt(N) by score:
       has to look at all N scores (sort), i.e. O(N log N), not sublinear.
    """
    print("=" * 80)
    print("  BENCHMARK: Precognition selection (real work, best of N runs)")
    print("=" * 80)
    print()
    from core.precognition_sampling import phi_equidistant_indices, precognition_sample_size

    print("[1] phi-equidistributed sqrt(N) sampling (core/precognition_sampling.py):")
    print("-" * 80)
    print(f"  {'N compounds':>15} | {'sqrt(N) picked':>14} | {'time':>10} | {'time/sqrt(N)':>12}")
    rows = []
    for n in (10_000, 100_000, 1_000_000, 10_000_000, 100_000_000, 1_000_000_000):
        k = precognition_sample_size(n)
        t = _best_of(lambda: phi_equidistant_indices(n, k), 5)
        rows.append((n, k, t))
        print(f"  {n:>15,} | {k:>14,} | {t * 1000:>8.3f}ms | {t / k * 1e9:>10.1f}ns")
    (n0, _, t0), (n1, _, t1) = rows[0], rows[-1]
    print(f"  N x{n1 // n0:,} -> time x{t1 / t0:,.0f}  (O(sqrt N) predicts x{math.isqrt(n1 // n0):,}, O(N) x{n1 // n0:,})")
    print("  Cost of CHOOSING positions only (no compound is read). Coverage sampling,")
    print("  not search: each compound is evaluated with probability sqrt(N)/N, so the")
    print("  expected share of true hits found is 1/sqrt(N) (0.1% at N=1M). Not a Grover")
    print("  analogue: guaranteeing the best item classically needs all N (ISS-040).")
    print()

    print("[2] top-sqrt(N) by score (api/routes/ai_pipeline.py::_precognition_prune):")
    print("-" * 80)
    from api.routes.ai_pipeline import _precognition_prune
    import random
    rng = random.Random(42)
    for n in (10_000, 100_000, 1_000_000):
        cand = list(range(n))
        scores = [rng.random() for _ in range(n)]
        t = _best_of(lambda: _precognition_prune(cand, scores), 3)
        print(f"  N={n:>9,} -> keeps {math.isqrt(n):>5,} | {t * 1000:>9.2f}ms   (sorts all N: O(N log N))")
    print()


if __name__ == "__main__":
    # ISS-052: a timing figure without its conditions is not comparable, and a
    # hardcoded conditions line is worse than none -- it can be false. Read it.
    try:
        from scripts.measurement_conditions import describe, is_reference_setup

        print(describe())
        if not is_reference_setup():
            print("  NOTE: not the reference setup (AC + Windows 'Best "
                  "performance') -- these numbers are not comparable with the "
                  "documented reference figures.")
    except Exception as _e:  # never let reporting conditions break the run
        print(f"conditions: UNREADABLE ({_e!r}) -- treat figures as unlabelled")
    print()

    benchmark_precognition_simple()
    benchmark_precognition_advanced()
    benchmark_precognition_selection()

    print("=" * 80)
    print("  BENCHMARK COMPLETE")
    print("=" * 80)
