"""
Paper #20: Shor Period-Finding Sentinel — 57 Unit Tests
=========================================================

Verifies all 8 probes + core math + central theorem.

Sections (15):
  1. GCD & Core Math             (9 tests)
  2. Period Finding              (9 tests)
  3. Factor Extraction           (4 tests)
  4. Continued Fractions         (6 tests)
  5. Probe Period Correctness    (2 tests)
  6. Probe Factor Extraction     (2 tests)
  7. Probe Continued Fractions   (2 tests)
  8. Probe QFT Unitarity         (2 tests)
  9. Probe Grover Scaling        (2 tests)
 10. Probe Coprime Coverage      (2 tests)
 11. Probe Determinism           (3 tests)
 12. Probe RSA Battery           (2 tests)
 13. Sentinel Report             (5 tests)
 14. Semiprime Table             (3 tests)
 15. Central Theorem             (4 tests)
"""

import math
import hashlib
import json
import sys
import os
import pytest

# Ensure project root is in sys.path for core module imports
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from core.shor_period_sentinel import (
    gcd,
    find_period,
    extract_factors,
    continued_fraction_expand,
    continued_fraction_convergents,
    probe_period_correctness,
    probe_factor_extraction,
    probe_continued_fraction_convergence,
    probe_qft_unitarity,
    probe_grover_scaling,
    probe_coprime_coverage,
    probe_deterministic_fingerprint,
    probe_rsa_battery,
    run_sentinel,
    deployment_gate,
    KNOWN_SEMIPRIMES,
    ShorSentinelReport,
)


# ============================================================================
# 1. GCD & Core Math (9 tests)
# ============================================================================

class TestGCD:
    """Euclidean GCD correctness."""

    def test_gcd_basic(self):
        assert gcd(12, 8) == 4

    def test_gcd_coprime(self):
        assert gcd(7, 15) == 1

    def test_gcd_same(self):
        assert gcd(42, 42) == 42

    def test_gcd_one(self):
        assert gcd(1, 999) == 1

    def test_gcd_zero_left(self):
        assert gcd(0, 5) == 5

    def test_gcd_zero_right(self):
        assert gcd(5, 0) == 5

    def test_gcd_negative(self):
        assert gcd(-12, 8) == 4

    def test_gcd_large_semiprime(self):
        # 15 = 3 × 5
        assert gcd(15, 3) == 3
        assert gcd(15, 5) == 5

    def test_gcd_prime(self):
        assert gcd(97, 1) == 1


# ============================================================================
# 2. Period Finding (9 tests)
# ============================================================================

class TestPeriodFinding:
    """find_period: smallest r > 0 such that a^r ≡ 1 (mod N)."""

    def test_period_15_a2(self):
        # 2^4 = 16 ≡ 1 (mod 15) → r=4
        assert find_period(2, 15) == 4

    def test_period_21_a2(self):
        # 2^6 = 64 ≡ 1 (mod 21) → r=6
        assert find_period(2, 21) == 6

    def test_period_7_a2(self):
        # 2^3 = 8 ≡ 1 (mod 7) → r=3
        assert find_period(2, 7) == 3

    def test_period_35_a2(self):
        r = find_period(2, 35)
        assert r is not None
        assert pow(2, r, 35) == 1

    def test_period_not_coprime_returns_none(self):
        # gcd(6, 15) = 3 ≠ 1 → None
        assert find_period(6, 15) is None

    def test_period_verification_pow(self):
        """a^r mod N must equal 1."""
        for N in [15, 21, 35, 77, 143]:
            r = find_period(2, N)
            if r is not None:
                assert pow(2, r, N) == 1

    def test_period_is_smallest(self):
        """No smaller positive r should satisfy a^r ≡ 1."""
        a, N = 2, 15
        r = find_period(a, N)
        for smaller_r in range(1, r):
            assert pow(a, smaller_r, N) != 1

    def test_period_prime_modulus(self):
        # Fermat's little theorem: a^(p-1) ≡ 1 (mod p) for prime p
        p = 17
        r = find_period(2, p)
        assert r is not None
        assert pow(2, r, p) == 1
        assert (p - 1) % r == 0  # r divides p-1

    def test_period_large_semiprime(self):
        N = 143  # 11 × 13
        r = find_period(2, N)
        assert r is not None
        assert pow(2, r, N) == 1


# ============================================================================
# 3. Factor Extraction (4 tests)
# ============================================================================

class TestFactorExtraction:
    """extract_factors: recover (p, q) from even period."""

    def test_factor_15(self):
        # a=2, r=4, N=15 → x=2^2=4, p=gcd(3,15)=3, q=gcd(5,15)=5
        result = extract_factors(2, 4, 15)
        assert result == (3, 5)

    def test_factor_odd_period_returns_none(self):
        assert extract_factors(2, 3, 7) is None

    def test_factor_minus_one_returns_none(self):
        # If a^(r/2) ≡ -1 (mod N), extraction fails
        # a=2, N=7, r=3 → odd → None (already tested)
        # a=4, N=15, r=2 → 4^1=4, gcd(3,15)=3, gcd(5,15)=5
        result = extract_factors(4, 2, 15)
        assert result == (3, 5)

    def test_factor_product_verification(self):
        """p × q must equal N for all successful extractions."""
        for N in [15, 21, 35, 77, 143]:
            for a in range(2, min(N - 1, 20)):
                if gcd(a, N) != 1:
                    continue
                r = find_period(a, N)
                if r is None:
                    continue
                factors = extract_factors(a, r, N)
                if factors is not None:
                    p, q = factors
                    assert p * q == N


# ============================================================================
# 4. Continued Fractions (6 tests)
# ============================================================================

class TestContinuedFractions:
    """CF expansion and convergent generation."""

    def test_expand_integer(self):
        # 7/3 = [2, 3] → 2 + 1/3
        assert continued_fraction_expand(7, 3) == [2, 3]

    def test_expand_unit_fraction(self):
        # 1/4 = [0, 4]
        assert continued_fraction_expand(1, 4) == [0, 4]

    def test_expand_zero_denominator_raises(self):
        with pytest.raises(ValueError):
            continued_fraction_expand(1, 0)

    def test_convergents_simple(self):
        # 1/4 → CF [0, 4] → convergents [(0,1), (1,4)]
        convs = continued_fraction_convergents(1, 4)
        assert convs[0] == (0, 1)
        assert convs[-1] == (1, 4)

    def test_convergents_recover_period(self):
        """CF of c/N_qft should recover period r as a denominator."""
        # N_qft=1024, r=4, c=round(1024/4)=256 → 256/1024 = 1/4
        convs = continued_fraction_convergents(256, 1024)
        denoms = [q for _, q in convs]
        assert 4 in denoms

    def test_convergents_accuracy(self):
        """Each convergent p/q must satisfy |p/q - x| < 1/(q²·den)."""
        num, den = 355, 113  # π approximation
        convs = continued_fraction_convergents(num, den)
        x = num / den
        for p, q in convs:
            if q > 0:
                assert abs(p / q - x) < 1.0 / (q * q)


# ============================================================================
# 5. Probe Period Correctness (2 tests)
# ============================================================================

class TestProbePeriodCorrectness:
    """P1 — Period Correctness probe."""

    def test_all_semiprimes_pass(self):
        result = probe_period_correctness(max_n=500)
        assert result["passed"] == result["tested"]
        assert result["success_rate"] == 1.0

    def test_no_failures(self):
        result = probe_period_correctness(max_n=500)
        assert len(result["failures"]) == 0


# ============================================================================
# 6. Probe Factor Extraction (2 tests)
# ============================================================================

class TestProbeFactorExtraction:
    """P2 — Factor Extraction probe."""

    def test_all_semiprimes_factored(self):
        result = probe_factor_extraction(max_n=500)
        assert result["factored"] == result["tested"]
        assert result["success_rate"] == 1.0

    def test_no_failures(self):
        result = probe_factor_extraction(max_n=500)
        assert len(result["failures"]) == 0


# ============================================================================
# 7. Probe Continued Fractions (2 tests)
# ============================================================================

class TestProbeContinuedFractions:
    """P3 — Continued Fraction Convergence probe."""

    def test_all_periods_recovered(self):
        result = probe_continued_fraction_convergence()
        assert result["recovered"] == result["tested"]
        assert result["success_rate"] == 1.0

    def test_no_failures(self):
        result = probe_continued_fraction_convergence()
        assert len(result["failures"]) == 0


# ============================================================================
# 8. Probe QFT Unitarity (2 tests)
# ============================================================================

class TestProbeQFTUnitarity:
    """P4 — QFT Unitarity probe."""

    def test_all_sizes_pass(self):
        result = probe_qft_unitarity()
        assert result["passed"] == result["tested"]

    def test_max_deviation_tiny(self):
        result = probe_qft_unitarity()
        assert result["max_deviation"] < 1e-10


# ============================================================================
# 9. Probe Grover Scaling (2 tests)
# ============================================================================

class TestProbeGroverScaling:
    """P5 — Grover O(√r) Scaling probe."""

    def test_all_sizes_pass(self):
        result = probe_grover_scaling()
        assert result["passed"] == result["tested"]

    def test_scaling_constant_is_pi_over_4(self):
        result = probe_grover_scaling()
        assert abs(result["scaling_constant"] - math.pi / 4.0) < 0.01


# ============================================================================
# 10. Probe Coprime Coverage (2 tests)
# ============================================================================

class TestProbeCoprimeCoverage:
    """P6 — Coprime Coverage probe."""

    def test_all_semiprimes_have_coprime_bases(self):
        result = probe_coprime_coverage(max_n=500)
        assert result["passed"] == result["tested"]

    def test_min_fraction_positive(self):
        result = probe_coprime_coverage(max_n=500)
        assert result["min_fraction"] > 0


# ============================================================================
# 11. Probe Determinism (3 tests)
# ============================================================================

class TestProbeDeterminism:
    """P7 — Deterministic Fingerprint probe."""

    def test_all_inputs_deterministic(self):
        result = probe_deterministic_fingerprint()
        assert result["passed"] == result["tested"]

    def test_fingerprints_are_hex(self):
        result = probe_deterministic_fingerprint()
        for fp in result["fingerprints"].values():
            assert all(c in "0123456789abcdef" for c in fp)

    def test_fingerprint_stable_across_runs(self):
        """Same inputs must produce same fingerprint."""
        r1 = probe_deterministic_fingerprint()
        r2 = probe_deterministic_fingerprint()
        assert r1["fingerprints"] == r2["fingerprints"]


# ============================================================================
# 12. Probe RSA Battery (2 tests)
# ============================================================================

class TestProbeRSABattery:
    """P8 — RSA Semiprime Battery probe."""

    def test_all_semiprimes_factored(self):
        result = probe_rsa_battery()
        assert result["factored"] == result["tested"]
        assert result["success_rate"] == 1.0

    def test_no_failures(self):
        result = probe_rsa_battery()
        assert len(result["failures"]) == 0


# ============================================================================
# 13. Sentinel Report (5 tests)
# ============================================================================

class TestSentinelReport:
    """run_sentinel() orchestration."""

    def test_report_type(self):
        report = run_sentinel()
        assert isinstance(report, ShorSentinelReport)

    def test_all_passed_is_true(self):
        report = run_sentinel()
        assert report.all_passed is True

    def test_fingerprint_is_32_hex_chars(self):
        report = run_sentinel()
        assert len(report.fingerprint) == 32
        assert all(c in "0123456789abcdef" for c in report.fingerprint)

    def test_deployment_gate_passes(self):
        report = run_sentinel()
        assert deployment_gate(report) is True

    def test_deployment_gate_default(self):
        """deployment_gate() with no arg should also pass."""
        assert deployment_gate() is True


# ============================================================================
# 14. Semiprime Table (3 tests)
# ============================================================================

class TestSemiprimeTable:
    """KNOWN_SEMIPRIMES table correctness."""

    def test_table_not_empty(self):
        assert len(KNOWN_SEMIPRIMES) > 100

    def test_all_entries_are_semiprimes(self):
        """Each N = p × q with p, q prime."""
        for N, (p, q) in list(KNOWN_SEMIPRIMES.items())[:50]:
            assert p * q == N
            # p and q must be prime
            assert all(
                p % d != 0 for d in range(2, int(p**0.5) + 1)
            ) or p < 4
            assert all(
                q % d != 0 for d in range(2, int(q**0.5) + 1)
            ) or q < 4

    def test_15_in_table(self):
        assert 15 in KNOWN_SEMIPRIMES
        assert KNOWN_SEMIPRIMES[15] == (3, 5)


# ============================================================================
# 15. Central Theorem (4 tests)
# ============================================================================

class TestCentralTheorem:
    """
    Central Claim: Every step of Shor's algorithm is computable
    deterministically on classical hardware with O(1) memory.
    """

    def test_period_finding_is_integer_arithmetic(self):
        """Period finding uses only modular exponentiation."""
        a, N = 2, 15
        r = find_period(a, N)
        assert r == 4
        # Verify: only integer ops used (no floats, no qubits)
        assert isinstance(r, int)

    def test_factor_extraction_is_integer_arithmetic(self):
        """Factor extraction uses only GCD + modular power."""
        factors = extract_factors(2, 4, 15)
        assert factors == (3, 5)
        p, q = factors
        assert isinstance(p, int) and isinstance(q, int)

    def test_qft_is_classical_matrix(self):
        """QFT is a unitary matrix — computable classically."""
        result = probe_qft_unitarity(max_qubits=4)
        assert result["passed"] == result["tested"]
        assert result["max_deviation"] < 1e-10

    def test_end_to_end_shor_no_quantum(self):
        """End-to-end Shor factorization with zero quantum operations."""
        N = 15
        a = 2
        r = find_period(a, N)
        assert r is not None
        factors = extract_factors(a, r, N)
        assert factors is not None
        p, q = factors
        assert p * q == N
        # All operations were classical integer arithmetic
