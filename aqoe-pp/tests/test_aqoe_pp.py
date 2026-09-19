"""Structural and logic tests for AQOE Pipeline Pilot components."""
from __future__ import annotations
import json
import os
import sys
import xml.etree.ElementTree as ET
import pytest

PP_DIR = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, PP_DIR)

# ── File existence ────────────────────────────────────────────────────────────

def test_aqoe_http_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "aqoe_http.py"))

def test_screen_py_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_Screen.py"))

def test_screen_xml_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_Screen.xml"))

def test_admet_py_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_ADMET.py"))

def test_admet_xml_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_ADMET.xml"))

def test_compute_py_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_Compute.py"))

def test_compute_xml_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_Compute.xml"))

def test_package_xml_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "package.xml"))

# ── XML descriptor structure ──────────────────────────────────────────────────

def _load_xml(name):
    path = os.path.join(PP_DIR, name)
    return ET.parse(path).getroot()

def _ns_strip(tag: str) -> str:
    """Remove namespace prefix: {http://...}Tag → Tag"""
    return tag.split("}")[-1] if "}" in tag else tag

def _prop_names(root):
    return {el.get("Name") for el in root.iter() if _ns_strip(el.tag) == "Property"}

def _port_names(root):
    return {el.get("Name") for el in root.iter() if _ns_strip(el.tag) == "Port"}

def _find_script(root):
    return next((el for el in root.iter() if _ns_strip(el.tag) == "Script"), None)

def _find_components(root):
    return [el for el in root.iter() if _ns_strip(el.tag) == "Component"]

def test_screen_xml_has_base_url_prop():
    assert "BaseURL" in _prop_names(_load_xml("AQOE_Screen.xml"))

def test_screen_xml_has_api_key_prop():
    assert "APIKey" in _prop_names(_load_xml("AQOE_Screen.xml"))

def test_screen_xml_has_smiles_property_prop():
    assert "SmilesProperty" in _prop_names(_load_xml("AQOE_Screen.xml"))

def test_screen_xml_has_output_and_failed_ports():
    ports = _port_names(_load_xml("AQOE_Screen.xml"))
    assert "Output" in ports
    assert "Failed" in ports

def test_screen_xml_script_path():
    root = _load_xml("AQOE_Screen.xml")
    script = _find_script(root)
    assert script is not None
    assert script.get("Path") == "AQOE_Screen.py"

def test_admet_xml_has_smiles_property():
    assert "SmilesProperty" in _prop_names(_load_xml("AQOE_ADMET.xml"))

def test_admet_xml_has_output_port():
    assert "Output" in _port_names(_load_xml("AQOE_ADMET.xml"))

def test_admet_xml_script_path():
    root = _load_xml("AQOE_ADMET.xml")
    script = _find_script(root)
    assert script is not None
    assert script.get("Path") == "AQOE_ADMET.py"

def test_compute_xml_has_qubit_property():
    assert "QubitProperty" in _prop_names(_load_xml("AQOE_Compute.xml"))

def test_compute_xml_has_amplitude_target():
    assert "AmplitudeTarget" in _prop_names(_load_xml("AQOE_Compute.xml"))

def test_compute_xml_script_path():
    root = _load_xml("AQOE_Compute.xml")
    script = _find_script(root)
    assert script is not None
    assert script.get("Path") == "AQOE_Compute.py"

def test_package_xml_lists_all_four_components():
    root = _load_xml("package.xml")
    paths = {el.get("Path") for el in _find_components(root)}
    assert paths == {"AQOE_Health.py", "AQOE_Screen.py", "AQOE_ADMET.py", "AQOE_Compute.py"}

# ── AqoeHttpClient ────────────────────────────────────────────────────────────

from aqoe_http import AqoeHttpClient

class MockQueue:
    def __init__(self, responses):
        self._q = list(responses)
    def __call__(self, method, url, headers, body):
        return self._q.pop(0) if self._q else (0, "")

def test_bearer_auth_header():
    calls = []
    def capture(method, url, headers, body):
        calls.append(headers)
        return 200, '{"hits":[]}'
    client = AqoeHttpClient("http://x", "aqoe_live_abc", capture)
    client.screen(["CC"])
    assert calls[0].get("Authorization") == "Bearer aqoe_live_abc"
    assert "X-License-Key" not in calls[0]

def test_x_license_key_header():
    calls = []
    def capture(method, url, headers, body):
        calls.append(headers)
        return 200, '{"hits":[]}'
    client = AqoeHttpClient("http://x", "ENTERPRISE-KEY-001", capture)
    client.screen(["CC"])
    assert calls[0].get("X-License-Key") == "ENTERPRISE-KEY-001"
    assert "Authorization" not in calls[0]

def test_no_auth_header_when_empty_key():
    calls = []
    def capture(method, url, headers, body):
        calls.append(headers)
        return 200, '{"hits":[]}'
    client = AqoeHttpClient("http://x", "", capture)
    client.screen(["CC"])
    assert "Authorization" not in calls[0]
    assert "X-License-Key" not in calls[0]

def test_health_returns_true_on_200():
    client = AqoeHttpClient("http://x", "", MockQueue([(200, '{"status":"ok"}')]))
    assert client.health() is True

def test_health_returns_false_on_error():
    client = AqoeHttpClient("http://x", "", MockQueue([(0, "")]))
    assert client.health() is False

def test_screen_parses_hits():
    resp = json.dumps({"hits": [{"smiles": "CC", "ic50_nm": 42.0, "probability": 0.9}]})
    client = AqoeHttpClient("http://x", "", MockQueue([(200, resp)]))
    data = client.screen(["CC"])
    assert data["hits"][0]["ic50_nm"] == 42.0

def test_admet_parses_response():
    resp = json.dumps({"qed": 0.82, "overall_risk": "low"})
    client = AqoeHttpClient("http://x", "", MockQueue([(200, resp)]))
    data = client.admet("CC")
    assert data["qed"] == 0.82

def test_compute_sends_qubits():
    calls = []
    def capture(method, url, headers, body):
        calls.append(json.loads(body) if body else {})
        return 200, '{"status": "success", "engine": "general", "qubit_count": 512, "result": {"probability": 0.95, "quantum_engine": "rust_native"}, "computation_time": 0.001, "confidence": 0.95}'
    client = AqoeHttpClient("http://x", "", capture)
    data = client.compute(512)
    assert calls[0]["engine"] == "general"
    assert calls[0]["qubit_count"] == 512
    assert "target" not in calls[0]
    assert data["result"]["probability"] == 0.95

def test_client_raises_on_http_error():
    client = AqoeHttpClient("http://x", "", MockQueue([(401, "Unauthorized")]))
    with pytest.raises(RuntimeError):
        client.screen(["CC"])

def test_engine_header_set_when_provided():
    """K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode per-request
    header K-319 wired into aqoe-cli/mcp_server."""
    calls = []
    def capture(method, url, headers, body):
        calls.append(headers)
        return 200, '{"hits":[]}'
    client = AqoeHttpClient("http://x", "", capture, engine="wasm_unlimited")
    client.screen(["CC"])
    assert calls[0].get("X-AQOE-Engine-Mode") == "wasm_unlimited"

def test_no_engine_header_when_not_provided():
    calls = []
    def capture(method, url, headers, body):
        calls.append(headers)
        return 200, '{"hits":[]}'
    client = AqoeHttpClient("http://x", "", capture)
    client.screen(["CC"])
    assert "X-AQOE-Engine-Mode" not in calls[0]

# ── run_screen logic ──────────────────────────────────────────────────────────

from AQOE_Screen import run_screen

class MockCompApi:
    def __init__(self, params):
        self._p = params
    def GetPropertyValue(self, name):
        return self._p.get(name, "")

def _make_api(overrides=None):
    defaults = {
        "BaseURL": "http://x", "APIKey": "", "SmilesProperty": "SMILES",
        "TargetProtein": "EGFR", "TopHits": "10", "BatchSize": "100",
    }
    if overrides:
        defaults.update(overrides)
    return MockCompApi(defaults)

def test_run_screen_basic():
    # 2026-08-21: mock now uses the REAL /pharma/screen-smiles hit_entry
    # field names (api/routes/pharma.py) -- the old mock ("qed",
    # "probability", "admet_risk", per-hit "engine") encoded the same
    # wrong assumption as the real bug this fixes (K-35): none of those
    # keys exist on a real hit, so every one silently fell back to its
    # default (0.0/"") on every real call.
    resp = json.dumps({
        "quantum_engine": "rust_native",
        "hits": [{"smiles": "CC", "ic50_nm": 55.0, "qed_score": 0.7,
                   "candidate_score": 0.85, "herg_risk": "LOW"}],
    })
    http = MockQueue([(200, resp)])
    records = [{"SMILES": "CC", "Name": "methane"}]
    out = run_screen(_make_api(), iter(records), http)
    assert len(out) == 1
    assert out[0]["aqoe_ic50_nm"] == 55.0
    assert out[0]["aqoe_qed"] == 0.7
    assert out[0]["aqoe_probability"] == 0.85
    assert out[0]["aqoe_admet_risk"] == "LOW"
    assert out[0]["aqoe_engine"] == "rust_native"

def test_run_screen_missing_smiles_marked_failed():
    records = [{"Name": "no smiles here"}]
    out = run_screen(_make_api(), iter(records), MockQueue([]))
    assert out[0].get("_aqoe_failed") is True

def test_run_screen_empty_smiles_marked_failed():
    records = [{"SMILES": "   ", "Name": "blank"}]
    out = run_screen(_make_api(), iter(records), MockQueue([]))
    assert out[0].get("_aqoe_failed") is True

def test_run_screen_batching():
    api_calls = []
    def http(method, url, headers, body):
        api_calls.append(json.loads(body))
        return 200, '{"hits":[]}'
    api = _make_api({"BatchSize": "2"})
    records = [{"SMILES": f"C{i}"} for i in range(5)]
    run_screen(api, iter(records), http)
    # 5 records / batch_size 2 → 2 full batches + 1 flush = 3 calls
    assert len(api_calls) == 3

def test_run_screen_api_error_gives_zero_scores():
    http = MockQueue([(500, "Internal Server Error")])
    records = [{"SMILES": "CC"}, {"SMILES": "c1ccccc1"}]
    out = run_screen(_make_api(), iter(records), http)
    assert all(r["aqoe_ic50_nm"] == 0.0 for r in out)

def test_run_screen_engine_property_reaches_header():
    """K-320 (19.09.2026, партнер): Engine component property must reach
    the /pharma/screen-smiles request as X-AQOE-Engine-Mode."""
    captured_headers = []
    def http(method, url, headers, body):
        captured_headers.append(headers)
        return 200, '{"hits":[]}'
    api = _make_api({"Engine": "wasm_unlimited"})
    run_screen(api, iter([{"SMILES": "CC"}]), http)
    assert captured_headers[0].get("X-AQOE-Engine-Mode") == "wasm_unlimited"

# ── run_admet logic ───────────────────────────────────────────────────────────

from AQOE_ADMET import run_admet

def test_run_admet_basic():
    # 2026-08-21: mock now uses the REAL /pharma/admet-smiles field names
    # (bbb_class, verdict) -- the old mock ("qed", "overall_risk": "low",
    # "bbb": "yes") encoded the same wrong assumption as the real bug this
    # fixes (K-35): those keys never existed in the real response, so
    # run_admet's data.get(field, "") always silently fell through to "".
    resp = json.dumps({"bbb_class": "CNS+", "verdict": "BORDERLINE"})
    http = MockQueue([(200, resp), (200, resp)])
    records = [{"SMILES": "CC"}, {"SMILES": "c1ccccc1"}]
    out = run_admet(_make_api(), iter(records), http)
    assert len(out) == 2
    assert out[0]["aqoe_bbb"] == "CNS+"
    assert out[0]["aqoe_overall_risk"] == "BORDERLINE"

def test_run_admet_missing_smiles_marked_failed():
    records = [{"Name": "no smiles"}]
    out = run_admet(_make_api(), iter(records), MockQueue([]))
    assert out[0].get("_aqoe_failed") is True

def test_run_admet_all_fields_written():
    resp = json.dumps({
        "bbb_class": "CNS+", "caco2_class": "HIGH",
        "bcs_class": "I", "plasma_protein_binding_pct": 90.0,
        "estimated_half_life_h": 8.0,
        "hepatotoxicity_risk": "LOW", "verdict": "PROMISING",
    })
    http = MockQueue([(200, resp)])
    out = run_admet(_make_api(), iter([{"SMILES": "CC"}]), http)
    expected_keys = {
        "aqoe_bbb", "aqoe_caco2_class", "aqoe_bcs_class",
        "aqoe_ppb_pct", "aqoe_half_life_h", "aqoe_hepatotoxicity_risk", "aqoe_overall_risk",
    }
    assert expected_keys.issubset(out[0].keys())

def test_run_admet_engine_property_reaches_header():
    captured_headers = []
    def http(method, url, headers, body):
        captured_headers.append(headers)
        return 200, '{"bbb_class": "CNS+", "verdict": "BORDERLINE"}'
    api = _make_api({"Engine": "wasm_unlimited"})
    run_admet(api, iter([{"SMILES": "CC"}]), http)
    assert captured_headers[0].get("X-AQOE-Engine-Mode") == "wasm_unlimited"

# ── run_compute logic ─────────────────────────────────────────────────────────

from AQOE_Compute import run_compute

def _make_compute_api(overrides=None):
    defaults = {
        "BaseURL": "http://x", "APIKey": "",
        "QubitProperty": "Qubits", "DefaultQubits": "1024", "AmplitudeTarget": "1.0",
    }
    if overrides:
        defaults.update(overrides)
    return MockCompApi(defaults)

def test_run_compute_basic():
    resp = json.dumps({"status": "success", "engine": "general", "qubit_count": 512,
                        "result": {"probability": 0.9375, "quantum_engine": "rust_native"},
                        "computation_time": 0.001, "confidence": 0.9375})
    http = MockQueue([(200, resp)])
    records = [{"Qubits": 512}]
    out = run_compute(_make_compute_api(), iter(records), http)
    assert out[0]["aqoe_probability"] == 0.9375
    assert out[0]["aqoe_engine"] == "rust_native"

def test_run_compute_uses_default_qubits_when_missing():
    calls = []
    def http(method, url, headers, body):
        calls.append(json.loads(body))
        return 200, '{"status": "success", "engine": "general", "qubit_count": 2048, "result": {"probability": 0.5, "quantum_engine": "wasm"}, "computation_time": 0.001, "confidence": 0.5}'
    records = [{"Name": "no qubits prop"}]
    run_compute(_make_compute_api({"DefaultQubits": "2048"}), iter(records), http)
    assert calls[0]["qubit_count"] == 2048

def test_run_compute_invalid_qubit_value_falls_back():
    calls = []
    def http(method, url, headers, body):
        calls.append(json.loads(body))
        return 200, '{"status": "success", "engine": "general", "qubit_count": 512, "result": {"probability": 0.5, "quantum_engine": "wasm"}, "computation_time": 0.001, "confidence": 0.5}'
    records = [{"Qubits": "not_a_number"}]
    run_compute(_make_compute_api({"DefaultQubits": "512"}), iter(records), http)
    assert calls[0]["qubit_count"] == 512

def test_run_compute_api_error_gives_zero():
    http = MockQueue([(503, "unavailable")])
    records = [{"Qubits": 128}]
    out = run_compute(_make_compute_api(), iter(records), http)
    assert out[0]["aqoe_probability"] == 0.0
    assert out[0]["aqoe_engine"] == "error"

def test_run_compute_engine_property_reaches_header():
    """K-320 (19.09.2026, партнер): the request-choice "Engine" property
    (not to be confused with the per-record aqoe_engine OUTPUT field)
    must reach /optimize as X-AQOE-Engine-Mode."""
    captured_headers = []
    resp = ('{"status": "success", "engine": "general", "qubit_count": 512, '
            '"result": {"probability": 0.9375, "quantum_engine": "rust_native"}, '
            '"computation_time": 0.001, "confidence": 0.9375}')
    def http(method, url, headers, body):
        captured_headers.append(headers)
        return 200, resp
    api = _make_compute_api({"Engine": "rust_native"})
    run_compute(api, iter([{"Qubits": 512}]), http)
    assert captured_headers[0].get("X-AQOE-Engine-Mode") == "rust_native"

# ── AQOE_Health file existence ────────────────────────────────────────────────

def test_health_py_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_Health.py"))

def test_health_xml_exists():
    assert os.path.isfile(os.path.join(PP_DIR, "AQOE_Health.xml"))

# ── AQOE_Health XML structure ─────────────────────────────────────────────────

def test_health_xml_has_base_url_prop():
    assert "BaseURL" in _prop_names(_load_xml("AQOE_Health.xml"))

def test_health_xml_has_api_key_prop():
    assert "APIKey" in _prop_names(_load_xml("AQOE_Health.xml"))

def test_health_xml_has_fail_on_unreachable_prop():
    assert "FailOnUnreachable" in _prop_names(_load_xml("AQOE_Health.xml"))

def test_health_xml_has_output_port():
    assert "Output" in _port_names(_load_xml("AQOE_Health.xml"))

def test_health_xml_no_input_port():
    assert "Input" not in _port_names(_load_xml("AQOE_Health.xml"))

def test_health_xml_script_path():
    script = _find_script(_load_xml("AQOE_Health.xml"))
    assert script is not None
    assert script.get("Path") == "AQOE_Health.py"

def test_package_xml_includes_health_component():
    root = _load_xml("package.xml")
    paths = {el.get("Path") for el in _find_components(root)}
    assert "AQOE_Health.py" in paths

# ── run_health logic ──────────────────────────────────────────────────────────

from AQOE_Health import run_health

def _make_health_api(overrides=None):
    defaults = {"BaseURL": "http://x", "APIKey": "", "FailOnUnreachable": "true"}
    if overrides:
        defaults.update(overrides)
    return MockCompApi(defaults)

def test_run_health_success():
    resp = json.dumps({"status": "ok", "engine": "rust_native", "version": "1.0.0"})
    result = run_health(_make_health_api(), MockQueue([(200, resp)]))
    assert result["aqoe_reachable"] is True
    assert result["aqoe_status"] == "ok"
    assert result["aqoe_engine"] == "rust_native"

def test_run_health_unreachable():
    result = run_health(_make_health_api(), MockQueue([(0, "")]))
    assert result["aqoe_reachable"] is False
    assert result["aqoe_status"] != "ok"

def test_run_health_http_4xx():
    result = run_health(_make_health_api(), MockQueue([(401, "Unauthorized")]))
    assert result["aqoe_reachable"] is False
    assert "401" in result["aqoe_status"]

def test_run_health_url_in_result():
    result = run_health(_make_health_api(), MockQueue([(0, "")]))
    assert result["aqoe_url"] == "http://x"

def test_run_health_bearer_auth_sent():
    calls = []
    def http(method, url, headers, body):
        calls.append(headers)
        return 200, '{"status":"ok"}'
    run_health(_make_health_api({"APIKey": "aqoe_live_abc"}), http)
    assert calls[0].get("Authorization") == "Bearer aqoe_live_abc"

def test_run_health_empty_response_still_ok():
    result = run_health(_make_health_api(), MockQueue([(200, "")]))
    assert result["aqoe_reachable"] is True
    assert result["aqoe_status"] == "ok"

# ── install_components.py structure ──────────────────────────────────────────

def test_installer_includes_health_files():
    path = os.path.join(PP_DIR, "install_components.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    assert "AQOE_Health.py" in src
    assert "AQOE_Health.xml" in src

def test_installer_includes_all_component_files():
    path = os.path.join(PP_DIR, "install_components.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    for name in ["AQOE_Screen.py", "AQOE_ADMET.py", "AQOE_Compute.py", "aqoe_http.py"]:
        assert name in src

# ── Screen ApplyLipinski param ────────────────────────────────────────────────

def test_run_screen_apply_lipinski_passed_to_client():
    calls = []
    def http(method, url, headers, body):
        calls.append(json.loads(body))
        return 200, '{"hits":[]}'
    api = _make_api({"ApplyLipinski": "true"})
    run_screen(api, iter([{"SMILES": "CC"}]), http)
    assert calls[0].get("apply_lipinski_filter") is True

def test_run_screen_lipinski_false_by_default():
    calls = []
    def http(method, url, headers, body):
        calls.append(json.loads(body))
        return 200, '{"hits":[]}'
    run_screen(_make_api(), iter([{"SMILES": "CC"}]), http)
    assert calls[0].get("apply_lipinski_filter") is False

def test_run_screen_positional_fallback_when_smiles_not_in_hits():
    # API returns hits without matching SMILES key → fallback to index
    hits = [{"smiles": "CANONICAL_CC", "ic50_nm": 99.0, "probability": 0.95, "qed": 0.8, "admet_risk": "low", "engine": "wasm"}]
    resp = json.dumps({"hits": hits})
    http = MockQueue([(200, resp)])
    records = [{"SMILES": "CC"}]  # input SMILES differs from canonical in response
    out = run_screen(_make_api(), iter(records), http)
    assert out[0]["aqoe_ic50_nm"] == 99.0
