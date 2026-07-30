# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE MATLAB SDK.
Validates AqoeClient.m and run_aqoe_matlab.m without requiring MATLAB/Octave.
22 tests.
"""
from pathlib import Path

SDK      = Path(__file__).parent.parent / "matlab" / "AqoeClient.m"
PIPELINE = Path(__file__).parent.parent / "matlab" / "run_aqoe_matlab.m"
TESTS    = Path(__file__).parent / "test_aqoe.m"


def _sdk():      return SDK.read_text(encoding="utf-8")
def _pipeline(): return PIPELINE.read_text(encoding="utf-8")
def _tests():    return TESTS.read_text(encoding="utf-8")


# ── File existence ────────────────────────────────────────────────────────────

def test_sdk_file_exists():
    assert SDK.exists()

def test_pipeline_file_exists():
    assert PIPELINE.exists()

def test_test_file_exists():
    assert TESTS.exists()


# ── SDK class structure ───────────────────────────────────────────────────────

def test_classdef_present():
    assert "classdef AqoeClient" in _sdk()

def test_version_constant():
    assert '"1.0.0"' in _sdk()

def test_api_v1_endpoint():
    assert '"/api/v1"' in _sdk()


# ── Auth routing ──────────────────────────────────────────────────────────────

def test_bearer_auth_routing():
    assert '"aqoe_"' in _sdk()
    assert "Bearer" in _sdk()

def test_license_key_routing():
    assert "X-License-Key" in _sdk()


# ── Core method definitions ───────────────────────────────────────────────────

def test_compute_method():
    assert "function result = compute" in _sdk()

def test_screen_method():
    assert "function result = screen" in _sdk()

def test_admet_method():
    assert "function result = admet" in _sdk()

def test_optimize_method():
    assert "function result = optimize" in _sdk()

def test_health_method():
    assert "function result = health" in _sdk()

def test_credits_method():
    assert "function result = credits" in _sdk()

def test_benchmark_method():
    assert "function result = benchmark" in _sdk()


# ── Developer API ─────────────────────────────────────────────────────────────

def test_create_key_method():
    assert "function result = createKey" in _sdk()

def test_revoke_key_delete():
    assert "function result = revokeKey" in _sdk()
    assert '"DELETE"' in _sdk()

def test_tiers_method():
    assert "function result = tiers" in _sdk()


# ── Certify (D-01) ───────────────────────────────────────────────────────────

def test_certify_method():
    assert "function result = certify" in _sdk()

def test_certify_posts_to_synergy_endpoint():
    assert "synergy/certified-nas" in _sdk()

def test_certify_rejects_small_budget():
    assert "param_budget < 1000" in _sdk()


# ── Citation + pipeline ───────────────────────────────────────────────────────

def test_cite_has_mironov():
    assert "Mironov" in _sdk()
    assert "function result = cite" in _sdk()

def test_pipeline_calls_screen_and_compute():
    p = _pipeline()
    assert "client.screen"   in p
    assert "client.compute"  in p
    assert "writetable"      in p
