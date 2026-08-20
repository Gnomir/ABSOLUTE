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


def _pareto_mask(objs: Sequence[Tuple[float, ...]]) -> List[bool]:
    """Shared O(n^2) pairwise dominance core — every objective tuple already
    reduced to 'lower is better'. Used by both pareto_front() (/pharma/screen's
    qed/herg/cyp3a4 objective set) and pareto_front_discovery() (pharma_
    discovery_screen's binding/admet/sa_score set) so the dominance logic
    itself is defined once, not duplicated per pipeline."""
    n = len(objs)
    mask = [True] * n
    for i in range(n):
        for j in range(n):
            if i != j and _dominates(objs[j], objs[i]):
                mask[i] = False
                break
    return mask


def pareto_front(hits: Sequence[Dict]) -> List[bool]:
    """Return a boolean mask (same length/order as `hits`): True where the hit
    is Pareto-optimal — no other hit in the batch dominates it on
    (binding_energy_kcal_mol, qed_score, hERG/CYP3A4 risk).

    O(n^2) pairwise dominance check — hit batches from /pharma/screen are
    already threshold-filtered, so this stays cheap in practice.
    """
    return _pareto_mask([_objectives(h) for h in hits])


# ─── pharma_discovery_screen's own objective set ───────────────────────────
# 2026-08-20: pharma_discovery.py's own module docstring has claimed
# "Lead Optimization — Pareto-optimal candidates by efficacy/safety" and
# "ADMET multi-dimensional Pareto scoring" since it was written, but no
# Pareto computation existed anywhere in that file — confirmed by a user's
# own gap-analysis chat (lab_chat_sessions) listing an MPO/Pareto tool as
# missing. That pipeline's leads don't carry qed_score/herg_risk/cyp3a4_risk
# (the /pharma/screen-specific fields _objectives() above expects) -- they
# carry binding_affinity_kcal_mol, a nested admet.overall, and (since the
# same audit pass) sa_score. sa_score is None for synthetic-demo leads (no
# real SMILES to score) -- degrades to a 2-objective front rather than
# fabricating a third axis from nothing.

def _discovery_objectives(lead: Dict, use_sa: bool) -> Tuple[float, ...]:
    binding = float(lead.get("binding_affinity_kcal_mol", 0.0))
    admet_overall = float((lead.get("admet") or {}).get("overall", 0.0))
    if use_sa:
        return (binding, -admet_overall, float(lead["sa_score"]))
    return (binding, -admet_overall)


def pareto_front_discovery(leads: Sequence[Dict]) -> List[bool]:
    """Pareto-optimal mask for pharma_discovery_screen's lead_compounds:
    minimize binding_affinity_kcal_mol, maximize admet.overall, and (only
    when every lead has a real sa_score) minimize synthetic-accessibility
    difficulty."""
    if not leads:
        return []
    use_sa = all(l.get("sa_score") is not None for l in leads)
    return _pareto_mask([_discovery_objectives(l, use_sa) for l in leads])
