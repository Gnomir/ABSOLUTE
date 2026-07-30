"""Python structural tests for aqoe-sdk-julia — no Julia interpreter needed."""

from pathlib import Path

SDK_ROOT = Path(__file__).parent.parent
SRC      = SDK_ROOT / "src" / "Aqoe.jl"
TEST_JL  = SDK_ROOT / "test" / "test_aqoe.jl"
PROJ     = SDK_ROOT / "Project.toml"


def _src():  return SRC.read_text(encoding="utf-8")
def _tst():  return TEST_JL.read_text(encoding="utf-8")
def _proj(): return PROJ.read_text(encoding="utf-8")


# Project.toml ----------------------------------------------------------------

def test_project_toml_exists():
    assert PROJ.exists()

def test_project_name():
    assert 'name = "Aqoe"' in _proj()

def test_project_version():
    assert 'version = "1.0.0"' in _proj()


# src/Aqoe.jl -----------------------------------------------------------------

def test_src_exists():
    assert SRC.exists()

def test_module_declaration():
    assert "module Aqoe" in _src()

def test_version_constant():
    assert '"1.0.0"' in _src()

def test_api_endpoint():
    assert '"/api/v1"' in _src()

def test_client_struct():
    assert "struct Client" in _src()

def test_aqoe_error_struct():
    assert "struct AqoeError" in _src()

def test_new_client_function():
    assert "function new_client" in _src()

def test_auth_routing():
    s = _src()
    assert "startswith" in s and '"aqoe_"' in s

def test_bearer_header():
    assert "Bearer" in _src()

def test_x_license_key_header():
    assert "X-License-Key" in _src()

def test_health_direct_url():
    assert '"/health"' in _src()

def test_compute_function():
    assert "function compute" in _src()

def test_throw_on_error():
    assert "throw(AqoeError" in _src()

def test_cite_function():
    assert "function cite" in _src()

def test_developer_keys_functions():
    s = _src()
    assert "developer_create_key" in s and "developer_revoke_key" in s


# test/test_aqoe.jl -----------------------------------------------------------

def test_test_file_exists():
    assert TEST_JL.exists()

def test_uses_testset():
    assert "@testset" in _tst()
