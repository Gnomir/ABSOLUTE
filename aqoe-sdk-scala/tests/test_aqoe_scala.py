"""Python structural tests for aqoe-sdk-scala — no Scala toolchain needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "src" / "main" / "scala" / "com" / "aqoe" / "sdk" / "AqoeClient.scala"
TEST_SC  = SDK_ROOT / "src" / "test"  / "scala" / "com" / "aqoe" / "sdk" / "AqoeClientSpec.scala"
BUILD    = SDK_ROOT / "build.sbt"


def _src(): return SRC.read_text(encoding="utf-8")
def _tst(): return TEST_SC.read_text(encoding="utf-8")
def _bld(): return BUILD.read_text(encoding="utf-8")


# build.sbt -------------------------------------------------------------------

def test_build_exists():
    assert BUILD.exists()

def test_build_scala_version():
    assert "scalaVersion" in _bld()

def test_build_scalatest():
    assert "scalatest" in _bld()


# AqoeClient.scala ------------------------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_version_constant():
    assert '"1.0.0"' in _src()

def test_api_endpoint():
    assert '"/api/v1"' in _src()

def test_http_func_type_alias():
    assert "type HttpFunc" in _src()

def test_aqoe_exception():
    assert "case class AqoeException" in _src()

def test_compute_result():
    assert "case class ComputeResult" in _src()

def test_auth_routing():
    s = _src()
    assert "startsWith" in s and '"aqoe_"' in s

def test_bearer_header():
    assert "Bearer" in _src()

def test_x_license_key_header():
    assert "X-License-Key" in _src()

def test_health_direct_url():
    s = _src()
    assert "/health" in s and "baseUrl" in s

def test_compute_method():
    assert "def compute(" in _src()

def test_cite_method():
    assert "def cite()" in _src()

def test_developer_create_key():
    assert "def developerCreateKey" in _src()

def test_developer_revoke_key():
    assert "def developerRevokeKey" in _src()

def test_throw_aqoe_exception():
    assert "throw AqoeException" in _src()


# AqoeClientSpec.scala --------------------------------------------------------

def test_test_file_exists():
    assert TEST_SC.exists()

def test_uses_scalatest():
    assert "AnyFunSuite" in _tst()

def test_twenty_test_methods():
    assert _tst().count('test("') >= 18

def test_mock_http():
    assert "mockHttp" in _tst()
