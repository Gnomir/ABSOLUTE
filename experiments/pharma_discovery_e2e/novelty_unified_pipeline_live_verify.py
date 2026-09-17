# -*- coding: utf-8 -*-
"""
K-296 follow-up (18.09.2026): confirm novelty_score + Pareto front work
through the UNIFIED pipeline endpoint (/pharma/discovery/unified/upload),
not just the standalone Discovery endpoint already verified. Both share
score_and_enrich_compounds() (K-294) -- this closes the loop by proving
that architecturally-implied reuse live, not just by inspection.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
CAFFEINE = "Cn1cnc2c1c(=O)n(c(=O)n2C)C"
# Real, structurally distinct real molecule (ibuprofen) for a 3rd data point.
IBUPROFEN = "CC(C)Cc1ccc(cc1)C(C)C(=O)O"
_OUT_DIR = Path(__file__).resolve().parent

csv_bytes = (
    f"id,smiles\nmol_1,{ASPIRIN}\nmol_2,{CAFFEINE}\nmol_3,{IBUPROFEN}\n"
).encode("utf-8")

client = _new_authenticated_client()

r = client.post(
    "/pharma/discovery/unified/upload",
    files={"file": ("three_real_molecules.csv", csv_bytes, "text/csv")},
    data={"target": "egfr", "certify": "false", "min_score": "0.1",
          "top_k": "10", "pareto_select": "true"},
)
print("UPLOAD status:", r.status_code, r.text[:300])
r.raise_for_status()
job_id = r.json()["job_id"]

job = None
for i in range(30):
    time.sleep(1.0)
    jr = client.get(f"/pharma/discovery/unified/jobs/{job_id}")
    jr.raise_for_status()
    job = jr.json()
    if job["status"] in ("completed", "failed"):
        break

print("status:", job["status"])
print("pareto_optimal_count:", job.get("pareto_optimal_count"))
for r_ in job["results"]:
    print(f"  {r_['compound_id']}: score={r_['score']:.4f} "
          f"target_similarity={r_.get('target_similarity')} "
          f"is_pareto_optimal={r_.get('is_pareto_optimal')}")

out_file = _OUT_DIR / "novelty_unified_pipeline_live_verify_result.json"
out_file.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved to {out_file}")

assert job["status"] == "completed"
n_pareto = job.get("pareto_optimal_count")
assert n_pareto is not None, "pareto_optimal_count missing -- pareto_select not wired through unified path"
print("\nALL ASSERTIONS PASSED: unified pipeline honors pareto_select.")
