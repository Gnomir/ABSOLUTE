# -*- coding: utf-8 -*-
"""
Tests for core/amplitude_unitarity_canary.py (K-465, 08.10.2026,
audit/findings/K.md) -- the inline runtime canary ported (methodology,
not code) from D:\\CORE's Compute Integrity Canary into the pharma
prefilter hot loop.
"""
import math

import pytest

from core import amplitude_unitarity_canary as canary


@pytest.fixture(autouse=True)
def _reset_canary_state():
    canary._reset_for_tests()
    yield
    canary._reset_for_tests()


def test_clean_call_returns_true_and_does_not_count_as_violation():
    # cos(0)=1, sin(0)=0 -> x=1.0, y=0.0 -> x**2+y**2 == 1.0 exactly
    ok = canary.check_unitarity(1.0, 0.0, qubits=10, engine="rust_native")
    assert ok is True
    status = canary.canary_status()
    assert status["total_checks"] == 1
    assert status["total_violations"] == 0
    assert status["consecutive_violations"] == 0


def test_realistic_float_rounding_within_tolerance_is_clean():
    theta = 0.0123456789
    eps = 0.137
    phase = 2.0 * eps * theta
    x = math.cos(phase)
    y = math.sin(phase)
    assert canary.check_unitarity(x, y, qubits=40, engine="wasm_log_tensor") is True


def test_single_violation_is_logged_as_transient_not_persistent():
    ok = canary.check_unitarity(0.9, 0.9, qubits=20, engine="rust_native")  # 0.81+0.81=1.62
    assert ok is False
    status = canary.canary_status()
    assert status["total_violations"] == 1
    assert status["consecutive_violations"] == 1
    assert status["persistent_events"] == []  # below persistence threshold


def test_three_consecutive_violations_marks_persistent():
    for _ in range(3):
        canary.check_unitarity(0.9, 0.9, qubits=20, engine="rust_native")
    status = canary.canary_status()
    assert status["total_violations"] == 3
    assert status["consecutive_violations"] == 3
    assert len(status["persistent_events"]) == 1
    event = status["persistent_events"][0]
    assert event["qubits"] == 20
    assert event["engine"] == "rust_native"
    assert event["consecutive"] == 3


def test_consecutive_counter_resets_after_a_clean_call():
    canary.check_unitarity(0.9, 0.9, qubits=5, engine="rust_native")
    canary.check_unitarity(0.9, 0.9, qubits=5, engine="rust_native")
    assert canary.canary_status()["consecutive_violations"] == 2

    canary.check_unitarity(1.0, 0.0, qubits=5, engine="rust_native")  # clean
    assert canary.canary_status()["consecutive_violations"] == 0

    canary.check_unitarity(0.9, 0.9, qubits=5, engine="rust_native")
    assert canary.canary_status()["consecutive_violations"] == 1
    assert canary.canary_status()["persistent_events"] == []  # reset broke the streak


def test_never_raises_on_nan_or_inf_input():
    # Detection must never itself become a new failure mode in the hot loop.
    assert canary.check_unitarity(float("nan"), 0.0, qubits=1, engine="python_fallback") is False
    assert canary.check_unitarity(float("inf"), 0.0, qubits=1, engine="python_fallback") is False


def test_canary_status_snapshot_shape():
    status = canary.canary_status()
    assert set(status.keys()) == {
        "total_checks", "total_violations", "consecutive_violations", "persistent_events",
    }


def test_wired_into_hilbert_tree_cached_amplitude_score(monkeypatch):
    """K-465: core/hilbert_tree_prefilter.py's _cached_amplitude_score is the
    single real call site for the whole prefilter cascade -- verify the
    canary actually fires there, not just when called directly."""
    from core import hilbert_tree_prefilter as htp

    htp._cached_amplitude_score.cache_clear()

    def _fake_amplitude(qubits, target=1.0):
        return 0.5, 0.9, 0.9, "rust_native"  # corrupted: 0.81+0.81=1.62

    monkeypatch.setattr(
        "api.routes._engine_shared._amplitude", _fake_amplitude,
    )

    htp._cached_amplitude_score(42)

    status = canary.canary_status()
    assert status["total_checks"] == 1
    assert status["total_violations"] == 1
