# -*- coding: utf-8 -*-
"""Tests for core/compound_similarity.py — cosine similarity over standardized descriptors."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.compound_similarity import (
    cosine_similarity, find_similar_compounds,
)


def _compound(mw, logp, hbd, hba, rotb):
    return {"molecular_weight": mw, "logp": logp, "hbd": hbd, "hba": hba, "rotatable_bonds": rotb}


class TestCosineSimilarityProperties:
    """The 4 properties the sentinel paper's P4 probe verifies — same claims, re-checked here."""

    def test_self_similarity_is_one(self):
        a = [1.0, 2.0, 3.0, 4.0, 5.0]
        assert abs(cosine_similarity(a, a) - 1.0) < 1e-12

    def test_symmetry(self):
        a, b = [1.0, 2.0, -3.0, 4.0, 0.5], [0.2, -1.0, 3.0, 2.0, 1.0]
        assert abs(cosine_similarity(a, b) - cosine_similarity(b, a)) < 1e-14

    def test_bounded(self):
        a, b = [5.0, -5.0, 5.0, -5.0, 5.0], [-5.0, 5.0, -5.0, 5.0, -5.0]
        sim = cosine_similarity(a, b)
        assert -1.0 <= sim <= 1.0

    def test_triangle_inequality_on_angular_distance(self):
        import random
        rng = random.Random(42)
        vecs = [[rng.uniform(-1, 1) for _ in range(5)] for _ in range(20)]

        def ang(a, b):
            return math.acos(max(-1.0, min(1.0, cosine_similarity(a, b))))

        for i in range(20):
            for j in range(20):
                for k in range(20):
                    assert ang(vecs[i], vecs[k]) <= ang(vecs[i], vecs[j]) + ang(vecs[j], vecs[k]) + 1e-9

    def test_zero_vector_returns_zero_not_nan(self):
        assert cosine_similarity([0.0, 0.0, 0.0], [1.0, 2.0, 3.0]) == 0.0


class TestFindSimilarCompounds:
    def test_empty_candidates(self):
        assert find_similar_compounds(_compound(300, 2.5, 1, 3, 4), []) == []

    def test_identical_compound_ranks_first(self):
        query = _compound(300.0, 2.5, 1, 3, 4)
        candidates = [
            _compound(300.0, 2.5, 1, 3, 4),   # identical
            _compound(600.0, 6.0, 8, 12, 15),  # very different
            _compound(305.0, 2.6, 1, 3, 4),   # close
        ]
        hits = find_similar_compounds(query, candidates, top_k=3)
        assert len(hits) == 3
        assert hits[0].index == 0
        assert hits[0].similarity == max(h.similarity for h in hits)

    def test_top_k_limits_results(self):
        query = _compound(300.0, 2.5, 1, 3, 4)
        candidates = [_compound(300.0 + i, 2.5, 1, 3, 4) for i in range(20)]
        hits = find_similar_compounds(query, candidates, top_k=5)
        assert len(hits) == 5

    def test_results_sorted_descending(self):
        query = _compound(300.0, 2.5, 1, 3, 4)
        candidates = [_compound(300.0 + i * 20, 2.5 + i * 0.3, i % 5, i % 8, i) for i in range(15)]
        hits = find_similar_compounds(query, candidates, top_k=15)
        sims = [h.similarity for h in hits]
        assert sims == sorted(sims, reverse=True)

    def test_mw_does_not_dominate_thanks_to_standardization(self):
        """Regression guard for the exact raw-scale-dominance bug the Fibonacci
        Hypersphere audit found: without standardization, a candidate sharing
        the query's MW but differing wildly in HBD/HBA/RotBonds would still
        rank above a candidate with different MW but identical HBD/HBA/RotBonds."""
        query = _compound(300.0, 2.5, 2, 4, 5)
        same_mw_different_everything_else = _compound(300.0, 6.5, 15, 20, 20)
        different_mw_same_everything_else = _compound(500.0, 2.5, 2, 4, 5)
        hits = find_similar_compounds(
            query,
            [same_mw_different_everything_else, different_mw_same_everything_else],
            top_k=2,
        )
        by_index = {h.index: h.similarity for h in hits}
        assert by_index[1] > by_index[0]

    def test_missing_fields_default_gracefully(self):
        query = _compound(300.0, 2.5, 1, 3, 4)
        hits = find_similar_compounds(query, [{"molecular_weight": 300.0}], top_k=1)
        assert len(hits) == 1
