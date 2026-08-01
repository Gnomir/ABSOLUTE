# -*- coding: utf-8 -*-
"""Tests for core/budget_hit_selector.py — diversity-penalized K-of-N QUBO selection."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.budget_hit_selector import select_budget_subset


def _hit(binding, qed, herg="LOW", cyp3a4="LOW", mw=300.0, logp=2.5, hbd=2, hba=4, rotb=4):
    return {
        "binding_energy_kcal_mol": binding,
        "qed_score": qed,
        "herg_risk": herg,
        "cyp3a4_risk": cyp3a4,
        "molecular_weight": mw,
        "logp": logp,
        "hbd": hbd,
        "hba": hba,
        "rotatable_bonds": rotb,
    }


class TestSelectBudgetSubset:
    def test_empty_hits(self):
        result = select_budget_subset([], k_select=0)
        assert result.selected_indices == []
        assert result.is_feasible is True

    def test_k_zero_selects_nothing(self):
        hits = [_hit(-8.0, 0.6) for _ in range(5)]
        result = select_budget_subset(hits, k_select=0)
        assert result.selected_indices == []

    def test_k_equals_n_selects_everyone(self):
        hits = [_hit(-8.0 - i, 0.5 + i * 0.05) for i in range(6)]
        result = select_budget_subset(hits, k_select=6)
        assert result.selected_indices == list(range(6))
        assert result.is_feasible is True

    def test_invalid_k_raises(self):
        hits = [_hit(-8.0, 0.6)]
        try:
            select_budget_subset(hits, k_select=5)
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_feasibility_always_exact_k(self):
        """Structural guarantee inherited from CardinalitySwapSolver: exactly K selected."""
        hits = [_hit(-6.0 - i * 0.3, 0.4 + i * 0.02, mw=200.0 + i * 15, logp=1.0 + i * 0.3)
                for i in range(20)]
        for k in (0, 1, 5, 12, 20):
            result = select_budget_subset(hits, k_select=k, n_restarts=3, sa_rounds=100)
            assert len(result.selected_indices) == k
            assert result.is_feasible is True

    def test_prefers_diverse_over_near_duplicates(self):
        """5 near-identical strong binders + 1 diverse weaker binder. With a strong
        diversity weight and k=2, the solver should not simply take the top-2 by
        desirability alone (which would be two near-duplicates)."""
        near_duplicates = [
            _hit(-9.0, 0.85, mw=300.0 + i * 0.5, logp=2.5, hbd=2, hba=4, rotb=4)
            for i in range(5)
        ]
        diverse_weaker = _hit(-7.5, 0.80, mw=550.0, logp=5.5, hbd=5, hba=9, rotb=9)
        hits = near_duplicates + [diverse_weaker]

        result = select_budget_subset(hits, k_select=2, diversity_weight=5.0,
                                       n_restarts=15, sa_rounds=300)
        assert len(result.selected_indices) == 2
        # The diverse compound (index 5) should be pulled in by the diversity penalty
        # instead of picking 2 of the 5 near-duplicates.
        assert 5 in result.selected_indices

    def test_determinism(self):
        hits = [_hit(-5.0 - i * 0.7, 0.3 + i * 0.04, mw=210.0 + i * 22, logp=0.8 + i * 0.4)
                for i in range(12)]
        r1 = select_budget_subset(hits, k_select=4, seed=7, n_restarts=5, sa_rounds=150)
        r2 = select_budget_subset(hits, k_select=4, seed=7, n_restarts=5, sa_rounds=150)
        assert r1.selected_indices == r2.selected_indices
        assert r1.energy == r2.energy

    def test_missing_fields_default_gracefully(self):
        hits = [{"binding_energy_kcal_mol": -8.0}, {}, {"qed_score": 0.9}]
        result = select_budget_subset(hits, k_select=2, n_restarts=2, sa_rounds=50)
        assert len(result.selected_indices) == 2
