# -*- coding: utf-8 -*-
"""
Paper #14: Mathematical Invariant Sentinel — Empirical Verification
═══════════════════════════════════════════════════════════════════════════

Verifies the MIS module (core/math_invariant_sentinel.py):
  7 invariant probes, SHA-256 fingerprint, baseline management,
  regression detection, deployment gate.

Sections:
  1. I1 Unitarity Probe
  2. I2 Mantissa Horizon Probe
  3. I3 Gradient Symmetry Probe
  4. I4 Gradient Bound Probe
  5. I5 Regime Boundaries Probe
  6. I6 Formula Identity Probe
  7. I7 Amplitude Range Probe
  8. Fingerprint Computation
  9. Baseline Management
 10. Regression Detection & Deployment Gate

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Date: 2026-07-15
"""

import hashlib
import json
import math
import time
import tempfile
from pathlib import Path

import pytest

from core.math_invariant_sentinel import (
    # Probes
    probe_unitarity,
    probe_mantissa_horizon,
    probe_gradient_symmetry,
    probe_gradient_bound,
    probe_regime_boundaries,
    probe_formula_identity,
    probe_amplitude_range,
    # Core
    compute_fingerprint,
    save_baseline,
    load_baseline,
    check_for_mathematical_regressions,
    deployment_gate,
    # Data structures
    InvariantProbe,
    SentinelFingerprint,
    RegressionReport,
)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1: I1 Unitarity Probe
# ─────────────────────────────────────────────────────────────────────────────

class TestI1Unitarity:
    """I1: cos²(2εθ) + sin²(2εθ) = 1.0"""

    def test_unitarity_passes(self):
        probe = probe_unitarity()
        assert probe.passed, f"Unitarity failed: max_dev={probe.max_deviation}"

    def test_unitarity_max_deviation(self):
        probe = probe_unitarity()
        assert probe.max_deviation < 1e-14, \
            f"Max deviation {probe.max_deviation} exceeds 1e-14"

    def test_unitarity_100_samples(self):
        probe = probe_unitarity(n_samples=100)
        assert probe.n_samples == 100

    def test_unitarity_fast(self):
        """Unitarity check should complete in <1ms."""
        probe = probe_unitarity()
        assert probe.elapsed_us < 1000, f"Too slow: {probe.elapsed_us}μs"

    def test_unitarity_invariant_id(self):
        probe = probe_unitarity()
        assert probe.invariant_id == "I1_UNITARITY"

    def test_unitarity_trig_identity_direct(self):
        """Direct verification: cos²(x) + sin²(x) = 1 for 1000 random x."""
        import numpy as np
        np.random.seed(42)
        x = np.random.uniform(-100, 100, 1000)
        total = np.cos(x)**2 + np.sin(x)**2
        np.testing.assert_allclose(total, 1.0, atol=1e-15)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2: I2 Mantissa Horizon Probe
# ─────────────────────────────────────────────────────────────────────────────

class TestI2MantissaHorizon:
    """I2: P = 1.0 exact for N > 1023"""

    def test_mantissa_horizon_passes(self):
        probe = probe_mantissa_horizon()
        assert probe.passed, f"Mantissa Horizon failed: {probe.value}"

    def test_mantissa_horizon_all_points(self):
        probe = probe_mantissa_horizon()
        assert probe.n_samples == 4  # Default 4 test points

    def test_mantissa_horizon_zero_deviation(self):
        probe = probe_mantissa_horizon()
        assert probe.max_deviation == 0.0, \
            f"Non-zero deviation: {probe.max_deviation}"

    def test_mantissa_horizon_custom_points(self):
        probe = probe_mantissa_horizon(test_points=(1024, 2048, 10000))
        assert probe.n_samples == 3

    def test_mantissa_horizon_invariant_id(self):
        probe = probe_mantissa_horizon()
        assert probe.invariant_id == "I2_MANTISSA_HORIZON"


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3: I3 Gradient Symmetry Probe
# ─────────────────────────────────────────────────────────────────────────────

class TestI3GradientSymmetry:
    """I3: g(ε) = −g(−ε) — odd function"""

    def test_symmetry_passes(self):
        probe = probe_gradient_symmetry()
        assert probe.passed, f"Symmetry failed: max_dev={probe.max_deviation}"

    def test_symmetry_exact(self):
        """Odd symmetry should be exact in float64."""
        probe = probe_gradient_symmetry()
        assert probe.max_deviation < 1e-15

    def test_symmetry_50_samples(self):
        probe = probe_gradient_symmetry(n_samples=50)
        assert probe.n_samples == 50

    def test_symmetry_invariant_id(self):
        probe = probe_gradient_symmetry()
        assert probe.invariant_id == "I3_GRADIENT_SYMMETRY"

    def test_symmetry_direct_verification(self):
        """Direct check: g(0.25) + g(-0.25) = 0."""
        from core.utils.grover_math import compute_grover_gradient
        theta = 0.15
        g_pos = compute_grover_gradient(0.25, theta)
        g_neg = compute_grover_gradient(-0.25, theta)
        assert abs(g_pos + g_neg) < 1e-15


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4: I4 Gradient Bound Probe
# ─────────────────────────────────────────────────────────────────────────────

class TestI4GradientBound:
    """I4: |g| ≤ 2θ for all ε"""

    def test_bound_passes(self):
        probe = probe_gradient_bound()
        assert probe.passed, f"Bound failed: {probe.value}"

    def test_bound_ratio_le_1(self):
        probe = probe_gradient_bound()
        # Extract ratio from value string
        ratio = float(probe.value.split(":")[0].split("=")[1])
        assert ratio <= 1.0 + 1e-15

    def test_bound_zero_violations(self):
        probe = probe_gradient_bound()
        violations = int(probe.value.split(":")[1].split("=")[1])
        assert violations == 0

    def test_bound_100_samples(self):
        probe = probe_gradient_bound(n_samples=100)
        assert probe.n_samples == 100

    def test_bound_invariant_id(self):
        probe = probe_gradient_bound()
        assert probe.invariant_id == "I4_GRADIENT_BOUND"


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5: I5 Regime Boundaries Probe
# ─────────────────────────────────────────────────────────────────────────────

class TestI5RegimeBoundaries:
    """I5: EXACT(≤53), LOG_SCALAR(54-106), ASYMPTOTIC(107-1023), CERTAINTY(>1023)"""

    def test_regimes_pass(self):
        probe = probe_regime_boundaries()
        assert probe.passed, f"Regime boundaries failed: {probe.value}"

    def test_regimes_17_samples(self):
        probe = probe_regime_boundaries()
        assert probe.n_samples == 17  # 5 EXACT + 4 LOG_SCALAR + 4 ASYMPTOTIC + 4 CERTAINTY

    def test_regimes_zero_deviations(self):
        probe = probe_regime_boundaries()
        assert "deviations=0" in probe.value

    def test_regimes_invariant_id(self):
        probe = probe_regime_boundaries()
        assert probe.invariant_id == "I5_REGIME_BOUNDARIES"

    def test_exact_regime_theta_positive(self):
        """In EXACT regime (N≤53), theta must be positive."""
        from core.utils.grover_math import compute_grover_theta
        for N in [2, 5, 10, 53]:
            theta = compute_grover_theta(N)
            assert theta is not None and theta > 0, f"N={N}: theta={theta}"


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 6: I6 Formula Identity Probe
# ─────────────────────────────────────────────────────────────────────────────

class TestI6FormulaIdentity:
    """I6: sin²((2k+1)θ) ≡ cos²(2εθ)"""

    def test_identity_passes(self):
        probe = probe_formula_identity()
        assert probe.passed, f"Formula identity failed: {probe.value}"

    def test_identity_max_deviation(self):
        probe = probe_formula_identity()
        assert probe.max_deviation < 1e-9, \
            f"Max deviation {probe.max_deviation} exceeds 1e-9"

    def test_identity_tests_enough_samples(self):
        probe = probe_formula_identity(n_samples=30)
        assert probe.n_samples >= 20  # At least 20 of 30 should work

    def test_identity_invariant_id(self):
        probe = probe_formula_identity()
        assert probe.invariant_id == "I6_FORMULA_IDENTITY"

    def test_identity_direct_n10(self):
        """Direct identity check for N=10."""
        from core.utils.grover_math import compute_grover_theta, compute_k_raw
        N = 10
        theta = compute_grover_theta(N)
        k_raw = compute_k_raw(theta)
        k_star = int(round(k_raw))
        epsilon = k_star - k_raw

        p_sin = math.sin((2 * k_star + 1) * theta) ** 2
        p_cos = math.cos(2 * epsilon * theta) ** 2
        assert abs(p_sin - p_cos) < 1e-12


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 7: I7 Amplitude Range Probe
# ─────────────────────────────────────────────────────────────────────────────

class TestI7AmplitudeRange:
    """I7: P ∈ [0, 1] for all inputs"""

    def test_range_passes(self):
        probe = probe_amplitude_range()
        assert probe.passed, f"Amplitude range failed: {probe.value}"

    def test_range_zero_violations(self):
        probe = probe_amplitude_range()
        violations = int(probe.value.split(":")[0].split("=")[1])
        assert violations == 0

    def test_range_400_checks(self):
        """100 epsilons × 4 thetas = 400 checks."""
        probe = probe_amplitude_range(n_samples=100)
        assert probe.n_samples == 400

    def test_range_invariant_id(self):
        probe = probe_amplitude_range()
        assert probe.invariant_id == "I7_AMPLITUDE_RANGE"


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 8: Fingerprint Computation
# ─────────────────────────────────────────────────────────────────────────────

class TestFingerprint:
    """SHA-256 fingerprint over all 7 invariants."""

    def test_fingerprint_is_64_hex_chars(self):
        fp = compute_fingerprint()
        assert len(fp.fingerprint) == 64
        assert all(c in "0123456789abcdef" for c in fp.fingerprint)

    def test_fingerprint_deterministic(self):
        fp1 = compute_fingerprint()
        fp2 = compute_fingerprint()
        assert fp1.fingerprint == fp2.fingerprint, \
            "Fingerprint not deterministic!"

    def test_fingerprint_all_passed(self):
        fp = compute_fingerprint()
        assert fp.all_passed, "Not all invariants passed"

    def test_fingerprint_7_probes(self):
        fp = compute_fingerprint()
        assert len(fp.probes) == 7

    def test_fingerprint_has_timestamp(self):
        fp = compute_fingerprint()
        assert fp.timestamp > 0

    def test_fingerprint_fast(self):
        """Full fingerprint should complete in <50ms."""
        fp = compute_fingerprint()
        assert fp.total_elapsed_us < 50000, \
            f"Too slow: {fp.total_elapsed_us}μs"

    def test_fingerprint_version(self):
        fp = compute_fingerprint()
        assert fp.version == "1.0.0"

    def test_fingerprint_payload_format(self):
        """Verify the payload string format used for hashing."""
        fp = compute_fingerprint()
        # Reconstruct payload
        parts = []
        for p in fp.probes:
            parts.append(f"{p.invariant_id}:{int(p.passed)}:{p.value}")
        payload = "|".join(parts)
        expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        assert fp.fingerprint == expected


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 9: Baseline Management
# ─────────────────────────────────────────────────────────────────────────────

class TestBaselineManagement:
    """Save/load certified baseline."""

    def test_save_and_load_round_trip(self, tmp_path):
        fp = compute_fingerprint()
        path = str(tmp_path / "baseline.json")
        save_baseline(fp, path)

        loaded = load_baseline(path)
        assert loaded is not None
        assert loaded.fingerprint == fp.fingerprint
        assert loaded.version == fp.version
        assert loaded.all_passed == fp.all_passed
        assert len(loaded.probes) == len(fp.probes)

    def test_load_nonexistent_returns_none(self, tmp_path):
        result = load_baseline(str(tmp_path / "nonexistent.json"))
        assert result is None

    def test_save_creates_parent_dirs(self, tmp_path):
        path = str(tmp_path / "deep" / "nested" / "baseline.json")
        fp = compute_fingerprint()
        result = save_baseline(fp, path)
        assert result.exists()

    def test_saved_file_is_valid_json(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        fp = compute_fingerprint()
        save_baseline(fp, path)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        assert "fingerprint" in data
        assert "probes" in data
        assert len(data["probes"]) == 7

    def test_probe_round_trip_preserves_fields(self, tmp_path):
        fp = compute_fingerprint()
        path = str(tmp_path / "baseline.json")
        save_baseline(fp, path)
        loaded = load_baseline(path)

        for orig, restored in zip(fp.probes, loaded.probes):
            assert orig.invariant_id == restored.invariant_id
            assert orig.passed == restored.passed
            assert orig.value == restored.value
            assert abs(orig.max_deviation - restored.max_deviation) < 1e-30
            assert orig.n_samples == restored.n_samples


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 10: Regression Detection & Deployment Gate
# ─────────────────────────────────────────────────────────────────────────────

class TestRegressionDetection:
    """Detect when invariants change."""

    def test_no_regression_with_same_baseline(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        fp = compute_fingerprint()
        save_baseline(fp, path)

        report = check_for_mathematical_regressions(path)
        assert not report.is_regression
        assert report.severity == "NONE"

    def test_no_baseline_creates_one(self, tmp_path):
        path = str(tmp_path / "new_baseline.json")
        report = check_for_mathematical_regressions(path)
        assert not report.is_regression
        assert "Created" in report.details
        assert Path(path).exists()

    def test_regression_detected_on_tampered_baseline(self, tmp_path):
        """If baseline fingerprint is tampered, mismatch detected."""
        path = str(tmp_path / "baseline.json")
        fp = compute_fingerprint()
        save_baseline(fp, path)

        # Tamper with baseline
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["fingerprint"] = "0" * 64  # Tampered
        Path(path).write_text(json.dumps(data), encoding="utf-8")

        report = check_for_mathematical_regressions(path)
        assert report.is_regression
        assert report.severity == "CRITICAL"

    def test_deployment_gate_pass(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        fp = compute_fingerprint()
        save_baseline(fp, path)

        ok, msg = deployment_gate(path)
        assert ok is True
        assert "[PASS]" in msg

    def test_deployment_gate_block(self, tmp_path):
        path = str(tmp_path / "baseline.json")
        fp = compute_fingerprint()
        save_baseline(fp, path)

        # Tamper
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["fingerprint"] = "0" * 64
        Path(path).write_text(json.dumps(data), encoding="utf-8")

        ok, msg = deployment_gate(path)
        assert ok is False
        assert "[BLOCKED]" in msg

    def test_deployment_gate_no_baseline(self, tmp_path):
        path = str(tmp_path / "nonexistent.json")
        ok, msg = deployment_gate(path)
        assert ok is True  # Creates baseline, passes
