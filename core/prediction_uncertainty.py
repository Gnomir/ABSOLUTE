"""
Prediction Uncertainty Quantification -- Etap 6.5, Tier 2's second item
(docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md).

The underlying per-prediction uncertainty signal already exists and is
already live in production: RandomForest ensemble disagreement (std-dev
of predict_proba across model.estimators_, computed by
_rf_disagreement_std() in core/cns_penetration_predictor.py and
core/dili_herg_predictor.py), already surfaced in the real
/pharma/admet-smiles response as p_bbb_plus_uncertainty/
p_pgp_substrate_uncertainty/p_herg_blocker_uncertainty/p_dili_uncertainty.

This module does NOT re-derive that signal or duplicate feature
construction -- it reuses the two predictor modules' existing private
featurization helpers (_morgan_fp/_descriptors_8) and lazily-loaded
models directly, and adds the one real thing that was missing: an
interpretable confidence band plus tree-level class-vote agreement
percentage (the "prediction_agreement_pct" the roadmap plan asked for),
so a caller doesn't need to know what a "good" std-dev threshold looks
like on its own.

Thresholds below were calibrated against real observed values from 8
real compounds run through the live bbb_classifier.joblib model
(agreement 75.7%-100%, std 0.0-0.4274 -- see audit/findings/K.md K-74
for the exact venv session that produced these numbers), not invented
round numbers.
"""
from __future__ import annotations

from typing import Any, Dict

import numpy as np

_HIGH_CONFIDENCE_AGREEMENT_PCT = 95.0
_MEDIUM_CONFIDENCE_AGREEMENT_PCT = 85.0

SUPPORTED_MODELS = ("bbb", "pgp", "herg", "dili")


class UnknownModel(ValueError):
    pass


def _all_trees(model) -> list:
    """K-399 (23.09.2026, audit/findings/K.md): bbb/pgp are still a bare
    RandomForestClassifier (model.estimators_ directly), but herg/dili
    became a CalibratedClassifierCV of 5 RandomForest folds after K-382
    (22.09.2026) -- model.estimators_ doesn't exist on that wrapper at
    all (AttributeError, caught live: /compliance/uncertainty-
    quantification/check 200'd for bbb/pgp then hard-500'd on herg,
    breaking the whole 4-model loop for every real caller since K-382
    shipped). Each fold's real, fitted RandomForestClassifier is at
    cc.estimator (see core/dili_herg_predictor.py's own K-382 comment) --
    pooling every fold's real trees into one list keeps this function's
    literal meaning ("fraction of real individual trees agreeing with
    the majority") intact for both model shapes, just over more trees
    (n_folds x trees_per_fold) for the calibrated case, instead of
    inventing a different fold-level metric under the same name."""
    if hasattr(model, "estimators_"):
        return list(model.estimators_)
    if hasattr(model, "calibrated_classifiers_"):
        trees = []
        for cc in model.calibrated_classifiers_:
            trees.extend(cc.estimator.estimators_)
        return trees
    raise AttributeError(
        f"{type(model).__name__} exposes neither estimators_ nor "
        f"calibrated_classifiers_ -- unknown ensemble shape")


def tree_vote_agreement_pct(model, features: np.ndarray) -> float:
    """Real fraction of the ensemble's individual trees whose predicted
    CLASS (not probability) matches the ensemble's own majority-vote
    class -- distinct from and complementary to the existing
    predict_proba std-dev signal (probability-level spread vs. literal
    vote count). See _all_trees() for how "individual trees" is resolved
    across both a bare RandomForest and a CalibratedClassifierCV."""
    tree_preds = np.array([est.predict(features)[0] for est in _all_trees(model)])
    majority = 1 if tree_preds.mean() >= 0.5 else 0
    return float(100.0 * (tree_preds == majority).mean())


def confidence_band(agreement_pct: float) -> str:
    """Interpretable band derived from real tree-vote agreement -- not a
    second, independently-invented scale built on the std-dev."""
    if agreement_pct >= _HIGH_CONFIDENCE_AGREEMENT_PCT:
        return "high"
    if agreement_pct >= _MEDIUM_CONFIDENCE_AGREEMENT_PCT:
        return "medium"
    return "low"


def _empty_result(model_available: bool, error: str = "") -> Dict[str, Any]:
    result = {
        "model_available": model_available,
        "point_estimate": None,
        "prediction_std": None,
        "tree_vote_agreement_pct": None,
        "confidence_band": None,
        "n_trees": None,
    }
    if error:
        result["error"] = error
    return result


def quantify(model_name: str, smiles: str) -> Dict[str, Any]:
    """Run one of the 4 real, already-in-production ADMET RandomForest
    models (bbb/pgp/herg/dili -- the same models core/cns_penetration_
    predictor.py and core/dili_herg_predictor.py already use for
    /pharma/admet-smiles) on a real SMILES and return the point
    estimate plus interpretable uncertainty."""
    if model_name not in SUPPORTED_MODELS:
        raise UnknownModel(
            f"Unknown model '{model_name}', expected one of {SUPPORTED_MODELS}")

    if model_name in ("bbb", "pgp"):
        import core.cns_penetration_predictor as mod
        model_attr = "_bbb_model" if model_name == "bbb" else "_pgp_model"
    else:
        import core.dili_herg_predictor as mod
        model_attr = "_herg_model" if model_name == "herg" else "_dili_model"

    if not mod._load_models():
        return _empty_result(model_available=False)

    from rdkit import Chem
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return _empty_result(
            model_available=True,
            error=f"Invalid SMILES, could not featurize: '{smiles}'")

    model = getattr(mod, model_attr)
    # Featurization must exactly match each model's own training-time
    # feature set (see each model's entry in core/ml_models/*_metadata.json):
    # bbb/dili use Morgan fingerprint + 8 RDKit descriptors; pgp/herg use
    # Morgan fingerprint alone.
    if model_name in ("bbb", "dili"):
        features = np.concatenate(
            [mod._morgan_fp(mol), mod._descriptors_8(mol)]).reshape(1, -1)
    else:
        features = mod._morgan_fp(mol).reshape(1, -1)

    # 2026-08-25 (K-117 follow-up): was `model.predict_proba(features)`
    # (loops every tree in model.estimators_ and averages -- that's what
    # predict_proba IS) plus a second, separate manual loop over the same
    # trees for `std` -- the exact same double-traversal bug K-117 fixed
    # in the two source modules this file wraps. Uses the fix from
    # whichever of those two modules `mod` is (both now expose the same
    # helper); tree_vote_agreement_pct's own loop below is genuinely
    # separate work (hard-class predict(), not predict_proba()), not
    # touched.
    point_estimate, std = mod._rf_predict_proba_and_std(model, features)
    agreement = tree_vote_agreement_pct(model, features)

    return {
        "model_available": True,
        "point_estimate": round(point_estimate, 4),
        "prediction_std": round(std, 4),
        "tree_vote_agreement_pct": round(agreement, 1),
        "confidence_band": confidence_band(agreement),
        "n_trees": len(_all_trees(model)),
    }
