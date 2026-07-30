# -*- coding: utf-8 -*-
"""
Tests: Fair 7-Solver Participation (experiments/alo_calibration)
═══════════════════════════════════════════════════════════════════════════════

Verifies the fairness invariants of the 7-solver QUBO competition
(experiments/alo_calibration/run_all_solvers.py):

  I1 (energy):        reported E == compute_energy(Q, x, n) within τ
                      (τ = 5e-7 abs + 1e-9 rel — see energy_matches)
  I2 (participation): all 7 wrappers run without errors on a shared QUBO
  I3 (determinism):   fixed seeds → identical energy on repeated runs
  I4 (equality):      roster has exactly 7 uniquely named solvers

Also covers the core/ fix that enabled participation:
  CompleteNPHardSolver.solve_qubo (public entry, delegates to OmegaUltimate).

Session 221 update: NPHardSolver and POT Engine were retired from this
arena (evidence: 0/49 category wins each in the 2026-07-29
ultimate_solver_arena sweep; NPHardSolver is structurally dominated —
a thin facade over the same EnhancedAmplitudeLandscape engine EnhancedALO
wraps directly; POT Engine was never designed to compete for lowest
energy in the first place — see run_all_solvers.py module docstring and
CLAUDE.md session 221 for the full evidence trail). Their source files
are untouched — both remain load-bearing elsewhere (aqoe-cli, POT
axiomatic theory docs) — only their arena roster entry was removed.

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-26 (roster updated 2026-07-30, session 221)
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import (
    SOLVERS,
    energy_matches,
    generate_random_qubo,
    generate_maxcut_edges,
    edges_from_qubo,
)
from core.pemf_framework import build_maxcut_qubo
from core.qubo_ops import compute_energy
from core.np_hard_complete import CompleteNPHardSolver

N_SMALL = 10

EXPECTED_ROSTER = [
    "OmegaSolver",
    "OmegaSolverEnhanced",
    "CompleteNPHardSolver",
    "ExactNPHardSolver",
    "QUBOSolver",
    "EnhancedALO",
    "OmegaUltimate",
]


@pytest.fixture(scope="module")
def small_qubo():
    """Shared random QUBO (I4: identical Q for every solver)."""
    Q = generate_random_qubo(N_SMALL, seed=42)
    edges = edges_from_qubo(Q, N_SMALL)
    return Q, N_SMALL, edges


@pytest.fixture(scope="module")
def small_maxcut():
    """Shared MaxCut QUBO built from an explicit edge list."""
    edges = generate_maxcut_edges(N_SMALL, edge_prob=0.5, seed=42)
    Q = build_maxcut_qubo(N_SMALL, edges)
    return Q, N_SMALL, edges


# ══════════════════════════════════════════════════════════════════════════════
# I4 — roster equality: exactly 7 uniquely named solvers
# ══════════════════════════════════════════════════════════════════════════════

def test_roster_has_exactly_seven_solvers():
    """I4: the competition roster contains exactly 7 solvers (session 221)."""
    assert len(SOLVERS) == 7, f"Expected 7 solvers, got {len(SOLVERS)}"


def test_roster_names_match_expected():
    """I4: roster names and order match the canonical 7-solver list."""
    names = [name for name, _ in SOLVERS]
    assert names == EXPECTED_ROSTER


def test_roster_names_unique():
    """I4: no solver appears in the roster twice."""
    names = [name for name, _ in SOLVERS]
    assert len(set(names)) == len(names)


# ══════════════════════════════════════════════════════════════════════════════
# I2 + I1 — every solver runs error-free AND reports verifiable energy
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("solver_name,solver_fn", SOLVERS,
                         ids=[name for name, _ in SOLVERS])
def test_solver_runs_on_random_qubo(solver_name, solver_fn, small_qubo):
    """I2: wrapper runs without errors; I1: E == x^T Q x within τ."""
    Q, n, edges = small_qubo
    result = solver_fn(Q, n, edges)

    assert result["solver"] == solver_name
    solution = result["solution"]
    assert len(solution) == n
    assert all(v in (0, 1) for v in solution)

    e_check = compute_energy(Q, solution, n)
    assert energy_matches(result["energy"], e_check), \
        f"{solver_name}: reported E={result['energy']} != x^T Q x = {e_check}"


@pytest.mark.parametrize("solver_name,solver_fn", SOLVERS,
                         ids=[name for name, _ in SOLVERS])
def test_solver_runs_on_maxcut_qubo(solver_name, solver_fn, small_maxcut):
    """I2 on the MaxCut domain (real MaxCut QUBO, not a random reuse)."""
    Q, n, edges = small_maxcut
    result = solver_fn(Q, n, edges)

    solution = result["solution"]
    assert len(solution) == n
    e_check = compute_energy(Q, solution, n)
    assert energy_matches(result["energy"], e_check)
    # MaxCut QUBO: E = -2 * cut weight, hence E <= 0 for any x
    assert result["energy"] <= 0.0


# ══════════════════════════════════════════════════════════════════════════════
# I3 — determinism: same seed → same energy
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("solver_name,solver_fn", SOLVERS,
                         ids=[name for name, _ in SOLVERS])
def test_solver_deterministic(solver_name, solver_fn, small_qubo):
    """I3: fixed seeds -> identical energy on two consecutive runs."""
    Q, n, edges = small_qubo
    e1 = solver_fn(Q, n, edges)["energy"]
    e2 = solver_fn(Q, n, edges)["energy"]
    assert e1 == pytest.approx(e2, abs=1e-12), \
        f"{solver_name}: non-deterministic ({e1} vs {e2})"


# ══════════════════════════════════════════════════════════════════════════════
# core/ fix — CompleteNPHardSolver.solve_qubo public entry point
# ══════════════════════════════════════════════════════════════════════════════

def test_complete_nphard_solve_qubo_public(small_qubo):
    """CompleteNPHardSolver.solve_qubo public entry returns a verifiable QUBO result."""
    Q, n, _ = small_qubo
    solver = CompleteNPHardSolver()
    result = solver.solve_qubo(Q, n)
    assert result.problem_type == "qubo"
    assert result.n_variables == n
    e_check = compute_energy(Q, list(result.solution), n)
    assert energy_matches(result.energy, e_check)
