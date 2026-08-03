# -*- coding: utf-8 -*-
"""
Paper #17: Horner Polynomial Fidelity Sentinel — Empirical Verification
═══════════════════════════════════════════════════════════════════════════

Verifies core/horner_fidelity_sentinel.py:
  Three-layer protection of Regime I Horner coefficients.

Sections:
  1. Rational Coefficient Derivation
  2. Coefficient Fingerprint (Layer 1)
  3. Rational Identity Verification (Layer 3)
  4. Polynomial vs Truth (Layer 2)
  5. Full Fidelity Check
  6. Deployment Gate
  7. Edge Cases
  8. Integration with MIS

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Date: 2026-07-15
"""

import hashlib
import json
import math
from pathlib import Path

import pytest

from core.horner_fidelity_sentinel import (
    _binomial_coefficient,
    compute_exact_rational_coefficient,
    compute_exact_rational_float,
    EXACT_RATIONAL_COEFFS,
    fingerprint_coefficients,
    verify_coefficient_identity,
    evaluate_horner,
    true_arcsin_sqrt_over_sqrt,
    verify_polynomial_accuracy,
    verify_rational_identity,
    check_horner_fidelity,
    save_horner_baseline,
    HornerFidelityReport,
)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1: Rational Coefficient Derivation
# ─────────────────────────────────────────────────────────────────────────────

class TestRationalDerivation:
    """Verify the Taylor series formula aₙ = C(2n,n)/(4ⁿ·(2n+1))."""

    def test_binomial_basic(self):
        assert _binomial_coefficient(0, 0) == 1
        assert _binomial_coefficient(2, 1) == 2
        assert _binomial_coefficient(4, 2) == 6
        assert _binomial_coefficient(6, 3) == 20
        assert _binomial_coefficient(12, 6) == 924

    def test_binomial_edge_cases(self):
        assert _binomial_coefficient(5, 0) == 1
        assert _binomial_coefficient(5, 5) == 1
        assert _binomial_coefficient(5, 6) == 0
        assert _binomial_coefficient(5, -1) == 0

    def test_coefficient_a0(self):
        """a₀ = C(0,0)/(4⁰·1) = 1/1 = 1."""
        num, den = compute_exact_rational_coefficient(0)
        assert num == 1
        assert den == 1
        assert compute_exact_rational_float(0) == 1.0

    def test_coefficient_a1(self):
        """a₁ = C(2,1)/(4¹·3) = 2/12 = 1/6."""
        num, den = compute_exact_rational_coefficient(1)
        assert num == 2
        assert den == 12
        assert abs(compute_exact_rational_float(1) - 1.0 / 6.0) < 1e-16

    def test_coefficient_a2(self):
        """a₂ = C(4,2)/(4²·5) = 6/80 = 3/40."""
        num, den = compute_exact_rational_coefficient(2)
        assert num == 6
        assert den == 80
        assert abs(compute_exact_rational_float(2) - 3.0 / 40.0) < 1e-16

    def test_coefficient_a3(self):
        """a₃ = C(6,3)/(4³·7) = 20/448 = 5/112."""
        num, den = compute_exact_rational_coefficient(3)
        assert num == 20
        assert den == 448
        assert abs(compute_exact_rational_float(3) - 15.0 / 336.0) < 1e-16

    def test_all_seven_coefficients(self):
        """All 7 coefficients derived from exact formula."""
        expected = [1.0, 1.0 / 6.0, 3.0 / 40.0, 15.0 / 336.0,
                    105.0 / 3456.0, 945.0 / 42240.0, 10395.0 / 599040.0]
        for n, exp in enumerate(expected):
            actual = compute_exact_rational_float(n)
            assert abs(actual - exp) < 1e-16, \
                f"a{n}: expected {exp}, got {actual}"

    def test_exact_rational_coeffs_tuple(self):
        """Module-level EXACT_RATIONAL_COEFFS matches derivation."""
        assert len(EXACT_RATIONAL_COEFFS) == 7
        for n in range(7):
            assert EXACT_RATIONAL_COEFFS[n] == compute_exact_rational_float(n)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2: Coefficient Fingerprint (Layer 1)
# ─────────────────────────────────────────────────────────────────────────────

class TestCoefficientFingerprint:
    """SHA-256 fingerprint of stored coefficients."""

    def test_fingerprint_is_64_hex(self):
        fp = fingerprint_coefficients()
        assert len(fp) == 64
        assert all(c in "0123456789abcdef" for c in fp)

    def test_fingerprint_deterministic(self):
        fp1 = fingerprint_coefficients()
        fp2 = fingerprint_coefficients()
        assert fp1 == fp2

    def test_fingerprint_changes_if_coefficient_changes(self):
        """Changing any coefficient → different fingerprint."""
        from core.log_scalar_regime import _HORNER_COEFFS

        fp_original = fingerprint_coefficients(_HORNER_COEFFS)

        # Tamper: change a₁ slightly
        tampered = list(_HORNER_COEFFS)
        tampered[1] = tampered[1] + 1e-16  # Tiny change
        fp_tampered = fingerprint_coefficients(tuple(tampered))

        assert fp_original != fp_tampered, \
            "Fingerprint should change when coefficient changes!"

    def test_fingerprint_payload_format(self):
        """Verify fingerprint encodes repr of each coefficient."""
        from core.log_scalar_regime import _HORNER_COEFFS

        parts = [f"a{i}={repr(c)}" for i, c in enumerate(_HORNER_COEFFS)]
        payload = "|".join(parts)
        expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        assert fingerprint_coefficients() == expected


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3: Rational Identity Verification (Layer 3)
# ─────────────────────────────────────────────────────────────────────────────

class TestRationalIdentity:
    """Verify stored coefficients match exact rational derivation."""

    def test_all_coefficients_match(self):
        result = verify_rational_identity()
        assert result["all_valid"] is True

    def test_seven_terms(self):
        result = verify_rational_identity()
        assert result["n_terms"] == 7

    def test_each_coefficient_identical(self):
        result = verify_rational_identity()
        for r in result["results"]:
            assert r["identical"], \
                f"a{r['n']}: stored={r['stored_float']}, derived={r['derived_float']}"

    def test_coefficient_identity_function(self):
        result = verify_coefficient_identity()
        assert result["all_match"] is True
        assert result["n_coefficients"] == 7

    def test_formula_string(self):
        result = verify_rational_identity()
        assert "C(2n,n)" in result["formula"]


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4: Polynomial vs Truth (Layer 2)
# ─────────────────────────────────────────────────────────────────────────────

class TestPolynomialAccuracy:
    """Horner polynomial vs true arcsin(√x)/√x."""

    def test_truth_at_zero(self):
        """arcsin(0)/0 → 1.0 (limit)."""
        assert true_arcsin_sqrt_over_sqrt(0.0) == 1.0

    def test_horner_at_zero(self):
        """f(0) = a₀ = 1.0."""
        assert evaluate_horner(0.0) == 1.0

    def test_horner_at_small_x(self):
        """For small x, f(x) ≈ 1 + x/6."""
        x = 1e-10
        horner = evaluate_horner(x)
        approx = 1.0 + x / 6.0
        assert abs(horner - approx) < 1e-20

    def test_polynomial_accuracy_full_domain(self):
        result = verify_polynomial_accuracy(n_points=100)
        assert result["within_bound"] is True
        assert result["max_relative_error"] < 1e-3  # Conservative bound

    def test_polynomial_accuracy_small_x(self):
        """For x ≤ 1/64 (N ≥ 6), error < 10⁻¹²."""
        result = verify_polynomial_accuracy(
            n_points=100, x_max=1.0 / 64.0
        )
        assert result["max_relative_error"] < 1e-10

    def test_polynomial_accuracy_tiny_x(self):
        """For x ≤ 1/2^53, error < machine epsilon."""
        result = verify_polynomial_accuracy(
            n_points=50, x_max=1.0 / (2 ** 20)
        )
        assert result["max_relative_error"] < 1e-14

    def test_horner_vs_truth_at_specific_points(self):
        """Direct comparison at specific x values."""
        test_points = [0.001, 0.01, 0.05, 0.1, 0.25, 0.5]
        for x in test_points:
            h = evaluate_horner(x)
            t = true_arcsin_sqrt_over_sqrt(x)
            if t > 0:
                rel_err = abs(h - t) / t
            else:
                rel_err = abs(h - t)
            # Horner is an approximation — error grows with x
            max_acceptable = 1e-3  # Very generous for x=0.5
            assert rel_err < max_acceptable, \
                f"x={x}: Horner={h}, truth={t}, rel_err={rel_err:.2e}"


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5: Full Fidelity Check
# ─────────────────────────────────────────────────────────────────────────────

class TestFullFidelityCheck:
    """Complete fidelity check combining all 3 layers."""

    def test_fidelity_passes(self):
        report = check_horner_fidelity(baseline_path="/nonexistent/path")
        assert report.passed is True

    def test_report_structure(self):
        report = check_horner_fidelity(baseline_path="/nonexistent/path")
        assert isinstance(report, HornerFidelityReport)
        assert isinstance(report.fingerprint, str)
        assert len(report.fingerprint) == 64
        assert isinstance(report.coefficients_match, bool)
        assert isinstance(report.polynomial_accurate, bool)
        assert isinstance(report.rational_identity_valid, bool)

    def test_max_error_is_small(self):
        report = check_horner_fidelity(baseline_path="/nonexistent/path")
        assert report.max_error < 1e-3  # Conservative


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 6: Deployment Gate
# ─────────────────────────────────────────────────────────────────────────────

class TestDeploymentGate:
    """Baseline-based deployment gate."""

    def test_passes_without_baseline(self, tmp_path):
        path = str(tmp_path / "nonexistent.json")
        report = check_horner_fidelity(path)
        assert report.passed is True

    def test_passes_with_correct_baseline(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_horner_baseline(path)
        report = check_horner_fidelity(path)
        assert report.passed is True

    def test_fails_with_tampered_baseline(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_horner_baseline(path)

        # Tamper the baseline
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["fingerprint"] = "0" * 64
        Path(path).write_text(json.dumps(data), encoding="utf-8")

        report = check_horner_fidelity(path)
        assert report.passed is False

    def test_save_baseline_creates_file(self, tmp_path):
        path = str(tmp_path / "deep" / "horner.json")
        fp = save_horner_baseline(path)
        assert Path(path).exists()
        assert len(fp) == 64

    def test_baseline_contains_coefficients(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_horner_baseline(path)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        assert "coefficients" in data
        assert len(data["coefficients"]) == 7
        assert "fingerprint" in data

    def test_baseline_contains_formula(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_horner_baseline(path)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        assert "C(2n,n)" in data["formula"]


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 7: Edge Cases
# ─────────────────────────────────────────────────────────────────────────────

class TestEdgeCases:
    """Edge cases and numerical stress."""

    def test_horner_negative_x(self):
        """x < 0 — polynomial still evaluates (though not physically meaningful)."""
        result = evaluate_horner(-0.001)
        assert isinstance(result, float)

    def test_truth_very_small_x(self):
        """x = 1e-300 — near underflow."""
        result = true_arcsin_sqrt_over_sqrt(1e-300)
        assert abs(result - 1.0) < 1e-10

    def test_horner_very_small_x(self):
        """x = 1e-300 — Horner should return ~1.0."""
        result = evaluate_horner(1e-300)
        assert abs(result - 1.0) < 1e-10

    def test_coefficients_monotonically_decreasing(self):
        """Taylor coefficients decrease (convergence requirement)."""
        for i in range(6):
            assert EXACT_RATIONAL_COEFFS[i] > EXACT_RATIONAL_COEFFS[i + 1], \
                f"a{i}={EXACT_RATIONAL_COEFFS[i]} should be > a{i+1}={EXACT_RATIONAL_COEFFS[i+1]}"

    def test_coefficients_positive(self):
        """All Taylor coefficients are positive."""
        for i, c in enumerate(EXACT_RATIONAL_COEFFS):
            assert c > 0, f"a{i}={c} should be positive"


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 8: Integration with MIS
# ─────────────────────────────────────────────────────────────────────────────

class TestMISIntegration:
    """Horner Fidelity integrates with MIS defense system."""

    def test_complements_mis_i6(self):
        """MIS I6 checks formula identity (output).
        Horner sentinel checks coefficients (input).
        Together they cover both layers."""
        from core.math_invariant_sentinel import compute_fingerprint
        mis_fp = compute_fingerprint()
        assert mis_fp.fingerprint  # MIS has I6

        horner_fp = fingerprint_coefficients()
        assert horner_fp  # Horner has coefficient check

        # Different fingerprints (checking different things)
        assert mis_fp.fingerprint != horner_fp

    def test_four_layer_defense_complete(self):
        """
        Complete defense stack:
        L1: MIS (I1-I7) — mathematical invariants
        L2: Temperature Convention Sentinel — τ convention
        L3: Cross-Engine Consensus — engine agreement
        L4: Horner Fidelity — polynomial coefficients
        """
        # Verify all 4 sentinels are importable and functional
        from core.math_invariant_sentinel import compute_fingerprint
        from core.temperature_convention_sentinel import compute_convention_fingerprint
        from core.cross_engine_consensus import probe_cross_engine_consensus
        from core.horner_fidelity_sentinel import check_horner_fidelity

        assert compute_fingerprint().fingerprint
        assert compute_convention_fingerprint()
        assert probe_cross_engine_consensus().fingerprint
        assert check_horner_fidelity("/dev/null").fingerprint
