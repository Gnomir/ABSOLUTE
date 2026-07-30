"""
Tests for S-2.1: api/utils/air_gap_mode.py
"""

import os
import pytest
from unittest.mock import patch


def _import_fresh():
    """Import (or reload) air_gap_mode to get a clean state."""
    import importlib
    import api.utils.air_gap_mode as m
    importlib.reload(m)
    return m


class TestAirGapStatus:
    def setup_method(self):
        self.m = _import_fresh()
        self.m.disable()

    def test_inactive_by_default(self):
        assert self.m.is_active() is False

    def test_status_dict_keys(self):
        s = self.m.status()
        for k in ("active", "reason", "env_forced", "services_disabled", "computation_engines"):
            assert k in s

    def test_status_inactive(self):
        s = self.m.status()
        assert s["active"] is False
        assert s["services_disabled"] == []

    def test_env_var_activates(self):
        with patch.dict(os.environ, {"ABSOLUTE_AIR_GAP": "true"}):
            assert self.m.is_active() is True

    def test_env_var_1_activates(self):
        with patch.dict(os.environ, {"ABSOLUTE_AIR_GAP": "1"}):
            assert self.m.is_active() is True

    def test_env_var_false_does_not_activate(self):
        with patch.dict(os.environ, {"ABSOLUTE_AIR_GAP": "false"}):
            assert self.m.is_active() is False


class TestAirGapEnable:
    def setup_method(self):
        self.m = _import_fresh()
        self.m.disable()

    def test_enable_activates(self):
        self.m.enable("test")
        assert self.m.is_active() is True

    def test_enable_sets_reason(self):
        self.m.enable("unit_test")
        assert self.m.get_reason() == "unit_test"

    def test_disable_deactivates(self):
        self.m.enable("test")
        self.m.disable()
        assert self.m.is_active() is False

    def test_disable_clears_reason(self):
        self.m.enable("test")
        self.m.disable()
        assert self.m.get_reason() is None

    def test_enable_is_idempotent(self):
        self.m.enable("first")
        self.m.enable("second")
        assert self.m.is_active() is True
        assert self.m.get_reason() == "first"  # reason from first enable

    def test_status_active(self):
        self.m.enable("test")
        s = self.m.status()
        assert s["active"] is True
        assert "redis" in s["services_disabled"]
        assert "postgresql" in s["services_disabled"]
        assert "http" in s["services_disabled"]


class TestAirGapChecks:
    def setup_method(self):
        self.m = _import_fresh()
        self.m.disable()

    def test_redis_allowed_when_inactive(self):
        assert self.m.check_redis_allowed() is True

    def test_redis_blocked_when_active(self):
        self.m.enable("test")
        assert self.m.check_redis_allowed() is False

    def test_postgres_allowed_when_inactive(self):
        assert self.m.check_postgres_allowed() is True

    def test_postgres_blocked_when_active(self):
        self.m.enable("test")
        assert self.m.check_postgres_allowed() is False

    def test_http_allowed_when_inactive(self):
        assert self.m.check_http_allowed() is True

    def test_http_blocked_when_active(self):
        self.m.enable("test")
        assert self.m.check_http_allowed() is False

    def test_assert_not_air_gap_raises_when_active(self):
        self.m.enable("test")
        with pytest.raises(RuntimeError, match="Air-gap mode active"):
            self.m.assert_not_air_gap("redis")

    def test_assert_not_air_gap_ok_when_inactive(self):
        # Should not raise
        self.m.assert_not_air_gap("redis")


class TestAirGapContextManager:
    def setup_method(self):
        self.m = _import_fresh()
        self.m.disable()

    def test_context_manager_activates(self):
        with self.m.AirGapMode("ctx_test"):
            assert self.m.is_active() is True

    def test_context_manager_deactivates_after(self):
        with self.m.AirGapMode("ctx_test"):
            pass
        assert self.m.is_active() is False

    def test_context_manager_idempotent_if_already_active(self):
        self.m.enable("outer")
        with self.m.AirGapMode("inner"):
            assert self.m.is_active() is True
        # Still active because it was active before entering
        assert self.m.is_active() is True

    def test_context_manager_exception_safe(self):
        try:
            with self.m.AirGapMode("exc_test"):
                raise ValueError("test")
        except ValueError:
            pass
        assert self.m.is_active() is False

    def test_computation_engines_in_air_gap(self):
        with self.m.AirGapMode("test"):
            s = self.m.status()
            engines = s["computation_engines"]
            assert "rust_native" in engines
            assert "python_fallback" in engines
            assert "wasm" not in engines
