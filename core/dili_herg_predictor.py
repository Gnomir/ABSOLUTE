# -*- coding: utf-8 -*-
"""
DILI + hERG Predictor — real ML replacement for the rule-based
hepatotoxicity score and _herg_risk_level() heuristic used in
/pharma/admet.

Two RandomForest models (core/ml_models/*.joblib, trained by
scripts/train_dili_herg_models.py):
  - hERG cardiotoxicity: ChEMBL CHEMBL240 IC50 assays (14203 compounds),
    Morgan fingerprint alone. Held-out accuracy=0.7916, ROC-AUC=0.8786.
  - DILI (hepatotoxicity): DILI_Goldstandard_1111 (Seal et al.), Morgan
    fingerprint + 8 RDKit descriptors. Held-out accuracy=0.6773, ROC-AUC=0.6841.

These two endpoints were chosen specifically because the literature names
them as the two most common, most consequential causes of clinical-phase
and post-market drug failure — see docs/reports/PHARMA_COMPETITIVE_ANALYSIS_2026-08-10.md.
DILI's weaker accuracy is disclosed honestly, not smoothed over: DILI
mechanisms are heterogeneous (mitochondrial toxicity, BSEP inhibition,
reactive metabolites, immune-mediated) and a structure-only classifier
cannot distinguish which applies.

Models are optional: if the .joblib artifacts aren't present, predict()
returns model_available=False and callers fall back to the existing
rule-based herg_risk/hepatotoxicity_risk — this module never hard-fails
a request, same contract as core/cns_penetration_predictor.py.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

_MODEL_DIR = Path(__file__).resolve().parent / "ml_models"

_lock = threading.Lock()
_herg_model = None
_dili_model = None
_metadata: Optional[dict] = None
_load_attempted = False


def _load_models() -> bool:
    """Lazy-load once per process. Returns True if both models are available."""
    global _herg_model, _dili_model, _metadata, _load_attempted
    if _load_attempted:
        return _herg_model is not None and _dili_model is not None
    with _lock:
        if _load_attempted:
            return _herg_model is not None and _dili_model is not None
        _load_attempted = True
        try:
            import joblib
            herg_path = _MODEL_DIR / "herg_classifier.joblib"
            dili_path = _MODEL_DIR / "dili_classifier.joblib"
            meta_path = _MODEL_DIR / "dili_herg_metadata.json"
            if not (herg_path.exists() and dili_path.exists()):
                logger.info("dili_herg_predictor: model artifacts not found "
                            "in %s — falling back to rule-based scores", _MODEL_DIR)
                return False
            _herg_model = joblib.load(herg_path)
            _dili_model = joblib.load(dili_path)
            if meta_path.exists():
                with open(meta_path, "r", encoding="utf-8") as f:
                    _metadata = json.load(f)
            logger.info("dili_herg_predictor: models loaded from %s", _MODEL_DIR)
            return True
        except Exception as e:
            logger.warning("dili_herg_predictor: failed to load models: %r", e)
            _herg_model = None
            _dili_model = None
            return False


def models_available() -> bool:
    return _load_models()


def get_metadata() -> Optional[dict]:
    _load_models()
    return _metadata


# ── Featurization — must exactly match scripts/train_dili_herg_models.py ──────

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


def _morgan_fp(mol) -> np.ndarray:
    from rdkit.Chem import rdFingerprintGenerator
    fp_gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    fp = fp_gen.GetFingerprint(mol)
    arr = np.zeros((2048,), dtype=np.int8)
    for idx in fp.GetOnBits():
        arr[idx] = 1
    return arr


def _rf_disagreement_std(model, features: np.ndarray) -> float:
    """Std-dev of the positive-class probability across the RandomForest's
    individual trees -- real ensemble disagreement, not the O(1)-amplitude-
    derived 'confidence' decorating other fields in this API (e.g.
    api/routes/pharma.py's pka_confidence). High std means the trees
    disagree and the point estimate (predict_proba's mean) is shaky; near
    zero means the forest is unanimous. Free to compute -- no retraining,
    just reading each tree's own vote instead of only the averaged one."""
    tree_probs = np.array([
        est.predict_proba(features)[0, 1] for est in model.estimators_
    ])
    return float(tree_probs.std())


def _rf_predict_proba_and_std(model, features: np.ndarray) -> tuple:
    """2026-08-25: predict() used to call `model.predict_proba(features)`
    (which internally loops every tree in model.estimators_ and averages
    them -- that's what sklearn's RandomForestClassifier.predict_proba
    IS) and then separately called `_rf_disagreement_std()`, which loops
    the same trees again in pure Python to get their individual votes.
    Live-verified the two loops compute overlapping work: mean(tree_probs)
    from a single pass is byte-identical to predict_proba()[0,1] (diff
    0.0 across repeated real-molecule tests), so one pass gives both
    numbers for roughly half the wall-clock cost (measured: 172ms+78ms
    two-call vs 74ms combined, on a 300-tree forest -- this is the
    K-113 ADMET-latency finding's actual fixable half; the other half,
    model.predict_proba's own per-call cost, is inherent to a 300-tree
    ensemble and out of scope here)."""
    tree_probs = np.array([
        est.predict_proba(features)[0, 1] for est in model.estimators_
    ])
    return float(tree_probs.mean()), float(tree_probs.std())


_RISK_BANDS = (0.3, 0.6)  # p < 0.3 -> LOW, 0.3-0.6 -> MEDIUM, > 0.6 -> HIGH


def _risk_band(p: float) -> str:
    if p < _RISK_BANDS[0]:
        return "LOW"
    if p < _RISK_BANDS[1]:
        return "MEDIUM"
    return "HIGH"


def predict(smiles: str) -> dict:
    """
    Predict hERG cardiotoxicity + DILI hepatotoxicity risk for one compound.

    Returns:
        {
          "model_available": bool,
          "p_herg_blocker": float | None,
          "herg_risk_ml": "LOW"|"MEDIUM"|"HIGH" | None,
          "p_dili": float | None,
          "hepatotoxicity_risk_ml": "LOW"|"MEDIUM"|"HIGH" | None,
          "methodology_notes": [...],   # only when model_available
        }
    """
    if not _load_models():
        return {
            "model_available": False,
            "p_herg_blocker": None,
            "p_herg_blocker_std": None,
            "herg_risk_ml": None,
            "p_dili": None,
            "p_dili_std": None,
            "hepatotoxicity_risk_ml": None,
            "methodology_notes": [],
        }

    try:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return {
                "model_available": True,
                "p_herg_blocker": None,
                "p_herg_blocker_std": None,
                "herg_risk_ml": None,
                "p_dili": None,
                "p_dili_std": None,
                "hepatotoxicity_risk_ml": None,
                "methodology_notes": [f"Invalid SMILES, could not featurize: '{smiles}'"],
            }

        herg_features = _morgan_fp(mol).reshape(1, -1)
        dili_features = np.concatenate([_morgan_fp(mol), _descriptors_8(mol)]).reshape(1, -1)

        p_herg, herg_std = _rf_predict_proba_and_std(_herg_model, herg_features)
        p_dili, dili_std = _rf_predict_proba_and_std(_dili_model, dili_features)

        return {
            "model_available": True,
            "p_herg_blocker": round(p_herg, 4),
            "p_herg_blocker_std": round(herg_std, 4),
            "herg_risk_ml": _risk_band(p_herg),
            "p_dili": round(p_dili, 4),
            "p_dili_std": round(dili_std, 4),
            "hepatotoxicity_risk_ml": _risk_band(p_dili),
            "methodology_notes": (_metadata or {}).get("known_limitations", []),
        }
    except Exception as e:
        logger.warning("dili_herg_predictor: prediction failed for %r: %r", smiles, e)
        return {
            "model_available": True,
            "p_herg_blocker": None,
            "p_herg_blocker_std": None,
            "herg_risk_ml": None,
            "p_dili": None,
            "p_dili_std": None,
            "hepatotoxicity_risk_ml": None,
            "methodology_notes": [f"Prediction failed: {e!r}"],
        }


def _warm_models() -> None:
    """K-301 (18.09.2026, audit/findings/K.md): eagerly pay _load_models()'s
    one-time joblib.load() cost (2 real RandomForest classifiers) at worker
    startup instead of on whichever real request happens to be first.
    Live-profiled: the first-ever predict() call in a fresh process costs
    ~2670ms (model load + first inference); every call after that costs
    ~173ms (genuine steady-state RandomForest inference cost across both
    models -- NOT a cold-start artifact, real compute). Same pre-warm
    pattern as K-299 (api/utils/cheminformatics.py, core/
    approved_drug_novelty.py, core/target_reference_screening.py). Safe to
    call multiple times (no-op once models are loaded)."""
    try:
        if models_available():
            predict("C")  # methane -- trivial, real, always parses
            logger.info("dili_herg_predictor: model warm-up succeeded")
    except Exception as e:
        logger.warning("dili_herg_predictor: warm-up failed (non-fatal): %s", e)


import os as _os
if _os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_models()
