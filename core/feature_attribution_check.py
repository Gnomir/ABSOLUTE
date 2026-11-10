"""
Global-Importance-Weighted Atom Highlighting -- Etap 6.9 (docs/roadmaps/
ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), the last item in Tier 3,
related to explainability expectations under Article 15/13.

Research spike (docs/roadmaps/ETAP_6_9_XAI_FEATURE_ATTRIBUTION_SPIKE_
2026-08-22.md) found `shap` is NOT installed in this project's venv
(confirmed via `pip show shap`), and that installing it is a separate
infrastructure decision (new dependency + Docker rebuild), not needed
for a real, honestly-scoped deliverable. Two things ALREADY exist and
were verified working before this module was written:

1. `model.feature_importances_` -- RandomForestClassifier's real,
   standard sklearn attribute (computed at training time from mean
   decrease in impurity across the ensemble's 300 trees). Not invented.
2. RDKit's `rdFingerprintGenerator.AdditionalOutput().GetBitInfoMap()`
   -- for a Morgan fingerprint bit that is ON for a given molecule,
   returns the real (atom_index, radius) environment(s) that set it.
   Confirmed live: nicotine (12 atoms, 30 on-bits) -- every bit
   resolved to a real atom/radius pair; 2/30 bits had a genuine hash
   collision (more than one distinct atom environment folding to the
   same bit index at fpSize=2048) -- reported honestly below, not
   silently resolved to one.

**What this method IS:** for a specific molecule, take the fingerprint
bits actually ON in it, rank them by the model's GLOBAL
feature_importances_, and map the top-K to their real atom/radius
environments. This differs per molecule (different molecules turn on
different bits) even though the underlying importance ranking is
global, not recomputed per-prediction.

*** THIS IS NOT SHAP AND NOT A TRUE LOCAL EXPLANATION. *** It does not
account for feature interactions specific to this one prediction the
way Shapley values would -- a bit can be globally important while
barely moving this specific prediction, or vice versa. It also does
NOT cover the whole model: for bbb/dili, real measured 79.8%/89.8% of
total feature_importances_ sits in the 2048 fingerprint bits and the
rest (20.2%/10.2%, real numbers, measured via direct model inspection
before writing this module) sits in 8 scalar descriptors (MolWt,
MolLogP, HBD, HBA, TPSA, RotatableBonds, NumRings, AromaticRings) that
NEVER map to a specific atom -- reported as an explicit residual
percentage, not hidden. pgp/herg use fingerprint bits alone (100%
coverage, no residual).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from core.prediction_uncertainty import SUPPORTED_MODELS, UnknownModel

_DESCRIPTOR_NAMES = (
    "MolWt", "MolLogP", "NumHBD", "NumHBA", "TPSA",
    "NumRotatableBonds", "NumRings", "NumAromaticRings",
)
_N_FINGERPRINT_BITS = 2048
_DEFAULT_TOP_K = 10
_MAX_TOP_K = 50


@dataclass
class AtomHighlight:
    bit_index: int
    global_importance: float
    atom_envs: List[Tuple[int, int]]  # (atom_idx, radius)
    has_hash_collision: bool


@dataclass
class FeatureAttributionResult:
    model_available: bool
    smiles_valid: bool
    top_k_requested: int
    n_bits_on: int
    highlights: List[AtomHighlight]
    fingerprint_importance_total_pct: float
    descriptor_importance_residual_pct: float
    descriptor_names_not_atom_mappable: List[str]
    error: Optional[str] = None
    # ISS-055: where the weights actually come from. A calibrated model has no
    # single forest, so its importances are the mean over the calibration
    # folds -- the response says so instead of letting the caller assume one
    # trained forest produced them.
    importance_source: str = "feature_importances_ (single trained forest)"


def _global_importances(model) -> "tuple":
    """Global feature importances for a plain OR a calibrated forest.

    ISS-055 (10.11.2026). hERG and DILI were wrapped in
    `CalibratedClassifierCV` on 22.09.2026 (K-382, prior-shift work), and a
    calibrated wrapper exposes no `feature_importances_` -- so
    `POST /compliance/feature-attribution/check` has been raising
    AttributeError for those two models ever since, while BBB/P-gp (still
    plain forests) kept working. The endpoint is the platform's
    explainability evidence for EU AI Act purposes, so a silent two-month
    outage there is a compliance gap, not a cosmetic one.

    A calibrated model holds one fitted forest per calibration fold. There
    is no single "the" forest, so the honest aggregate is the mean across
    folds -- and the caller is told that through `importance_source`
    rather than being left to assume one trained model produced it.

    Returns (importances, importance_source).
    """
    direct = getattr(model, "feature_importances_", None)
    if direct is not None:
        return direct, "feature_importances_ (single trained forest)"

    folds = getattr(model, "calibrated_classifiers_", None)
    if folds:
        import numpy as _np

        per_fold = []
        for cc in folds:
            est = getattr(cc, "estimator", None) or getattr(cc, "base_estimator", None)
            fi = getattr(est, "feature_importances_", None)
            if fi is not None:
                per_fold.append(fi)
        if per_fold:
            return (_np.mean(per_fold, axis=0),
                    f"mean of feature_importances_ over {len(per_fold)} "
                    f"calibration folds (CalibratedClassifierCV)")

    raise AttributeError(
        f"{type(model).__name__} exposes no feature importances, directly or "
        f"through calibration folds -- feature attribution cannot be computed "
        f"for it (ISS-055)")


def _resolve_model(model_name: str):
    if model_name in ("bbb", "pgp"):
        import core.cns_penetration_predictor as mod
        model_attr = "_bbb_model" if model_name == "bbb" else "_pgp_model"
    else:
        import core.dili_herg_predictor as mod
        model_attr = "_herg_model" if model_name == "herg" else "_dili_model"
    return mod, model_attr


def check_feature_attribution(
    model_name: str, smiles: str, top_k: int = _DEFAULT_TOP_K
) -> FeatureAttributionResult:
    if model_name not in SUPPORTED_MODELS:
        raise UnknownModel(
            f"Unknown model '{model_name}', expected one of {SUPPORTED_MODELS}")

    top_k = max(1, min(top_k, _MAX_TOP_K))
    mod, model_attr = _resolve_model(model_name)

    if not mod._load_models():
        return FeatureAttributionResult(
            model_available=False, smiles_valid=True, top_k_requested=top_k,
            n_bits_on=0, highlights=[], fingerprint_importance_total_pct=0.0,
            descriptor_importance_residual_pct=0.0,
            descriptor_names_not_atom_mappable=[],
        )

    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdFingerprintGenerator
    RDLogger.DisableLog("rdApp.*")

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return FeatureAttributionResult(
            model_available=True, smiles_valid=False, top_k_requested=top_k,
            n_bits_on=0, highlights=[], fingerprint_importance_total_pct=0.0,
            descriptor_importance_residual_pct=0.0,
            descriptor_names_not_atom_mappable=[],
            error=f"Invalid SMILES, could not featurize: '{smiles}'",
        )

    model = getattr(mod, model_attr)
    importances, importance_source = _global_importances(model)

    fp_gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=_N_FINGERPRINT_BITS)
    ao = rdFingerprintGenerator.AdditionalOutput()
    ao.AllocateBitInfoMap()
    fp = fp_gen.GetFingerprint(mol, additionalOutput=ao)
    bit_info: Dict[int, Any] = ao.GetBitInfoMap()
    on_bits = list(fp.GetOnBits())

    fingerprint_total = float(importances[:_N_FINGERPRINT_BITS].sum())
    descriptor_residual = float(importances[_N_FINGERPRINT_BITS:].sum())

    ranked = sorted(on_bits, key=lambda b: importances[b], reverse=True)
    highlights = [
        AtomHighlight(
            bit_index=b,
            global_importance=round(float(importances[b]), 6),
            atom_envs=list(bit_info[b]),
            has_hash_collision=len(bit_info[b]) > 1,
        )
        for b in ranked[:top_k]
    ]

    has_descriptors = len(importances) > _N_FINGERPRINT_BITS
    return FeatureAttributionResult(
        model_available=True,
        smiles_valid=True,
        top_k_requested=top_k,
        n_bits_on=len(on_bits),
        highlights=highlights,
        fingerprint_importance_total_pct=round(fingerprint_total * 100, 2),
        descriptor_importance_residual_pct=round(descriptor_residual * 100, 2),
        descriptor_names_not_atom_mappable=(
            list(_DESCRIPTOR_NAMES) if has_descriptors else []
        ),
        importance_source=importance_source,
    )
