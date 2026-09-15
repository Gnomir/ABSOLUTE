# -*- coding: utf-8 -*-
"""
K-290 (15.09.2026): does the SAME blind DUD-E recall test give a
comparable result through the Batch Grover Pre-Filter (api/utils/
prefilter_jobs.py, Stage 3 Target-Aware Tanimoto) instead of the
Discovery Pipeline (api/routes/pharma_discovery.py, already validated
K-282-287)? Same real, already-downloaded DPP4 set (533 actives +
9467 stratified decoys, K-284/286), same leak-exclusion, same clean-
AUC methodology -- but through /pharma/prefilter/upload with
curated_target="dpp4" instead of /pharma/discovery/screen.

Real architectural difference, expected and disclosed up front: the
pre-filter applies Stage 0/1/2 property/spatial/3D gates BEFORE Stage 3
similarity scoring -- a candidate that fails Lipinski/PAINS/3D checks
never reaches Stage 3 at all and is simply absent from final_results,
unlike Discovery Pipeline's Stage 2 which ranks the ENTIRE real_total
pool by pure Tanimoto similarity with no property pre-gate. This could
legitimately reject some real decoys (expected, may help) but also some
real actives (a real recall cost not present in the Discovery Pipeline
path) -- measured here, not assumed.
min_score=0.0 and top_k=None (unlimited) used so only the architecture's
own gates determine survival, not an artificial score/count cap.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client
from sklearn.metrics import roc_auc_score

_TEMP = Path("C:/Users/Lenovo/AppData/Local/Temp")
_OUT_DIR = Path(__file__).resolve().parent

# Reuse the EXACT same stratified DPP4 CSV + label map + leak list as
# K-284/286/287 -- the SAME 10000-compound pool (533 actives + 9467
# stratified decoys), for a true apples-to-apples comparison against the
# Discovery Pipeline results.
csv_path = _TEMP / "dude_dpp4_stratified_prefilter.csv"  # "id,smiles" header -- pharma_prefilter.py's own required column name, not "name" (that's the library-upload convention)
label_map = json.load(open(_TEMP / "dude_dpp4_label_map_stratified.json", encoding="utf-8"))
leaked_ids = set(json.load(open(_TEMP / "dude_dpp4_leak_check.json", encoding="utf-8"))["leaked"])
csv_bytes = csv_path.read_bytes()
print(f"Uploading {len(csv_bytes)} bytes (same stratified DPP4 set as K-284/286)")

client = _new_authenticated_client()

t0 = time.perf_counter()
files = {"file": ("dude_dpp4_stratified.csv", csv_bytes, "text/csv")}
data = {
    "min_score": 0.0,
    # top_k=10000 = the endpoint's own max (le=10_000) = exactly this
    # test's full library size, so it cannot truncate anything beyond
    # what Stage 0-2's own gates already do (the Form field's real
    # default is 100, not None, despite the docstring's "null=unlimited"
    # -- multipart Form fields can't carry an explicit null the way a
    # JSON body could, so the explicit max is the honest way to ask for
    # "don't cap further" here).
    "top_k": 10000,
    "curated_target": "dpp4",
    "pharmacophore_dim_n": 78.0,
}
r = client.post("/pharma/prefilter/upload", files=files, data=data, timeout=120.0)
r.raise_for_status()
job_id = r.json()["job_id"]
print(f"job_id={job_id}, upload took {time.perf_counter()-t0:.2f}s")

t0 = time.perf_counter()
job = {}
while time.perf_counter() - t0 < 180:
    rr = client.get(f"/pharma/prefilter/jobs/{job_id}", params={"results_limit": 1000})
    job = rr.json()
    if job.get("status") in ("completed", "failed"):
        break
    time.sleep(0.3)
wait_s = time.perf_counter() - t0
print(f"status={job.get('status')} wait_s={wait_s:.2f} error={job.get('error')}")
print(f"total_input={job.get('total_input')} total_retained={job.get('total_retained')} "
      f"stage0_survivors={job.get('stage0_survivors')} stage1_survivors={job.get('stage1_survivors')}")

if job.get("status") != "completed":
    print("JOB DID NOT COMPLETE, aborting")
    sys.exit(1)

# Need ALL results, not just the first page, for a fair AUC -- refetch with a
# large enough limit/offset loop if total_retained exceeds one page.
all_results = []
offset = 0
page = 1000
while True:
    rr = client.get(f"/pharma/prefilter/jobs/{job_id}",
                     params={"results_limit": page, "results_offset": offset})
    batch = rr.json().get("results", [])
    all_results.extend(batch)
    if len(batch) < page:
        break
    offset += page
print(f"fetched {len(all_results)} total results")


def true_label(cid):
    base = label_map.get(cid)
    if base == "active" and cid in leaked_ids:
        return "active_leaked"
    return base or "unknown"


# Results are already the true final_results, sorted by score_p desc
# (per api/utils/prefilter_jobs.py's own sort). Rank position = score
# for AUC purposes; anything from the original 10000-compound library
# NOT present in final_results is tied at the bottom (same truncation
# convention as K-286/287, but here "truncation" = Stage 0/1/2 gates +
# top_k, not just top_k).
result_rank = {r["compound_id"]: (len(all_results) - i) for i, r in enumerate(all_results)}

y_true, y_score = [], []
for cid, label in label_map.items():
    tl = true_label(cid)
    if tl == "active_leaked":
        continue
    y_true.append(1 if tl == "active" else 0)
    y_score.append(result_rank.get(cid, 0))

clean_auc = roc_auc_score(y_true, y_score)
n_pos = sum(y_true)
print(f"\nPRE-FILTER clean AUC (DPP4, Stage 3 Target-Aware Tanimoto) = {clean_auc:.4f}")
print(f"n_pos={n_pos} n_neg={len(y_true)-n_pos} n_leaked_excluded={len(leaked_ids)}")
print(f"n_final_results={len(all_results)} (of {len(label_map)} uploaded)")

# How many real actives survived Stage 0/1/2 gating at all (whether or not
# top-ranked) -- the architectural-difference question.
survived_ids = set(result_rank.keys())
actives_survived = sum(1 for cid, l in label_map.items()
                        if l == "active" and cid not in leaked_ids and cid in survived_ids)
decoys_survived = sum(1 for cid, l in label_map.items() if l == "decoy" and cid in survived_ids)
n_clean_actives = sum(1 for cid, l in label_map.items() if l == "active" and cid not in leaked_ids)
n_decoys = sum(1 for l in label_map.values() if l == "decoy")
print(f"\nGate survival: {actives_survived}/{n_clean_actives} clean actives survived Stage 0-2 "
      f"({100*actives_survived/n_clean_actives:.1f}%)")
print(f"                {decoys_survived}/{n_decoys} decoys survived Stage 0-2 "
      f"({100*decoys_survived/n_decoys:.1f}%)")

out = {
    "target": "dpp4",
    "endpoint": "prefilter (Stage 3 Target-Aware Tanimoto)",
    "wait_s": round(wait_s, 2),
    "total_input": job.get("total_input"),
    "total_retained": job.get("total_retained"),
    "stage0_survivors": job.get("stage0_survivors"),
    "stage1_survivors": job.get("stage1_survivors"),
    "n_final_results": len(all_results),
    "clean_auc": round(clean_auc, 4),
    "n_clean_actives": n_pos,
    "n_leaked_excluded": len(leaked_ids),
    "clean_actives_survived_gating_pct": round(100 * actives_survived / n_clean_actives, 2),
    "decoys_survived_gating_pct": round(100 * decoys_survived / n_decoys, 2),
    "comparison": {
        "offline_auc_full_decoys": 0.9870,
        "discovery_pipeline_clean_auc_truncated": 0.9810,
        "discovery_pipeline_full_local_auc_untruncated": 0.9877,
        "prefilter_clean_auc": round(clean_auc, 4),
    },
}
out_file = _OUT_DIR / "prefilter_dude_auc_comparison_result.json"
out_file.write_text(json.dumps(out, indent=2), encoding="utf-8")
print(f"\nSaved to {out_file}")
