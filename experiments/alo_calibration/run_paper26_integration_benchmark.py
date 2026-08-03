# -*- coding: utf-8 -*-
"""
Paper #26 Integration Benchmark — EnhancedALO with Curvature-Guided Refinement

═══════════════════════════════════════════════════════════════════════════════
 Pipeline Protocol Step 5: EXPERIMENTS
═══════════════════════════════════════════════════════════════════════════════

Compares EnhancedALO (baseline: curvature_guided=False) vs
EnhancedALO+Paper26 (curvature_guided=True) on:
  - Random QUBO n=20 (×20 seeds)
  - MaxCut n=50 (×10 seeds)
  - MIS n=30 (×10 seeds)

Measures:
  - Energy improvement (%)
  - Time overhead (%)
  - Certification P distribution

Output: JSON results file.

Usage:
    python experiments/alo_calibration/run_paper26_integration_benchmark.py
"""

import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from core.alo_enhanced import (
    EnhancedAmplitudeLandscape,
    EnhancedLandscapeConfig,
)
from core.amplitude_certifier import AmplitudeCertifier


def generate_random_qubo(n: int, seed: int) -> List[List[float]]:
    """Generate random symmetric QUBO matrix."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            val = rng.uniform(-5, 5)
            Q[i][j] = val
            Q[j][i] = val
    return Q


def generate_maxcut_qubo(n: int, edge_prob: float, seed: int) -> List[List[float]]:
    """Generate MaxCut QUBO: Q[i][j] = -w for edge (i,j), Q[i][i] = Σ_j w_ij."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < edge_prob:
                w = rng.uniform(0.5, 2.0)
                Q[i][j] -= w
                Q[j][i] -= w
                Q[i][i] += w
                Q[j][j] += w
    return Q


def generate_mis_qubo(n: int, edge_prob: float, seed: int, penalty: float = 10.0) -> List[List[float]]:
    """Generate MIS QUBO: min -Σ_i x_i + penalty * Σ_{(i,j)∈E} x_i x_j."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -1.0  # Linear term: maximize selected vertices
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < edge_prob:
                Q[i][j] += penalty / 2
                Q[j][i] += penalty / 2
    return Q


def run_single_comparison(Q: List[List[float]], n: int, n_starts: int = 3) -> Dict[str, Any]:
    """Run baseline vs Paper #26 comparison."""
    # Baseline: curvature_guided=False
    config_off = EnhancedLandscapeConfig(
        curvature_guided=False,
        n_starts=n_starts,
        parallel=False,
    )
    landscape_off = EnhancedAmplitudeLandscape(Q, n, config_off)
    t0 = time.perf_counter()
    result_off = landscape_off.solve()
    time_off = (time.perf_counter() - t0) * 1000

    # Paper #26: curvature_guided=True
    config_on = EnhancedLandscapeConfig(
        curvature_guided=True,
        n_starts=n_starts,
        parallel=False,
    )
    landscape_on = EnhancedAmplitudeLandscape(Q, n, config_on)
    t0 = time.perf_counter()
    result_on = landscape_on.solve()
    time_on = (time.perf_counter() - t0) * 1000

    # Certify both solutions
    certifier = AmplitudeCertifier()
    cert_off = certifier.certify(result_off.solution, result_off.energy, n)
    cert_on = certifier.certify(result_on.solution, result_on.energy, n)

    # Compute improvement
    if result_off.energy != 0:
        energy_improvement_pct = ((result_off.energy - result_on.energy)
                                  / abs(result_off.energy)) * 100
    else:
        energy_improvement_pct = 0.0

    time_overhead_pct = ((time_on - time_off) / max(time_off, 0.001)) * 100

    return {
        "baseline_energy": result_off.energy,
        "paper26_energy": result_on.energy,
        "energy_improvement_pct": round(energy_improvement_pct, 4),
        "baseline_time_ms": round(time_off, 3),
        "paper26_time_ms": round(time_on, 3),
        "time_overhead_pct": round(time_overhead_pct, 2),
        "baseline_cert_P": cert_off.amplitude,
        "paper26_cert_P": cert_on.amplitude,
        "baseline_cert_regime": cert_off.regime,
        "paper26_cert_regime": cert_on.regime,
        "baseline_cert_confidence": cert_off.confidence,
        "paper26_cert_confidence": cert_on.confidence,
    }


def run_benchmark_suite():
    """Run the full benchmark suite."""
    print("=" * 70)
    print(" Paper #26 Integration Benchmark: EnhancedALO Curvature-Guided")
    print("=" * 70)
    print()

    results = {
        "benchmark": "Paper #26 Integration",
        "date": time.strftime("%Y-%m-%d"),
        "methodology": "EnhancedALO baseline (curvature_guided=False) vs Paper #26 (True)",
        "random_qubo_n20": [],
        "maxcut_n50": [],
        "mis_n30": [],
        "summary": {},
    }

    # ── Random QUBO n=20 ──
    print("[1/3] Random QUBO n=20 (x20 seeds)...")
    for seed in range(20):
        Q = generate_random_qubo(20, seed)
        comparison = run_single_comparison(Q, 20, n_starts=3)
        results["random_qubo_n20"].append({"seed": seed, **comparison})
        if seed % 5 == 0:
            print(f"  seed={seed}: baseline={comparison['baseline_energy']:.2f}, "
                  f"paper26={comparison['paper26_energy']:.2f}, "
                  f"improvement={comparison['energy_improvement_pct']:.2f}%")

    # ── MaxCut n=50 ──
    print("\n[2/3] MaxCut n=50 (x10 seeds)...")
    for seed in range(10):
        Q = generate_maxcut_qubo(50, edge_prob=0.3, seed=seed * 7)
        comparison = run_single_comparison(Q, 50, n_starts=3)
        results["maxcut_n50"].append({"seed": seed, **comparison})
        print(f"  seed={seed}: baseline={comparison['baseline_energy']:.2f}, "
              f"paper26={comparison['paper26_energy']:.2f}, "
              f"improvement={comparison['energy_improvement_pct']:.2f}%")

    # ── MIS n=30 ──
    print("\n[3/3] MIS n=30 (x10 seeds)...")
    for seed in range(10):
        Q = generate_mis_qubo(30, edge_prob=0.15, seed=seed * 13)
        comparison = run_single_comparison(Q, 30, n_starts=3)
        results["mis_n30"].append({"seed": seed, **comparison})
        print(f"  seed={seed}: baseline={comparison['baseline_energy']:.2f}, "
              f"paper26={comparison['paper26_energy']:.2f}, "
              f"improvement={comparison['energy_improvement_pct']:.2f}%")

    # ── Summary Statistics ──
    def compute_stats(data, key):
        values = [d[key] for d in data]
        n = len(values)
        mean = sum(values) / n
        variance = sum((v - mean) ** 2 for v in values) / max(n - 1, 1)
        std = math.sqrt(variance)
        return {"mean": round(mean, 4), "std": round(std, 4),
                "min": round(min(values), 4), "max": round(max(values), 4)}

    results["summary"] = {
        "random_qubo_n20": {
            "energy_improvement": compute_stats(results["random_qubo_n20"], "energy_improvement_pct"),
            "time_overhead": compute_stats(results["random_qubo_n20"], "time_overhead_pct"),
        },
        "maxcut_n50": {
            "energy_improvement": compute_stats(results["maxcut_n50"], "energy_improvement_pct"),
            "time_overhead": compute_stats(results["maxcut_n50"], "time_overhead_pct"),
        },
        "mis_n30": {
            "energy_improvement": compute_stats(results["mis_n30"], "energy_improvement_pct"),
            "time_overhead": compute_stats(results["mis_n30"], "time_overhead_pct"),
        },
    }

    # ── Print Summary ──
    print("\n" + "=" * 70)
    print(" SUMMARY")
    print("=" * 70)
    for problem in ["random_qubo_n20", "maxcut_n50", "mis_n30"]:
        s = results["summary"][problem]
        print(f"\n  {problem}:")
        print(f"    Energy improvement: {s['energy_improvement']['mean']:.2f}% "
              f"± {s['energy_improvement']['std']:.2f}%")
        print(f"    Time overhead:      {s['time_overhead']['mean']:.2f}% "
              f"± {s['time_overhead']['std']:.2f}%")

    # ── Save Results ──
    output_dir = Path(_project_root) / "experiments" / "alo_calibration" / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"paper26_integration_{time.strftime('%Y%m%d')}.json"

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\n  Results saved to: {output_file}")
    print("=" * 70)

    return results


if __name__ == "__main__":
    run_benchmark_suite()
