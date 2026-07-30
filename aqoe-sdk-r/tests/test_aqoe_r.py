# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE R SDK.
Validates R/aqoe.R and tests/test_aqoe.R source without requiring an R interpreter.
20 tests.
"""
from pathlib import Path

SDK   = Path(__file__).parent.parent / "R" / "aqoe.R"
TESTS = Path(__file__).parent / "test_aqoe.R"


def _sdk():   return SDK.read_text(encoding="utf-8")
def _tests(): return TESTS.read_text(encoding="utf-8")


# ── SDK file structure ────────────────────────────────────────────────────────

def test_sdk_file_exists():
    assert SDK.exists()


def test_test_file_exists():
    assert TESTS.exists()


def test_version_constant():
    assert '.AQOE_VERSION' in _sdk()
    assert '"1.0.0"' in _sdk()


def test_api_v1_endpoint():
    assert '.AQOE_ENDPOINT' in _sdk()
    assert '"/api/v1"' in _sdk()


def test_bearer_auth_routing():
    assert '"Bearer"' in _sdk() or "Bearer" in _sdk()
    assert 'startsWith' in _sdk()
    assert '"aqoe_"' in _sdk()


def test_license_key_routing():
    assert 'X-License-Key' in _sdk()


# ── Core function definitions ─────────────────────────────────────────────────

def test_new_client_function():
    assert "aqoe_new_client <-" in _sdk() or "aqoe_new_client<-" in _sdk() \
        or "aqoe_new_client" in _sdk()


def test_compute_function():
    assert "aqoe_compute <- function" in _sdk()


def test_screen_function():
    assert "aqoe_screen <- function" in _sdk()


def test_admet_function():
    assert "aqoe_admet <- function" in _sdk()


def test_health_direct_url():
    # health skips /api/v1 — uses base_url .. "/health" directly
    assert '"/health"' in _sdk()
    assert "aqoe_health <- function" in _sdk()


def test_credits_function():
    assert "aqoe_credits <- function" in _sdk()


def test_benchmark_function():
    assert "aqoe_benchmark <- function" in _sdk()


def test_developer_create_key_function():
    assert "aqoe_developer_create_key <- function" in _sdk()


def test_developer_revoke_key_delete():
    assert "aqoe_developer_revoke_key <- function" in _sdk()
    assert '"DELETE"' in _sdk()


def test_developer_tiers_function():
    assert "aqoe_developer_tiers <- function" in _sdk()


def test_optimize_function():
    assert "aqoe_optimize <- function" in _sdk()


def test_cite_has_mironov():
    assert "Mironov" in _sdk()
    assert "aqoe_cite <- function" in _sdk()


# ── Test suite structure ──────────────────────────────────────────────────────

def test_mock_queue_present():
    t = _tests()
    assert "push_mock" in t
    assert "mock_q_status" in t


def test_assert_helpers_present():
    t = _tests()
    assert "assert_eq" in t
    assert "assert_contains" in t
