# -*- coding: utf-8 -*-
"""Tests for core/precognition_sampling.py -- the phi-equidistributed
representative sampling used by POST /pharma/admet to bound ML inference
cost on large real compound batches (see module docstring for the
~396ms/compound measurement that motivates this)."""
import math

from core.precognition_sampling import (
    coverage_disclosure,
    phi_equidistant_indices,
    precognition_sample_size,
)


class TestPrecognitionSampleSize:

    def test_matches_sqrt_formula(self):
        assert precognition_sample_size(1_000_000) == 1000
        assert precognition_sample_size(10_000) == 100
        assert precognition_sample_size(100) == 10

    def test_zero_returns_one(self):
        assert precognition_sample_size(0) == 1

    def test_negative_returns_one(self):
        assert precognition_sample_size(-5) == 1

    def test_matches_pharma_discovery_implementation(self):
        """Single source of truth check: pharma_discovery.py's own
        _precognition_sample uses the identical max(1, int(sqrt(n)))
        formula -- if either drifts, screening and ADMET sampling would
        silently disagree on what "the representative sample size" means."""
        from api.routes.pharma_discovery import _precognition_sample
        for n in (1, 10, 1000, 12345, 1_000_000):
            assert precognition_sample_size(n) == _precognition_sample(n, 0.8)


class TestPhiEquidistantIndices:

    def test_empty_for_zero_n(self):
        assert phi_equidistant_indices(0, 10) == []

    def test_empty_for_zero_k(self):
        assert phi_equidistant_indices(100, 0) == []

    def test_returns_exactly_k_unique_sorted_indices(self):
        indices = phi_equidistant_indices(1000, 50)
        assert len(indices) == 50
        assert len(set(indices)) == 50
        assert indices == sorted(indices)

    def test_all_indices_in_range(self):
        indices = phi_equidistant_indices(1000, 50)
        assert all(0 <= i < 1000 for i in indices)

    def test_k_equals_n_covers_almost_everything(self):
        """At k == n_total the golden-ratio sequence must still return
        exactly n_total unique positions -- i.e. the whole range."""
        n = 200
        indices = phi_equidistant_indices(n, n)
        assert len(indices) == n
        assert set(indices) == set(range(n))

    def test_k_greater_than_n_is_clamped(self):
        indices = phi_equidistant_indices(50, 500)
        assert len(indices) == 50
        assert set(indices) == set(range(50))

    def test_deterministic_same_input_same_output(self):
        a = phi_equidistant_indices(10_000, 100)
        b = phi_equidistant_indices(10_000, 100)
        assert a == b

    def test_no_aliasing_against_periodic_structure(self):
        """The whole point of using phi instead of a fixed stride: sample
        a library that is periodically structured (e.g. every 96 rows is
        one microplate) and confirm the sample does NOT land on the same
        within-period offset every time (a stride of e.g. 96 or 48 would
        systematically pick the same plate position forever)."""
        n_total = 96 * 200  # 200 plates of 96 wells each
        k = precognition_sample_size(n_total)  # sqrt(19200) ~= 138
        indices = phi_equidistant_indices(n_total, k)
        offsets = {i % 96 for i in indices}
        # A fixed-stride sample this size would collapse onto a handful of
        # offsets; the golden-ratio sequence should spread across most of
        # the 96 possible within-plate positions.
        assert len(offsets) > 96 * 0.5, (
            f"only {len(offsets)}/96 distinct within-plate offsets hit -- "
            f"sampling is aliasing against the periodic structure"
        )

    def test_roughly_uniform_coverage_across_thirds(self):
        """Weyl equidistribution: each sub-interval should receive hits
        roughly proportional to its width, not clustered at one end."""
        n_total = 9000
        k = 300
        indices = phi_equidistant_indices(n_total, k)
        thirds = [0, 0, 0]
        for i in indices:
            thirds[min(2, i // 3000)] += 1
        expected = k / 3.0
        for count in thirds:
            assert abs(count - expected) < expected * 0.35, (
                f"thirds={thirds} not roughly uniform (expected ~{expected} each)"
            )


class TestCoverageDisclosure:
    """ISS-040: sampling is coverage, not search. The disclosure must state
    the real evaluated share and must never present sampling as an
    O(sqrt(N)) search."""

    def test_none_when_nothing_was_dropped(self):
        assert coverage_disclosure(100, 100) is None
        assert coverage_disclosure(10, None) is None
        assert coverage_disclosure(None, 100) is None

    def test_fraction_is_exact_share_of_library(self):
        d = coverage_disclosure(1000, 1_000_000)
        assert d["evaluated_fraction"] == 0.001
        assert d["unevaluated_count"] == 999_000
        assert "0.10%" in d["note"]

    def test_note_denies_search_claim(self):
        note = coverage_disclosure(10, 100)["note"]
        assert "not search" in note
        assert "not an O(sqrt(N)) search" in note
        assert "all N" in note

    def test_sampled_set_matches_disclosed_fraction(self):
        """The disclosed share is the real share of indices the sampler picks."""
        for n in (100, 10_000, 1_000_000):
            k = precognition_sample_size(n)
            idx = phi_equidistant_indices(n, k)
            assert coverage_disclosure(len(idx), n)["evaluated_fraction"] == len(idx) / n
