"""
Tests for SparseQMatrix — Tier 2 Scaling verification.

Guarantees:
  I1 (energy): Bitwise identity between dense and sparse compute_energy.
  I3 (determinism): Fixed seed → identical ILS results.
  I4 (equality): SparseQMatrix supports Q[i][j] access for all solvers.

Author: A.B.S.O.L.U.T.E. Pipeline Protocol — Step 4 (Tests)
"""

import random
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.qubo_ops import (
    SparseQMatrix,
    compute_energy,
    flip_delta,
    swap_delta,
    ils_refine,
)


# ═══════════════════════════════════════════════════════════════════════════════
# FIXTURES
# ═══════════════════════════════════════════════════════════════════════════════


def _make_symmetric_dense(n: int, density: float, seed: int):
    """Create a random symmetric dense Q matrix with given sparsity."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            if rng.random() < density:
                val = rng.uniform(-1.0, 1.0)
                Q[i][j] = val
                Q[j][i] = val
    return Q


def _make_mis_pair(n: int, density: float, seed: int):
    """Create a MIS QUBO as both dense and sparse for comparison."""
    rng = random.Random(seed)
    Q_dense = [[0.0] * n for _ in range(n)]
    Q_sparse = SparseQMatrix(n)
    edges = []

    for i in range(n):
        Q_dense[i][i] = -1.0
        Q_sparse.diag[i] = -1.0

    P = 2.0
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                edges.append((i, j))
                Q_dense[i][j] = P
                Q_dense[j][i] = P
                Q_sparse.add(i, j, P)
                Q_sparse.add(j, i, P)

    return Q_dense, Q_sparse, edges


# ═══════════════════════════════════════════════════════════════════════════════
# TEST: BITWISE IDENTITY (I1 + I3)
# ═══════════════════════════════════════════════════════════════════════════════


class TestBitwiseIdentity:
    """Verify that sparse and dense paths produce EXACTLY the same results."""

    @pytest.mark.parametrize("n,density,seed", [
        (20, 0.3, 42),
        (50, 0.1, 99),
        (100, 0.05, 2026),
        (120, 0.05, 7),  # matches QOBLIB MIS n=120
    ])
    def test_compute_energy_exact(self, n, density, seed):
        """compute_energy must be bitwise identical for dense vs sparse."""
        Q_dense = _make_symmetric_dense(n, density, seed)
        Q_sparse = SparseQMatrix.from_dense(Q_dense, n)

        rng = random.Random(seed + 1000)
        for _ in range(5):
            x = [rng.randint(0, 1) for _ in range(n)]
            e_dense = compute_energy(Q_dense, x, n)
            e_sparse = compute_energy(Q_sparse, x, n)
            assert e_dense == e_sparse, (
                f"Energy mismatch: dense={e_dense!r}, sparse={e_sparse!r}, "
                f"diff={abs(e_dense - e_sparse):.2e}"
            )

    @pytest.mark.parametrize("n,density,seed", [
        (20, 0.3, 42),
        (50, 0.1, 99),
        (100, 0.05, 2026),
    ])
    def test_flip_delta_exact(self, n, density, seed):
        """flip_delta must be bitwise identical for ALL variables."""
        Q_dense = _make_symmetric_dense(n, density, seed)
        Q_sparse = SparseQMatrix.from_dense(Q_dense, n)
        x = [random.Random(seed).randint(0, 1) for _ in range(n)]

        for idx in range(n):
            d_dense = flip_delta(Q_dense, x, n, idx)
            d_sparse = flip_delta(Q_sparse, x, n, idx)
            assert d_dense == d_sparse, (
                f"flip_delta mismatch at idx={idx}: "
                f"dense={d_dense!r}, sparse={d_sparse!r}"
            )

    @pytest.mark.parametrize("n,density,seed", [
        (20, 0.3, 42),
        (50, 0.1, 99),
    ])
    def test_swap_delta_exact(self, n, density, seed):
        """swap_delta must be bitwise identical for all pairs."""
        Q_dense = _make_symmetric_dense(n, density, seed)
        Q_sparse = SparseQMatrix.from_dense(Q_dense, n)
        x = [random.Random(seed).randint(0, 1) for _ in range(n)]

        for i in range(min(n, 30)):
            for j in range(i + 1, min(n, 30)):
                sd_dense = swap_delta(Q_dense, x, n, i, j)
                sd_sparse = swap_delta(Q_sparse, x, n, i, j)
                assert sd_dense == sd_sparse, (
                    f"swap_delta mismatch at ({i},{j}): "
                    f"dense={sd_dense!r}, sparse={sd_sparse!r}"
                )

    @pytest.mark.parametrize("n,density,seed", [
        (20, 0.3, 42),
        (50, 0.1, 99),
        (100, 0.05, 2026),
    ])
    def test_ils_refine_exact(self, n, density, seed):
        """ILS must produce identical energy and solution."""
        Q_dense = _make_symmetric_dense(n, density, seed)
        Q_sparse = SparseQMatrix.from_dense(Q_dense, n)
        x = [random.Random(seed).randint(0, 1) for _ in range(n)]

        xd, ed = ils_refine(Q_dense, x[:], n, max_rounds=5, seed=42)
        xs, es = ils_refine(Q_sparse, x[:], n, max_rounds=5, seed=42)

        assert ed == es, f"ILS energy mismatch: dense={ed!r}, sparse={es!r}"
        assert xd == xs, "ILS solution mismatch"


# ═══════════════════════════════════════════════════════════════════════════════
# TEST: SPARSE MATRIX OPERATIONS
# ═══════════════════════════════════════════════════════════════════════════════


class TestSparseQMatrixOps:
    """Test SparseQMatrix construction, access, and conversion."""

    def test_from_dense_roundtrip(self):
        """from_dense -> to_dense must be lossless."""
        n = 30
        Q_dense = _make_symmetric_dense(n, 0.2, seed=123)
        Q_sparse = SparseQMatrix.from_dense(Q_dense, n)
        Q_back = Q_sparse.to_dense()

        for i in range(n):
            for j in range(n):
                assert Q_dense[i][j] == Q_back[i][j], (
                    f"Roundtrip mismatch at ({i},{j}): "
                    f"{Q_dense[i][j]} != {Q_back[i][j]}"
                )

    def test_getitem_backward_compat(self):
        """Q[i][j] access via _SparseRow must match dense."""
        n = 20
        Q_dense = _make_symmetric_dense(n, 0.3, seed=77)
        Q_sparse = SparseQMatrix.from_dense(Q_dense, n)

        for i in range(n):
            for j in range(n):
                assert Q_sparse[i][j] == Q_dense[i][j], (
                    f"Q[{i}][{j}]: sparse={Q_sparse[i][j]}, dense={Q_dense[i][j]}"
                )

    def test_add_symmetric(self):
        """add() accumulates correctly."""
        Q = SparseQMatrix(5)
        Q.add(0, 1, 1.5)
        Q.add(0, 1, 0.5)
        assert Q[0][1] == 2.0
        assert Q.nnz == 1

    def test_set_removes_zero(self):
        """set(i, j, 0.0) removes entry from adjacency."""
        Q = SparseQMatrix(5)
        Q.set(1, 2, 3.0)
        assert Q.nnz == 1
        Q.set(1, 2, 0.0)
        assert Q.nnz == 0
        assert Q[1][2] == 0.0

    def test_degree_and_sparsity(self):
        """degree() and sparsity() compute correct values."""
        Q = SparseQMatrix(4)
        # Node 0 connected to 1, 2
        Q.set(0, 1, 1.0)
        Q.set(0, 2, 1.0)
        Q.set(1, 0, 1.0)
        Q.set(2, 0, 1.0)
        assert Q.degree(0) == 2
        assert Q.degree(1) == 1
        assert Q.degree(3) == 0
        # 4 non-zero off-diag out of 4*3=12 total
        assert abs(Q.sparsity() - (1 - 4 / 12)) < 1e-10

    def test_len(self):
        """__len__ returns n."""
        Q = SparseQMatrix(100)
        assert len(Q) == 100


# ═══════════════════════════════════════════════════════════════════════════════
# TEST: MIS-SPECIFIC (matching existing benchmark)
# ═══════════════════════════════════════════════════════════════════════════════


class TestMISSparseVsDense:
    """Verify MIS problem gives identical results in sparse vs dense format."""

    def test_mis_120_energy_identity(self):
        """MIS n=120 (QOBLIB standard): sparse energy == dense energy."""
        Q_dense, Q_sparse, edges = _make_mis_pair(120, 0.05, seed=2026)
        n = 120
        rng = random.Random(999)
        x = [rng.randint(0, 1) for _ in range(n)]

        e_d = compute_energy(Q_dense, x, n)
        e_s = compute_energy(Q_sparse, x, n)
        assert e_d == e_s

    def test_mis_120_flip_delta_identity(self):
        """MIS n=120: all flip_delta values identical."""
        Q_dense, Q_sparse, _ = _make_mis_pair(120, 0.05, seed=2026)
        n = 120
        x = [random.Random(42).randint(0, 1) for _ in range(n)]

        for idx in range(n):
            assert flip_delta(Q_dense, x, n, idx) == flip_delta(Q_sparse, x, n, idx)

    def test_mis_1000_sparse_construction(self):
        """MIS n=1000 sparse: verify structure is correct."""
        from experiments.alo_calibration.qoblib_2026_benchmark import generate_mis_sparse
        Q, n, edges = generate_mis_sparse(1000, 0.03, seed=2026)

        assert n == 1000
        assert Q.n == 1000
        # Diagonal all -1.0
        for i in range(n):
            assert Q.diag[i] == -1.0
        # All off-diagonal are 2.0 (penalty)
        for i in range(n):
            for j, val in Q.adj[i].items():
                assert val == 2.0, f"adj[{i}][{j}] = {val}, expected 2.0"
        # Edge count matches adj nnz
        assert Q.nnz == len(edges) * 2  # each edge stored both ways
        # Sparsity should be high
        assert Q.sparsity() > 0.9
        # Expected ~15000 edges for G(1000, 0.03)
        assert 10000 < len(edges) < 20000


# ═══════════════════════════════════════════════════════════════════════════════
# TEST: EDGES_FROM_QUBO SPARSE SUPPORT
# ═══════════════════════════════════════════════════════════════════════════════


class TestEdgesFromQubo:
    """Verify edges_from_qubo works with SparseQMatrix."""

    def test_edges_from_sparse_matches_dense(self):
        """edges_from_qubo must return same edges for dense and sparse."""
        from experiments.alo_calibration.run_all_solvers import edges_from_qubo

        n = 50
        Q_dense = _make_symmetric_dense(n, 0.15, seed=55)
        Q_sparse = SparseQMatrix.from_dense(Q_dense, n)

        edges_d = edges_from_qubo(Q_dense, n)
        edges_s = edges_from_qubo(Q_sparse, n)

        # Sort for comparison (dict order should match, but be safe)
        edges_d_sorted = sorted(edges_d)
        edges_s_sorted = sorted(edges_s)

        assert len(edges_d_sorted) == len(edges_s_sorted), (
            f"Edge count mismatch: dense={len(edges_d)}, sparse={len(edges_s)}"
        )
        for ed, es in zip(edges_d_sorted, edges_s_sorted):
            assert ed == es, f"Edge mismatch: {ed} vs {es}"
