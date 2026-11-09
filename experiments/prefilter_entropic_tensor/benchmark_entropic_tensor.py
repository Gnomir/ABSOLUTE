# -*- coding: utf-8 -*-
"""
Real, live throughput measurement of core/entropic_tensor_prefilter.py
(K-249/K-250/K-251 follow-up, 11.09.2026, audit/findings/K.md).

Partner's prototype claimed "146,395 3D-eval/sec" for this stage -- same
NotebookLM origin as K-250/K-251's numbers, no Rust toolchain, no real
measured CPU number. This script runs the REAL vectorized Python+numpy
implementation on REAL hardware and reports whatever comes out.

Run: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m experiments.prefilter_entropic_tensor.benchmark_entropic_tensor
"""
import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root: run as file or -m

from core.entropic_tensor_prefilter import calculate_3d_score, delta_g_kcal_mol


def _cpu_label() -> str:
    try:
        return platform.processor() or platform.machine()
    except Exception:
        return "unknown"


def _make_synthetic_descriptors(n: int, seed: int = 42):
    """Realistic-ish drug-like descriptor ranges (Ro5-compliant-ish
    ballpark): rotatable bonds 0-12, ring heavy atoms up to ~total,
    molecular volume vs. a fixed target pocket volume."""
    rng = np.random.default_rng(seed)
    rotatable_bonds = rng.integers(0, 12, size=n)
    total_heavy_atoms = rng.integers(15, 45, size=n)
    ring_heavy_atoms = np.minimum(
        rng.integers(0, 20, size=n), total_heavy_atoms,
    )
    molecular_volume = rng.normal(280.0, 60.0, size=n).clip(50.0, None)
    target_pocket_volume = np.full(n, 250.0)
    return rotatable_bonds, ring_heavy_atoms, total_heavy_atoms, molecular_volume, target_pocket_volume


def run_benchmark(n_records: int, repeats: int, base_p: float = 0.95) -> None:
    rot, ring, total, mol_vol, pocket_vol = _make_synthetic_descriptors(n_records)

    # Warmup
    calculate_3d_score(base_p, rot, ring, total, mol_vol, pocket_vol)

    start = time.perf_counter()
    for _ in range(repeats):
        scores = calculate_3d_score(base_p, rot, ring, total, mol_vol, pocket_vol)
        dg = delta_g_kcal_mol(scores)
    elapsed = time.perf_counter() - start

    total_evals = n_records * repeats
    throughput = total_evals / elapsed

    print(f"  Records/call: {n_records:,}")
    print(f"  Repeats:      {repeats}")
    print(f"  Total 3D-evaluations: {total_evals:,}")
    print(f"  Wall time:    {elapsed*1000:.2f} ms")
    print(f"  Throughput:   {throughput:,.0f} 3D-evaluations/sec")
    print(f"  Score range (last call): [{scores.min():.4f}, {scores.max():.4f}]")
    print(f"  Delta_G range (last call, kcal/mol): [{dg.min():.2f}, {dg.max():.2f}]")
    print()


if __name__ == "__main__":
    print("=" * 70)
    print("Analytical 3D Entropic Tensor Engine — REAL throughput measurement")
    print(f"CPU: {_cpu_label()}  |  Python: {platform.python_version()}  |  "
          f"numpy: {np.__version__}")
    print("=" * 70)
    print()

    for n_records, repeats in [(10_000, 500), (100_000, 100), (1_000_000, 20)]:
        print(f"--- Batch size: {n_records:,} records ---")
        run_benchmark(n_records, repeats)
