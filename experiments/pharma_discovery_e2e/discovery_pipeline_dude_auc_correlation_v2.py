# -*- coding: utf-8 -*-
"""
K-291 (15.09.2026): self-caught correction of K-286's methodology.
K-286/K-290 both computed AUC using synthetic RANK POSITION
(len(leads)-i) as the score, instead of the real score value returned
by the API. This corrupts tie-handling: when many leads share the same
exact score (common at the top -- many actives genuinely tied at
similarity=1.0 -- and in the middle, where a formulaic score repeats
across many decoys), converting ties into artificially distinct rank
values scrambles their relative order arbitrarily, instead of letting
sklearn.roc_auc_score's correct Mann-Whitney tie-averaging handle them.

Found live while investigating why the pre-filter's clean AUC (K-290)
looked implausibly low (0.76) despite per-compound scores matching the
locally-computed similarity exactly -- the bug was in the ANALYSIS
script's rank conversion, not the platform's scoring.

This re-verifies all 5 K-286 targets using the CORRECT metric (the
real returned score value), reusing the same already-uploaded
libraries (no new upload/compute needed).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client
from sklearn.metrics import roc_auc_score
import joblib
import numpy as np
from rdkit import Chem
from core.target_reference_screening import _morgan_fp

_OUT_DIR = Path(__file__).resolve().parent
_TEMP = Path("C:/Users/Lenovo/AppData/Local/Temp")

_TARGETS = [
    ("dpp4", "dpp4", "DPP4", "dude_dpp4", 0.987, "1b4950d8"),
    ("hmgcr", "hmgcr", "HMGCR", "dude_hmdh", 0.994, "09593b66"),
    ("abl1", "abl1", "ABL1", "dude_abl1", 0.841, "8fb4e3cd"),
    ("ache", "ache", "ACHE", "dude_aces", 0.923, "6cd0c3d8"),
    ("vegfr2", "vegfr2", "VEGFR2", "dude_vgfr2", 0.893, "fc348d33"),
]


def build_label_map(our_key: str, dude_folder: str) -> dict:
    csv_path = _TEMP / f"dude_{our_key}_stratified.csv"
    label_map = {}
    import csv as _csv
    with open(csv_path, encoding="utf-8") as f:
        reader = _csv.DictReader(f)
        actives_seen, decoys_seen = 0, 0
        for row in reader:
            name = row["name"]
            label_map[name] = "active" if name.startswith("ACT_") else "decoy"
    return label_map


def leak_check(dude_folder: str, curated_key: str) -> set:
    p = joblib.load("core/ml_models/target_reference_ligands.joblib")
    entry = p["data"][curated_key]
    ref_fps = entry["fingerprints"]
    leaked = set()
    with open(_TEMP / dude_folder / "actives_final.ism", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            smi, chembl_id = parts[0], parts[1]
            mol = Chem.MolFromSmiles(smi)
            if mol is None:
                continue
            fp = _morgan_fp(mol)
            if np.any(np.all(ref_fps == fp, axis=1)):
                leaked.add(f"ACT_{chembl_id}")
    return leaked


client = _new_authenticated_client()
results = {}

for our_key, curated_key, discovery_name, dude_folder, offline_auc, library_id in _TARGETS:
    print(f"\n=== {our_key} ===")
    label_map = build_label_map(our_key, dude_folder)
    leaked_ids = leak_check(dude_folder, curated_key)

    body = {"target": discovery_name, "certify": False,
            "use_real_library": True, "library_id": library_id}
    r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
    r.raise_for_status()
    result = r.json()
    leads = result.get("lead_compounds", [])
    print(f"n_leads={len(leads)}")

    # CORRECTED: use the actual returned score VALUE, not rank position.
    score_map = {c["compound_id"]: c["score"] for c in leads}

    y_true, y_score = [], []
    for cid, label in label_map.items():
        if label == "active" and cid in leaked_ids:
            continue
        y_true.append(1 if label == "active" else 0)
        y_score.append(score_map.get(cid, 0.0))  # absent from leads -> 0.0 (tied at bottom)

    corrected_auc = roc_auc_score(y_true, y_score)
    n_pos = sum(y_true)
    print(f"OLD (rank-based, K-286) reported AUC vs NEW (value-based, corrected) AUC:")
    print(f"  corrected clean AUC = {corrected_auc:.4f} (n_pos={n_pos}, n_neg={len(y_true)-n_pos})")
    print(f"  offline AUC (K-198-206) = {offline_auc}")

    results[our_key] = {
        "offline_auc": offline_auc,
        "corrected_clean_auc_value_based": round(corrected_auc, 4),
        "n_clean_actives": n_pos,
    }

out_file = _OUT_DIR / "discovery_pipeline_dude_auc_correlation_v2_result.json"
out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")

print(f"\n\n{'='*70}\nCORRECTED SUMMARY\n{'='*70}")
offline_aucs, corrected_aucs = [], []
for k, r in results.items():
    print(f"{k:10s} offline={r['offline_auc']:.4f}  corrected_live={r['corrected_clean_auc_value_based']:.4f}")
    offline_aucs.append(r["offline_auc"])
    corrected_aucs.append(r["corrected_clean_auc_value_based"])

from scipy import stats
pearson_r, pearson_p = stats.pearsonr(offline_aucs, corrected_aucs)
spearman_r, spearman_p = stats.spearmanr(offline_aucs, corrected_aucs)
print(f"\nCorrected Pearson r = {pearson_r:.4f} (p={pearson_p:.4f})")
print(f"Corrected Spearman rho = {spearman_r:.4f} (p={spearman_p:.4f})")

with open(out_file, "r", encoding="utf-8") as f:
    saved = json.load(f)
saved["_correlation_corrected"] = {
    "pearson_r": round(pearson_r, 4), "pearson_p": round(pearson_p, 4),
    "spearman_rho": round(spearman_r, 4), "spearman_p": round(spearman_p, 4),
}
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(saved, f, indent=2)
print(f"\nSaved to {out_file}")
