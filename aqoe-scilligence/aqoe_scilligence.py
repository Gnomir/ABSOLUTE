"""Scilligence ELN/RDC REST client — compound registration + ELN entries."""
import json
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]


class ScilligenceClient:
    """Client for Scilligence ELN REST API."""

    def __init__(
        self,
        base_url: str = "http://localhost:8200",
        api_key: str = "",
        http_fn: HttpFunc = None,
    ):
        self._base = base_url.rstrip("/")
        self._key = api_key
        from aqoe_http import _default_http
        self._http = http_fn or _default_http

    def _url(self, path: str) -> str:
        return f"{self._base}/scilligence/api/v1{path}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._key:
            # NOTE: this is the third-party Scilligence server's OWN API key
            # convention (see run_aqoe_scilligence.py -- ScilligenceClient's
            # api_key comes from SCILLIGENCE_URL/SCILLIGENCE_API_KEY, entirely
            # separate from AqoeHttpClient's X-License-Key calls to
            # A.B.S.O.L.U.T.E. in the same pipeline). Do not change this to
            # X-License-Key -- confirmed live 2026-08-14 that would break
            # real calls to the actual Scilligence server, which never heard
            # of that header.
            h["X-API-Key"] = self._key
        return h

    def health(self) -> bool:
        st, _ = self._http("GET", self._url("/health"), self._headers(), "")
        return 200 <= st < 300

    def list_notebooks(self) -> List[Dict]:
        st, body = self._http("GET", self._url("/notebooks"), self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("notebooks", [])

    def search_compound(self, smiles: str) -> Optional[Dict]:
        payload = json.dumps({"smiles": smiles, "search_type": "exact"})
        st, body = self._http("POST", self._url("/compounds/search"), self._headers(), payload)
        if st != 200:
            return None
        results = json.loads(body).get("results", [])
        return results[0] if results else None

    def register_compound(self, smiles: str, name: str = "", properties: Optional[Dict] = None) -> str:
        payload = json.dumps({"smiles": smiles, "name": name, "properties": properties or {}})
        st, body = self._http("POST", self._url("/compounds"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"Scilligence compound registration failed: HTTP {st}")
        return str(json.loads(body).get("compound_id", ""))

    def create_eln_entry(
        self,
        notebook_id: str,
        title: str,
        compound_id: str,
        description: str = "",
    ) -> str:
        payload = json.dumps(
            {
                "notebook_id": notebook_id,
                "title": title,
                "compound_id": compound_id,
                "description": description,
            }
        )
        st, body = self._http("POST", self._url("/entries"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"Scilligence ELN entry creation failed: HTTP {st}")
        return str(json.loads(body).get("entry_id", ""))

    def post_assay_result(
        self,
        entry_id: str,
        assay_name: str,
        value: float,
        unit: str = "score",
    ) -> str:
        payload = json.dumps(
            {"entry_id": entry_id, "assay_name": assay_name, "value": value, "unit": unit}
        )
        st, body = self._http("POST", self._url("/results"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"Scilligence assay result post failed: HTTP {st}")
        return str(json.loads(body).get("result_id", ""))

    def batch_register(
        self,
        hits: List[Dict],
        notebook_id: str = "",
        assay_name: str = "AQOE_Virtual_Screen",
        log_fn=None,
    ) -> Dict:
        registered = 0
        skipped = 0
        errors = 0
        compound_ids: List[str] = []
        entry_ids: List[str] = []

        for hit in hits:
            smiles = hit.get("smiles", "")
            name = hit.get("name", "")
            score = hit.get("aqoe_score", 0.0)
            try:
                existing = self.search_compound(smiles)
                if existing:
                    cid = str(existing.get("compound_id", ""))
                    skipped += 1
                    if log_fn:
                        log_fn(f"[scilligence] {smiles} already registered as {cid}")
                else:
                    cid = self.register_compound(smiles, name)
                    registered += 1
                    if log_fn:
                        log_fn(f"[scilligence] registered {smiles} → {cid}")
                compound_ids.append(cid)
                eid = ""
                if notebook_id and cid:
                    eid = self.create_eln_entry(notebook_id, f"AQOE hit: {name or smiles}", cid)
                    if eid:
                        self.post_assay_result(eid, assay_name, score)
                entry_ids.append(eid)
            except Exception as exc:
                errors += 1
                compound_ids.append("")
                entry_ids.append("")
                if log_fn:
                    log_fn(f"[scilligence] error for {smiles}: {exc}")

        return {
            "registered": registered,
            "skipped": skipped,
            "errors": errors,
            "compound_ids": compound_ids,
            "entry_ids": entry_ids,
        }
