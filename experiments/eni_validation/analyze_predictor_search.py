# -*- coding: utf-8 -*-
"""Is a predictor real, or is it just reading off which family the instance is from?

A predictor can score a high pooled rho purely by separating families -- the
classic trap in instance-hardness work. Two checks here:

  WITHIN-FAMILY : Spearman rho inside each family (parameters/seeds only),
                  then the mean over families. Survives only if the predictor
                  ranks hardness among SIMILAR instances.
  LEAVE-ONE-OUT : fit nothing, just recompute pooled rho with one family
                  removed, and report the worst case. A predictor carried by a
                  single family collapses here.
"""
import json
import sys
from pathlib import Path

from scipy.stats import spearmanr

PRED = ["eni", "kappa_cv", "ruggedness", "sparsity", "treewidth",
        "frustration", "n_local_opt", "local_spread", "deceptiveness",
        "backbone_frac", "eig_spread", "eig_entropy"]

_default = Path(__file__).resolve().parent / "results_predictor_search.json"
rows = json.loads((Path(sys.argv[1]) if len(sys.argv) > 1 else _default)
                  .read_text(encoding="utf-8"))
OBS = sys.argv[2] if len(sys.argv) > 2 else "bb_nodes"


def rho(xs, ys):
    if len(set(xs)) < 2 or len(set(ys)) < 2 or len(xs) < 4:
        return None
    r, p = spearmanr(xs, ys)
    return (r, p)


# group families by their base name so a parameter sweep counts as one family
def base(f):
    return f.split("_p")[0].split("_w")[0].split("_b")[0].split("_a")[0]


fams = {}
for r in rows:
    fams.setdefault(base(r["family"]), []).append(r)

print("=" * 92)
print(f"observable: {OBS}   N={len(rows)}   families={len(fams)}")
for f, g in sorted(fams.items(), key=lambda kv: -len(kv[1])):
    vals = [r[OBS] for r in g]
    print(f"  {f:<12} n={len(g):>3}   {OBS} {min(vals):>10.0f} .. {max(vals):>10.0f}")
print("=" * 92)

print(f"\n{'predictor':<16}{'pooled':>10}{'within-fam mean':>18}"
      f"{'fams w/ |r|>.3':>16}{'worst LOO':>12}{'verdict':>12}")
print("-" * 92)
table = []
for p in PRED:
    pooled = rho([r[p] for r in rows], [r[OBS] for r in rows])
    wf, strong = [], 0
    for f, g in fams.items():
        rr = rho([r[p] for r in g], [r[OBS] for r in g])
        if rr is None:
            continue
        wf.append(rr[0])
        if abs(rr[0]) > 0.3:
            strong += 1
    wmean = sum(wf) / len(wf) if wf else float("nan")
    loo = []
    for f in fams:
        sub = [r for r in rows if base(r["family"]) != f]
        rr = rho([r[p] for r in sub], [r[OBS] for r in sub])
        if rr:
            loo.append(rr[0])
    worst = min(loo, key=abs) if loo else float("nan")
    ok = (pooled and abs(pooled[0]) > 0.3 and pooled[1] < 0.05
          and abs(wmean) > 0.2 and abs(worst) > 0.25)
    table.append((abs(wmean), p, pooled, wmean, strong, worst, ok))
    print(f"{p:<16}{pooled[0] if pooled else float('nan'):>9.3f}"
          f"{'*' if pooled and pooled[1] < 0.05 else ' '}"
          f"{wmean:>18.3f}{strong:>12}/{len(wf):<3}{worst:>12.3f}"
          f"{'SURVIVES' if ok else 'fails':>12}")

print("\n" + "=" * 92)
print("RANKED by within-family |rho| (the only column that cannot be faked "
      "by family separation)")
print("=" * 92)
for v, p, pooled, wmean, strong, worst, ok in sorted(table, reverse=True):
    bar = "#" * int(round(v * 60))
    tag = "  <-- ENI" if p == "eni" else ("  <== SURVIVES" if ok else "")
    print(f"  {p:<16}{wmean:>7.3f}  {bar}{tag}")

print("\n" + "=" * 92)
print("PER-FAMILY DETAIL for the best candidates")
print("=" * 92)
best = [p for _, p, _, _, _, _, _ in sorted(table, reverse=True)[:4]]
print(f"{'family':<12}" + "".join(f"{p:>16}" for p in best))
for f, g in sorted(fams.items(), key=lambda kv: -len(kv[1])):
    line = f"{f:<12}"
    for p in best:
        rr = rho([r[p] for r in g], [r[OBS] for r in g])
        line += f"{rr[0]:>15.3f}{'*' if rr and rr[1] < 0.05 else ' '}" if rr else f"{'n/a':>16}"
    print(line)
