# -*- coding: utf-8 -*-
"""
Unit tests for CompetitionArena module.

Tests:
  - EloRating initialization, updates, leaderboard
  - CompetitionInvariants validation
  - CompetitionArena tournament orchestration
  - Integration with all 9 SOLVERS
"""

import sys
import random
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.competition_arena import (
    CompetitionArena,
    EloRating,
    TournamentResult,
    SolverRunResult,
    ProblemResult,
    CompetitionInvariants,
    INITIAL_ELO,
)
from core.qubo_ops import compute_energy


# ==============================================================================
# HELPERS
# ==============================================================================

def generate_test_qubo(n: int, seed: int = 42):
    """Generate a small test QUBO matrix."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-5, 5)
        for j in range(i + 1, n):
            v = rng.uniform(-2, 2)
            Q[i][j] = v
            Q[j][i] = v
    edges = [(i, j, Q[i][j]) for i in range(n) for j in range(i + 1, n) if Q[i][j] != 0]
    return Q, n, edges


def dummy_solver_good(Q, n, edges):
    """A dummy solver that returns a decent greedy solution."""
    x = [0] * n
    # Greedy: flip bits that reduce energy
    energy = 0.0
    for i in range(n):
        # Try flipping bit i
        delta = Q[i][i] if isinstance(Q, list) else 0
        for j in range(n):
            if j != i and x[j] == 1:
                delta += Q[i][j] + Q[j][i] if isinstance(Q, list) else 0
        if delta < 0:
            x[i] = 1
            energy += delta
    return {"solution": x, "energy": compute_energy(Q, x, n), "amplitude": 1.0}


def dummy_solver_random(Q, n, edges):
    """A dummy solver that returns a random solution."""
    x = [random.randint(0, 1) for _ in range(n)]
    return {"solution": x, "energy": compute_energy(Q, x, n), "amplitude": 0.8}


# ==============================================================================
# ELO RATING TESTS
# ==============================================================================

class TestEloRating:
    def test_initialization(self):
        elo = EloRating()
        elo.initialize(["A", "B", "C"])
        assert len(elo.ratings) == 3
        assert all(r == INITIAL_ELO for r in elo.ratings.values())

    def test_pairwise_update(self):
        elo = EloRating()
        elo.initialize(["A", "B"])
        ra, rb = elo.update_pairwise("A", "B")
        assert ra > INITIAL_ELO
        assert rb < INITIAL_ELO
        assert abs((ra - INITIAL_ELO) + (rb - INITIAL_ELO)) < 1e-10  # zero-sum

    def test_expected_score_equal_ratings(self):
        elo = EloRating()
        assert abs(elo.expected_score(1500, 1500) - 0.5) < 1e-10

    def test_expected_score_higher_rated_favored(self):
        elo = EloRating()
        assert elo.expected_score(1700, 1500) > 0.5
        assert elo.expected_score(1500, 1700) < 0.5

    def test_update_from_ranking_with_ties(self):
        elo = EloRating()
        elo.initialize(["A", "B", "C"])
        # All tie: no rating change
        elo.update_from_ranking([("A", -10.0), ("B", -10.0), ("C", -10.0)])
        assert all(abs(r - INITIAL_ELO) < 1e-10 for r in elo.ratings.values())

    def test_leaderboard_sorted_descending(self):
        elo = EloRating()
        elo.initialize(["A", "B", "C"])
        elo.update_from_ranking([("A", -100.0), ("B", -50.0), ("C", -10.0)])
        lb = elo.get_leaderboard()
        assert lb[0][0] == "A"  # Best energy → highest Elo
        assert lb[-1][0] == "C"

    def test_history_recorded(self):
        elo = EloRating()
        elo.initialize(["A", "B"])
        elo.update_from_ranking([("A", -5.0), ("B", -1.0)])
        assert len(elo.history) == 1


# ==============================================================================
# COMPETITION INVARIANTS TESTS
# ==============================================================================

class TestCompetitionInvariants:
    def test_energy_verification_correct(self):
        Q = [[1.0, 0.5], [0.5, -1.0]]
        sol = [1, 0]
        n = 2
        energy = compute_energy(Q, sol, n)
        assert CompetitionInvariants.verify_energy(Q, sol, n, energy)

    def test_energy_verification_incorrect(self):
        Q = [[1.0, 0.5], [0.5, -1.0]]
        sol = [1, 0]
        n = 2
        wrong_energy = 999.0
        assert not CompetitionInvariants.verify_energy(Q, sol, n, wrong_energy)

    def test_all_participate_pass(self):
        registered = ["A", "B", "C"]
        results = [
            SolverRunResult(solver_name="A", energy=0, amplitude=1, solution=[], time_ms=1),
            SolverRunResult(solver_name="B", energy=0, amplitude=1, solution=[], time_ms=1),
            SolverRunResult(solver_name="C", energy=0, amplitude=1, solution=[], time_ms=1),
        ]
        ok, missing = CompetitionInvariants.verify_all_participate(registered, results)
        assert ok
        assert missing == []

    def test_all_participate_fail(self):
        registered = ["A", "B", "C"]
        results = [
            SolverRunResult(solver_name="A", energy=0, amplitude=1, solution=[], time_ms=1),
            SolverRunResult(solver_name="B", energy=0, amplitude=1, solution=[], time_ms=1),
        ]
        ok, missing = CompetitionInvariants.verify_all_participate(registered, results)
        assert not ok
        assert "C" in missing


# ==============================================================================
# COMPETITION ARENA TESTS
# ==============================================================================

class TestCompetitionArena:
    def test_arena_creation(self):
        arena = CompetitionArena()
        assert arena.verify_energy is True
        assert arena.track_memory is True
        assert arena.solvers == []

    def test_register_solvers(self):
        arena = CompetitionArena()
        solvers = [("Good", dummy_solver_good), ("Random", dummy_solver_random)]
        arena.register_solvers(solvers)
        assert len(arena.solvers) == 2

    def test_add_problem(self):
        arena = CompetitionArena()
        Q, n, edges = generate_test_qubo(10)
        arena.add_problem("Test", Q, n, edges, "random_qubo")
        assert len(arena.problems) == 1
        assert arena.problems[0]["name"] == "Test"

    def test_run_tournament_basic(self):
        arena = CompetitionArena(track_memory=False)
        solvers = [("Good", dummy_solver_good), ("Random", dummy_solver_random)]
        arena.register_solvers(solvers)

        Q, n, edges = generate_test_qubo(10)
        arena.add_problem("Test QUBO n=10", Q, n, edges, "random_qubo")

        result = arena.run_tournament()
        assert isinstance(result, TournamentResult)
        assert result.n_problems == 1
        assert result.n_solvers == 2
        assert result.invariants_passed is True
        assert len(result.problem_results) == 1

    def test_tournament_champion_determined(self):
        arena = CompetitionArena(track_memory=False)
        solvers = [("Good", dummy_solver_good), ("Random", dummy_solver_random)]
        arena.register_solvers(solvers)

        random.seed(42)
        Q, n, edges = generate_test_qubo(20, seed=42)
        arena.add_problem("QUBO n=20", Q, n, edges, "random_qubo")

        result = arena.run_tournament()
        # At least one problem should have a champion
        assert any(pr.champion != "" for pr in result.problem_results)

    def test_tournament_elo_updated(self):
        arena = CompetitionArena(track_memory=False)
        solvers = [("Good", dummy_solver_good), ("Random", dummy_solver_random)]
        arena.register_solvers(solvers)

        random.seed(42)
        for i in range(5):
            Q, n, edges = generate_test_qubo(15, seed=i * 10)
            arena.add_problem(f"QUBO #{i}", Q, n, edges, "random_qubo")

        result = arena.run_tournament()
        # After 5 problems, ratings should diverge from initial
        assert result.elo_ratings["Good"] != result.elo_ratings["Random"] or \
               sum(result.win_counts.values()) > 0

    def test_export_results(self, tmp_path):
        arena = CompetitionArena(track_memory=False)
        solvers = [("Good", dummy_solver_good)]
        arena.register_solvers(solvers)
        Q, n, edges = generate_test_qubo(5)
        arena.add_problem("Small", Q, n, edges)

        result = arena.run_tournament()
        out_path = str(tmp_path / "test_results.json")
        arena.export_results(result, out_path)
        assert Path(out_path).exists()

    def test_format_leaderboard(self):
        arena = CompetitionArena(track_memory=False)
        solvers = [("Good", dummy_solver_good), ("Random", dummy_solver_random)]
        arena.register_solvers(solvers)
        Q, n, edges = generate_test_qubo(10)
        arena.add_problem("Test", Q, n, edges)

        result = arena.run_tournament()
        text = arena.format_leaderboard(result)
        assert "LEADERBOARD" in text
        assert "Good" in text
        assert "Random" in text


# ==============================================================================
# INTEGRATION WITH REAL SOLVERS
# ==============================================================================

class TestIntegrationWithRealSolvers:
    """Integration test using actual project solvers."""

    def test_all_seven_solvers_in_arena(self):
        """
        Verify all 7 project solvers can participate in a tournament.

        Session 221: NPHardSolver and POT Engine were retired from this
        arena (0/49 category wins each, 2026-07-29 sweep) — see
        experiments/alo_calibration/run_all_solvers.py module docstring.
        """
        from experiments.alo_calibration.run_all_solvers import SOLVERS

        arena = CompetitionArena(track_memory=False)
        arena.register_solvers(SOLVERS)

        Q, n, edges = generate_test_qubo(20, seed=42)
        arena.add_problem("Test n=20", Q, n, edges, "random_qubo")

        result = arena.run_tournament()

        assert result.n_solvers == 7
        assert result.invariants_passed is True
        assert len(result.problem_results[0].solver_results) == 7
        # All should have valid results (no errors)
        errors = [
            r.error for r in result.problem_results[0].solver_results if r.error
        ]
        assert errors == [], f"Solver errors: {errors}"
