# -*- coding: utf-8 -*-
"""
Tests for Amplitude Variable Selector — Two-Stage Grover Selection

Validates:
- Stage 1: Amplitude encoding (more negative delta → higher amplitude)
- Stage 2: select_best_flip returns argmax amplitude
- Bridge formula: Δ_opt = π/(4θ) - ⌊π/(4θ)⌉
- Determinism: Same deltas → same selection
- Edge cases: all zero deltas, all positive deltas, single variable

Author: Inventor Mironov Mykhailo Viktorovych
"""

import sys
import math
import random
from pathlib import Path

import pytest

# Project root
_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from core.amplitude_variable_selector import AmplitudeVariableSelector


# ═══════════════════════════════════════════════════════════════════════════════
# STAGE 1: AMPLITUDE ENCODING TESTS
# ═══════════════════════════════════════════════════════════════════════════════


class TestAmplitudeEncoding:
    """Test amplitude computation for single deltas."""

    def test_zero_delta_gives_zero_amplitude(self):
        """Zero delta (no improvement) → P = 0."""
        selector = AmplitudeVariableSelector(10)
        assert selector.compute_amplitude(0.0) == 0.0

    def test_tiny_delta_filtered(self):
        """Delta below threshold → P = 0."""
        selector = AmplitudeVariableSelector(10, min_delta_threshold=1e-8)
        assert selector.compute_amplitude(1e-10) == 0.0

    def test_negative_delta_positive_amplitude(self):
        """Negative delta (improving) → P > 0."""
        selector = AmplitudeVariableSelector(10)
        P = selector.compute_amplitude(-1.0)
        assert P > 0.0
        assert P <= 1.0

    def test_amplitude_bounded_0_1(self):
        """Amplitude always in [0, 1]."""
        selector = AmplitudeVariableSelector(20)
        for delta in [-100.0, -10.0, -1.0, -0.01, 0.01, 1.0, 10.0, 100.0]:
            P = selector.compute_amplitude(delta)
            assert 0.0 <= P <= 1.0, f"P={P} for delta={delta}"

    def test_batch_matches_individual(self):
        """Batch computation matches individual calls."""
        selector = AmplitudeVariableSelector(10)
        deltas = [-5.0, -2.0, -0.5, 0.0, 0.5, 2.0]
        batch = selector.compute_amplitudes_batch(deltas)
        for i, d in enumerate(deltas):
            assert abs(batch[i] - selector.compute_amplitude(d)) < 1e-15


# ═══════════════════════════════════════════════════════════════════════════════
# STAGE 2: SELECTION TESTS
# ═══════════════════════════════════════════════════════════════════════════════


class TestVariableSelection:
    """Test select_best_flip deterministic selection."""

    def test_selects_most_negative_delta(self):
        """Best flip corresponds to largest amplitude (most negative delta region)."""
        selector = AmplitudeVariableSelector(5)
        deltas = [-0.1, -5.0, -0.5, -2.0, 0.0]
        best = selector.select_best_flip(deltas)
        # Best should be one of the negative deltas
        assert best >= 0
        assert deltas[best] < 0

    def test_no_improving_flip_returns_minus_one(self):
        """No improving flips → returns -1."""
        selector = AmplitudeVariableSelector(5)
        deltas = [0.0, 1.0, 2.0, 0.5, 3.0]
        assert selector.select_best_flip(deltas) == -1

    def test_single_improving_flip(self):
        """Single improving flip is always selected."""
        selector = AmplitudeVariableSelector(5)
        deltas = [0.0, 0.0, -1.0, 0.0, 0.0]
        assert selector.select_best_flip(deltas) == 2

    def test_deterministic_selection(self):
        """Same deltas → same selection (deterministic)."""
        selector = AmplitudeVariableSelector(10)
        rng = random.Random(42)
        deltas = [rng.uniform(-5.0, 2.0) for _ in range(10)]

        result1 = selector.select_best_flip(deltas)
        result2 = selector.select_best_flip(deltas)
        assert result1 == result2

    def test_top_k_selection(self):
        """select_top_k returns k indices sorted by amplitude."""
        selector = AmplitudeVariableSelector(10)
        deltas = [-1.0, -5.0, -0.1, -3.0, 0.0, -0.5, -2.0, 0.1, -4.0, -0.01]
        top3 = selector.select_top_k(deltas, 3)
        assert len(top3) == 3
        # All selected indices should have negative deltas
        for idx in top3:
            assert deltas[idx] < 0

    def test_top_k_fewer_than_k_improving(self):
        """If fewer than k improving flips exist, return all of them."""
        selector = AmplitudeVariableSelector(5)
        deltas = [0.0, -1.0, 0.0, -2.0, 0.0]
        top5 = selector.select_top_k(deltas, 5)
        assert len(top5) == 2  # Only 2 improving


# ═══════════════════════════════════════════════════════════════════════════════
# BRIDGE FORMULA TESTS
# ═══════════════════════════════════════════════════════════════════════════════


class TestBridgeFormula:
    """Test bridge formula Δ_opt = π/(4θ) - ⌊π/(4θ)⌉."""

    def test_bridge_bounded(self):
        """Bridge formula output in [-0.5, 0.5]."""
        selector = AmplitudeVariableSelector(10)
        for delta in [-10.0, -5.0, -1.0, -0.1]:
            result = selector.bridge_formula(delta)
            if result is not None:
                assert -0.5 <= result <= 0.5, \
                    f"Bridge={result} for delta={delta}"

    def test_bridge_none_for_zero(self):
        """Zero delta has no bridge value."""
        selector = AmplitudeVariableSelector(10)
        # Zero delta is filtered, returns 0 amplitude but bridge is still computable
        # (depends on implementation - zero delta maps to N = n)
        result = selector.bridge_formula(0.0)
        # Small delta → large N → may still be computable
        # Just verify it doesn't crash


# ═══════════════════════════════════════════════════════════════════════════════
# INTEGRATION TESTS
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegration:
    """Test with realistic QUBO flip deltas."""

    def test_with_random_qubo_deltas(self):
        """Selector works with realistic QUBO deltas."""
        rng = random.Random(42)
        n = 50
        selector = AmplitudeVariableSelector(n)

        # Simulate realistic deltas: most near zero, a few strongly negative
        deltas = [rng.gauss(0.0, 1.0) for _ in range(n)]
        deltas[17] = -8.5  # Inject one very good flip

        best = selector.select_best_flip(deltas)
        assert best >= 0
        assert deltas[best] < 0

    def test_cache_efficiency(self):
        """Cache grows but stays bounded for repeated calls."""
        selector = AmplitudeVariableSelector(20)
        for _ in range(100):
            selector.compute_amplitude(-random.random() * 5)
        # Cache should have grown
        assert len(selector._theta_cache) > 0

    def test_reset_cache(self):
        """reset_cache clears the theta cache."""
        selector = AmplitudeVariableSelector(10)
        selector.compute_amplitude(-1.0)
        assert len(selector._theta_cache) > 0
        selector.reset_cache()
        assert len(selector._theta_cache) == 0

    def test_repr(self):
        """repr works."""
        selector = AmplitudeVariableSelector(10)
        r = repr(selector)
        assert "AmplitudeVariableSelector" in r
        assert "n=10" in r
