"""
Self-Healing Pipeline API Endpoint
====================================

Exposes the SelfHealingPipeline (Judge→Smith→Exorcist) as an HTTP endpoint
that A.B.S.O.L.U.T.E. can call via holomisha_client.run_self_healing().

Endpoints:
  POST /v1/security/heal        — run full 3-phase self-healing pipeline
  GET  /v1/security/heal/status — last pipeline run summary + capabilities
"""
from __future__ import annotations

import hashlib
import importlib.util
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Request

router = APIRouter()

# ── Lazy-load SelfHealingPipeline ─────────────────────────────────────────────

_CORE_DIR = Path(__file__).resolve().parent.parent.parent / "server" / "core"


def _load_pipeline():
    """Load SelfHealingPipeline via spec_from_file_location."""
    spec = importlib.util.spec_from_file_location(
        "_shp", _CORE_DIR / "self_healing_pipeline.py"
    )
    if spec is None or spec.loader is None:
        raise ImportError("Cannot load self_healing_pipeline")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod.SelfHealingPipeline


# ── Cached last-run summary ────────────────────────────────────────────────────

_last_heal: Optional[Dict[str, Any]] = None


# ── Importable runner (for direct-transport in holomisha_client) ───────────────

async def run_self_healing(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run SelfHealingPipeline from a payload dict.

    Called by:
      - POST /v1/security/heal (HTTP transport)
      - holomisha_client._heal_via_direct() (direct transport)

    Payload keys (all optional):
      adapter_results     — list of adapter finding dicts (from Scout/Sentinel/…)
      findings_override   — list of finding dicts (skip JudgeAdapter phase 1)
      heal_id             — UUID string for tracing
    """
    global _last_heal

    heal_id  = payload.get("heal_id") or str(uuid.uuid4())
    t0       = time.perf_counter()

    try:
        Pipeline = _load_pipeline()
        pipeline = Pipeline()
        result = pipeline.run(
            adapter_results    = payload.get("adapter_results"),
            findings_override  = payload.get("findings_override"),
        )
    except Exception as exc:
        # Return a well-formed stub so callers always get consistent shape
        stub_hash = hashlib.sha256(heal_id.encode()).hexdigest()
        result = {
            "pipeline":         "SelfHealingPipeline",
            "pipeline_id":      heal_id,
            "started_at":       time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "elapsed_ms":       0.0,
            "phase1_judge":     {},
            "phase2_smith":     {},
            "phase3_exorcist":  {},
            "proof_chain_root": stub_hash,
            "heal_approved":    False,
            "verdict":          "UNKNOWN",
            "risk_score":       0.0,
            "patches_count":    0,
            "patches_approved": 0,
            "patches_rejected": 0,
            "overall_status":   "NOTHING_TO_VERIFY",
            "complexity":       "O(N)",
            "_stub":            True,
            "_stub_reason":     f"pipeline_error: {exc}",
        }

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
    result["heal_id"]    = heal_id
    result["elapsed_ms"] = elapsed_ms

    _last_heal = result
    return result


# ── POST /v1/security/heal ────────────────────────────────────────────────────

@router.post("/security/heal")
async def heal_endpoint(request: Request):
    """
    Run the Self-Healing Pipeline (Judge → Smith → Exorcist).

    Body (JSON, all fields optional):
      {
        "adapter_results":  [ ... ],    // findings from Scout/Sentinel/…
        "findings_override": [ ... ],   // skip Judge phase, feed Smith directly
        "heal_id": "uuid-string"        // for tracing
      }
    """
    try:
        payload = await request.json()
    except Exception:
        payload = {}

    result = await run_self_healing(payload)
    return result


# ── GET /v1/security/heal/status ──────────────────────────────────────────────

@router.get("/security/heal/status")
async def heal_status():
    """
    Return the last Self-Healing Pipeline run summary and pipeline capabilities.
    Public — no auth required.
    """
    pipeline_meta: Dict[str, Any] = {
        "pipeline":     "SelfHealingPipeline",
        "phases":       3,
        "phase_names":  ["JudgeAdapter", "SmithAdapter", "ExorcistAdapter"],
        "proof_chain":  "SHA-256(pipeline_id|phase1_seal|phase2_proof_hash|phase3_seal)",
        "complexity":   "O(N)",
        "adapters_dir": "holomisha/server/adapters/",
    }

    try:
        Pipeline = _load_pipeline()
        meta = Pipeline().to_dict()
        pipeline_meta.update(meta)
    except Exception:
        pipeline_meta["_adapters_available"] = False

    return {
        "service":         "A.B.S.O.L.U.T.E. Self-Healing Pipeline",
        "version":         "1.0.0",
        "pipeline":        pipeline_meta,
        "last_heal": {
            "heal_id":        _last_heal.get("heal_id")        if _last_heal else None,
            "pipeline_id":    _last_heal.get("pipeline_id")    if _last_heal else None,
            "verdict":        _last_heal.get("verdict")         if _last_heal else None,
            "heal_approved":  _last_heal.get("heal_approved")  if _last_heal else None,
            "overall_status": _last_heal.get("overall_status") if _last_heal else None,
            "patches_count":  _last_heal.get("patches_count")  if _last_heal else None,
            "risk_score":     _last_heal.get("risk_score")     if _last_heal else None,
            "elapsed_ms":     _last_heal.get("elapsed_ms")     if _last_heal else None,
        } if _last_heal else None,
    }
