"""
AQOE ActivityBase (IDBS) assay data bridge.

ActivityBase is a laboratory assay data management system by IDBS.
This adapter registers AQOE-discovered compounds and their predicted
binding scores as assay results in ActivityBase, enabling traceability
from in-silico screening to wet-lab confirmation.

Workflow:
  1. Check if compound already registered (search by SMILES)
  2. Register new compounds if absent
  3. Post AQOE binding score + StarDrop MPO score as assay result
  4. Return ActivityBase compound IDs for ELN linking

ActivityBase ELN REST API: http://your-ab-server/api/v1
Auth: POST /auth/login → Bearer token (auto-refreshed on 401)
Requires: IDBS ActivityBase XE 11+ or E-WorkBook with REST API enabled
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


class ActivityBaseClient:
    """
    REST client for IDBS ActivityBase ELN.

    Auth is lazy: the session token is acquired on first authenticated call
    and reused for the lifetime of this client object.

    Args:
        base_url:   ActivityBase server URL
        username:   Login username (env: AB_USERNAME)
        password:   Login password (env: AB_PASSWORD)
        http_fn:    Injectable transport for testing
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8080",
        username: str = "",
        password: str = "",
        http_fn: Optional[HttpFunc] = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._username = username or os.environ.get("AB_USERNAME", "")
        self._password = password or os.environ.get("AB_PASSWORD", "")
        self._token: Optional[str] = None
        self._http = http_fn or _default_http

    # ── auth ──────────────────────────────────────────────────────────────────

    def _ensure_auth(self) -> None:
        """Acquire session token if not already authenticated."""
        if self._token:
            return
        payload = json.dumps({"username": self._username, "password": self._password})
        st, body = self._http(
            "POST",
            f"{self._base}{_API}/auth/login",
            {"Content-Type": "application/json"},
            payload,
        )
        if st != 200:
            raise RuntimeError(f"ActivityBase login failed: HTTP {st} — {body[:200]}")
        self._token = json.loads(body).get("token", "")

    def _headers(self) -> Dict[str, str]:
        self._ensure_auth()
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {self._token}",
        }

    def _url(self, path: str) -> str:
        return f"{self._base}{_API}{path}"

    # ── public API ────────────────────────────────────────────────────────────

    def health(self) -> bool:
        """Return True if ActivityBase server is reachable (no auth required)."""
        try:
            st, body = self._http(
                "GET",
                f"{self._base}{_API}/health",
                {"Accept": "application/json"},
                "",
            )
            if st != 200:
                return False
            return json.loads(body).get("status") == "ok"
        except Exception:
            return False

    def search_by_smiles(self, smiles: str) -> Optional[Dict[str, Any]]:
        """
        Look up a compound by SMILES (exact structure match).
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
        Register a new compound in ActivityBase.
        Returns the ActivityBase compound ID (e.g. "AB-000042").
        """
        payload = json.dumps({
            "smiles": smiles,
            "name": name or smiles[:40],
            "properties": properties or {},
        })
        st, body = self._http("POST", self._url("/compounds"), self._headers(), payload)
        if st not in (200, 201):
            raise RuntimeError(
                f"ActivityBase compound registration failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("id", "")

    def post_assay_result(
        self,
        compound_id: str,
        assay_name: str,
        value: float,
        unit: str = "nM",
        properties: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Post an assay result for a registered compound.
        Returns the ActivityBase result ID (e.g. "RES-000099").
        """
        payload = json.dumps({
            "compound_id": compound_id,
            "assay_name": assay_name,
            "value": value,
            "unit": unit,
            "properties": properties or {},
        })
        st, body = self._http(
            "POST", self._url("/assay-results"), self._headers(), payload
        )
        if st not in (200, 201):
            raise RuntimeError(
                f"ActivityBase assay result failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("result_id", "")

    def get_assay_results(self, compound_id: str) -> List[Dict[str, Any]]:
        """Return all assay results for a compound."""
        url = self._url(f"/assay-results?compound_id={compound_id}")
        st, body = self._http("GET", url, self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("results", [])

    def batch_register_results(
        self,
        results: List[Dict[str, Any]],
        assay_name: str = "AQOE_Virtual_Screen",
        log_fn=None,
    ) -> Dict[str, Any]:
        """
        Register a batch of AQOE hits in ActivityBase.

        Each item in results: {smiles, name (opt), aqoe_score (opt), mpo_score (opt)}

        Returns:
            {registered: int, skipped: int, errors: int, compound_ids: [str]}
        """
        if log_fn is None:
            log_fn = lambda m: None

        registered, skipped, errors = 0, 0, 0
        compound_ids: List[str] = []

        for item in results:
            smiles = item.get("smiles", "").strip()
            if not smiles:
                skipped += 1
                continue
            try:
                # Check existing registration
                existing = self.search_by_smiles(smiles)
                if existing:
                    cpd_id = existing.get("id", "")
                    log_fn(f"[activitybase] {smiles[:40]} already registered as {cpd_id}")
                    skipped += 1
                else:
                    cpd_id = self.register_compound(
                        smiles=smiles,
                        name=item.get("name", ""),
                        properties={"source": "AQOE_virtual_screen"},
                    )
                    log_fn(f"[activitybase] registered {smiles[:40]} → {cpd_id}")
                    registered += 1

                # Post AQOE score as assay result
                props: Dict[str, Any] = {}
                if "aqoe_score" in item:
                    props["aqoe_score"] = item["aqoe_score"]
                if "stardrop_mpo_score" in item:
                    props["stardrop_mpo_score"] = item["stardrop_mpo_score"]

                self.post_assay_result(
                    compound_id=cpd_id,
                    assay_name=assay_name,
                    value=float(item.get("aqoe_score", 0.0)),
                    unit="score",
                    properties=props,
                )
                compound_ids.append(cpd_id)

            except RuntimeError as exc:
                log_fn(f"[activitybase] ERROR: {smiles[:40]}: {exc}")
                errors += 1

        return {
            "registered": registered,
            "skipped": skipped,
            "errors": errors,
            "compound_ids": compound_ids,
        }
