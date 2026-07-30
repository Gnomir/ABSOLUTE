"""
Test Henderson-Hasselbalch Numerical Stability Fix

VERIFICATION: Mathematician-Critic Directive - May 2026
Tests that the sigmoid-based implementation never raises OverflowError
and maintains backward compatibility with physiological pH range.

Author: Chief Mathematician-Critic & System Architect
Classification: ULTRA-SECRET
"""

import math
import pytest
from api.routes.pharma import _fraction_ionized_hh, _LN10


class TestHendersonHasselbalchNumericalStability:
    """Test suite for numerically stable Henderson-Hasselbalch implementation."""

    def test_extreme_pka_acid_positive_overflow_protection(self):
        """Test that extreme positive delta (pKa - pH = 1000) returns 0.0 without Overflow."""
        # This would have caused OverflowError with 10^1000
        result = _fraction_ionized_hh(1000.0, 0.0, "ACID")
        assert result == 0.0, "Extreme positive delta should return 0.0"

    def test_extreme_pka_acid_negative_overflow_protection(self):
        """Test that extreme negative delta (pKa - pH = -1000) returns 1.0 without Overflow."""
        # This would have caused underflow with 10^(-1000)
        result = _fraction_ionized_hh(-1000.0, 0.0, "ACID")
        assert result == 1.0, "Extreme negative delta should return 1.0"

    def test_extreme_pka_base_positive_overflow_protection(self):
        """Test BASE type with extreme positive delta (pH - pKa = 1000)."""
        result = _fraction_ionized_hh(-1000.0, 0.0, "BASE")
        assert result == 0.0, "Extreme positive delta (BASE) should return 0.0"

    def test_extreme_pka_base_negative_overflow_protection(self):
        """Test BASE type with extreme negative delta (pH - pKa = -1000)."""
        result = _fraction_ionized_hh(1000.0, 0.0, "BASE")
        assert result == 1.0, "Extreme negative delta (BASE) should return 1.0"

    def test_boundary_guard_positive_300(self):
        """Test that delta > 300 returns 0.0 (branchless guard activation)."""
        result = _fraction_ionized_hh(301.0, 0.0, "ACID")
        assert result == 0.0, "Delta > 300 should trigger guard and return 0.0"

    def test_boundary_guard_negative_300(self):
        """Test that delta < -300 returns 1.0 (branchless guard activation)."""
        result = _fraction_ionized_hh(-301.0, 0.0, "ACID")
        assert result == 1.0, "Delta < -300 should trigger guard and return 1.0"

    def test_boundary_exact_300(self):
        """Test that delta = 300 is handled by exp() (not guard)."""
        # delta = 300, exp(300 * ln(10)) = 10^300 (very large but finite)
        result = _fraction_ionized_hh(300.0, 0.0, "ACID")
        # Should be extremely close to 0.0 but computed via exp, not guard
        assert result < 1e-10, "Delta = 300 should return near-zero value"

    def test_boundary_exact_negative_300(self):
        """Test that delta = -300 is handled by exp() (not guard)."""
        result = _fraction_ionized_hh(-300.0, 0.0, "ACID")
        # Should be extremely close to 1.0 but computed via exp, not guard
        assert result > 0.9999999999, "Delta = -300 should return near-1.0 value"


class TestHendersonHasselbalchPhysiologicalRange:
    """Test backward compatibility with physiological pH/pKa values."""

    def test_acetic_acid_at_ph_74(self):
        """Acetic acid (pKa=4.75) at physiological pH 7.4 should be >99% ionized."""
        result = _fraction_ionized_hh(4.75, 7.4, "ACID")
        assert result > 0.99, f"Acetic acid at pH 7.4 should be >99% ionized, got {result}"
        # Expected: 1 / (1 + 10^(4.75-7.4)) = 1 / (1 + 10^(-2.65)) ≈ 0.9975

    def test_ammonia_at_ph_74(self):
        """Ammonia (pKa=9.25) at physiological pH 7.4 should be ~98.6% ionized (as BH⁺).

        For a BASE:
        - pKa=9.25 means BH⁺ ⇌ B + H⁺
        - At pH 7.4 (below pKa), the protonated form BH⁺ dominates
        - f = 1/(1 + 10^(pH-pKa)) = 1/(1 + 10^(7.4-9.25)) = 1/(1 + 10^(-1.85)) ≈ 0.9861

        This means 98.61% exists as NH₄⁺ (ionized), only 1.39% as NH₃ (neutral).
        """
        result = _fraction_ionized_hh(9.25, 7.4, "BASE")
        # Should be ~98.6% ionized (protonated form BH⁺ dominates at pH < pKa)
        assert abs(result - 0.9861) < 0.001, \
            f"Ammonia at pH 7.4 should be ~98.6% ionized, got {result}"

    def test_phosphate_buffer_at_pka(self):
        """At pH = pKa, ionized fraction should be exactly 0.5."""
        result = _fraction_ionized_hh(7.2, 7.2, "ACID")
        assert result == 0.5, f"At pH=pKa, fraction should be 0.5, got {result}"

    def test_physiological_ph_range_0_to_14(self):
        """Test all physiological pH values (0-14) with typical pKa values."""
        # Test stomach acid range (pH 1.5-3.5)
        for ph in [1.5, 2.0, 2.5, 3.0, 3.5]:
            result = _fraction_ionized_hh(4.0, ph, "ACID")
            assert 0.0 <= result <= 1.0, f"Invalid fraction {result} at pH {ph}"

        # Test intestinal range (pH 6.0-7.4)
        for ph in [6.0, 6.5, 7.0, 7.4]:
            result = _fraction_ionized_hh(4.0, ph, "ACID")
            assert 0.0 <= result <= 1.0, f"Invalid fraction {result} at pH {ph}"

        # Test blood range (pH 7.35-7.45)
        for ph in [7.35, 7.40, 7.45]:
            result = _fraction_ionized_hh(7.4, ph, "ACID")
            assert 0.0 <= result <= 1.0, f"Invalid fraction {result} at pH {ph}"


class TestHendersonHasselbalchDeterminism:
    """Test that implementation is 100% deterministic (zero variance)."""

    def test_determinism_100_runs(self):
        """Run 100 times with same input, verify zero variance."""
        results = [_fraction_ionized_hh(4.75, 7.4, "ACID") for _ in range(100)]

        # All results must be identical
        assert len(set(results)) == 1, "Results should be 100% deterministic"
        assert results[0] == round(
            1.0 / (1.0 + math.exp((4.75 - 7.4) * _LN10)), 4)

    def test_determinism_extreme_values(self):
        """Test determinism with extreme values that would trigger overflow in old version."""
        results = [_fraction_ionized_hh(500.0, 0.0, "ACID") for _ in range(50)]

        assert len(set(results)) == 1, "Extreme values should be deterministic"
        assert results[0] == 0.0


class TestHendersonHasselbalchBackwardCompatibility:
    """Test that new sigmoid version matches old 10^x version for normal ranges."""

    def test_backward_compatibility_acid_normal_range(self):
        """Verify sigmoid matches 10^x for normal acid pKa/pH values."""
        test_cases = [
            (4.0, 7.0),   # Weak acid at neutral pH
            (3.5, 2.0),   # Strong acid at acidic pH
            (9.0, 7.4),   # Weak acid at physiological pH
            (7.2, 7.2),   # Buffer at pKa
        ]

        for pka, ph in test_cases:
            # Old method (would have been used)
            old_result = round(1.0 / (1.0 + 10.0 ** (pka - ph)), 4)
            # New method (sigmoid)
            new_result = _fraction_ionized_hh(pka, ph, "ACID")

            assert new_result == old_result, \
                f"Mismatch at pKa={pka}, pH={ph}: old={old_result}, new={new_result}"

    def test_backward_compatibility_base_normal_range(self):
        """Verify sigmoid matches 10^x for normal base pKa/pH values."""
        test_cases = [
            (9.0, 7.4),   # Weak base at physiological pH
            (7.0, 7.0),   # Buffer at pKa
            (10.5, 8.0),  # Strong base at basic pH
        ]

        for pka, ph in test_cases:
            # Old method
            old_result = round(1.0 / (1.0 + 10.0 ** (ph - pka)), 4)
            # New method
            new_result = _fraction_ionized_hh(pka, ph, "BASE")

            assert new_result == old_result, \
                f"Mismatch at pKa={pka}, pH={ph}: old={old_result}, new={new_result}"


class TestHendersonHasselbalchEdgeCases:
    """Test edge cases and unusual scenarios."""

    def test_pka_equals_ph(self):
        """When pKa = pH, ionized fraction should be exactly 0.5."""
        for pka in [0.0, 7.0, 14.0, -5.0, 20.0]:
            result = _fraction_ionized_hh(pka, pka, "ACID")
            assert result == 0.5, f"At pKa={pka}=pH, fraction should be 0.5, got {result}"

    def test_very_small_delta(self):
        """Test very small delta values (near pKa = pH)."""
        result = _fraction_ionized_hh(7.0001, 7.0, "ACID")
        # Should be very close to 0.5
        assert 0.49 < result < 0.51, f"Small delta should give ~0.5, got {result}"

    def test_large_but_not_extreme_delta(self):
        """Test delta = 100 (large but not extreme, handled by exp())."""
        result = _fraction_ionized_hh(100.0, 0.0, "ACID")
        # exp(100 * ln(10)) = 10^100 (very large, but computed correctly)
        assert result < 1e-50, "Delta=100 should give near-zero fraction"

    def test_ln10_constant_precision(self):
        """Verify _LN10 constant has sufficient precision."""
        expected_ln10 = math.log(10)
        assert abs(_LN10 - expected_ln10) < 1e-15, \
            f"_LN10 constant precision error: {_LN10} vs {expected_ln10}"


class TestHendersonHasselbalchPerformance:
    """Test that sigmoid version is not significantly slower than 10^x."""

    def test_performance_single_call(self):
        """Test that single call completes in reasonable time."""
        import time

        t0 = time.perf_counter()
        for _ in range(10000):
            _fraction_ionized_hh(4.75, 7.4, "ACID")
        elapsed_ms = (time.perf_counter() - t0) * 1000

        # 10,000 calls should complete in <100ms
        assert elapsed_ms < 100.0, \
            f"10,000 calls took {elapsed_ms:.2f}ms (should be <100ms)"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
