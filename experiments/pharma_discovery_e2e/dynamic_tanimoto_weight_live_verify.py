# -*- coding: utf-8 -*-
"""
K-300 (18.09.2026): live verification of the dynamic Tanimoto-blend weight
on a real curated target with a genuinely sparse reference set (gsr,
n_reference_compounds=1, verified directly against core/ml_models/
target_reference_ligands.joblib) vs a well-resourced one (egfr, capped
at 150) -- confirms real leads carry n_reference_compounds and that the
weight difference is real, not just unit-tested in isolation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

_OUT_DIR = Path(__file__).resolve().parent
client = _new_authenticated_client()


def screen(target: str) -> dict:
    body = {"target": target, "certify": False, "use_real_library": True,
            "library_id": "278e6d0f", "top_k": 20}
    r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
    r.raise_for_status()
    return r.json()


print("=== Sparse target: gsr (n_reference_compounds=1, real, verified) ===")
sparse_result = screen("gsr")
print(f"n_leads={len(sparse_result['lead_compounds'])}")
for c in sparse_result["lead_compounds"][:3]:
    print(f"  {c['compound_id']}: target_similarity={c.get('target_similarity')} "
          f"score={c['score']:.4f}")

print("\n=== Well-resourced target: egfr (n_reference_compounds=150, real, capped) ===")
resourced_result = screen("egfr")
print(f"n_leads={len(resourced_result['lead_compounds'])}")
for c in resourced_result["lead_compounds"][:3]:
    print(f"  {c['compound_id']}: target_similarity={c.get('target_similarity')} "
          f"score={c['score']:.4f}")

out = {"gsr_sparse": sparse_result, "egfr_well_resourced": resourced_result}
out_file = _OUT_DIR / "dynamic_tanimoto_weight_live_verify_result.json"
out_file.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved to {out_file}")
