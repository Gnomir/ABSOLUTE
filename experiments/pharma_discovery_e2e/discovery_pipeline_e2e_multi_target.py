# -*- coding: utf-8 -*-
"""
K-283 (15.09.2026): replication check for K-282's Erlotinib/Gefitinib
finding -- partner: "Спробуй знайти нові бази... це може бути випадок"
(try to find new data; the earlier finding could be a coincidence).

Cheapest, most direct replication: re-run the SAME live Discovery
Pipeline against the SAME already-uploaded real Tox21 library
(library_id from K-282's run, still in compound_library -- no new
upload needed) but against several OTHER DUD-E-validated curated
targets. If real, independently-identifiable approved drugs for THOSE
targets also surface at the top, the phenomenon is general, not a
fluke specific to EGFR/Erlotinib/Gefitinib.

Targets chosen: all curated (core/target_reference_screening.py) AND
DUD-E-externally-validated (core/target_prefilter_validation.py), with
well-known real approved inhibitors:
  - abl1  (DUD-E AUC=0.841, weaker target) -- Imatinib/Dasatinib/Nilotinib
  - braf  (DUD-E AUC=0.973, strong target) -- Vemurafenib/Dabrafenib/Encorafenib
  - vegfr2 (DUD-E AUC=0.893) -- Sorafenib/Sunitinib/Axitinib/Pazopanib
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

_OUT_DIR = Path(__file__).resolve().parent
_LIBRARY_ID = "278e6d0f"  # from K-282's discovery_pipeline_e2e.py run -- real, already-uploaded 7831 Tox21 compounds

client = _new_authenticated_client()

targets = ["abl1", "braf", "vegfr2"]
all_results = {}

for target in targets:
    print(f"\n=== target={target} ===")
    t0 = time.perf_counter()
    body = {
        "target": target,
        "certify": False,
        "use_real_library": True,
        "library_id": _LIBRARY_ID,
    }
    r = client.post("/pharma/discovery/screen", json=body, timeout=120.0)
    wall_s = time.perf_counter() - t0
    if r.status_code != 200:
        print(f"ERROR {r.status_code}: {r.text[:500]}")
        all_results[target] = {"error": r.text[:500], "status_code": r.status_code}
        continue
    result = r.json()
    leads = result.get("lead_compounds", [])
    print(f"wall_s={wall_s:.3f} data_source={result.get('data_source')} "
          f"n_screened={result.get('n_screened')} n_evaluated={result.get('n_evaluated')} "
          f"n_leads={len(leads)}")
    top5 = leads[:5]
    for c in top5:
        print(f"  {c['compound_id']:12s} sim={c.get('target_similarity'):.3f} "
              f"score={c.get('score'):.3f} ic50nm={c.get('ic50_nm'):.3f} "
              f"potency={c.get('potency_class')} smiles={c['smiles'][:60]}")
    all_results[target] = {
        "wall_s": wall_s,
        "data_source": result.get("data_source"),
        "n_screened": result.get("n_screened"),
        "n_evaluated": result.get("n_evaluated"),
        "n_leads": len(leads),
        "top10_leads": leads[:10],
    }

out_file = _OUT_DIR / "discovery_pipeline_e2e_multi_target_result.json"
out_file.write_text(json.dumps(all_results, indent=2, default=str), encoding="utf-8")
print(f"\nSaved to {out_file}")
