# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Mathematica paclet.
Validates .m package + PacletInfo.wl + notebook without requiring Mathematica.
22 tests.
"""
from pathlib import Path

ROOT    = Path(__file__).parent.parent
KERNEL  = ROOT / "Kernel" / "AQOE.m"
PACLET  = ROOT / "PacletInfo.wl"
NB      = ROOT / "Documentation" / "QuickStart.nb"


def _kernel():  return KERNEL.read_text(encoding="utf-8")
def _paclet():  return PACLET.read_text(encoding="utf-8")
def _nb():      return NB.read_text(encoding="utf-8")


# ── File existence ────────────────────────────────────────────────────────────

def test_kernel_m_exists():        assert KERNEL.exists()
def test_paclet_info_exists():     assert PACLET.exists()
def test_quickstart_nb_exists():   assert NB.exists()


# ── AQOE.m — package structure ────────────────────────────────────────────────

def test_package_begin():
    assert 'BeginPackage["AQOE`"]' in _kernel()

def test_package_end():
    assert "EndPackage[]" in _kernel()

def test_version_constant():
    assert '$AqoeVersion' in _kernel()
    assert '"1.0.0"' in _kernel()

def test_endpoint_constant():
    assert '$AqoeEndpoint' in _kernel()
    assert '"/api/v1"' in _kernel()


# ── Public functions ───────────────────────────────────────────────────────────

def test_aqoe_connect_defined():    assert "AqoeConnect"   in _kernel()
def test_aqoe_compute_defined():    assert "AqoeCompute"   in _kernel()
def test_aqoe_screen_defined():     assert "AqoeScreen"    in _kernel()
def test_aqoe_benchmark_defined():  assert "AqoeBenchmark" in _kernel()
def test_aqoe_certify_defined():    assert "AqoeCertify"   in _kernel()
def test_aqoe_health_defined():     assert "AqoeHealth"    in _kernel()
def test_aqoe_cite_defined():       assert "AqoeCite"      in _kernel()


# ── Auth routing ──────────────────────────────────────────────────────────────

def test_bearer_auth_routing():
    assert '"Bearer "' in _kernel() or "Bearer " in _kernel()

def test_license_key_routing():
    assert "X-License-Key" in _kernel()


# ── certify budget guard ──────────────────────────────────────────────────────

def test_certify_budget_guard():
    k = _kernel()
    assert "paramBudget < 1000" in k or "param_budget < 1000" in k

def test_synergy_endpoint():
    assert "synergy/certified-nas" in _kernel()

def test_cite_has_mironov():
    assert "Mironov" in _kernel()


# ── PacletInfo.wl ─────────────────────────────────────────────────────────────

def test_paclet_name_aqoe():
    assert '"Name" -> "AQOE"' in _paclet() or '"Name"           -> "AQOE"' in _paclet()

def test_paclet_version():
    assert '"Version"' in _paclet() and '"1.0.0"' in _paclet()

def test_wolfram_version_declared():
    assert '"WolframVersion"' in _paclet()
