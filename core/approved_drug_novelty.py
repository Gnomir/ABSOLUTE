# -*- coding: utf-8 -*-
"""
K-296 (16.09.2026): structural-novelty scoring vs. ALL known approved drugs.

K-295's exploratory analysis found that target-aware Tanimoto scoring
(core/target_reference_screening.py) ranks by similarity to KNOWN curated
actives BY CONSTRUCTION -- a high-scoring compound is, almost by
definition, a close structural analog of something already known. That's
exactly why it reliably re-finds Erlotinib/Dasatinib/Sorafenib (K-282/283).
It is NOT, by itself, a signal for surfacing structurally NEW chemotypes.

This module is a deliberately SEPARATE, isolated file (not an addition to
target_reference_screening.py -- feedback_isolate_before_touching_shared_
code: dedicated file before touching shared code) providing the opposite
signal: how far is a candidate from EVERY known approved drug? Partner
chose to feed this into Pareto-front selection (core/pareto_hit_selector.py)
as a 4th objective alongside binding/ADMET/SA-score, not mixed into a
single composite score -- so a researcher sees the real trade-off between
"ranks well" and "structurally novel" instead of one hidden number.

Reference data: core/ml_models/approved_drug_reference.joblib (built by
scripts/build_approved_drug_reference.py from 2111 real approved
(max_phase=4) drug structures, live-fetched from the ChEMBL REST API for
K-293 -- covers all 133 curated targets' known approved drugs, not just
one target, so novelty is measured against "already-known medicine"
broadly, not narrowly against one target's own reference set).

Same vectorized bitwise-Tanimoto math as target_similarity_scores_batch()
(BLAS matmul AND-count + popcount OR-count) -- verified pattern, not
reinvented.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)

_MODEL_PATH = Path(__file__).resolve().parent / "ml_models" / "approved_drug_reference.joblib"

_lock = threading.Lock()
_fingerprints: Optional[np.ndarray] = None
_chembl_ids: Optional[list] = None
_load_attempted = False


def _load() -> bool:
    global _fingerprints, _chembl_ids, _load_attempted
    if _load_attempted:
        return _fingerprints is not None
    with _lock:
        if _load_attempted:
            return _fingerprints is not None
        _load_attempted = True
        try:
            import joblib
            if not _MODEL_PATH.exists():
                logger.info("approved_drug_novelty: %s not found -- novelty_scores_batch "
                            "will return all-None", _MODEL_PATH)
                return False
            payload = joblib.load(_MODEL_PATH)
            _fingerprints = payload["fingerprints"].astype(np.float32)
            _chembl_ids = payload["chembl_ids"]
            logger.info("approved_drug_novelty: loaded %d real approved-drug fingerprints",
                        len(_chembl_ids))
            return True
        except Exception as e:
            logger.warning("approved_drug_novelty: failed to load: %r", e)
            _fingerprints = None
            return False


def _morgan_fp(mol) -> np.ndarray:
    from rdkit.Chem import rdFingerprintGenerator
    fp_gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    fp = fp_gen.GetFingerprint(mol)
    arr = np.zeros((2048,), dtype=np.int8)
    for idx in fp.GetOnBits():
        arr[idx] = 1
    return arr


def novelty_scores_batch(smiles_list: List[str]) -> List[Optional[float]]:
    """Batched novelty score per compound: 1 - (max Tanimoto similarity to
    ANY of the real known approved drugs). 1.0 = maximally novel (no
    resemblance to any known approved drug found), 0.0 = identical to a
    known approved drug. None for an unparseable SMILES or when the
    reference dataset isn't available -- callers must handle None
    (same fail-soft contract as target_similarity_scores_batch()).
    """
    n = len(smiles_list)
    if not _load():
        return [None] * n

    from rdkit import Chem

    valid_idx = []
    fps = []
    for i, smi in enumerate(smiles_list):
        if not smi:
            continue
        try:
            mol = Chem.MolFromSmiles(smi)
            if mol is None:
                continue
            fps.append(_morgan_fp(mol))
            valid_idx.append(i)
        except Exception as e:
            logger.warning("approved_drug_novelty: batch scoring failed for one compound: %r", e)
            continue

    results: List[Optional[float]] = [None] * n
    if not valid_idx:
        return results

    query_int = np.stack(fps).astype(np.float32)          # (M, 2048)
    query_sum = query_int.sum(axis=1)                       # (M,)
    ref_sum = _fingerprints.sum(axis=1)                      # (n_ref,)
    intersection = query_int @ _fingerprints.T               # (M, n_ref)
    union = query_sum[:, None] + ref_sum[None, :] - intersection
    with np.errstate(divide="ignore", invalid="ignore"):
        sims = np.where(union > 0, intersection / union, 0.0)
    max_sims = sims.max(axis=1)

    for pos, i in enumerate(valid_idx):
        results[i] = round(1.0 - float(max_sims[pos]), 4)
    return results


def _warm_novelty_reference() -> None:
    """K-299 (18.09.2026, audit/findings/K.md): eagerly pay _load()'s
    one-time joblib.load() cost (4.15 MB, 2111 real fingerprints) at
    worker startup instead of on whichever real request happens to be
    first. Live-profiled: the first-ever call in a fresh process costs
    ~253ms; every call after that costs ~2.6ms. Same class of fix as
    api/utils/cheminformatics.py::_warm_sascorer() (K-299) and the
    original api/routes/_engine_shared.py::_warm_wasm_engine() pattern --
    each of the 4 gunicorn workers pays this once at its own startup
    (gunicorn --preload is disabled for this image, see docs/
    ARCHITECTURE.md's WASM fork-safety note), never at request time.
    Safe to call multiple times (no-op once _fingerprints is set)."""
    try:
        novelty_scores_batch(["C"])  # methane -- trivial, real, always parses
        logger.info("approved_drug_novelty: reference-set warm-up succeeded")
    except Exception as e:
        logger.warning("approved_drug_novelty: warm-up failed (non-fatal): %s", e)


# Trigger pre-warm at import time, same convention as _engine_shared.py's
# WASM engine and cheminformatics.py's sascorer -- skipped in TEST_MODE.
import os as _os
if _os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_novelty_reference()
