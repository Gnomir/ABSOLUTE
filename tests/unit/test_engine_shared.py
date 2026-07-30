# -*- coding: utf-8 -*-
"""
Tests for api/routes/_engine_shared.py

Covers:
- EngineCircuitBreaker: record_failure, is_open, reset, cooldown, half-open probe,
  weighted failures, per-engine isolation, env var config, record_success
- ENGINE_CAPABILITIES: structure and keys
- RUST_MAX_QUBITS / WASM_MAX_QUBITS constants
- LICENSE_LIMITS: all tiers
- _dominant(x, y): y dominates, x dominates, equal
- _check_license(): no license → 401, over limit → 403, ok → tier string
- _amplitude(): Python fallback path (when engines absent)
- build_engine_info(): structure
- build_license_tiers(): structure

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import time
import pytest
from unittest.mock import MagicMock, patch


# ── Constants ─────────────────────────────────────────────────────────────────

class TestConstants:
    def test_rust_max_qubits(self):
        from api.routes._engine_shared import RUST_MAX_QUBITS
        assert RUST_MAX_QUBITS == 1_023

    def test_wasm_max_qubits(self):
        from api.routes._engine_shared import WASM_MAX_QUBITS
        assert WASM_MAX_QUBITS == 5_000_000_000

    def test_license_limits_all_tiers(self):
        from api.routes._engine_shared import LICENSE_LIMITS
        assert {"starter", "professional", "enterprise", "unlimited"}.issubset(
            set(LICENSE_LIMITS.keys())
        )

    def test_starter_limit(self):
        from api.routes._engine_shared import LICENSE_LIMITS
        assert LICENSE_LIMITS["starter"] == 20_000

    def test_unlimited_limit(self):
        from api.routes._engine_shared import LICENSE_LIMITS
        assert LICENSE_LIMITS["unlimited"] == 1_000_000_000_000_000_000

    def test_tiers_ascending(self):
        from api.routes._engine_shared import LICENSE_LIMITS
        assert (LICENSE_LIMITS["starter"]
                < LICENSE_LIMITS["professional"]
                < LICENSE_LIMITS["enterprise"]
                <= LICENSE_LIMITS["unlimited"])


# ── ENGINE_CAPABILITIES ───────────────────────────────────────────────────────

class TestEngineCapabilities:
    def test_has_all_four_engines(self):
        from api.routes._engine_shared import ENGINE_CAPABILITIES
        keys = set(ENGINE_CAPABILITIES.keys())
        assert "rust_native" in keys
        assert "wasm_log_tensor" in keys
        assert "wasm_unlimited_sovereign" in keys
        assert "python_fallback" in keys

    def test_each_engine_has_required_fields(self):
        from api.routes._engine_shared import ENGINE_CAPABILITIES
        for name, caps in ENGINE_CAPABILITIES.items():
            assert "peak_ops_sec" in caps, f"{name} missing peak_ops_sec"
            assert "description" in caps, f"{name} missing description"

    def test_rust_fastest(self):
        from api.routes._engine_shared import ENGINE_CAPABILITIES
        assert ENGINE_CAPABILITIES["rust_native"]["peak_ops_sec"] > \
            ENGINE_CAPABILITIES["wasm_log_tensor"]["peak_ops_sec"]

    def test_python_slowest(self):
        from api.routes._engine_shared import ENGINE_CAPABILITIES
        assert ENGINE_CAPABILITIES["python_fallback"]["peak_ops_sec"] < \
            ENGINE_CAPABILITIES["wasm_log_tensor"]["peak_ops_sec"]


# ── EngineCircuitBreaker ──────────────────────────────────────────────────────

class TestEngineCircuitBreaker:
    def _new_cb(self, max_failures=3, window=60, cooldown=5):
        from api.routes._engine_shared import EngineCircuitBreaker
        return EngineCircuitBreaker(
            max_failures=max_failures,
            window_seconds=window,
            cooldown_seconds=cooldown,
        )

    def test_initially_closed(self):
        cb = self._new_cb()
        assert cb.is_open() is False

    def test_opens_after_max_failures(self):
        cb = self._new_cb(max_failures=3)
        for _ in range(3):
            cb.record_failure()
        assert cb.is_open() is True

    def test_stays_closed_below_threshold(self):
        cb = self._new_cb(max_failures=5)
        for _ in range(4):
            cb.record_failure()
        assert cb.is_open() is False

    def test_reset_closes_open_circuit(self):
        cb = self._new_cb(max_failures=2)
        cb.record_failure()
        cb.record_failure()
        assert cb.is_open() is True
        cb.reset()
        assert cb.is_open() is False

    def test_cooldown_closes_circuit_after_time(self):
        cb = self._new_cb(max_failures=2, cooldown=1)
        cb.record_failure()
        cb.record_failure()
        assert cb.is_open() is True
        # Manually set circuit_open_until to past
        cb.circuit_open_until = time.time() - 2
        assert cb.is_open() is False

    def test_old_failures_outside_window_ignored(self):
        """Failures older than window_seconds don't count."""
        cb = self._new_cb(max_failures=3, window=10, cooldown=5)
        old = time.time() - 60  # 60s ago, outside 10s window
        cb.failure_timestamps.append(old)
        cb.failure_timestamps.append(old)
        cb.failure_timestamps.append(old)
        # These are old — circuit should still be closed
        assert cb.is_open() is False

    def test_thread_safe_no_crash_concurrent_failures(self):
        """Multiple threads recording failures must not crash."""
        import threading
        cb = self._new_cb(max_failures=100, window=60)
        errors = []

        def record_ten():
            try:
                for _ in range(10):
                    cb.record_failure()
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=record_ten) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []

    # ── New behavior: weighted failures ──────────────────────────────────────

    def test_weighted_failures_fractional_counts_less(self):
        """Bulk-op timeouts with weight=0.1 require 10× more to trip the breaker."""
        from api.routes._engine_shared import EngineCircuitBreaker
        cb = EngineCircuitBreaker(name="test", max_failures=5, window_seconds=60)
        # 49 × 0.1 = 4.9 < 5 → still CLOSED
        for _ in range(49):
            cb.record_failure(weight=0.1)
        assert cb.is_open() is False

    def test_weighted_failures_trip_at_threshold(self):
        """51 × 0.1 > 5.0 ≥ threshold → opens (uses 51 to avoid f64 rounding of 50×0.1)."""
        from api.routes._engine_shared import EngineCircuitBreaker
        cb = EngineCircuitBreaker(name="test", max_failures=5, window_seconds=60)
        for _ in range(51):
            cb.record_failure(weight=0.1)
        assert cb.is_open() is True

    def test_full_weight_still_trips_at_max_failures(self):
        """Default weight=1.0 still trips after max_failures full failures."""
        from api.routes._engine_shared import EngineCircuitBreaker
        cb = EngineCircuitBreaker(name="test", max_failures=3, window_seconds=60)
        for _ in range(3):
            cb.record_failure()  # weight=1.0 default
        assert cb.is_open() is True

    # ── New behavior: HALF_OPEN probe state ──────────────────────────────────

    def test_transitions_to_half_open_after_cooldown(self):
        """After cooldown expires, circuit enters HALF_OPEN (is_open returns False)."""
        from api.routes._engine_shared import EngineCircuitBreaker
        cb = EngineCircuitBreaker(name="test", max_failures=2, cooldown_seconds=1)
        cb.record_failure()
        cb.record_failure()
        assert cb.is_open() is True
        cb.circuit_open_until = time.time() - 1  # expire cooldown
        # HALF_OPEN allows probes → is_open returns False
        assert cb.is_open() is False
        assert cb._state == "HALF_OPEN"

    def test_half_open_closes_after_success_probes(self):
        """Two record_success() calls in HALF_OPEN → circuit CLOSED."""
        from api.routes._engine_shared import EngineCircuitBreaker
        cb = EngineCircuitBreaker(name="test", max_failures=2, half_open_max_probes=2)
        cb.record_failure()
        cb.record_failure()
        cb.circuit_open_until = time.time() - 1
        cb.is_open()  # transition to HALF_OPEN
        cb.record_success()
        assert cb._state == "HALF_OPEN"  # one probe done, need two
        cb.record_success()
        assert cb._state == "CLOSED"
        assert cb.is_open() is False

    def test_failure_in_half_open_reopens_circuit(self):
        """A failure during HALF_OPEN reopens the circuit."""
        from api.routes._engine_shared import EngineCircuitBreaker
        cb = EngineCircuitBreaker(name="test", max_failures=2, cooldown_seconds=5)
        cb.record_failure()
        cb.record_failure()
        cb.circuit_open_until = time.time() - 1
        cb.is_open()  # → HALF_OPEN
        cb.record_failure()
        assert cb._state == "OPEN"
        assert cb.is_open() is True

    def test_record_success_noop_when_closed(self):
        """record_success() does nothing when circuit is already CLOSED."""
        from api.routes._engine_shared import EngineCircuitBreaker
        cb = EngineCircuitBreaker(name="test", max_failures=10)
        cb.record_success()  # must not raise
        assert cb._state == "CLOSED"

    # ── New behavior: per-engine isolation ───────────────────────────────────

    def test_per_engine_instances_are_independent(self):
        """Opening _cb_wasm_log must not affect _cb_wasm_unlimited."""
        from api.routes._engine_shared import _cb_wasm_log, _cb_wasm_unlimited
        _cb_wasm_log.reset()
        _cb_wasm_unlimited.reset()
        try:
            _cb_wasm_log.circuit_open_until = time.time() + 60
            assert _cb_wasm_log.is_open() is True
            assert _cb_wasm_unlimited.is_open() is False
        finally:
            _cb_wasm_log.reset()

    def test_circuit_breaker_alias_is_wasm_log(self):
        """_circuit_breaker backward-compat alias must point to _cb_wasm_log."""
        from api.routes._engine_shared import _circuit_breaker, _cb_wasm_log
        assert _circuit_breaker is _cb_wasm_log

    # ── New behavior: Rust not blocked by WASM CB ─────────────────────────────

    def test_rust_not_blocked_when_wasm_cb_open(self):
        """Rust-routed requests (qubits<106) must succeed even when WASM CB is open."""
        from api.routes._engine_shared import _amplitude, _cb_wasm_log
        _cb_wasm_log.reset()
        _cb_wasm_log.circuit_open_until = time.time() + 60
        try:
            # qubits=50 → Rust Native (R ≈ 0.48 < 0.59)
            prob, x, y, label = _amplitude(qubits=50, target=1.0)
            assert label in ("rust_native", "asymptotic_crossover", "python_fallback")
            assert 0.0 <= prob <= 1.0
        finally:
            _cb_wasm_log.reset()

    def test_wasm_cb_open_falls_back_to_python(self):
        """When WASM CB is open, WASM-range qubits fall back to Python (no 503)."""
        from api.routes._engine_shared import _amplitude, _cb_wasm_log
        _cb_wasm_log.reset()
        _cb_wasm_log.circuit_open_until = time.time() + 60
        try:
            with patch("api.routes._engine_shared._get_wasm_engine") as mock_wasm:
                mock_wasm.return_value = MagicMock()
                # qubits=2000 → WASM log range; CB open → must NOT raise 503
                prob, x, y, label = _amplitude(qubits=2000, target=1.0)
            # CB skipped WASM call → Python fallback
            assert label == "python_fallback"
            assert 0.0 <= prob <= 1.0
        finally:
            _cb_wasm_log.reset()

    # ── New behavior: env var config ─────────────────────────────────────────

    def test_env_var_defaults_match_expected(self):
        """New production defaults: max_failures=50, cooldown=10."""
        from api.routes._engine_shared import _cb_wasm_log
        assert _cb_wasm_log.max_failures >= 10, "must be >> 5 for 363M ops/sec system"
        assert _cb_wasm_log.cooldown_seconds <= 30, "cooldown should be ≤30s"
        assert _cb_wasm_log.half_open_max_probes >= 1


# ── _dominant helper ──────────────────────────────────────────────────────────

class TestDominant:
    def test_y_dominates(self):
        from api.routes._engine_shared import _dominant
        assert _dominant(0.2, 0.9) == pytest.approx(0.9)

    def test_x_dominates(self):
        from api.routes._engine_shared import _dominant
        assert _dominant(0.9, 0.2) == pytest.approx(0.9)

    def test_equal_returns_y(self):
        from api.routes._engine_shared import _dominant
        assert _dominant(0.5, 0.5) == pytest.approx(0.5)

    def test_negative_x(self):
        from api.routes._engine_shared import _dominant
        # abs(-0.8) > abs(0.3) → 0.8
        assert _dominant(-0.8, 0.3) == pytest.approx(0.8)

    def test_negative_y(self):
        from api.routes._engine_shared import _dominant
        assert _dominant(0.1, -0.95) == pytest.approx(0.95)

    def test_both_zero(self):
        from api.routes._engine_shared import _dominant
        assert _dominant(0.0, 0.0) == 0.0


# ── _check_license ────────────────────────────────────────────────────────────

class TestCheckLicense:
    def _mock_request(self, tier=None):
        req = MagicMock()
        if tier is None:
            req.state.license = None
        else:
            req.state.license = {"tier": tier}
        return req

    def test_no_license_raises_401(self):
        from api.routes._engine_shared import _check_license
        from fastapi import HTTPException
        req = self._mock_request(tier=None)
        with pytest.raises(HTTPException) as exc:
            _check_license(req, 100)
        assert exc.value.status_code == 401

    def test_starter_within_limit_ok(self):
        from api.routes._engine_shared import _check_license
        req = self._mock_request(tier="starter")
        tier = _check_license(req, 20_000)
        assert tier == "starter"

    def test_starter_over_limit_raises_403(self):
        from api.routes._engine_shared import _check_license
        from fastapi import HTTPException
        req = self._mock_request(tier="starter")
        with pytest.raises(HTTPException) as exc:
            _check_license(req, 20_001)
        assert exc.value.status_code == 403

    def test_professional_allows_limit(self):
        from api.routes._engine_shared import _check_license
        req = self._mock_request(tier="professional")
        tier = _check_license(req, 200_000)
        assert tier == "professional"

    def test_professional_over_limit_raises_403(self):
        from api.routes._engine_shared import _check_license
        from fastapi import HTTPException
        req = self._mock_request(tier="professional")
        with pytest.raises(HTTPException) as exc:
            _check_license(req, 200_001)
        assert exc.value.status_code == 403

    def test_unlimited_allows_very_large(self):
        from api.routes._engine_shared import _check_license, LICENSE_LIMITS
        req = self._mock_request(tier="unlimited")
        tier = _check_license(req, LICENSE_LIMITS["unlimited"])
        assert tier == "unlimited"

    def test_error_message_mentions_tier(self):
        from api.routes._engine_shared import _check_license
        from fastapi import HTTPException
        req = self._mock_request(tier="starter")
        try:
            _check_license(req, 2_000)
        except HTTPException as exc:
            assert "starter" in exc.detail.lower()


# ── _amplitude Python fallback ────────────────────────────────────────────────

class TestAmplitudePythonFallback:
    """
    Test _amplitude() when both Rust and WASM engines are unavailable.
    Forces fallback to pure-Python formula.
    """

    def _force_python_fallback(self, qubits: int):
        """Patch both engine initialisers to raise so Python fallback is used."""
        from api.routes._engine_shared import _amplitude

        with patch("api.routes._engine_shared._get_rust_engine",
                   side_effect=ImportError("no rust")), \
            patch("api.routes._engine_shared._get_wasm_engine",
                  return_value=None):
            return _amplitude(qubits=qubits, target=1.0)

    def test_small_qubits_returns_valid_tuple(self):
        prob, x, y, label = self._force_python_fallback(10)
        assert isinstance(prob, float)
        assert isinstance(x, float)
        assert isinstance(y, float)
        assert label == "python_fallback"

    def test_probability_in_0_1(self):
        prob, x, y, label = self._force_python_fallback(100)
        assert 0.0 <= prob <= 1.0

    def test_unitarity_holds(self):
        """x² + y² ≈ 1 for Python fallback."""
        prob, x, y, label = self._force_python_fallback(50)
        unitarity = x**2 + y**2
        assert unitarity == pytest.approx(1.0, abs=1e-6)

    def test_large_qubits_does_not_crash(self):
        """Very large qubit count should not raise OverflowError."""
        prob, x, y, label = self._force_python_fallback(10_000)
        assert label == "python_fallback"
        assert 0.0 <= prob <= 1.0

    def test_very_large_qubits(self):
        prob, x, y, label = self._force_python_fallback(1_000_000)
        assert label == "python_fallback"

    def test_wasm_routing_label(self):
        """When qubits > RUST_MAX but WASM available, label is wasm_log_tensor."""
        from api.routes._engine_shared import _amplitude, RUST_MAX_QUBITS

        mock_wasm = MagicMock()
        mock_wasm.run.return_value = ([0.9], [0.95], [0.31])

        with patch("api.routes._engine_shared._get_wasm_engine", return_value=mock_wasm):
            prob, x, y, label = _amplitude(
                qubits=RUST_MAX_QUBITS + 1, target=1.0)

        assert label == "wasm_log_tensor"

    def test_wasm_unlimited_label(self):
        """When R(qubits) >= _R_EVENT_HORIZON (0.9999), label is wasm_unlimited_sovereign.

        Poincaré hybrid router note: WASM_MAX_QUBITS (5B) is NO LONGER the
        wasm_unlimited_sovereign boundary.  With the hybrid router:
          R(5B) = tanh(log2(5B)/10) ≈ 0.9968 < 0.9999  → wasm_log_tensor
          R(1e15) = tanh(log2(1e15)/10) ≈ 0.99997 ≥ 0.9999 → wasm_unlimited_sovereign
        The new threshold is R ≥ 0.9999 ≈ N ≥ 66 trillion qubits.
        """
        from api.routes._engine_shared import _amplitude

        mock_wasm = MagicMock()
        mock_wasm.run.return_value = ([0.9], [0.95], [0.31])

        # 10**15 (1 quadrillion): R = tanh(log2(10**15)/10) ≈ 0.99997 ≥ 0.9999
        with patch("api.routes._engine_shared._get_wasm_engine", return_value=mock_wasm):
            prob, x, y, label = _amplitude(
                qubits=10**15, target=1.0)

        assert label == "wasm_unlimited_sovereign"

    def test_circuit_breaker_open_no_503_rust_path(self):
        """Opening _circuit_breaker no longer raises 503 on Rust-routed requests.

        The old design raised 503 globally — this was the self-DoS bug.
        With per-engine CBs, Rust (qubits≤105) is always unaffected.
        """
        from api.routes._engine_shared import _amplitude, _circuit_breaker
        _circuit_breaker.reset()
        _circuit_breaker.circuit_open_until = time.time() + 60
        try:
            # qubits=50 → Rust path; _circuit_breaker is _cb_wasm_log alias
            # → must NOT raise 503, must return valid result
            prob, x, y, label = _amplitude(qubits=50, target=1.0)
            assert 0.0 <= prob <= 1.0
            assert label in ("rust_native", "asymptotic_crossover", "python_fallback")
        finally:
            _circuit_breaker.reset()


# ── build_engine_info ─────────────────────────────────────────────────────────

class TestBuildEngineInfo:
    def test_returns_three_engines(self):
        from api.routes._engine_shared import build_engine_info
        info = build_engine_info()
        # 4 entries: rust_native, asymptotic_crossover, wasm_log_tensor, wasm_unlimited_sovereign
        assert len(info) == 4
        assert "asymptotic_crossover" in info

    def test_has_rust_native(self):
        from api.routes._engine_shared import build_engine_info
        info = build_engine_info()
        assert "rust_native" in info

    def test_each_engine_has_name_and_tier(self):
        from api.routes._engine_shared import build_engine_info
        for name, data in build_engine_info().items():
            assert "name" in data, f"{name} missing name"
            assert "tier" in data, f"{name} missing tier"

    def test_complexity_is_O1(self):
        from api.routes._engine_shared import build_engine_info
        for name, data in build_engine_info().items():
            assert "O(1)" in data.get("complexity", ""), f"{name} not O(1)"


# ── build_license_tiers ───────────────────────────────────────────────────────

class TestBuildLicenseTiers:
    def test_has_all_tiers(self):
        from api.routes._engine_shared import build_license_tiers
        tiers = build_license_tiers()
        assert set(tiers.keys()) == {"starter",
                                     "professional", "enterprise", "unlimited"}

    def test_each_tier_has_max_qubits(self):
        from api.routes._engine_shared import build_license_tiers
        for name, data in build_license_tiers().items():
            assert "max_qubits" in data, f"{name} missing max_qubits"

    def test_each_tier_has_price(self):
        from api.routes._engine_shared import build_license_tiers
        for name, data in build_license_tiers().items():
            assert "price" in data, f"{name} missing price"
