# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Lua SDK.
Validates aqoe.lua and tests/test_aqoe.lua source without requiring a Lua interpreter.
20 tests.
"""
import pytest
from pathlib import Path

SDK   = Path(__file__).parent.parent / "aqoe.lua"
TESTS = Path(__file__).parent / "test_aqoe.lua"


def _sdk():   return SDK.read_text(encoding="utf-8")
def _tests(): return TESTS.read_text(encoding="utf-8")


# ── SDK file structure ────────────────────────────────────────────────────────

def test_sdk_file_exists():
    assert SDK.exists()


def test_test_file_exists():
    assert TESTS.exists()


def test_version_constant():
    assert '"1.0.0"' in _sdk()
    assert "_VERSION" in _sdk()


def test_api_v1_endpoint():
    assert '"/api/v1"' in _sdk()
    assert "_ENDPOINT" in _sdk()


def test_bearer_auth_routing():
    assert "Bearer" in _sdk()
    assert "aqoe_" in _sdk()


def test_license_key_routing():
    assert "X-License-Key" in _sdk()


def test_return_module():
    assert "return M" in _sdk()


# ── Core function definitions ─────────────────────────────────────────────────

def test_new_client_function():
    assert "function M.new_client" in _sdk()


def test_compute_function():
    assert "function M.compute" in _sdk()


def test_screen_function():
    assert "function M.screen" in _sdk()


def test_admet_function():
    assert "function M.admet" in _sdk()


def test_health_direct_url():
    # health must skip /api/v1 — uses base_url .. "/health" directly
    assert '"/health"' in _sdk()
    assert "function M.health" in _sdk()


def test_credits_function():
    assert "function M.credits" in _sdk()


def test_benchmark_function():
    assert "function M.benchmark" in _sdk()


def test_developer_create_key_function():
    assert "function M.developer_create_key" in _sdk()


def test_developer_revoke_key_delete():
    assert "function M.developer_revoke_key" in _sdk()
    assert '"DELETE"' in _sdk()


def test_developer_tiers_function():
    assert "function M.developer_tiers" in _sdk()


def test_cite_has_mironov():
    assert "Mironov" in _sdk()
    assert "function M.cite" in _sdk()


# ── Test suite structure ──────────────────────────────────────────────────────

def test_mock_queue_present():
    t = _tests()
    assert "push_mock" in t
    assert "mock_q_status" in t


def test_assert_helpers_present():
    t = _tests()
    assert "assert_eq" in t
    assert "assert_contains" in t
