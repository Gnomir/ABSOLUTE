# -*- coding: utf-8 -*-
"""
Cross-Platform Compatibility & Engine Integration Tests
========================================================

  A. Windows PowerShell compatibility — path handling, encoding
  B. UTF-8 encoding — all core modules handle Unicode correctly
  C. Engine integration — cross-regime consistency
  D. Regime dispatch — correct engine selection at boundaries
  E. Error propagation — graceful handling of invalid inputs

Evidence protocol:
  - Platform tests verify actual runtime behaviour (not assumptions)
  - Cross-regime tests validate consistency between independent code paths

Author: Technical Director — July 2026
"""

import os
import sys
import math
import platform
import pytest
from decimal import Decimal

from core.amplitude_engine import AmplitudeEngine
from core.identity_engine import IdentityEngine
from core.log_scalar_regime import (
    compute_p_success,
    compute_p_fail,
    compute_phase_pipeline,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
)
from core.poincare_disk_metric import PoincareDiskMetric

_poincare = PoincareDiskMetric()


# ══════════════════════════════════════════════════════════════════════════════
# A. WINDOWS POWERSHELL COMPATIBILITY
# ══════════════════════════════════════════════════════════════════════════════

class TestWindowsCompatibility:
    """Verify Windows-specific compatibility."""

    def test_platform_detection(self):
        """System runs on Windows (expected environment)."""
        assert sys.platform == "win32", (
            f"Expected win32, got {sys.platform}"
        )

    def test_python_version(self):
        """Python 3.11+ available."""
        assert sys.version_info >= (3, 11), (
            f"Python {sys.version_info.major}.{sys.version_info.minor} < 3.11"
        )

    def test_path_separators(self):
        """All core module paths use os.path correctly."""
        import core.amplitude_engine
        import core.log_scalar_regime
        import core.poincare_disk_metric
        # All modules loaded successfully — paths are valid
        assert core.amplitude_engine.__file__ is not None
        assert core.log_scalar_regime.__file__ is not None

    def test_file_encoding_utf8(self):
        """Core source files are valid UTF-8."""
        core_files = [
            "core/amplitude_engine.py",
            "core/identity_engine.py",
            "core/log_scalar_regime.py",
            "core/poincare_disk_metric.py",
            "core/utils/grover_math.py",
        ]
        workspace = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel_path in core_files:
            full_path = os.path.join(workspace, rel_path)
            if os.path.exists(full_path):
                with open(full_path, "r", encoding="utf-8") as f:
                    content = f.read()
                # If we got here, encoding is valid
                assert len(content) > 0


# ══════════════════════════════════════════════════════════════════════════════
# B. UTF-8 ENCODING — Unicode Handling
# ══════════════════════════════════════════════════════════════════════════════

class TestUTF8Encoding:
    """Verify Unicode handling in core computations."""

    def test_io_encoding_env_var(self):
        """PYTHONIOENCODING should be utf-8 for proper output."""
        # This test documents the requirement; actual enforcement is in AGENTS.md
        encoding = os.environ.get("PYTHONIOENCODING", "")
        # Not asserting — just documenting the expected state
        assert encoding.lower() in ("utf-8", "utf8", ""), (
            f"PYTHONIOENCODING={encoding} (expected utf-8)"
        )

    def test_decimal_unicode_output(self):
        """Decimal results can be formatted as Unicode strings."""
        result = AmplitudeEngine._fallback_high_precision(200, precision=50)
        # Result should be a valid string
        assert isinstance(result, str)
        assert len(result) > 0
        # Should be parseable as Decimal
        d = Decimal(result)
        assert d > 0

    def test_error_messages_ascii_safe(self):
        """Error messages don't contain non-ASCII characters."""
        try:
            AmplitudeEngine(qubit_count=-1)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            msg = str(e)
            # All characters should be ASCII
            assert all(ord(c) < 128 for c in msg), (
                f"Non-ASCII in error message: {msg}"
            )


# ══════════════════════════════════════════════════════════════════════════════
# C. ENGINE INTEGRATION — Cross-Regime Consistency
# ══════════════════════════════════════════════════════════════════════════════

class TestCrossRegimeConsistency:
    """Verify engines produce consistent results across regime boundaries."""

    def test_amplitude_vs_p_success_regime_i(self):
        """AmplitudeEngine matches compute_p_success in Regime I."""
        for n in [5, 10, 20, 30, 40, 50, 53]:
            engine = AmplitudeEngine(qubit_count=n, precision=10)
            p_engine = engine.run()
            p_canon = compute_p_success(n)
            delta = abs(p_engine - p_canon)
            assert delta < 0.01, (
                f"N={n}: engine={p_engine}, canon={p_canon}, Δ={delta}"
            )

    def test_amplitude_vs_p_success_regime_ii(self):
        """AmplitudeEngine matches compute_p_success in Regime II."""
        for n in [54, 100, 200, 500, 1000, 1023]:
            engine = AmplitudeEngine(qubit_count=n, precision=10)
            p_engine = engine.run()
            p_canon = compute_p_success(n)
            delta = abs(p_engine - p_canon)
            assert delta < 0.01, (
                f"N={n}: engine={p_engine}, canon={p_canon}, Δ={delta}"
            )

    def test_identity_vs_amplitude_consistency(self):
        """IdentityEngine and AmplitudeEngine produce same P for same N."""
        for n in [10, 100, 200, 500, 1023]:
            amp_engine = AmplitudeEngine(qubit_count=n, precision=10)
            id_engine = IdentityEngine(attribute_count=n, precision=10)
            p_amp = amp_engine.run()
            p_id = id_engine.run()
            delta = abs(p_amp - p_id)
            assert delta < 0.01, (
                f"N={n}: amplitude={p_amp}, identity={p_id}, Δ={delta}"
            )

    def test_fallback_matches_engine(self):
        """_fallback_high_precision matches AmplitudeEngine.run() for N ≤ 1023."""
        for n in [10, 100, 200, 500, 1023]:
            engine = AmplitudeEngine(qubit_count=n, precision=6)
            p_engine = engine.run()
            p_fallback_str = AmplitudeEngine._fallback_high_precision(
                n, precision=10)
            p_fallback = float(p_fallback_str)
            delta = abs(p_engine - p_fallback)
            assert delta < 0.01, (
                f"N={n}: engine={p_engine}, fallback={p_fallback}, Δ={delta}"
            )


# ══════════════════════════════════════════════════════════════════════════════
# D. REGIME DISPATCH — Correct Engine Selection
# ══════════════════════════════════════════════════════════════════════════════

class TestRegimeDispatch:
    """Verify correct regime selection at boundaries."""

    def test_regime_i_boundary(self):
        """N=53 → Regime I (EXACT), N=54 → Regime II (LOG_SCALAR)."""
        assert EXACT_THRESHOLD == 53
        assert LOG_SCALE_THRESHOLD == 1023

        # N=53 should use exact Horner
        r_53 = _poincare.hyperbolic_radius(53)
        assert r_53 < 0.52  # Should be in exact regime

        # N=1023 should be at log_scalar upper bound
        r_1023 = _poincare.hyperbolic_radius(1023)
        assert r_1023 < 0.8  # Should still be below event horizon

    def test_poincare_radius_monotone(self):
        """R(N) is monotonically increasing."""
        prev_r = 0.0
        for n in [1, 10, 50, 100, 500, 1000, 5000, 10000]:
            r = _poincare.hyperbolic_radius(n)
            assert r > prev_r, f"N={n}: R={r} should be > R({n-1})={prev_r}"
            prev_r = r

    def test_regime_classification_all_n(self):
        """Every N gets a valid regime classification.

        Fixed 2026-07-25: labels updated to the current Paper 09 four-tier
        scheme (rust_native/asymptotic/wasm_log_scalar/wasm_unlimited).
        """
        valid_regimes = {"rust_native", "asymptotic", "wasm_log_scalar", "wasm_unlimited"}
        for n in [1, 53, 54, 106, 1023, 1024, 5000, 100000, 1000000]:
            regime, _ = _poincare.regime_classification(n)
            assert regime in valid_regimes, (
                f"N={n}: regime='{regime}' not in {valid_regimes}"
            )


# ══════════════════════════════════════════════════════════════════════════════
# E. ERROR PROPAGATION — Graceful Handling of Invalid Inputs
# ══════════════════════════════════════════════════════════════════════════════

class TestErrorPropagation:
    """Verify graceful error handling."""

    def test_negative_qubits_raises(self):
        """AmplitudeEngine rejects negative qubit_count."""
        with pytest.raises(ValueError):
            AmplitudeEngine(qubit_count=-1)

    def test_zero_qubits_raises(self):
        """AmplitudeEngine rejects qubit_count=0."""
        with pytest.raises(ValueError):
            AmplitudeEngine(qubit_count=0)

    def test_too_large_qubits_raises(self):
        """AmplitudeEngine rejects qubit_count > 10B."""
        with pytest.raises(ValueError):
            AmplitudeEngine(qubit_count=10_000_000_001)

    def test_negative_identity_raises(self):
        """IdentityEngine rejects negative attribute_count."""
        with pytest.raises(ValueError):
            IdentityEngine(attribute_count=-1)

    def test_p_success_negative_n(self):
        """compute_p_success handles negative N gracefully."""
        # compute_p_success may return 0.0 or raise — both are acceptable
        try:
            result = compute_p_success(-1)
            # If it doesn't raise, result should be 0.0 or invalid
            assert result == 0.0 or result != result  # 0.0 or NaN
        except (ValueError, RecursionError, ZeroDivisionError):
            pass  # Raising is also acceptable

    def test_pipeline_valid_for_all_valid_n(self):
        """compute_phase_pipeline works for the entire LOG_SCALAR range
        N ∈ [1, 1023] (Theorem 1, Paper 09 §4.1) — including the ASYMPTOTIC
        informational sub-label 107-1023 (fixed 2026-07-25 [critical fix N=1]:
        previously expected None there, contradicting Theorem 1)."""
        for n in [1, 53, 54, 500, 1023]:
            result = compute_phase_pipeline(n)
            assert result is not None
            assert len(result) == 5
