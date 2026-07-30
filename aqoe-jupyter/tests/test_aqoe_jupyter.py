# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Jupyter integration.
Validates Python source + setup.cfg + notebook without requiring Jupyter.
22 tests.
"""
from pathlib import Path

ROOT    = Path(__file__).parent.parent
PKG     = ROOT / "aqoe_jupyter"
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
