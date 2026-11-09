# -*- coding: utf-8 -*-
"""
Real, live throughput measurement of core/zero_io_prefilter.py's
scan_binary_slice() (K-249 follow-up, 11.09.2026, audit/findings/K.md).

Closes the metrics question raised about the partner's prototype design
spec (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md, src/zero_io.rs):
claimed "419,000+ rec/sec", later revised to "1.333 млн/сек" -- both
figures explained as having come from NotebookLM, which has no Rust
toolchain and cannot produce a real measured CPU number. This script
runs the REAL Python+numpy implementation on REAL hardware and reports
whatever number actually comes out -- no claim is trusted until this
script (or its Rust successor, if this proves to be an actual
bottleneck) has printed it.

Run: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe experiments/prefilter_zero_io/benchmark_zero_io.py
"""
import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root: run as file or -m

from core.zero_io_prefilter import pack_records, scan_binary_slice


def _cpu_label() -> str:
    try:
        return platform.processor() or platform.machine()
    except Exception:
        return "unknown"


def _make_synthetic_buffer(n: int, valid_fraction: float = 0.8) -> bytes:
    rng = np.random.default_rng(42)
    ids = np.arange(n, dtype=np.uint64)
    dims = np.full(n, 78.0, dtype=np.float32)
    n_valid = int(n * valid_fraction)
    flags = np.zeros(n, dtype=np.uint32)
    flags[:n_valid] = 0b01111
    flags[n_valid:] = rng.integers(0, 0b01111, size=n - n_valid, dtype=np.uint32)
    rng.shuffle(flags)
    return pack_records(ids, dims, flags)


def run_benchmark(n_records: int, repeats: int) -> None:
    buffer = _make_synthetic_buffer(n_records)

    # Warmup (matches core/native_extension/benchmark_native.py's own
    # convention -- first-call JIT/cache effects excluded from the timed loop).
    scan_binary_slice(buffer, min_score=0.5, score_p=1.0)

    start = time.perf_counter()
    for _ in range(repeats):
        result = scan_binary_slice(buffer, min_score=0.5, score_p=1.0)
    elapsed = time.perf_counter() - start

    total_records = n_records * repeats
    throughput = total_records / elapsed

    print(f"  Records/call: {n_records:,}")
    print(f"  Repeats:      {repeats}")
    print(f"  Total records scanned: {total_records:,}")
    print(f"  Wall time:    {elapsed*1000:.2f} ms")
    print(f"  Throughput:   {throughput:,.0f} records/sec")
    print(f"  Retained (last call): {len(result):,} / {n_records:,}")
    print()


if __name__ == "__main__":
    print("=" * 70)
    print("Zero-IO Binary Pre-Filter Engine — REAL throughput measurement")
    print(f"CPU: {_cpu_label()}  |  Python: {platform.python_version()}  |  "
          f"numpy: {np.__version__}")
    print("=" * 70)
    print()

    for n_records, repeats in [(10_000, 200), (100_000, 50), (1_000_000, 10)]:
        print(f"--- Batch size: {n_records:,} records ---")
        run_benchmark(n_records, repeats)
