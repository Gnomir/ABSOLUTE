# -*- coding: utf-8 -*-
"""
K-287 (15.09.2026): isolate the cause of K-286's systematic gap between
live "clean" AUC and offline AUC (0.006-0.096 lower on all 5 targets).
Two suspected causes were named but not tested:
  (a) decoy stratification -- live test used 9467 of 40950 real decoys
      (fit under the real 10000-row upload cap), offline used all 40950.
  (b) truncation-to-bottom -- live AUC treats everything outside the
      top-3000 "leads" as tied at the bottom (Stage 2's real cap).

Isolate (b) alone: recompute a FULL (untruncated) ranking on the EXACT
SAME stratified 10000-compound DPP4 set (same decoys as the live test --
cause (a) held constant), using the same real scoring function the live
pipeline calls (core.target_reference_screening.target_similarity_scores_batch),
run LOCALLY (no upload, no Stage-2 top-K cut). If this full-local AUC is
close to the offline AUC (0.987), truncation (b) is the main cause. If
it's close to the live-truncated AUC (0.9810), stratification (a) is
the main cause. If in between, both contribute.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from sklearn.metrics import roc_auc_score
from core.target_reference_screening import target_similarity_scores_batch

_TEMP = Path("C:/Users/Lenovo/AppData/Local/Temp")

# Reuse the exact same stratified CSV + leak info already built for K-284/K-286
csv_path = _TEMP / "dude_dpp4_stratified.csv"
label_map = json.load(open(_TEMP / "dude_dpp4_label_map_stratified.json", encoding="utf-8"))
leaked_ids = set(json.load(open(_TEMP / "dude_dpp4_leak_check.json", encoding="utf-8"))["leaked"])

rows = []
with open(csv_path, encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        rows.append((row["name"], row["smiles"]))
print(f"Loaded {len(rows)} compounds from the SAME stratified CSV used live (K-284/K-286)")

names = [r[0] for r in rows]
smiles_list = [r[1] for r in rows]

print("Scoring ALL compounds via the real target_similarity_scores_batch (no Stage-2 truncation)...")
sims = target_similarity_scores_batch(smiles_list, "DPP4")

y_true = []
y_score = []
n_unparseable = 0
for name, sim in zip(names, sims):
    label = label_map.get(name)
    if label == "active" and name in leaked_ids:
        continue  # same leak-exclusion as K-284/K-286
    if sim is None:
        n_unparseable += 1
        continue
    score = sim["similarity"] if isinstance(sim, dict) else sim
    y_true.append(1 if label == "active" else 0)
    y_score.append(score)

print(f"n_unparseable={n_unparseable}, n_scored={len(y_true)}, n_pos={sum(y_true)}, n_neg={len(y_true)-sum(y_true)}")

full_local_auc = roc_auc_score(y_true, y_score)
print(f"\n=== BIAS ISOLATION RESULT (target=DPP4) ===")
print(f"Offline AUC (K-198-206, ALL 40950 real decoys, full ranking):        0.9870")
print(f"Live pipeline 'clean' AUC (K-284/286, 9467 decoys, top-3000 trunc.): 0.9810")
print(f"Full LOCAL AUC (SAME 9467 stratified decoys, NO truncation):        {full_local_auc:.4f}")

gap_offline_to_live = 0.9870 - 0.9810
gap_offline_to_full_local = 0.9870 - full_local_auc
gap_full_local_to_live = full_local_auc - 0.9810

print(f"\nTotal gap (offline - live):              {gap_offline_to_live:.4f}")
print(f"Explained by decoy stratification alone: {gap_offline_to_full_local:.4f} "
      f"({100*gap_offline_to_full_local/gap_offline_to_live:.1f}% of total gap)")
print(f"Explained by top-3000 truncation alone:  {gap_full_local_to_live:.4f} "
      f"({100*gap_full_local_to_live/gap_offline_to_live:.1f}% of total gap)")

out = {
    "target": "dpp4",
    "offline_auc_full_decoys": 0.9870,
    "live_clean_auc_stratified_truncated": 0.9810,
    "full_local_auc_stratified_untruncated": round(full_local_auc, 4),
    "n_scored": len(y_true), "n_pos": sum(y_true), "n_neg": len(y_true) - sum(y_true),
    "n_unparseable": n_unparseable,
    "gap_explained_by_decoy_stratification": round(gap_offline_to_full_local, 4),
    "gap_explained_by_truncation": round(gap_full_local_to_live, 4),
}
out_file = Path(__file__).resolve().parent / "discovery_pipeline_dude_bias_isolation_result.json"
out_file.write_text(json.dumps(out, indent=2), encoding="utf-8")
print(f"\nSaved to {out_file}")
