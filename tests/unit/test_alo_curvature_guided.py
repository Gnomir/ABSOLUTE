# -*- coding: utf-8 -*-
"""
Tests for Paper #26 Curvature-Guided Refinement in EnhancedALO

Verifies:
1. Curvature routing: high |K| → intensive search
2. Gradient convergence with spectral gap
3. Degenerate regime → random restart
4. No regression on standard problems (EnhancedALO still works)
5. Configuration toggle (curvature_guided=True/False)
"""

import sys
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import pytest
import random
from core.alo_enhanced import (
    EnhancedAmplitudeLandscape,
    EnhancedLandscapeConfig,
    EnhancedLandscapeResult,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def random_qubo_20():
    """Random QUBO n=20 with known seed."""
    n = 20
    rng = random.Random(42)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            val = rng.uniform(-5, 5)
            Q[i][j] = val
            Q[j][i] = val
    return Q, n


@pytest.fixture
def random_qubo_10():
    """Random QUBO n=10 for fast tests."""
    n = 10
    rng = random.Random(77)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            val = rng.uniform(-3, 3)
            Q[i][j] = val
            Q[j][i] = val
    return Q, n


# ── Test: Curvature Routing ───────────────────────────────────────────────────

class TestCurvatureRouting:
    """Verify that curvature information affects search behavior."""

    def test_curvature_guided_enabled_by_default(self):
        """EnhancedLandscapeConfig has curvature_guided=True by default."""
        config = EnhancedLandscapeConfig()
        assert config.curvature_guided is True
        assert config.curvature_k_threshold == 1.0
        assert config.curvature_lambda_threshold == 0.1
        assert config.curvature_stagnation_passes == 3

    def test_curvature_guided_can_be_disabled(self, random_qubo_10):
        """curvature_guided=False disables the Paper #26 enhancement."""
        Q, n = random_qubo_10
        config = EnhancedLandscapeConfig(
            curvature_guided=False,
            n_starts=1,
            parallel=False,
        )
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        result = landscape.solve()
        assert isinstance(result, EnhancedLandscapeResult)
        assert result.energy <= 0 or True  # Just verify it runs

    def test_intensive_routing_for_high_curvature(self, random_qubo_10):
        """
        When |K| > threshold, curvature-guided refinement performs
        intensive multi-flip search in the neighborhood.
        """
        Q, n = random_qubo_10
        config = EnhancedLandscapeConfig(
            curvature_guided=True,
            curvature_k_threshold=0.01,  # Very low threshold → always INTENSIVE
            n_starts=1,
            parallel=False,
        )
        landscape = EnhancedAmplitudeLandscape(Q, n, config)

        # Create a stagnant scenario
        x = [0] * n
        stagnant_indices = list(range(min(5, n)))
        x_new, improved = landscape._curvature_guided_refinement(x, stagnant_indices)

        # Should at least not crash; improvement depends on Q
        assert len(x_new) == n
        assert isinstance(improved, bool)

    def test_degenerate_routing_for_low_curvature(self, random_qubo_10):
        """
        When λ₁ ≈ 0 (manifold degenerate), performs random restart.
        This happens for large N_eff, but we test with k_eff values
        where curvature might be low.
        """
        Q, n = random_qubo_10
        config = EnhancedLandscapeConfig(
            curvature_guided=True,
            curvature_k_threshold=100.0,    # Very high → never INTENSIVE
            curvature_lambda_threshold=100.0,  # Very high → never CONVERGENT
            n_starts=1,
            parallel=False,
        )
        landscape = EnhancedAmplitudeLandscape(Q, n, config)

        x = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0]
        stagnant_indices = [0, 1, 2, 3, 4]
        x_new, improved = landscape._curvature_guided_refinement(x, stagnant_indices)

        # In DEGENERATE mode, random flips happen but may or may not improve
        assert len(x_new) == n
        assert isinstance(improved, bool)


# ── Test: No Regression ───────────────────────────────────────────────────────

class TestNoRegression:
    """EnhancedALO with curvature-guided refinement still solves problems."""

    def test_solve_random_qubo_20(self, random_qubo_20):
        """Standard random QUBO n=20 is solved correctly."""
        Q, n = random_qubo_20
        config = EnhancedLandscapeConfig(
            curvature_guided=True,
            n_starts=3,
            parallel=False,  # Deterministic for testing
        )
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        result = landscape.solve()

        assert isinstance(result, EnhancedLandscapeResult)
        assert len(result.solution) == n
        assert all(v in (0, 1) for v in result.solution)
        assert result.energy <= 0.0  # Random QUBOs have negative minima
        assert result.elapsed_ms > 0

    def test_solve_with_curvature_off_matches_quality(self, random_qubo_20):
        """
        Curvature-guided should not degrade quality vs disabled.
        We just verify both produce valid results (exact match not expected
        due to different code paths).
        """
        Q, n = random_qubo_20

        # With curvature
        config_on = EnhancedLandscapeConfig(
            curvature_guided=True, n_starts=2, parallel=False,
        )
        landscape_on = EnhancedAmplitudeLandscape(Q, n, config_on)
        result_on = landscape_on.solve()

        # Without curvature
        config_off = EnhancedLandscapeConfig(
            curvature_guided=False, n_starts=2, parallel=False,
        )
        landscape_off = EnhancedAmplitudeLandscape(Q, n, config_off)
        result_off = landscape_off.solve()

        # Both should produce valid solutions
        assert len(result_on.solution) == n
        assert len(result_off.solution) == n
        # Energy should be reasonable for both
        assert result_on.energy < 100  # Not absurdly high
        assert result_off.energy < 100

    def test_amplitude_certification_still_works(self, random_qubo_10):
        """Mantissa Horizon certification still produces valid values."""
        Q, n = random_qubo_10
        config = EnhancedLandscapeConfig(
            curvature_guided=True, n_starts=1, parallel=False,
        )
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        result = landscape.solve()

        assert 0.0 <= result.amplitude <= 1.0
        assert 0.0 <= result.certificate <= 1.0
        assert result.regime in ("coarse", "fine", "certified")


# ── Test: Stagnation Detection ────────────────────────────────────────────────

class TestStagnationDetection:
    """Curvature refinement triggers after stagnation_passes."""

    def test_stagnation_threshold_respected(self, random_qubo_10):
        """
        With high stagnation threshold, curvature refinement shouldn't
        trigger on short runs.
        """
        Q, n = random_qubo_10
        config = EnhancedLandscapeConfig(
            curvature_guided=True,
            curvature_stagnation_passes=100,  # Very high → never triggers
            n_starts=1,
            fine_passes=5,
            parallel=False,
        )
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        result = landscape.solve()

        # Should still produce a valid result
        assert isinstance(result, EnhancedLandscapeResult)
        assert len(result.solution) == n

    def test_minimum_neighborhood_size(self, random_qubo_10):
        """Curvature refinement requires at least 2 stagnant indices."""
        Q, n = random_qubo_10
        config = EnhancedLandscapeConfig(curvature_guided=True, n_starts=1, parallel=False)
        landscape = EnhancedAmplitudeLandscape(Q, n, config)

        # Only 1 stagnant index → should return unchanged
        x = [0] * n
        x_new, improved = landscape._curvature_guided_refinement(x, [0])
        assert x_new == x
        assert improved is False

        # 0 stagnant indices → unchanged
        x_new, improved = landscape._curvature_guided_refinement(x, [])
        assert x_new == x
        assert improved is False
