# -*- coding: utf-8 -*-
"""Is optimum_confidence calibrated where it matters — when the screen FAILS?

validate_sufficiency_screen.py reported 100% for all three confidence labels.
That looked good and proved nothing: at n=20 with 300 restarts the screen found
the global optimum on 103/103 instances, so there were no failures to calibrate
against. A label is only worth printing if it warns when it should.

To test the failure regime the optimum must be known at sizes where brute force
is impossible. That is done here with a PLANTED construction rather than a
solver, so the reference needs no trust:

    Draw W (n x m) Gaussian, then remove its component along the planted spin
    vector s*:  W <- W - s* (s*^T W) / n.  Now W^T s* = 0 exactly.
    Define the Ising energy  E(s) = || W^T s ||^2.
    For every s in {-1,+1}^n,  E(s) >= 0,  and  E(s*) = 0.

So the global minimum is exactly 0 and s* attains it. This is a proof, not a
heuristic, and it does not need s* to be the unique minimiser. Mapping
s = 2x - 1 gives a QUBO whose optimum is exactly -(1^T A 1) with A = W W^T:

    Q_ij = 4 A_ij           (i != j)
    Q_ii = 4 A_ii - 4 (A 1)_i
    x^T Q x = E(s) - 1^T A 1   =>   min x^T Q x = -(1^T A 1)

Hardness is tuned by alpha = m/n: fewer Gaussian constraints leaves a rougher
landscape. Step 1 of this script verifies the construction against brute force
before any conclusion rests on it.

Run:
    export PYTHONIOENCODING=utf-8 TEST_MODE=true
    .venv/Scripts/python.exe -I \
        experiments/eni_validation/calibrate_confidence.py
"""
import itertools
import json
import math
import platform
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.classical_sufficiency_screen import screen_qubo  # noqa: E402

RESTARTS = 300


def planted_qubo(n, alpha, seed):
    """QUBO with a provably known global optimum. Returns (Q, optimum, s*)."""
    m = max(1, int(round(alpha * n)))
    rng = np.random.default_rng(seed)
    s = rng.choice([-1.0, 1.0], size=n)
    W = rng.standard_normal((n, m))
    # project out the planted direction so that W^T s* == 0
    W -= np.outer(s, (s @ W) / n)
    A = W @ W.T
    ones = np.ones(n)
    A1 = A @ ones
    Q = 4.0 * A.copy()
    np.fill_diagonal(Q, 4.0 * np.diag(A) - 4.0 * A1)
    optimum = -float(ones @ A @ ones)
    return Q, optimum, s


def brute_force_min(Q):
    Qa = np.asarray(Q, dtype=np.float64)
    n = Qa.shape[0]
    best = math.inf
    for bits in itertools.product((0, 1), repeat=n):
        x = np.asarray(bits, dtype=np.float64)
        best = min(best, float(x @ Qa @ x))
    return best


def main():
    t0 = time.time()

    # ---------------------------------------------------------------- step 1
    print("=" * 84)
    print("STEP 1 — verify the planted construction against brute force")
    print("=" * 84)
    ok = True
    for n in (8, 10, 12, 14):
        for alpha in (0.5, 1.0, 2.0):
            for seed in (1, 2):
                Q, opt, s = planted_qubo(n, alpha, seed)
                bf = brute_force_min(Q)
                scale = max(abs(opt), 1.0)
                match = abs(bf - opt) <= 1e-7 * scale
                # the planted vector must itself attain it
                x = (s + 1.0) / 2.0
                e_planted = float(x @ np.asarray(Q) @ x)
                attains = abs(e_planted - opt) <= 1e-7 * scale
                if not (match and attains):
                    ok = False
                    print(f"  MISMATCH n={n} alpha={alpha} seed={seed}: "
                          f"brute={bf!r} claimed={opt!r} planted={e_planted!r}")
        print(f"  n={n:>3}: brute force == claimed optimum for every alpha/seed"
              f"  {'OK' if ok else 'FAILED'}")
    if not ok:
        print("\n  construction is wrong — stopping, nothing below would mean "
              "anything")
        return 1
    print("  -> the reference optimum is trustworthy at any n from here on")

    # ---------------------------------------------------------------- step 2
    print("\n" + "=" * 84)
    print("STEP 2 — find the regime where 300 restarts actually FAIL")
    print("=" * 84)
    rows = []
    sizes = (20, 30, 40, 60, 80, 120, 160)
    alphas = (0.25, 0.5, 1.0, 2.0)
    print(f"  {'n':>5}{'alpha':>7}{'found':>8}{'hit_frac':>10}{'distinct':>10}"
          f"{'gap':>12}{'confidence':>12}")
    for n in sizes:
        for alpha in alphas:
            for seed in range(4):
                Q, opt, _ = planted_qubo(n, alpha, seed)
                rep = screen_qubo(Q.tolist(), restarts=RESTARTS, seed=0)
                scale = max(abs(opt), 1.0)
                found = (rep.best_energy - opt) <= 1e-6 * scale
                below = rep.best_energy < opt - 1e-6 * scale
                rows.append({
                    "n": n, "alpha": alpha, "seed": seed,
                    "found_optimum": bool(found), "below_optimum": bool(below),
                    "hit_fraction": rep.hit_fraction,
                    "distinct": rep.distinct_local_optima,
                    "deceptiveness": rep.deceptiveness,
                    "confidence": rep.optimum_confidence,
                    "restarts_for_99pct": rep.restarts_for_99pct,
                    "gap": (rep.best_energy - opt) / scale,
                    "ms_per_restart": rep.ms_per_restart,
                })
            g = [r for r in rows if r["n"] == n and r["alpha"] == alpha]
            nf = sum(1 for r in g if r["found_optimum"])
            print(f"  {n:>5}{alpha:>7}{f'{nf}/{len(g)}':>8}"
                  f"{sum(r['hit_fraction'] for r in g) / len(g):>10.4f}"
                  f"{sum(r['distinct'] for r in g) / len(g):>10.1f}"
                  f"{sum(r['gap'] for r in g) / len(g):>12.2e}"
                  f"{max(set(r['confidence'] for r in g), key=[r['confidence'] for r in g].count):>12}",
                  flush=True)

    out = Path(__file__).resolve().parent / "results_confidence_calibration.json"
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")

    fails = [r for r in rows if not r["found_optimum"]]
    print(f"\n  instances where the screen MISSED the planted optimum: "
          f"{len(fails)}/{len(rows)}")
    print(f"  instances reporting BELOW the proven optimum (impossible): "
          f"{sum(1 for r in rows if r['below_optimum'])}/{len(rows)}")

    # ---------------------------------------------------------------- step 3
    print("\n" + "=" * 84)
    print("STEP 3 — CALIBRATION, now with real failures in the sample")
    print("=" * 84)
    if not fails:
        print("  no failures even at n=160 — the labels remain untested in the "
              "failure regime, and that is the honest status.")
    by = defaultdict(list)
    for r in rows:
        by[r["confidence"]].append(r)
    print(f"  {'label':<10}{'n':>5}{'found the optimum':>22}"
          f"{'median hit_frac':>18}{'median gap':>14}")
    verdict_ok = True
    for lab in ("strong", "moderate", "weak"):
        g = by.get(lab, [])
        if not g:
            print(f"  {lab:<10}{0:>5}{'(absent)':>22}{'-':>18}{'-':>14}")
            continue
        nf = sum(1 for r in g if r["found_optimum"])
        hf = sorted(r["hit_fraction"] for r in g)[len(g) // 2]
        gp = sorted(r["gap"] for r in g)[len(g) // 2]
        print(f"  {lab:<10}{len(g):>5}"
              f"{f'{nf}/{len(g)} = {nf / len(g) * 100:.1f}%':>22}"
              f"{hf:>18.4f}{gp:>14.2e}")
        if lab == "strong" and nf < len(g):
            verdict_ok = False

    print(f"\n  C2a 'strong' never wrong          : "
          f"{'YES' if verdict_ok else 'NO — label is NOT calibrated'}")
    if fails:
        weak_or_mod = sum(1 for r in fails if r["confidence"] != "strong")
        print(f"  C2b failures warned (not 'strong'): "
              f"{weak_or_mod}/{len(fails)} = "
              f"{weak_or_mod / len(fails) * 100:.1f}%")
        worst = sorted(fails, key=lambda r: -abs(r["gap"]))[:8]
        print("\n  worst misses:")
        for r in worst:
            print(f"    n={r['n']:>4} alpha={r['alpha']:<5} "
                  f"gap={r['gap']:>10.3e}  hit_frac={r['hit_fraction']:.4f}  "
                  f"distinct={r['distinct']:>4}  -> {r['confidence']}")

    # ---------------------------------------------------------------- step 4
    print("\n" + "=" * 84)
    print("STEP 4 — cost of the screen as n grows")
    print("=" * 84)
    print(f"  {'n':>5}{'ms/restart':>13}{'300 restarts':>15}"
          f"{'99% budget':>12}{'projected':>13}")
    for n in sizes:
        g = [r for r in rows if r["n"] == n]
        mpr = sum(r["ms_per_restart"] for r in g) / len(g)
        bud = sum(r["restarts_for_99pct"] for r in g) / len(g)
        print(f"  {n:>5}{mpr:>13.4f}{mpr * RESTARTS:>14.1f}ms"
              f"{bud:>12.1f}{mpr * bud:>12.1f}ms")

    print("\n" + "=" * 84)
    print("CONDITIONS (P6)")
    print("=" * 84)
    print(f"  wall clock     : {time.time() - t0:.1f} s")
    print(f"  python / numpy : {sys.version.split()[0]} / {np.__version__}")
    print(f"  platform       : {platform.platform()}")
    print(f"  reference      : planted construction, optimum proven = "
          f"-(1^T A 1); verified against brute force at n=8..14 in step 1")
    print(f"  screen         : restarts={RESTARTS}, seed=0")
    print(f"  NOT controlled : CPU frequency/thermal state, background load "
          f"(affects ms_per_restart only)")
    print(f"  json           : {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
