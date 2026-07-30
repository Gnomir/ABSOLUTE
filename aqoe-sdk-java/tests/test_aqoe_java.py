# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Java SDK.
Validates AqoeClient.java and AqoeClientTest.java source without requiring a JDK.
20 tests.
"""
from pathlib import Path

CLIENT = Path(__file__).parent.parent / "src/main/java/com/aqoe/sdk/AqoeClient.java"
TESTS  = Path(__file__).parent.parent / "src/test/java/com/aqoe/sdk/AqoeClientTest.java"
POM    = Path(__file__).parent.parent / "pom.xml"


def _src():   return CLIENT.read_text(encoding="utf-8")
def _tests(): return TESTS.read_text(encoding="utf-8")


# ── Project structure ─────────────────────────────────────────────────────────

def test_pom_xml_exists():
    assert POM.exists()


def test_client_file_exists():
    assert CLIENT.exists()


def test_test_file_exists():
    assert TESTS.exists()


def test_version_constant():
    assert 'VERSION      = "1.0.0"' in _src() or 'VERSION = "1.0.0"' in _src()


def test_api_endpoint_constant():
    assert 'API_ENDPOINT = "/api/v1"' in _src() or 'API_ENDPOINT= "/api/v1"' in _src() \
        or '"/api/v1"' in _src()


# ── Transport / inner types ───────────────────────────────────────────────────

def test_http_transport_interface():
    assert "interface HttpTransport" in _src()


def test_http_response_class():
    assert "class HttpResponse" in _src()


def test_aqoe_exception_class():
    assert "class AqoeException" in _src()


def test_client_constructor():
    assert "public AqoeClient(" in _src()
    assert "public static AqoeClient create(" in _src()


# ── Auth routing ──────────────────────────────────────────────────────────────

def test_bearer_auth_routing():
    assert 'startsWith("aqoe_")' in _src()
    assert '"Bearer "' in _src()


def test_license_key_routing():
    assert '"X-License-Key"' in _src()


# ── Core methods ──────────────────────────────────────────────────────────────

def test_compute_method():
    assert "public ComputeResult compute(" in _src()


def test_screen_method():
    assert "public ScreenResult screen(" in _src()


def test_admet_method():
    assert "public void admet(" in _src()


def test_health_direct_url():
    assert "public void health()" in _src()
    assert '"/health"' in _src()


def test_credits_method():
    assert "public CreditsResult credits()" in _src()


def test_developer_create_key():
    assert "public DevKeyResult developerCreateKey(" in _src()


def test_developer_revoke_key_delete():
    assert "public void developerRevokeKey(" in _src()
    assert '"DELETE"' in _src()


def test_cite_method():
    assert "public CiteResult cite()" in _src()
    assert "Mironov" in _src()


def test_test_file_has_mock():
    t = _tests()
    assert "MockTransport" in t
    assert "queue" in t
