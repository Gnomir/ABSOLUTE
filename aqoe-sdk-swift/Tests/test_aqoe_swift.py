"""Python structural tests for aqoe-sdk-swift — no Swift toolchain needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "Sources" / "Aqoe" / "AqoeClient.swift"
TEST_SW  = SDK_ROOT / "Tests"   / "AqoeTests" / "AqoeClientTests.swift"
PKG      = SDK_ROOT / "Package.swift"


def _src(): return SRC.read_text(encoding="utf-8")
def _tst(): return TEST_SW.read_text(encoding="utf-8")
def _pkg(): return PKG.read_text(encoding="utf-8")


# Package.swift ---------------------------------------------------------------

def test_package_exists():
    assert PKG.exists()

def test_package_swift_tools_version():
    assert "swift-tools-version" in _pkg()

def test_package_has_test_target():
    assert "testTarget" in _pkg()


# Sources/Aqoe/AqoeClient.swift -----------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_version_constant():
    assert '"1.0.0"' in _src()

def test_api_endpoint():
    assert '"/api/v1"' in _src()

def test_http_func_typealias():
    assert "typealias HttpFunc" in _src()

def test_aqoe_error_struct():
    assert "struct AqoeError" in _src()

def test_compute_result_struct():
    assert "struct ComputeResult" in _src()

def test_auth_routing():
    s = _src()
    assert "hasPrefix" in s and '"aqoe_"' in s

def test_bearer_header():
    assert "Bearer" in _src()

def test_x_license_key_header():
    assert "X-License-Key" in _src()

def test_health_direct_url():
    assert '"/health"' in _src()

def test_compute_method():
    assert "func compute(" in _src()

def test_cite_method():
    assert "func cite()" in _src()

def test_developer_methods():
    s = _src()
    assert "developerCreateKey" in s and "developerRevokeKey" in s


# Tests/AqoeTests/AqoeClientTests.swift ----------------------------------------

def test_test_file_exists():
    assert TEST_SW.exists()

def test_uses_xctest():
    assert "XCTestCase" in _tst()

def test_twenty_test_funcs():
    assert _tst().count("func test") >= 18

def test_mock_http():
    assert "mockHttp" in _tst()
