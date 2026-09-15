# -*- coding: utf-8 -*-
"""
K-286 (15.09.2026): strengthen K-285's hypothesis test with (1) more
targets (5 total, not 3) and (2) an apples-to-apples metric -- the live
pipeline's own CLEAN (leak-excluded) ROC-AUC, computed the same way as
the offline DUD-E validation (core/target_prefilter_validation.py),
instead of comparing EF (a different metric) to AUC.

AUC computation over a partial (top-3000-of-N) ranking: leads are
ranked 1..len(leads) by score; everything NOT in leads (Stage 2 pruned
it out) is tied at the bottom -- the standard, correct treatment for
computing AUC from a top-K-only ranking (Mann-Whitney U equivalence,
sklearn.roc_auc_score handles the ties).

Targets (5, spanning the known offline AUC range):
  dpp4   (0.987, K-284) -- reused, already uploaded
  hmgcr  (0.994, K-285) -- reused, already uploaded (dude folder: hmdh)
  abl1   (0.841, K-285) -- reused, already uploaded
  ache   (0.923, NEW)   -- dude folder: aces
  vegfr2 (0.893, NEW)   -- dude folder: vgfr2
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client
import joblib
import numpy as np
from rdkit import Chem
from sklearn.metrics import roc_auc_score
from core.target_reference_screening import _morgan_fp

_OUT_DIR = Path(__file__).resolve().parent
_TEMP = Path("C:/Users/Lenovo/AppData/Local/Temp")


def build_stratified_csv(dude_folder: str, our_target_key: str) -> tuple[Path, dict]:
    src = _TEMP / dude_folder
    actives = []
    with open(src / "actives_final.ism", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 2:
                actives.append((f"ACT_{parts[1]}", parts[0]))
    decoys_all = []
    with open(src / "decoys_final.ism", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 2:
                decoys_all.append((f"DEC_{parts[1]}", parts[0]))

    n_decoy_budget = 10000 - len(actives)
    if n_decoy_budget >= len(decoys_all):
        decoys_sample = decoys_all
    else:
        stride = len(decoys_all) / n_decoy_budget
        decoys_sample = [decoys_all[int(i * stride)] for i in range(n_decoy_budget)]

    rows = actives + decoys_sample
    out_csv = _TEMP / f"dude_{our_target_key}_stratified.csv"
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "smiles"])
        for name, smi in rows:
            w.writerow([name, smi])

    label_map = {name: "active" for name, _ in actives}
    label_map.update({name: "decoy" for name, _ in decoys_sample})
    print(f"[{our_target_key}] actives={len(actives)} decoys_sampled={len(decoys_sample)} "
          f"total_rows={len(rows)} csv_bytes={out_csv.stat().st_size}")
    return out_csv, label_map


def leak_check(dude_folder: str, curated_key: str) -> set:
    p = joblib.load("core/ml_models/target_reference_ligands.joblib")
    entry = p["data"].get(curated_key)
    if entry is None:
        raise RuntimeError(f"curated key '{curated_key}' not found -- cannot honestly leak-check")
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
    print(f"[{curated_key}] leaked={len(leaked)}")
    return leaked


def run_target(dude_folder: str, our_target_key: str, discovery_target_name: str,
               known_dude_auc: float, curated_key: str, reuse_library_id: str = None) -> dict:
    print(f"\n{'='*60}\n{our_target_key} (known offline DUD-E AUC={known_dude_auc})\n{'='*60}")
    csv_path, label_map = build_stratified_csv(dude_folder, our_target_key)
    leaked_ids = leak_check(dude_folder, curated_key)

    client = _new_authenticated_client()
    if reuse_library_id:
        library_id = reuse_library_id
        print(f"[{our_target_key}] reusing library_id={library_id}")
    else:
        csv_bytes = csv_path.read_bytes()
        r = client.post("/pharma/library/upload",
                         files={"file": (csv_path.name, csv_bytes, "text/csv")}, timeout=180.0)
        r.raise_for_status()
        library_id = r.json()["library_id"]
        print(f"[{our_target_key}] uploaded, library_id={library_id}")

    t0 = time.perf_counter()
    body = {"target": discovery_target_name, "certify": False,
            "use_real_library": True, "library_id": library_id}
    r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
    screen_wall_s = time.perf_counter() - t0
    if r.status_code != 200:
        print(f"[{our_target_key}] ERROR {r.status_code}: {r.text[:500]}")
        return {"error": r.text[:500]}
    result = r.json()
    leads = result.get("lead_compounds", [])
    n_screened = result.get("n_screened")
    print(f"[{our_target_key}] screen_wall_s={screen_wall_s:.3f} n_screened={n_screened} n_leads={len(leads)}")

    def true_label(cid):
        base = label_map.get(cid)
        if base == "active" and cid in leaked_ids:
            return "active_leaked"
        return base or "unknown"

    # Build the CLEAN-only (leak-excluded) partial ranking for AUC:
    # score = rank position among leads (higher = better), 0 for anything
    # not in leads (tied at the bottom -- correct treatment for a top-K-
    # only ranking). Leaked actives EXCLUDED entirely from the AUC
    # calculation (neither positive nor negative -- they're not a fair
    # test of either class).
    lead_ids_in_order = [c["compound_id"] for c in leads]
    lead_rank = {cid: (len(lead_ids_in_order) - i) for i, cid in enumerate(lead_ids_in_order)}  # higher=better

    y_true = []
    y_score = []
    for cid, label in label_map.items():
        tl = true_label(cid)
        if tl == "active_leaked":
            continue  # excluded from AUC -- trivial leakage, not a fair test
        y_true.append(1 if tl == "active" else 0)
        y_score.append(lead_rank.get(cid, 0))

    clean_auc = roc_auc_score(y_true, y_score)
    n_clean_pos = sum(y_true)
    n_neg = len(y_true) - n_clean_pos
    print(f"[{our_target_key}] CLEAN ROC-AUC={clean_auc:.4f} (n_pos={n_clean_pos}, n_neg={n_neg}, "
          f"n_leaked_excluded={len(leaked_ids)})")

    # EF@1%/5% for continuity with K-284/K-285
    ef = {}
    for frac, key in [(0.01, "1pct"), (0.05, "5pct")]:
        cutoff = max(1, round(frac * n_screened))
        top = leads[:cutoff]
        hit = sum(1 for c in top if true_label(c["compound_id"]) == "active")
        recall = hit / n_clean_pos if n_clean_pos else None
        ef[key] = round(recall / frac, 2) if recall is not None else None

    return {
        "target": our_target_key,
        "known_offline_dude_auc": known_dude_auc,
        "n_screened": n_screened,
        "n_leads": len(leads),
        "n_clean_actives": n_clean_pos,
        "n_leaked_excluded": len(leaked_ids),
        "clean_roc_auc": round(clean_auc, 4),
        "clean_EF_1pct": ef["1pct"],
        "clean_EF_5pct": ef["5pct"],
        "screen_wall_s": round(screen_wall_s, 3),
    }


if __name__ == "__main__":
    results = {}
    results["dpp4"] = run_target("dude_dpp4", "dpp4", "DPP4", 0.987, "dpp4", reuse_library_id="1b4950d8")
    results["hmgcr"] = run_target("dude_hmdh", "hmgcr", "HMGCR", 0.994, "hmgcr", reuse_library_id="09593b66")
    results["abl1"] = run_target("dude_abl1", "abl1", "ABL1", 0.841, "abl1", reuse_library_id="8fb4e3cd")
    results["ache"] = run_target("dude_aces", "ache", "ACHE", 0.923, "ache")
    results["vegfr2"] = run_target("dude_vgfr2", "vegfr2", "VEGFR2", 0.893, "vegfr2")

    out_file = _OUT_DIR / "discovery_pipeline_dude_auc_correlation_result.json"
    out_file.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")

    print(f"\n\n{'='*70}\nSUMMARY: offline AUC vs live CLEAN AUC (apples-to-apples)\n{'='*70}")
    print(f"{'Target':10s} {'Offline AUC':>12s} {'Live Clean AUC':>16s} {'EF@1%':>8s} {'EF@5%':>8s}")
    offline_aucs, live_aucs = [], []
    for k, r in results.items():
        if "clean_roc_auc" not in r:
            continue
        print(f"{k:10s} {r['known_offline_dude_auc']:>12.3f} {r['clean_roc_auc']:>16.4f} "
              f"{r['clean_EF_1pct']!s:>8s} {r['clean_EF_5pct']!s:>8s}")
        offline_aucs.append(r["known_offline_dude_auc"])
        live_aucs.append(r["clean_roc_auc"])

    if len(offline_aucs) >= 3:
        from scipy import stats
        pearson_r, pearson_p = stats.pearsonr(offline_aucs, live_aucs)
        spearman_r, spearman_p = stats.spearmanr(offline_aucs, live_aucs)
        print(f"\nPearson r = {pearson_r:.4f} (p={pearson_p:.4f})")
        print(f"Spearman rho = {spearman_r:.4f} (p={spearman_p:.4f})")
        with open(out_file, "r", encoding="utf-8") as f:
            saved = json.load(f)
        saved["_correlation"] = {
            "n_targets": len(offline_aucs),
            "pearson_r": round(pearson_r, 4), "pearson_p": round(pearson_p, 4),
            "spearman_rho": round(spearman_r, 4), "spearman_p": round(spearman_p, 4),
        }
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(saved, f, indent=2, default=str)
    print(f"\nSaved to {out_file}")
