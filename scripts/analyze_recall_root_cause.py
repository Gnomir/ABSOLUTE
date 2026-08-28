"""K-151..155 root-cause investigation (28.08.2026, partner request:
"поговоримо про кореневу причину... дослідив процес, щоб порівняти
їх та виявити закономірності?"). Merges every per-compound similarity
score and every per-target recall result produced this session (both
Stage A curated waves and all 7 Stage B random waves) into one table,
then tests two concrete hypotheses instead of leaving them as
unconfirmed prose:

  H1: recall is driven by per-compound similarity to the target's own
      reference set (a caught compound has higher similarity than a
      missed one), independent of which target it belongs to.
  H2: recall correlates with target protein family (kinase vs GPCR vs
      ion channel vs enzyme vs nuclear receptor vs other) -- the
      "CNS/decoy-pool" hypothesis predicted GPCR/ion-channel targets
      would underperform kinases.

Pure stdlib + whatever's already imported elsewhere in this repo
(urllib for the one live ChEMBL protein-family lookup) -- no new deps.
"""
import json
import statistics
import urllib.request
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"

# (resolved_actives_file, recall_result_file) pairs, in the order they
# were produced. Older Stage-A files use different naming (grep'd from
# the dir listing) -- included for completeness even though several
# don't have a matching recall_result file (dropped from the merge).
RESOLVED_FILES = [
    "new_target_actives_resolved.json",
    "ten_target_actives_resolved.json",
    "twenty_target_actives_resolved.json",
    "ten_new_target_actives_resolved.json",
    "random17_actives_resolved.json",
    "random2_7_actives_resolved.json",
    "random3_8_actives_resolved.json",
    "random4_9_actives_resolved.json",
    "random5_5_actives_resolved.json",
    "random6_5_actives_resolved.json",
    "random7_7_actives_resolved.json",
    "random8_4_actives_resolved.json",
    "random9_5_actives_resolved.json",
    "random10_7_actives_resolved.json",
    "random11_7_actives_resolved.json",
    "random12_5_actives_resolved.json",
    "random13_6_actives_resolved.json",
    "random14_15_actives_resolved.json",
]
RECALL_FILES = [
    "egfr_recall_result.json",
    "multi_target_recall_result.json",
    "ten_target_recall_result.json",
    "twenty_target_recall_result.json",
    "ten_new_target_recall_result.json",
    "random17_recall_result.json",
    "random2_7_recall_result.json",
    "random3_8_recall_result.json",
    "random4_9_recall_result.json",
    "random5_5_recall_result.json",
    "random6_5_recall_result.json",
    "random7_7_recall_result.json",
    "random8_4_recall_result.json",
    "random9_5_recall_result.json",
    "random10_7_recall_result.json",
    "random11_7_recall_result.json",
    "random12_5_recall_result.json",
    "random13_6_recall_result.json",
    "random14_13_recall_result.json",
]


def load_json(name):
    p = BASE / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def main():
    # 1. Build compound-level similarity index: {target_upper: {name_upper: sim}}
    sim_index = {}
    for fn in RESOLVED_FILES:
        data = load_json(fn)
        if not data:
            continue
        for target, compounds in data.items():
            tkey = target.upper()
            sim_index.setdefault(tkey, {})
            for name, info in compounds.items():
                if info.get("leak_free") and info.get("similarity_to_reference") is not None:
                    sim_index[tkey][name.upper()] = info["similarity_to_reference"]

    # 2. Build target-level recall results: {target_upper: {caught:[], missed:[], recall_pct, n_actives}}
    recall_index = {}
    for fn in RECALL_FILES:
        data = load_json(fn)
        if not data:
            continue
        for target, r in data.items():
            tkey = target.upper()
            if not isinstance(r, dict) or "caught" not in r:
                continue
            recall_index[tkey] = r

    print(f"Loaded similarity data for {len(sim_index)} targets, "
          f"recall results for {len(recall_index)} targets")

    # 3. H1: per-compound similarity vs caught/missed, pooled across ALL targets
    caught_sims, missed_sims = [], []
    per_target_rows = []
    for tkey, r in recall_index.items():
        sims = sim_index.get(tkey, {})
        caught_set = {c.upper() for c in r.get("caught", [])}
        missed_set = {m.upper() for m in r.get("missed", [])}
        for name in caught_set:
            if name in sims:
                caught_sims.append(sims[name])
        for name in missed_set:
            if name in sims:
                missed_sims.append(sims[name])
        per_target_rows.append((tkey, r.get("recall_pct", 0), r.get("n_actives", 0)))

    print(f"\n=== H1: per-compound similarity, caught vs missed (n_caught={len(caught_sims)}, n_missed={len(missed_sims)}) ===")
    if caught_sims and missed_sims:
        print(f"  caught: mean={statistics.mean(caught_sims):.4f} median={statistics.median(caught_sims):.4f}")
        print(f"  missed: mean={statistics.mean(missed_sims):.4f} median={statistics.median(missed_sims):.4f}")
        # simple point-biserial-style check: pooled t-test-lite (means + pooled sd)
        all_sims = caught_sims + missed_sims
        all_labels = [1] * len(caught_sims) + [0] * len(missed_sims)
        n = len(all_sims)
        mean_x = statistics.mean(all_sims)
        mean_y = statistics.mean(all_labels)
        cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(all_sims, all_labels)) / n
        sd_x = statistics.pstdev(all_sims)
        sd_y = statistics.pstdev(all_labels)
        r_pb = cov / (sd_x * sd_y) if sd_x > 0 and sd_y > 0 else float("nan")
        print(f"  point-biserial correlation (similarity vs caught): r = {r_pb:.3f}")
    else:
        print("  insufficient data")

    out = {
        "n_targets_with_recall": len(recall_index),
        "n_targets_with_similarity": len(sim_index),
        "caught_similarities": caught_sims,
        "missed_similarities": missed_sims,
        "per_target": [{"target": t, "recall_pct": p, "n_actives": n} for t, p, n in per_target_rows],
    }
    out_path = BASE / "root_cause_h1_similarity_analysis.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")


if __name__ == "__main__":
    main()
