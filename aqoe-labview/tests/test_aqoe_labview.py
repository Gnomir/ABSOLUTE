# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE LabVIEW integration.
Validates Python bridge + HTTP presets + pipeline runner without requiring LabVIEW.
22 tests.
"""
import json
from pathlib import Path

ROOT     = Path(__file__).parent.parent
BRIDGE   = ROOT / "aqoe_labview_bridge.py"
PRESETS  = ROOT / "aqoe_http_presets.json"
PIPELINE = ROOT / "run_aqoe_labview.py"


def _bridge():   return BRIDGE.read_text(encoding="utf-8")
def _presets():  return json.loads(PRESETS.read_text(encoding="utf-8"))
def _pipeline(): return PIPELINE.read_text(encoding="utf-8")


# ── File existence ────────────────────────────────────────────────────────────

def test_bridge_py_exists():        assert BRIDGE.exists()
def test_presets_json_exists():     assert PRESETS.exists()
def test_pipeline_py_exists():      assert PIPELINE.exists()


# ── aqoe_labview_bridge.py — functions ────────────────────────────────────────

def test_health_check_defined():        assert "def health_check"        in _bridge()
def test_compute_amplitude_defined():   assert "def compute_amplitude"   in _bridge()
def test_screen_smiles_defined():       assert "def screen_smiles"       in _bridge()
def test_run_benchmark_defined():       assert "def run_benchmark"       in _bridge()
def test_certify_nas_defined():         assert "def certify_nas"         in _bridge()

def test_bearer_auth_routing():
    assert "Bearer" in _bridge()

def test_license_key_routing():
    assert "X-License-Key" in _bridge()

def test_certify_budget_guard():
    b = _bridge()
    assert "< 1000" in b and "param_budget" in b

def test_synergy_endpoint():
    assert "synergy/certified-nas" in _bridge()

def test_mironov_citation():
    assert "Mironov" in _bridge()

def test_aqoe_endpoint_constant():
    assert '_AQOE_ENDPOINT' in _bridge()
    assert '"/api/v1"' in _bridge()

def test_smiles_csv_format():
    assert "smiles_csv" in _bridge()
    assert ".split(\",\")" in _bridge()


# ── aqoe_http_presets.json ────────────────────────────────────────────────────

def test_presets_version():
    assert _presets()["version"] == "1.0.0"

def test_presets_has_compute_endpoint():
    names = [e["name"] for e in _presets()["endpoints"]]
    assert "compute_amplitude" in names

def test_presets_has_pharma_endpoint():
    names = [e["name"] for e in _presets()["endpoints"]]
    assert "pharma_screen" in names

def test_presets_has_benchmark_endpoint():
    names = [e["name"] for e in _presets()["endpoints"]]
    assert "benchmark_quick" in names

def test_presets_has_certify_endpoint():
    names = [e["name"] for e in _presets()["endpoints"]]
    assert "certify_nas" in names

def test_presets_has_auth_headers():
    auth = _presets()["auth"]
    assert "bearer" in auth
    assert "license_key" in auth


# ── run_aqoe_labview.py ───────────────────────────────────────────────────────

def test_pipeline_has_modes():
    pl = _pipeline()
    assert '"compute"'   in pl
    assert '"screen"'    in pl
    assert '"benchmark"' in pl
    assert '"certify"'   in pl
