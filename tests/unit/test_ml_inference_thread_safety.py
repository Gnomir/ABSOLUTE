# -*- coding: utf-8 -*-
"""ISS-047: ML ADMET must not silently degrade when requests overlap.

Every RandomForest in `core/ml_models/` was pickled with `n_jobs=-1`
(training's setting, carried into inference by the pickle). Scoring two
of them at the same moment from FastAPI's thread pool made joblib's
shared backend raise `ValueError("concurrent send_bytes() calls are not
supported")`, and because a toxicity predictor deliberately never raises,
the request quietly fell back to the rule-based score.

Measured on the real artifacts, 240 compounds per call, battery power
(relative comparison within one session, not the AC reference):

    before: workers=8 -> 4/16 calls kept the ML signal (75% lost), 36.3 s
    after:  workers=8 -> 16/16 calls kept the ML signal,            42.9 s
    (single-threaded wall also improved 6.8 s -> 3.6 s: n_jobs=-1 was
     costing thread-pool overhead on this workload, not saving time)

These tests pin the class, not the two files: any artifact added to
`core/ml_models/` later is checked too, and the predictors are kept off
bare `joblib.load`.
"""
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from core.ml_model_loader import (
    load_inference_model,
    pin_single_threaded,
    unpinned_estimators,
)

REPO = Path(__file__).resolve().parents[2]
MODEL_DIR = REPO / "core" / "ml_models"

# 6 real, valid molecules (aspirin, ibuprofen, caffeine, paracetamol,
# flavone, ethanol) -- enough to exercise a real batched forest pass.
SMILES = [
    "CC(=O)Oc1ccccc1C(=O)O",
    "CC(C)Cc1ccc(cc1)C(C)C(=O)O",
    "CN1C=NC2=C1C(=O)N(C)C(=O)N2C",
    "CC(=O)Nc1ccc(O)cc1",
    "C1=CC=C(C=C1)C2=CC(=O)c3ccccc3O2",
    "CCO",
]


def _artifacts():
    return sorted(MODEL_DIR.glob("*.joblib")) if MODEL_DIR.is_dir() else []


class TestEveryArtifactLoadsSingleThreaded:
    @pytest.mark.parametrize("path", _artifacts(), ids=lambda p: p.name)
    def test_no_estimator_keeps_n_jobs_from_training(self, path):
        model = load_inference_model(path)
        leftover = unpinned_estimators(model)
        assert not leftover, (
            f"{path.name} still carries training-time n_jobs after loading: "
            f"{leftover}. Concurrent threaded scoring then raises "
            f"'concurrent send_bytes()' and the predictor silently degrades "
            f"to its rule-based fallback (ISS-047).")


class TestPinnerIsSafeOnAnything:
    @pytest.mark.parametrize("payload", [None, {}, [], (), 0, "x", {"a": [1, 2]}])
    def test_never_raises_on_plain_data(self, payload):
        assert pin_single_threaded(payload) == 0

    def test_pins_a_nested_estimator(self):
        class Forest:
            n_jobs = -1

        class Calibrated:
            def __init__(self):
                self.estimator = Forest()

        wrapper = Calibrated()
        assert pin_single_threaded(wrapper) == 1
        assert wrapper.estimator.n_jobs == 1
        assert unpinned_estimators(wrapper) == []

    def test_detects_what_it_cannot_pin(self):
        class ReadOnly:
            @property
            def n_jobs(self):
                return -1

        obj = ReadOnly()
        pin_single_threaded(obj)  # must not raise
        assert unpinned_estimators(obj), "a model it cannot pin must stay visible"


class TestPredictorsUseTheSharedLoader:
    """The mechanism, not the instance (RULES.md P1)."""

    @pytest.mark.parametrize("rel", [
        "core/dili_herg_predictor.py",
        "core/cns_penetration_predictor.py",
    ])
    def test_no_bare_joblib_load_for_scored_models(self, rel):
        text = (REPO / rel).read_text(encoding="utf-8", errors="replace")
        # An actual load is an assignment; prose in a docstring that merely
        # mentions joblib.load() is not a call site.
        call_site = re.compile(r"=\s*joblib\.load\s*\(")
        offenders = [
            line.strip()
            for line in text.splitlines()
            if call_site.search(line) and not line.lstrip().startswith("#")
        ]
        assert not offenders, (
            f"{rel} loads a scored model with a bare joblib.load; use "
            f"core.ml_model_loader.load_inference_model so n_jobs is pinned "
            f"(ISS-047). Offending lines: {offenders}")


@pytest.mark.skipif(not _artifacts(), reason="model artifacts absent")
class TestConcurrentScoringKeepsTheMlSignal:
    def test_four_threads_all_get_real_predictions(self):
        from core import dili_herg_predictor as dh

        if not dh.models_available():
            pytest.skip("hERG/DILI artifacts not loadable in this environment")

        degraded, ok = [], []
        lock = threading.Lock()

        def work(_):
            out = dh.predict_batch(SMILES)
            notes = out[0].get("methodology_notes") or []
            failed = any("Batch prediction failed" in str(n) for n in notes)
            with lock:
                (degraded if failed else ok).append(out[0].get("p_herg_blocker"))

        with ThreadPoolExecutor(max_workers=4) as ex:
            list(ex.map(work, range(8)))

        assert not degraded, (
            f"{len(degraded)}/8 concurrent calls lost the ML signal and fell "
            f"back to rules (ISS-047)")
        assert all(p is not None for p in ok), "a successful call must carry p_herg"
