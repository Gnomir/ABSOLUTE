"""
AQOE Dotmatics Studies REST adapter.

Dotmatics Studies is a scientific data management ELN/compound registry by
Dotmatics (now part of Instem). This adapter registers AQOE-discovered
compounds in Studies and posts predicted binding scores as assay data,
enabling seamless in-silico → wet-lab traceability.

Dotmatics Studies REST API: http://your-studies-server/studies/api/v2
Auth: X-API-Key header
Requires: Dotmatics Studies 3.5+ with REST API module enabled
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

_API = "/studies/api/v2"


class DotmaticsClient:
    """
    REST client for Dotmatics Studies compound registry.

    Args:
        base_url:  Studies server URL (default: http://localhost:8090)
        api_key:   X-API-Key value (env: DOTMATICS_API_KEY)
        http_fn:   Injectable transport for testing
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8090",
        api_key: str = "",
        http_fn: Optional[HttpFunc] = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._key = api_key or os.environ.get("DOTMATICS_API_KEY", "")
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
        """Return True if Studies server is reachable."""
        try:
            st, body = self._http(
                "GET", self._url("/health"), self._headers(), ""
            )
            if st != 200:
                return False
            return json.loads(body).get("status") == "ok"
        except Exception:
            return False

    def list_assays(self) -> List[Dict[str, Any]]:
        """List available assay definitions in Studies."""
        st, body = self._http("GET", self._url("/assays"), self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("assays", [])

    def search_by_smiles(self, smiles: str) -> Optional[Dict[str, Any]]:
        """
        Exact-structure search by SMILES.
        Returns compound dict or None if not found.
        """
        from urllib.parse import quote
        url = self._url(f"/compounds?smiles={quote(smiles)}")
        st, body = self._http("GET", url, self._headers(), "")
        if st != 200:
            return None
        compounds = json.loads(body).get("compounds", [])
        return compounds[0] if compounds else None

    def register_compound(
        self,
        smiles: str,
        name: str = "",
        properties: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Register a new compound in Dotmatics Studies.
        Returns the Studies compound ID (e.g. "DTX-000042").
        """
        payload = json.dumps({
            "smiles": smiles,
            "name": name or smiles[:40],
            "properties": properties or {},
        })
        st, body = self._http("POST", self._url("/compounds"), self._headers(), payload)
        if st not in (200, 201):
            raise RuntimeError(
                f"Dotmatics compound registration failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("id", "")

    def post_assay_result(
        self,
        compound_id: str,
        assay_id: str,
        value: float,
        unit: str = "score",
        properties: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Post an assay result for a registered compound.
        Returns the Studies result ID (e.g. "RES-000099").
        """
        payload = json.dumps({
            "compound_id": compound_id,
            "assay_id": assay_id,
            "value": value,
            "unit": unit,
            "properties": properties or {},
        })
        st, body = self._http(
            "POST", self._url("/assay-results"), self._headers(), payload
        )
        if st not in (200, 201):
            raise RuntimeError(
                f"Dotmatics assay result failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("result_id", "")

    def get_assay_results(self, assay_id: str) -> List[Dict[str, Any]]:
        """Return all results for a given assay."""
        url = self._url(f"/assay-results?assay_id={assay_id}")
        st, body = self._http("GET", url, self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("results", [])

    def batch_register(
        self,
        hits: List[Dict[str, Any]],
        assay_id: str = "AQOE_Virtual_Screen",
        log_fn=None,
    ) -> Dict[str, Any]:
        """
        Register a batch of AQOE hits in Dotmatics Studies.

        Each item: {smiles, name (opt), aqoe_score (opt), stardrop_mpo_score (opt)}

        Returns:
            {registered: int, skipped: int, errors: int, compound_ids: [str]}
        """
        if log_fn is None:
            log_fn = lambda m: None

        registered, skipped, errors = 0, 0, 0
        compound_ids: List[str] = []

        for item in hits:
            smiles = item.get("smiles", "").strip()
            if not smiles:
                skipped += 1
                continue
            try:
                existing = self.search_by_smiles(smiles)
                if existing:
                    cpd_id = existing.get("id", "")
                    log_fn(f"[dotmatics] {smiles[:40]} already registered as {cpd_id}")
                    skipped += 1
                else:
                    cpd_id = self.register_compound(
                        smiles=smiles,
                        name=item.get("name", ""),
                        properties={"source": "AQOE_virtual_screen"},
                    )
                    log_fn(f"[dotmatics] registered {smiles[:40]} → {cpd_id}")
                    registered += 1

                props: Dict[str, Any] = {}
                if "aqoe_score" in item:
                    props["aqoe_score"] = item["aqoe_score"]
                if "stardrop_mpo_score" in item:
                    props["stardrop_mpo_score"] = item["stardrop_mpo_score"]

                self.post_assay_result(
                    compound_id=cpd_id,
                    assay_id=assay_id,
                    value=float(item.get("aqoe_score", 0.0)),
                    unit="score",
                    properties=props,
                )
                compound_ids.append(cpd_id)

            except RuntimeError as exc:
                log_fn(f"[dotmatics] ERROR: {smiles[:40]}: {exc}")
                errors += 1

        return {
            "registered": registered,
            "skipped": skipped,
            "errors": errors,
            "compound_ids": compound_ids,
        }
