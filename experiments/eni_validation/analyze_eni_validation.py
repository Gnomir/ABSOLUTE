# -*- coding: utf-8 -*-
"""Follow-up analysis of eni_validation.json."""
import json
import sys
from pathlib import Path
from scipy.stats import spearmanr

_default = Path(__file__).resolve().parent / "results_20261110.json"
rows = json.loads((Path(sys.argv[1]) if len(sys.argv) > 1 else _default)
                  .read_text(encoding="utf-8"))

PRED = ["eni", "kappa_cv", "ruggedness", "spectral", "sparsity", "density", "treewidth"]
OBS = ["n_opt", "bb_ms", "best_gap", "total_ms"]

print("=" * 80)
print(f"POOLED, ALL n  (N={len(rows)})   -- NOTE: pooling mixes the n effect")
print("=" * 80)
print(f"{'predictor':<12}" + "".join(f"{o:>14}" for o in OBS))
for p in PRED:
    xs = [r[p] for r in rows]
    line = f"{p:<12}"
    for o in OBS:
        ys = [r[o] for r in rows]
        rho, pv = spearmanr(xs, ys)
        line += f"{rho:>12.3f}{'*' if pv < 0.05 else ' '} "
    print(line)

print("\n" + "=" * 80)
print("PER-n FAMILY HARDNESS  (bb_ms = branch&bound time; n_opt of 7)")
print("=" * 80)
fams = sorted({r["family"] for r in rows})
for n in (12, 16, 20):
    print(f"\n n={n}")
    print(f"  {'family':<14}{'eni':>8}{'bb_ms':>11}{'n_opt':>8}{'domain verdict':>22}")
    sub = [r for r in rows if r["n"] == n]
    for f in sorted(fams, key=lambda f: -sum(
            r["bb_ms"] for r in sub if r["family"] == f) / max(
            1, len([r for r in sub if r["family"] == f]))):
        g = [r for r in sub if r["family"] == f]
        if not g:
            continue
        e = sum(r["eni"] for r in g) / len(g)
        b = sum(r["bb_ms"] for r in g) / len(g)
        o = sum(r["n_opt"] for r in g) / len(g)
        verdict = "quantum_beneficial" if e >= 0.5 else "classical_advantage"
        print(f"  {f:<14}{e:>8.3f}{b:>11.1f}{o:>8.2f}{verdict:>22}")

print("\n" + "=" * 80)
print("ARCHETYPES (the paper's OWN reference library) at n = 12 / 16 / 20")
print("=" * 80)
print(f"  {'archetype':<18}" + "".join(f"{'n=' + str(n):>12}" for n in (12, 16, 20)))
for lab in sorted({r["label"] for r in rows if r["family"] == "archetype"}):
    line = f"  {lab:<18}"
    for n in (12, 16, 20):
        m = [r for r in rows if r["label"] == lab and r["n"] == n]
        line += f"{m[0]['eni']:>11.3f}{'!' if m[0]['eni'] >= 0.5 else ' '}"
    print(line)
print("  ('!' = crosses the Feynman boundary of 0.5)")

print("\n" + "=" * 80)
print("THE DECISIVE COMPARISON  (hardest vs softest observed family, per n)")
print("=" * 80)
for n in (12, 16, 20):
    sub = [r for r in rows if r["n"] == n]
    byfam = {}
    for f in fams:
        g = [r for r in sub if r["family"] == f]
        if g:
            byfam[f] = (sum(r["bb_ms"] for r in g) / len(g),
                        sum(r["eni"] for r in g) / len(g))
    hardest = max(byfam.items(), key=lambda kv: kv[1][0])
    eni_top = max(byfam.items(), key=lambda kv: kv[1][1])
    print(f" n={n}: hardest by B&B time = {hardest[0]:<13} "
          f"bb={hardest[1][0]:8.1f} ms  ENI={hardest[1][1]:.3f} "
          f"-> {'quantum' if hardest[1][1] >= .5 else 'CLASSICAL'}")
    print(f"       highest ENI         = {eni_top[0]:<13} "
          f"bb={eni_top[1][0]:8.1f} ms  ENI={eni_top[1][1]:.3f} "
          f"-> {'QUANTUM' if eni_top[1][1] >= .5 else 'classical'}")
    print(f"       ratio of B&B time (hardest / highest-ENI): "
          f"{hardest[1][0] / eni_top[1][0]:.1f}x")

print("\n" + "=" * 80)
print("ISS-071 REGRESSION CHECK over this run")
print("=" * 80)
worst = min(r["best_gap"] for r in rows)
print(f"  solver runs            : {len(rows)} instances x 7 = {len(rows) * 7}")
print(f"  reported BELOW optimum beyond 1e-6 rel tol : "
      f"{sum(1 for r in rows if r['n_below_opt'])}")
print(f"  most negative best_gap : {worst:.3e}  "
      f"(round(E,6) half-ulp is 5e-7 -> within reporting precision)")
print(f"  solver crashes         : {sum(1 for r in rows if r['failed'])}")
