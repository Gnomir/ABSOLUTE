"""
AQOE StarDrop REST adapter for Optibrium StarDrop.

StarDrop provides multi-parameter optimization (MPO) scoring via configurable
scoring profiles. Each profile combines ADME/Tox/efficacy parameters using
desirability functions to produce a single MPO score (0–1).

Workflow:
  1. AQOE screens a library — selects top binders by O(1) amplitude
  2. StarDrop scores the hits with a pharma MPO profile
  3. Result: each hit has both AQOE binding score and StarDrop MPO score
     for dual-criteria compound selection

StarDrop REST API: http://your-stardrop-server/api/v1
Auth: X-API-Key header
Requires: StarDrop 7.0+ with REST Server enabled
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import HttpFunc, _default_http

_API = "/api/v1"


class StarDropClient:
    """
    REST client for Optibrium StarDrop HTTP Server.

    Args:
        base_url: StarDrop server URL (default: http://localhost:9000)
        api_key:  X-API-Key value (env: STARDROP_API_KEY)
        http_fn:  Injectable transport for testing
    """

    def __init__(
        self,
        base_url: str = "http://localhost:9000",
        api_key: str = "",
        http_fn: Optional[HttpFunc] = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._key = api_key or os.environ.get("STARDROP_API_KEY", "")
        self._http = http_fn or _default_http

    def _url(self, path: str) -> str:
        return f"{self._base}{_API}{path}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._key:
            h["X-API-Key"] = self._key
        return h

    def health(self) -> bool:
        """Return True if StarDrop REST server is reachable."""
        try:
            st, body = self._http("GET", self._url("/health"), self._headers(), "")
            if st != 200:
                return False
            return json.loads(body).get("status") == "ok"
        except Exception:
            return False

    def list_profiles(self) -> List[Dict[str, Any]]:
        """List available MPO scoring profiles."""
        st, body = self._http("GET", self._url("/profiles"), self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("profiles", [])

    def get_profile(self, profile_id: str) -> Dict[str, Any]:
        """Return profile detail: name, parameters, weights, thresholds."""
        st, body = self._http(
            "GET", self._url(f"/profiles/{profile_id}"), self._headers(), ""
        )
        if st != 200:
            raise RuntimeError(
                f"StarDrop profile '{profile_id}' not found: HTTP {st}"
            )
        return json.loads(body)

    def score_compounds(
        self,
        smiles_list: List[str],
        profile_id: str,
        compound_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Score compounds with an MPO profile.

        Args:
            smiles_list:   List of SMILES strings
            profile_id:    StarDrop MPO profile identifier
            compound_ids:  Optional list of IDs (defaults to cpd_0, cpd_1, ...)

        Returns:
            List of score dicts:
            [{id, smiles, mpo_score, desirability, individual_scores: {param: float}}]
        """
        if not smiles_list:
            return []

        ids = compound_ids or [f"cpd_{i}" for i in range(len(smiles_list))]
        compounds = [
            {"id": cid, "smiles": smi}
            for cid, smi in zip(ids, smiles_list)
        ]
        payload = json.dumps({"profile_id": profile_id, "compounds": compounds})
        st, body = self._http("POST", self._url("/scores"), self._headers(), payload)
        if st != 200:
            raise RuntimeError(
                f"StarDrop scoring failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("scores", [])


# ── High-level helper ─────────────────────────────────────────────────────────


def enrich_with_stardrop(
    hits: List[Dict[str, Any]],
    profile_id: str,
    base_url: str = "http://localhost:9000",
    api_key: str = "",
    http_fn: Optional[HttpFunc] = None,
    log_fn=None,
) -> List[Dict[str, Any]]:
    """
    Enrich AQOE hits with StarDrop MPO scores.

    Adds per-hit keys:
      stardrop_mpo_score   – composite MPO score (0–1, higher is better)
      stardrop_desirability – "excellent" / "good" / "acceptable" / "poor"
      stardrop_scores      – dict of individual parameter scores

    Hits with no SMILES or StarDrop failure keep original keys (no stardrop_* fields added).
    """
    if log_fn is None:
        log_fn = lambda m: None

    if not hits:
        return hits

    client = StarDropClient(base_url=base_url, api_key=api_key, http_fn=http_fn)
    smiles_list = [h.get("smiles", "") for h in hits]
    ids = [h.get("id", f"cpd_{i}") for i, h in enumerate(hits)]

    try:
        scored = client.score_compounds(smiles_list, profile_id, compound_ids=ids)
    except RuntimeError as exc:
        log_fn(f"[stardrop] WARNING: scoring failed: {exc}")
        return hits

    score_by_id = {s["id"]: s for s in scored}

    enriched = []
    for hit in hits:
        out = dict(hit)
        hit_id = hit.get("id", "")
        sd = score_by_id.get(hit_id)
        if sd:
            mpo = sd.get("mpo_score", 0.0)
            out["stardrop_mpo_score"] = mpo
            out["stardrop_desirability"] = sd.get("desirability", _desirability_label(mpo))
            out["stardrop_scores"] = sd.get("individual_scores", {})
        enriched.append(out)

    enriched.sort(key=lambda r: r.get("stardrop_mpo_score", 0.0), reverse=True)
    log_fn(f"[stardrop] enriched {len(enriched)} hits with MPO profile '{profile_id}'")
    return enriched


def _desirability_label(mpo: float) -> str:
    if mpo >= 0.8:
        return "excellent"
    if mpo >= 0.6:
        return "good"
    if mpo >= 0.4:
        return "acceptable"
    return "poor"
