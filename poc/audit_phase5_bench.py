"""
Audit Phase 5 benchmark (2026-07-26) — fresh O(1) + throughput measurements.

POC audit artifact (Iron Rule 5). Measures the canonical _amplitude cascade
from api/routes/_engine_shared.py with time.perf_counter (not time.time).
"""
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.routes._engine_shared import _amplitude


def bench(qubits: int, calls: int = 2000) -> tuple[float, str]:
    """Return (median_us_per_call, engine_label)."""
    # Warm-up (engine init, caches)
    _, _, _, label = _amplitude(qubits, 1.0)
    times = []
    for _ in range(calls):
        t0 = time.perf_counter_ns()
        _amplitude(qubits, 1.0)
        t1 = time.perf_counter_ns()
        times.append(t1 - t0)
    return statistics.median(times) / 1000.0, label


def main() -> int:
    cases = [
        ("Regime I  (exact)     N=50", 50),
        ("Boundary  (rust max)  N=106", 106),
        ("Boundary  (asympt)    N=107", 107),
        ("Regime II (asympt)    N=1023", 1023),
        ("Regime III(wasm/log)  N=100_000", 100_000),
        ("Event hor.(unlimited) N=10**19", 10**19),
    ]
    results = []
    print(f"{'case':38} {'median_us':>10} {'engine':>28}")
    for name, n in cases:
        us, label = bench(n)
        results.append((name, n, us, label))
        print(f"{name:38} {us:10.2f} {label:>28}")

    # O(1) invariant: max/min median ratio across regimes
    meds = [r[2] for r in results]
    ratio = max(meds) / min(meds) if min(meds) > 0 else float("inf")
    print(f"\nO(1) spread (max/min median): {ratio:.2f}x")

    # Throughput for the rust_native path
    rust_us = results[0][2]
    if rust_us > 0:
        print(f"rust_native single-call throughput: {1e6 / rust_us:,.0f} ops/sec")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main() or 0)
