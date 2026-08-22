# -*- coding: utf-8 -*-
"""
Tests for core/engine_consensus_check.py -- client-facing wrapper around
the real, PRODUCTION READY core/cross_engine_consensus.py probe (Paper
#16). Real engines, not mocked.
"""
import pytest

from core.engine_consensus_check import (
    InvalidQubitCount,
    check_engine_consensus,
)


class TestRealConsensus:
    def test_small_n_qubits_all_engines_agree(self):
        result = check_engine_consensus(53)
        assert result.n_qubits == 53
        assert result.passed is True
        assert result.global_max_divergence == 0.0
        assert result.tolerance == 1e-12
        assert len(result.per_epsilon_results) == 3

    def test_all_three_engines_report_available(self):
        result = check_engine_consensus(100)
        assert result.engines_available == {
            "python": True, "wasm": True, "rust": True,
        }

    def test_per_epsilon_structure(self):
        result = check_engine_consensus(10)
        for entry in result.per_epsilon_results:
            assert "epsilon" in entry
            assert "max_divergence" in entry
            assert "consensus_passed" in entry
            assert len(entry["engines"]) == 3
            for e in entry["engines"]:
                assert e["engine_name"] in ("python", "wasm", "rust")
                assert e["available"] is True
                assert 0.0 <= e["probability"] <= 1.0

    def test_mantissa_horizon_n_qubits_still_consensus(self):
        """Large N (> 1023, Mantissa Horizon regime) -- P should
        saturate to 1.0 identically across engines, not diverge."""
        result = check_engine_consensus(5000)
        assert result.passed is True
        assert result.global_max_divergence == 0.0


class TestInputValidation:
    def test_zero_qubits_rejected(self):
        with pytest.raises(InvalidQubitCount):
            check_engine_consensus(0)

    def test_negative_qubits_rejected(self):
        with pytest.raises(InvalidQubitCount):
            check_engine_consensus(-5)

    def test_over_max_qubits_rejected(self):
        with pytest.raises(InvalidQubitCount):
            check_engine_consensus(5_000_000_001)
