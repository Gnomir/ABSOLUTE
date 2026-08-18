# -*- coding: utf-8 -*-
"""Tests for core/budget_hit_selector.py — diversity-penalized K-of-N QUBO selection."""
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.budget_hit_selector import (
    _pairwise_cosine_matrix, select_budget_subset,
    _theta_prefilter_indices, _desirability,
    _PREFILTER_THRESHOLD, _PREFILTER_POOL_MIN,
)
from core.compound_similarity import _extract_features, _standardize, cosine_similarity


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


class TestCertifyOptIn:
    """2026-08-19: certify=True attaches a formal POT certificate
    (core.cardinality_swap_solver.certify_cardinality_selection)."""

    def test_default_off_no_certificate(self):
        hits = [_hit(-6.0 - i * 0.3, 0.4 + i * 0.02) for i in range(10)]
        result = select_budget_subset(hits, k_select=3, n_restarts=2, sa_rounds=50)
        assert result.certificate is None

    def test_certify_true_attaches_certificate(self):
        hits = [_hit(-6.0 - i * 0.3, 0.4 + i * 0.02, mw=200.0 + i * 15, logp=1.0 + i * 0.3)
                for i in range(15)]
        result = select_budget_subset(
            hits, k_select=4, n_restarts=3, sa_rounds=100, certify=True)
        assert result.certificate is not None
        assert result.certificate["convergence_class"] in (
            "C2_LOCAL_OPTIMUM", "C1_FEASIBLE_FIXED", "C0_ACCUMULATION")
        assert result.certificate["convergence_class"] != "C3_GLOBAL_OPTIMUM"
        assert len(result.selected_indices) == 4
        assert result.is_feasible is True

    def test_certify_never_worsens_energy(self):
        """The certified result's energy must be <= the uncertified one for
        the same seed -- the exhaustive polish can only improve or match."""
        hits = [_hit(-5.0 - i * 0.6, 0.3 + i * 0.03, mw=190.0 + i * 18, logp=0.7 + i * 0.35)
                for i in range(18)]
        uncertified = select_budget_subset(
            hits, k_select=5, n_restarts=3, sa_rounds=80, seed=9, certify=False)
        certified = select_budget_subset(
            hits, k_select=5, n_restarts=3, sa_rounds=80, seed=9, certify=True)
        assert certified.energy <= uncertified.energy + 1e-9

    def test_certify_edge_case_k_zero(self):
        hits = [_hit(-6.0, 0.5) for _ in range(4)]
        result = select_budget_subset(hits, k_select=0, certify=True)
        assert result.certificate is None  # short-circuits before the solver runs


class TestPairwiseCosineMatrixVectorization:
    """2026-08-11: select_budget_subset's Q-matrix construction was a pure-Python
    O(n^2) double loop calling core.compound_similarity.cosine_similarity per
    pair — empirically measured 20.6s wall time at n=5000, projecting to 5+
    minutes at n=10_000 (BudgetSelectRequest.hits' own documented max_length),
    blocking the async event loop for the whole gunicorn worker the entire
    time. _pairwise_cosine_matrix replaces it with a single vectorized numpy
    computation; these tests pin (1) exact numerical equivalence with the
    pure-Python metric it replaces, including its zero-norm-row edge case,
    and (2) that the real-world worst case stays fast."""

    def test_matches_pure_python_cosine_similarity_exactly(self):
        random.seed(11)
        # every 13th compound has all-zero features -> exercises the zero-norm guard
        hits = [
            {k: (0.0 if i % 13 == 0 else v) for k, v in _hit(
                -6.0, 0.5, mw=random.uniform(150, 650), logp=random.uniform(-1, 6),
                hbd=random.randint(0, 6), hba=random.randint(0, 12), rotb=random.randint(0, 12),
            ).items() if k in ("molecular_weight", "logp", "hbd", "hba", "rotatable_bonds")}
            for i in range(120)
        ]
        standardized = _standardize([_extract_features(h) for h in hits])
        sim = _pairwise_cosine_matrix(standardized)

        max_diff = 0.0
        for i in range(len(standardized)):
            for j in range(len(standardized)):
                expected = cosine_similarity(standardized[i], standardized[j])
                max_diff = max(max_diff, abs(expected - sim[i][j]))
        assert max_diff < 1e-9

    def test_n_10000_stays_well_under_the_old_5_minute_projection(self):
        """n=10_000 is BudgetSelectRequest.hits' actual max_length — the
        realistic worst case a client is allowed to send today.

        The 90s ceiling here is deliberately loose: it guards only against
        a regression back to the pure-Python O(n^2) Q-matrix construction
        this feature replaced (projected 5+ minutes at this n). It is NOT
        a tight perf budget for the whole pipeline — the simulated-
        annealing search after the matrix build is real, pre-existing,
        CPU-bound work whose wall time varies a lot with host/container
        CPU allocation (live-measured 2026-08-13: ~6.6s on the dev host,
        ~31s inside the deployed Docker container, same code, same n).
        See test_matrix_build_alone_is_fast below for the tight bound that
        actually pins the vectorization fix itself."""
        random.seed(3)
        hits = [_hit(
            random.uniform(-12, -4), random.uniform(0.2, 0.9),
            herg=random.choice(["LOW", "MEDIUM", "HIGH"]),
            cyp3a4=random.choice(["LOW", "MEDIUM", "HIGH"]),
            mw=random.uniform(200, 600), logp=random.uniform(0, 5),
            hbd=random.randint(0, 5), hba=random.randint(0, 10), rotb=random.randint(0, 10),
        ) for _ in range(10_000)]

        t0 = time.perf_counter()
        result = select_budget_subset(hits, k_select=20)
        elapsed = time.perf_counter() - t0

        assert len(result.selected_indices) == 20
        assert result.is_feasible is True
        assert elapsed < 90.0, f"regressed back toward O(n^2) Python: {elapsed:.1f}s"

    def test_matrix_build_alone_is_fast(self):
        """Isolates just the part this feature actually changed (Q-matrix
        construction), separate from the pre-existing SA search loop's
        much larger and more variable cost above. Tight bound is
        appropriate here since _pairwise_cosine_matrix is a single BLAS
        matmul with no search/iteration in it."""
        random.seed(3)
        hits = [_hit(
            random.uniform(-12, -4), random.uniform(0.2, 0.9),
            mw=random.uniform(200, 600), logp=random.uniform(0, 5),
            hbd=random.randint(0, 5), hba=random.randint(0, 10), rotb=random.randint(0, 10),
        ) for _ in range(10_000)]
        standardized = _standardize([_extract_features(h) for h in hits])

        t0 = time.perf_counter()
        sim = _pairwise_cosine_matrix(standardized)
        elapsed = time.perf_counter() - t0

        assert sim.shape == (10_000, 10_000)
        assert elapsed < 10.0, f"vectorized matrix build regressed: {elapsed:.1f}s"


class TestThetaScorePrefilter:
    """2026-08-18: theta-score Stage 1 pre-filter, applied to core/
    budget_hit_selector.py per the same mechanism verified in
    docs/solvers/AMPLITUDE_SELECTOR_WRAP_EXPERIMENT_2026-08-18.md part 3 and
    integrated into api/routes/pharma_discovery.py earlier the same day.
    Proves the guarantee that actually matters: every genuinely excellent
    hit survives into the pool passed to the expensive diversity solver,
    even when it's a tiny minority among a large majority of poor hits (the
    realistic screening-funnel case) -- not that the FINAL k_select picks
    include them, which is legitimately also shaped by the diversity penalty
    (already covered by test_prefers_diverse_over_near_duplicates)."""

    def _make_mixed_quality_hits(self, n_total, n_good=5):
        hits = []
        for i in range(n_total - n_good):
            hits.append({
                **_hit(-6.0, 0.3, herg="HIGH", cyp3a4="HIGH"),
                "id": f"BAD_{i}",
            })
        for i in range(n_good):
            hits.append({
                **_hit(-12.0, 0.95, herg="LOW", cyp3a4="LOW"),
                "id": f"GOOD_{i}",
            })
        return hits

    def test_below_threshold_is_a_no_op(self):
        hits = self._make_mixed_quality_hits(50, n_good=5)
        desirability = _desirability(hits)
        kept = _theta_prefilter_indices(desirability, k_select=5)
        assert kept == list(range(50)), "must not shrink below _PREFILTER_THRESHOLD"

    def test_large_n_rare_good_hits_all_survive_prefilter(self):
        # 10,000 hits, only 5 genuinely good ones -- a random draw of the
        # pool size below would recover ~0.25 of them on average
        # (pool_size * n_good / n_total = 500 * 5 / 10_000); theta-score
        # ranking must recover all 5, deterministically.
        n_total = 10_000
        hits = self._make_mixed_quality_hits(n_total, n_good=5)
        desirability = _desirability(hits)

        for _ in range(3):  # repeat -- must be deterministic, not lucky
            kept = _theta_prefilter_indices(desirability, k_select=20)
            assert len(kept) == _PREFILTER_POOL_MIN
            good_recovered = sum(1 for i in kept if hits[i]["id"].startswith("GOOD_"))
            assert good_recovered == 5, (
                f"theta-score prefilter should deterministically keep all 5 "
                f"GOOD hits out of {n_total} ({n_total - 5} bad), got {good_recovered}/5"
            )

    def test_select_budget_subset_discloses_prefilter_counts(self):
        n_total = 10_000
        hits = self._make_mixed_quality_hits(n_total, n_good=5)
        result = select_budget_subset(hits, k_select=20, n_restarts=5, sa_rounds=100)
        assert result.n_considered == n_total
        assert result.n_after_prefilter == _PREFILTER_POOL_MIN
        assert result.is_feasible is True
        assert len(result.selected_indices) == 20
        # selected_indices must be valid positions in the ORIGINAL hits list,
        # not local indices into the shrunk pool.
        assert all(0 <= i < n_total for i in result.selected_indices)

    def test_select_budget_subset_end_to_end_recovers_good_hits(self):
        # With diversity_weight=0 this QUBO is fully separable (diagonal
        # matrix, no interaction terms) so the true optimum trivially is
        # "pick the 5 highest-desirability hits" -- CardinalitySwapSolver
        # was found (2026-08-18) to NOT reliably reach that optimum under
        # pure uniform-random swap sampling (see
        # core/cardinality_swap_solver.py's greedy-polish comment, 2026-08-19
        # fix), which this same scenario surfaced and now verifies fixed:
        # the deterministic best-improvement polish after SA finds the
        # remaining rare improving swaps that random sampling was missing.
        n_total = 10_000
        hits = self._make_mixed_quality_hits(n_total, n_good=5)
        result = select_budget_subset(hits, k_select=5, diversity_weight=0.0)
        good_selected = sum(1 for i in result.selected_indices if hits[i]["id"].startswith("GOOD_"))
        assert good_selected == 5, (
            f"theta-score prefilter puts all 5 GOOD hits in the solver's "
            f"pool, and the diagonal QUBO's true optimum selects all 5 -- "
            f"got only {good_selected}/5 selected"
        )
