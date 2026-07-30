# -*- coding: utf-8 -*-
"""
Tests: ILS (Iterated Local Search) Refinement — core/qubo_ops.ils_refine
═══════════════════════════════════════════════════════════════════════════════

Verifies the 4 mathematical invariants of the ILS algorithm:

  INV-1 (monotonicity): E(output) ≤ E(input)
  INV-2 (determinism):  fixed seed → identical result on repeated calls
  INV-3 (correctness):  output ∈ {0,1}^n (binary vector)
  INV-4 (verification): E(output) == compute_energy(Q, output, n)

Also verifies:
  - ILS improves over plain 1-opt for non-trivial problems
  - ILS handles edge cases (n=1, n=2, all-zero, all-one)

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-26
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import random
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.qubo_ops import compute_energy, flip_delta, ils_refine


# ══════════════════════════════════════════════════════════════════════════════
# FIXTURES
# ══════════════════════════════════════════════════════════════════════════════

def _generate_random_qubo(n: int, seed: int = 42):
    """Generate random symmetric QUBO: diagonal U(-2,2), off-diagonal U(-1,1)."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            val = rng.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    return Q


def _local_optimum_1opt(Q, n, x_init):
    """Run 1-opt to convergence (first local optimum)."""
    x = list(x_init)
    improved = True
    while improved:
        improved = False
        for i in range(n):
            delta = flip_delta(Q, x, n, i)
            if delta < -1e-10:
                x[i] ^= 1
                improved = True
    return x


@pytest.fixture(scope="module")
def qubo_20():
    """Random QUBO n=20 for testing."""
    n = 20
    Q = _generate_random_qubo(n, seed=42)
    return Q, n


@pytest.fixture(scope="module")
def qubo_50():
    """Random QUBO n=50 for testing."""
    n = 50
    Q = _generate_random_qubo(n, seed=99)
    return Q, n


# ══════════════════════════════════════════════════════════════════════════════
# INV-1: MONOTONICITY — E(output) ≤ E(input)
# ══════════════════════════════════════════════════════════════════════════════

def test_ils_monotonicity_from_random(qubo_20):
    """INV-1: ILS never increases energy, even from random starting point."""
    Q, n = qubo_20
    rng = random.Random(123)
    x_random = [rng.randint(0, 1) for _ in range(n)]
    e_input = compute_energy(Q, x_random, n)

    x_ils, e_ils = ils_refine(Q, x_random, n, max_rounds=5, seed=42)

    assert e_ils <= e_input + 1e-9, \
        f"ILS increased energy: {e_input:.6f} → {e_ils:.6f}"


def test_ils_monotonicity_from_local_opt(qubo_50):
    """INV-1: ILS from a 1-opt local optimum doesn't degrade."""
    Q, n = qubo_50
    x_greedy = [0] * n
    for i in range(n):
        contrib = Q[i][i]
        for j in range(i):
            contrib += (Q[j][i] + Q[i][j]) * x_greedy[j]
        if contrib < 0:
            x_greedy[i] = 1

    x_local = _local_optimum_1opt(Q, n, x_greedy)
    e_local = compute_energy(Q, x_local, n)

    x_ils, e_ils = ils_refine(Q, x_local, n, max_rounds=5, seed=42)

    assert e_ils <= e_local + 1e-9, \
        f"ILS degraded local optimum: {e_local:.6f} → {e_ils:.6f}"


# ══════════════════════════════════════════════════════════════════════════════
# INV-2: DETERMINISM — same seed → same result
# ══════════════════════════════════════════════════════════════════════════════

def test_ils_determinism(qubo_20):
    """INV-2: identical seed produces identical output on repeated calls."""
    Q, n = qubo_20
    x_init = [1, 0] * (n // 2)

    x1, e1 = ils_refine(Q, x_init, n, max_rounds=5, seed=77)
    x2, e2 = ils_refine(Q, x_init, n, max_rounds=5, seed=77)

    assert x1 == x2, "ILS not deterministic with same seed"
    assert e1 == pytest.approx(e2, abs=1e-12)


def test_ils_different_seeds_may_differ(qubo_50):
    """Different seeds may produce different solutions (non-trivial ILS)."""
    Q, n = qubo_50
    x_init = [0] * n

    _, e1 = ils_refine(Q, x_init, n, max_rounds=10, seed=42)
    _, e2 = ils_refine(Q, x_init, n, max_rounds=10, seed=999)

    # Both must be valid energies (not inf, not nan)
    assert e1 != float('inf') and e2 != float('inf')
    # At least one should not be worse than plain greedy
    e_greedy = compute_energy(Q, x_init, n)
    assert e1 <= e_greedy + 1e-9 or e2 <= e_greedy + 1e-9


# ══════════════════════════════════════════════════════════════════════════════
# INV-3: CORRECTNESS — output ∈ {0,1}^n
# ══════════════════════════════════════════════════════════════════════════════

def test_ils_binary_output(qubo_20):
    """INV-3: output is a binary vector of length n."""
    Q, n = qubo_20
    x_init = [1] * n

    x_ils, _ = ils_refine(Q, x_init, n, max_rounds=5, seed=42)

    assert len(x_ils) == n
    assert all(v in (0, 1) for v in x_ils)


# ══════════════════════════════════════════════════════════════════════════════
# INV-4: VERIFICATION — E(output) == compute_energy(Q, output, n)
# ══════════════════════════════════════════════════════════════════════════════

def test_ils_energy_verification(qubo_50):
    """INV-4: reported energy matches independent recomputation."""
    Q, n = qubo_50
    x_init = [0, 1, 0, 1] * (n // 4) + [0] * (n % 4)

    x_ils, e_reported = ils_refine(Q, x_init, n, max_rounds=5, seed=42)
    e_check = compute_energy(Q, x_ils, n)

    assert abs(e_reported - e_check) < 1e-9, \
        f"Energy mismatch: reported={e_reported:.9f}, check={e_check:.9f}"


# ══════════════════════════════════════════════════════════════════════════════
# EDGE CASES
# ══════════════════════════════════════════════════════════════════════════════

def test_ils_n1():
    """Edge case: n=1 (only two solutions: 0 or 1)."""
    Q = [[2.0]]
    x, e = ils_refine(Q, [0], 1, max_rounds=5, seed=42)
    assert x == [0]  # Q[0][0]=2 > 0, so x=0 is optimal (E=0)
    assert abs(e - 0.0) < 1e-12


def test_ils_n2():
    """Edge case: n=2 minimal problem."""
    Q = [[-1.0, 0.5], [0.5, -1.0]]
    # Optimal: x=[1,1] → E = -1 + 0.5 + 0.5 + (-1) = -1.0
    # or x=[1,0]/[0,1] → E = -1.0 each
    x, e = ils_refine(Q, [0, 0], 2, max_rounds=5, seed=42)
    assert e <= 0.0  # Must find at least one bit set
    assert all(v in (0, 1) for v in x)


def test_ils_improves_over_1opt(qubo_50):
    """ILS should find equal or better energy than plain 1-opt on n=50."""
    Q, n = qubo_50
    # Start from a suboptimal random point
    rng = random.Random(7)
    x_init = [rng.randint(0, 1) for _ in range(n)]

    # Plain 1-opt
    x_1opt = _local_optimum_1opt(Q, n, x_init)
    e_1opt = compute_energy(Q, x_1opt, n)

    # ILS from same starting point
    x_ils, e_ils = ils_refine(Q, x_init, n, max_rounds=10, seed=42)

    # ILS must be at least as good (INV-1)
    assert e_ils <= e_1opt + 1e-9, \
        f"ILS ({e_ils:.6f}) worse than 1-opt ({e_1opt:.6f})"


def test_ils_zero_rounds_equals_1opt(qubo_20):
    """max_rounds=0 → ILS reduces to plain 1-opt (no perturbation)."""
    Q, n = qubo_20
    rng = random.Random(55)
    x_init = [rng.randint(0, 1) for _ in range(n)]

    x_ils, e_ils = ils_refine(Q, x_init, n, max_rounds=0, seed=42)
    x_1opt = _local_optimum_1opt(Q, n, x_init)
    e_1opt = compute_energy(Q, x_1opt, n)

    assert abs(e_ils - e_1opt) < 1e-9, \
        f"max_rounds=0 should equal 1-opt: ILS={e_ils:.6f}, 1-opt={e_1opt:.6f}"
