"""Tests for core/reproducibility_receipt.py.

2026-08-13 (ROADMAP: lab_bottlenecks_roadmap.md Point A -- "deterministic
computation, independently re-checkable" as an architectural alternative
to quantum-cloud shot noise). These tests exercise the module's own
guarantees directly: hash stability, hash sensitivity (negative control),
and verify_reproducibility()'s recompute-and-compare behavior including
a deliberately tampered claimed hash.
"""
import pytest

from core.reproducibility_receipt import (
    compute_receipt,
    get_code_version,
    verify_reproducibility,
)


class TestGetCodeVersion:
    def test_returns_a_non_empty_string(self):
        assert isinstance(get_code_version(), str)
        assert len(get_code_version()) > 0

    def test_cached_across_calls(self):
        assert get_code_version() == get_code_version()


class TestComputeReceipt:
    def test_stable_for_identical_input_and_output(self):
        r1 = compute_receipt("demo", {"a": 1, "b": [1, 2, 3]}, {"x": 42}, seed=7)
        r2 = compute_receipt("demo", {"a": 1, "b": [1, 2, 3]}, {"x": 42}, seed=7)
        assert r1["receipt_hash"] == r2["receipt_hash"]
        assert r1["output_hash"] == r2["output_hash"]

    def test_key_order_does_not_affect_hash(self):
        """json.dumps(sort_keys=True) must make dict key order irrelevant --
        otherwise two semantically identical inputs built in different code
        paths could produce different hashes, breaking the whole guarantee."""
        r1 = compute_receipt("demo", {"a": 1, "b": 2}, {"x": 1, "y": 2})
        r2 = compute_receipt("demo", {"b": 2, "a": 1}, {"y": 2, "x": 1})
        assert r1["input_hash"] == r2["input_hash"]
        assert r1["output_hash"] == r2["output_hash"]

    def test_different_output_gives_different_hash(self):
        """Negative control: the hash must actually be sensitive to the
        output, not a constant or a hash of only the method/seed."""
        r1 = compute_receipt("demo", {"a": 1}, {"x": 1})
        r2 = compute_receipt("demo", {"a": 1}, {"x": 2})
        assert r1["output_hash"] != r2["output_hash"]
        assert r1["receipt_hash"] != r2["receipt_hash"]

    def test_different_seed_gives_different_receipt_hash(self):
        r1 = compute_receipt("demo", {"a": 1}, {"x": 1}, seed=1)
        r2 = compute_receipt("demo", {"a": 1}, {"x": 1}, seed=2)
        assert r1["receipt_hash"] != r2["receipt_hash"]
        # seed doesn't change WHAT was computed, only the receipt's identity
        assert r1["output_hash"] == r2["output_hash"]

    def test_different_method_gives_different_receipt_hash(self):
        r1 = compute_receipt("method_a", {"a": 1}, {"x": 1})
        r2 = compute_receipt("method_b", {"a": 1}, {"x": 1})
        assert r1["receipt_hash"] != r2["receipt_hash"]

    def test_receipt_has_expected_shape(self):
        r = compute_receipt("demo", {"a": 1}, {"x": 1}, seed=5)
        assert set(r.keys()) == {
            "method", "seed", "code_version", "input_hash",
            "output_hash", "receipt_hash", "issued_at",
        }
        assert r["method"] == "demo"
        assert r["seed"] == 5
        assert len(r["input_hash"]) == 64  # sha256 hex digest
        assert len(r["output_hash"]) == 64
        assert len(r["receipt_hash"]) == 64


class TestVerifyReproducibility:
    def test_reproducible_when_recompute_matches(self):
        original = compute_receipt("demo", {"a": 1}, {"x": 42}, seed=3)

        def recompute(a, seed=None):
            return {"x": 42}

        result = verify_reproducibility(
            "demo", {"a": 1}, seed=3,
            claimed_output_hash=original["output_hash"],
            recompute_fn=recompute,
        )
        assert result["reproducible"] is True
        assert result["recomputed_output_hash"] == original["output_hash"]

    def test_not_reproducible_when_claimed_hash_is_tampered(self):
        """Negative control: a deliberately wrong claimed_output_hash must
        be caught, not silently accepted."""
        def recompute(a, seed=None):
            return {"x": 42}

        result = verify_reproducibility(
            "demo", {"a": 1}, seed=3,
            claimed_output_hash="0" * 64,
            recompute_fn=recompute,
        )
        assert result["reproducible"] is False

    def test_not_reproducible_when_recompute_actually_differs(self):
        """Simulates a genuinely non-deterministic or buggy recompute_fn --
        verify_reproducibility must catch real divergence, not just
        obviously-wrong hashes."""
        original = compute_receipt("demo", {"a": 1}, {"x": 42}, seed=3)

        def flaky_recompute(a, seed=None):
            return {"x": 43}  # different from what was originally computed

        result = verify_reproducibility(
            "demo", {"a": 1}, seed=3,
            claimed_output_hash=original["output_hash"],
            recompute_fn=flaky_recompute,
        )
        assert result["reproducible"] is False

    def test_seed_none_calls_recompute_without_seed_kwarg(self):
        """seed=None must not inject a seed=None kwarg into recompute_fn --
        some recompute functions (e.g. TSP's deterministic multistart) take
        no seed parameter at all."""
        def recompute(a):  # no **kwargs, no seed param -- would TypeError if seed were passed
            return {"x": a * 2}

        original = compute_receipt("demo", {"a": 5}, {"x": 10}, seed=None)
        result = verify_reproducibility(
            "demo", {"a": 5}, seed=None,
            claimed_output_hash=original["output_hash"],
            recompute_fn=recompute,
        )
        assert result["reproducible"] is True
