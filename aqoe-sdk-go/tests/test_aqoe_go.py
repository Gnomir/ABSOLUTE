# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Go SDK.
Validates aqoe.go and aqoe_test.go source without requiring a Go compiler.
20 tests.
"""
from pathlib import Path

SDK   = Path(__file__).parent.parent / "aqoe.go"
TESTS = Path(__file__).parent.parent / "aqoe_test.go"
GOMOD = Path(__file__).parent.parent / "go.mod"


def _sdk():   return SDK.read_text(encoding="utf-8")
def _tests(): return TESTS.read_text(encoding="utf-8")


# ── Module / file structure ───────────────────────────────────────────────────

def test_go_mod_exists():
    assert GOMOD.exists()


def test_sdk_file_exists():
    assert SDK.exists()


def test_test_file_exists():
    assert TESTS.exists()


def test_package_aqoe():
    assert "package aqoe" in _sdk()


def test_version_constant():
    assert 'Version = "1.0.0"' in _sdk()


def test_api_endpoint_const():
    assert 'apiEndpoint = "/api/v1"' in _sdk()


# ── Transport ─────────────────────────────────────────────────────────────────

def test_httpfunc_type():
    assert "type HTTPFunc func" in _sdk()


def test_client_struct():
    assert "type Client struct" in _sdk()


def test_new_constructor():
    assert "func New(" in _sdk()
    assert "func NewWithTransport(" in _sdk()


# ── Auth routing ──────────────────────────────────────────────────────────────

def test_bearer_auth_routing():
    assert 'HasPrefix(c.APIKey, "aqoe_")' in _sdk()
    assert '"Bearer "' in _sdk()


def test_license_key_routing():
    assert '"X-License-Key"' in _sdk()


# ── Core methods ──────────────────────────────────────────────────────────────

def test_compute_method():
    assert "func (c *Client) Compute(" in _sdk()


def test_screen_method():
    assert "func (c *Client) Screen(" in _sdk()


def test_admet_method():
    assert "func (c *Client) Admet(" in _sdk()


def test_health_direct_url():
    assert "func (c *Client) Health()" in _sdk()
    assert '"/health"' in _sdk()


def test_credits_method():
    assert "func (c *Client) Credits()" in _sdk()


def test_benchmark_method():
    assert "func (c *Client) Benchmark()" in _sdk()


def test_developer_create_key():
    assert "func (c *Client) DeveloperCreateKey(" in _sdk()


def test_developer_revoke_key_delete():
    assert "func (c *Client) DeveloperRevokeKey(" in _sdk()
    assert '"DELETE"' in _sdk()


def test_cite_method():
    assert "func (c *Client) Cite()" in _sdk()
    assert "Mironov" in _sdk()
