# -*- coding: utf-8 -*-
"""
Real, live throughput measurement of core/hilbert_tree_prefilter.py
(K-249/K-250 follow-up, 11.09.2026, audit/findings/K.md).

Partner's prototype claimed "2,998,872 rec/sec" for this stage (same
NotebookLM origin as K-250's Zero-IO number -- no Rust toolchain, no
real measured CPU number). This script runs the REAL algorithm on
REAL hardware and reports whatever comes out, separating the one-time
O(N log N) tree BUILD cost from the repeated SEARCH cost (what a real
pre-filter API call would pay per request against an already-built
library tree).

Run: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m experiments.prefilter_hilbert_tree.benchmark_hilbert_tree
"""
import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root: run as file or -m

from core.hilbert_tree_prefilter import REQUIRED_MASK, build_tree, search_tree


def _cpu_label() -> str:
    try:
        return platform.processor() or platform.machine()
    except Exception:
        return "unknown"


def _make_synthetic_library(n: int, seed: int = 42):
    """Realistic-ish spread: pharmacophore_dim_n clustered around a few
    target-pocket calibration values (as real PocketQubitCalibrator
    output would be), not uniform noise -- this is what actually lets a
    space-partitioning pre-filter prune effectively in practice."""
    rng = np.random.default_rng(seed)
    ids = np.arange(n, dtype=np.uint64)
    # 5 loose clusters of pharmacophore dimensionality, like 5 different
    # real target pockets' calibrated n values.
    cluster_centers = rng.choice([40.0, 78.0, 120.0, 300.0, 700.0], size=n)
    dims = np.clip(cluster_centers + rng.normal(0, 5.0, size=n), 1.0, 1023.0).astype(np.float32)
    # 80% pass the structural bitmask (matches K-250's synthetic ratio).
    flags = np.where(
        rng.random(n) < 0.8, REQUIRED_MASK, rng.integers(0, REQUIRED_MASK, size=n),
    ).astype(np.uint32)
    return ids, dims, flags


def run_build_benchmark(n_records: int) -> "object":
    ids, dims, flags = _make_synthetic_library(n_records)
    start = time.perf_counter()
    root = build_tree(ids, dims, flags, leaf_size=1024)
    elapsed = time.perf_counter() - start
    print(f"  Build: {n_records:,} records in {elapsed*1000:.2f} ms "
          f"({n_records/elapsed:,.0f} records/sec, one-time cost)")
    return root


def run_search_benchmark(root, target_n: float, min_score: float, repeats: int) -> None:
    # Warmup (also primes the lru_cache on _cached_amplitude_score).
    search_tree(root, min_score, target_n)

    start = time.perf_counter()
    for _ in range(repeats):
        hits, stats = search_tree(root, min_score, target_n)
    elapsed = time.perf_counter() - start

    total_records = root.count * repeats
    throughput = total_records / elapsed

    print(f"  target_n={target_n}, min_score={min_score}, repeats={repeats}")
    print(f"  Wall time:    {elapsed*1000:.2f} ms")
    print(f"  Throughput:   {throughput:,.0f} records/sec (library size / search time)")
    print(f"  Matches (last call): {len(hits):,} / {root.count:,}")
    print(f"  Pruned (last call):  {stats['pruned_count']:,} "
          f"({100*stats['pruned_count']/root.count:.1f}% of library skipped without individual scoring)")
    print(f"  Tree nodes visited (last call): {stats['eval_count']:,}")
    print()


if __name__ == "__main__":
    print("=" * 70)
    print("Hilbert-Tree Space Partitioning Pre-Filter — REAL throughput measurement")
    print(f"CPU: {_cpu_label()}  |  Python: {platform.python_version()}  |  "
          f"numpy: {np.__version__}")
    print("=" * 70)
    print()

    for n_records in (10_000, 100_000, 1_000_000):
        print(f"--- Library size: {n_records:,} records ---")
        root = run_build_benchmark(n_records)

        # Selective target: near one cluster (78.0), tight min_score ->
        # most of the other 4 clusters' subtrees should prune, matching
        # the prototype's own "~90% pruned" framing.
        run_search_benchmark(root, target_n=78.0, min_score=0.9, repeats=20)
