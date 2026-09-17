# -*- coding: utf-8 -*-
"""
Correctness tests for core/zero_io_prefilter.py (K-249 follow-up,
11.09.2026, audit/findings/K.md) -- the real Python+numpy Zero-IO Binary
Pre-Filter Engine, before any throughput claim is trusted.
"""
import numpy as np
import pytest

from core.zero_io_prefilter import (
    RECORD_DTYPE,
    REQUIRED_MASK,
    is_valid_mask,
    pack_records,
    scan_binary_slice,
    soft_margin_multiplier,
    unpack_records,
)


class TestRecordLayout:
    def test_record_is_exactly_16_bytes(self):
        assert RECORD_DTYPE.itemsize == 16

    def test_required_mask_is_4_bits(self):
        assert REQUIRED_MASK == 0b01111


class TestPackUnpackRoundTrip:
    def test_round_trip_preserves_values(self):
        ids = np.array([1, 2, 3], dtype=np.uint64)
        dims = np.array([78.0, 50.0, 10.0], dtype=np.float32)
        flags = np.array([0b01111, 0b00000, 0b01110], dtype=np.uint32)

        buffer = pack_records(ids, dims, flags)
        assert len(buffer) == 3 * 16

        records = unpack_records(buffer)
        assert list(records["compound_id"]) == [1, 2, 3]
        np.testing.assert_allclose(records["pharmacophore_dim_n"], [78.0, 50.0, 10.0], rtol=1e-6)
        assert list(records["topo_flags"]) == [0b01111, 0b00000, 0b01110]

    def test_mismatched_lengths_raise(self):
        with pytest.raises(ValueError):
            pack_records(np.array([1, 2]), np.array([1.0]), np.array([1, 2]))

    def test_unpack_rejects_misaligned_buffer(self):
        with pytest.raises(ValueError):
            unpack_records(b"\x00" * 15)  # not a multiple of 16

    def test_unpack_is_zero_copy_view(self):
        """np.frombuffer must not copy -- the actual "Zero-IO" property."""
        ids = np.array([1], dtype=np.uint64)
        buffer = pack_records(ids, np.array([1.0], dtype=np.float32), np.array([1], dtype=np.uint32))
        records = unpack_records(buffer)
        assert records.base is not None  # a view, not an owned copy


class TestValidityMask:
    def test_all_bits_set_is_valid(self):
        flags = np.array([0b01111], dtype=np.uint32)
        assert is_valid_mask(flags)[0] == True  # noqa: E712

    def test_missing_one_bit_is_invalid(self):
        flags = np.array([0b01110, 0b01101, 0b01011, 0b00111], dtype=np.uint32)
        assert not is_valid_mask(flags).any()

    def test_extra_high_bits_still_valid(self):
        """Only the low 4 bits are the contract -- higher bits (e.g. a
        future extension flag) must not affect validity."""
        flags = np.array([0b11111111], dtype=np.uint32)
        assert is_valid_mask(flags)[0] == True  # noqa: E712


class TestScanBinarySlice:
    def _buffer(self, flags):
        n = len(flags)
        ids = np.arange(n, dtype=np.uint64)
        dims = np.full(n, 78.0, dtype=np.float32)
        return pack_records(ids, dims, np.array(flags, dtype=np.uint32))

    def test_below_min_score_returns_empty(self):
        buffer = self._buffer([0b01111, 0b01111])
        result = scan_binary_slice(buffer, min_score=0.9, score_p=0.5)
        assert len(result) == 0

    def test_above_min_score_filters_by_bitmask_only(self):
        buffer = self._buffer([0b01111, 0b01110, 0b01111])
        result = scan_binary_slice(buffer, min_score=0.5, score_p=1.0)
        assert list(result) == [0, 2]

    def test_empty_buffer(self):
        result = scan_binary_slice(b"", min_score=0.5, score_p=1.0)
        assert len(result) == 0


class TestSoftMarginMultiplier:
    """K-298 (18.09.2026, audit/findings/K.md): Soft-Margin Gating --
    a continuous, opt-in alternative to Stage 0's hard Lipinski cutoff."""

    def test_fully_compliant_compound_gets_multiplier_1(self):
        # Real, simple Lipinski-compliant compound (aspirin-scale properties).
        assert soft_margin_multiplier(mw=180.0, logp=1.2, hbd=1, hba=3) == pytest.approx(1.0)

    def test_at_exact_boundary_gets_multiplier_1(self):
        # Right at U_i on every property -- diff=0 everywhere, no penalty.
        assert soft_margin_multiplier(mw=500.0, logp=5.0, hbd=5, hba=10) == pytest.approx(1.0)

    def test_borderline_overshoot_gets_near_1_not_zero(self):
        # Real molecule (verified via RDKit): MW=503.59 -- only 3.59 Da past
        # the 500 Da boundary, otherwise fully compliant. Should survive
        # with a multiplier close to 1.0, not be treated the same as a
        # wildly non-drug-like compound.
        m = soft_margin_multiplier(mw=503.59, logp=1.13, hbd=2, hba=10)
        assert 0.99 < m < 1.0

    def test_severe_overshoot_gets_meaningfully_penalized(self):
        # Real Atorvastatin-scale MW (558.6, well past the boundary).
        m = soft_margin_multiplier(mw=558.64, logp=1.0, hbd=1, hba=2)
        assert m < 0.6

    def test_multiple_violated_properties_compound_the_penalty(self):
        single = soft_margin_multiplier(mw=550.0, logp=1.0, hbd=1, hba=2)
        multiple = soft_margin_multiplier(mw=550.0, logp=8.0, hbd=1, hba=2)
        assert multiple < single

    def test_none_input_returns_1_not_a_guess(self):
        """Same 'unknown treated permissively' convention as the hard
        _lipinski() check -- no fabricated penalty on missing data."""
        assert soft_margin_multiplier(mw=None, logp=1.0, hbd=1, hba=2) == 1.0
        assert soft_margin_multiplier(mw=300.0, logp=None, hbd=1, hba=2) == 1.0

    def test_result_always_in_valid_range(self):
        # At mw=5000 the penalty is large enough that exp(-gamma*penalty)
        # legitimately underflows to exactly 0.0 in float64 -- correct
        # behavior (an astronomically oversized compound), not a bug.
        for mw in (100.0, 500.0, 1000.0, 5000.0):
            m = soft_margin_multiplier(mw=mw, logp=2.0, hbd=1, hba=2)
            assert 0.0 <= m <= 1.0
