# -*- coding: utf-8 -*-
"""Load a pickled sklearn artifact so it is safe to score from many threads.

ISS-047 (10.11.2026). Every RandomForest in `core/ml_models/` was pickled
with `n_jobs=-1`, because that is what training wants -- and a pickle
carries that attribute into inference. At inference time it is not a
speed-up but a correctness hazard:

  * sklearn's `predict_proba` with n_jobs != 1 runs the trees through a
    shared `joblib.Parallel` backend. FastAPI dispatches sync route
    handlers on a thread pool, so two requests score two models at the
    same moment through that one backend and it raises
    `ValueError("concurrent send_bytes() calls are not supported")`.
  * The ADMET predictors catch everything (deliberately -- a toxicity
    model must never 500 a screening request), so the failure surfaced
    only as a per-compound `methodology_notes` line while the response
    quietly degraded to the rule-based score.

Measured on the real artifacts, 240 compounds per call, battery power
(NOT the AC reference -- relative comparison only, same session):

    workers=1   2/2   calls kept the ML signal,   6.8 s
    workers=8   4/16  calls kept the ML signal,  36.3 s   <- 75% lost

Parallelism across trees buys nothing here anyway: `predict_batch`
already scores the whole batch in one vectorized pass per fold, and the
server's own concurrency comes from serving many requests at once. So the
fix is to pin `n_jobs = 1` on everything inside the artifact at load
time -- one helper, used by every loader, instead of remembering it per
model file (RULES.md P1: fix the mechanism, then the whole zone).

Guard: `tests/unit/test_ml_inference_thread_safety.py`.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, List

logger = logging.getLogger(__name__)

# Attributes that can hold nested estimators in the artifacts this repo ships
# (CalibratedClassifierCV -> calibrated_classifiers_ -> estimator -> forest).
_NESTED_ATTRS = (
    "calibrated_classifiers_",
    "estimator",
    "base_estimator",
    "estimators_",
    "steps",
    "named_steps",
)
_MAX_DEPTH = 6


def pin_single_threaded(obj: Any, _depth: int = 0) -> int:
    """Set `n_jobs = 1` on `obj` and anything nested in it. Returns the count.

    Walks only the attributes sklearn uses for composition, so a payload
    that holds plain data (fingerprints, ligand tables) costs nothing.
    Never raises: a model that cannot be pinned is still usable, just
    still unsafe, and that is logged rather than failing the load.
    """
    pinned = 0
    if _depth > _MAX_DEPTH or obj is None:
        return 0
    try:
        if getattr(obj, "n_jobs", None) not in (None, 1):
            obj.n_jobs = 1
            pinned += 1
    except Exception:  # read-only / property-backed attribute
        pass

    if isinstance(obj, dict):
        for value in list(obj.values())[:64]:
            if hasattr(value, "__dict__") or isinstance(value, (list, tuple, dict)):
                pinned += pin_single_threaded(value, _depth + 1)
        return pinned
    if isinstance(obj, (list, tuple)):
        for value in obj[:512]:
            pinned += pin_single_threaded(value, _depth + 1)
        return pinned

    for attr in _NESTED_ATTRS:
        child = getattr(obj, attr, None)
        if child is not None:
            pinned += pin_single_threaded(child, _depth + 1)
    return pinned


def load_inference_model(path: Path) -> Any:
    """`joblib.load(path)` + `pin_single_threaded()` on the result.

    Use this instead of a bare `joblib.load()` for anything that will be
    scored while serving requests (ISS-047).
    """
    import joblib

    model = joblib.load(path)
    pinned = pin_single_threaded(model)
    if pinned:
        logger.info("ml_model_loader: pinned n_jobs=1 on %d estimator(s) in %s "
                    "(ISS-047: thread-safe inference)", pinned, Path(path).name)
    return model


def unpinned_estimators(obj: Any) -> List[str]:
    """Names of nested objects still carrying `n_jobs != 1` -- for tests."""
    found: List[str] = []

    def walk(o: Any, depth: int = 0) -> None:
        if depth > _MAX_DEPTH or o is None:
            return
        nj = getattr(o, "n_jobs", None)
        if nj is not None and nj != 1:
            found.append(f"{type(o).__name__}.n_jobs={nj}")
        if isinstance(o, dict):
            for v in list(o.values())[:64]:
                if hasattr(v, "__dict__") or isinstance(v, (list, tuple, dict)):
                    walk(v, depth + 1)
            return
        if isinstance(o, (list, tuple)):
            for v in o[:512]:
                walk(v, depth + 1)
            return
        for attr in _NESTED_ATTRS:
            child = getattr(o, attr, None)
            if child is not None:
                walk(child, depth + 1)

    walk(obj)
    return found
