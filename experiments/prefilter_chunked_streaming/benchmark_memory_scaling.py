"""
K-264 (12.09.2026, audit/findings/K.md): real measurement of whether
run_prefilter_job's chunked rewrite actually keeps peak memory bounded as
input size grows, instead of scaling linearly with total_input the way
the pre-K-264 implementation did (one numpy array + one descriptor_cache
dict entry per candidate, held for the whole job).

Methodology: build real candidate lists at increasing sizes by repeating
the real Tox21 dataset (already used for K-256/K-258's benchmarks) with
per-row id suffixes to keep them distinct, run the real
run_prefilter_job() cascade (DB writes mocked, cascade logic untouched),
and measure PEAK memory via tracemalloc across the whole call. If the
chunked rewrite works, peak memory at 10x input should be far less than
10x peak memory at 1x input (bounded by _CHUNK_SIZE + top_k, not
total_input).
"""
from __future__ import annotations

import asyncio
import csv
import sys
import tracemalloc
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root: run as file or -m

_TOX21_CSV = Path(__file__).resolve().parents[2] / "ABSOLUTE_COLAB" / "data" / "tox21" / "tox21.csv"


def _load_real_smiles() -> list:
    smiles = []
    with open(_TOX21_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            smi = (row.get("smiles") or "").strip()
            if smi:
                smiles.append(smi)
    return smiles


async def _run_and_measure(candidates: list, chunk_size: int) -> tuple:
    from api.utils.prefilter_jobs import run_prefilter_job

    completed = {}

    async def _fake_mark_completed(jid, stats, results):
        completed["stats"] = stats
        completed["results"] = results

    tracemalloc.start()
    with patch("api.utils.prefilter_jobs.mark_running", AsyncMock()), \
         patch("api.utils.prefilter_jobs.mark_completed", _fake_mark_completed), \
         patch("api.utils.prefilter_jobs.mark_failed", AsyncMock()), \
         patch("api.utils.prefilter_jobs._CHUNK_SIZE", chunk_size):
        await run_prefilter_job(
            "bench-job", candidates, min_score=0.0, top_k=100,
            pharmacophore_dim_n=50.0, target_pocket_volume_angstrom3=250.0,
        )
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak, completed.get("stats", {})


async def main() -> None:
    real_smiles = _load_real_smiles()
    print(f"Real Tox21 dataset: {len(real_smiles)} unique compounds")

    # Warm-up (unmeasured): first call pays one-time RDKit/module import
    # cost inside the tracemalloc window, which would otherwise dwarf the
    # real per-chunk signal at small N and make the comparison misleading.
    warmup_candidates = [(f"warmup_{i:04d}", smi, 50.0) for i, smi in enumerate(real_smiles[:500])]
    await _run_and_measure(warmup_candidates, 5_000)
    print("(warm-up run complete, not counted below)\n")

    sizes = [7832, 39160, 78320]  # 1x, 5x, 10x (real SMILES repeated with distinct ids)
    chunk_size = 5_000
    results = []
    for n in sizes:
        reps = (n // len(real_smiles)) + 1
        pool = (real_smiles * reps)[:n]
        candidates = [(f"cmp_{i:08d}", smi, 50.0) for i, smi in enumerate(pool)]
        peak, stats = await _run_and_measure(candidates, chunk_size)
        results.append((n, peak))
        print(f"n={n:>7} candidates | chunk_size={chunk_size} | "
              f"peak_memory={peak / 1_048_576:.2f} MiB | "
              f"stage0={stats.get('stage0_survivors')} total_retained={stats.get('total_retained')}")

    n0, peak0 = results[0]
    n_last, peak_last = results[-1]
    scale_input = n_last / n0
    scale_memory = peak_last / peak0
    print(f"\nInput scaled {scale_input:.1f}x ({n0} -> {n_last}), "
          f"peak memory scaled {scale_memory:.2f}x ({peak0/1_048_576:.2f} -> {peak_last/1_048_576:.2f} MiB)")
    print("Bounded-memory claim holds if memory scaling is far below input scaling."
          if scale_memory < scale_input * 0.5 else
          "WARNING: memory scaling is close to or exceeds input scaling -- claim NOT supported, investigate.")


if __name__ == "__main__":
    asyncio.run(main())
