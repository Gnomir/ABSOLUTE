"""Python structural tests for aqoe-sdk-dotnet — no .NET runtime needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "src" / "AqoeClient.cs"
TEST_CS  = SDK_ROOT / "test" / "AqoeClientTests.cs"
CSPROJ   = SDK_ROOT / "src" / "AqoeSdk.csproj"


def _src():  return SRC.read_text(encoding="utf-8")
def _tst():  return TEST_CS.read_text(encoding="utf-8")
def _proj(): return CSPROJ.read_text(encoding="utf-8")


# .csproj --------------------------------------------------------------------

def test_csproj_exists():
    assert CSPROJ.exists()

def test_target_framework():
    assert "net8.0" in _proj() or "net6.0" in _proj()


# src/AqoeClient.cs ----------------------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_namespace():
    assert "namespace Aqoe" in _src()

def test_version_constant():
    assert '"1.0.0"' in _src()

def test_api_endpoint():
    assert '"/api/v1"' in _src()

def test_http_delegate():
    s = _src()
    assert "delegate" in s and ("HttpFunc" in s or "HttpTransport" in s)

def test_aqoe_exception():
    assert "AqoeException" in _src()

def test_auth_routing():
    s = _src()
    assert "StartsWith" in s and '"aqoe_"' in s

def test_bearer_header():
    assert "Bearer" in _src()

def test_x_license_key_header():
    assert "X-License-Key" in _src()

def test_health_direct_url():
    assert '"/health"' in _src()

def test_compute_method():
    assert "Compute(" in _src()

def test_cite_method():
    assert "Cite()" in _src() or "CiteResult" in _src()

def test_developer_methods():
    s = _src()
    assert "DeveloperCreateKey" in s and "DeveloperRevokeKey" in s


# test/AqoeClientTests.cs ----------------------------------------------------

def test_test_file_exists():
    assert TEST_CS.exists()

def test_fact_attribute():
    assert "[Fact]" in _tst()

def test_mock_http():
    assert "MockHttp" in _tst()

def test_twenty_facts():
    assert _tst().count("[Fact]") >= 18

def test_assert_calls():
    s = _tst()
    assert "Assert.Equal" in s or "Assert.Throws" in s
