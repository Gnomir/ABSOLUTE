# -*- coding: utf-8 -*-
"""
Structural validation tests for AQOE Galaxy integration.
Validates XML tool definitions + Python wrapper without requiring Galaxy.
Plus behavioral tests for mode_pharma_screen against a mocked AQOE API.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

TOOLS      = Path(__file__).parent.parent / "tools"
COMPUTE    = TOOLS / "aqoe_compute.xml"
SCREEN     = TOOLS / "aqoe_pharma_screen.xml"
WRAPPER    = TOOLS / "aqoe_wrapper.py"
TOOL_CONF  = TOOLS / "aqoe_tool_conf.xml"

sys.path.insert(0, str(TOOLS))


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


# ── mode_pharma_screen behavior (2026-08-22 regression coverage) ───────────────
#
# Before this fix, mode_pharma_screen fetched the real /pharma/screen-smiles
# response and then completely ignored it, instead firing one extra,
# unrelated /optimize call per compound with a fake "MW proxy" input and
# using that call's amplitude as "aqoe_score" -- a number with no relation
# to binding affinity, potency, or toxicity. These tests exercise the real
# code path (not just string-matching the source) against a mocked AQOE API
# built from the actual /pharma/screen-smiles hit shape
# (api/routes/pharma.py's hit_entry, verified against a live deployment
# during the K-52..K-54 VQE table audit this same session).

import aqoe_wrapper  # noqa: E402


def _make_screen_args(tmp_path, input_rows, mock_hits):
    """Builds an argparse.Namespace like the real CLI would, and a
    mocked aqoe_wrapper._request that returns mock_hits for
    /pharma/screen-smiles and errors for anything else (so a leftover
    /optimize call, if the bug regresses, fails loudly instead of
    silently succeeding)."""
    in_csv = tmp_path / "compounds.csv"
    with open(in_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["smiles", "name"])
        for row in input_rows:
            w.writerow(row)

    calls = []

    def _mock_request(base_url, api_key, method, path, body=""):
        calls.append(path)
        if path == "/pharma/screen-smiles":
            return 200, json.dumps({"quantum_engine": "rust_native", "hits": mock_hits})
        return 0, f"unexpected call to {path} -- mode_pharma_screen must not call /optimize"

    args = argparse.Namespace(
        input=str(in_csv),
        output=str(tmp_path / "out.tsv"),
        base_url="http://localhost:8000",
        api_key="",
        target_protein="EGFR",
        top_hits=10,
    )
    return args, _mock_request, calls


def test_pharma_screen_uses_real_hit_fields_not_optimize(tmp_path, monkeypatch):
    mock_hits = [
        {"smiles": "CCO", "candidate_score": 0.72, "binding_energy_kcal_mol": -8.5,
         "pic50": 6.9, "herg_risk": "LOW"},
    ]
    args, mock_request, calls = _make_screen_args(
        tmp_path, [("CCO", "ethanol")], mock_hits)
    monkeypatch.setattr(aqoe_wrapper, "_request", mock_request)

    aqoe_wrapper.mode_pharma_screen(args)

    # The bug this regresses: mode_pharma_screen used to call /optimize once
    # per compound in addition to /pharma/screen-smiles. Only the real
    # screening endpoint should ever be called now.
    assert calls == ["/pharma/screen-smiles"]

    with open(args.output, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    header, data_row = rows[0], rows[1]
    assert header == ["rank", "name", "smiles", "aqoe_score",
                       "binding_energy_kcal_mol", "pic50", "herg_risk", "engine"]
    assert data_row[1] == "ethanol"
    assert data_row[2] == "CCO"
    assert float(data_row[3]) == 0.72          # aqoe_score == real candidate_score
    assert float(data_row[4]) == -8.5          # real binding_energy_kcal_mol
    assert data_row[6] == "LOW"                # real herg_risk
    assert data_row[7] == "rust_native"        # real per-batch quantum_engine


def test_pharma_screen_ranks_by_candidate_score(tmp_path, monkeypatch):
    mock_hits = [
        {"smiles": "C1", "candidate_score": 0.30},
        {"smiles": "C2", "candidate_score": 0.90},
        {"smiles": "C3", "candidate_score": 0.60},
    ]
    args, mock_request, _ = _make_screen_args(
        tmp_path, [("C1", "a"), ("C2", "b"), ("C3", "c")], mock_hits)
    monkeypatch.setattr(aqoe_wrapper, "_request", mock_request)

    aqoe_wrapper.mode_pharma_screen(args)

    with open(args.output, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter="\t"))[1:]
    assert [r[1] for r in rows] == ["b", "c", "a"]  # highest candidate_score first


def test_pharma_screen_missing_hit_defaults_to_zero(tmp_path, monkeypatch):
    """A compound sent to the API but absent from the top_hits response
    (e.g. filtered out server-side) must not crash -- it gets a 0.0
    default, not a KeyError."""
    args, mock_request, _ = _make_screen_args(
        tmp_path, [("CCO", "ethanol")], mock_hits=[])
    monkeypatch.setattr(aqoe_wrapper, "_request", mock_request)

    aqoe_wrapper.mode_pharma_screen(args)

    with open(args.output, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    assert float(rows[1][3]) == 0.0
