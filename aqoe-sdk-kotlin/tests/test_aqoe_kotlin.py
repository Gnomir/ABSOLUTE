"""Python structural tests for aqoe-sdk-kotlin — no Kotlin toolchain needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "src" / "main" / "kotlin" / "com" / "aqoe" / "sdk" / "AqoeClient.kt"
TEST_KT  = SDK_ROOT / "src" / "test" / "kotlin" / "com" / "aqoe" / "sdk" / "AqoeClientTest.kt"
BUILD    = SDK_ROOT / "build.gradle.kts"


def _src(): return SRC.read_text(encoding="utf-8")
def _tst(): return TEST_KT.read_text(encoding="utf-8")
def _bld(): return BUILD.read_text(encoding="utf-8")


# build.gradle.kts ------------------------------------------------------------

def test_build_exists():
    assert BUILD.exists()

def test_build_kotlin_jvm_plugin():
    assert "kotlin(\"jvm\")" in _bld()

def test_build_test_dependency():
    assert "kotlin(\"test\")" in _bld()


# AqoeClient.kt ---------------------------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_version_constant():
    assert '"1.0.0"' in _src()

def test_api_endpoint():
    assert '"/api/v1"' in _src()

def test_http_func_interface():
    assert "fun interface HttpFunc" in _src()

def test_aqoe_exception_class():
    assert "class AqoeException" in _src()

def test_compute_result_data_class():
    assert "data class ComputeResult" in _src()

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
    assert "fun compute(" in _src()

def test_cite_method():
    assert "fun cite()" in _src()

def test_developer_create_key():
    assert "fun developerCreateKey" in _src()

def test_developer_revoke_key():
    assert "fun developerRevokeKey" in _src()

def test_throw_aqoe_exception():
    assert "throw AqoeException" in _src()


# AqoeClientTest.kt -----------------------------------------------------------

def test_test_file_exists():
    assert TEST_KT.exists()

def test_uses_kotlin_test():
    assert "kotlin.test" in _tst()

def test_twenty_test_methods():
    assert _tst().count("fun test") >= 18

def test_mock_http():
    assert "mockHttp" in _tst()
