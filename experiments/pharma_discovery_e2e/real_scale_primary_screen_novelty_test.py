# -*- coding: utf-8 -*-
"""
K-296 real-scale test (18.09.2026): partner's request -- "проведемо тест
на реальний процес певинного відсіву. Знайти ліки для невідомих сполук"
(run a real primary-screening process test; find medicines for unknown
compounds). First real-scale (7831 real compounds, not 2-3 toy molecules)
live run of the unified 9-stage pipeline's own CSV upload endpoint
(/pharma/discovery/unified/upload) -- prior unified-pipeline live tests
this session only used a handful of molecules to prove wiring.

Real Tox21 library (7831 real compounds, ABSOLUTE_COLAB/data/tox21/
tox21.csv) -> full 9-stage cascade against a real curated target (ACHE,
same target K-296's earlier live test used, for direct comparability)
-> pareto_select=True. Reports the real primary->final funnel AND
specifically surfaces the candidates that are BOTH target-relevant
(non-trivial target_similarity) AND structurally novel (high
novelty_score vs all 2111 known approved drugs) among the Pareto-optimal
set -- real candidates for "medicine that doesn't exist yet", not just
re-discovered known drugs.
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
_TARGET = "ache"

# ── Build a real id,smiles CSV from the real Tox21 dataset ─────────────────
rows = []
with open(_TOX21_CSV, encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        smi = (row.get("smiles") or "").strip()
        mol_id = (row.get("mol_id") or "").strip()
        if smi:
            rows.append((mol_id, smi))
print(f"Loaded {len(rows)} real Tox21 compounds")

csv_lines = ["id,smiles"] + [f"{cid},{smi}" for cid, smi in rows]
csv_bytes = ("\n".join(csv_lines) + "\n").encode("utf-8")
print(f"CSV payload: {len(csv_bytes) / 1024:.1f} KB")

client = _new_authenticated_client()

t0 = time.time()
r = client.post(
    "/pharma/discovery/unified/upload",
    files={"file": ("tox21_7831.csv", csv_bytes, "text/csv")},
    data={
        "target": _TARGET, "certify": "false", "min_score": "0.85",
        "top_k": "3000", "pareto_select": "true",
    },
)
print("UPLOAD status:", r.status_code, r.text[:300])
r.raise_for_status()
job_id = r.json()["job_id"]
print(f"job_id={job_id}, upload took {time.time()-t0:.1f}s")

job = None
for i in range(180):
    time.sleep(2.0)
    jr = client.get(f"/pharma/discovery/unified/jobs/{job_id}", params={"results_limit": 1000})
    jr.raise_for_status()
    job = jr.json()
    if job["status"] in ("completed", "failed"):
        break
    if i % 5 == 0:
        print(f"  poll {i}: status={job['status']}")

print(f"\n{'='*70}\nFUNNEL (primary -> final)\n{'='*70}")
print(f"status: {job['status']}")
print(f"total_input: {job['total_input']}")
print(f"stage0_survivors: {job['stage0_survivors']}")
print(f"stage1_survivors: {job['stage1_survivors']}")
print(f"stage2_survivors (into target-aware ranking + Discovery scoring): {job['stage2_survivors']}")
print(f"total_retained (final leads): {job['total_retained']}")
print(f"pareto_optimal_count: {job['pareto_optimal_count']}")
print(f"stage_times_ms: {json.dumps(job.get('stage_times_ms'))}")

leads = job["results"]
pareto_leads = [l for l in leads if l.get("is_pareto_optimal")]
print(f"\nLeads returned this call (results_limit=1000): {len(leads)}, of which Pareto-optimal: {len(pareto_leads)}")

# ── Real candidates: target-relevant AND structurally novel ────────────────
_MIN_TARGET_SIM = 0.4
_MIN_NOVELTY = 0.5
candidates = [
    l for l in pareto_leads
    if l.get("target_similarity") is not None and l["target_similarity"] >= _MIN_TARGET_SIM
    and l.get("novelty_score") is not None and l["novelty_score"] >= _MIN_NOVELTY
]
candidates.sort(key=lambda l: -l["target_similarity"])

print(f"\n{'='*70}\nCANDIDATES: target-relevant (sim>={_MIN_TARGET_SIM}) AND novel (novelty>={_MIN_NOVELTY}), Pareto-optimal\n{'='*70}")
print(f"Found {len(candidates)} such real candidates among this page's Pareto-optimal leads")
for c in candidates[:15]:
    print(f"  {c['compound_id']}: target_sim={c['target_similarity']:.4f} novelty={c['novelty_score']:.4f} "
          f"score={c['score']:.4f} potency={c.get('potency_class')} qed={c.get('qed_score')} "
          f"herg={c.get('herg_risk')} smiles={c.get('smiles')}")

out_file = _OUT_DIR / "real_scale_primary_screen_novelty_test_result.json"
out_file.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved full job to {out_file}")

candidates_out = _OUT_DIR / "real_scale_primary_screen_novelty_candidates.json"
candidates_out.write_text(json.dumps(candidates, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved {len(candidates)} novel-relevant candidates to {candidates_out}")
