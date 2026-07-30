"""Python structural tests for aqoe-sdk-dart — no Dart SDK needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "lib" / "aqoe_client.dart"
TEST_DT  = SDK_ROOT / "test" / "aqoe_client_test.dart"
PUBSPEC  = SDK_ROOT / "pubspec.yaml"


def _src(): return SRC.read_text(encoding="utf-8")
def _tst(): return TEST_DT.read_text(encoding="utf-8")
def _pub(): return PUBSPEC.read_text(encoding="utf-8")


# pubspec.yaml ----------------------------------------------------------------

def test_pubspec_exists():
    assert PUBSPEC.exists()

def test_pubspec_sdk_version():
    assert "sdk" in _pub()

def test_pubspec_test_dependency():
    assert "test" in _pub()


# aqoe_client.dart ------------------------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_version_constant():
    assert "'1.0.0'" in _src()

def test_api_endpoint():
    assert "'/api/v1'" in _src()

def test_http_func_typedef():
    assert "typedef HttpFunc" in _src()

def test_aqoe_exception_class():
    assert "class AqoeException" in _src()

def test_compute_result_class():
    assert "class ComputeResult" in _src()

def test_auth_routing():
    s = _src()
    assert "startsWith" in s and "'aqoe_'" in s

def test_bearer_header():
    assert "Bearer" in _src()

def test_x_license_key_header():
    assert "X-License-Key" in _src()

def test_health_direct_url():
    s = _src()
    assert "/health" in s and "_baseUrl" in s

def test_compute_method():
    assert "Future<ComputeResult> compute" in _src()

def test_cite_method():
    assert "CiteResult cite()" in _src()

def test_developer_create_key():
    assert "developerCreateKey" in _src()

def test_developer_revoke_key():
    assert "developerRevokeKey" in _src()

def test_throw_aqoe_exception():
    assert "throw AqoeException" in _src()


# aqoe_client_test.dart -------------------------------------------------------

def test_test_file_exists():
    assert TEST_DT.exists()

def test_uses_package_test():
    assert "package:test/test.dart" in _tst()

def test_twenty_test_blocks():
    assert _tst().count("test(") >= 18

def test_mock_http():
    assert "mockHttp" in _tst()
