# -*- coding: utf-8 -*-
"""
CSR QUBO Matrix — Manifold Core Direct Implementation

═══════════════════════════════════════════════════════════════════════════════
 INVENTION 2: TOPOLOGICAL MANIFOLD WITH CSR FORMAT
 From: "Нова Ера Обчислювальної Свободи" (Mironov M.V., March 2026)
═══════════════════════════════════════════════════════════════════════════════

This module implements the ManifoldArena structure from Invention 2:
- CSR (Compressed Sparse Row) format for QUBO matrices
- Crystallization via Morton key ordering: A' = P A P^T
- SpMV operator: y = A × x (state diffusion), O(V+E)
- Iterative Diff (PageRank): O(k × (V+E))

Key advantages over adjacency-list SparseQMatrix:
- Contiguous memory layout → cache-friendly (SIMD-vectorizable)
- Sorted col_indices → binary search, branch-free traversal
- Morton ordering → spatial locality for variable neighborhoods
- SpMV gradient: O(V+E) instead of O(n²)

Complexity:
    Push Node:      O(1)
    Crystallize:    O(V log V + E log d_max)
    Diffuse States: O(V + E)
    Iterative Diff: O(k × (V + E))

Mathematical Foundation:
    CSR Invariant: col_indices[row_ptrs[i]..row_ptrs[i+1]] sorted ascending
    Similarity Transform: A' = P A P^T (eigenvalues preserved)
    SpMV: y[i] = Σ_{j ∈ row(i)} edge_weights[j] × x[col_indices[j]]

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import math
import numpy as np
from typing import List, Optional, Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from core.qubo_ops import SparseQMatrix


# ═══════════════════════════════════════════════════════════════════════════════
# CSR QUBO MATRIX — Manifold Core Implementation
# ═══════════════════════════════════════════════════════════════════════════════


class CSRQMatrix:
    """Compressed Sparse Row QUBO Matrix — Invention 2 direct implementation.

    Structure from "Нова Ера Обчислювальної Свободи":
        row_ptrs:     np.ndarray[uint32, V+1]   — Row pointers
        col_indices:  np.ndarray[uint32, E]     — Column indices (SORTED per row!)
        edge_weights: np.ndarray[float64, E]    — Edge weights
        diag:         np.ndarray[float64, V]    — Diagonal Q[i][i]
        morton_keys:  np.ndarray[uint64, V]     — Morton keys for crystallization

    CSR Invariant:
        For any row i: col_indices[row_ptrs[i]..row_ptrs[i+1]] sorted ascending.

    Space Complexity: O(V + E) — exactly as proven in Theorem 2.4.
    """

    __slots__ = ('n', 'row_ptrs', 'col_indices', 'edge_weights', 'diag',
                 'morton_keys', '_crystallized', 'nnz')

    def __init__(self, n: int):
        """Initialize empty CSR matrix for n variables."""
        self.n = n
        self.row_ptrs = np.zeros(n + 1, dtype=np.uint32)
        self.col_indices = np.empty(0, dtype=np.uint32)
        self.edge_weights = np.empty(0, dtype=np.float64)
        self.diag = np.zeros(n, dtype=np.float64)
        self.morton_keys = np.zeros(n, dtype=np.uint64)
        self._crystallized = False
        self.nnz = 0

    # ── CONSTRUCTION ──────────────────────────────────────────────────────────

    @classmethod
    def from_dense(cls, Q: List[List[float]], n: int) -> 'CSRQMatrix':
        """Convert dense List[List[float]] to CSR format.

        Builds CSR with sorted col_indices per row (CSR invariant guaranteed).

        Complexity: O(n² + E log d_max) for construction + sorting.

        Args:
            Q: n×n QUBO cost matrix.
            n: Number of variables.

        Returns:
            CSRQMatrix with sorted col_indices.
        """
        csr = cls(n)

        # Pass 1: count non-zero off-diagonal entries per row
        row_counts = np.zeros(n, dtype=np.uint32)
        for i in range(n):
            csr.diag[i] = Q[i][i]
            for j in range(n):
                if j != i and Q[i][j] != 0.0:
                    row_counts[i] += 1

        # Build row_ptrs (prefix sum)
        csr.row_ptrs[0] = 0
        for i in range(n):
            csr.row_ptrs[i + 1] = csr.row_ptrs[i] + row_counts[i]

        total_nnz = int(csr.row_ptrs[n])
        csr.nnz = total_nnz
        csr.col_indices = np.empty(total_nnz, dtype=np.uint32)
        csr.edge_weights = np.empty(total_nnz, dtype=np.float64)

        # Pass 2: fill col_indices and edge_weights (already in ascending j order)
        pos = np.zeros(n, dtype=np.uint32)
        for i in range(n):
            offset = int(csr.row_ptrs[i])
            for j in range(n):
                if j != i and Q[i][j] != 0.0:
                    idx = offset + int(pos[i])
                    csr.col_indices[idx] = j
                    csr.edge_weights[idx] = Q[i][j]
                    pos[i] += 1

        # CSR invariant: col_indices within each row are sorted ascending
        # (guaranteed by j loop order 0..n-1, but verify with explicit sort)
        for i in range(n):
            start = int(csr.row_ptrs[i])
            end = int(csr.row_ptrs[i + 1])
            if end - start > 1:
                row_slice = slice(start, end)
                sort_idx = np.argsort(csr.col_indices[row_slice])
                csr.col_indices[row_slice] = csr.col_indices[row_slice][sort_idx]
                csr.edge_weights[row_slice] = csr.edge_weights[row_slice][sort_idx]

        # Compute Morton keys for crystallization
        csr._compute_morton_keys()

        return csr

    @classmethod
    def from_sparse(cls, sparse: 'SparseQMatrix') -> 'CSRQMatrix':
        """Convert SparseQMatrix (adjacency-list) to CSR format.

        Args:
            sparse: Existing SparseQMatrix instance.

        Returns:
            CSRQMatrix with identical structure.
        """
        n = sparse.n
        csr = cls(n)

        # Copy diagonals
        for i in range(n):
            csr.diag[i] = sparse.diag[i]

        # Count entries per row
        row_counts = np.zeros(n, dtype=np.uint32)
        for i in range(n):
            row_counts[i] = len(sparse.adj[i])

        # Build row_ptrs
        csr.row_ptrs[0] = 0
        for i in range(n):
            csr.row_ptrs[i + 1] = csr.row_ptrs[i] + row_counts[i]

        total_nnz = int(csr.row_ptrs[n])
        csr.nnz = total_nnz
        csr.col_indices = np.empty(total_nnz, dtype=np.uint32)
        csr.edge_weights = np.empty(total_nnz, dtype=np.float64)

        # Fill from adjacency lists (sorted insertion for CSR invariant)
        for i in range(n):
            start = int(csr.row_ptrs[i])
            # Sort by column index (CSR invariant)
            sorted_items = sorted(sparse.adj[i].items(), key=lambda kv: kv[0])
            for k, (j, val) in enumerate(sorted_items):
                csr.col_indices[start + k] = j
                csr.edge_weights[start + k] = val

        csr._compute_morton_keys()
        return csr

    # ── MORTON KEYS ───────────────────────────────────────────────────────────

    def _compute_morton_keys(self) -> None:
        """Compute Morton keys for each variable based on QUBO graph structure.

        Morton key encodes the variable's "position" in the interaction graph:
        - Bits interleave (degree, weighted_position) to create spatial locality.
        - Variables with similar neighborhoods get similar Morton keys.

        This enables crystallization to group interacting variables contiguously.
        """
        for i in range(self.n):
            start = int(self.row_ptrs[i])
            end = int(self.row_ptrs[i + 1])
            degree = end - start

            # Weighted center of neighbors
            if degree > 0:
                neighbor_sum = int(np.sum(self.col_indices[start:end]))
                weighted_pos = neighbor_sum // max(degree, 1)
            else:
                weighted_pos = i

            # Morton interleave: interleave bits of (degree, weighted_pos)
            self.morton_keys[i] = self._morton_interleave(
                min(degree, 0xFFFF), min(weighted_pos, 0xFFFF)
            )

    @staticmethod
    def _morton_interleave(x: int, y: int) -> int:
        """Interleave bits of two 16-bit integers into a 32-bit Morton code.

        Z-order curve encoding for spatial locality.
        """
        x = x & 0xFFFF
        y = y & 0xFFFF

        x = (x | (x << 8)) & 0x00FF00FF
        x = (x | (x << 4)) & 0x0F0F0F0F
        x = (x | (x << 2)) & 0x33333333
        x = (x | (x << 1)) & 0x55555555

        y = (y | (y << 8)) & 0x00FF00FF
        y = (y | (y << 4)) & 0x0F0F0F0F
        y = (y | (y << 2)) & 0x33333333
        y = (y | (y << 1)) & 0x55555555

        return x | (y << 1)

    # ── CRYSTALLIZATION ───────────────────────────────────────────────────────

    def crystallize(self) -> None:
        """Crystallize the matrix via Morton key ordering.

        Algorithm from Invention 2:
            1. Sort variables by Morton keys: O(V log V)
            2. Build inverse permutation: old_to_new[old] = new
            3. Remap col_indices: O(E)
            4. Restore CSR invariant (sort col_indices per row): O(E log d_max)

        Result: Similarity transform A' = P A P^T
            - Eigenvalues preserved: λ(A') = λ(A)
            - Cache lines load entire neighborhoods
            - Spatial locality for variable interactions

        Complexity: O(V log V + E log d_max)
        """
        if self._crystallized:
            return

        n = self.n

        # Step 1: Sort variables by Morton keys → permutation
        perm = np.argsort(self.morton_keys, kind='stable')  # old_idx → new position
        inv_perm = np.empty(n, dtype=np.uint32)  # old_to_new
        for new_idx in range(n):
            inv_perm[int(perm[new_idx])] = new_idx

        # Step 2: Reorder diagonal and morton_keys
        self.diag = self.diag[perm]
        self.morton_keys = self.morton_keys[perm]

        # Step 3: Rebuild CSR with permuted indices
        # Collect edges per new row
        new_rows = [[] for _ in range(n)]  # new_rows[new_i] = [(new_j, weight), ...]

        for old_i in range(n):
            new_i = int(inv_perm[old_i])
            start = int(self.row_ptrs[old_i])
            end = int(self.row_ptrs[old_i + 1])
            for k in range(start, end):
                old_j = int(self.col_indices[k])
                new_j = int(inv_perm[old_j])
                weight = self.edge_weights[k]
                new_rows[new_i].append((new_j, weight))

        # Step 4: Rebuild CSR arrays with sorted col_indices (CSR invariant)
        self.row_ptrs = np.zeros(n + 1, dtype=np.uint32)
        for i in range(n):
            new_rows[i].sort(key=lambda pair: pair[0])  # Sort by col index
            self.row_ptrs[i + 1] = self.row_ptrs[i] + len(new_rows[i])

        total_nnz = int(self.row_ptrs[n])
        self.col_indices = np.empty(total_nnz, dtype=np.uint32)
        self.edge_weights = np.empty(total_nnz, dtype=np.float64)

        for i in range(n):
            start = int(self.row_ptrs[i])
            for k, (j, w) in enumerate(new_rows[i]):
                self.col_indices[start + k] = j
                self.edge_weights[start + k] = w

        self._crystallized = True

    # ── SpMV OPERATOR ─────────────────────────────────────────────────────────

    def spmv(self, x):
        """SpMV: y = A × x — State diffusion from Invention 2.

        Computes sparse matrix-vector product using CSR format.
        Only off-diagonal entries (edge_weights) are used.

        Complexity: O(V + E) — exactly as proven in Theorem 2.6.

        Args:
            x: Input vector of length n.

        Returns:
            y: Output vector of length n, where y[i] = Σ_j A[i][j] * x[j].
        """
        y = np.zeros(self.n, dtype=np.float64)
        for i in range(self.n):
            start = int(self.row_ptrs[i])
            end = int(self.row_ptrs[i + 1])
            if start < end:
                cols = self.col_indices[start:end]
                weights = self.edge_weights[start:end]
                y[i] = np.dot(weights, x[cols])
        return y

    def spmv_symmetric(self, x):
        """SpMV for symmetric matrix: y = (A + A^T) × x.

        For QUBO gradient computation: ∇E_i = Σ_j (Q[i][j] + Q[j][i]) × x[j].
        When Q is symmetric (Q[i][j] == Q[j][i]), this is 2 × spmv(x).
        For general Q, computes both row and transpose contributions.

        Complexity: O(V + E)
        """
        y = np.zeros(self.n, dtype=np.float64)
        for i in range(self.n):
            start = int(self.row_ptrs[i])
            end = int(self.row_ptrs[i + 1])
            for k in range(start, end):
                j = int(self.col_indices[k])
                w = self.edge_weights[k]
                # Row contribution: A[i][j] * x[j]
                y[i] += w * x[j]
                # Transpose contribution: A[j][i] * x[i]
                y[j] += w * x[i]
        return y

    # ── QUBO OPERATIONS ───────────────────────────────────────────────────────

    def compute_energy_csr(self, x: List[int]) -> float:
        """Compute QUBO energy: E(x) = x^T Q x using CSR format.

        Complexity: O(V + E) — only non-zero entries traversed.

        Args:
            x: Binary assignment vector (x[i] ∈ {0, 1}).

        Returns:
            Energy value (float).
        """
        energy = 0.0
        for i in range(self.n):
            if not x[i]:
                continue
            # Diagonal contribution
            energy += self.diag[i]
            # Off-diagonal contributions
            start = int(self.row_ptrs[i])
            end = int(self.row_ptrs[i + 1])
            for k in range(start, end):
                j = int(self.col_indices[k])
                if x[j]:
                    energy += self.edge_weights[k]
        return energy

    def flip_delta_csr(self, x: List[int], idx: int) -> float:
        """Compute ΔE for flipping x[idx] using CSR format.

        Complexity: O(degree(idx)) — contiguous memory access.

        Formula:
            sign = +1 if 0→1, -1 if 1→0
            ΔE = sign × (Q[idx][idx] + Σ_{j≠idx, x[j]=1} (Q[idx][j] + Q[j][idx]))

        Args:
            x: Current binary assignment.
            idx: Index of variable to flip.

        Returns:
            Energy change ΔE (negative = improving flip).
        """
        sign = 1 - 2 * x[idx]  # +1 if 0→1, -1 if 1→0

        delta = self.diag[idx] * sign

        # Row contribution: Q[idx][j] for active neighbors
        start = int(self.row_ptrs[idx])
        end = int(self.row_ptrs[idx + 1])
        for k in range(start, end):
            j = int(self.col_indices[k])
            if x[j]:
                delta += self.edge_weights[k] * sign

        # Transpose contribution: Q[j][idx] for active j
        # Need to scan rows of active variables that have idx as neighbor
        for j in range(self.n):
            if j == idx or not x[j]:
                continue
            j_start = int(self.row_ptrs[j])
            j_end = int(self.row_ptrs[j + 1])
            # Binary search for idx in row j (CSR invariant: sorted!)
            pos = np.searchsorted(self.col_indices[j_start:j_end], idx)
            abs_pos = j_start + pos
            if abs_pos < j_end and int(self.col_indices[abs_pos]) == idx:
                delta += self.edge_weights[abs_pos] * sign

        return delta

    def flip_delta_csr_fast(self, x: List[int], idx: int,
                            transpose_index=None) -> float:
        """Fast flip_delta using precomputed transpose index.

        For symmetric Q (Q[i][j] == Q[j][i]): just 2× row scan.
        Complexity: O(degree(idx)).

        Args:
            x: Current binary assignment.
            idx: Index of variable to flip.
            transpose_index: Precomputed transpose CSR (optional).

        Returns:
            Energy change ΔE.
        """
        sign = 1 - 2 * x[idx]
        delta = self.diag[idx] * sign

        # For symmetric QUBO: Q[idx][j] == Q[j][idx], so contribution = 2 × Q[idx][j]
        start = int(self.row_ptrs[idx])
        end = int(self.row_ptrs[idx + 1])
        for k in range(start, end):
            j = int(self.col_indices[k])
            if x[j]:
                # Symmetric: Q[idx][j] + Q[j][idx] = 2 * edge_weight
                delta += 2.0 * self.edge_weights[k] * sign

        return delta

    def swap_delta_csr(self, x: List[int], i: int, j: int) -> float:
        """Compute ΔE for simultaneously flipping x[i] and x[j].

        Complexity: O(degree(i) + degree(j)).

        Args:
            x: Current binary assignment.
            i, j: Indices of variables to flip.

        Returns:
            Energy change ΔE.
        """
        # Compute individual deltas
        di = self.flip_delta_csr(x, i)

        # Temporarily flip i
        x[i] ^= 1
        dj = self.flip_delta_csr(x, j)
        x[i] ^= 1  # Restore

        # K-83 / ISS-071: the interaction used to be counted TWICE here.
        # `dj` is taken with x[i] already flipped, so di + dj is the complete
        # simultaneous delta on its own -- unlike core/qubo_ops.py::swap_delta,
        # which excludes the (i, j) pair from both neighbour sums and so does
        # need a separate `interaction` term. This code copied that term
        # without copying the exclusion. Measured exhaustively (2^6
        # assignments x 15 pairs, real symmetric 6x6 Q): 480/960 wrong, at
        # exactly the states where both bits move the same way, (0,0) and
        # (1,1). K-83 (04.08.2026) found it and left it as dormant -- 0
        # callers, correct call at the time. Fixed here because ISS-071 turned
        # the identity into a guarded invariant, and a known-wrong
        # implementation waiting for its first caller is the next ISS-071.
        return di + dj

    # ── GRADIENT VIA SpMV ─────────────────────────────────────────────────────

    def gradient_spmv(self, x) -> List[float]:
        """Compute ∇E(x) via SpMV — O(V+E) instead of O(n²).

        Formula: grad[i] = Σ_j (Q[i][j] + Q[j][i]) × x[j]

        For the QUBO gradient, we need (Q + Q^T) × x, which is exactly
        the symmetric SpMV operation.

        Complexity: O(V + E) — one pass through all non-zero entries.

        Args:
            x: Current solution vector (binary or continuous).

        Returns:
            Gradient vector of length n.
        """
        x_arr = np.asarray(x, dtype=np.float64)

        # Compute (Q + Q^T) × x via symmetric SpMV
        grad = self.spmv_symmetric(x_arr)

        # Add diagonal contribution: Q[i][i] contributes to grad[i] when included
        # For QUBO gradient: ∂E/∂x_i = Q[i][i] + Σ_{j≠i} (Q[i][j] + Q[j][i]) × x[j]
        # The spmv_symmetric already handles off-diagonal; add diagonal separately
        # Actually for continuous gradient: grad[i] = Σ_j (Q[i][j] + Q[j][i]) * x[j]
        # which includes j=i: (Q[i][i] + Q[i][i]) * x[i] = 2*Q[i][i]*x[i]
        # But spmv_symmetric only handles off-diagonal, so add 2*diag*x
        grad += 2.0 * self.diag * x_arr

        return grad.tolist()

    # ── ITERATIVE DIFF (PageRank) ─────────────────────────────────────────────

    def iterative_diff(self, scores, damping: float = 0.85,
                       max_iter: int = 20, tol: float = 1e-6):
        """Iterative Diff (PageRank) from Invention 2.

        Diffuses scores through the QUBO graph to determine variable importance.

        Complexity: O(k × (V + E)) — exactly as proven in Theorem 2.6.

        Algorithm:
            1. Normalize edge weights per row (stochastic matrix)
            2. Iterate: new_scores = damping × normalized_spmv(scores) + (1-d)/n
            3. Converge when max|new - old| < tol

        Args:
            scores: Initial score vector (length n).
            damping: Damping factor (default 0.85, standard PageRank).
            max_iter: Maximum iterations.
            tol: Convergence tolerance.

        Returns:
            Converged importance scores (normalized to sum=1).
        """
        scores = np.asarray(scores, dtype=np.float64)
        norm = np.sum(np.abs(scores))
        if norm > 0:
            scores = scores / norm

        teleport = (1.0 - damping) / self.n

        for _ in range(max_iter):
            # Normalized SpMV: divide by out-degree
            new_scores = np.zeros(self.n, dtype=np.float64)
            for i in range(self.n):
                start = int(self.row_ptrs[i])
                end = int(self.row_ptrs[i + 1])
                degree = end - start
                if degree > 0:
                    # Distribute score[i] to neighbors proportionally
                    contribution = damping * scores[i] / degree
                    for k in range(start, end):
                        j = int(self.col_indices[k])
                        new_scores[j] += contribution

            new_scores += teleport

            # Convergence check
            if np.max(np.abs(new_scores - scores)) < tol:
                scores = new_scores
                break
            scores = new_scores

        # Normalize to sum=1
        total = np.sum(scores)
        if total > 0:
            scores = scores / total

        return scores

    # ── UTILITY ───────────────────────────────────────────────────────────────

    def degree(self, i: int) -> int:
        """Return degree (number of non-zero off-diagonal neighbors) of variable i."""
        return int(self.row_ptrs[i + 1]) - int(self.row_ptrs[i])

    def avg_degree(self) -> float:
        """Average degree across all variables."""
        if self.n == 0:
            return 0.0
        return self.nnz / self.n

    def sparsity(self) -> float:
        """Fraction of zero off-diagonal entries (1.0 = fully sparse)."""
        total_off_diag = self.n * (self.n - 1)
        if total_off_diag == 0:
            return 1.0
        return 1.0 - (self.nnz / total_off_diag)

    def __repr__(self) -> str:
        crystal = "crystallized" if self._crystallized else "raw"
        return (f"CSRQMatrix(n={self.n}, nnz={self.nnz}, "
                f"avg_degree={self.avg_degree():.1f}, "
                f"sparsity={self.sparsity():.3f}, {crystal})")

    def __len__(self) -> int:
        return self.n


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ═══════════════════════════════════════════════════════════════════════════════

__version__ = "1.0.0"
__author__ = "Inventor Mironov Mykhailo Viktorovych"
__date__ = "2026-07-27"
__status__ = "PRODUCTION READY"

__all__ = [
    "CSRQMatrix",
]
