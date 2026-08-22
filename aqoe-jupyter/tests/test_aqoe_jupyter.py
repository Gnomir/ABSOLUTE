# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Jupyter integration.
Validates Python source + setup.cfg + notebook without requiring Jupyter.
Plus behavioral tests for screen_smiles_core against a mocked AQOE API
(IPython is not installed in this environment, so the aqoe_screen magic
method itself can't be exercised directly -- see aqoe_magic.py's own
comment on why the core logic is a standalone, injectable function).
"""
import json
import sys
from pathlib import Path

ROOT    = Path(__file__).parent.parent
PKG     = ROOT / "aqoe_jupyter"
sys.path.insert(0, str(PKG))
MAGIC   = PKG  / "aqoe_magic.py"
KERNEL  = PKG  / "aqoe_kernel.py"
WIDGETS = PKG  / "widgets.py"
INIT    = PKG  / "__init__.py"
SETUP   = ROOT / "setup.cfg"
NB      = ROOT / "notebooks" / "quickstart.ipynb"


def _magic():   return MAGIC.read_text(encoding="utf-8")
def _kernel():  return KERNEL.read_text(encoding="utf-8")
def _widgets(): return WIDGETS.read_text(encoding="utf-8")
def _init():    return INIT.read_text(encoding="utf-8")
def _setup():   return SETUP.read_text(encoding="utf-8")
def _nb():      return NB.read_text(encoding="utf-8")


# ── File existence ────────────────────────────────────────────────────────────

def test_magic_py_exists():         assert MAGIC.exists()
def test_kernel_py_exists():        assert KERNEL.exists()
def test_widgets_py_exists():       assert WIDGETS.exists()
def test_init_py_exists():          assert INIT.exists()
def test_setup_cfg_exists():        assert SETUP.exists()
def test_quickstart_nb_exists():    assert NB.exists()


# ── aqoe_magic.py structure ───────────────────────────────────────────────────

def test_magic_class_defined():
    assert "class AqoeMagics" in _magic()

def test_load_extension_function():
    assert "load_ipython_extension" in _magic()

def test_compute_magic():    assert "def aqoe_compute"   in _magic()
def test_screen_magic():     assert "def aqoe_screen"    in _magic()
def test_benchmark_magic():  assert "def aqoe_benchmark" in _magic()
def test_certify_magic():    assert "def aqoe_certify"   in _magic()
def test_connect_magic():    assert "def aqoe_connect"   in _magic()

def test_bearer_auth_routing():
    assert "Bearer" in _magic()

def test_license_key_routing():
    assert "X-License-Key" in _magic()

def test_certify_budget_guard():
    m = _magic()
    assert "< 1000" in m and "param_budget" in m

def test_synergy_endpoint():
    assert "synergy/certified-nas" in _magic()

def test_cite_has_mironov():
    assert "Mironov" in _magic()


# ── aqoe_kernel.py structure ──────────────────────────────────────────────────

def test_kernel_language_python():
    assert '"python"' in _kernel()

def test_kernel_banner_has_aqoe():
    assert "AQOE" in _kernel()


# ── widgets.py structure ──────────────────────────────────────────────────────

def test_display_results_and_plot_scores():
    w = _widgets()
    assert "display_results" in w
    assert "plot_scores"     in w


# ── notebooks/quickstart.ipynb ────────────────────────────────────────────────

def test_notebook_has_aqoe_load_ext():
    assert "load_ext aqoe_jupyter" in _nb()


# ── screen_smiles_core behavior (2026-08-22 regression coverage) ───────────────
#
# Before this fix, %%aqoe_screen never called /pharma/screen-smiles at all
# -- it faked a "screen" via one /optimize call per compound with a fake
# MW-proxy input, displaying the resulting Grover amplitude (no relation
# to binding affinity, potency, or toxicity) as "aqoe_score". These tests
# exercise the real, now-extracted core function against a mocked AQOE API
# built from the actual /pharma/screen-smiles hit shape.

from aqoe_magic import screen_smiles_core  # noqa: E402


def test_screen_core_calls_real_endpoint_not_optimize():
    calls = []

    def mock_request(base_url, api_key, method, path, body=""):
        calls.append(path)
        if path == "/pharma/screen-smiles":
            return 200, json.dumps({"hits": [
                {"smiles": "CCO", "candidate_score": 0.72,
                 "binding_energy_kcal_mol": -8.5, "pic50": 6.9, "herg_risk": "LOW"},
            ]})
        return 0, f"unexpected call to {path}"

    rows = screen_smiles_core("http://x", "", "EGFR", 5, ["CCO"], request_fn=mock_request)

    assert calls == ["/pharma/screen-smiles"]
    assert rows[0]["aqoe_score"] == 0.72
    assert rows[0]["binding_energy_kcal_mol"] == -8.5
    assert rows[0]["herg_risk"] == "LOW"


def test_screen_core_sends_correct_payload():
    payloads = []

    def mock_request(base_url, api_key, method, path, body=""):
        payloads.append(json.loads(body))
        return 200, json.dumps({"hits": []})

    screen_smiles_core("http://x", "", "BCR-ABL", 25, ["CCO", "c1ccccc1"], request_fn=mock_request)

    assert payloads[0]["compounds"] == ["CCO", "c1ccccc1"]
    assert payloads[0]["target_protein"] == "BCR-ABL"
    assert payloads[0]["top_hits"] == 25


def test_screen_core_ranks_by_candidate_score():
    def mock_request(base_url, api_key, method, path, body=""):
        b = json.loads(body)
        hits = [{"smiles": s, "candidate_score": (i + 1) * 0.3}
                for i, s in enumerate(b["compounds"])]
        return 200, json.dumps({"hits": hits})

    rows = screen_smiles_core("http://x", "", "EGFR", 5,
                               ["low", "high"], request_fn=mock_request)
    assert [r["smiles"] for r in rows] == ["low", "high"]
    assert [r["rank"] for r in rows] == [1, 2]


def test_screen_core_handles_error_status():
    def mock_request(base_url, api_key, method, path, body=""):
        return 500, "server error"

    result = screen_smiles_core("http://x", "", "EGFR", 5, ["CCO"], request_fn=mock_request)
    assert result is None
