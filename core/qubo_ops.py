"""QUBO Common Operations — Shared utilities for QUBO solvers.

MEDIUM-04+05 fix: deduplicates _compute_energy and _flip_delta that were
previously copy-pasted across qubo_solver.py and manifold_geometric_optimizer.py.

All functions are pure (no side effects, no class state) and operate on
plain Python lists for maximum portability.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import random as _random_module
from typing import Dict, List, Tuple, Union


class _SparseRow:
    """Proxy for SparseQMatrix[i], giving Q[i][j] access matching the dense
    List[List[float]] semantics compute_energy/flip_delta/swap_delta/
    ils_refine already use -- lets a SparseQMatrix substitute for a dense
    Q anywhere those functions expect Q[i][j]."""
    __slots__ = ("_matrix", "_i")

    def __init__(self, matrix: "SparseQMatrix", i: int):
        self._matrix = matrix
        self._i = i

    def __getitem__(self, j: int) -> float:
        if j == self._i:
            return self._matrix.diag[self._i]
        return self._matrix.adj[self._i].get(j, 0.0)


class SparseQMatrix:
    """Sparse (dict-of-dicts adjacency) QUBO cost matrix.

    2026-08-12 (ROADMAP: fix the real hang in _ils_refine on large sparse
    problems -- test_qubo_integration.py::test_large_problem_routes_to_
    hyperbolic). Real-world QUBO problems routed to "large"/hyperbolic
    (graph-based formulations: MIS, Max-Cut, TSP) are naturally sparse --
    most variable pairs never interact. Storing only nonzero entries lets
    flip_delta/swap_delta/compute_energy iterate over a variable's actual
    neighbors (O(degree(i))) instead of scanning all n indices (O(n)),
    which is what made ils_refine's repeated 1-opt passes impractically
    slow on large sparse instances with the dense List[List[float]] path.

    diag[i] holds Q[i][i]; adj[i] is a dict {j: value} of nonzero
    off-diagonal entries in row i. Q[i][j] access (via _SparseRow) keeps
    this a drop-in substitute for the dense representation wherever
    existing code indexes Q[i][j] directly.
    """

    __slots__ = ("n", "diag", "adj", "_nnz")

    def __init__(self, n: int):
        self.n = n
        self.diag: List[float] = [0.0] * n
        self.adj: List[Dict[int, float]] = [dict() for _ in range(n)]
        self._nnz = 0

    @classmethod
    def from_dense(cls, Q: List[List[float]], n: int) -> "SparseQMatrix":
        """Convert a dense n×n matrix to sparse, keeping only nonzero entries."""
        sq = cls(n)
        for i in range(n):
            sq.diag[i] = Q[i][i]
            row = Q[i]
            adj_i = sq.adj[i]
            for j in range(n):
                if j != i and row[j] != 0.0:
                    adj_i[j] = row[j]
                    sq._nnz += 1
        return sq

    def to_dense(self) -> List[List[float]]:
        """Convert back to a dense n×n matrix (lossless roundtrip)."""
        Q = [[0.0] * self.n for _ in range(self.n)]
        for i in range(self.n):
            Q[i][i] = self.diag[i]
            for j, v in self.adj[i].items():
                Q[i][j] = v
        return Q

    def add(self, i: int, j: int, value: float) -> None:
        """Accumulate value into Q[i][j] (single direction -- call twice
        for a symmetric edge, matching how callers already build symmetric
        dense matrices two entries at a time)."""
        if i == j:
            self.diag[i] += value
            return
        row = self.adj[i]
        if j in row:
            new_val = row[j] + value
            if new_val == 0.0:
                del row[j]
                self._nnz -= 1
            else:
                row[j] = new_val
        elif value != 0.0:
            row[j] = value
            self._nnz += 1

    def set(self, i: int, j: int, value: float) -> None:
        """Set Q[i][j] to an exact value. Setting 0.0 removes the entry
        from the sparse adjacency (keeps nnz/sparsity() honest)."""
        if i == j:
            self.diag[i] = value
            return
        row = self.adj[i]
        had = j in row
        if value == 0.0:
            if had:
                del row[j]
                self._nnz -= 1
        else:
            if not had:
                self._nnz += 1
            row[j] = value

    def degree(self, i: int) -> int:
        """Number of nonzero off-diagonal neighbors of variable i."""
        return len(self.adj[i])

    def sparsity(self) -> float:
        """Fraction of off-diagonal entries that are zero, in [0, 1]."""
        total = self.n * (self.n - 1)
        if total == 0:
            return 1.0
        return 1.0 - self._nnz / total

    @property
    def nnz(self) -> int:
        """Count of nonzero off-diagonal entries."""
        return self._nnz

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, i: int) -> _SparseRow:
        return _SparseRow(self, i)


_QMatrix = Union[List[List[float]], SparseQMatrix]


def compute_energy(Q: _QMatrix, x: List[int], n: int) -> float:
    """
    Compute QUBO energy: f(x) = x^T Q x = Σ_i Σ_j Q_ij x_i x_j.

    O(n²) dense — skips inactive (x[i]=0) variables for efficiency.
    O(active_i × degree(i)) when Q is a SparseQMatrix.

    Args:
        Q: n×n cost matrix (dense List[List[float]] or SparseQMatrix).
        x: Binary assignment vector (x[i] ∈ {0, 1}).
        n: Number of variables.

    Returns:
        Energy value (float).
    """
    if isinstance(Q, SparseQMatrix):
        # Bit-exact with the dense path below: floating-point addition is
        # NOT associative, so this must visit terms in the exact same
        # ascending-j order dense's `for j in range(n)` sweep would (the
        # diagonal falls at position j==i in that sweep, not before or
        # after all off-diagonal terms). Skipping exact-zero terms is safe
        # (0.0 + x == x always in IEEE754) -- skipping is the only
        # optimization applied, never reordering or subtotal-grouping.
        energy = 0.0
        for i in range(n):
            if x[i] == 0:
                continue
            row = Q.adj[i]
            diag_added = False
            for j in sorted(row.keys()):
                if not diag_added and j > i:
                    energy += Q.diag[i]
                    diag_added = True
                if x[j]:
                    energy += row[j]
            if not diag_added:
                energy += Q.diag[i]
        return energy

    energy = 0.0
    for i in range(n):
        if x[i] == 0:
            continue
        for j in range(n):
            if x[j] == 0:
                continue
            energy += Q[i][j]
    return energy


def flip_delta(Q: _QMatrix, x: List[int], n: int, idx: int) -> float:
    """
    Compute ΔE for flipping x[idx] (0→1 or 1→0).

    Uses sign-based formulation (no branching on x[idx]):
        sign = +1 if flipping 0→1, -1 if flipping 1→0
        ΔE = sign * (Q[idx][idx] + Σ_{j≠idx, x[j]=1} (Q[idx][j] + Q[j][idx]))

    O(n) dense — single row/column scan.
    O(degree(idx)) when Q is a SparseQMatrix -- the actual fix for
    ils_refine's hang on large sparse problems (see SparseQMatrix docstring).

    Args:
        Q: n×n cost matrix (dense List[List[float]] or SparseQMatrix).
        x: Current binary assignment.
        n: Number of variables.
        idx: Index of variable to flip.

    Returns:
        Energy change ΔE (negative = improving flip).
    """
    sign = 1 - 2 * x[idx]  # +1 if 0→1, -1 if 1→0

    if isinstance(Q, SparseQMatrix):
        # Same bit-exactness reasoning as compute_energy: dense seeds delta
        # with the diagonal term (not a += from 0), then sweeps j ascending
        # -- replicate that exactly, only skipping exact-zero terms.
        delta = Q.diag[idx] * sign
        for j in sorted(Q.adj[idx].keys()):
            if x[j]:
                delta += (Q.adj[idx][j] + Q.adj[j].get(idx, 0.0)) * sign
        return delta

    delta = Q[idx][idx] * sign
    for j in range(n):
        if j != idx and x[j]:
            delta += (Q[idx][j] + Q[j][idx]) * sign
    return delta


def swap_delta(Q: _QMatrix, x: List[int], n: int,
               i: int, j: int) -> float:
    """
    Compute ΔE for simultaneously flipping x[i] and x[j].

    O(n) dense — scan interactions of both variables.
    O(degree(i) + degree(j)) when Q is a SparseQMatrix.

    Args:
        Q: n×n cost matrix (dense List[List[float]] or SparseQMatrix).
        x: Current binary assignment.
        n: Number of variables.
        i, j: Indices of variables to flip.

    Returns:
        Energy change ΔE (negative = improving swap).
    """
    si = 1 - 2 * x[i]  # +1 if i: 0→1, -1 if i: 1→0
    sj = 1 - 2 * x[j]  # +1 if j: 0→1, -1 if j: 1→0

    if isinstance(Q, SparseQMatrix):
        # Same bit-exactness reasoning: di/dj each seeded with their own
        # diagonal (not += from 0), then swept in ascending-k order,
        # matching dense's independent accumulation of di and dj.
        di = Q.diag[i] * si
        for k in sorted(Q.adj[i].keys()):
            if k != j and x[k]:
                di += (Q.adj[i][k] + Q.adj[k].get(i, 0.0)) * si
        dj = Q.diag[j] * sj
        for k in sorted(Q.adj[j].keys()):
            if k != i and x[k]:
                dj += (Q.adj[j][k] + Q.adj[k].get(j, 0.0)) * sj
        interaction = (Q.adj[i].get(j, 0.0) + Q.adj[j].get(i, 0.0)) * (1 - x[i] - x[j])
        return di + dj + interaction

    di = Q[i][i] * si
    dj = Q[j][j] * sj

    for k in range(n):
        if k != i and k != j and x[k]:
            di += (Q[i][k] + Q[k][i]) * si
            dj += (Q[j][k] + Q[k][j]) * sj

    interaction = (Q[i][j] + Q[j][i]) * (1 - x[i] - x[j])

    return di + dj + interaction


def ils_refine(
    Q: _QMatrix,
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
