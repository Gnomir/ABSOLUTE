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


# ── AqoeHealth URL construction (2026-08-22 regression coverage) ───────────────
#
# Real bug found manually (no Python-regex sentinel reaches .m/.wl files):
# aqoeUrl[] unconditionally prepends $AqoeEndpoint ("/api/v1") to every
# path, but /health lives at the app root -- confirmed live,
# GET /health -> 200, GET /api/v1/health -> 404. Every Python AQOE client
# (aqoe-galaxy, aqoe-nextflow, aqoe-schrodinger, etc.) special-cases this
# exact endpoint the same way. AqoeHealth[] used to call aqoeGet["/health"]
# (which goes through aqoeUrl[], adding the /api/v1 prefix) -- fixed to a
# new aqoeGetRaw["/health"] that bypasses the prefix via aqoeRawUrl[].
# No Wolfram kernel is available in this test environment, so these are
# still string-level checks -- but they check the actual logical
# relationship (which helper function is used), not just symbol presence.

def test_aqoe_health_uses_raw_url_not_versioned_endpoint():
    k = _kernel()
    # AqoeHealth[] must call aqoeGetRaw, not the versioned aqoeGet
    assert "AqoeHealth[] :=\n  aqoeJSON[aqoeGetRaw[" in k

def test_aqoe_raw_url_bypasses_api_version_prefix():
    k = _kernel()
    raw_url_def = k.split("aqoeRawUrl[path_String] :=")[1].split("\n\n")[0]
    assert "$AqoeEndpoint" not in raw_url_def

def test_aqoe_raw_get_helper_defined():
    assert "aqoeGetRaw[path_String]" in _kernel()


def test_aqoe_credits_uses_real_endpoint():
    """Regression test for a second real bug found alongside the health
    fix: AqoeCredits[] called "/developer/credits", which was never a
    real endpoint at all (confirmed live: 404). The real path is
    /billing/credits/balance."""
    k = _kernel()
    assert 'aqoeGet["/developer/credits"]' not in k
    assert 'aqoeGet["/billing/credits/balance"]' in k
