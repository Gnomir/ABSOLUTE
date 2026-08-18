# -*- coding: utf-8 -*-
"""
Topological Sector Pruning — O(1)-per-compound geometric pre-filter for
molecular screening cascades.

Origin (2026-08-19 folder audit, D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\фібоначі.md):
Paper #21 (core/molecular_simulation_sentinel.py) validates a Fibonacci
Hypersphere lattice + 36-sector angular pruning scheme via 8 passing probes
(P1-P8), including P3 "Hypersphere Search Efficiency" (>=80% pruning,
verified on synthetic 5D descriptor vectors) and P4 "Cosine Similarity
Metric" (bounded [-1,1], symmetric, self-similarity=1.0). Until now that
validated geometry was wired into a health-check self-test only
(GET /pharma/health-style endpoints calling run_sentinel() on synthetic H2/
LiH benchmarks) -- it was never applied to a real compound list.

This module extracts the underlying geometric INVARIANT (angular distance
on the unit hypersphere is a valid, bounded similarity metric) and makes it
directly usable on real compound descriptor dicts (mw/logp/hbd/hba/tpsa/
rot_bonds, the same keys api/routes/pharma_cascade.py's stage scorers use).
It computes cosine similarity to a target profile directly (mathematically
exact "within angular_threshold of target") rather than reproducing the
sentinel's 36-bucket atan2 grid, which is a spatial-indexing convenience for
large-N nearest-neighbor lookup structures -- not required here, since the
cascade pipeline already iterates every compound once per stage regardless.

Descriptors are min-max normalized to [-1, 1] before projecting onto the
unit hypersphere: without this, molecular weight (~100-700) would dominate
the angle over HBD (0-8), making the raw cosine similarity meaningless.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

# Typical descriptor ranges for min-max normalization. Padded slightly beyond
# strict Lipinski/Veber bounds (drug-like space, not "in-Ro5-box" space) so
# beyond-Rule-of-5 compounds don't all clamp to the same edge value.
_DEFAULT_RANGES: Dict[str, Tuple[float, float]] = {
    "mw": (100.0, 700.0),
    "logp": (-3.0, 7.0),
    "hbd": (0.0, 8.0),
    "hba": (0.0, 12.0),
    "tpsa": (0.0, 180.0),
    "rot_bonds": (0.0, 15.0),
}

# Center of Lipinski/Veber-compliant drug-like space -- the reference
# profile compounds are compared against when no explicit target is given.
DEFAULT_TARGET_PROFILE: Dict[str, float] = {
    "mw": 350.0, "logp": 2.5, "hbd": 2.0, "hba": 5.0, "tpsa": 75.0, "rot_bonds": 5.0,
}

_DEFAULT_KEYS: List[str] = ["mw", "logp", "hbd", "hba", "tpsa", "rot_bonds"]


def _normalize_vector(
    cpd: Dict, keys: List[str], ranges: Dict[str, Tuple[float, float]]
) -> List[float]:
    """Min-max scale each descriptor to [-1, 1] (mildly clamped to [-1.5, 1.5]
    so compounds just outside the reference range aren't distorted to the
    same edge value as ones far outside it)."""
    vec = []
    for k in keys:
        lo, hi = ranges.get(k, (0.0, 1.0))
        v = cpd.get(k)
        if v is None:
            vec.append(0.0)
            continue
        scaled = 2.0 * (float(v) - lo) / (hi - lo) - 1.0 if hi > lo else 0.0
        vec.append(max(-1.5, min(1.5, scaled)))
    return vec


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """P4 invariant (Paper #21): bounded [-1, 1], symmetric, self-similarity
    = 1.0. Returns 0.0 for a zero vector rather than raising, since a
    compound with every descriptor at its range midpoint normalizes to the
    zero vector and has no defined direction."""
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def sector_similarity_score(
    cpd: Dict,
    target: Optional[Dict[str, float]] = None,
    descriptor_keys: Optional[List[str]] = None,
    ranges: Optional[Dict[str, Tuple[float, float]]] = None,
) -> float:
    """Cosine similarity between a compound's normalized descriptor vector
    and the target profile's, rescaled from [-1,1] to [0,1] (1.0 = exact
    directional match to the ideal profile, 0.0 = orthogonal/opposite)."""
    target = target or DEFAULT_TARGET_PROFILE
    ranges = ranges or _DEFAULT_RANGES
    keys = descriptor_keys or _DEFAULT_KEYS
    cpd_vec = _normalize_vector(cpd, keys, ranges)
    target_vec = _normalize_vector(target, keys, ranges)
    cos_sim = cosine_similarity(cpd_vec, target_vec)
    return (cos_sim + 1.0) / 2.0


def sector_prune(
    compounds: List[Dict],
    target: Optional[Dict[str, float]] = None,
    descriptor_keys: Optional[List[str]] = None,
    ranges: Optional[Dict[str, Tuple[float, float]]] = None,
    keep_top_pct: float = 20.0,
) -> Tuple[List[Dict], Dict]:
    """Keep the top `keep_top_pct`% of compounds by angular similarity to
    the target profile, discarding the rest before the more expensive
    Lipinski/ADMET/VQE stages run. A percentage cutoff (rather than a fixed
    similarity threshold) guarantees a non-empty, predictably-sized output
    regardless of how the input compound distribution happens to be shaped.

    This is a cheap geometric pre-filter, not a replacement for the
    downstream scoring stages -- it never rejects on drug-likeness itself,
    only on directional proximity to the reference profile.
    """
    n_total = len(compounds)
    if n_total == 0:
        return [], {
            "method": "topological_sector_pruning",
            "paper_reference": "Paper #21 (core/molecular_simulation_sentinel.py, P3/P4/P7 invariants)",
            "input_count": 0, "output_count": 0, "pruned_pct": 0.0,
            "keep_top_pct": keep_top_pct, "mean_similarity": 0.0,
        }

    scored = [
        (sector_similarity_score(cpd, target, descriptor_keys, ranges), cpd)
        for cpd in compounds
    ]
    scored.sort(key=lambda pair: pair[0], reverse=True)

    n_keep = max(1, int(n_total * keep_top_pct / 100.0))
    kept = scored[:n_keep]
    survivors = [cpd for _score, cpd in kept]
    mean_similarity = sum(s for s, _c in scored) / n_total

    stats = {
        "method": "topological_sector_pruning",
        "paper_reference": "Paper #21 (core/molecular_simulation_sentinel.py, P3/P4/P7 invariants)",
        "input_count": n_total,
        "output_count": len(survivors),
        "pruned_pct": round((1.0 - len(survivors) / n_total) * 100, 2),
        "keep_top_pct": keep_top_pct,
        "mean_similarity": round(mean_similarity, 4),
        "min_kept_similarity": round(kept[-1][0], 4) if kept else 0.0,
    }
    return survivors, stats
