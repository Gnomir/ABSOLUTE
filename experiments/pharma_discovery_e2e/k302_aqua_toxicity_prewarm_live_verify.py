# -*- coding: utf-8 -*-
"""
K-302 (18.09.2026): live verification that /pharma/toxicity-predict's
first real request, right after a fresh container start, no longer pays
the ~1.65s cold-start tax (1422ms singleton init + 230ms first predict())
found live-profiling core/aqua_toxicity_predictor.py -- the module-level
_warm_predictor() call should have already paid that cost at container
startup, so the FIRST live HTTP request should already be fast.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

client = _new_authenticated_client()

t0 = time.perf_counter()
r = client.post("/pharma/toxicity-predict", json={"smiles": "CCO"}, timeout=30.0)
elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
r.raise_for_status()
print(f"toxicity-predict request time: {elapsed_ms} ms")
print(f"status: {r.status_code}")
result = r.json()
print(f"n_predictions: {len(result.get('predictions', {}))}")
print(f"model_info.validation_macro_roc_auc: "
      f"{result.get('model_info', {}).get('validation_macro_roc_auc')}")

if elapsed_ms < 500:
    print("PASS: request completed well under the ~1.65s cold-start "
          "cost -- warm-up worked.")
else:
    print("WARNING: request took longer than expected -- warm-up may "
          "not have run.")
