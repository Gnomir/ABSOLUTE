# -*- coding: utf-8 -*-
"""
K-298 (18.09.2026): live verification of Soft-Margin Gating on the real
Tox21 library (7831 real compounds) through /pharma/prefilter/upload --
runs the SAME real library twice (soft_margin_gating=False baseline vs
True) and compares real Stage 0 survivor counts, directly demonstrating
whether the feature recovers borderline compounds the hard cutoff drops.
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
_OUT_DIR = Path(__file__).resolve().parent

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


def run_prefilter(soft_margin_gating: bool) -> dict:
    r = client.post(
        "/pharma/prefilter/upload",
        files={"file": ("tox21_7831.csv", csv_bytes, "text/csv")},
        data={
            "min_score": "0.0", "top_k": "10000",
            "soft_margin_gating": str(soft_margin_gating).lower(),
        },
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


print("\n=== BASELINE (soft_margin_gating=False, today's hard cutoff) ===")
baseline = run_prefilter(False)
print(f"stage0_survivors={baseline['stage0_survivors']}, total_retained={baseline['total_retained']}")

print("\n=== SOFT-MARGIN GATING (soft_margin_gating=True) ===")
soft = run_prefilter(True)
print(f"stage0_survivors={soft['stage0_survivors']}, total_retained={soft['total_retained']}")

recovered_stage0 = soft["stage0_survivors"] - baseline["stage0_survivors"]
print(f"\nReal Stage 0 survivors recovered by soft-margin gating: {recovered_stage0} "
      f"({100*recovered_stage0/baseline['stage0_survivors']:.2f}% more than the hard cutoff)")

# Sample a few soft-gated survivors to show real disclosed multipliers.
print("\nSample survivors with soft_margin_multiplier < 1.0 (real borderline compounds):")
r = client.get(f"/pharma/prefilter/jobs/{soft['job_id']}", params={"results_limit": 10000})
r.raise_for_status()
full_soft = r.json()
borderline = [x for x in full_soft["results"] if x.get("soft_margin_multiplier") is not None
              and x["soft_margin_multiplier"] < 0.999]
borderline.sort(key=lambda x: x["soft_margin_multiplier"])
for x in borderline[:10]:
    print(f"  {x['compound_id']}: soft_margin_multiplier={x['soft_margin_multiplier']:.4f} "
          f"mw={x['mw']} logp={x['logp']} score_p={x['score_p']:.4f}")
print(f"\nTotal survivors with a real (non-1.0) soft-margin penalty applied: {len(borderline)}")

out = {"baseline": baseline, "soft_margin": full_soft,
       "recovered_stage0_survivors": recovered_stage0,
       "n_survivors_with_real_penalty": len(borderline)}
out_file = _OUT_DIR / "soft_margin_gating_live_verify_result.json"
out_file.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved to {out_file}")
