# -*- coding: utf-8 -*-
"""
K-282 (15.09.2026, audit/findings/K.md): first live end-to-end run of the
full 6-stage Discovery Pipeline (api/routes/pharma_discovery.py) against a
real, deployed absolute-api container -- for the new candidate referat
"Discovery O(1) Oracle + sqrt(N)-sampling + ADMET + Certificate +
Verification". tests/unit/test_pharma_discovery.py already exists but is
a mocked unit-test file; no experiments/ script has run this pipeline live
before.

Real Tox21 compounds (7831, already used throughout this session's
prefilter work) are uploaded via POST /pharma/library/upload into a real
compound_library row, then POST /pharma/discovery/screen is called with
use_real_library=True and a real curated target (EGFR -- DUD-E-validated,
AUC=0.943, core/target_prefilter_validation.py) so the pipeline actually
exercises data_source="real_compound_library" and
used_target_aware_sampling=True, not the synthetic demonstration branch.

Honest scope: Tox21 is a general toxicology screening panel, NOT a
curated set of known EGFR actives -- this run verifies the MECHANICS of
all 6 stages firing for real on real data (real timing, real ADMET
output, real certificate), not a recall/enrichment claim against known
actives. That claim is instead grounded in the ALREADY-REAL K-178..K-182
recall curve (111 real curated targets, scripts/sweep_production_recall_
config.py) and the DUD-E/LIT-PCBA external validation
(core/target_prefilter_validation.py) -- both cited directly in the
referat, not recomputed here.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import (
    load_tox21_subset, _new_authenticated_client,
)

_OUT_DIR = Path(__file__).resolve().parent

client = _new_authenticated_client()

# ── Step 1: upload real Tox21 compounds into a real compound_library row ──
# /pharma/library/upload requires a "name,smiles" header (not "id,smiles",
# which is what /pharma/prefilter/upload uses) -- same real Tox21 rows,
# just the header renamed to match this endpoint's real schema.
raw_csv_bytes, actual_n = load_tox21_subset(10**9)  # all unique real Tox21 rows
raw_lines = raw_csv_bytes.decode("utf-8").split("\n", 1)
csv_bytes = ("name,smiles\n" + raw_lines[1]).encode("utf-8")
print(f"Uploading {actual_n} real Tox21 compounds to /pharma/library/upload ...")

t0 = time.perf_counter()
files = {"file": ("tox21_discovery_e2e.csv", csv_bytes, "text/csv")}
r = client.post("/pharma/library/upload", files=files)
r.raise_for_status()
upload_result = r.json()
upload_wall_s = time.perf_counter() - t0
print(f"Upload done in {upload_wall_s:.3f}s: {json.dumps(upload_result)[:300]}")

library_id = upload_result.get("library_id")

# ── Step 2: run the full 6-stage Discovery Pipeline on the real library ──
t0 = time.perf_counter()
body = {
    "target": "EGFR",
    "certify": True,
    "use_real_library": True,
    "library_id": library_id,
    "include_ai_components": True,
    "include_gap_analysis": True,
}
r = client.post("/pharma/discovery/screen", json=body, timeout=120.0)
screen_wall_s = time.perf_counter() - t0

print(f"status_code={r.status_code}")
if r.status_code != 200:
    print("ERROR BODY:", r.text[:2000])
    (_OUT_DIR / "discovery_pipeline_e2e_error.json").write_text(
        json.dumps({"status_code": r.status_code, "body": r.text}, indent=2), encoding="utf-8")
    sys.exit(1)

result = r.json()
print(f"screen_wall_s={screen_wall_s:.4f}")
print(f"data_source={result.get('data_source')}")
print(f"used_target_aware_sampling={result.get('used_target_aware_sampling')}")
print(f"n_compounds={result.get('n_compounds')}")
print(f"n_sample={result.get('n_sample')}")
print(f"savings_pct={result.get('savings_pct')}")
print(f"n_lead_compounds={len(result.get('lead_compounds', []))}")
print(f"stage_times={result.get('stage_times')}")
print(f"certificate_status={(result.get('certificate') or {}).get('status')}")

out = {
    "upload_wall_s": upload_wall_s,
    "upload_result": upload_result,
    "screen_wall_s": screen_wall_s,
    "request_body": body,
    "response": result,
}
out_file = _OUT_DIR / "discovery_pipeline_e2e_egfr_result.json"
out_file.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
print(f"Saved full result to {out_file}")
