# -*- coding: utf-8 -*-
"""
K-294 (15.09.2026): live E2E verification of the unified Discovery+
Pre-Filter pipeline (/pharma/discovery/unified/upload) against a real,
freshly rebuilt, deployed `api` Docker container -- Level 2 of
WORK_DISCIPLINE.md's 4-level readiness check (Level 1, unit tests, was
already 183/183 green before this run).

Real molecules (aspirin, caffeine -- already proven in tests/unit/
test_pharma_prefilter.py to survive Stage 0-2), curated_target=egfr,
certify=true. Confirms the merged response carries fields from BOTH
systems and a real EU AI Act certificate.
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
_OUT_DIR = Path(__file__).resolve().parent

csv_bytes = ("id,smiles\nmol_1,{}\nmol_2,{}\n".format(ASPIRIN, CAFFEINE)).encode("utf-8")

client = _new_authenticated_client()

r = client.post(
    "/pharma/discovery/unified/upload",
    files={"file": ("aspirin_caffeine.csv", csv_bytes, "text/csv")},
    data={"target": "egfr", "certify": "true", "min_score": "0.5", "top_k": "10"},
)
print("UPLOAD status:", r.status_code, r.text[:500])
r.raise_for_status()
job_id = r.json()["job_id"]
print("job_id:", job_id)

for i in range(30):
    time.sleep(1.0)
    jr = client.get(f"/pharma/discovery/unified/jobs/{job_id}")
    jr.raise_for_status()
    job = jr.json()
    print(f"  poll {i+1}: status={job['status']}")
    if job["status"] in ("completed", "failed"):
        break

print("\n" + "=" * 70)
print("FINAL JOB STATE")
print("=" * 70)
print(json.dumps(job, indent=2, ensure_ascii=False)[:6000])

out_file = _OUT_DIR / "unified_pipeline_live_verify_result.json"
out_file.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved to {out_file}")

assert job["status"] == "completed", f"job did not complete: {job['status']} / {job.get('error')}"
assert job["total_retained"] and job["total_retained"] > 0, "no leads returned"
assert job["eu_ai_act_certificate"] is not None, "certify=true but no certificate"
for lead in job["results"]:
    assert lead["delta_g_kcal_mol"] is not None, "missing prefilter-origin field delta_g_kcal_mol"
    assert lead["admet"] is not None, "missing Discovery-origin field admet"
    assert lead["ic50_nm"] is not None, "missing Discovery-origin field ic50_nm"
    assert lead["potency_class"] is not None, "missing Discovery-origin field potency_class"
    assert lead["qed_score"] is not None, "missing Discovery-origin field qed_score"
print("\nALL ASSERTIONS PASSED: merged output carries both prefilter and Discovery fields + real certificate.")
