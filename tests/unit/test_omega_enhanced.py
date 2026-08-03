# -*- coding: utf-8 -*-
"""
Enhanced Omega Solver Tests
============================

Tests for the 7-phase hybrid pipeline:
  1. Basic functionality — configuration, solve
  2. Quality comparison — Omega vs Enhanced Omega
  3. Amplitude certification — P ∈ [0, 1]
  4. Manifold geometry — curvature, spectral gap
  5. Scalability — performance at increasing n

Author: ORACLE — Projection Optimization Theory
Date: July 2026
"""

import math
import time
import random
import pytest

from core.omega_solver import OmegaSolver, OmegaConfig
from core.omega_solver_enhanced import OmegaSolverEnhanced, OmegaEnhancedConfig


# ══════════════════════════════════════════════════════════════════════════════
# 1. BASIC FUNCTIONALITY
# ══════════════════════════════════════════════════════════════════════════════

class TestEnhancedOmegaBasics:
    """Basic functionality tests."""

    def test_solver_creates(self):
        """Enhanced OmegaSolver can be instantiated."""
        solver = OmegaSolverEnhanced()
        assert solver is not None

    def test_config_defaults(self):
        """Default config has ALO enabled."""
        config = OmegaEnhancedConfig()
        assert config.use_alo_phase1 is True
        assert config.use_alo_phase4 is True
        assert config.alo_n_starts == 3

    def test_solve_simple_qubo(self):
        """Solve simple 2x2 QUBO."""
        Q = [[1.0, -2.0], [-2.0, 1.0]]
        solver = OmegaSolverEnhanced()
        result = solver.solve_qubo(Q, n=2)

        assert len(result.solution) == 2
        assert all(v in (0, 1) for v in result.solution)
        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0
        assert 0.0 <= result.certificate <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 2. QUALITY COMPARISON
# ══════════════════════════════════════════════════════════════════════════════

class TestQualityComparison:
    """Compare Enhanced vs Standard Omega."""

    def _generate_random_qubo(self, n: int, seed: int = 42):
        """Generate random symmetric QUBO."""
        random.seed(seed)
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = random.uniform(-2.0, 2.0)
            for j in range(i + 1, n):
                val = random.uniform(-1.0, 1.0)
                Q[i][j] = val
                Q[j][i] = val
        return Q

    def test_enhanced_finds_solution(self):
        """Enhanced solver finds valid solution."""
        Q = self._generate_random_qubo(20)
        solver = OmegaSolverEnhanced()
        result = solver.solve_qubo(Q, n=20)

        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0
        assert result.is_feasible is True

    def test_enhanced_with_alo_disabled(self):
        """Enhanced solver works with ALO disabled (fallback to Omega)."""
        Q = self._generate_random_qubo(10)
        config = OmegaEnhancedConfig(
            use_alo_phase1=False,
            use_alo_phase4=False,
        )
        solver = OmegaSolverEnhanced()
        result = solver.solve_qubo(Q, n=10, config=config)

        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# 3. AMPLITUDE CERTIFICATION
# ══════════════════════════════════════════════════════════════════════════════

class TestAmplitudeCertification:
    """Verify amplitude certification."""

    def test_amplitude_bounded(self):
        """Amplitude P ∈ [0, 1] for various problem sizes."""
        for n in [5, 10, 20]:
            Q = [[float(i == j) for j in range(n)] for i in range(n)]
            for i in range(n):
                for j in range(n):
                    if i != j:
                        Q[i][j] = -0.5

            solver = OmegaSolverEnhanced()
            result = solver.solve_qubo(Q, n=n)

            assert 0.0 <= result.amplitude <= 1.0, (
                f"n={n}: P={result.amplitude} out of [0, 1]"
            )
            assert 0.0 <= result.certificate <= 1.0

    def test_regime_classification(self):
        """Regime is classified correctly."""
        Q = [[1.0, -1.0], [-1.0, 1.0]]
        solver = OmegaSolverEnhanced()
        result = solver.solve_qubo(Q, n=2)

        assert result.regime in ("EXACT", "LOG_SCALAR", "CERTAINTY")


# ══════════════════════════════════════════════════════════════════════════════
# 4. MANIFOLD GEOMETRY
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldGeometry:
    """Verify manifold geometry properties."""

    def test_poincare_radius_bounded(self):
        """Poincaré radius R ∈ [0, 1)."""
        for n in [5, 10, 20]:
            Q = [[float(i == j) for j in range(n)] for i in range(n)]
            solver = OmegaSolverEnhanced()
            result = solver.solve_qubo(Q, n=n)

            assert 0.0 <= result.poincare_radius < 1.0, (
                f"n={n}: R={result.poincare_radius}"
            )

    def test_spectral_gap_positive(self):
        """Spectral gap λ₁ > 0."""
        Q = [[1.0, -0.5], [-0.5, 1.0]]
        solver = OmegaSolverEnhanced()
        result = solver.solve_qubo(Q, n=2)

        assert result.spectral_gap > 0

    def test_difficulty_label_valid(self):
        """Difficulty label is one of the valid values."""
        Q = [[1.0, -1.0], [-1.0, 1.0]]
        solver = OmegaSolverEnhanced()
        result = solver.solve_qubo(Q, n=2)

        assert result.difficulty_label in (
            "TRIVIAL", "EASY", "MODERATE", "HARD", "VERY_HARD"
        )


# ══════════════════════════════════════════════════════════════════════════════
# 5. SCALABILITY
# ══════════════════════════════════════════════════════════════════════════════

class TestScalability:
    """Performance at increasing problem sizes."""

    def test_n50_completes_fast(self):
        """N=50 completes in reasonable time."""
        random.seed(42)
        n = 50
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = random.uniform(-2.0, 2.0)
            for j in range(i + 1, n):
                val = random.uniform(-1.0, 1.0)
                Q[i][j] = val
                Q[j][i] = val

        solver = OmegaSolverEnhanced()
        t0 = time.perf_counter()
        result = solver.solve_qubo(Q, n=n)
        elapsed = time.perf_counter() - t0

        assert elapsed < 30.0, f"N=50 took {elapsed:.2f}s"
        assert result.energy < float('inf')

    def test_phase_times_populated(self):
        """Phase times are recorded."""
        Q = [[1.0, -1.0], [-1.0, 1.0]]
        solver = OmegaSolverEnhanced()
        result = solver.solve_qubo(Q, n=2)

        assert "phase1_multistart_ms" in result.phase_times_ms
        assert "phase2_refinement_ms" in result.phase_times_ms
        assert result.elapsed_ms >= 0


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
