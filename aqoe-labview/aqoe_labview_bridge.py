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
             body: str = "", raw_path: bool = False) -> Dict[str, Any]:
    """raw_path=True bypasses the _AQOE_ENDPOINT ("/api/v1") prefix -- needed
    for /health, which is mounted directly on the FastAPI app
    (api/gateway.py `@app.get("/health")`), not under an /api/v1 router."""
    try:
        import requests as _req
    except ImportError:
        return {"error": "requests not installed. Run: pip install requests",
                "status": 0}
    prefix = "" if raw_path else _AQOE_ENDPOINT
    url = base_url.rstrip("/") + prefix + path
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
    """GET /health — check AQOE API status.

    2026-08-22 fix (K-62): this used to go through _request()'s automatic
    "/api/v1" prefix, hitting the nonexistent /api/v1/health -- confirmed
    live: /api/v1/health -> 404, /health -> 200 (health is mounted directly
    on the app, not under the /api/v1 router, api/gateway.py `@app.get
    ("/health")`). health_check() 404'd on every real call.
    """
    resp = _request(base_url, api_key, "GET", "/health", raw_path=True)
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
    Screen SMILES via the real /pharma/screen-smiles cascade (Lipinski +
    ADMET + O(1) amplitude binding estimate + PAINS), not a raw amplitude
    proxy. smiles_csv: comma-separated SMILES (LabVIEW Join Strings ->
    comma delimiter). Returns hits sorted by candidate_score descending,
    with {rank, smiles, aqoe_score, binding_energy_kcal_mol, pic50,
    qed_score, herg_risk} per hit.

    2026-08-22 fix (K-62/K-55-class bug): this used to call POST /optimize
    once per SMILES with "qubits = 50 + len(smiles)*3" as a fake
    molecular-weight proxy, and returned that raw O(1) probability as
    "aqoe_score" -- no real chemistry (no Lipinski, no ADMET, no binding
    estimate) ever ran. Same root cause as the aqoe-galaxy (K-55) and
    aqoe-nextflow (K-56) bugs: real screening data was already available
    from the correct endpoint and was never used.
    """
    smiles_list = [s.strip() for s in smiles_csv.split(",") if s.strip()]
    if not smiles_list:
        return []
    body = json.dumps({"compounds": smiles_list, "target_protein": target_protein,
                        "top_hits": int(top_hits)})
    resp = _request(base_url, api_key, "POST", "/pharma/screen-smiles", body)
    if resp.get("status") != 200:
        return []
    hits = json.loads(resp["body"]).get("hits", [])
    rows = [{
        "smiles": h.get("smiles", ""),
        "aqoe_score": float(h.get("candidate_score", 0.0)),
        "binding_energy_kcal_mol": float(h.get("binding_energy_kcal_mol", 0.0)),
        "pic50": float(h.get("pic50", 0.0)),
        "qed_score": float(h.get("qed_score", 0.0)),
        "herg_risk": h.get("herg_risk", "unknown"),
    } for h in hits]
    rows.sort(key=lambda x: -x["aqoe_score"])
    rows = rows[:top_hits]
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
