# -*- coding: utf-8 -*-
"""Guard: every QUBO delta implementation must equal the definition (ISS-071).

A delta function claims one thing and one thing only:

    flip_delta(Q, x, n, i)    == E(x with bit i flipped)         - E(x)
    swap_delta(Q, x, n, i, j) == E(x with bits i and j flipped)  - E(x)

where E(x) = x^T Q x. That is checkable by brute force, so it is checked here
by brute force, exhaustively, over every assignment of a real 6x6 symmetric Q
-- not by trusting a derivation written in a comment.

Why this file exists
--------------------
`core/qubo_ops.py` was created to be the single implementation ("deduplicates
_compute_energy and _flip_delta that were previously copy-pasted across
qubo_solver.py and manifold_geometric_optimizer.py"). That dedup moved the two
easy functions and left the hard one copied by hand in four more places.
Measured 10.11.2026, before the fix:

    core/qubo_ops.py::swap_delta                        0/960 wrong
    core/qubo_solver.py::_swap_delta                    0/960 wrong
    core/manifold_geometric_optimizer.py::_swap_delta 720/960 wrong  (LIVE)
    core/csr_qubo.py::swap_delta_csr                  480/960 wrong  (dormant)
    demonstration/np_hard_verbose_log.py::_swap_delta 480/960 wrong  (demo)

Three wrong, and each wrong in a DIFFERENT set of (x_i, x_j) states -- which
is what tells you each was re-derived by hand rather than copied. The live one
broke Phase 3 of every solver routed through
ManifoldGeometricOptimizer.solve(): on a random n=10 QUBO (seed 42) Phase 2
handed it the brute-forced global optimum -16.540581 and Phase 3 returned an
assignment worth -13.432472 while reporting -30.023327, an energy no
assignment achieves. OmegaSolver, CompleteNPHardSolver, ExactNPHardSolver and
OmegaUltimate all published that number, and all four "beat" the three honest
solvers in the arena with it.

So this file guards the class, not those five functions:
test_no_unregistered_delta_implementation fails when a new private copy
appears anywhere under core/ or demonstration/, and its author then has to
register it here and let the brute force judge it.
"""

import ast
import itertools
import os
import random
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("TEST_MODE", "true")

from core.qubo_ops import compute_energy, flip_delta, swap_delta

N = 6  # 2^6 assignments x 15 pairs = 960 swap cases, x 6 = 384 flip cases


@pytest.fixture(scope="module")
def dense_q():
    """Real symmetric QUBO with a nonzero diagonal (fixed seed)."""
    rng = random.Random(7)
    Q = [[0.0] * N for _ in range(N)]
    for a in range(N):
        Q[a][a] = rng.uniform(-2.0, 2.0)
        for b in range(a + 1, N):
            v = rng.uniform(-1.0, 1.0)
            Q[a][b] = v
            Q[b][a] = v
    return Q


def _truth_flip(Q, x, i):
    y = list(x)
    y[i] ^= 1
    return compute_energy(Q, y, N) - compute_energy(Q, x, N)


def _truth_swap(Q, x, i, j):
    y = list(x)
    y[i] ^= 1
    y[j] ^= 1
    return compute_energy(Q, y, N) - compute_energy(Q, x, N)


# -- the registry: every delta implementation in the tree --------------------
#
# A name here is a promise that the brute force below judges it. Adding a new
# implementation without adding it here fails
# test_no_unregistered_delta_implementation.

def _swap_impls(Q):
    from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
    from core.qubo_solver import QUBOSolver
    from core.csr_qubo import CSRQMatrix
    from demonstration.np_hard_verbose_log import VerboseQUBO

    qs = QUBOSolver(max_passes=1, seed=1)
    csr = CSRQMatrix.from_dense(Q, N)
    vq = VerboseQUBO()
    return {
        "core.qubo_ops.swap_delta":
            lambda x, i, j: swap_delta(Q, x, N, i, j),
        "ManifoldGeometricOptimizer._swap_delta":
            lambda x, i, j: ManifoldGeometricOptimizer._swap_delta(Q, x, N, i, j),
        "QUBOSolver._swap_delta":
            lambda x, i, j: qs._swap_delta(Q, x, N, i, j),
        "CSRQMatrix.swap_delta_csr":
            lambda x, i, j: csr.swap_delta_csr(x, i, j),
        "VerboseQUBO._swap_delta":
            lambda x, i, j: vq._swap_delta(Q, x, N, i, j),
    }


def _flip_impls(Q):
    from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
    from core.qubo_solver import QUBOSolver
    from core.csr_qubo import CSRQMatrix
    from demonstration.np_hard_verbose_log import VerboseQUBO

    qs = QUBOSolver(max_passes=1, seed=1)
    csr = CSRQMatrix.from_dense(Q, N)
    vq = VerboseQUBO()
    return {
        "core.qubo_ops.flip_delta":
            lambda x, i: flip_delta(Q, x, N, i),
        "ManifoldGeometricOptimizer._flip_delta":
            lambda x, i: ManifoldGeometricOptimizer._flip_delta(Q, x, N, i),
        "QUBOSolver._flip_delta":
            lambda x, i: qs._flip_delta(Q, x, N, i),
        "CSRQMatrix.flip_delta_csr":
            lambda x, i: csr.flip_delta_csr(x, i),
        "VerboseQUBO._flip_delta":
            lambda x, i: vq._flip_delta(Q, x, N, i),
        # vectorised over all i (ISS-101); judged here like every other copy
        "classical_sufficiency_screen._flip_deltas":
            lambda x, i: float(_vec_flip(Q, x)[i]),
    }


def _vec_flip(Q, x):
    import numpy as _np
    from core.classical_sufficiency_screen import _flip_deltas
    Qa = _np.asarray(Q, dtype=_np.float64)
    S = Qa + Qa.T
    _np.fill_diagonal(S, 0.0)
    xa = _np.asarray(x, dtype=_np.float64)
    return _flip_deltas(_np.diag(Qa).copy(), S @ xa, xa)


# -- I: the identities, exhaustively ----------------------------------------

def test_every_swap_delta_equals_the_definition(dense_q):
    """All 960 (assignment, pair) cases, every implementation."""
    impls = _swap_impls(dense_q)
    failures = {}
    cases = 0
    for bits in itertools.product((0, 1), repeat=N):
        x = list(bits)
        for i in range(N):
            for j in range(i + 1, N):
                truth = _truth_swap(dense_q, x, i, j)
                cases += 1
                for name, fn in impls.items():
                    got = fn(list(x), i, j)
                    if abs(got - truth) > 1e-9:
                        rec = failures.setdefault(
                            name, {"n": 0, "states": set()})
                        rec["n"] += 1
                        rec["states"].add((x[i], x[j]))
    assert cases == 960, f"expected 960 swap cases, built {cases}"
    assert not failures, "swap_delta != E(flip i,j) - E(x): " + "; ".join(
        "{0} wrong {1}/{2} at (x_i,x_j)={3}".format(
            name, rec["n"], cases, sorted(rec["states"]))
        for name, rec in failures.items()
    )


def test_every_flip_delta_equals_the_definition(dense_q):
    impls = _flip_impls(dense_q)
    failures = {}
    cases = 0
    for bits in itertools.product((0, 1), repeat=N):
        x = list(bits)
        for i in range(N):
            truth = _truth_flip(dense_q, x, i)
            cases += 1
            for name, fn in impls.items():
                if abs(fn(list(x), i) - truth) > 1e-9:
                    failures[name] = failures.get(name, 0) + 1
    assert cases == 384, f"expected 384 flip cases, built {cases}"
    assert not failures, f"flip_delta != E(flip i) - E(x): {failures}"


def test_delta_implementations_do_not_mutate_x(dense_q):
    """A delta is a question, not a move.

    CSRQMatrix.swap_delta_csr and VerboseQUBO._swap_delta flip x[i] and flip
    it back internally; if that restore is ever dropped, the caller silently
    gets a different problem than the one it asked about.
    """
    for name, fn in _swap_impls(dense_q).items():
        x = [1, 0, 1, 1, 0, 0]
        before = list(x)
        fn(x, 1, 2)
        assert x == before, f"{name} mutated x: {before} -> {x}"


# -- II: the mechanism -- no new private copy may appear unjudged -----------

_SCAN_DIRS = ("core", "demonstration")
_REGISTERED_DEFS = {
    # core/qubo_ops.py -- the canonical pair
    ("core/qubo_ops.py", "swap_delta"),
    ("core/qubo_ops.py", "flip_delta"),
    # delegating wrappers, judged above
    ("core/qubo_solver.py", "_swap_delta"),
    ("core/qubo_solver.py", "_flip_delta"),
    ("core/manifold_geometric_optimizer.py", "_swap_delta"),
    ("core/manifold_geometric_optimizer.py", "_flip_delta"),
    # independent representations, judged above
    ("core/csr_qubo.py", "swap_delta_csr"),
    ("core/csr_qubo.py", "flip_delta_csr"),
    ("core/csr_qubo.py", "flip_delta_csr_fast"),
    ("demonstration/np_hard_verbose_log.py", "_swap_delta"),
    ("demonstration/np_hard_verbose_log.py", "_flip_delta"),
    ("core/classical_sufficiency_screen.py", "_flip_deltas"),
    # NOT the x^T Q x identity -- different problems, different definitions:
    # QAP permutation two-exchange (flow/dist matrices, no QUBO Q), the
    # cardinality-preserving in/out swap, and MaxSAT clause weights.
    ("core/qap_solver.py", "swap_delta"),
    ("core/qap_two_exchange_solver.py", "_swap_delta"),
    ("core/cardinality_swap_solver.py", "_swap_delta"),
    ("core/max_sat_solver.py", "_flip_delta_weight"),
}


def test_no_unregistered_delta_implementation():
    """A new hand-written delta must be registered and brute-forced.

    This is the mechanism ISS-071 broke: a canonical implementation existed,
    and nothing stopped or noticed four more being written beside it.
    """
    found = set()
    for d in _SCAN_DIRS:
        for path in sorted((PROJECT_ROOT / d).rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            try:
                tree = ast.parse(
                    path.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            rel = path.relative_to(PROJECT_ROOT).as_posix()
            for node in ast.walk(tree):
                if not isinstance(
                        node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if "swap_delta" in node.name or "flip_delta" in node.name:
                    found.add((rel, node.name))
    unregistered = sorted(found - _REGISTERED_DEFS)
    assert not unregistered, (
        "a delta implementation exists that nothing verifies (ISS-071). "
        "Delegate it to core/qubo_ops.py, or register it in _REGISTERED_DEFS "
        "and in _swap_impls/_flip_impls so the brute force judges it: "
        + ", ".join(f"{f}::{n}" for f, n in unregistered)
    )
    gone = sorted(_REGISTERED_DEFS - found)
    assert not gone, (
        "the registry lists definitions that no longer exist -- prune it: "
        + ", ".join(f"{f}::{n}" for f, n in gone)
    )


# -- III: the consequence -- a refinement may not lie or degrade ------------

def test_manifold_solve_reports_the_energy_of_its_own_solution(dense_q):
    """ISS-071: the reported energy was an accumulator of deltas, which is
    what let a wrong delta publish an unreachable number. It is measured on
    the returned x now."""
    from core.manifold_geometric_optimizer import embed_and_solve

    for bits in itertools.product((0, 1), repeat=N):
        x_init = list(bits)
        result = embed_and_solve(dense_q, x_init, N, problem_type="custom")
        e_real = compute_energy(dense_q, result["solution"], N)
        assert result["energy"] == pytest.approx(e_real, abs=1e-9), (
            f"x_init={x_init}: reported {result['energy']} but "
            f"x^T Q x = {e_real}"
        )


def test_manifold_solve_never_degrades_its_input(dense_q):
    """INV-1: Phase 3 is a refinement. Before the fix it took the global
    optimum -16.540581 and returned an assignment worth -13.432472."""
    from core.manifold_geometric_optimizer import embed_and_solve

    for bits in itertools.product((0, 1), repeat=N):
        x_init = list(bits)
        e_init = compute_energy(dense_q, x_init, N)
        result = embed_and_solve(dense_q, x_init, N, problem_type="custom")
        assert result["energy"] <= e_init + 1e-9, (
            f"x_init={x_init}: refinement made it worse, "
            f"{e_init} -> {result['energy']}"
        )


def test_manifold_solve_on_the_instance_that_exposed_it():
    """The two tests above pass at N=6 even on the broken code.

    Measured: at N=6, 1-opt reaches a local optimum where no admissible
    x[i] != x[j] swap had a (wrongly computed) delta below the threshold, so
    the 2-opt block never fired and the accumulator never drifted. The bug
    needed a larger instance to show. This is that instance, verbatim: the
    n=10 seed-42 QUBO, started from the assignment OmegaSolver's Phase 2
    actually produced (which is the brute-forced global optimum).

    Keeping the N=6 sweeps as well is deliberate -- they cover every starting
    assignment, this one covers the case known to fire.
    """
    from core.manifold_geometric_optimizer import embed_and_solve
    from experiments.alo_calibration.run_all_solvers import generate_random_qubo

    n = 10
    Q = generate_random_qubo(n, seed=42)
    x_init = [1, 1, 1, 0, 0, 1, 1, 1, 1, 1]
    e_init = compute_energy(Q, x_init, n)
    assert e_init == pytest.approx(-16.540581, abs=1e-6), (
        "the recorded Phase 2 output no longer has its recorded energy"
    )

    result = embed_and_solve(Q, x_init, n, problem_type="custom")
    e_real = compute_energy(Q, result["solution"], n)
    assert result["energy"] == pytest.approx(e_real, abs=1e-9), (
        f"reported {result['energy']} but x^T Q x = {e_real} "
        f"(pre-fix: reported -30.023327 for an x worth -13.432472)"
    )
    assert result["energy"] <= e_init + 1e-9, (
        f"refinement degraded the global optimum: {e_init} -> "
        f"{result['energy']}"
    )


def test_no_solver_can_report_below_the_brute_forced_optimum():
    """The arena invariant the bug violated, stated as a bound.

    n=10, seed 42 -- the exact instance on which four solvers reported
    -30.023327 while the true optimum over all 2^10 assignments is
    -16.540581.
    """
    from experiments.alo_calibration.run_all_solvers import (
        SOLVERS, generate_random_qubo, edges_from_qubo,
    )

    n = 10
    Q = generate_random_qubo(n, seed=42)
    edges = edges_from_qubo(Q, n)
    true_opt = min(
        compute_energy(Q, list(b), n)
        for b in itertools.product((0, 1), repeat=n)
    )
    assert true_opt == pytest.approx(-16.540581, abs=1e-6)

    for name, fn in SOLVERS:
        result = fn(Q, n, edges)
        assert result["energy"] >= true_opt - 1e-6, (
            f"{name} reports E={result['energy']}, below the brute-forced "
            f"optimum {true_opt} -- no assignment achieves that (ISS-071)"
        )
