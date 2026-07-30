#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
aqoe_labview_bridge.py — Python bridge for LabVIEW Python Node (LabVIEW 2018+)
Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA

LabVIEW integration via the built-in Python Node VI.
Place this file in your LabVIEW project directory.

LabVIEW Python Node configuration:
  Module path:  /path/to/aqoe_labview_bridge.py
  Function:     compute_amplitude
  Arguments:    [base_url (str), api_key (str), qubits (int), target (float)]
  Return type:  Dict (mapped to LabVIEW cluster via JSON)

Alternatively, use LabVIEW System Exec VI to call run_aqoe_labview.py.
"""
import json
from typing import Any, Dict, List

_AQOE_ENDPOINT = "/api/v1"
_DEFAULT_BASE_URL = "http://localhost:8000"


def _headers(api_key: str) -> dict:
    if api_key.startswith("aqoe_"):
        return {"Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"}
    return {"X-License-Key": api_key,
            "Content-Type": "application/json"}


def _request(base_url: str, api_key: str, method: str, path: str,
             body: str = "") -> Dict[str, Any]:
    try:
        import requests as _req
    except ImportError:
        return {"error": "requests not installed. Run: pip install requests",
                "status": 0}
    url = base_url.rstrip("/") + _AQOE_ENDPOINT + path
    h   = _headers(api_key)
    try:
        if method == "GET":
            r = _req.get(url, headers=h, timeout=30)
        else:
            r = _req.post(url, headers=h, data=body.encode(), timeout=30)
        return {"status": r.status_code, "body": r.text}
    except Exception as e:
        return {"error": str(e), "status": 0}


# ── Public functions callable from LabVIEW Python Node ───────────────────────

def health_check(base_url: str = _DEFAULT_BASE_URL,
                 api_key: str = "") -> Dict[str, Any]:
    """GET /health — check AQOE API status."""
    resp = _request(base_url, api_key, "GET", "/health")
    if resp.get("status") == 200:
        return json.loads(resp["body"])
    return resp


def compute_amplitude(base_url: str, api_key: str,
                      qubits: int, target: float = 1.0) -> Dict[str, Any]:
    """
    POST /optimize — O(1) amplitude via cos²(2εθ).
    Returns dict: {probability, engine, computation_ms, status}.
    LabVIEW: wire result to Unflatten From JSON to get cluster.
    """
    body = json.dumps({"qubits": int(qubits), "target": float(target)})
    resp = _request(base_url, api_key, "POST", "/optimize", body)
    if resp.get("status") == 200:
        data = json.loads(resp["body"])
        return {
            "probability":    float(data.get("probability", 0.0)),
            "engine":         str(data.get("engine", "unknown")),
            "computation_ms": float(data.get("computation_ms", 0.0)),
            "status":         200,
        }
    return resp


def screen_smiles(base_url: str, api_key: str,
                  smiles_csv: str,
                  target_protein: str = "EGFR",
                  top_hits: int = 10) -> List[Dict[str, Any]]:
    """
    Screen SMILES via O(1) amplitude scoring.
    smiles_csv: comma-separated SMILES (LabVIEW Join Strings → comma delimiter).
    Returns list of {rank, smiles, aqoe_score} sorted by score descending.
    """
    smiles_list = [s.strip() for s in smiles_csv.split(",") if s.strip()]
    if not smiles_list:
        return []
    rows = []
    for smi in smiles_list:
        mw_proxy = max(1, min(1023, 50 + len(smi) * 3))
        qbody    = json.dumps({"qubits": mw_proxy, "target": 1.0})
        resp     = _request(base_url, api_key, "POST", "/optimize", qbody)
        prob     = json.loads(resp["body"]).get("probability", 0.0) \
                   if resp.get("status") == 200 else 0.0
        rows.append({"smiles": smi, "aqoe_score": float(prob)})
    rows.sort(key=lambda x: -x["aqoe_score"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def run_benchmark(base_url: str = _DEFAULT_BASE_URL,
                  api_key: str = "") -> Dict[str, Any]:
    """GET /benchmark/quick — engine throughput metrics."""
    resp = _request(base_url, api_key, "GET", "/benchmark/quick")
    if resp.get("status") == 200:
        return json.loads(resp["body"])
    return resp


def certify_nas(base_url: str, api_key: str,
                param_budget: int = 1_000_000,
                task_type: str = "nlp",
                target: str = "balanced") -> Dict[str, Any]:
    """
    POST /synergy/certified-nas — EU AI Act certified NAS.
    param_budget must be >= 1000.
    Returns certification dict or {"error": ..., "status": 0} on failure.
    """
    if int(param_budget) < 1000:
        return {"error": f"param_budget must be >= 1000 (got {param_budget})",
                "status": 0}
    body = json.dumps({
        "param_budget":         int(param_budget),
        "task_type":            str(task_type),
        "target":               str(target),
        "eu_ai_act_compliance": True,
    })
    resp = _request(base_url, api_key, "POST", "/synergy/certified-nas", body)
    if resp.get("status") == 200:
        return json.loads(resp["body"])
    return resp
