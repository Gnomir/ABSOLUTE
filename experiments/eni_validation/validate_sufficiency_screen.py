# -*- coding: utf-8 -*-
"""Does the Classical Sufficiency Screen work WITHOUT the global optimum?

The ISS-088 study measured p_hit against the true global optimum, found by
exhaustive 2^n enumeration. A client has no such optimum. The screen therefore
reports hit_fraction -- the share of restarts reaching the BEST VALUE FOUND --
and an optimum_confidence label.

Both substitutions have to be earned, or this module repeats exactly the
mistake it was built to replace. Two things are checked here:

  C1  hit_fraction (no ground truth) vs true p_hit (ground truth).
      If the screen's observable does not track the real one, the tool is
      measuring its own best guess rather than classical sufficiency.

  C2  CALIBRATION of optimum_confidence. For each label, what share of
      instances actually had best_energy equal to the global optimum? A label
      saying "strong" on instances where the optimum was missed is worse than
      no label.

Also reported: how often best_energy differs from the optimum at all, and
whether the screen's restarts_for_99pct claim survives a direct test -- run
that many fresh restarts with a different seed and see how often the basin is
re-found.

Run:
    export PYTHONIOENCODING=utf-8 TEST_MODE=true
    .venv/Scripts/python.exe -I \
        experiments/eni_validation/validate_sufficiency_screen.py
"""
import json
import math
import platform
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.classical_sufficiency_screen import screen_qubo  # noqa: E402
from experiments.eni_validation.run_predictor_search import (  # noqa: E402
    build_instances,
    exact_optimum,
)

N = 20
RESTARTS = 300


def true_p_hit(Qa, n, e_opt, starts, seed):
    """Share of descents reaching the GLOBAL optimum -- needs ground truth."""
    S = Qa + Qa.T
    np.fill_diagonal(S, 0.0)
    h = np.diag(Qa).copy()
    rng = np.random.default_rng(seed)
    scale = max(abs(e_opt), 1.0)
    hits = 0
    for _ in range(starts):
        x = rng.integers(0, 2, size=n).astype(np.float64)
        Sx = S @ x
        while True:
            delta = (1.0 - 2.0 * x) * (h + Sx)
            i = int(np.argmin(delta))
            if delta[i] >= -1e-12:
                break
            x[i] = 1.0 - x[i]
            Sx += S[:, i] * (1.0 if x[i] > 0.5 else -1.0)
        if float(x @ Qa @ x) - e_opt <= 1e-6 * scale:
            hits += 1
    return hits / starts


def main():
    t0 = time.time()
    insts = build_instances(N)
    print(f"n={N} · {len(insts)} instances · screen restarts={RESTARTS}",
          flush=True)

    rows = []
    for k, (family, label, Q) in enumerate(insts, 1):
        Qa = np.asarray(Q, dtype=np.float64)
        e_opt = exact_optimum(Qa, N)
        scale = max(abs(e_opt), 1.0)

        rep = screen_qubo(Q, restarts=RESTARTS, seed=0)
        found_optimum = (rep.best_energy - e_opt) <= 1e-6 * scale
        # the screen must never report an energy BELOW the true optimum
        below = rep.best_energy < e_opt - 1e-6 * scale

        p_true = true_p_hit(Qa, N, e_opt, RESTARTS, seed=12345)

        # direct test of the restarts_for_99pct claim, fresh seed
        trials = min(rep.restarts_for_99pct, 2000)
        rep2 = screen_qubo(Q, restarts=trials, seed=777)
        refound = (rep2.best_energy - rep.best_energy) <= 1e-9 * scale

        rows.append({
            "family": family, "label": label,
            "hit_fraction": rep.hit_fraction,
            "p_true": p_true,
            "distinct": rep.distinct_local_optima,
            "deceptiveness": rep.deceptiveness,
            "restarts_for_99pct": rep.restarts_for_99pct,
            "confidence": rep.optimum_confidence,
            "found_optimum": bool(found_optimum),
            "below_optimum": bool(below),
            "refound_in_99pct_budget": bool(refound),
            "trials_used": trials,
            "ms_per_restart": rep.ms_per_restart,
            "best_energy": rep.best_energy, "e_opt": e_opt,
            "gap": (rep.best_energy - e_opt) / scale,
        })
        if k % 20 == 0 or k == len(insts):
            print(f"  {k}/{len(insts)}  ({time.time() - t0:.0f}s)", flush=True)

    out = Path(__file__).resolve().parent / "results_sufficiency_screen.json"
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")

    print("\n" + "=" * 84)
    print("C1 — hit_fraction (NO ground truth) vs true p_hit (ground truth)")
    print("=" * 84)
    hf = [r["hit_fraction"] for r in rows]
    pt = [r["p_true"] for r in rows]
    rho, pv = spearmanr(hf, pt)
    diffs = [abs(a - b) for a, b in zip(hf, pt)]
    print(f"  Spearman rho            : {rho:.4f}  (p={pv:.2e}, N={len(rows)})")
    print(f"  mean |hit_fraction - p| : {sum(diffs) / len(diffs):.4f}")
    print(f"  max  |hit_fraction - p| : {max(diffs):.4f}")
    print(f"  instances where the screen MISSED the optimum : "
          f"{sum(1 for r in rows if not r['found_optimum'])}/{len(rows)}")
    print(f"  instances reporting BELOW the optimum          : "
          f"{sum(1 for r in rows if r['below_optimum'])}/{len(rows)}")
    worst = sorted(rows, key=lambda r: -abs(r['hit_fraction'] - r['p_true']))[:5]
    print("\n  largest disagreements:")
    for r in worst:
        print(f"    {r['label']:<22} hit_fraction={r['hit_fraction']:.4f} "
              f"p_true={r['p_true']:.4f} found_opt={r['found_optimum']}")

    print("\n" + "=" * 84)
    print("C2 — CALIBRATION of optimum_confidence")
    print("=" * 84)
    by = defaultdict(list)
    for r in rows:
        by[r["confidence"]].append(r)
    print(f"  {'label':<10}{'n':>5}{'found the optimum':>22}"
          f"{'median hit_fraction':>22}")
    honest = True
    for lab in ("strong", "moderate", "weak"):
        g = by.get(lab, [])
        if not g:
            print(f"  {lab:<10}{0:>5}{'-':>22}{'-':>22}")
            continue
        ok = sum(1 for r in g if r["found_optimum"])
        med = sorted(r["hit_fraction"] for r in g)[len(g) // 2]
        print(f"  {lab:<10}{len(g):>5}{f'{ok}/{len(g)} = {ok / len(g) * 100:.1f}%':>22}"
              f"{med:>22.4f}")
        if lab == "strong" and ok < len(g):
            honest = False
    print(f"\n  VERDICT: 'strong' never wrong on this set: "
          f"{'YES' if honest else 'NO — label is not calibrated'}")

    print("\n" + "=" * 84)
    print("C3 — does the restarts_for_99pct claim hold under a fresh seed?")
    print("=" * 84)
    ok = sum(1 for r in rows if r["refound_in_99pct_budget"])
    print(f"  basin re-found within the claimed budget: "
          f"{ok}/{len(rows)} = {ok / len(rows) * 100:.1f}%  (claim: 99%)")
    bad = [r for r in rows if not r["refound_in_99pct_budget"]]
    for r in bad[:6]:
        print(f"    MISS {r['label']:<22} budget={r['trials_used']:>5} "
              f"hit_fraction={r['hit_fraction']:.4f}")
    print(f"  budget spread: {min(r['restarts_for_99pct'] for r in rows)} .. "
          f"{max(r['restarts_for_99pct'] for r in rows)} restarts")

    print("\n" + "=" * 84)
    print("WHAT THE SCREEN REPORTS, BY FAMILY")
    print("=" * 84)
    print(f"  {'family':<14}{'hit_frac':>10}{'distinct':>10}{'99% budget':>12}"
          f"{'ms/restart':>12}{'confidence':>24}")
    for fam in sorted({r["family"] for r in rows}):
        g = [r for r in rows if r["family"] == fam]
        c = Counter(r["confidence"] for r in g)
        print(f"  {fam:<14}"
              f"{sum(r['hit_fraction'] for r in g) / len(g):>10.3f}"
              f"{sum(r['distinct'] for r in g) / len(g):>10.1f}"
              f"{sum(r['restarts_for_99pct'] for r in g) / len(g):>12.1f}"
              f"{sum(r['ms_per_restart'] for r in g) / len(g):>12.4f}"
              f"{str(dict(c)):>24}")

    print("\n" + "=" * 84)
    print("CONDITIONS (P6)")
    print("=" * 84)
    print(f"  wall clock       : {time.time() - t0:.1f} s")
    print(f"  python / numpy   : {sys.version.split()[0]} / {np.__version__}")
    print(f"  platform         : {platform.platform()}")
    print(f"  ground truth     : exhaustive 2^{N} enumeration")
    print(f"  screen seed      : 0 · true_p_hit seed 12345 · re-test seed 777")
    print(f"  NOT controlled   : CPU frequency/thermal state, background load "
          f"(affects ms_per_restart only)")
    print(f"  json             : {out}")


if __name__ == "__main__":
    main()
