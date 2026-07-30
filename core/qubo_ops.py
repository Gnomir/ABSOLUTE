"""QUBO Common Operations — Shared utilities for QUBO solvers.

MEDIUM-04+05 fix: deduplicates _compute_energy and _flip_delta that were
previously copy-pasted across qubo_solver.py and manifold_geometric_optimizer.py.

All functions are pure (no side effects, no class state) and operate on
plain Python lists for maximum portability.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import random as _random_module
from typing import List, Tuple


def compute_energy(Q: List[List[float]], x: List[int], n: int) -> float:
    """
    Compute QUBO energy: f(x) = x^T Q x = Σ_i Σ_j Q_ij x_i x_j.

    O(n²) — skips inactive (x[i]=0) variables for efficiency.

    Args:
        Q: n×n cost matrix.
        x: Binary assignment vector (x[i] ∈ {0, 1}).
        n: Number of variables.

    Returns:
        Energy value (float).
    """
    energy = 0.0
    for i in range(n):
        if x[i] == 0:
            continue
        for j in range(n):
            if x[j] == 0:
                continue
            energy += Q[i][j]
    return energy


def flip_delta(Q: List[List[float]], x: List[int], n: int, idx: int) -> float:
    """
    Compute ΔE for flipping x[idx] (0→1 or 1→0).

    Uses sign-based formulation (no branching on x[idx]):
        sign = +1 if flipping 0→1, -1 if flipping 1→0
        ΔE = sign * (Q[idx][idx] + Σ_{j≠idx, x[j]=1} (Q[idx][j] + Q[j][idx]))

    O(n) — single row/column scan.

    Args:
        Q: n×n cost matrix.
        x: Current binary assignment.
        n: Number of variables.
        idx: Index of variable to flip.

    Returns:
        Energy change ΔE (negative = improving flip).
    """
    sign = 1 - 2 * x[idx]  # +1 if 0→1, -1 if 1→0
    delta = Q[idx][idx] * sign
    for j in range(n):
        if j != idx and x[j]:
            delta += (Q[idx][j] + Q[j][idx]) * sign
    return delta


def swap_delta(Q: List[List[float]], x: List[int], n: int,
               i: int, j: int) -> float:
    """
    Compute ΔE for simultaneously flipping x[i] and x[j].

    O(n) — scan interactions of both variables.

    Args:
        Q: n×n cost matrix.
        x: Current binary assignment.
        n: Number of variables.
        i, j: Indices of variables to flip.

    Returns:
        Energy change ΔE (negative = improving swap).
    """
    si = 1 - 2 * x[i]  # +1 if i: 0→1, -1 if i: 1→0
    sj = 1 - 2 * x[j]  # +1 if j: 0→1, -1 if j: 1→0

    di = Q[i][i] * si
    dj = Q[j][j] * sj

    for k in range(n):
        if k != i and k != j and x[k]:
            di += (Q[i][k] + Q[k][i]) * si
            dj += (Q[j][k] + Q[k][j]) * sj

    interaction = (Q[i][j] + Q[j][i]) * (1 - x[i] - x[j])

    return di + dj + interaction


def ils_refine(
    Q: List[List[float]],
    x: List[int],
    n: int,
    max_rounds: int = 5,
    seed: int = 42,
    flip_threshold: float = 1e-10,
) -> Tuple[List[int], float]:
    """
    Iterated Local Search (ILS) — escape local optima via perturbation-restart.

    Algorithm:
        1. Run 1-opt to local optimum from x
        2. Perturb: flip k = max(2, ⌈n/10⌉) random bits (seeded RNG)
        3. Re-run 1-opt from perturbed solution
        4. Accept only if strictly better energy
        5. Repeat for max_rounds

    Mathematical invariants:
        INV-1 (monotonicity): E(output) ≤ E(input)
        INV-2 (determinism): fixed seed → identical result
        INV-3 (correctness): output ∈ {0,1}^n
        INV-4 (verification): E(output) == compute_energy(Q, output, n)

    Complexity: O(max_rounds × n × fine_passes) where fine_passes ≤ n.

    Args:
        Q: n×n QUBO cost matrix.
        x: Initial binary solution (already at local optimum or not).
        n: Number of variables.
        max_rounds: Maximum perturbation-restart rounds (default 5).
        seed: RNG seed for deterministic perturbation.
        flip_threshold: Minimum |ΔE| to accept a flip.

    Returns:
        Tuple of (best_solution, best_energy).
    """
    rng = _random_module.Random(seed)

    # Phase A: initial 1-opt to ensure we start at a local optimum
    best_x = list(x)
    best_energy = compute_energy(Q, best_x, n)

    improved = True
    while improved:
        improved = False
        for i in range(n):
            delta = flip_delta(Q, best_x, n, i)
            if delta < -flip_threshold:
                best_x[i] ^= 1
                best_energy += delta
                improved = True

    # Phase B: perturbation-restart rounds
    k = max(2, (n + 9) // 10)  # ⌈n/10⌉, at least 2 bits

    for _round in range(max_rounds):
        # Perturb: flip k random bits
        x_perturbed = list(best_x)
        indices = rng.sample(range(n), min(k, n))
        for i in indices:
            x_perturbed[i] ^= 1

        # Local search from perturbed solution
        energy_p = compute_energy(Q, x_perturbed, n)
        improved_local = True
        while improved_local:
            improved_local = False
            for i in range(n):
                delta = flip_delta(Q, x_perturbed, n, i)
                if delta < -flip_threshold:
                    x_perturbed[i] ^= 1
                    energy_p += delta
                    improved_local = True

        # Accept only strict improvement (INV-1)
        if energy_p < best_energy - flip_threshold:
            best_x = x_perturbed
            best_energy = energy_p

    return best_x, best_energy
