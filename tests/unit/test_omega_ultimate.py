# -*- coding: utf-8 -*-
"""
Omega Ultimate Solver Tests
=============================

Tests for the ensemble solver:
  1. Basic functionality
  2. Ensemble quality
  3. Amplitude certification
  4. Comparison with individual solvers
  5. Scalability

Author: ORACLE — Projection Optimization Theory
Date: July 2026
"""

import math
import time
import random
import pytest

from core.omega_ultimate import (
    OmegaUltimate, OmegaUltimateConfig, OmegaUltimateResult, CandidateSolution,
)


# ══════════════════════════════════════════════════════════════════════════════
# 1. BASIC FUNCTIONALITY
# ══════════════════════════════════════════════════════════════════════════════

class TestOmegaUltimateBasics:
    """Basic functionality tests."""

    def test_solver_creates(self):
        """OmegaUltimate can be instantiated."""
        solver = OmegaUltimate()
        assert solver is not None

    def test_config_defaults(self):
        """Default config enables all solvers."""
        config = OmegaUltimateConfig()
        assert config.enable_omega_enhanced is True
        assert config.enable_alo_parallel is True
        assert config.enable_omega_base is True
        assert config.enable_final_refinement is True

    def test_solve_simple_qubo(self):
        """Solve simple 2x2 QUBO."""
        Q = [[1.0, -2.0], [-2.0, 1.0]]
        solver = OmegaUltimate()
        result = solver.solve(Q, n=2)

        assert isinstance(result, OmegaUltimateResult)
        assert len(result.solution) == 2
        assert all(v in (0, 1) for v in result.solution)
        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0
        assert 0.0 <= result.certificate <= 1.0
        assert result.n_solvers_used >= 1


# ══════════════════════════════════════════════════════════════════════════════
# 2. ENSEMBLE QUALITY
# ══════════════════════════════════════════════════════════════════════════════

class TestEnsembleQuality:
    """Verify ensemble finds good solutions."""

    def _generate_random_qubo(self, n, seed=42):
        random.seed(seed)
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = random.uniform(-2.0, 2.0)
            for j in range(i + 1, n):
                val = random.uniform(-1.0, 1.0)
                Q[i][j] = val
                Q[j][i] = val
        return Q

    def test_n10_finds_solution(self):
        """Ensemble finds valid solution for n=10."""
        Q = self._generate_random_qubo(10)
        solver = OmegaUltimate()
        result = solver.solve(Q, n=10)

        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0
        assert result.n_solvers_used >= 1

    def test_n50_finds_solution(self):
        """Ensemble finds valid solution for n=50."""
        Q = self._generate_random_qubo(50)
        solver = OmegaUltimate()
        result = solver.solve(Q, n=50)

        assert result.energy < float('inf')
        assert 0.0 <= result.amplitude <= 1.0

    def test_improvement_over_greedy(self):
        """Ensemble improves over greedy initialization."""
        Q = self._generate_random_qubo(20)
        solver = OmegaUltimate()
        result = solver.solve(Q, n=20)

        assert result.improvement_over_baseline >= 0


# ══════════════════════════════════════════════════════════════════════════════
# 3. AMPLITUDE CERTIFICATION
# ══════════════════════════════════════════════════════════════════════════════

class TestAmplitudeCertification:
    """Verify amplitude certification."""

    def test_amplitude_bounded(self):
        """Amplitude P ∈ [0, 1] for various sizes."""
        for n in [5, 10, 20]:
            Q = [[float(i == j) for j in range(n)] for i in range(n)]
            for i in range(n):
                for j in range(n):
                    if i != j:
                        Q[i][j] = -0.5

            solver = OmegaUltimate()
            result = solver.solve(Q, n=n)

            assert 0.0 <= result.amplitude <= 1.0
            assert 0.0 <= result.certificate <= 1.0

    def test_regime_classification(self):
        """Regime is valid."""
        Q = [[1.0, -1.0], [-1.0, 1.0]]
        solver = OmegaUltimate()
        result = solver.solve(Q, n=2)

        assert result.regime in ("coarse", "fine", "certified")


# ══════════════════════════════════════════════════════════════════════════════
# 4. COMPARISON WITH INDIVIDUAL SOLVERS
# ══════════════════════════════════════════════════════════════════════════════

class TestSolverComparison:
    """Compare ensemble with individual solvers."""

    def test_ensemble_not_worse(self):
        """Ensemble is not worse than individual solvers."""
        random.seed(42)
        n = 20
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = random.uniform(-2.0, 2.0)
            for j in range(i + 1, n):
                val = random.uniform(-1.0, 1.0)
                Q[i][j] = val
                Q[j][i] = val

        # Run ensemble
        solver = OmegaUltimate()
        result = solver.solve(Q, n=n)

        # Check solver energies
        assert len(result.solver_energies) >= 1
        best_solver_energy = min(result.solver_energies.values())
        assert result.energy <= best_solver_energy + 1e-6

    def test_amplitude_selection_never_overrides_a_real_energy_gap(self):
        """
        Regression test (session 221): _select_ensemble_best must never pick
        a strictly-worse-energy candidate just because its amplitude score
        (P*1000.0 term) happens to be numerically noisier/higher.

        These two energies are not synthetic worst-case numbers — they were
        found by scanning core.theta_lut.compute_amplitude_lut and are the
        exact values at which the PRE-FIX _amplitude_weighted_select formula
        (score = P*1000.0 - energy) picked the objectively worse candidate
        (e=-9.4, P=0.9994) over the better one (e=-14.3, P=0.9943), because
        the ~5.1-point amplitude swing exceeded the 4.9-unit energy gap.
        """
        solver = OmegaUltimate()
        better = CandidateSolution(
            solver_name="Better", solution=[0, 1], energy=-14.3,
            amplitude=0.9943, elapsed_ms=1.0,
        )
        worse_but_noisier = CandidateSolution(
            solver_name="WorseButNoisier", solution=[1, 0], energy=-9.4,
            amplitude=0.9994, elapsed_ms=1.0,
        )
        selected = solver._select_ensemble_best([worse_but_noisier, better], n=20)
        assert selected.solver_name == "Better"
        assert selected.energy == -14.3


# ══════════════════════════════════════════════════════════════════════════════
# 5. SCALABILITY
# ══════════════════════════════════════════════════════════════════════════════

class TestScalability:
    """Performance at increasing sizes."""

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

        solver = OmegaUltimate()
        t0 = time.perf_counter()
        result = solver.solve(Q, n=n)
        elapsed = time.perf_counter() - t0

        assert elapsed < 60.0, f"N=50 took {elapsed:.2f}s"
        assert result.energy < float('inf')

    def test_metadata_populated(self):
        """All metadata fields are populated."""
        Q = [[1.0, -1.0], [-1.0, 1.0]]
        solver = OmegaUltimate()
        result = solver.solve(Q, n=2)

        assert result.n_solvers_used >= 1
        assert result.best_solver != ""
        assert result.elapsed_ms >= 0


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
