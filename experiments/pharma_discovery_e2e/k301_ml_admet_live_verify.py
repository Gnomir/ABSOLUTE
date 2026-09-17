# -*- coding: utf-8 -*-
"""
K-301 (18.09.2026): live verification that the real, trained hERG/DILI/CNS
ML models (core/dili_herg_predictor.py, core/cns_penetration_predictor.py)
are actually wired into the deployed Discovery Pipeline container's
/pharma/discovery/screen endpoint, not just green in unit tests against
the same in-process model instance.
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

body = {"target": "egfr", "certify": False, "use_real_library": True,
        "library_id": "278e6d0f", "top_k": 10}

t0 = time.perf_counter()
r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
r.raise_for_status()
elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
result = r.json()

leads = result["lead_compounds"]
print(f"n_leads={len(leads)}, total_request_ms={elapsed_ms}")

ml_count = sum(1 for c in leads if c.get("herg_risk_source") == "ml")
print(f"leads with herg_risk_source=='ml': {ml_count}/{len(leads)}")

for c in leads[:5]:
    print(
        f"  {c['compound_id']}: herg_risk={c.get('herg_risk')} "
        f"(source={c.get('herg_risk_source')}, p={c.get('p_herg_blocker')}) "
        f"hepatotoxicity_risk={c.get('hepatotoxicity_risk')} (p_dili={c.get('p_dili')}) "
        f"bbb_class={c.get('bbb_class')} (p_bbb_plus={c.get('p_bbb_plus')})"
    )

missing_fields = [
    key for key in ("herg_risk_source", "p_herg_blocker", "hepatotoxicity_risk",
                     "p_dili", "bbb_class", "p_bbb_plus")
    if any(key not in c for c in leads)
]
print(f"missing fields across any lead: {missing_fields}")

out_file = _OUT_DIR / "k301_ml_admet_live_verify_result.json"
out_file.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved to {out_file}")
