"""Python structural tests for aqoe-knime — no KNIME runtime needed."""

from pathlib import Path

ROOT    = Path(__file__).parent.parent
EXT     = ROOT / "knime_extension.py"
YML     = ROOT / "knime.yml"
ENV_YML = ROOT / "environment.yml"


def _ext(): return EXT.read_text(encoding="utf-8")
def _yml(): return YML.read_text(encoding="utf-8")


# knime.yml -------------------------------------------------------------------

def test_knime_yml_exists():
    assert YML.exists()

def test_knime_yml_has_id():
    assert "com.aqoe" in _yml()

def test_knime_yml_has_extension_module():
    assert "extension_module" in _yml() and "knime_extension" in _yml()

def test_knime_yml_has_version():
    assert "version" in _yml()

def test_environment_yml_exists():
    assert ENV_YML.exists()


# knime_extension.py ----------------------------------------------------------

def test_ext_exists():
    assert EXT.exists()

def test_version_constant():
    assert '"1.0.0"' in _ext()

def test_knext_import():
    assert "import knime.extension as knext" in _ext()

def test_aqoe_screen_node():
    assert "class AqoeScreenNode" in _ext()

def test_aqoe_admet_node():
    assert "class AqoeAdmetNode" in _ext()

def test_node_decorator():
    assert "@knext.node(" in _ext()

def test_input_table_decorator():
    assert "@knext.input_table(" in _ext()

def test_output_table_decorator():
    assert "@knext.output_table(" in _ext()

def test_smiles_col_param():
    assert "smiles_col" in _ext()

def test_configure_method():
    assert "def configure(" in _ext()

def test_execute_method():
    assert "def execute(" in _ext()

def test_auth_bearer():
    assert "Bearer" in _ext()

def test_auth_x_license_key():
    assert "X-License-Key" in _ext()

def test_auth_routing():
    src = _ext()
    assert "startswith" in src and '"aqoe_"' in src

def test_requests_post():
    assert "requests.post" in _ext()

def test_screen_smiles_url():
    assert "pharma/screen-smiles" in _ext()

def test_admet_smiles_url():
    assert "pharma/admet-smiles" in _ext()

def test_set_warning():
    assert "set_warning" in _ext()

def test_pandas_import():
    assert "import pandas as pd" in _ext()

def test_top_hits_param():
    assert "top_hits" in _ext()

def test_base_url_param():
    assert "base_url" in _ext()
