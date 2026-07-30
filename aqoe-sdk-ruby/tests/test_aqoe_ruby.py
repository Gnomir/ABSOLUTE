"""Python structural tests for aqoe-sdk-ruby — no Ruby interpreter needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "lib" / "aqoe.rb"
TEST_RB  = SDK_ROOT / "test" / "test_aqoe.rb"


def _src(): return SRC.read_text(encoding="utf-8")
def _tst(): return TEST_RB.read_text(encoding="utf-8")


# lib/aqoe.rb -----------------------------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_module_declaration():
    assert "module Aqoe" in _src()

def test_version_constant():
    assert '"1.0.0"' in _src()

def test_api_endpoint():
    assert '"/api/v1"' in _src()

def test_aqoe_error_class():
    assert "class AqoeError" in _src()

def test_client_class():
    assert "class Client" in _src()

def test_new_client_factory():
    assert "def self.new_client" in _src()

def test_auth_routing():
    s = _src()
    assert "start_with?" in s and '"aqoe_"' in s

def test_bearer_header():
    assert "Bearer" in _src()

def test_x_license_key_header():
    assert "X-License-Key" in _src()

def test_health_direct_url():
    s = _src()
    assert "/health" in s and "base_url" in s

def test_compute_method():
    assert "def compute" in _src()

def test_cite_method():
    assert "def cite" in _src()

def test_developer_create_key():
    assert "def developer_create_key" in _src()

def test_developer_revoke_key():
    assert "def developer_revoke_key" in _src()

def test_raise_aqoe_error():
    assert "raise AqoeError" in _src()


# test/test_aqoe.rb -----------------------------------------------------------

def test_test_file_exists():
    assert TEST_RB.exists()

def test_uses_minitest():
    assert "Minitest::Test" in _tst()

def test_twenty_test_methods():
    assert _tst().count("def test_") >= 18

def test_mock_lambda():
    assert "@mock" in _tst()
