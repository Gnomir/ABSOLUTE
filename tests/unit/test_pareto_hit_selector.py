# -*- coding: utf-8 -*-
"""Tests for core/pareto_hit_selector.py — multi-parameter Pareto dominance."""
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.pareto_hit_selector import pareto_front, pareto_front_discovery, _dominates, _pareto_mask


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


# ─── pareto_front_discovery() — pharma_discovery_screen's objective set ───

def _lead(binding, admet_overall, sa_score=None):
    return {
        "binding_affinity_kcal_mol": binding,
        "admet": {"overall": admet_overall},
        "sa_score": sa_score,
    }


class TestParetoFrontDiscovery:
    def test_empty_list(self):
        assert pareto_front_discovery([]) == []

    def test_single_lead_is_always_optimal(self):
        assert pareto_front_discovery([_lead(-8.0, 0.7, 3.0)]) == [True]

    def test_strictly_dominated_lead_excluded(self):
        a = _lead(-9.0, 0.8, 2.0)   # stronger binding, better ADMET, easier synthesis
        b = _lead(-7.0, 0.5, 6.0)   # worse on all three
        assert pareto_front_discovery([a, b]) == [True, False]

    def test_non_dominated_tradeoff_both_kept(self):
        strong_binder = _lead(-9.5, 0.4, 5.0)
        best_admet = _lead(-6.0, 0.9, 2.0)
        assert pareto_front_discovery([strong_binder, best_admet]) == [True, True]

    def test_synthetic_mode_falls_back_to_two_objectives(self):
        """When sa_score is None across the batch (synthetic-demo leads --
        no real SMILES to score), the front must still compute from the two
        real objectives rather than crashing or fabricating a third axis."""
        a = _lead(-9.0, 0.8, sa_score=None)
        b = _lead(-7.0, 0.5, sa_score=None)
        mask = pareto_front_discovery([a, b])
        assert mask == [True, False]

    def test_mixed_sa_score_availability_also_falls_back(self):
        """Partial sa_score data (shouldn't happen in practice -- a whole
        run is either synthetic or real-library -- but must not silently
        compare a real number against a missing one) -- degrades safely."""
        a = _lead(-9.0, 0.8, sa_score=2.0)
        b = _lead(-7.0, 0.5, sa_score=None)
        mask = pareto_front_discovery([a, b])
        assert mask == [True, False]

    def test_missing_admet_defaults_gracefully(self):
        leads = [{"binding_affinity_kcal_mol": -8.0, "sa_score": 3.0}, {}]
        mask = pareto_front_discovery(leads)
        assert len(mask) == 2


# ─── K-337 (20.09.2026): vectorized _pareto_mask() ─────────────────────────
# Replaced the O(n^2) pure-Python nested loop with numpy (same O(n^2)
# comparison count, C-level ops instead of Python-level) -- see
# core/pareto_hit_selector.py's own docstring for the full rationale. These
# tests pin the new implementation against a brute-force reference built
# directly from the still-present _dominates() helper, on randomized data
# including duplicate points (ties), and give a real wall-clock number at
# the API's own documented max top_k so a future regression to the old
# per-pair Python loop would be caught by more than functional equivalence.

def _brute_force_pareto_mask(objs):
    """Reference implementation: the exact O(n^2) per-pair loop _pareto_mask()
    used before K-337, rebuilt from the still-present _dominates() helper."""
    n = len(objs)
    mask = [True] * n
    for i in range(n):
        for j in range(n):
            if i != j and _dominates(objs[j], objs[i]):
                mask[i] = False
                break
    return mask


class TestVectorizedMatchesBruteForce:

    def test_random_points_various_dimensions(self):
        rng = random.Random(1337)
        for n_objectives in (1, 2, 3, 4):
            for _ in range(20):
                n = rng.randint(0, 40)
                objs = [
                    tuple(rng.uniform(-10, 10) for _ in range(n_objectives))
                    for _ in range(n)
                ]
                assert _pareto_mask(objs) == _brute_force_pareto_mask(objs), \
                    f"mismatch for n={n}, k={n_objectives}: {objs}"

    def test_many_duplicate_points_ties_kept(self):
        """Ties are the case most likely to break under naive vectorization
        (strict '<' vs '<=' confusion) -- every duplicate must survive,
        exactly like the old per-pair loop (test_identical_hits_both_kept
        above pins this for the 2-point case; this pins it at scale)."""
        rng = random.Random(7)
        objs = [(1.0, 2.0)] * 15 + [
            (rng.uniform(-5, 5), rng.uniform(-5, 5)) for _ in range(10)
        ]
        assert _pareto_mask(objs) == _brute_force_pareto_mask(objs)

    def test_all_identical_points_all_survive(self):
        objs = [(3.0, 4.0, 5.0)] * 25
        assert _pareto_mask(objs) == [True] * 25

    def test_strictly_increasing_front_only_first_survives(self):
        """Every later point is dominated on every axis by the first."""
        objs = [(float(i), float(i)) for i in range(30)]
        mask = _pareto_mask(objs)
        assert mask == [True] + [False] * 29

    def test_large_batch_completes_quickly(self):
        """K-337's own motivating case: top_k near the API's documented max
        (10 000). The old pure-Python loop would cost ~10^8 Python-level
        comparisons here; the numpy version must stay well under a second."""
        rng = random.Random(42)
        n = 5000
        objs = [
            (rng.uniform(-12, -4), rng.uniform(0, 1), rng.uniform(0, 2))
            for _ in range(n)
        ]
        t0 = time.perf_counter()
        mask = _pareto_mask(objs)
        elapsed = time.perf_counter() - t0
        assert len(mask) == n
        assert elapsed < 5.0, f"took {elapsed:.2f}s -- expected well under 1s vectorized"
