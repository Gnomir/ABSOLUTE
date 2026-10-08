"""
Hilbert-Tree Space Partitioning Pre-Filter — real implementation
(K-249/K-250 follow-up, 11.09.2026, audit/findings/K.md).

Partner's prototype (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md,
src/hilbert_tree.rs) claimed "2,998,872 rec/sec" -- same NotebookLM
origin as K-250's Zero-IO number, never measured on real hardware
(confirmed by the partner directly). Same discipline applied here:
implement the real algorithm in Python+numpy first, measure it for real
(experiments/prefilter_hilbert_tree/benchmark_hilbert_tree.py), report
whatever number actually comes out.

Algorithm (faithful to the prototype's design, not reinvented): a
branch-and-bound tree over PackedBinaryRecord's pharmacophore_dim_n.
Each node stores an analytical UPPER BOUND on the best possible score
any member of its subtree could achieve (ClusterBounds.max_possible_score).
If that bound is already below min_score, the entire subtree -- possibly
hundreds of thousands of records -- is skipped in one O(1) step without
visiting a single member (search_tree's pruned_count). Only surviving
leaves get individually scored via the REAL, already-routed
_amplitude()/_dominant() engine (api/routes/_engine_shared.py) -- this
module never reimplements or approximates the frozen O(1) formula
itself (core/CORE_FREEZE_CERTIFICATE.md).

1D simplification, documented not hidden: the prototype's "Hilbert
curve" locality-preserving order is a technique for mapping
MULTI-dimensional coordinates into one sortable order. PackedBinaryRecord
here carries a single pharmacophore_dim_n scalar, so a plain stable sort
on that one field already gives the exact same locality property a
Hilbert curve would buy in 1D (adjacent sorted records have the
tightest possible min/max bounds) -- no space-filling-curve math is
needed to get the same pruning behavior for this record shape.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import numpy as np

REQUIRED_MASK = 0b01111
_MISMATCH_PENALTY_PER_UNIT = 0.02


@dataclass(frozen=True)
class ClusterBounds:
    min_dim_n: float
    max_dim_n: float

    def max_possible_score(self, target_n: float) -> float:
        """Analytical upper bound: the closest any member of
        [min_dim_n, max_dim_n] could get to target_n, converted to a
        best-case score via the same linear mismatch penalty the
        prototype's per-record scoring uses (0.02/unit distance)."""
        if self.min_dim_n <= target_n <= self.max_dim_n:
            min_dist = 0.0
        else:
            min_dist = min(abs(self.min_dim_n - target_n), abs(self.max_dim_n - target_n))
        mismatch_penalty = min_dist * _MISMATCH_PENALTY_PER_UNIT
        return max(1.0 - mismatch_penalty, 0.0)


class HilbertTreeNode:
    __slots__ = ("bounds", "count", "compound_ids", "dims", "topo_flags", "left", "right")

    def __init__(
        self,
        bounds: ClusterBounds,
        count: int,
        compound_ids: Optional[np.ndarray] = None,
        dims: Optional[np.ndarray] = None,
        topo_flags: Optional[np.ndarray] = None,
        left: Optional["HilbertTreeNode"] = None,
        right: Optional["HilbertTreeNode"] = None,
    ):
        self.bounds = bounds
        self.count = count
        self.compound_ids = compound_ids
        self.dims = dims
        self.topo_flags = topo_flags
        self.left = left
        self.right = right

    def is_leaf(self) -> bool:
        return self.left is None and self.right is None


def build_tree(
    compound_ids: np.ndarray,
    dims: np.ndarray,
    topo_flags: np.ndarray,
    leaf_size: int = 1024,
) -> HilbertTreeNode:
    """O(N log N) one-time build (stable sort + recursive bisection) --
    the tree is built once per library, then searched many times, same
    amortization the prototype's own design assumes."""
    order = np.argsort(dims, kind="stable")
    return _build_recursive(
        compound_ids[order], dims[order], topo_flags[order], leaf_size,
    )


def _build_recursive(ids: np.ndarray, dims: np.ndarray, flags: np.ndarray, leaf_size: int) -> HilbertTreeNode:
    n = len(ids)
    bounds = ClusterBounds(float(dims.min()), float(dims.max())) if n > 0 else ClusterBounds(0.0, 0.0)
    if n <= leaf_size:
        return HilbertTreeNode(bounds, n, compound_ids=ids, dims=dims, topo_flags=flags)
    mid = n // 2
    left = _build_recursive(ids[:mid], dims[:mid], flags[:mid], leaf_size)
    right = _build_recursive(ids[mid:], dims[mid:], flags[mid:], leaf_size)
    return HilbertTreeNode(bounds, n, left=left, right=right)


@lru_cache(maxsize=4096)
def _cached_amplitude_score(qubits_n: int) -> float:
    """Memoized call into the REAL, already-routed amplitude engine (not
    a reimplementation) -- legitimate because leaf records are sorted by
    dim_n before tree-building, so a leaf's members frequently share the
    same rounded integer dim_n; caching avoids redundant FFI round-trips
    into the Rust/WASM engine for the same qubits value. Never caches
    across different qubits values incorrectly -- lru_cache keys on the
    argument itself.

    K-465 (08.10.2026): also the single real call site for the whole
    prefilter cascade (Stage 0-2, api/utils/prefilter_jobs.py routes
    every compound's score through search_tree -> this function), so
    it is the one place an inline unitarity canary
    (core/amplitude_unitarity_canary.py) catches silent corruption on
    THIS worker mid-job -- at near-zero cost since this call is
    already memoized per distinct qubits value, not per compound."""
    from api.routes._engine_shared import _amplitude, _dominant
    from core.amplitude_unitarity_canary import check_unitarity
    _prob, x, y, engine = _amplitude(max(1, qubits_n))
    check_unitarity(x, y, qubits_n, engine)
    return _dominant(x, y)


def search_tree(
    root: HilbertTreeNode,
    min_score: float,
    target_n: float,
) -> Tuple[List[Tuple[int, float]], Dict[str, int]]:
    """Iterative (explicit stack, not Python recursion) branch-and-bound
    search. Returns (matching_hits, stats) where stats has eval_count
    (nodes visited -- both pruned and descended/leaf-scanned) and
    pruned_count (total records skipped via subtree-bound pruning,
    never individually touched)."""
    matching_hits: List[Tuple[int, float]] = []
    eval_count = 0
    pruned_count = 0

    stack = [root]
    while stack:
        node = stack.pop()
        eval_count += 1

        max_cluster_score = node.bounds.max_possible_score(target_n)
        if max_cluster_score < min_score:
            pruned_count += node.count
            continue

        if node.is_leaf():
            valid = (node.topo_flags & REQUIRED_MASK) == REQUIRED_MASK
            if not valid.any():
                continue
            v_ids = node.compound_ids[valid]
            v_dims = node.dims[valid]
            dist = np.abs(v_dims - target_n)
            for compound_id, dim_n, d in zip(v_ids, v_dims, dist):
                base_p = _cached_amplitude_score(int(round(float(dim_n))))
                score = max(base_p - float(d) * _MISMATCH_PENALTY_PER_UNIT, 0.0)
                if score >= min_score:
                    matching_hits.append((int(compound_id), score))
        else:
            stack.append(node.left)
            stack.append(node.right)

    return matching_hits, {"eval_count": eval_count, "pruned_count": pruned_count}
