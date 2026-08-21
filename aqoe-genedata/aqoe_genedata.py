"""
AQOE Genedata Screener REST adapter.

Genedata Screener is an HTS (High Throughput Screening) data analysis and
management platform by Genedata. This adapter uploads AQOE virtual screening
hits to Screener as an experiment, enabling direct comparison between
in-silico predictions and wet-lab HTS data.

Genedata Screener REST API: http://your-screener-server/genedata/screener/rest/v1
Auth: X-API-Key header
Requires: Genedata Screener 17.0+ with REST interface enabled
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

_API = "/genedata/screener/rest/v1"


class GenedataClient:
    """
    REST client for Genedata Screener HTS platform.

    Args:
        base_url:  Screener server URL (default: http://localhost:8100)
        api_key:   X-API-Key value (env: GENEDATA_API_KEY)
        http_fn:   Injectable transport for testing
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8100",
        api_key: str = "",
        http_fn: Optional[HttpFunc] = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._key = api_key or os.environ.get("GENEDATA_API_KEY", "")
        self._http = http_fn or _default_http

    def _url(self, path: str) -> str:
        return f"{self._base}{_API}{path}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._key:
            h["X-API-Key"] = self._key
        return h

    # ── public API ────────────────────────────────────────────────────────────

    def health(self) -> bool:
        """Return True if Screener server is reachable."""
        try:
            st, body = self._http(
                "GET", self._url("/health"), self._headers(), ""
            )
            if st != 200:
                return False
            return json.loads(body).get("status") == "ok"
        except Exception:
            return False

    def list_experiments(self) -> List[Dict[str, Any]]:
        """List existing screening experiments."""
        st, body = self._http("GET", self._url("/experiments"), self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("experiments", [])

    def create_experiment(
        self,
        name: str,
        target: str,
        description: str = "",
    ) -> str:
        """
        Create a new screening experiment.
        Returns the Screener experiment ID (e.g. "EXP-0042").
        """
        payload = json.dumps({
            "name": name,
            "target": target,
            "description": description,
            "source": "AQOE_virtual_screen",
        })
        st, body = self._http("POST", self._url("/experiments"), self._headers(), payload)
        if st not in (200, 201):
            raise RuntimeError(
                f"Genedata experiment creation failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("experiment_id", "")

    def upload_compounds(
        self,
        experiment_id: str,
        compounds: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Upload compounds to a Screener experiment.
        Each compound: {smiles, name (opt), aqoe_score (opt)}
        Returns {uploaded: int, failed: int}
        """
        payload = json.dumps({"compounds": compounds})
        st, body = self._http(
            "POST",
            self._url(f"/experiments/{experiment_id}/compounds"),
            self._headers(),
            payload,
        )
        if st not in (200, 201):
            raise RuntimeError(
                f"Genedata compound upload failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body)

    def get_results(self, experiment_id: str) -> List[Dict[str, Any]]:
        """Return all screening results for an experiment."""
        st, body = self._http(
            "GET",
            self._url(f"/experiments/{experiment_id}/results"),
            self._headers(),
            "",
        )
        if st != 200:
            return []
        return json.loads(body).get("results", [])

    def get_dose_response(
        self, experiment_id: str, compound_id: str
    ) -> Dict[str, Any]:
        """Return dose-response curve data for a specific compound."""
        st, body = self._http(
            "GET",
            self._url(f"/experiments/{experiment_id}/compounds/{compound_id}/dose-response"),
            self._headers(),
            "",
        )
        if st != 200:
            return {}
        return json.loads(body)

    def batch_upload(
        self,
        hits: List[Dict[str, Any]],
        experiment_name: str = "AQOE_Virtual_Screen",
        target: str = "unknown",
        log_fn=None,
    ) -> Dict[str, Any]:
        """
        Create a Screener experiment and upload AQOE hits.

        Returns:
            {experiment_id, uploaded, failed, errors}
        """
        if log_fn is None:
            log_fn = lambda m: None

        if not hits:
            return {"experiment_id": "", "uploaded": 0, "failed": 0, "errors": 0}

        try:
            exp_id = self.create_experiment(
                name=experiment_name,
                target=target,
                description=f"AQOE virtual screen — {len(hits)} candidates",
            )
            log_fn(f"[genedata] created experiment {exp_id}")
        except RuntimeError as exc:
            log_fn(f"[genedata] ERROR creating experiment: {exc}")
            return {"experiment_id": "", "uploaded": 0, "failed": 0, "errors": 1}

        # 2026-08-21 fix: fall back to the real per-hit field
        # "candidate_score" (api/routes/pharma.py), not the nonexistent
        # "score" -- callers that pass a raw, un-enriched hit_entry
        # (rather than a pipeline-enriched dict with "aqoe_score"
        # already set) would otherwise always get 0.0 here.
        compounds = [
            {
                "smiles": h.get("smiles", ""),
                "name": h.get("name", h.get("id", "")),
                "aqoe_score": float(h.get("aqoe_score", h.get("candidate_score", 0.0))),
            }
            for h in hits
            if h.get("smiles", "").strip()
        ]

        try:
            result = self.upload_compounds(exp_id, compounds)
            uploaded = result.get("uploaded", len(compounds))
            failed = result.get("failed", 0)
            log_fn(f"[genedata] uploaded={uploaded} failed={failed}")
            return {
                "experiment_id": exp_id,
                "uploaded": uploaded,
                "failed": failed,
                "errors": 0,
            }
        except RuntimeError as exc:
            log_fn(f"[genedata] ERROR uploading: {exc}")
            return {"experiment_id": exp_id, "uploaded": 0, "failed": 0, "errors": 1}
