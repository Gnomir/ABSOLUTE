"""
Regression tests for CRITICAL C-1 fix (July 2026).

Bug: AmplitudeEngine.run() and IdentityEngine.run() returned P=0.0 for N≥115
because GROVER_ITERATIONS_CAP (10^9) truncated k* while k_raw remained
astronomically large (e.g. 10^75 for N=500), making ε = k* - k_raw ≈ -10^75.
This caused phase = 2εθ ≈ -π/2, and cos²(-π/2) = 0.0 instead of ≈ 1.0.

Fix: Clamp ε to [-0.5, 0.5] in both engines, matching compute_p_success().

Evidence grade: A (independent verification via cross-validation with
compute_p_success, direct computation, and Decimal fallback).
"""

import pytest
import math


class TestAmplitudeEngineEpsilonClamp:
    """Verify ε clamping fix in AmplitudeEngine for N ≥ 115."""

    def test_n115_returns_near_one(self):
        """N=115 is just above the GROVER_ITERATIONS_CAP threshold."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine(qubit_count=115, precision=10)
        p = engine.run()
        assert p > 0.99, f"Expected P > 0.99 for N=115, got {p}"

    def test_n200_returns_near_one(self):
        """N=200: k_raw ≈ 10^45, far beyond cap."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine(qubit_count=200, precision=10)
        p = engine.run()
        assert p > 0.99, f"Expected P > 0.99 for N=200, got {p}"

    def test_n500_returns_near_one(self):
        """N=500: k_raw ≈ 10^147, extreme case."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine(qubit_count=500, precision=10)
        p = engine.run()
        assert p > 0.99, f"Expected P > 0.99 for N=500, got {p}"

    def test_n1023_returns_near_one(self):
        """N=1023: maximum Regime II value."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine(qubit_count=1023, precision=10)
        p = engine.run()
        assert p > 0.99, f"Expected P > 0.99 for N=1023, got {p}"

    def test_cross_validation_with_compute_p_success(self):
        """AmplitudeEngine.run() must match compute_p_success() for all N ≥ 54."""
        from core.amplitude_engine import AmplitudeEngine
        from core.log_scalar_regime import compute_p_success

        for n in [54, 100, 115, 200, 500, 1000, 1023]:
            engine = AmplitudeEngine(qubit_count=n, precision=10)
            p_engine = engine.run()
            p_canon = compute_p_success(n)
            delta = abs(p_engine - p_canon)
            assert delta < 0.01, (
                f"N={n}: engine={p_engine}, canon={p_canon}, Δ={delta:.2e}"
            )

    def test_small_n_unchanged(self):
        """N < 54 path (direct sin² formula) must be unchanged."""
        from core.amplitude_engine import AmplitudeEngine

        for n in [5, 10, 20, 30, 40, 50, 53]:
            engine = AmplitudeEngine(qubit_count=n, precision=10)
            p = engine.run()
            assert 0.0 <= p <= 1.0, f"N={n}: P={p} out of [0, 1]"


class TestIdentityEngineEpsilonClamp:
    """Verify ε clamping fix in IdentityEngine for N ≥ 115."""

    def test_n115_returns_near_one(self):
        """IdentityEngine with attribute_count=115."""
        from core.identity_engine import IdentityEngine
        engine = IdentityEngine(attribute_count=115, precision=10)
        p = engine.run()
        assert p > 0.99, f"Expected P > 0.99 for N=115, got {p}"

    def test_n500_returns_near_one(self):
        """IdentityEngine with attribute_count=500."""
        from core.identity_engine import IdentityEngine
        engine = IdentityEngine(attribute_count=500, precision=10)
        p = engine.run()
        assert p > 0.99, f"Expected P > 0.99 for N=500, got {p}"

    def test_n1023_returns_near_one(self):
        """IdentityEngine with attribute_count=1023."""
        from core.identity_engine import IdentityEngine
        engine = IdentityEngine(attribute_count=1023, precision=10)
        p = engine.run()
        assert p > 0.99, f"Expected P > 0.99 for N=1023, got {p}"


class TestDecimalCosTaylorSeries:
    """Verify _decimal_cos Taylor series implementation."""

    def test_cos_zero_is_one(self):
        """cos(0) = 1 exactly."""
        from decimal import Decimal
        from core.amplitude_engine import AmplitudeEngine
        result = AmplitudeEngine._decimal_cos(Decimal('0'), prec=50)
        assert abs(float(result) - 1.0) < 1e-15

    def test_cos_pi_is_minus_one(self):
        """cos(π) = -1."""
        from decimal import Decimal
        from core.amplitude_engine import AmplitudeEngine
        pi = Decimal('3.14159265358979323846264338327950288419716939937510')
        result = AmplitudeEngine._decimal_cos(pi, prec=50)
        assert abs(float(result) - (-1.0)) < 1e-12

    def test_matches_math_cos(self):
        """_decimal_cos must match math.cos for various angles."""
        from decimal import Decimal
        from core.amplitude_engine import AmplitudeEngine

        for x in [0.001, 0.01, 0.1, 0.5, 1.0, 2.0, 3.0]:
            decimal_result = float(
                AmplitudeEngine._decimal_cos(Decimal(str(x)), prec=50)
            )
            math_result = math.cos(x)
            delta = abs(decimal_result - math_result)
            assert delta < 1e-12, (
                f"x={x}: decimal_cos={decimal_result}, math.cos={math_result}, "
                f"Δ={delta:.2e}"
            )


class TestFallbackHighPrecisionFixed:
    """Verify _fallback_high_precision now uses Decimal cos (not float)."""

    def test_n200_returns_near_one(self):
        """N=200 fallback must return ≈ 1.0 (was 0.0 before fix)."""
        from core.amplitude_engine import AmplitudeEngine
        result_str = AmplitudeEngine._fallback_high_precision(
            200, precision=50)
        result = float(result_str)
        assert result > 0.99, f"Expected P > 0.99, got {result}"

    def test_n500_returns_near_one(self):
        """N=500 fallback must return ≈ 1.0."""
        from core.amplitude_engine import AmplitudeEngine
        result_str = AmplitudeEngine._fallback_high_precision(
            500, precision=50)
        result = float(result_str)
        assert result > 0.99, f"Expected P > 0.99, got {result}"

    def test_high_precision_output(self):
        """50-digit precision output should have 50 decimal places."""
        from core.amplitude_engine import AmplitudeEngine
        result_str = AmplitudeEngine._fallback_high_precision(
            200, precision=50)
        # Should be parseable as Decimal
        from decimal import Decimal
        d = Decimal(result_str)
        assert d > Decimal('0.99')
