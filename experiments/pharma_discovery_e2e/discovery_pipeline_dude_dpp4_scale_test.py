# -*- coding: utf-8 -*-
"""
K-284 (15.09.2026): real-scale, blind-label live verification of the full
Discovery Pipeline against a FRESH, genuinely new (not previously used
this session) real dataset -- partner: "Кинути усі сили... знайти
найкращу молекулу... без докінгу... результат, який найкращий і єдиний
з усіх існуючих."

Real, honest scope-setting up front: this is NOT a billion-compound test
(no such dataset is obtainable/processable live in this session) and this
does NOT claim to beat every published virtual-screening platform on
identical data (that would require reproducing their exact pipelines on
identical inputs, not feasible here). What IS real and feasible: a
genuinely NEW, freshly downloaded (today, from dude.docking.org -- the
same public academic resource K-198 used) real dataset -- DUD-E's DPP4
target, 533 real active compounds (real ChEMBL IDs, IC50<=100nM) mixed
BLIND with 40,950 real property-matched decoys (41,483 total, none of
which were used anywhere else this session) -- pushed through the LIVE,
deployed 6-stage Discovery Pipeline (not the offline scoring-only script
K-198 used), to see whether the pipeline's own top-ranked "best molecule"
picks from the REAL actives vs the REAL decoys, and computes a real,
live, end-to-end recall/enrichment number the K-198 offline script never
produced (that script tested the SCORING FORMULA in isolation, never the
live upload->Precognition->scoring->ADMET pipeline as a whole).

Leakage disclosed: 24 of 533 (4.5%) DUD-E actives have an EXACT Morgan-
fingerprint match against the curated DPP4 reference set already used
for scoring (checked separately, see K-284 in audit/findings/K.md) --
those results are flagged, not hidden.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

_OUT_DIR = Path(__file__).resolve().parent
# K-284 revision: the initial "actives-first" CSV silently lost most of the
# real decoy population to api/routes/pharma_library.py's _MAX_ROWS_PER_
# UPLOAD=10_000 cap (a real, previously undocumented limitation, found live
# -- see audit/findings/K.md K-284). This stratified version keeps all 533
# real actives plus an evenly-strided (not prefix-truncated) representative
# sample of the real decoy population, so the tested set is honestly
# representative of the full 41,483-compound real DUD-E DPP4 dataset.
_CSV_PATH = "C:/Users/Lenovo/AppData/Local/Temp/dude_dpp4_labeled_stratified.csv"
_LABEL_MAP_PATH = "C:/Users/Lenovo/AppData/Local/Temp/dude_dpp4_label_map_stratified.json"

client = _new_authenticated_client()

import os
_REUSE_LIBRARY_ID = os.environ.get("REUSE_LIBRARY_ID")

if _REUSE_LIBRARY_ID:
    library_id = _REUSE_LIBRARY_ID
    upload_wall_s = 0.0
    upload_result = {"reused_library_id": library_id}
    print(f"Reusing existing library_id={library_id} (no re-upload)")
else:
    # ── Step 1: upload the real, blind-labeled DUD-E DPP4 set ──
    csv_bytes = Path(_CSV_PATH).read_bytes()
    print(f"Uploading real DUD-E DPP4 set: {len(csv_bytes)} bytes")

    t0 = time.perf_counter()
    files = {"file": ("dude_dpp4_labeled_full.csv", csv_bytes, "text/csv")}
    r = client.post("/pharma/library/upload", files=files, timeout=180.0)
    r.raise_for_status()
    upload_result = r.json()
    upload_wall_s = time.perf_counter() - t0
    print(f"Upload done in {upload_wall_s:.3f}s: {json.dumps(upload_result)[:300]}")

    library_id = upload_result.get("library_id")

# ── Step 2: run the full Discovery Pipeline, targeting the real DPP4 ──
t0 = time.perf_counter()
body = {
    "target": "DPP4",
    "certify": False,
    "use_real_library": True,
    "library_id": library_id,
}
r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
screen_wall_s = time.perf_counter() - t0

if r.status_code != 200:
    print(f"ERROR {r.status_code}: {r.text[:2000]}")
    sys.exit(1)

result = r.json()
leads = result.get("lead_compounds", [])
print(f"screen_wall_s={screen_wall_s:.4f}")
print(f"data_source={result.get('data_source')}")
print(f"n_screened={result.get('n_screened')}")
print(f"n_evaluated={result.get('n_evaluated')}")
print(f"n_leads={len(leads)}")
print(f"stage_times_ms={result.get('stage_times_ms')}")

# ── Step 3: score against REAL ground-truth labels (blind to the pipeline) ──
label_map = json.load(open(_LABEL_MAP_PATH, encoding="utf-8"))

# K-284 leak-awareness (found live, same run): a real fraction of DUD-E
# actives are EXACT Morgan-fingerprint duplicates of the curated reference
# set used for scoring -- those get a trivially guaranteed
# target_similarity=1.0. Loaded here so recall can be reported BOTH
# raw and leak-excluded (clean-only), same discipline as the original
# K-198 dude_ache_validation.py's reference_set_leakage_check.
leak_check_path = Path("C:/Users/Lenovo/AppData/Local/Temp/dude_dpp4_leak_check.json")
leaked_ids = set(json.load(open(leak_check_path, encoding="utf-8"))["leaked"]) if leak_check_path.exists() else set()


def _true_label(compound_id: str) -> str:
    base = label_map.get(compound_id)
    if base == "active" and compound_id in leaked_ids:
        return "active_leaked"
    return base or "unknown"


top_n_checks = [1, 5, 10, 50, 100, 200, 500, 1000, len(leads)]
recall_report = {}
n_actives_total = sum(1 for v in label_map.values() if v == "active")
n_clean_actives_total = n_actives_total - len(leaked_ids)
for n in top_n_checks:
    top = leads[:n]
    labels = [_true_label(c["compound_id"]) for c in top]
    n_active_leaked = sum(1 for l in labels if l == "active_leaked")
    n_active_clean = sum(1 for l in labels if l == "active")
    n_active_total_in_top = n_active_leaked + n_active_clean
    recall_report[f"top_{n}"] = {
        "n_active_total_in_top": n_active_total_in_top,
        "n_active_leaked_in_top": n_active_leaked,
        "n_active_clean_in_top": n_active_clean,
        "pct_of_top_that_are_active": round(100 * n_active_total_in_top / len(top), 2) if top else None,
        "pct_of_top_that_are_clean_active": round(100 * n_active_clean / len(top), 2) if top else None,
        "raw_recall_pct_of_all_actives": round(100 * n_active_total_in_top / n_actives_total, 2),
        "clean_recall_pct_of_clean_actives": round(100 * n_active_clean / n_clean_actives_total, 2) if n_clean_actives_total else None,
    }

print(f"\nn_actives_total={n_actives_total}  n_leaked={len(leaked_ids)}  n_clean_actives={n_clean_actives_total}")
print("\n=== REAL GROUND-TRUTH RECALL, RAW vs LEAK-EXCLUDED (clean) ===")
for k, v in recall_report.items():
    print(f"  {k}: {v}")

# First clean (non-leaked) active in the ranked list -- the genuinely
# meaningful "best molecule found blind" result.
first_clean_rank = None
for i, c in enumerate(leads):
    if _true_label(c["compound_id"]) == "active":
        first_clean_rank = i + 1
        first_clean = c
        break
if first_clean_rank:
    print(f"\n=== FIRST CLEAN (non-leaked) ACTIVE: rank {first_clean_rank} of {len(leads)} ===")
    print(json.dumps(first_clean, indent=2)[:600])

print("\n=== TOP 20 LEADS WITH REAL LABELS (leak-flagged) ===")
for c in leads[:20]:
    label = _true_label(c["compound_id"])
    print(f"  {c['compound_id']:20s} label={label:14s} sim={c.get('target_similarity'):.3f} "
          f"score={c.get('score'):.3f} ic50nm={c.get('ic50_nm'):.3f} potency={c.get('potency_class')}")

out = {
    "upload_wall_s": upload_wall_s,
    "upload_result": upload_result,
    "screen_wall_s": screen_wall_s,
    "n_actives_total_in_library": n_actives_total,
    "n_leaked_actives": len(leaked_ids),
    "n_clean_actives_total": n_clean_actives_total,
    "n_decoys_total_in_library": sum(1 for v in label_map.values() if v == "decoy"),
    "recall_report": recall_report,
    "first_clean_active_rank": first_clean_rank,
    "first_clean_active": first_clean if first_clean_rank else None,
    "all_leads_with_labels": [
        {**c, "ground_truth_label": _true_label(c["compound_id"])}
        for c in leads
    ],
    "full_response_metadata": {k: v for k, v in result.items() if k != "lead_compounds"},
}
out_file = _OUT_DIR / "discovery_pipeline_dude_dpp4_scale_test_result.json"
out_file.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
print(f"\nSaved to {out_file}")
