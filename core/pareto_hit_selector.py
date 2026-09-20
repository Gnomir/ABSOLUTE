# -*- coding: utf-8 -*-
"""Pareto-optimal multi-parameter selection over screening hits.

Standard multi-parameter optimization (MPO) used in medicinal chemistry to
identify compounds that no other candidate strictly beats on every axis at
once (binding strength, drug-likeness, toxicity risk) — distinct from a
single weighted-sum score, which hides the trade-off structure.
"""
from typing import Dict, List, Sequence, Tuple

import numpy as np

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
    """Shared pairwise dominance core — every objective tuple already
    reduced to 'lower is better'. Used by both pareto_front() (/pharma/screen's
    qed/herg/cyp3a4 objective set) and pareto_front_discovery() (pharma_
    discovery_screen's binding/admet/sa_score set) so the dominance logic
    itself is defined once, not duplicated per pipeline.

    K-337 (20.09.2026): vectorized with numpy -- the O(n^2) comparison count
    is unchanged, but each comparison is now a C-level array op instead of a
    Python-level `_dominates()` call + tuple `zip`. Flagged (not fixed) in
    K-337's original pass as a "watch at scale" item: the previous pure-
    Python nested loop was safe at the default top_k=100 (~10^4 comparisons)
    but would cost ~10^8 Python-level comparisons at the API's own max
    top_k=10000 -- the same class of per-call Python overhead already fixed
    for ADMET inference in this same K-number, just in a different file.
    Byte-identical to the old per-pair loop, including tie-breaking (a point
    identical to another on every objective dominates neither) -- verified
    against the brute-force reference on randomized inputs, see
    test_pareto_hit_selector.py::TestVectorizedMatchesBruteForce."""
    n = len(objs)
    if n == 0:
        return []
    if n == 1:
        return [True]

    arr = np.asarray(objs, dtype=np.float64)  # shape (n, n_objectives)

    # not_worse[j, i]: candidate j is no worse than i on every objective
    # compared so far. strictly_better[j, i]: j beats i on at least one.
    # Built one objective column at a time (not one (n, n, k) array) to
    # keep peak memory at O(n^2), not O(n^2 * k).
    not_worse = np.ones((n, n), dtype=bool)
    strictly_better = np.zeros((n, n), dtype=bool)
    for col in arr.T:
        not_worse &= col[:, None] <= col[None, :]
        strictly_better |= col[:, None] < col[None, :]

    dominates = not_worse & strictly_better
    np.fill_diagonal(dominates, False)  # a point never dominates itself
    dominated = dominates.any(axis=0)
    return (~dominated).tolist()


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
#
# K-296 (16.09.2026): fourth optional objective, novelty_score (core/
# approved_drug_novelty.py -- 1 - max Tanimoto similarity to ANY of 2111
# real known approved drugs). K-295's exploratory finding: this pipeline's
# target_similarity-based ranking only moderately correlates with novelty
# (Pearson r=0.29 on a real 501-compound blind test) -- it tilts toward
# known-drug-like structures by construction, but doesn't exclude novel
# ones. Partner chose a Pareto-front extension over mixing novelty into a
# single composite score specifically so a researcher sees the real
# trade-off (ranks well vs. structurally new) instead of one hidden number.
# Same graceful-degradation pattern as use_sa: only engages when EVERY lead
# has a real novelty_score.

def _discovery_objectives(lead: Dict, use_sa: bool, use_novelty: bool) -> Tuple[float, ...]:
    binding = float(lead.get("binding_affinity_kcal_mol", 0.0))
    admet_overall = float((lead.get("admet") or {}).get("overall", 0.0))
    objs = [binding, -admet_overall]
    if use_sa:
        objs.append(float(lead["sa_score"]))
    if use_novelty:
        # Maximize novelty_score (higher = more structurally distinct from
        # every known approved drug) -> minimize its negation, same
        # "lower is better" convention as every other objective here.
        objs.append(-float(lead["novelty_score"]))
    return tuple(objs)


def pareto_front_discovery(leads: Sequence[Dict]) -> List[bool]:
    """Pareto-optimal mask for pharma_discovery_screen's lead_compounds:
    minimize binding_affinity_kcal_mol, maximize admet.overall, and (only
    when every lead has the field) minimize synthetic-accessibility
    difficulty and/or maximize novelty_score (K-296) -- degrades to fewer
    objectives rather than fabricating an axis from missing data."""
    if not leads:
        return []
    use_sa = all(l.get("sa_score") is not None for l in leads)
    use_novelty = all(l.get("novelty_score") is not None for l in leads)
    return _pareto_mask([_discovery_objectives(l, use_sa, use_novelty) for l in leads])
