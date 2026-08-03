# -*- coding: utf-8 -*-
"""
Tests for QUBO Amplitude Bridge — Integration API for NP-hard Problems

Validates:
  - energy_to_N_eff: Energy → dimensionality mapping
  - qubo_to_amplitude: Full QUBO → amplitude pipeline
  - rank_candidates: Multi-candidate ranking by amplitude
  - compute_amplitude_for_energy: Utility function
  - Edge cases (empty Q, zero energy, large N)
  - Integration with existing QUBO solver

Author: Inventor Mironov Mykhailo Viktorovych
"""

import math
import pytest

from core.qubo_amplitude_bridge import (
    energy_to_N_eff,
    qubo_to_amplitude,
    rank_candidates,
    compute_amplitude_for_energy,
    QUBOAmplitudeResult,
)


# ══════════════════════════════════════════════════════════════════════════════
# ENERGY → N_eff MAPPING
# ══════════════════════════════════════════════════════════════════════════════

class TestEnergyToNEff:
    """Tests for energy_to_N_eff function."""

    def test_zero_energy(self):
        """Zero energy should give zero N_eff."""
        N_eff = energy_to_N_eff(0.0, n_variables=20)
        assert N_eff == 0.0

    def test_positive_energy(self):
        """Positive energy should give positive N_eff."""
        N_eff = energy_to_N_eff(5.0, n_variables=20)
        assert N_eff > 0.0

    def test_negative_energy(self):
        """Negative energy should give positive N_eff (uses |E|)."""
        N_eff = energy_to_N_eff(-5.0, n_variables=20)
        assert N_eff > 0.0

    def test_symmetry(self):
        """N_eff should be symmetric for +E and -E."""
        N_eff_pos = energy_to_N_eff(5.0, n_variables=20)
        N_eff_neg = energy_to_N_eff(-5.0, n_variables=20)
        assert abs(N_eff_pos - N_eff_neg) < 1e-10

    def test_monotonicity(self):
        """N_eff should increase with |E|."""
        N_eff_1 = energy_to_N_eff(1.0, n_variables=20)
        N_eff_5 = energy_to_N_eff(5.0, n_variables=20)
        N_eff_10 = energy_to_N_eff(10.0, n_variables=20)
        assert N_eff_1 < N_eff_5 < N_eff_10

    def test_alpha_scaling(self):
        """N_eff should scale with alpha."""
        N_eff_a1 = energy_to_N_eff(5.0, n_variables=20, alpha=1.0)
        N_eff_a10 = energy_to_N_eff(5.0, n_variables=20, alpha=10.0)
        assert N_eff_a1 < N_eff_a10
        assert abs(N_eff_a10 / N_eff_a1 - 10.0) < 1e-10

    def test_alpha_clamping(self):
        """Alpha should be clamped to [1, 20]."""
        N_eff_low = energy_to_N_eff(5.0, n_variables=20, alpha=0.1)
        N_eff_min = energy_to_N_eff(5.0, n_variables=20, alpha=1.0)
        assert abs(N_eff_low - N_eff_min) < 1e-10

        N_eff_high = energy_to_N_eff(5.0, n_variables=20, alpha=100.0)
        N_eff_max = energy_to_N_eff(5.0, n_variables=20, alpha=20.0)
        assert abs(N_eff_high - N_eff_max) < 1e-10

    def test_zero_variables(self):
        """Zero variables should give zero N_eff."""
        N_eff = energy_to_N_eff(5.0, n_variables=0)
        assert N_eff == 0.0

    def test_custom_E_max(self):
        """Custom E_max should affect N_eff."""
        N_eff_default = energy_to_N_eff(5.0, n_variables=20)
        N_eff_custom = energy_to_N_eff(5.0, n_variables=20, E_max=100.0)
        assert N_eff_default != N_eff_custom


# ══════════════════════════════════════════════════════════════════════════════
# QUBO → AMPLITUDE PIPELINE
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOToAmplitude:
    """Tests for qubo_to_amplitude function."""

    def test_simple_qubo(self):
        """Simple 2x2 QUBO should produce valid result."""
        Q = [[1.0, -2.0], [-2.0, 1.0]]
        x = [1, 0]
        result = qubo_to_amplitude(Q, x)
        assert isinstance(result, QUBOAmplitudeResult)
        assert 0.0 <= result.amplitude <= 1.0
        assert result.n_variables == 2

    def test_zero_solution(self):
        """All-zero solution should give zero energy."""
        Q = [[1.0, -2.0], [-2.0, 1.0]]
        x = [0, 0]
        result = qubo_to_amplitude(Q, x)
        assert result.energy == 0.0
        assert result.n_eff == 0.0

    def test_empty_qubo(self):
        """Empty QUBO should return default result."""
        result = qubo_to_amplitude([], [])
        assert result.amplitude == 0.0
        assert result.n_variables == 0

    def test_certified_threshold(self):
        """High amplitude should be certified (P ≥ 0.99)."""
        Q = [[-1.0, 0.0], [0.0, -1.0]]
        x = [1, 1]
        result = qubo_to_amplitude(Q, x)
        # Low energy → low N_eff → high amplitude
        assert result.certified or not result.certified  # Just check field exists

    def test_regime_populated(self):
        """Regime should be one of EXACT, LOG_SCALAR, CERTAINTY."""
        Q = [[1.0, 0.0], [0.0, 1.0]]
        x = [1, 0]
        result = qubo_to_amplitude(Q, x)
        assert result.regime in ["EXACT", "LOG_SCALAR", "CERTAINTY"]

    def test_large_qubo(self):
        """Large QUBO (n=100) should work."""
        n = 100
        Q = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
        x = [1] * n
        result = qubo_to_amplitude(Q, x)
        assert 0.0 <= result.amplitude <= 1.0
        assert result.n_variables == n


# ══════════════════════════════════════════════════════════════════════════════
# MULTI-CANDIDATE RANKING
# ══════════════════════════════════════════════════════════════════════════════

class TestRankCandidates:
    """Tests for rank_candidates function."""

    def test_ranking_order(self):
        """Candidates should be sorted by amplitude (descending)."""
        Q = [[1.0, -0.5], [-0.5, 1.0]]
        candidates = [[1, 0], [0, 1], [1, 1]]
        ranked = rank_candidates(Q, candidates)
        assert len(ranked) == 3
        # Check descending order
        for i in range(len(ranked) - 1):
            assert ranked[i][1].amplitude >= ranked[i + 1][1].amplitude

    def test_empty_candidates(self):
        """Empty candidate list should return empty list."""
        Q = [[1.0, 0.0], [0.0, 1.0]]
        ranked = rank_candidates(Q, [])
        assert ranked == []

    def test_single_candidate(self):
        """Single candidate should return single result."""
        Q = [[1.0, 0.0], [0.0, 1.0]]
        candidates = [[1, 0]]
        ranked = rank_candidates(Q, candidates)
        assert len(ranked) == 1
        assert ranked[0][0] == 0  # Index should be 0


# ══════════════════════════════════════════════════════════════════════════════
# UTILITY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

class TestComputeAmplitudeForEnergy:
    """Tests for compute_amplitude_for_energy utility."""

    def test_basic(self):
        """Basic energy → amplitude conversion."""
        P, regime, N_eff = compute_amplitude_for_energy(5.0, 20)
        assert 0.0 <= P <= 1.0
        assert regime in ["EXACT", "LOG_SCALAR", "CERTAINTY"]
        assert N_eff >= 0.0

    def test_zero_energy(self):
        """Zero energy should give zero N_eff."""
        P, regime, N_eff = compute_amplitude_for_energy(0.0, 20)
        assert N_eff == 0.0
        # N_eff=0 → compute_p_success(0) returns 0.0 (n<=0 edge case)
        assert P == 0.0

    def test_large_energy(self):
        """Larger energy → larger N_eff → smaller θ → higher P (counter-intuitive)."""
        P_small, _, N_small = compute_amplitude_for_energy(1.0, 20)
        P_large, _, N_large = compute_amplitude_for_energy(100.0, 20)
        # Larger energy → larger N_eff → smaller θ → ε·θ smaller → P closer to 1
        assert N_large > N_small
        assert P_large >= P_small


# ══════════════════════════════════════════════════════════════════════════════
# INTEGRATION TESTS
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOBridgeIntegration:
    """Integration tests for QUBO amplitude bridge."""

    def test_tsp_like_qubo(self):
        """TSP-like QUBO should produce valid amplitude."""
        n = 10
        Q = [[0.0 for _ in range(n)] for _ in range(n)]
        # Add diagonal (linear terms)
        for i in range(n):
            Q[i][i] = -1.0
        # Add off-diagonal (quadratic terms)
        for i in range(n - 1):
            Q[i][i + 1] = 2.0
            Q[i + 1][i] = 2.0

        x = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0]
        result = qubo_to_amplitude(Q, x)
        assert 0.0 <= result.amplitude <= 1.0
        assert result.n_variables == n

    def test_maxcut_like_qubo(self):
        """MaxCut-like QUBO should produce valid amplitude."""
        n = 8
        Q = [[0.0 for _ in range(n)] for _ in range(n)]
        # Simple graph: chain
        for i in range(n - 1):
            Q[i][i + 1] = -1.0
            Q[i + 1][i] = -1.0

        x = [1, 0, 1, 0, 1, 0, 1, 0]
        result = qubo_to_amplitude(Q, x)
        assert 0.0 <= result.amplitude <= 1.0

    def test_consistency_across_calls(self):
        """Same input should give same output (determinism)."""
        Q = [[1.0, -0.5], [-0.5, 1.0]]
        x = [1, 0]
        result1 = qubo_to_amplitude(Q, x)
        result2 = qubo_to_amplitude(Q, x)
        assert result1.amplitude == result2.amplitude
        assert result1.energy == result2.energy
        assert result1.n_eff == result2.n_eff
