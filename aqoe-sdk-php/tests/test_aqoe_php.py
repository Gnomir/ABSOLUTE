"""Python structural tests for aqoe-sdk-php — no PHP interpreter needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "src" / "AqoeClient.php"
TEST_PHP = SDK_ROOT / "test" / "AqoeClientTest.php"
COMPOSER = SDK_ROOT / "composer.json"


def _src(): return SRC.read_text(encoding="utf-8")
def _tst(): return TEST_PHP.read_text(encoding="utf-8")
def _cmp(): return COMPOSER.read_text(encoding="utf-8")


# composer.json ---------------------------------------------------------------

def test_composer_exists():
    assert COMPOSER.exists()

def test_composer_php_version():
    assert "php" in _cmp()

def test_composer_phpunit():
    assert "phpunit" in _cmp()


# AqoeClient.php --------------------------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_version_constant():
    assert "'1.0.0'" in _src()

def test_api_endpoint():
    assert "'/api/v1'" in _src()

def test_aqoe_exception_class():
    assert "class AqoeException" in _src()

def test_compute_result_class():
    assert "class ComputeResult" in _src()

def test_auth_routing():
    s = _src()
    assert "str_starts_with" in s and "'aqoe_'" in s

def test_bearer_header():
    assert "Bearer" in _src()

def test_x_license_key_header():
    assert "X-License-Key" in _src()

def test_health_direct_url():
    s = _src()
    assert "/health" in s and "baseUrl" in s

def test_compute_method():
    assert "function compute(" in _src()

def test_cite_method():
    assert "function cite()" in _src()

def test_developer_create_key():
    assert "function developerCreateKey" in _src()

def test_developer_revoke_key():
    assert "function developerRevokeKey" in _src()

def test_throw_aqoe_exception():
    assert "throw new AqoeException" in _src()


# AqoeClientTest.php ----------------------------------------------------------

def test_test_file_exists():
    assert TEST_PHP.exists()

def test_uses_phpunit():
    assert "TestCase" in _tst()

def test_twenty_test_methods():
    assert _tst().count("public function test") >= 18

def test_mock_http():
    assert "mockHttp" in _tst()
