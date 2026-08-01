# -*- coding: utf-8 -*-
"""Tests for core/pareto_hit_selector.py — multi-parameter Pareto dominance."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.pareto_hit_selector import pareto_front


def _hit(binding, qed, herg="LOW", cyp3a4="LOW"):
    return {
        "binding_energy_kcal_mol": binding,
        "qed_score": qed,
        "herg_risk": herg,
        "cyp3a4_risk": cyp3a4,
    }


class TestParetoFront:
    def test_empty_list(self):
        assert pareto_front([]) == []

    def test_single_hit_is_always_optimal(self):
        assert pareto_front([_hit(-8.0, 0.7)]) == [True]

    def test_strictly_dominated_hit_excluded(self):
        # b is worse on binding, qed, AND risk than a — dominated on every axis.
        a = _hit(-9.0, 0.8, "LOW", "LOW")
        b = _hit(-7.0, 0.5, "HIGH", "HIGH")
        mask = pareto_front([a, b])
        assert mask == [True, False]

    def test_non_dominated_tradeoff_both_kept(self):
        # a: stronger binding, worse QED. b: weaker binding, better QED.
        # Neither dominates — real trade-off, both should survive.
        a = _hit(-9.5, 0.3)
        b = _hit(-6.0, 0.9)
        mask = pareto_front([a, b])
        assert mask == [True, True]

    def test_identical_hits_both_kept(self):
        a = _hit(-8.0, 0.6)
        b = _hit(-8.0, 0.6)
        mask = pareto_front([a, b])
        assert mask == [True, True]

    def test_risk_ordinal_breaks_tie(self):
        # Identical binding/QED, but a has lower toxicity risk -> a dominates b.
        a = _hit(-8.0, 0.6, "LOW", "LOW")
        b = _hit(-8.0, 0.6, "HIGH", "HIGH")
        mask = pareto_front([a, b])
        assert mask == [True, False]

    def test_three_way_front(self):
        best_binding = _hit(-10.0, 0.4, "HIGH", "HIGH")
        best_qed = _hit(-6.0, 0.95, "LOW", "LOW")
        dominated = _hit(-5.0, 0.5, "HIGH", "HIGH")  # beaten by best_qed on all 3
        mask = pareto_front([best_binding, best_qed, dominated])
        assert mask == [True, True, False]

    def test_missing_fields_default_gracefully(self):
        mask = pareto_front([{"binding_energy_kcal_mol": -8.0}, {}])
        assert len(mask) == 2
