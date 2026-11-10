# -*- coding: utf-8 -*-
"""
DILI + hERG Predictor — real ML replacement for the rule-based
hepatotoxicity score and _herg_risk_level() heuristic used in
/pharma/admet.

Two CalibratedClassifierCV-wrapped RandomForest models (core/ml_models/
*.joblib, trained by scripts/train_dili_herg_models.py):
  - hERG cardiotoxicity: ChEMBL CHEMBL240 IC50 assays (14203 compounds),
    Morgan fingerprint alone, isotonic calibration.
  - DILI (hepatotoxicity): DILI_Goldstandard_1111 (Seal et al.), Morgan
    fingerprint + 8 RDKit descriptors, sigmoid (Platt) calibration.
See core/ml_models/dili_herg_metadata.json for this build's actual
accuracy/ROC-AUC/Brier-score numbers -- not hardcoded here to avoid this
docstring going stale across retrains (K-382, 22.09.2026, found this
exact staleness pattern and fixed it).

K-382 (22.09.2026, audit/findings/K.md): added CalibratedClassifierCV
(isotonic/sigmoid) -- root-cause fix for K-381's live-verified finding
that raw RandomForest predict_proba() is an uncalibrated tree-vote
fraction, not a true probability, combined with DILI's real 64.4%/35.6%
training-label imbalance -- together these meant the model rarely/never
returned a LOW rating even for objectively clean (LiverTox likelihood
score E) real compounds tested leak-free (K-377/K-381, 6 compounds, 2
confirmed false positives before this fix).

These two endpoints were chosen specifically because the literature names
them as the two most common, most consequential causes of clinical-phase
and post-market drug failure — see docs/reports/PHARMA_COMPETITIVE_ANALYSIS_2026-08-10.md.
DILI's weaker discrimination is disclosed honestly, not smoothed over: DILI
mechanisms are heterogeneous (mitochondrial toxicity, BSEP inhibition,
reactive metabolites, immune-mediated) and a structure-only classifier
cannot distinguish which applies -- calibration fixes the PROBABILITY
SCALE, not the underlying discrimination ceiling (see known_limitations
in dili_herg_metadata.json).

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
from typing import List, Optional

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
            # ISS-047: load_inference_model pins n_jobs=1 inside the artifact.
            # Both forests were pickled with n_jobs=-1 from training, which
            # makes concurrent threaded scoring raise "concurrent send_bytes()"
            # and silently degrade this predictor to the rule-based score.
            from core.ml_model_loader import load_inference_model
            _herg_model = load_inference_model(herg_path)
            _dili_model = load_inference_model(dili_path)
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


def _rf_predict_proba_and_std(model, features: np.ndarray) -> tuple:
    """K-382 (22.09.2026, audit/findings/K.md): model is now a
    CalibratedClassifierCV wrapping 5 RandomForest folds (isotonic for
    hERG / sigmoid for DILI, see scripts/train_dili_herg_models.py) instead
    of a bare RandomForestClassifier -- root-cause fix for K-381's finding
    that raw tree-vote-fraction probabilities are uncalibrated and rarely/
    never surface a LOW rating even for objectively clean (LiverTox
    likelihood score E) real compounds.

    model.predict_proba() already averages the 5 calibrated fold-
    classifiers' own predict_proba internally -- that IS the mean, reused
    verbatim via model.predict_proba(), not recomputed by hand. The
    disagreement std is computed across those same 5 folds' calibrated
    probability estimates instead of the old per-tree vote spread --
    arguably a STRONGER uncertainty signal than before: it now reflects
    both within-fold tree disagreement AND across-fold train/calibration-
    split sensitivity, not tree variance within one fixed split alone.
    Bounded-in-[0,0.5] contract (tested in
    TestUncertaintyQuantification) is unaffected -- 5 probabilities in
    [0,1] have the same std bound as 300."""
    fold_probs = np.array([
        cc.predict_proba(features)[0, 1] for cc in model.calibrated_classifiers_
    ])
    mean_p = float(model.predict_proba(features)[0, 1])
    return mean_p, float(fold_probs.std())


def _rf_predict_proba_and_std_batch(model, features: np.ndarray) -> tuple:
    """K-382 (22.09.2026): batched version of _rf_predict_proba_and_std --
    ONE pass over model.calibrated_classifiers_ (5 folds) scoring the WHOLE
    batch of N compounds at once, instead of N separate single-compound
    calls. Same K-337 batching rationale as before (this function replaces
    the pre-K-382 tree-batched version) -- CalibratedClassifierCV.
    predict_proba() is already vectorized C-level code per fold, so this
    stays cheap even with 5 folds instead of iterating 300 individual
    trees."""
    fold_probs = np.array([
        cc.predict_proba(features)[:, 1] for cc in model.calibrated_classifiers_
    ])  # shape (n_folds, n_compounds)
    mean_p = model.predict_proba(features)[:, 1]  # canonical sklearn average
    return mean_p, fold_probs.std(axis=0)  # each shape (n_compounds,)


_RISK_BANDS = (0.3, 0.6)  # p < 0.3 -> LOW, 0.3-0.6 -> MEDIUM, > 0.6 -> HIGH

# K-382 (22.09.2026, audit/findings/K.md): prior-shift correction, layered
# ON TOP of CalibratedClassifierCV -- a SEPARATE fix for a DIFFERENT
# problem than calibration solves. Calibration makes predict_proba() a
# trustworthy estimate of P(toxic | features, TRAINING population) -- and
# it measurably IS more trustworthy afterward (Brier score improved for
# both models, dili_herg_metadata.json). But re-testing K-381's 6 real
# leak-free compounds against the freshly-calibrated models made DILI
# predictions WORSE, not better -- all 6 (including 3 LiverTox-E-clean
# compounds) came back HIGH. Root cause: DILI_Goldstandard_1111's training
# population is 64.6% TOXICITY=1 (708/1096 after RDKit-valence filtering,
# this retrain) because DILIrank was curated from FDA-flagged/investigated
# drugs, not a random compound sample -- calibration correctly reproduces
# THAT population's true skew, but a researcher checking an arbitrary new
# compound is not drawing from DILIrank's enriched population. This is the
# standard "class prior shift" / "target shift" problem (train and
# deployment populations have different true base rates) -- the
# established fix is a Bayes'-rule odds correction, not re-calibration
# (calibration targets the training prior by design; what's needed here is
# explicitly UNDOING that prior in favor of a neutral one for a generic
# incoming compound). Verified directionally on the same 6 compounds
# before shipping: real-signal compounds (Sotorasib/Adagrasib/Momelotinib)
# stay MEDIUM+ (still flagged, not washed out); LiverTox-E-clean compounds
# (Bexagliflozin/Rimegepant/Nirmatrelvir) move from HIGH toward MEDIUM
# (closer to honest, not overclaimed all the way to LOW -- DILI's real
# accuracy ceiling, 0.67, doesn't support confident LOW calls either way).
_DILI_TRAIN_PRIOR = 708 / 1096   # this retrain's real DILI+ fraction
_HERG_TRAIN_PRIOR = 7763 / 14203  # this retrain's real blocker fraction
_TARGET_PRIOR = 0.5               # neutral: no assumption an arbitrary new compound is more likely toxic than not


def _prior_shift_correct(p: float, train_prior: float, target_prior: float = _TARGET_PRIOR) -> float:
    """Bayes'-rule odds correction for a known train/deployment class-prior
    mismatch: rescales p (calibrated for train_prior) to what it would be
    under target_prior, leaving the model's actual discrimination (the
    likelihood ratio the features imply) untouched -- only the prior
    assumption baked into the calibrated probability changes."""
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    train_odds = train_prior / (1.0 - train_prior)
    target_odds = target_prior / (1.0 - target_prior)
    raw_odds = p / (1.0 - p)
    adjusted_odds = raw_odds * (target_odds / train_odds)
    return adjusted_odds / (1.0 + adjusted_odds)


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

        p_herg_raw, herg_std = _rf_predict_proba_and_std(_herg_model, herg_features)
        p_dili_raw, dili_std = _rf_predict_proba_and_std(_dili_model, dili_features)
        p_herg = _prior_shift_correct(p_herg_raw, _HERG_TRAIN_PRIOR)
        p_dili = _prior_shift_correct(p_dili_raw, _DILI_TRAIN_PRIOR)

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


def predict_batch(smiles_list: List[str]) -> List[dict]:
    """
    K-337 (20.09.2026): batched hERG/DILI prediction for MANY compounds in
    ONE pass over each model's tree ensemble, instead of calling predict()
    once per compound in a Python loop (see _rf_predict_proba_and_std_batch
    for the root-cause measurement). Same return shape as predict(), one
    dict per input smiles, same order -- a drop-in replacement for
    `[predict(s) for s in smiles_list]` at every existing call site.
    Never raises; per-compound featurization failures degrade to that
    compound's own None-filled dict, same contract as predict().
    """
    n = len(smiles_list)
    out: List[Optional[dict]] = [None] * n

    if not _load_models():
        unavailable = {
            "model_available": False,
            "p_herg_blocker": None, "p_herg_blocker_std": None, "herg_risk_ml": None,
            "p_dili": None, "p_dili_std": None, "hepatotoxicity_risk_ml": None,
            "methodology_notes": [],
        }
        return [dict(unavailable) for _ in range(n)]

    from rdkit import Chem

    valid_idx: List[int] = []
    herg_feats: List[np.ndarray] = []
    dili_feats: List[np.ndarray] = []

    for i, smiles in enumerate(smiles_list):
        try:
            mol = Chem.MolFromSmiles(smiles) if smiles else None
        except Exception:
            mol = None
        if mol is None:
            out[i] = {
                "model_available": True,
                "p_herg_blocker": None, "p_herg_blocker_std": None, "herg_risk_ml": None,
                "p_dili": None, "p_dili_std": None, "hepatotoxicity_risk_ml": None,
                "methodology_notes": [f"Invalid SMILES, could not featurize: '{smiles}'"],
            }
            continue
        fp = _morgan_fp(mol)
        herg_feats.append(fp)
        dili_feats.append(np.concatenate([fp, _descriptors_8(mol)]))
        valid_idx.append(i)

    if valid_idx:
        try:
            herg_matrix = np.stack(herg_feats)
            dili_matrix = np.stack(dili_feats)
            p_herg_raw_arr, herg_std_arr = _rf_predict_proba_and_std_batch(_herg_model, herg_matrix)
            p_dili_raw_arr, dili_std_arr = _rf_predict_proba_and_std_batch(_dili_model, dili_matrix)
            notes = (_metadata or {}).get("known_limitations", [])
            for pos, i in enumerate(valid_idx):
                p_herg = _prior_shift_correct(float(p_herg_raw_arr[pos]), _HERG_TRAIN_PRIOR)
                p_dili = _prior_shift_correct(float(p_dili_raw_arr[pos]), _DILI_TRAIN_PRIOR)
                out[i] = {
                    "model_available": True,
                    "p_herg_blocker": round(p_herg, 4),
                    "p_herg_blocker_std": round(float(herg_std_arr[pos]), 4),
                    "herg_risk_ml": _risk_band(p_herg),
                    "p_dili": round(p_dili, 4),
                    "p_dili_std": round(float(dili_std_arr[pos]), 4),
                    "hepatotoxicity_risk_ml": _risk_band(p_dili),
                    "methodology_notes": notes,
                }
        except Exception as e:
            logger.warning("dili_herg_predictor: batch prediction failed: %r", e)
            for i in valid_idx:
                out[i] = {
                    "model_available": True,
                    "p_herg_blocker": None, "p_herg_blocker_std": None, "herg_risk_ml": None,
                    "p_dili": None, "p_dili_std": None, "hepatotoxicity_risk_ml": None,
                    "methodology_notes": [f"Batch prediction failed: {e!r}"],
                }

    return out  # type: ignore[return-value]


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
