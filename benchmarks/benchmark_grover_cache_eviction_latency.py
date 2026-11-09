# -*- coding: utf-8 -*-
"""
Real eviction-latency benchmark for core.aqinn_transformer.PagedGroverCache.

Motivation (2026-08-04): docs/reports/AQUA_DOCTORAL_DISSERTATION_2026.md claims
"at sequence length 16K, PagedGroverCache demonstrates a 497x eviction speedup
vs standard methods (0.02ms vs 9.94ms)". No benchmark in the repo produced
this number -- tests/unit/test_grover_cache_eviction.py (the file that would
plausibly hold it) is empty. This script measures the real number, comparing
the actual block-paged eviction (core/aqinn_transformer.py::PagedGroverCache.
evict_low_amplitude_blocks(), O(n_blocks) scan + O(1) free-list return per
evicted block) against a "standard method" baseline: a flat, unblocked
list of per-token records filtered one entry at a time -- the same pattern
already used elsewhere in this codebase for an unblocked cache
(ABSOLUTE_COLAB/core/aqua_lm_trainer.py::AQUALMTrainer.trigger_grover_eviction()),
representing what a cache without the block/free-list design would naturally do.

Run: python benchmarks/benchmark_grover_cache_eviction_latency.py
"""
import sys
import os
import time
import statistics

import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.aqinn_transformer import PagedGroverCache

SEQ_LEN = 16384
D_MODEL = 64
PAGE_SIZE = 16
THRESHOLD = 1e-4
REPS = 20


def _make_amplitudes(n: int) -> torch.Tensor:
    """Half the tokens below threshold (evictable), half above -- fixed seed
    for reproducibility across runs."""
    g = torch.Generator().manual_seed(42)
    amps = torch.rand(n, generator=g) * 0.5
    amps[: n // 2] *= 1e-5  # push half well below THRESHOLD
    return amps


def bench_paged_grover_cache() -> list:
    """Real PagedGroverCache.evict_low_amplitude_blocks() timing."""
    times = []
    for _ in range(REPS):
        cache = PagedGroverCache(max_tokens=SEQ_LEN, d_model=D_MODEL, page_size=PAGE_SIZE)
        keys = torch.randn(SEQ_LEN, D_MODEL)
        values = torch.randn(SEQ_LEN, D_MODEL)
        amps = _make_amplitudes(SEQ_LEN)
        cache.insert(keys, values, amps)

        t0 = time.perf_counter()
        cache.evict_low_amplitude_blocks(threshold=THRESHOLD)
        times.append((time.perf_counter() - t0) * 1000)
    return times


def bench_naive_unblocked(n_records: int = SEQ_LEN) -> list:
    """'Standard method' baseline: flat list of per-token dict records,
    filtered one entry at a time -- same shape as AQUALMTrainer.
    trigger_grover_eviction()'s real, already-shipped unblocked pattern."""
    times = []
    amps = _make_amplitudes(n_records).tolist()
    for _ in range(REPS):
        hot_cache = [{"id": i, "amplitude": a} for i, a in enumerate(amps)]

        t0 = time.perf_counter()
        crystallized = []
        for item in hot_cache:
            if item["amplitude"] >= THRESHOLD:
                crystallized.append(item)
        times.append((time.perf_counter() - t0) * 1000)
    return times


def run_benchmark():
    print("=" * 70)
    print(" REAL eviction-latency benchmark: PagedGroverCache vs unblocked list")
    print(f" seq_len={SEQ_LEN}, d_model={D_MODEL}, page_size={PAGE_SIZE}, reps={REPS}")
    print("=" * 70)

    paged_times = bench_paged_grover_cache()
    naive_times = bench_naive_unblocked()

    paged_median = statistics.median(paged_times)
    naive_median = statistics.median(naive_times)
    speedup = naive_median / paged_median if paged_median > 0 else float("inf")

    print(f"\n  PagedGroverCache.evict_low_amplitude_blocks():")
    print(f"    median={paged_median:.4f}ms  min={min(paged_times):.4f}ms  max={max(paged_times):.4f}ms")
    print(f"\n  Naive unblocked list filter (AQUALMTrainer-style):")
    print(f"    median={naive_median:.4f}ms  min={min(naive_times):.4f}ms  max={max(naive_times):.4f}ms")
    print(f"\n  REAL measured speedup: {speedup:.2f}x")
    print(f"  (previously documented, unverified claim: 497x / 0.02ms vs 9.94ms)")
    print("=" * 70)
    return {
        "paged_median_ms": paged_median, "naive_median_ms": naive_median,
        "speedup": speedup, "seq_len": SEQ_LEN,
    }


if __name__ == "__main__":
    run_benchmark()
