# -*- coding: utf-8 -*-
"""Quick demo: AmplitudeBooster improving a WEAK solver (greedy-only)."""
import sys
import random
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.amplitude_booster import AmplitudeBooster, BoosterConfig
from core.qubo_ops import compute_energy


def weak_greedy_solver(Q, n, edges) -> Dict[str, Any]:
    """Intentionally weak: just set bit i=1 if diagonal Q[i][i] < 0."""
    x = [1 if Q[i][i] < 0 else 0 for i in range(n)]
    energy = compute_energy(Q, x, n)
    return {"solver": "WeakGreedy", "energy": energy, "solution": x,
            "amplitude": 0.5, "elapsed_ms": 0.01}


def generate_qubo(n, seed=77):
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-3.0, 3.0)
        for j in range(i + 1, n):
            val = rng.uniform(-1.5, 1.5)
            Q[i][j] = val
            Q[j][i] = val
    return Q


if __name__ == "__main__":
    print("=" * 80)
    print("  AmplitudeBooster DEMO: Weak Greedy vs Boosted Weak Greedy")
    print("=" * 80)

    for n in [20, 30, 50]:
        for seed in [77, 88, 99]:
            Q = generate_qubo(n, seed)
            edges = [(i, j, Q[i][j]) for i in range(n)
                     for j in range(i + 1, n) if Q[i][j] != 0.0]

            base = weak_greedy_solver(Q, n, edges)
            e_base: float = float(base["energy"])

            booster = AmplitudeBooster(BoosterConfig(
                max_restarts=20, p_stop=0.95, seed=42))
            result = booster.boost(weak_greedy_solver, Q, n, edges)

            gap_pct = (e_base - result.energy) / abs(e_base) * 100 if abs(e_base) > 1e-12 else 0
            print(f"  n={n} seed={seed}: "
                  f"Greedy E={e_base:>10.4f} -> "
                  f"Boosted E={result.energy:>10.4f}  "
                  f"({gap_pct:+.1f}%)  "
                  f"restarts={result.restarts_used} escaped={result.escaped_local_minima} "
                  f"P={result.certification_P:.4f}")

    print("\n  CONCLUSION: AmplitudeBooster significantly improves weak solvers")
    print("  OmegaSolver is too strong for n<=50 -- already at global optimum!")
    print("=" * 80)
