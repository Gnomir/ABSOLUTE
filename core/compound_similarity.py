# -*- coding: utf-8 -*-
"""
Compound Similarity Search — Cosine Similarity over Standardized Descriptors

Rescues the USER-FACING INTENT of the Fibonacci Hypersphere sector-pruning work
(`docs/scientific-papers/PAPER_SENTINEL_COMPREHENSIVE_2026.md` §10.2 P4 "Cosine
Similarity Metric") — "find compounds similar to a reference" — without its
proven-broken mechanism. The audit (`docs/reports/AUDIT_FIBONACCI_HYPERSPHERE_2026-07-31.md`)
found the SECTOR-PRUNING shortcut (P3/P7 in the same paper) either 0%-pruned or
missed ~88% of true nearest neighbors on the real 31,836-compound ZINC15/ChEMBL/
COCONUT library, depending on normalization — because a geometric sector boundary
can slice through a true neighbor's angular region.

The cosine-similarity METRIC ITSELF (P4) is unrelated to that failure: it is
plain linear algebra with proven properties (self-similarity, symmetry,
boundedness, triangle inequality — all verified in the sentinel's own test
suite). This module uses that metric with brute-force (exhaustive) ranking —
no sector shortcut, so there is nothing to prune incorrectly and no recall to
lose. For a library of tens of thousands of compounds over 5 descriptors,
brute-force is milliseconds; no ML training, no pruning heuristic.

Normalization choice: standardize each feature (z-score against the candidate
pool) before computing cosine similarity. Raw-scale descriptors have wildly
different numeric ranges (MW ~100-1000 vs logP ~-2..7 vs HBD/HBA/RotBonds
~0-20) — without standardization, molecular weight dominates the similarity
score and HBD/HBA/RotBonds differences become nearly invisible (the same
raw-scale dominance failure mode the Fibonacci audit found). Because this is
brute force (not sector pruning), standardizing costs nothing in recall — it
only changes which neighbors count as "similar" in a chemically even-handed
way, a standard QSAR practice.

Author: Winner (partner), on the Inventor's request — 2026-08-01
"""

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

_FEATURE_KEYS = ("molecular_weight", "logp", "hbd", "hba", "rotatable_bonds")


@dataclass
class SimilarityHit:
    """One candidate's similarity to the query compound."""
    index: int              # position in the original `candidates` list
    similarity: float       # cosine similarity in standardized space, [-1, 1]
    angular_distance: float  # arccos(similarity), radians -- 0 = identical, pi = opposite


def _extract_features(compound: Dict) -> List[float]:
    return [
        float(compound.get("molecular_weight", 300.0) or 300.0),
        float(compound.get("logp", 2.5) or 2.5),
        float(compound.get("hbd", 0) or 0),
        float(compound.get("hba", 0) or 0),
        float(compound.get("rotatable_bonds", 0) or 0),
    ]


def _standardize(matrix: List[List[float]]) -> List[List[float]]:
    """Z-score each column against the pool (query + candidates together)."""
    n_rows = len(matrix)
    n_cols = len(matrix[0])
    means = [sum(row[c] for row in matrix) / n_rows for c in range(n_cols)]
    stds = []
    for c in range(n_cols):
        variance = sum((row[c] - means[c]) ** 2 for row in matrix) / n_rows
        stds.append(math.sqrt(variance))

    out = []
    for row in matrix:
        std_row = []
        for c in range(n_cols):
            std = stds[c]
            std_row.append((row[c] - means[c]) / std if std > 1e-12 else 0.0)
        out.append(std_row)
    return out


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Standard cosine similarity, clamped to [-1, 1] against float rounding."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a < 1e-12 or norm_b < 1e-12:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def find_similar_compounds(
    query: Dict,
    candidates: List[Dict],
    top_k: int = 10,
) -> List[SimilarityHit]:
    """
    Rank `candidates` by descriptor-space cosine similarity to `query`.

    Args:
        query: Compound dict with molecular_weight/logp/hbd/hba/rotatable_bonds.
        candidates: Compounds to search (e.g. a user's uploaded compound_library).
        top_k: Number of most-similar candidates to return.

    Returns:
        Up to `top_k` SimilarityHit, sorted by descending similarity. Empty list
        if `candidates` is empty.
    """
    if not candidates:
        return []

    pool = [_extract_features(query)] + [_extract_features(c) for c in candidates]
    standardized = _standardize(pool)
    query_std, candidate_std = standardized[0], standardized[1:]

    hits = []
    for idx, cand_vec in enumerate(candidate_std):
        sim = cosine_similarity(query_std, cand_vec)
        hits.append(SimilarityHit(
            index=idx,
            similarity=round(sim, 6),
            angular_distance=round(math.acos(sim), 6),
        ))

    hits.sort(key=lambda h: h.similarity, reverse=True)
    return hits[:top_k]
