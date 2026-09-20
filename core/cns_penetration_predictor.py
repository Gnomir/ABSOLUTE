# -*- coding: utf-8 -*-
"""
CNS Penetration Predictor — real, leak-audited ML replacement for the
Pajouhesh & Lenz (2005) passive-diffusion rule used in /pharma/admet's
bbb_class field.

Two RandomForest models (core/ml_models/*.joblib, trained by
scripts/train_cns_penetration_models.py):
  - BBB permeability: B3DB dataset, Morgan fingerprint + 8 RDKit descriptors
  - P-gp substrate:   ChEMBL efflux-ratio assays (5 ABCB1-family targets),
                       Morgan fingerprint alone

Composite score (docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md
§12.4): net_cns_score = P(BBB+) * (1 - P(pgp_substrate)) — passive
permeability discounted by active efflux. On compounds verified absent
from BOTH training sets before testing (the only leak-free measurement
in that report, §17-18), this scored 4/6 (66.7%): 3/3 hydrophilic/polar,
1/1 P-gp substrate, 0/2 LAT1-mediated active influx transport.

LAT1 (SLC7A5-mediated active influx) is a confirmed, systematic blind
spot — neither model has any training signal for it, and the composite
formula can only ever multiply an already-low base permeability down,
never raise it. This is disclosed in every prediction's methodology_notes,
not just in documentation.

Models are optional: if the .joblib artifacts aren't present (e.g. a dev
checkout that hasn't run the training script, or a test environment),
predict() returns model_available=False and callers fall back to the
existing rule-based bbb_class — this module never hard-fails a request.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)

_MODEL_DIR = Path(__file__).resolve().parent / "ml_models"

_lock = threading.Lock()
_bbb_model = None
_pgp_model = None
_metadata: Optional[dict] = None
_load_attempted = False


def _load_models() -> bool:
    """Lazy-load once per process. Returns True if both models are available."""
    global _bbb_model, _pgp_model, _metadata, _load_attempted
    if _load_attempted:
        return _bbb_model is not None and _pgp_model is not None
    with _lock:
        if _load_attempted:  # re-check inside the lock (race with other threads)
            return _bbb_model is not None and _pgp_model is not None
        _load_attempted = True
        try:
            import joblib
            bbb_path = _MODEL_DIR / "bbb_classifier.joblib"
            pgp_path = _MODEL_DIR / "pgp_substrate_classifier.joblib"
            meta_path = _MODEL_DIR / "cns_penetration_metadata.json"
            if not (bbb_path.exists() and pgp_path.exists()):
                logger.info("cns_penetration_predictor: model artifacts not found "
                            "in %s — falling back to rule-based bbb_class", _MODEL_DIR)
                return False
            _bbb_model = joblib.load(bbb_path)
            _pgp_model = joblib.load(pgp_path)
            if meta_path.exists():
                with open(meta_path, "r", encoding="utf-8") as f:
                    _metadata = json.load(f)
            logger.info("cns_penetration_predictor: models loaded from %s", _MODEL_DIR)
            return True
        except Exception as e:
            logger.warning("cns_penetration_predictor: failed to load models: %r", e)
            _bbb_model = None
            _pgp_model = None
            return False


def models_available() -> bool:
    return _load_models()


def get_metadata() -> Optional[dict]:
    _load_models()
    return _metadata


# ── Featurization — must exactly match scripts/train_cns_penetration_models.py ──

def _descriptors_8(mol) -> np.ndarray:
    from rdkit.Chem import Descriptors, rdMolDescriptors
    return np.array([
        Descriptors.MolWt(mol),
        Descriptors.MolLogP(mol),
        rdMolDescriptors.CalcNumHBD(mol),
        rdMolDescriptors.CalcNumHBA(mol),
        rdMolDescriptors.CalcTPSA(mol),
        rdMolDescriptors.CalcNumRotatableBonds(mol),
        rdMolDescriptors.CalcNumRings(mol),
        rdMolDescriptors.CalcNumAromaticRings(mol),
    ], dtype=float)


def _rf_disagreement_std(model, features: np.ndarray) -> float:
    """Std-dev of the positive-class probability across the RandomForest's
    individual trees -- real ensemble disagreement, not a decorative
    amplitude-derived number. See core/dili_herg_predictor.py's identical
    helper for the full rationale."""
    tree_probs = np.array([
        est.predict_proba(features)[0, 1] for est in model.estimators_
    ])
    return float(tree_probs.std())


def _rf_predict_proba_and_std(model, features: np.ndarray) -> tuple:
    """2026-08-25 (K-113 follow-up): predict() used to call
    `model.predict_proba(features)` and `_rf_disagreement_std()`
    separately -- each loops every tree in model.estimators_, so the
    300-tree traversal happened twice per model. One pass gives both
    numbers; mean(tree_probs) is byte-identical to predict_proba()[0,1]
    (live-verified, diff 0.0). See core/dili_herg_predictor.py's
    identical helper for the full measurement (172ms+78ms -> 74ms per
    model on a real 300-tree forest)."""
    tree_probs = np.array([
        est.predict_proba(features)[0, 1] for est in model.estimators_
    ])
    return float(tree_probs.mean()), float(tree_probs.std())


def _rf_predict_proba_and_std_batch(model, features: np.ndarray) -> tuple:
    """K-337 (20.09.2026): batched version of _rf_predict_proba_and_std --
    see core/dili_herg_predictor.py's identical helper for the full
    rationale/measurement (ONE pass over model.estimators_ for the whole
    batch instead of one pass per compound)."""
    tree_probs = np.array([
        est.predict_proba(features)[:, 1] for est in model.estimators_
    ])  # shape (n_trees, n_compounds)
    return tree_probs.mean(axis=0), tree_probs.std(axis=0)  # each shape (n_compounds,)


def _morgan_fp(mol) -> np.ndarray:
    from rdkit.Chem import rdFingerprintGenerator
    fp_gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    fp = fp_gen.GetFingerprint(mol)
    arr = np.zeros((2048,), dtype=np.int8)
    for idx in fp.GetOnBits():
        arr[idx] = 1
    return arr


def predict(smiles: str) -> dict:
    """
    Predict CNS penetration for a single compound.

    Returns:
        {
          "model_available": bool,
          "p_bbb_plus": float | None,
          "p_pgp_substrate": float | None,
          "net_cns_score": float | None,
          "bbb_class": "CNS+" | "CNS-" | None,
          "methodology_notes": [...],   # only when model_available
        }
    """
    if not _load_models():
        return {
            "model_available": False,
            "p_bbb_plus": None,
            "p_bbb_plus_std": None,
            "p_pgp_substrate": None,
            "p_pgp_substrate_std": None,
            "net_cns_score": None,
            "bbb_class": None,
            "methodology_notes": [],
        }

    try:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return {
                "model_available": True,
                "p_bbb_plus": None,
                "p_bbb_plus_std": None,
                "p_pgp_substrate": None,
                "p_pgp_substrate_std": None,
                "net_cns_score": None,
                "bbb_class": None,
                "methodology_notes": [f"Invalid SMILES, could not featurize: '{smiles}'"],
            }

        bbb_features = np.concatenate([_morgan_fp(mol), _descriptors_8(mol)]).reshape(1, -1)
        pgp_features = _morgan_fp(mol).reshape(1, -1)

        p_bbb, bbb_std = _rf_predict_proba_and_std(_bbb_model, bbb_features)
        p_pgp, pgp_std = _rf_predict_proba_and_std(_pgp_model, pgp_features)
        net_score = p_bbb * (1.0 - p_pgp)
        bbb_class = "CNS+" if net_score >= 0.5 else "CNS-"

        return {
            "model_available": True,
            "p_bbb_plus": round(p_bbb, 4),
            "p_bbb_plus_std": round(bbb_std, 4),
            "p_pgp_substrate": round(p_pgp, 4),
            "p_pgp_substrate_std": round(pgp_std, 4),
            "net_cns_score": round(net_score, 4),
            "bbb_class": bbb_class,
            "methodology_notes": (_metadata or {}).get("known_limitations", []),
        }
    except Exception as e:
        logger.warning("cns_penetration_predictor: prediction failed for %r: %r", smiles, e)
        return {
            "model_available": True,
            "p_bbb_plus": None,
            "p_bbb_plus_std": None,
            "p_pgp_substrate": None,
            "p_pgp_substrate_std": None,
            "net_cns_score": None,
            "bbb_class": None,
            "methodology_notes": [f"Prediction failed: {e!r}"],
        }


def predict_batch(smiles_list: List[str]) -> List[dict]:
    """
    K-337 (20.09.2026): batched CNS-penetration prediction for MANY
    compounds in ONE pass over each model's tree ensemble, instead of
    calling predict() once per compound in a Python loop -- see
    core/dili_herg_predictor.py::predict_batch() for the full rationale.
    Same return shape as predict(), one dict per input smiles, same
    order -- a drop-in replacement for `[predict(s) for s in smiles_list]`
    at every existing call site. Never raises; per-compound featurization
    failures degrade to that compound's own None-filled dict, same
    contract as predict().
    """
    n = len(smiles_list)
    out: List[Optional[dict]] = [None] * n

    if not _load_models():
        unavailable = {
            "model_available": False,
            "p_bbb_plus": None, "p_bbb_plus_std": None,
            "p_pgp_substrate": None, "p_pgp_substrate_std": None,
            "net_cns_score": None, "bbb_class": None, "methodology_notes": [],
        }
        return [dict(unavailable) for _ in range(n)]

    from rdkit import Chem

    valid_idx: List[int] = []
    bbb_feats: List[np.ndarray] = []
    pgp_feats: List[np.ndarray] = []

    for i, smiles in enumerate(smiles_list):
        try:
            mol = Chem.MolFromSmiles(smiles) if smiles else None
        except Exception:
            mol = None
        if mol is None:
            out[i] = {
                "model_available": True,
                "p_bbb_plus": None, "p_bbb_plus_std": None,
                "p_pgp_substrate": None, "p_pgp_substrate_std": None,
                "net_cns_score": None, "bbb_class": None,
                "methodology_notes": [f"Invalid SMILES, could not featurize: '{smiles}'"],
            }
            continue
        fp = _morgan_fp(mol)
        bbb_feats.append(np.concatenate([fp, _descriptors_8(mol)]))
        pgp_feats.append(fp)
        valid_idx.append(i)

    if valid_idx:
        try:
            bbb_matrix = np.stack(bbb_feats)
            pgp_matrix = np.stack(pgp_feats)
            p_bbb_arr, bbb_std_arr = _rf_predict_proba_and_std_batch(_bbb_model, bbb_matrix)
            p_pgp_arr, pgp_std_arr = _rf_predict_proba_and_std_batch(_pgp_model, pgp_matrix)
            notes = (_metadata or {}).get("known_limitations", [])
            for pos, i in enumerate(valid_idx):
                p_bbb, p_pgp = float(p_bbb_arr[pos]), float(p_pgp_arr[pos])
                net_score = p_bbb * (1.0 - p_pgp)
                out[i] = {
                    "model_available": True,
                    "p_bbb_plus": round(p_bbb, 4),
                    "p_bbb_plus_std": round(float(bbb_std_arr[pos]), 4),
                    "p_pgp_substrate": round(p_pgp, 4),
                    "p_pgp_substrate_std": round(float(pgp_std_arr[pos]), 4),
                    "net_cns_score": round(net_score, 4),
                    "bbb_class": "CNS+" if net_score >= 0.5 else "CNS-",
                    "methodology_notes": notes,
                }
        except Exception as e:
            logger.warning("cns_penetration_predictor: batch prediction failed: %r", e)
            for i in valid_idx:
                out[i] = {
                    "model_available": True,
                    "p_bbb_plus": None, "p_bbb_plus_std": None,
                    "p_pgp_substrate": None, "p_pgp_substrate_std": None,
                    "net_cns_score": None, "bbb_class": None,
                    "methodology_notes": [f"Batch prediction failed: {e!r}"],
                }

    return out  # type: ignore[return-value]


def _warm_models() -> None:
    """K-301 (18.09.2026, audit/findings/K.md): eagerly pay _load_models()'s
    one-time joblib.load() cost (2 real RandomForest classifiers) at worker
    startup instead of on whichever real request happens to be first. Same
    pre-warm pattern as K-299/K-301 (core/dili_herg_predictor.py and the
    3 earlier fixes). Safe to call multiple times (no-op once loaded)."""
    try:
        if models_available():
            predict("C")  # methane -- trivial, real, always parses
            logger.info("cns_penetration_predictor: model warm-up succeeded")
    except Exception as e:
        logger.warning("cns_penetration_predictor: warm-up failed (non-fatal): %s", e)


import os as _os
if _os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_models()
