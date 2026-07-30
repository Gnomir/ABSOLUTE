"""
Tests for HIGH-02 fix: _fallback_high_precision now computes P = cos²(2εθ)
instead of the incorrect 1/sqrt(N).

The full pipeline: θ → k_raw → k* → ε → phase → cos²(phase)
For N > 1023 (Regime III): P = 1.0 (Mantissa Horizon)
"""

from core.amplitude_engine import AmplitudeEngine
import sys
import types
import math
import pytest

# Minimal numpy stub — this module does not need numpy
_np = types.ModuleType("numpy")
_np.ndarray = list
_np.float64 = float
_np.bool_ = bool
_np.integer = int
_np.isscalar = lambda x: not hasattr(x, "__len__")
_np.zeros = lambda *a, **k: []
_np.array = lambda *a, **k: []
if "numpy" not in sys.modules:
    sys.modules["numpy"] = _np
if "numpy.random" not in sys.modules:
    sys.modules["numpy.random"] = types.ModuleType("numpy.random")


# ── _fallback_high_precision ──────────────────────────────────────────────────

class TestFallbackHighPrecision:
    """HIGH-02: _fallback_high_precision computes cos²(2εθ) via full pipeline."""

    def test_returns_string(self):
        r = AmplitudeEngine._fallback_high_precision(4)
        assert isinstance(r, str)

    def test_n4_cos2_eps_theta(self):
        """N=4: P = cos²(2εθ) ≈ 0.9625 (NOT 1/√4 = 0.5)."""
        r = AmplitudeEngine._fallback_high_precision(4, precision=50)
        val = float(r)
        # Compute expected via full pipeline
        theta = math.asin(math.sqrt(1.0 / 16))  # arcsin(√(1/2^4))
        k_raw = math.pi / (4.0 * theta) - 0.5
        k_star = round(k_raw)
        eps = k_star - k_raw
        phase = 2.0 * eps * theta
        expected = math.cos(phase) ** 2
        assert abs(val - expected) < 1e-10, f"val={val} expected={expected}"

    def test_regime3_returns_one(self):
        """N > 1023: Regime III → P = 1.0 (Mantissa Horizon)."""
        for N in [1024, 5_000_000_000]:
            r = AmplitudeEngine._fallback_high_precision(N, precision=50)
            val = float(r)
            assert val == 1.0, f"N={N}: expected 1.0, got {val}"

    def test_precision_50_has_50_decimal_digits(self):
        r = AmplitudeEngine._fallback_high_precision(4, precision=50)
        assert '.' in r
        decimal_digits = len(r.split('.')[1])
        assert decimal_digits == 50

    def test_precision_20(self):
        r = AmplitudeEngine._fallback_high_precision(4, precision=20)
        assert '.' in r
        decimal_digits = len(r.split('.')[1])
        assert decimal_digits == 20

    def test_regime2_returns_valid_probability(self):
        """54 ≤ N ≤ 1023: result is valid probability in [0, 1]."""
        for N in [54, 100, 500, 1023]:
            r = AmplitudeEngine._fallback_high_precision(N, precision=50)
            val = float(r)
            assert 0.0 <= val <= 1.0, f"N={N}: P={val} out of [0,1]"

    def test_deterministic(self):
        for N in [4, 100, 1024]:
            results = [AmplitudeEngine._fallback_high_precision(
                N) for _ in range(5)]
            assert len(set(results)) == 1, f"N={N}: non-deterministic"

    def test_zero_qubits_returns_zero(self):
        """N=0: returns '0'."""
        r = AmplitudeEngine._fallback_high_precision(0)
        assert float(r) == 0.0


# ── calculate_amplitude_high_precision (fallback path) ───────────────────────

class TestCalculateAmplitudeHighPrecisionFallback:
    """calculate_amplitude_high_precision: raises on invalid input, routes to fallback."""

    def test_raises_on_zero_qubits(self):
        with pytest.raises(ValueError):
            AmplitudeEngine.calculate_amplitude_high_precision(0)

    def test_raises_on_negative_qubits(self):
        with pytest.raises(ValueError):
            AmplitudeEngine.calculate_amplitude_high_precision(-1)

    def test_returns_string(self):
        r = AmplitudeEngine.calculate_amplitude_high_precision(100)
        assert isinstance(r, str)

    def test_result_parseable_as_float(self):
        r = AmplitudeEngine.calculate_amplitude_high_precision(100)
        val = float(r)
        assert val > 0.0

    def test_n4_value(self):
        """N=4: cos²(2εθ) stable form — matches AmplitudeEngine(4).run()."""
        r = AmplitudeEngine.calculate_amplitude_high_precision(4)
        assert float(r) == pytest.approx(0.9613189697265625, rel=1e-10)

    def test_large_n_matches_rust(self):
        """N=5B: past the Mantissa Horizon (N>1023) — Certainty regime, P=1.0."""
        N = 5_000_000_000
        r = AmplitudeEngine.calculate_amplitude_high_precision(N)
        val = float(r)
        assert val == pytest.approx(1.0, rel=1e-10)

    def test_deterministic(self):
        r1 = AmplitudeEngine.calculate_amplitude_high_precision(1000)
        r2 = AmplitudeEngine.calculate_amplitude_high_precision(1000)
        assert r1 == r2


# ── verify_amplitude_integrity (S-1.2) ───────────────────────────────────────

class TestVerifyAmplitudeIntegrity:
    """S-1.2: integrity cross-check between Rust/WASM result and Python recompute."""

    def _run(self, q: int) -> float:
        return AmplitudeEngine(q).run()

    def test_returns_dict(self):
        r = AmplitudeEngine.verify_amplitude_integrity(self._run(10), 10)
        assert isinstance(r, dict)

    def test_required_keys(self):
        r = AmplitudeEngine.verify_amplitude_integrity(self._run(10), 10)
        for key in ("valid", "delta", "expected", "result", "qubits", "tolerance", "status"):
            assert key in r, f"missing key: {key}"

    def test_correct_result_passes(self):
        for N in [4, 10, 53, 54, 100]:
            expected = AmplitudeEngine(N).run()
            r = AmplitudeEngine.verify_amplitude_integrity(expected, N)
            assert r["valid"] is True, f"N={N}: integrity check failed for correct result"
            assert r["status"] == "INTEGRITY_OK"

    def test_tampered_result_fails(self):
        """Deliberately wrong result should be detected."""
        for N in [10, 100]:
            r = AmplitudeEngine.verify_amplitude_integrity(
                0.0, N, tolerance=1e-6)
            assert r["valid"] is False
            assert r["status"] == "INTEGRITY_FAIL"

    def test_large_n_passes_with_one(self):
        """N > 1023: expected = 1.0; result = 1.0 should pass."""
        r = AmplitudeEngine.verify_amplitude_integrity(1.0, 1024)
        assert r["valid"] is True

    def test_delta_is_nonneg(self):
        r = AmplitudeEngine.verify_amplitude_integrity(0.5, 10)
        assert r["delta"] >= 0.0

    def test_custom_tolerance(self):
        """Tight tolerance rejects result that loose tolerance accepts."""
        N = 10
        expected = AmplitudeEngine(N).run()
        off_by = expected + 1e-4
        r_loose = AmplitudeEngine.verify_amplitude_integrity(
            off_by, N, tolerance=1e-3)
        r_tight = AmplitudeEngine.verify_amplitude_integrity(
            off_by, N, tolerance=1e-5)
        assert r_loose["valid"] is True
        assert r_tight["valid"] is False

    def test_raises_on_invalid_qubits(self):
        with pytest.raises(ValueError):
            AmplitudeEngine.verify_amplitude_integrity(0.5, 0)
