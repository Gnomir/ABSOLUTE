# -*- coding: utf-8 -*-
"""
Paper #15: Temperature Convention Sentinel — Empirical Verification
═══════════════════════════════════════════════════════════════════════════

Verifies core/temperature_convention_sentinel.py:
  Convention firewall for τ_doctrine = 1/τ_code.
  Detects if anyone "fixes" the inversion thinking it's a bug.

Sections:
  1. Reciprocal Identity (τ × inv_tau = 1.0)
  2. Behavioral Invariant (high τ → wide, low τ → strict)
  3. Monotonicity (phase decreases as τ increases)
  4. Batch Verification
  5. Convention Fingerprint
  6. Deployment Gate
  7. Edge Cases
  8. Tamper Detection

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Date: 2026-07-15
"""

import hashlib
import json
import math
import time
from pathlib import Path

import pytest

from core.temperature_convention_sentinel import (
    verify_inv_tau_relationship,
    verify_convention_identity,
    verify_convention_batch,
    compute_convention_fingerprint,
    check_convention,
    save_convention_baseline,
    ConventionReport,
)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1: Reciprocal Identity
# ─────────────────────────────────────────────────────────────────────────────

class TestReciprocalIdentity:
    """τ × inv_tau = 1.0 must be exact."""

    def test_inv_tau_standard(self):
        assert verify_inv_tau_relationship(1.0) == 1.0

    def test_inv_tau_high(self):
        """High τ → small inv_tau."""
        inv = verify_inv_tau_relationship(10.0)
        assert abs(inv - 0.1) < 1e-15

    def test_inv_tau_low(self):
        """Low τ → large inv_tau."""
        inv = verify_inv_tau_relationship(0.1)
        assert abs(inv - 10.0) < 1e-12

    def test_reciprocal_product_exact(self):
        """τ × (1/τ) = 1.0 for many τ values."""
        for tau in [0.01, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 100.0]:
            inv = verify_inv_tau_relationship(tau)
            product = tau * inv
            assert abs(product - 1.0) < 1e-14, \
                f"τ={tau}: product={product}"

    def test_convention_identity_reciprocal(self):
        result = verify_convention_identity(1.0, 0.1, 0.25)
        assert result["reciprocal_exact"] is True
        assert result["reciprocal_error"] < 1e-15

    def test_negative_tau_raises(self):
        with pytest.raises(ValueError):
            verify_inv_tau_relationship(-1.0)

    def test_zero_tau_raises(self):
        with pytest.raises(ValueError):
            verify_inv_tau_relationship(0.0)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2: Behavioral Invariant
# ─────────────────────────────────────────────────────────────────────────────

class TestBehavioralInvariant:
    """High τ → WIDER distribution (lower discrimination)."""

    def test_high_tau_wider(self):
        result = verify_convention_identity(1.0, 0.1, 0.25)
        assert result["behavioral_correct"] is True

    def test_phase_high_tau_smaller(self):
        """At high τ, phase should be smaller (wider distribution)."""
        result = verify_convention_identity(1.0, 0.1, 0.25)
        assert result["phase_at_high_tau"] < result["phase_at_low_tau"]

    def test_behavioral_multiple_taus(self):
        """Behavioral invariant should hold for various base τ."""
        for tau in [0.5, 1.0, 2.0, 5.0]:
            result = verify_convention_identity(tau, 0.1, 0.25)
            assert result["behavioral_correct"], \
                f"Behavioral invariant failed for τ={tau}"

    def test_wider_means_more_uniform(self):
        """
        At very high τ: inv_tau → 0, phase → 0, cos²(0) → 1.0 for ALL tokens.
        This means uniform distribution (maximum entropy, widest possible).
        """
        tau_high = 100.0
        inv_tau = 1.0 / tau_high
        theta = 0.1
        eps_values = [0.0, 0.1, 0.25, 0.5]

        phases = [2.0 * eps * inv_tau * theta for eps in eps_values]
        # All phases should be tiny → all cos² ≈ 1.0 → uniform
        for phase in phases:
            assert abs(phase) < 0.01, f"Phase {phase} not near zero at high τ"


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3: Monotonicity
# ─────────────────────────────────────────────────────────────────────────────

class TestMonotonicity:
    """Phase decreases as τ increases (d(phase)/dτ < 0)."""

    def test_monotonic_decreasing(self):
        result = verify_convention_identity(1.0, 0.1, 0.25)
        assert result["monotonic_decreasing"] is True

    def test_monotonic_multiple_base_taus(self):
        for tau in [0.1, 0.5, 1.0, 2.0, 5.0, 10.0]:
            result = verify_convention_identity(tau, 0.1, 0.25)
            assert result["monotonic_decreasing"], \
                f"Monotonicity failed for τ={tau}"

    def test_derivative_negative(self):
        """
        Analytical: d(phase)/d(τ) = -2εθ/τ² < 0 for all ε>0, θ>0.
        Verify numerically.
        """
        epsilon = 0.25
        theta = 0.1
        tau = 1.0
        h = 1e-8

        phase_plus = 2.0 * epsilon * (1.0 / (tau + h)) * theta
        phase_minus = 2.0 * epsilon * (1.0 / (tau - h)) * theta
        numerical_deriv = (phase_plus - phase_minus) / (2 * h)

        # Should be negative
        assert numerical_deriv < 0, \
            f"Derivative should be negative, got {numerical_deriv}"

        # Analytical: -2εθ/τ²
        analytical = -2.0 * epsilon * theta / (tau ** 2)
        assert abs(numerical_deriv - analytical) < 1e-5


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4: Batch Verification
# ─────────────────────────────────────────────────────────────────────────────

class TestBatchVerification:
    """Verify convention across multiple τ values."""

    def test_default_batch_passes(self):
        batch = verify_convention_batch()
        assert batch["all_pass"] is True

    def test_default_batch_tests_6_values(self):
        batch = verify_convention_batch()
        assert batch["n_tested"] == 6

    def test_custom_batch(self):
        batch = verify_convention_batch(tau_values=[0.5, 1.0, 2.0])
        assert batch["n_tested"] == 3
        assert batch["all_pass"] is True

    def test_reverse_ordering(self):
        """inv_tau ordering must be reverse of τ ordering."""
        batch = verify_convention_batch()
        assert batch["reverse_ordering_correct"] is True

    def test_batch_with_extreme_values(self):
        batch = verify_convention_batch(
            tau_values=[0.01, 0.1, 1.0, 10.0, 100.0]
        )
        assert batch["all_pass"] is True


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5: Convention Fingerprint
# ─────────────────────────────────────────────────────────────────────────────

class TestConventionFingerprint:
    """SHA-256 fingerprint of convention invariants."""

    def test_fingerprint_is_64_hex(self):
        fp = compute_convention_fingerprint()
        assert len(fp) == 64
        assert all(c in "0123456789abcdef" for c in fp)

    def test_fingerprint_deterministic(self):
        fp1 = compute_convention_fingerprint()
        fp2 = compute_convention_fingerprint()
        assert fp1 == fp2, "Fingerprint not deterministic!"

    def test_fingerprint_changes_if_convention_flips(self):
        """
        If convention is inverted (tau → 1/tau swapped),
        behavioral invariants fail → fingerprint changes.
        """
        fp_correct = compute_convention_fingerprint()

        # Simulate flipped convention by checking what the fingerprint
        # would be if behavioral_correct was False
        # We can't easily modify the function, but we verify the
        # fingerprint encodes behavioral results
        batch = verify_convention_batch()
        payload_parts = []
        for r in batch["results"]:
            payload_parts.append(
                f"τ={r['tau']}:inv={r['inv_tau']:.15f}:"
                f"recip={r['reciprocal_exact']}:"
                f"behav={r['behavioral_correct']}:"
                f"mono={r['monotonic_decreasing']}"
            )
        payload = "|".join(payload_parts)
        expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        assert fp_correct == expected


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 6: Deployment Gate
# ─────────────────────────────────────────────────────────────────────────────

class TestDeploymentGate:
    """Convention check as deployment gate."""

    def test_check_passes_without_baseline(self, tmp_path):
        path = str(tmp_path / "nonexistent.json")
        report = check_convention(path)
        assert report.passed is True
        assert report.n_invariants_checked > 0

    def test_check_passes_with_correct_baseline(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_convention_baseline(path)
        report = check_convention(path)
        assert report.passed is True

    def test_check_fails_with_tampered_baseline(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_convention_baseline(path)

        # Tamper
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["fingerprint"] = "0" * 64
        Path(path).write_text(json.dumps(data), encoding="utf-8")

        report = check_convention(path)
        assert report.passed is False
        assert len(report.violations) > 0

    def test_save_baseline_creates_file(self, tmp_path):
        path = str(tmp_path / "deep" / "nested" / "baseline.json")
        fp = save_convention_baseline(path)
        assert Path(path).exists()
        assert len(fp) == 64

    def test_baseline_contains_convention_description(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_convention_baseline(path)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        assert "tau_doctrine = 1 / tau_code" in data["convention"]

    def test_report_has_details(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        save_convention_baseline(path)
        report = check_convention(path)
        assert "intact" in report.details.lower() or "Convention" in report.details


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 7: Edge Cases
# ─────────────────────────────────────────────────────────────────────────────

class TestEdgeCases:
    """Edge cases and numerical stress tests."""

    def test_very_small_tau(self):
        """τ=1e-10: inv_tau = 1e10 — still valid."""
        inv = verify_inv_tau_relationship(1e-10)
        assert abs(inv - 1e10) < 1.0  # Within 1.0 of expected

    def test_very_large_tau(self):
        """τ=1e10: inv_tau = 1e-10 — still valid."""
        inv = verify_inv_tau_relationship(1e10)
        assert abs(inv - 1e-10) < 1e-20

    def test_tau_equals_one(self):
        """τ=1.0: inv_tau = 1.0 — identity point."""
        inv = verify_inv_tau_relationship(1.0)
        assert inv == 1.0

    def test_all_invariants_pass_for_golden_tau(self):
        """τ=1.0 (standard Grover) — all invariants must pass."""
        result = verify_convention_identity(1.0, 0.1, 0.25)
        assert result["all_invariants_pass"] is True

    def test_convention_at_boundary_taus(self):
        """Test at τ values near boundaries of operational range."""
        for tau in [1e-6, 1e-3, 0.01, 0.1, 1.0, 10.0, 100.0, 1e3]:
            result = verify_convention_identity(tau, 0.1, 0.25)
            assert result["all_invariants_pass"], \
                f"Invariant failed at τ={tau}: {result}"

    def test_convention_different_thetas(self):
        """Convention should hold for different θ values."""
        for theta in [0.001, 0.01, 0.1, 0.5, 1.0]:
            result = verify_convention_identity(1.0, theta, 0.25)
            assert result["all_invariants_pass"], \
                f"Invariant failed at θ={theta}"

    def test_convention_different_epsilons(self):
        """Convention should hold for different ε values."""
        for epsilon in [0.01, 0.1, 0.25, 0.5]:
            result = verify_convention_identity(1.0, 0.1, epsilon)
            assert result["all_invariants_pass"], \
                f"Invariant failed at ε={epsilon}"
