# -*- coding: utf-8 -*-
"""
K-384 (22.09.2026): live verification that flipping soft_margin_gating's
default to True actually changes production behavior for callers who don't
pass the parameter at all -- not just for callers who explicitly opt in
(already proven by K-298's own live-verify). Reuses the exact same real
7831-compound Tox21 library and /pharma/prefilter/upload endpoint K-298
used, for a direct, apples-to-apples before/after.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

_TOX21_CSV = Path("D:/A.B.S.O.L.U.T.E/ABSOLUTE_COLAB/data/tox21/tox21.csv")

rows = []
with open(_TOX21_CSV, encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        smi = (row.get("smiles") or "").strip()
        mol_id = (row.get("mol_id") or "").strip()
        if smi:
            rows.append((mol_id, smi))
print(f"Loaded {len(rows)} real Tox21 compounds")

csv_bytes = ("\n".join(["id,smiles"] + [f"{cid},{smi}" for cid, smi in rows]) + "\n").encode("utf-8")
client = _new_authenticated_client()


def run_prefilter(data: dict) -> dict:
    r = client.post(
        "/pharma/prefilter/upload",
        files={"file": ("tox21_7831.csv", csv_bytes, "text/csv")},
        data=data,
    )
    r.raise_for_status()
    job_id = r.json()["job_id"]
    for i in range(120):
        time.sleep(1.0)
        jr = client.get(f"/pharma/prefilter/jobs/{job_id}", params={"results_limit": 5})
        jr.raise_for_status()
        job = jr.json()
        if job["status"] in ("completed", "failed"):
            return job
    raise TimeoutError("job did not complete in time")


print("\n=== NO PARAMETER PASSED (real caller who never heard of this flag) ===")
default_run = run_prefilter({"min_score": "0.0", "top_k": "10000"})
print(f"stage0_survivors={default_run['stage0_survivors']}, total_retained={default_run['total_retained']}")

print("\n=== EXPLICIT soft_margin_gating=false (old hard-cutoff behavior) ===")
explicit_false = run_prefilter({"min_score": "0.0", "top_k": "10000", "soft_margin_gating": "false"})
print(f"stage0_survivors={explicit_false['stage0_survivors']}, total_retained={explicit_false['total_retained']}")

print("\n=== EXPLICIT soft_margin_gating=true (should match no-param run) ===")
explicit_true = run_prefilter({"min_score": "0.0", "top_k": "10000", "soft_margin_gating": "true"})
print(f"stage0_survivors={explicit_true['stage0_survivors']}, total_retained={explicit_true['total_retained']}")

print(f"\nDefault (no param) matches explicit true: "
      f"{default_run['stage0_survivors'] == explicit_true['stage0_survivors']}")
recovered = default_run["stage0_survivors"] - explicit_false["stage0_survivors"]
print(f"Real Stage 0 survivors recovered by the new default vs explicit false: {recovered} "
      f"({100*recovered/explicit_false['stage0_survivors']:.2f}% more)")

out = {
    "no_param_default": {"stage0_survivors": default_run["stage0_survivors"], "total_retained": default_run["total_retained"]},
    "explicit_false": {"stage0_survivors": explicit_false["stage0_survivors"], "total_retained": explicit_false["total_retained"]},
    "explicit_true": {"stage0_survivors": explicit_true["stage0_survivors"], "total_retained": explicit_true["total_retained"]},
    "default_matches_explicit_true": default_run["stage0_survivors"] == explicit_true["stage0_survivors"],
    "recovered_vs_old_default": recovered,
}
out_file = Path("D:/A.B.S.O.L.U.T.E/experiments/prefilter_recall/k384_soft_margin_default_verify_result.json")
out_file.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved to {out_file}")
