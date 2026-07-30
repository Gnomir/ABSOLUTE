# -*- coding: utf-8 -*-
"""
AmplitudeBooster Experiment — OmegaSolver vs AmplitudeBooster+Omega
═══════════════════════════════════════════════════════════════════════════════

Step 5 of Pipeline Protocol: порівняння базового OmegaSolver з AmplitudeBooster+Omega
на задачах n=20, n=50 (random QUBO, MaxCut QUBO).

Метрики:
  - Energy (менше = краще)
  - Amplitude P (Технологія 2: вищий = ближче до глобального)
  - Escaped local minima (скільки разів Booster покращив рішення)
  - Elapsed time (ms)

Author: ORACLE — Pipeline Protocol Step 5
Date: 2026-07-27
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import json
import time
import random
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Tuple, cast

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.omega_solver import OmegaSolver, OmegaConfig
from core.amplitude_booster import AmplitudeBooster, BoosterConfig
from core.qubo_ops import compute_energy

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM GENERATORS
# ══════════════════════════════════════════════════════════════════════════════

QMatrix = List[List[float]]
Edge = Tuple[int, int, float]


def generate_random_qubo(n: int, seed: int = 42) -> QMatrix:
    """Generate a dense random QUBO matrix."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            val = rng.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    return Q


def generate_maxcut_qubo(n: int, edge_prob: float = 0.5, seed: int = 42) -> QMatrix:
    """Generate MaxCut QUBO: Q_ij = -w_ij for edges, Q_ii = sum of incident weights."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < edge_prob:
                w = rng.uniform(0.5, 2.0)
                Q[i][j] = -w
                Q[j][i] = -w
                Q[i][i] += w
                Q[j][j] += w
    return Q


def edges_from_qubo(Q: QMatrix, n: int) -> List[Edge]:
    """Derive edge list from QUBO off-diagonal."""
    return [(i, j, Q[i][j]) for i in range(n)
            for j in range(i + 1, n) if Q[i][j] != 0.0]


# ══════════════════════════════════════════════════════════════════════════════
# SOLVER WRAPPERS
# ══════════════════════════════════════════════════════════════════════════════

def solve_omega(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """OmegaSolver — 6-phase, manifold-guided (baseline)."""
    solver = OmegaSolver()
    config = OmegaConfig(greedy_restarts=5, refinement_passes=50, manifold_passes=20)
    t0 = time.perf_counter()
    result = solver.solve_qubo(Q, n, config)
    elapsed = (time.perf_counter() - t0) * 1000
    return {"solver": "OmegaSolver", "energy": result.energy,
            "amplitude": result.amplitude, "elapsed_ms": elapsed,
            "solution": list(result.solution)}


def solve_boosted_omega(Q: QMatrix, n: int, edges: List[Edge]) -> Dict[str, Any]:
    """AmplitudeBooster + OmegaSolver — двотехнологічний підсилювач."""
    booster = AmplitudeBooster(BoosterConfig(
        max_restarts=15,
        p_stop=0.95,
        sample_size=50,
        seed=42,
    ))
    t0 = time.perf_counter()
    result = booster.boost(solve_omega, Q, n, edges)
    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "solver": "AmplitudeBooster+Omega",
        "energy": result.energy,
        "amplitude": result.amplitude,
        "certification_P": result.certification_P,
        "restarts_used": result.restarts_used,
        "escaped_local_minima": result.escaped_local_minima,
        "elapsed_ms": elapsed,
        "solution": result.solution,
        "inner_solver": result.inner_solver,
    }


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_experiment():
    """Run the comparison experiment: OmegaSolver vs AmplitudeBooster+Omega."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    problems = [
        ("random_qubo_n20_s1", 20, lambda: generate_random_qubo(20, seed=101)),
        ("random_qubo_n20_s2", 20, lambda: generate_random_qubo(20, seed=202)),
        ("random_qubo_n20_s3", 20, lambda: generate_random_qubo(20, seed=303)),
        ("maxcut_n20_s1", 20, lambda: generate_maxcut_qubo(20, 0.5, seed=101)),
        ("maxcut_n20_s2", 20, lambda: generate_maxcut_qubo(20, 0.5, seed=202)),
        ("random_qubo_n50_s1", 50, lambda: generate_random_qubo(50, seed=101)),
        ("random_qubo_n50_s2", 50, lambda: generate_random_qubo(50, seed=202)),
        ("maxcut_n50_s1", 50, lambda: generate_maxcut_qubo(50, 0.5, seed=101)),
        ("maxcut_n50_s2", 50, lambda: generate_maxcut_qubo(50, 0.5, seed=202)),
    ]

    results: Dict[str, Any] = {
        "experiment": "AmplitudeBooster_vs_OmegaSolver",
        "timestamp": timestamp,
        "description": "Comparison: baseline OmegaSolver vs AmplitudeBooster+Omega (two Grover technologies)",
        "problems": [],
    }

    print("=" * 100)
    print("  A.B.S.O.L.U.T.E. — AmplitudeBooster EXPERIMENT")
    print("  OmegaSolver (baseline) vs AmplitudeBooster+Omega (boosted)")
    print(f"  {len(problems)} problems")
    print("=" * 100)
    print()

    wins_booster = 0
    wins_baseline = 0
    ties = 0

    for prob_name, n_vars, gen_fn in problems:
        Q = gen_fn()
        n = n_vars
        edges = edges_from_qubo(Q, n)

        print(f"  [{prob_name}] n={n}")

        # Baseline: OmegaSolver
        try:
            r_base = solve_omega(Q, n, edges)
            e_base = r_base["energy"]
            t_base = r_base["elapsed_ms"]
            print(f"    OmegaSolver:             E={e_base:>12.6f}  "
                  f"P={r_base['amplitude']:.6f}  {t_base:>8.1f}ms")
        except Exception as e:
            print(f"    OmegaSolver:             ERROR: {e}")
            r_base = {"energy": float("inf"), "elapsed_ms": 0, "amplitude": 0, "solution": []}
            e_base = float("inf")
            t_base = 0.0

        # Boosted: AmplitudeBooster + Omega
        try:
            r_boost = solve_boosted_omega(Q, n, edges)
            e_boost = r_boost["energy"]
            t_boost = r_boost["elapsed_ms"]
            restarts = r_boost["restarts_used"]
            escaped = r_boost["escaped_local_minima"]
            cert_P = r_boost["certification_P"]
            print(f"    AmplitudeBooster+Omega:  E={e_boost:>12.6f}  "
                  f"P={cert_P:.6f}  {t_boost:>8.1f}ms  "
                  f"(restarts={restarts}, escaped={escaped})")
        except Exception as e:
            print(f"    AmplitudeBooster+Omega:  ERROR: {e}")
            r_boost = {"energy": float("inf"), "elapsed_ms": 0, "certification_P": 0,
                       "restarts_used": 0, "escaped_local_minima": 0, "solution": []}
            e_boost = float("inf")
            t_boost = 0.0

        # Comparison
        e_tol = 1e-6
        if e_boost < e_base - e_tol:
            verdict = "BOOSTER WINS"
            wins_booster += 1
        elif e_base < e_boost - e_tol:
            verdict = "BASELINE WINS"
            wins_baseline += 1
        else:
            verdict = "TIE"
            ties += 1

        gap_pct = 0.0
        if abs(e_base) > 1e-12:
            gap_pct = (e_base - e_boost) / abs(e_base) * 100

        print(f"    -> {verdict} (gap={gap_pct:+.2f}%)")
        print()

        # Verify energies
        base_sol: List[int] = cast(List[int], r_base.get("solution", []))
        boost_sol: List[int] = cast(List[int], r_boost.get("solution", []))
        e_base_check = compute_energy(Q, base_sol, n) if base_sol else None
        e_boost_check = compute_energy(Q, boost_sol, n) if boost_sol else None

        results["problems"].append({
            "name": prob_name,
            "n": n,
            "baseline": {
                "energy": r_base.get("energy"),
                "amplitude": r_base.get("amplitude"),
                "elapsed_ms": r_base.get("elapsed_ms"),
                "energy_verified": e_base_check,
            },
            "boosted": {
                "energy": r_boost.get("energy"),
                "amplitude": r_boost.get("certification_P"),
                "elapsed_ms": r_boost.get("elapsed_ms"),
                "restarts_used": r_boost.get("restarts_used"),
                "escaped_local_minima": r_boost.get("escaped_local_minima"),
                "energy_verified": e_boost_check,
            },
            "verdict": verdict,
            "gap_pct": gap_pct,
        })

    # Summary
    total = wins_booster + wins_baseline + ties
    print("=" * 100)
    print("  SUMMARY")
    print(f"    Booster wins:  {wins_booster}/{total}")
    print(f"    Baseline wins: {wins_baseline}/{total}")
    print(f"    Ties:          {ties}/{total}")
    print("=" * 100)

    results["summary"] = {
        "total_problems": total,
        "booster_wins": wins_booster,
        "baseline_wins": wins_baseline,
        "ties": ties,
        "booster_win_rate": wins_booster / total if total > 0 else 0,
    }

    # Save results
    filepath = RESULTS_DIR / f"booster_experiment_{timestamp}.json"
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n  Results saved: {filepath}")

    return results


if __name__ == "__main__":
    run_experiment()
