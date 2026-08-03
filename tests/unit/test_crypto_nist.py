# -*- coding: utf-8 -*-
"""
Tests for core/crypto_nist.py — NISTAnalyzer

Validates:
- NIST FIPS 203/204/205 standards analysis
- O(1) amplitude computation integration
- Fingerprint generation
- Algorithm comparison table
"""

import math

import pytest
from core.crypto_nist import NISTAnalyzer, NISTAnalysisResult, compute_amplitude


class TestComputeAmplitude:
    """Test the shared amplitude computation."""

    def test_small_n_regime_I(self):
        """N <= 53: exact regime."""
        amp = compute_amplitude(10)
        assert amp["N"] == 10
        assert amp["regime"] == "I (exact)"
        assert 0.0 <= amp["P"] <= 1.0

    def test_medium_n_regime_II(self):
        """53 < N <= 1023: log-scalar regime."""
        amp = compute_amplitude(256)
        assert amp["N"] == 256
        assert amp["regime"] == "II (log-scalar)"
        assert 0.0 <= amp["P"] <= 1.0

    def test_large_n_regime_III(self):
        """N > 1023: certainty regime."""
        amp = compute_amplitude(2048)
        assert amp["N"] == 2048
        assert amp["regime"] == "III (certainty)"
        assert 0.0 <= amp["P"] <= 1.0

    def test_deterministic(self):
        """Same input produces same output."""
        a1 = compute_amplitude(128)
        a2 = compute_amplitude(128)
        assert a1["P"] == a2["P"]
        assert a1["theta"] == a2["theta"]

    def test_probability_range(self):
        """P is always in [0, 1]."""
        for n in [1, 10, 53, 54, 256, 512, 1023]:
            amp = compute_amplitude(n)
            assert 0.0 <= amp["P"] <= 1.0

    def test_regime_III_boundary(self):
        """N=1024 is the first Regime III value (>1023)."""
        amp = compute_amplitude(1024)
        assert amp["regime"] == "III (certainty)"
        assert amp["P"] == 1.0
        assert amp["theta"] == 0.0

    def test_regime_III_large_N(self):
        """Very large N returns P=1.0 without crash."""
        for n in [2048, 4096, 10000, 100000]:
            amp = compute_amplitude(n)
            assert amp["regime"] == "III (certainty)"
            assert amp["P"] == 1.0

    def test_regime_III_no_zero_division(self):
        """Regime III must not raise ZeroDivisionError (was a bug before canonical delegation)."""
        # This previously crashed with ZeroDivisionError due to theta underflow
        amp = compute_amplitude(2048)
        assert amp["P"] == 1.0
        assert math.isfinite(amp["P"])

    def test_regime_I_boundary(self):
        """N=53 is last Regime I, N=54 is first Regime II."""
        amp_53 = compute_amplitude(53)
        amp_54 = compute_amplitude(54)
        assert amp_53["regime"] == "I (exact)"
        assert amp_54["regime"] == "II (log-scalar)"

    def test_regime_II_upper_boundary(self):
        """N=1023 is last Regime II."""
        amp = compute_amplitude(1023)
        assert amp["regime"] == "II (log-scalar)"
        assert 0.0 <= amp["P"] <= 1.0


class TestNISTAnalyzer:
    """Test NISTAnalyzer class."""

    def setup_method(self):
        self.analyzer = NISTAnalyzer()

    def test_analyze_all_standards(self):
        """Analyze returns all 3 standards by default."""
        result = self.analyzer.analyze()
        assert isinstance(result, NISTAnalysisResult)
        assert len(result.standards) == 3
        assert "FIPS 203" in result.standards
        assert "FIPS 204" in result.standards
        assert "FIPS 205" in result.standards

    def test_analyze_specific_standard(self):
        """Analyze a single standard."""
        result = self.analyzer.analyze(standard="FIPS 203")
        assert len(result.standards) == 1
        assert "FIPS 203" in result.standards
        assert result.standards["FIPS 203"]["aka"] == "Kyber"

    def test_analyze_invalid_standard_returns_all(self):
        """Invalid standard name returns all standards."""
        result = self.analyzer.analyze(standard="FIPS 999")
        assert len(result.standards) == 3

    def test_amplitude_context_present(self):
        """Result includes amplitude context."""
        result = self.analyzer.analyze(qubits=256)
        amp = result.amplitude_context
        assert "N" in amp
        assert "P" in amp
        assert "regime" in amp
        assert "fingerprint" in amp
        assert amp["N"] == 256

    def test_comparison_table_present(self):
        """Result includes comparison table."""
        result = self.analyzer.analyze()
        assert "RSA-2048" in result.comparison
        assert "A.B.S.O.L.U.T.E." in result.comparison

    def test_fingerprint_deterministic(self):
        """Same qubits produce same fingerprint."""
        fp1 = self.analyzer.get_fingerprint(256)
        fp2 = self.analyzer.get_fingerprint(256)
        assert fp1 == fp2

    def test_fingerprint_different_qubits(self):
        """Different qubits produce different fingerprints."""
        fp1 = self.analyzer.get_fingerprint(128)
        fp2 = self.analyzer.get_fingerprint(256)
        assert fp1 != fp2

    def test_get_standards_list(self):
        """Returns list of 3 standards."""
        standards = self.analyzer.get_standards_list()
        assert len(standards) == 3
        assert "FIPS 203" in standards

    def test_get_key_sizes(self):
        """Get key sizes for FIPS 203."""
        sizes = self.analyzer.get_key_sizes("FIPS 203")
        assert sizes[1] == 800
        assert sizes[3] == 1184
        assert sizes[5] == 1568

    def test_get_key_sizes_invalid_standard(self):
        """Raises ValueError for invalid standard."""
        with pytest.raises(ValueError, match="Unknown standard"):
            self.analyzer.get_key_sizes("FIPS 999")

    def test_compare_algorithms(self):
        """Compare algorithms returns table."""
        comparison = self.analyzer.compare_algorithms()
        assert "RSA-2048" in comparison
        assert comparison["RSA-2048"]["quantum_safe"] is False
        assert comparison["ML-KEM-768"]["quantum_safe"] is True

    def test_to_dict(self):
        """Result converts to dict properly."""
        result = self.analyzer.analyze()
        d = result.to_dict()
        assert isinstance(d, dict)
        assert "module" in d
        assert "standards" in d
        assert "comparison" in d
        assert "recommendation" in d

    def test_all_standards_quantum_resistant(self):
        """All NIST PQC standards are quantum resistant."""
        result = self.analyzer.analyze()
        for std_info in result.standards.values():
            assert std_info["quantum_resistant"] is True

    def test_custom_qubits(self):
        """Analyze with custom qubit count."""
        result = self.analyzer.analyze(qubits=512)
        assert result.amplitude_context["N"] == 512
        assert result.amplitude_context["regime"] == "II (log-scalar)"
