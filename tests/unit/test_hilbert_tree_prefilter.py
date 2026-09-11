# -*- coding: utf-8 -*-
"""
Correctness tests for core/hilbert_tree_prefilter.py (K-249/K-250 follow-up,
11.09.2026, audit/findings/K.md) -- the real Hilbert-Tree branch-and-bound
pre-filter, before any throughput claim is trusted.
"""
import numpy as np
import pytest

from core.hilbert_tree_prefilter import (
    REQUIRED_MASK,
    ClusterBounds,
    build_tree,
    search_tree,
)


class TestClusterBounds:
    def test_target_inside_range_has_zero_distance_penalty(self):
        bounds = ClusterBounds(min_dim_n=50.0, max_dim_n=100.0)
        assert bounds.max_possible_score(target_n=75.0) == 1.0

    def test_target_outside_range_penalized_by_nearest_edge(self):
        bounds = ClusterBounds(min_dim_n=50.0, max_dim_n=100.0)
        # target=110 -> nearest edge is max_dim_n=100, distance=10
        score = bounds.max_possible_score(target_n=110.0)
        assert score == pytest.approx(1.0 - 10.0 * 0.02)

    def test_far_outside_range_clamps_at_zero_not_negative(self):
        bounds = ClusterBounds(min_dim_n=50.0, max_dim_n=100.0)
        score = bounds.max_possible_score(target_n=1000.0)
        assert score == 0.0


class TestBuildTree:
    def test_leaf_count_matches_input_size(self):
        n = 50
        ids = np.arange(n, dtype=np.uint64)
        dims = np.linspace(1.0, 100.0, n).astype(np.float32)
        flags = np.full(n, REQUIRED_MASK, dtype=np.uint32)
        root = build_tree(ids, dims, flags, leaf_size=10)
        assert root.count == n

    def test_small_input_produces_single_leaf(self):
        ids = np.arange(5, dtype=np.uint64)
        dims = np.array([1.0, 2.0, 3.0, 4.0, 5.0], dtype=np.float32)
        flags = np.full(5, REQUIRED_MASK, dtype=np.uint32)
        root = build_tree(ids, dims, flags, leaf_size=1024)
        assert root.is_leaf()
        assert root.count == 5

    def test_bounds_reflect_true_min_max_of_subtree(self):
        ids = np.arange(20, dtype=np.uint64)
        dims = np.arange(20, dtype=np.float32)  # 0..19
        flags = np.full(20, REQUIRED_MASK, dtype=np.uint32)
        root = build_tree(ids, dims, flags, leaf_size=4)
        assert root.bounds.min_dim_n == 0.0
        assert root.bounds.max_dim_n == 19.0

    def test_sorted_order_gives_tight_leaf_bounds(self):
        """The core locality property this whole algorithm depends on:
        after build_tree's internal sort, each leaf's [min,max] range
        must be a tight sub-interval, not spanning the whole dataset."""
        n = 100
        ids = np.arange(n, dtype=np.uint64)
        dims = np.arange(n, dtype=np.float32)
        flags = np.full(n, REQUIRED_MASK, dtype=np.uint32)
        root = build_tree(ids, dims, flags, leaf_size=10)

        def _collect_leaves(node, acc):
            if node.is_leaf():
                acc.append(node)
            else:
                _collect_leaves(node.left, acc)
                _collect_leaves(node.right, acc)

        leaves = []
        _collect_leaves(root, leaves)
        for leaf in leaves:
            span = leaf.bounds.max_dim_n - leaf.bounds.min_dim_n
            assert span <= 10.0, "leaf spans more than its own record count in a sorted-by-dim dataset"


class TestSearchTreePruning:
    def test_out_of_range_min_score_prunes_everything(self):
        n = 1000
        ids = np.arange(n, dtype=np.uint64)
        dims = np.linspace(1.0, 50.0, n).astype(np.float32)
        flags = np.full(n, REQUIRED_MASK, dtype=np.uint32)
        root = build_tree(ids, dims, flags, leaf_size=64)

        # target_n far from the whole [1,50] range, tight min_score ->
        # every node's bound should fail before any leaf is scored.
        hits, stats = search_tree(root, min_score=0.999, target_n=10_000.0)
        assert hits == []
        assert stats["pruned_count"] == n

    def test_matching_records_found_and_scored(self):
        ids = np.arange(5, dtype=np.uint64)
        dims = np.array([78.0, 78.0, 78.0, 78.0, 78.0], dtype=np.float32)
        flags = np.full(5, REQUIRED_MASK, dtype=np.uint32)
        root = build_tree(ids, dims, flags, leaf_size=1024)

        hits, stats = search_tree(root, min_score=0.5, target_n=78.0)
        assert len(hits) == 5
        for compound_id, score in hits:
            assert 0.0 <= score <= 1.0

    def test_invalid_bitmask_records_excluded_even_when_score_would_pass(self):
        ids = np.arange(2, dtype=np.uint64)
        dims = np.array([78.0, 78.0], dtype=np.float32)
        flags = np.array([REQUIRED_MASK, 0b01110], dtype=np.uint32)  # 2nd fails bitmask
        root = build_tree(ids, dims, flags, leaf_size=1024)

        hits, _ = search_tree(root, min_score=0.5, target_n=78.0)
        assert len(hits) == 1
        assert hits[0][0] == ids[0]

    def test_eval_count_much_smaller_than_record_count_when_pruning_effective(self):
        """The actual point of the algorithm: eval_count (tree NODES
        visited) should be O(log N)-ish, nowhere near N, when most of
        the space is prunable."""
        n = 10_000
        ids = np.arange(n, dtype=np.uint64)
        dims = np.linspace(1.0, 1000.0, n).astype(np.float32)
        flags = np.full(n, REQUIRED_MASK, dtype=np.uint32)
        root = build_tree(ids, dims, flags, leaf_size=64)

        # A narrow target near one edge -- most subtrees should prune.
        hits, stats = search_tree(root, min_score=0.9, target_n=1.0)
        assert stats["eval_count"] < n // 10
        assert stats["pruned_count"] > 0
