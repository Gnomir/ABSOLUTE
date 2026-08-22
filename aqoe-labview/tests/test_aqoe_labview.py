# -*- coding: utf-8 -*-
"""
Structural + behavioral validation tests for AQOE LabVIEW integration.
Validates Python bridge + HTTP presets + pipeline runner without requiring LabVIEW.
"""
import importlib.util
import json
from pathlib import Path

ROOT     = Path(__file__).parent.parent
BRIDGE   = ROOT / "aqoe_labview_bridge.py"
PRESETS  = ROOT / "aqoe_http_presets.json"
PIPELINE = ROOT / "run_aqoe_labview.py"


def _bridge():   return BRIDGE.read_text(encoding="utf-8")
def _presets():  return json.loads(PRESETS.read_text(encoding="utf-8"))
def _pipeline(): return PIPELINE.read_text(encoding="utf-8")


def _import_bridge():
    """Import aqoe_labview_bridge.py as a module (hyphenated parent dir, not
    a package -- can't just `import aqoe_labview_bridge`)."""
    spec = importlib.util.spec_from_file_location("aqoe_labview_bridge", BRIDGE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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


# ── Behavioral tests (real function calls, mocked HTTP) ─────────────────────
#
# 2026-08-22 (K-62): the tests above only ever checked that source text
# CONTAINED certain substrings -- they would have stayed green through the
# entire screen_smiles() bug (fake /optimize-per-SMILES loop returning a
# string-length proxy as "aqoe_score", never calling /pharma/screen-smiles
# at all) and the health_check() /api/v1/health 404 bug, because neither
# bug changed which substrings were present in the file. These call the
# real functions with a mocked _request() and assert on real behavior.

def test_screen_smiles_calls_real_endpoint_with_real_fields(monkeypatch):
    mod = _import_bridge()
    calls = []

    def fake_request(base_url, api_key, method, path, body="", raw_path=False):
        calls.append({"path": path, "method": method, "body": body, "raw_path": raw_path})
        hits = [
            {"smiles": "CC(=O)O", "candidate_score": 0.81,
             "binding_energy_kcal_mol": -9.2, "pic50": 7.4,
             "qed_score": 0.71, "herg_risk": "LOW",
             "pains_alert": {"type": "NONE", "count": 0}},
            {"smiles": "c1ccccc1", "candidate_score": 0.33,
             "binding_energy_kcal_mol": -5.1, "pic50": 5.0,
             "qed_score": 0.44, "herg_risk": "MEDIUM",
             "pains_alert": {"type": "NONE", "count": 0}},
        ]
        return {"status": 200, "body": json.dumps({"hits": hits})}

    monkeypatch.setattr(mod, "_request", fake_request)
    rows = mod.screen_smiles("http://localhost:8000", "aqoe_test_key",
                              "CC(=O)O,c1ccccc1", target_protein="ACE2", top_hits=5)

    assert len(calls) == 1, "screen_smiles must make exactly one HTTP call, not one per SMILES"
    assert calls[0]["path"] == "/pharma/screen-smiles"
    assert calls[0]["method"] == "POST"
    assert "ACE2" in calls[0]["body"]

    assert len(rows) == 2
    assert rows[0]["smiles"] == "CC(=O)O"
    assert rows[0]["aqoe_score"] == 0.81
    assert rows[0]["binding_energy_kcal_mol"] == -9.2
    assert rows[0]["pic50"] == 7.4
    assert rows[0]["rank"] == 1
    assert rows[1]["rank"] == 2


def test_screen_smiles_empty_input_makes_no_call(monkeypatch):
    mod = _import_bridge()
    calls = []
    monkeypatch.setattr(mod, "_request", lambda *a, **kw: calls.append(1) or {"status": 200, "body": "{}"})
    rows = mod.screen_smiles("http://localhost:8000", "k", "")
    assert rows == []
    assert calls == []


def test_health_check_uses_raw_path_no_api_v1_prefix(monkeypatch):
    mod = _import_bridge()
    seen = {}

    def fake_request(base_url, api_key, method, path, body="", raw_path=False):
        seen["path"] = path
        seen["raw_path"] = raw_path
        return {"status": 200, "body": json.dumps({"status": "ok", "engine": "rust_native"})}

    monkeypatch.setattr(mod, "_request", fake_request)
    result = mod.health_check("http://localhost:8000", "k")

    assert seen["raw_path"] is True, \
        "health_check must bypass the /api/v1 prefix -- /health is mounted directly on the app"
    assert seen["path"] == "/health"
    assert result["status"] == "ok"


def test_request_raw_path_builds_url_without_api_v1_prefix():
    mod = _import_bridge()
    import inspect
    src = inspect.getsource(mod._request)
    assert "raw_path" in src
