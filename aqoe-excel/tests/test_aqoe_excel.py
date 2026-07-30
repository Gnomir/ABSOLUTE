"""Structural tests for AQOE Excel Add-in."""
import os
import json
import re
import pytest

EXCEL_DIR = os.path.join(os.path.dirname(__file__), "..")

# ── File existence ─────────────────────────────────────────────────────────────

def test_manifest_exists():
    assert os.path.isfile(os.path.join(EXCEL_DIR, "manifest.xml"))

def test_functions_js_exists():
    assert os.path.isfile(os.path.join(EXCEL_DIR, "functions", "functions.js"))

def test_functions_json_exists():
    assert os.path.isfile(os.path.join(EXCEL_DIR, "functions", "functions.json"))

def test_functions_html_exists():
    assert os.path.isfile(os.path.join(EXCEL_DIR, "functions", "functions.html"))

def test_taskpane_html_exists():
    assert os.path.isfile(os.path.join(EXCEL_DIR, "taskpane", "taskpane.html"))

def test_taskpane_css_exists():
    assert os.path.isfile(os.path.join(EXCEL_DIR, "taskpane", "taskpane.css"))

def test_taskpane_js_exists():
    assert os.path.isfile(os.path.join(EXCEL_DIR, "taskpane", "taskpane.js"))

# ── functions.json schema ──────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def fn_meta():
    path = os.path.join(EXCEL_DIR, "functions", "functions.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def test_functions_json_has_functions_key(fn_meta):
    assert "functions" in fn_meta

def test_functions_json_has_seven_entries(fn_meta):
    assert len(fn_meta["functions"]) == 7

def test_functions_json_required_ids(fn_meta):
    ids = {fn["id"] for fn in fn_meta["functions"]}
    assert ids == {"COMPUTE", "SCREEN", "QED", "ADMET", "IC50", "HEALTH", "SDKVERSION"}

def test_compute_has_two_params(fn_meta):
    fn = next(f for f in fn_meta["functions"] if f["id"] == "COMPUTE")
    assert len(fn["parameters"]) == 2

def test_admet_result_type_is_string(fn_meta):
    fn = next(f for f in fn_meta["functions"] if f["id"] == "ADMET")
    assert fn["result"]["type"] == "string"

def test_health_has_no_params(fn_meta):
    fn = next(f for f in fn_meta["functions"] if f["id"] == "HEALTH")
    assert fn["parameters"] == []

def test_screen_first_param_is_smiles(fn_meta):
    fn = next(f for f in fn_meta["functions"] if f["id"] == "SCREEN")
    assert fn["parameters"][0]["name"] == "smiles"

# ── functions.js structure ─────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def fn_js():
    path = os.path.join(EXCEL_DIR, "functions", "functions.js")
    with open(path, encoding="utf-8") as f:
        return f.read()

def test_functions_js_has_customfunctions_associate(fn_js):
    assert "CustomFunctions.associate" in fn_js

def test_functions_js_associates_all_seven(fn_js):
    for name in ["COMPUTE", "SCREEN", "QED", "ADMET", "IC50", "HEALTH", "SDKVERSION"]:
        assert f'CustomFunctions.associate("{name}"' in fn_js

def test_functions_js_bearer_auth(fn_js):
    assert "Bearer " in fn_js

def test_functions_js_x_license_key(fn_js):
    assert "X-License-Key" in fn_js

def test_functions_js_health_no_api_v1(fn_js):
    # health endpoint must NOT use /api/v1 prefix
    health_fn = re.search(r"async function callAqoeHealth\(\).*?^}", fn_js, re.S | re.M)
    assert health_fn is not None
    assert "/api/v1" not in health_fn.group(0)

def test_functions_js_version_constant(fn_js):
    assert 'const VERSION = "1.0.0"' in fn_js

# ── taskpane.html structure ────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def tp_html():
    path = os.path.join(EXCEL_DIR, "taskpane", "taskpane.html")
    with open(path, encoding="utf-8") as f:
        return f.read()

def test_taskpane_has_base_url_input(tp_html):
    assert 'id="baseUrl"' in tp_html

def test_taskpane_has_api_key_input(tp_html):
    assert 'id="apiKey"' in tp_html

def test_taskpane_has_save_button(tp_html):
    assert 'id="btnSave"' in tp_html

def test_taskpane_has_test_button(tp_html):
    assert 'id="btnTest"' in tp_html

def test_taskpane_has_status_div(tp_html):
    assert 'id="statusMsg"' in tp_html

# ── taskpane.js structure ──────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def tp_js():
    path = os.path.join(EXCEL_DIR, "taskpane", "taskpane.js")
    with open(path, encoding="utf-8") as f:
        return f.read()

def test_taskpane_js_office_onready(tp_js):
    assert "Office.onReady" in tp_js

def test_taskpane_js_saves_to_localstorage(tp_js):
    assert "localStorage.setItem" in tp_js

def test_taskpane_js_reads_from_localstorage(tp_js):
    assert "localStorage.getItem" in tp_js

def test_taskpane_js_calls_health_endpoint(tp_js):
    assert '"/health"' in tp_js

def test_taskpane_js_url_validation(tp_js):
    assert "new URL(" in tp_js

# ── manifest.xml structure ─────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def manifest():
    path = os.path.join(EXCEL_DIR, "manifest.xml")
    with open(path, encoding="utf-8") as f:
        return f.read()

def test_manifest_has_custom_functions_namespace(manifest):
    assert "CustomFunctions" in manifest

def test_manifest_has_aqoe_namespace(manifest):
    assert "AQOE" in manifest

def test_manifest_references_functions_json(manifest):
    assert "functions.json" in manifest

def test_manifest_references_functions_js(manifest):
    assert "functions.js" in manifest

def test_manifest_taskpane_url(manifest):
    assert "taskpane.html" in manifest
