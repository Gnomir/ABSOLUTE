# -*- coding: utf-8 -*-
"""
Compound Anomaly Sentinel — Intra-Batch Statistical Outlier Detection

Concept adapted from `docs/scientific-papers/PAPER_SENTINEL_UNIFIED_IMMUNE_SYSTEM.md`
§7.1 ("Adaptive Threshold Sentinel" — Isolation Forest over historical deviation
records, proposed there for CI/CD regression detection, never implemented anywhere
in this codebase). This module applies the same technique to a different, pharma-
specific problem: a fixed `binding_threshold_kcal` cutoff in /pharma/screen tells
you which compounds pass a score threshold, but says nothing about which PASSING
compounds are themselves statistically unusual relative to the rest of the batch —
either a malformed/mis-parsed SMILES (data-quality signal) or a genuinely atypical
candidate worth a closer look (chemistry signal). Neither is visible from a single
scalar threshold.

Design choice — INTRA-BATCH, not a persistent cross-request model:
Compound descriptor distributions (MW/logP/HBD/HBA/RotBonds) come from whatever
compound_library rows or SMILES a specific caller submits, which may be
confidential (see engines/pharma_adapter.py's fresh-per-request rationale — pharma
never shares an engine/cache across requests, unlike chemistry). Fitting a single
persistent Isolation Forest model on data from multiple callers would leak
cross-tenant distribution information into a shared model. Fitting fresh on each
batch's own compounds is stateless, privacy-safe, and directly actionable: "which
of the compounds YOU just submitted look different from the others YOU submitted."

Author: Winner (partner), on the Inventor's request — 2026-08-01
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

from sklearn.ensemble import IsolationForest

# Fewer samples than this and a "statistical outlier" claim isn't meaningful —
# Isolation Forest needs enough points to characterize what's "normal" at all.
MIN_SAMPLES_FOR_DETECTION = 10

_FEATURE_KEYS = ("molecular_weight", "logp", "hbd", "hba", "rotatable_bonds")

# Deterministic — same batch always gets the same anomaly verdicts (matches
# this project's determinism-first discipline; no run-to-run flakiness).
_RANDOM_STATE = 42


@dataclass
class CompoundAnomalyResult:
    """Per-compound anomaly verdict."""
    is_anomalous: bool
    anomaly_score: Optional[float]  # IsolationForest decision_function: more negative = more anomalous
    reason: str


def _extract_features(compound: Dict) -> List[float]:
    return [
        float(compound.get("molecular_weight", 300.0) or 300.0),
        float(compound.get("logp", 2.5) or 2.5),
        float(compound.get("hbd", 0) or 0),
        float(compound.get("hba", 0) or 0),
        float(compound.get("rotatable_bonds", 0) or 0),
    ]


def detect_anomalies(
    compounds: List[Dict],
    contamination: float = 0.1,
) -> List[CompoundAnomalyResult]:
    """
    Flag statistical outliers within a single batch of compounds.

    Args:
        compounds: List of compound dicts, each with molecular_weight/logp/hbd/
            hba/rotatable_bonds (the same descriptor set /pharma/screen already
            uses — real values from _descriptors_from_smiles() or a real
            compound_library row, not placeholders).
        contamination: Expected fraction of outliers (IsolationForest parameter),
            0 < contamination <= 0.5. Default 0.1 (~10%) — a reasonable prior for
            "some" but not "most" of a screening batch being atypical.

    Returns:
        One CompoundAnomalyResult per input compound, same order. If the batch
        is too small to fit meaningfully (< MIN_SAMPLES_FOR_DETECTION), every
        result reports is_anomalous=False with reason="insufficient_data" rather
        than a fabricated verdict.
    """
    n = len(compounds)
    if n < MIN_SAMPLES_FOR_DETECTION:
        return [
            CompoundAnomalyResult(is_anomalous=False, anomaly_score=None,
                                   reason="insufficient_data")
            for _ in compounds
        ]

    features = [_extract_features(c) for c in compounds]

    model = IsolationForest(
        contamination=contamination,
        random_state=_RANDOM_STATE,
        n_estimators=100,
    )
    predictions = model.fit_predict(features)   # -1 = anomaly, +1 = normal
    scores = model.decision_function(features)  # more negative = more anomalous

    return [
        CompoundAnomalyResult(
            is_anomalous=bool(pred == -1),
            anomaly_score=round(float(score), 6),
            reason="outlier_vs_batch" if pred == -1 else "consistent_with_batch",
        )
        for pred, score in zip(predictions, scores)
    ]
