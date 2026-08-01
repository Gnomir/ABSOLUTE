# -*- coding: utf-8 -*-
"""Pareto-optimal multi-parameter selection over screening hits.

Standard multi-parameter optimization (MPO) used in medicinal chemistry to
identify compounds that no other candidate strictly beats on every axis at
once (binding strength, drug-likeness, toxicity risk) — distinct from a
single weighted-sum score, which hides the trade-off structure.
"""
from typing import Dict, List, Sequence, Tuple

_RISK_ORDINAL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


def _risk_score(hit: Dict) -> float:
    herg = _RISK_ORDINAL.get(hit.get("herg_risk"), 1)
    cyp3a4 = _RISK_ORDINAL.get(hit.get("cyp3a4_risk"), 1)
    return float(herg + cyp3a4)


def _objectives(hit: Dict) -> Tuple[float, float, float]:
    """All three objectives MINIMIZED: binding energy (more negative = stronger
    binding = better), -qed_score (higher drug-likeness = better), toxicity
    risk score (LOW=0/MEDIUM=1/HIGH=2 summed over hERG+CYP3A4, lower = safer)."""
    binding = float(hit.get("binding_energy_kcal_mol", 0.0))
    qed = float(hit.get("qed_score", 0.0))
    return (binding, -qed, _risk_score(hit))


def _dominates(a: Tuple[float, ...], b: Tuple[float, ...]) -> bool:
    """a dominates b: at least as good on every objective, strictly better on one."""
    not_worse = all(x <= y for x, y in zip(a, b))
    strictly_better = any(x < y for x, y in zip(a, b))
    return not_worse and strictly_better


def pareto_front(hits: Sequence[Dict]) -> List[bool]:
    """Return a boolean mask (same length/order as `hits`): True where the hit
    is Pareto-optimal — no other hit in the batch dominates it on
    (binding_energy_kcal_mol, qed_score, hERG/CYP3A4 risk).

    O(n^2) pairwise dominance check — hit batches from /pharma/screen are
    already threshold-filtered, so this stays cheap in practice.
    """
    objs = [_objectives(h) for h in hits]
    n = len(hits)
    mask = [True] * n
    for i in range(n):
        for j in range(n):
            if i != j and _dominates(objs[j], objs[i]):
                mask[i] = False
                break
    return mask
