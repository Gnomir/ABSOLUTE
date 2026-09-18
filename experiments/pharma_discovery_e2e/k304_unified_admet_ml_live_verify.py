# -*- coding: utf-8 -*-
"""
K-304 (18.09.2026): live verification that the unified 9-stage pipeline's
job results now carry K-301's ADMET ML fields (herg_risk_source,
p_herg_blocker, hepatotoxicity_risk, p_dili, bbb_class, p_bbb_plus)
through the real DB round-trip (INSERT in mark_completed -> SELECT in
get_job), on the real deployed container -- not just the in-memory unit
test, which bypasses mark_completed's actual DB write.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

_OUT_DIR = Path(__file__).resolve().parent
client = _new_authenticated_client()

csv_content = "id,smiles\nmol_1,CC(=O)Oc1ccccc1C(=O)O\nmol_2,Cn1cnc2c1c(=O)n(c(=O)n2C)C\n"

r = client.post(
    "/pharma/discovery/unified/upload",
    files={"file": ("batch.csv", csv_content, "text/csv")},
    data={"target": "egfr", "certify": "false", "cascade_depth": "full"},
    timeout=60.0,
)
r.raise_for_status()
job_id = r.json()["job_id"]
print(f"job_id={job_id}")

job = None
for _ in range(30):
    jr = client.get(f"/pharma/discovery/unified/jobs/{job_id}", timeout=30.0)
    jr.raise_for_status()
    job = jr.json()
    if job["status"] in ("completed", "failed"):
        break
    time.sleep(1.0)

print(f"status={job['status']}")
if job["status"] == "failed":
    print(f"error={job.get('error')}")
else:
    results = job["results"]
    print(f"n_results={len(results)}")
    for res in results:
        print(
            f"  {res['compound_id']}: herg_risk_source={res.get('herg_risk_source')} "
            f"p_herg_blocker={res.get('p_herg_blocker')} "
            f"hepatotoxicity_risk={res.get('hepatotoxicity_risk')} "
            f"p_dili={res.get('p_dili')} bbb_class={res.get('bbb_class')} "
            f"p_bbb_plus={res.get('p_bbb_plus')}"
        )
    missing = [k for k in ("herg_risk_source", "p_herg_blocker", "hepatotoxicity_risk",
                            "p_dili", "bbb_class", "p_bbb_plus")
               if any(k not in res for res in results)]
    print(f"missing_fields={missing}")

out_file = _OUT_DIR / "k304_unified_admet_ml_live_verify_result.json"
out_file.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved to {out_file}")
