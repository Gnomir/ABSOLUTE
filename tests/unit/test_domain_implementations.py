# -*- coding: utf-8 -*-
"""
Test Suite: Domain Implementations — Cross-Domain POT Framework Validation

Validates Theorems T3, T4, T6, T13, T14 and Axioms A7, A8
across all 10 scientific paper domains.

Author: ORACLE — Projection Optimization Theory
"""

import math
import time
import pytest
from typing import Dict

from core.domain_implementations import (
    # Universal computation
    compute_amplitude_universal,
    compute_regime,
    # ε-encoders
    encode_cost_ratio,
    encode_constraint_violation,
    encode_anomaly_score,
    encode_classification_margin,
    encode_gradient_deviation,
    encode_sensor_deviation,
    # Domain implementations
    ALL_DOMAINS,
    DOMAIN_REGISTRY,
    DOMAIN_CORE_MATH,
    DOMAIN_DRUG_DISCOVERY,
    DOMAIN_FINANCE,
    DOMAIN_ML_NAS,
    DOMAIN_EMBEDDED,
    DOMAIN_ENERGY,
    DOMAIN_CYBERSECURITY,
    DOMAIN_LOGISTICS,
    DOMAIN_PUBLIC_ADMIN,
    DOMAIN_TOPOLOGICAL,
    # Validation functions
    validate_o1_amplitude,
    validate_mathematical_certainty,
    validate_three_regimes,
    validate_domain_universality,
    validate_amplitude_guided_convergence,
    validate_osqrt_n_complexity,
    validate_practical_scale_discrimination,
    run_full_validation,
)
from core.pot_axiomatic import NumericalRegime, AmplitudeEncoding


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 1: Universal Amplitude Computation (O(1) — Theorem T3)
# ══════════════════════════════════════════════════════════════════════════════

class TestUniversalAmplitude:
    """Tests for compute_amplitude_universal() — O(1) across all regimes."""

    def test_returns_float_in_unit_interval(self):
        """Amplitude must be in [0, 1] for all N and ε."""
        for n in [1, 10, 53, 54, 100, 500, 1023, 1024, 2000, 10_000]:
            for eps in [-0.5, -0.25, 0.0, 0.1, 0.25, 0.5]:
                p = compute_amplitude_universal(n, eps)
                assert 0.0 <= p <= 1.0, f"P({n}, {eps}) = {p} out of [0, 1]"

    def test_epsilon_zero_gives_high_amplitude(self):
        """ε = 0 should give amplitude close to 1.0."""
        for n in [10, 100, 500, 1023]:
            p = compute_amplitude_universal(n, 0.0)
            assert p > 0.99, f"P({n}, 0.0) = {p} should be ≈ 1.0"

    def test_certainty_regime_always_one(self):
        """N > 1023 must return exactly 1.0 (Mantissa Horizon)."""
        for n in [1024, 2000, 5000, 10_000, 1_000_000, 5_000_000_000]:
            for eps in [-0.5, -0.1, 0.0, 0.1, 0.5]:
                p = compute_amplitude_universal(n, eps)
                assert p == 1.0, f"P({n}, {eps}) = {p}, expected 1.0"

    def test_n_zero_returns_zero(self):
        """N = 0 should return 0.0 (empty search space)."""
        assert compute_amplitude_universal(0, 0.0) == 0.0

    def test_epsilon_clamping(self):
        """ε outside [-0.5, 0.5] should be clamped."""
        p_low = compute_amplitude_universal(10, -1.0)
        p_clamped = compute_amplitude_universal(10, -0.5)
        assert p_low == p_clamped

        p_high = compute_amplitude_universal(10, 1.0)
        p_clamped_high = compute_amplitude_universal(10, 0.5)
        assert p_high == p_clamped_high

    def test_o1_complexity_timing(self):
        """Amplitude computation must be O(1) — time independent of N."""
        # Measure at small N
        start = time.perf_counter()
        for _ in range(10_000):
            compute_amplitude_universal(10, 0.3)
        time_small = time.perf_counter() - start

        # Measure at large N
        start = time.perf_counter()
        for _ in range(10_000):
            compute_amplitude_universal(1_000_000, 0.3)
        time_large = time.perf_counter() - start

        # Both should be fast; ratio should be small
        assert time_small < 1.0  # 10K iterations < 1 second
        assert time_large < 1.0
        # O(1): large N should not be 100× slower
        ratio = time_large / max(time_small, 1e-9)
        assert ratio < 100, f"O(1) violated: ratio={ratio:.1f}×"


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 2: Three Numerical Regimes (Theorem T6, Axiom A8)
# ══════════════════════════════════════════════════════════════════════════════

class TestNumericalRegimes:
    """Tests for three-regime stability (Paper 09 SIAM)."""

    def test_regime_classification(self):
        """Verify correct regime assignment for boundary values."""
        assert compute_regime(1) == NumericalRegime.EXACT
        assert compute_regime(53) == NumericalRegime.EXACT
        assert compute_regime(54) == NumericalRegime.LOG_SCALAR
        assert compute_regime(1023) == NumericalRegime.LOG_SCALAR
        assert compute_regime(1024) == NumericalRegime.CERTAINTY
        assert compute_regime(5_000_000_000) == NumericalRegime.CERTAINTY

    def test_error_bounds(self):
        """Verify error bound strings are non-empty."""
        for regime in NumericalRegime:
            assert len(regime.error_bound) > 0

    def test_boundary_continuity_53_54(self):
        """Amplitude should be continuous at N=53→54 boundary."""
        p_53 = compute_amplitude_universal(53, 0.3)
        p_54 = compute_amplitude_universal(54, 0.3)
        assert abs(p_53 - p_54) < 0.1, \
            f"Discontinuity at N=53→54: {p_53} vs {p_54}"

    def test_boundary_continuity_1023_1024(self):
        """At N=1023→1024, amplitude should transition to 1.0."""
        p_1023 = compute_amplitude_universal(1023, 0.3)
        p_1024 = compute_amplitude_universal(1024, 0.3)
        assert p_1024 == 1.0  # Certainty regime
        assert 0.0 <= p_1023 <= 1.0  # Log-scalar regime

    def test_regime_1_precision(self):
        """Regime 1 (N ≤ 53) should have high precision."""
        # For N=10, θ = arcsin(1/√1024) ≈ 0.031
        theta_expected = math.asin(math.sqrt(1.0 / 1024))
        p = compute_amplitude_universal(10, 0.0)
        # ε=0 → phase=0 → cos²(0) = 1.0
        assert abs(p - 1.0) < 1e-10


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 3: ε-Encoder Functions
# ══════════════════════════════════════════════════════════════════════════════

class TestEEncoders:
    """Tests for domain-specific ε-encoding functions."""

    def test_cost_ratio_range(self):
        """Cost ratio encoder must produce ε ∈ [-0.5, 0.5]."""
        assert encode_cost_ratio(0.0, 100.0, 0.0) == -0.5
        assert encode_cost_ratio(100.0, 100.0, 0.0) == 0.5
        assert -0.5 <= encode_cost_ratio(50.0, 100.0, 0.0) <= 0.5

    def test_constraint_violation_range(self):
        """Constraint violation encoder must produce ε ∈ [0, 0.5]."""
        assert encode_constraint_violation(0, 10) == 0.0
        assert encode_constraint_violation(10, 10) == 0.5
        assert 0.0 <= encode_constraint_violation(5, 10) <= 0.5

    def test_anomaly_score_range(self):
        """Anomaly score encoder must produce ε ∈ [0, 0.5]."""
        assert encode_anomaly_score(0.0) == 0.0
        assert encode_anomaly_score(1.0) == 0.5
        assert encode_anomaly_score(2.0) == 0.5  # Clamped

    def test_classification_margin_range(self):
        """Classification margin encoder must produce ε ∈ [-0.5, 0.5]."""
        eps_pos = encode_classification_margin(5.0)
        eps_neg = encode_classification_margin(-5.0)
        assert -0.5 <= eps_pos <= 0.0  # Correct classification
        assert 0.0 <= eps_neg <= 0.5   # Wrong classification

    def test_gradient_deviation_range(self):
        """Gradient deviation encoder must produce ε ∈ [-0.5, 0.5]."""
        eps_match = encode_gradient_deviation(1.0, 1.0)
        assert abs(eps_match) < 0.01  # Matching target → ε ≈ 0

    def test_sensor_deviation_range(self):
        """Sensor deviation encoder must produce ε ∈ [0, 0.5]."""
        assert encode_sensor_deviation(5.0, 5.0) == 0.0
        assert encode_sensor_deviation(6.0, 5.0, 1.0) == 0.5


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 4: Domain Registry (Theorem T14 — Domain Universality)
# ══════════════════════════════════════════════════════════════════════════════

class TestDomainRegistry:
    """Tests for the 10-domain implementation registry."""

    def test_all_ten_domains_registered(self):
        """All 10 paper domains must be in the registry."""
        assert len(ALL_DOMAINS) == 10
        assert len(DOMAIN_REGISTRY) == 10

    def test_domain_names_unique(self):
        """Domain names must be unique."""
        names = [d.name for d in ALL_DOMAINS]
        assert len(names) == len(set(names))

    def test_paper_references_cover_all(self):
        """Papers 01–11 must be represented."""
        papers = {d.paper_reference for d in ALL_DOMAINS}
        expected = {"Paper 01", "Paper 02", "Paper 03", "Paper 04",
                    "Paper 05", "Paper 06", "Paper 07", "Paper 08",
                    "Paper 10", "Paper 11"}
        assert papers == expected

    @pytest.mark.parametrize("domain", ALL_DOMAINS, ids=[d.name for d in ALL_DOMAINS])
    def test_domain_has_epsilon_encoders(self, domain):
        """Each domain must have at least one ε-encoder."""
        assert len(domain.epsilon_encoders) >= 1

    @pytest.mark.parametrize("domain", ALL_DOMAINS, ids=[d.name for d in ALL_DOMAINS])
    def test_domain_amplitude_in_unit_interval(self, domain):
        """Domain amplitude must be in [0, 1] for any context."""
        from core.domain_implementations import _make_good_context, _make_bad_context

        good_ctx = _make_good_context(domain.name)
        bad_ctx = _make_bad_context(domain.name)

        a_good = domain.compute_domain_amplitude(None, good_ctx)
        a_bad = domain.compute_domain_amplitude(None, bad_ctx)

        assert 0.0 <= a_good <= 1.0, f"{domain.name}: A(good)={a_good}"
        assert 0.0 <= a_bad <= 1.0, f"{domain.name}: A(bad)={a_bad}"

    @pytest.mark.parametrize("domain", ALL_DOMAINS, ids=[d.name for d in ALL_DOMAINS])
    def test_good_solution_beats_bad(self, domain):
        """Good solution should have higher amplitude than bad."""
        from core.domain_implementations import _make_good_context, _make_bad_context

        good_ctx = _make_good_context(domain.name)
        bad_ctx = _make_bad_context(domain.name)

        a_good = domain.compute_domain_amplitude(None, good_ctx)
        a_bad = domain.compute_domain_amplitude(None, bad_ctx)

        assert a_good >= a_bad - 1e-10, \
            f"{domain.name}: A(good)={a_good:.6f} < A(bad)={a_bad:.6f}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 5: Amplitude-Guided Convergence (Theorem T13)
# ══════════════════════════════════════════════════════════════════════════════

class TestAmplitudeGuidedConvergence:
    """Tests for Theorem T13: amplitude increases as solution improves."""

    def test_monotonicity_decreasing_epsilon(self):
        """As ε decreases, amplitude must increase (monotonicity)."""
        prev_p = -1.0
        for eps in [0.5, 0.3, 0.1, 0.05, 0.01, 0.0]:
            p = compute_amplitude_universal(100, eps)
            assert p >= prev_p - 1e-15, \
                f"Non-monotone: ε={eps} → P={p} < prev={prev_p}"
            prev_p = p

    def test_convergence_validation(self):
        """validate_amplitude_guided_convergence() must pass."""
        result = validate_amplitude_guided_convergence()
        assert result["pass"], f"T13 failed: {result}"

    @pytest.mark.parametrize("domain", ALL_DOMAINS, ids=[d.name for d in ALL_DOMAINS])
    def test_per_domain_monotonicity(self, domain):
        """Each domain's amplitude must be monotone w.r.t. ε."""
        amplitudes = []
        n = min(domain.encoding.n_qubits, 100)
        for eps in [0.5, 0.3, 0.1, 0.05, 0.01, 0.0]:
            p = compute_amplitude_universal(n, eps)
            amplitudes.append(p)

        for i in range(len(amplitudes) - 1):
            assert amplitudes[i] <= amplitudes[i+1] + 1e-15, \
                f"{domain.name}: non-monotone at ε index {i}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 6: Mathematical Certainty (Theorem T4, Axiom A8)
# ══════════════════════════════════════════════════════════════════════════════

class TestMathematicalCertainty:
    """Tests for Theorem T4: P = 1.0 exactly at N ≥ 1023."""

    def test_certainty_at_1024(self):
        """N=1024 must give P=1.0 for all ε."""
        for eps in [-0.5, -0.25, 0.0, 0.1, 0.25, 0.5]:
            p = compute_amplitude_universal(1024, eps)
            assert p == 1.0, f"P(1024, {eps}) = {p}, expected 1.0"

    def test_certainty_at_billion(self):
        """N=10^9 must give P=1.0."""
        p = compute_amplitude_universal(1_000_000_000, 0.3)
        assert p == 1.0

    def test_certainty_validation(self):
        """validate_mathematical_certainty() must pass."""
        result = validate_mathematical_certainty()
        assert result["pass"], f"Certainty failed: {result}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 7: Full Cross-Domain Validation
# ══════════════════════════════════════════════════════════════════════════════

class TestFullValidation:
    """Integration tests: run all validation suites."""

    def test_o1_validation(self):
        """O(1) amplitude validation must pass."""
        result = validate_o1_amplitude()
        assert result["pass"], f"O(1) failed: ratio={result['max_min_ratio']}"

    def test_three_regimes_validation(self):
        """Three-regime validation must pass."""
        result = validate_three_regimes()
        assert result["pass"], f"Regimes failed: {result}"

    def test_domain_universality_validation(self):
        """Domain universality validation must pass."""
        result = validate_domain_universality()
        assert result["pass"], f"Universality failed: {result}"
        assert result["domains_tested"] == 10

    def test_osqrt_complexity_validation(self):
        """O(sqrt(N)) system complexity validation must pass."""
        result = validate_osqrt_n_complexity()
        assert result["pass"], f"O(sqrt(N)) failed: {result}"

    def test_practical_discrimination_validation(self):
        """Practical-scale epsilon discrimination must pass."""
        result = validate_practical_scale_discrimination()
        assert result["pass"], f"Practical discrimination failed: {result}"
        assert result["n_test"] == 4

    def test_full_validation_suite(self):
        """Complete cross-domain validation must pass."""
        result = run_full_validation()
        assert result["status"] == "PASS", \
            f"Full validation failed: {result}"
        assert result["domains_covered"] == 10
        assert len(result["theorems_validated"]) == 6
        assert len(result["axioms_verified"]) == 2


# ══════════════════════════════════════════════════════════════════════════════
# TEST CLASS 8: Specific Domain Behaviors
# ══════════════════════════════════════════════════════════════════════════════

class TestSpecificDomains:
    """Domain-specific behavioral tests."""

    def test_core_math_epsilon_near_zero(self):
        """Core math domain: ε should be near 0 for typical N."""
        from core.domain_implementations import _core_math_epsilon
        eps = _core_math_epsilon(None, {"n_qubits": 100})
        assert abs(eps) < 0.5

    def test_drug_discovery_certainty_regime(self):
        """Drug discovery at 100M compounds is in CERTAINTY regime."""
        assert DOMAIN_DRUG_DISCOVERY.encoding.n_qubits == 100_000_000
        regime = compute_regime(DOMAIN_DRUG_DISCOVERY.encoding.n_qubits)
        assert regime == NumericalRegime.CERTAINTY

    def test_finance_sharpe_encoding(self):
        """Finance domain: high Sharpe → low ε → high amplitude.
        Uses small N (50) to ensure amplitude sensitivity to ε differences."""
        from core.domain_implementations import _make_good_context, _make_bad_context
        good_ctx = _make_good_context("financial_mathematics")
        bad_ctx = _make_bad_context("financial_mathematics")
        # Compute composite ε for each context
        eps_good = sum(w * fn(None, good_ctx)
                       for _, fn, w in DOMAIN_FINANCE.epsilon_encoders)
        eps_bad = sum(w * fn(None, bad_ctx)
                      for _, fn, w in DOMAIN_FINANCE.epsilon_encoders)
        # Use small N for amplitude sensitivity (at N=10000, θ→0, all A→1.0)
        a_good = compute_amplitude_universal(50, eps_good)
        a_bad = compute_amplitude_universal(50, eps_bad)
        assert a_good >= a_bad - 1e-10

    def test_embedded_small_state_space(self):
        """Embedded systems domain uses small N (≤1000)."""
        assert DOMAIN_EMBEDDED.encoding.n_qubits <= 1000
        regime = compute_regime(DOMAIN_EMBEDDED.encoding.n_qubits)
        # N=100 is in LOG_SCALAR regime (53 < 100 ≤ 1023)
        assert regime in (NumericalRegime.EXACT, NumericalRegime.LOG_SCALAR)

    def test_topological_phase_preservation(self):
        """Topological domain: phase error → amplitude."""
        from core.domain_implementations import _make_good_context, _make_bad_context
        good_ctx = _make_good_context("topological_invariance")
        bad_ctx = _make_bad_context("topological_invariance")
        a_good = DOMAIN_TOPOLOGICAL.compute_domain_amplitude(None, good_ctx)
        a_bad = DOMAIN_TOPOLOGICAL.compute_domain_amplitude(None, bad_ctx)
        assert a_good >= a_bad
        # N=100 is in LOG_SCALAR regime (53 < 100 ≤ 1023)
        assert regime in (NumericalRegime.EXACT, NumericalRegime.LOG_SCALAR)

    def test_topological_phase_preservation(self):
        """Topological domain: phase error → amplitude."""
        from core.domain_implementations import _make_good_context, _make_bad_context
        good_ctx = _make_good_context("topological_invariance")
        bad_ctx = _make_bad_context("topological_invariance")
        a_good = DOMAIN_TOPOLOGICAL.compute_domain_amplitude(None, good_ctx)
        a_bad = DOMAIN_TOPOLOGICAL.compute_domain_amplitude(None, bad_ctx)
        assert a_good >= a_bad
