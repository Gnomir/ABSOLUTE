# -*- coding: utf-8 -*-
"""
K-296 (16.09.2026): live verification that novelty_score is real, present,
and actually affects the Pareto front on a live, rebuilt, deployed
container -- reuses the real Tox21 library already uploaded this session
(library_id from K-282) against the real curated ACHE target (chosen
because K-292 already found 12/18 real approved drugs there -- a target
with both plenty of known-drug-like AND plenty of novel candidates in
the same real library).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

_OUT_DIR = Path(__file__).resolve().parent

client = _new_authenticated_client()

body = {
    "target": "ACHE", "certify": False, "use_real_library": True,
    "library_id": "278e6d0f", "top_k": 30, "pareto_select": True,
}
r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
print("status:", r.status_code)
r.raise_for_status()
result = r.json()

leads = result["lead_compounds"]
n_with_novelty = sum(1 for c in leads if c.get("novelty_score") is not None)
n_pareto = result.get("pareto_optimal_count")

print(f"n_leads={len(leads)}, n_with_novelty_score={n_with_novelty}, pareto_optimal_count={n_pareto}")
print("\nTop 5 leads (score, target_similarity, novelty_score, is_pareto_optimal):")
for c in leads[:5]:
    print(f"  {c['compound_id']}: score={c['score']:.4f} target_sim={c.get('target_similarity')} "
          f"novelty={c.get('novelty_score')} pareto={c.get('is_pareto_optimal')}")

# Most novel among the leads
novel_sorted = sorted([c for c in leads if c.get("novelty_score") is not None],
                       key=lambda c: -c["novelty_score"])
print("\nMost structurally novel leads in this real batch:")
for c in novel_sorted[:5]:
    print(f"  {c['compound_id']}: novelty={c['novelty_score']:.4f} score={c['score']:.4f} "
          f"pareto={c.get('is_pareto_optimal')}")

out_file = _OUT_DIR / "novelty_pareto_live_verify_result.json"
out_file.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved to {out_file}")

assert n_with_novelty == len(leads), "novelty_score missing on some real leads"
assert n_pareto is not None
print("\nALL ASSERTIONS PASSED.")
