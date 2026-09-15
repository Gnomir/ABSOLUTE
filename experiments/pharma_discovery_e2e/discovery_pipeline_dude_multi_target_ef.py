# -*- coding: utf-8 -*-
"""
K-285 (15.09.2026): hypothesis test -- does the live Discovery Pipeline's
CLEAN (leak-excluded) enrichment quality track each target's already-known
offline DUD-E ROC-AUC (core/target_prefilter_validation.py)? K-284 showed
this for DPP4 (AUC=0.987) alone; this script repeats the exact same
methodology (fresh download, blind labels, leak-check, clean EF) for two
more targets spanning the AUC range:
  - hmdh (HMGCR): DUD-E AUC=0.994 -- the strongest validated target
  - abl1: DUD-E AUC=0.841 -- one of the weakest validated targets

Prediction: clean EF@1%/EF@5% should rank hmdh > dpp4 > abl1, tracking
the offline AUC ranking (0.994 > 0.987 > 0.841). If not, the offline
scoring-formula validation does NOT predict live end-to-end behavior --
an equally important, honestly reportable outcome either way.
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
sys.path.insert(0, ".")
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

    print(f"[{our_target_key}] actives={len(actives)} decoys_all={len(decoys_all)} "
          f"decoys_sampled={len(decoys_sample)} total_rows={len(rows)} csv_bytes={out_csv.stat().st_size}")
    return out_csv, label_map


def leak_check(dude_folder: str, our_target_key: str, curated_key: str = None) -> set:
    p = joblib.load("core/ml_models/target_reference_ligands.joblib")
    entry = p["data"].get(curated_key or our_target_key)
    if entry is None:
        # K-285 self-correction: dude_folder codes (e.g. "hmdh") do not
        # always match our own curated target_reference_screening.py keys
        # (e.g. "hmgcr") -- an initial run silently reported n_leaked=0 for
        # hmdh because of exactly this mismatch (a false negative, not a
        # verified zero). Hard-fail instead of silently returning empty,
        # so a future key-name drift can never again be mistaken for "no
        # leakage found".
        raise RuntimeError(
            f"[{our_target_key}] curated key '{curated_key or our_target_key}' not found in "
            f"target_reference_ligands.joblib -- cannot honestly leak-check. "
            f"Available keys sample: {sorted(p['data'].keys())[:10]}...")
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
    print(f"[{our_target_key}] leaked={len(leaked)}")
    return leaked


def run_target(dude_folder: str, our_target_key: str, discovery_target_name: str,
               known_dude_auc: float, curated_key: str = None, reuse_library_id: str = None) -> dict:
    print(f"\n{'='*60}\n{our_target_key} (known offline DUD-E AUC={known_dude_auc})\n{'='*60}")
    csv_path, label_map = build_stratified_csv(dude_folder, our_target_key)
    leaked_ids = leak_check(dude_folder, our_target_key, curated_key=curated_key)

    client = _new_authenticated_client()
    if reuse_library_id:
        library_id = reuse_library_id
        upload_wall_s = 0.0
        print(f"[{our_target_key}] reusing library_id={library_id}")
    else:
        csv_bytes = csv_path.read_bytes()
        t0 = time.perf_counter()
        r = client.post("/pharma/library/upload",
                         files={"file": (csv_path.name, csv_bytes, "text/csv")}, timeout=180.0)
        r.raise_for_status()
        upload_result = r.json()
        upload_wall_s = time.perf_counter() - t0
        library_id = upload_result["library_id"]
        print(f"[{our_target_key}] uploaded {upload_result.get('inserted')} rows in {upload_wall_s:.2f}s, library_id={library_id}")

    t0 = time.perf_counter()
    body = {"target": discovery_target_name, "certify": False,
            "use_real_library": True, "library_id": library_id}
    r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
    screen_wall_s = time.perf_counter() - t0
    if r.status_code != 200:
        print(f"[{our_target_key}] ERROR {r.status_code}: {r.text[:500]}")
        return {"error": r.text[:500], "status_code": r.status_code}
    result = r.json()
    leads = result.get("lead_compounds", [])
    print(f"[{our_target_key}] screen_wall_s={screen_wall_s:.3f} n_screened={result.get('n_screened')} "
          f"n_evaluated={result.get('n_evaluated')} n_leads={len(leads)}")

    def true_label(cid):
        base = label_map.get(cid)
        if base == "active" and cid in leaked_ids:
            return "active_leaked"
        return base or "unknown"

    n_actives_total = sum(1 for v in label_map.values() if v == "active")
    n_clean_actives = n_actives_total - len(leaked_ids)

    clean_ef = {}
    N = len(label_map)
    for cutoff_frac, label in [(0.01, "1pct"), (0.05, "5pct"), (0.10, "10pct")]:
        cutoff = max(1, round(cutoff_frac * N))
        top = leads[:cutoff]
        n_clean_hit = sum(1 for c in top if true_label(c["compound_id"]) == "active")
        recall = n_clean_hit / n_clean_actives if n_clean_actives else None
        ef = recall / cutoff_frac if recall is not None else None
        clean_ef[label] = {"cutoff_n": cutoff, "n_clean_hit": n_clean_hit,
                            "recall_pct": round(100 * recall, 2) if recall is not None else None,
                            "EF": round(ef, 2) if ef is not None else None}

    first_clean_rank = None
    first_clean_compound = None
    for i, c in enumerate(leads):
        if true_label(c["compound_id"]) == "active":
            first_clean_rank = i + 1
            first_clean_compound = c
            break

    print(f"[{our_target_key}] n_actives_total={n_actives_total} n_leaked={len(leaked_ids)} n_clean={n_clean_actives}")
    for k, v in clean_ef.items():
        print(f"  {k}: {v}")
    print(f"  first_clean_active_rank={first_clean_rank} of {len(leads)}")

    return {
        "target": our_target_key,
        "known_offline_dude_auc": known_dude_auc,
        "upload_wall_s": upload_wall_s,
        "screen_wall_s": screen_wall_s,
        "n_screened": result.get("n_screened"),
        "n_evaluated": result.get("n_evaluated"),
        "n_leads": len(leads),
        "n_actives_total": n_actives_total,
        "n_leaked": len(leaked_ids),
        "n_clean_actives": n_clean_actives,
        "clean_enrichment_factors": clean_ef,
        "first_clean_active_rank": first_clean_rank,
        "first_clean_active": first_clean_compound,
    }


if __name__ == "__main__":
    results = {}
    results["hmdh"] = run_target("dude_hmdh", "hmdh", "HMGCR", known_dude_auc=0.994,
                                  curated_key="hmgcr", reuse_library_id="09593b66")
    results["abl1"] = run_target("dude_abl1", "abl1", "ABL1", known_dude_auc=0.841,
                                  curated_key="abl1", reuse_library_id="8fb4e3cd")

    out_file = _OUT_DIR / "discovery_pipeline_dude_multi_target_ef_result.json"
    out_file.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved to {out_file}")

    print("\n\n=== HYPOTHESIS CHECK: clean EF should track known offline DUD-E AUC ===")
    print("Target    | known AUC | clean EF@1%  | clean EF@5%")
    dpp4_ef1 = 14.93  # from K-284, already computed
    dpp4_ef5 = 17.09
    print(f"dpp4      | 0.987     | {dpp4_ef1:<12} | {dpp4_ef5}")
    for k in ["hmdh", "abl1"]:
        r = results[k]
        if "clean_enrichment_factors" in r:
            ef1 = r["clean_enrichment_factors"]["1pct"]["EF"]
            ef5 = r["clean_enrichment_factors"]["5pct"]["EF"]
            print(f"{k:9s} | {r['known_offline_dude_auc']:<9} | {ef1!s:<12} | {ef5}")
