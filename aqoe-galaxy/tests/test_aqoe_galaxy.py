# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Galaxy integration.
Validates XML tool definitions + Python wrapper without requiring Galaxy.
22 tests.
"""
from pathlib import Path

TOOLS      = Path(__file__).parent.parent / "tools"
COMPUTE    = TOOLS / "aqoe_compute.xml"
SCREEN     = TOOLS / "aqoe_pharma_screen.xml"
WRAPPER    = TOOLS / "aqoe_wrapper.py"
TOOL_CONF  = TOOLS / "aqoe_tool_conf.xml"


def _compute():   return COMPUTE.read_text(encoding="utf-8")
def _screen():    return SCREEN.read_text(encoding="utf-8")
def _wrapper():   return WRAPPER.read_text(encoding="utf-8")
def _tool_conf(): return TOOL_CONF.read_text(encoding="utf-8")


# ── File existence ────────────────────────────────────────────────────────────

def test_compute_xml_exists():
    assert COMPUTE.exists()

def test_screen_xml_exists():
    assert SCREEN.exists()

def test_wrapper_py_exists():
    assert WRAPPER.exists()

def test_tool_conf_exists():
    assert TOOL_CONF.exists()


# ── aqoe_compute.xml structure ────────────────────────────────────────────────

def test_compute_tool_id():
    assert 'id="aqoe_compute"' in _compute()

def test_compute_tool_version():
    assert 'version="1.0.0"' in _compute()

def test_compute_python_requirement():
    assert "<requirement" in _compute()
    assert "python" in _compute()

def test_compute_qubits_param():
    assert 'name="qubits"' in _compute()

def test_compute_target_param():
    assert 'name="target"' in _compute()

def test_compute_output_tabular():
    assert 'format="tabular"' in _compute()

def test_compute_citation_mironov():
    assert "Mironov" in _compute()


# ── aqoe_pharma_screen.xml structure ──────────────────────────────────────────

def test_screen_tool_id():
    assert 'id="aqoe_pharma_screen"' in _screen()

def test_screen_smiles_input():
    assert 'format="tabular' in _screen()

def test_screen_target_protein_param():
    assert 'name="target_protein"' in _screen()

def test_screen_auc_table_in_help():
    assert "0.913" in _screen()   # EGFR AUC
    assert "0.848" in _screen()   # COX-2 AUC


# ── aqoe_wrapper.py structure ─────────────────────────────────────────────────

def test_wrapper_modes():
    w = _wrapper()
    assert '"compute"'       in w
    assert '"pharma_screen"' in w
    assert '"benchmark"'     in w
    assert '"certify"'       in w

def test_wrapper_bearer_auth():
    assert '"aqoe_"' in _wrapper()
    assert "Bearer" in _wrapper()

def test_wrapper_license_key_auth():
    assert "X-License-Key" in _wrapper()

def test_wrapper_certify_budget_guard():
    assert "< 1000" in _wrapper() and "budget" in _wrapper()

def test_wrapper_synergy_endpoint():
    assert "synergy/certified-nas" in _wrapper()


# ── tool_conf.xml ─────────────────────────────────────────────────────────────

def test_tool_conf_section():
    assert 'id="aqoe"' in _tool_conf()
    assert "aqoe_compute.xml" in _tool_conf()
    assert "aqoe_pharma_screen.xml" in _tool_conf()
