"""Cresset Flare HTTP service client — molecular design + docking preparation."""
import json
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]


class FlareClient:
    """Client for Cresset Flare HTTP service API."""

    def __init__(
        self,
        base_url: str = "http://localhost:8300",
        api_key: str = "",
        http_fn: HttpFunc = None,
    ):
        self._base = base_url.rstrip("/")
        self._key = api_key
        from aqoe_http import _default_http
        self._http = http_fn or _default_http

    def _url(self, path: str) -> str:
        return f"{self._base}/flare/api/v1{path}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._key:
            # NOTE: this is the third-party Cresset Flare server's OWN API
            # key convention (see run_aqoe_flare.py -- FlareClient's api_key
            # comes from FLARE_URL/FLARE_API_KEY, entirely separate from
            # AqoeHttpClient's X-License-Key calls to A.B.S.O.L.U.T.E. in the
            # same pipeline). Do not change this to X-License-Key -- confirmed
            # live 2026-08-14 that would break real calls to the actual Flare
            # server, which never heard of that header.
            h["X-API-Key"] = self._key
        return h

    def health(self) -> bool:
        st, _ = self._http("GET", self._url("/health"), self._headers(), "")
        return 200 <= st < 300

    def list_projects(self) -> List[Dict]:
        st, body = self._http("GET", self._url("/projects"), self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("projects", [])

    def load_project(self, project_name: str) -> str:
        payload = json.dumps({"name": project_name})
        st, body = self._http("POST", self._url("/projects/load"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"Flare project load failed: HTTP {st}")
        return str(json.loads(body).get("project_id", ""))

    def add_ligands(self, project_id: str, smiles_list: List[str], names: Optional[List[str]] = None) -> Dict:
        ligands = [
            {"smiles": s, "name": (names[i] if names and i < len(names) else f"ligand_{i+1}")}
            for i, s in enumerate(smiles_list)
        ]
        payload = json.dumps({"project_id": project_id, "ligands": ligands})
        st, body = self._http("POST", self._url("/ligands"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"Flare add ligands failed: HTTP {st}")
        data = json.loads(body)
        return {"added": data.get("added", 0), "ligand_ids": data.get("ligand_ids", [])}

    def run_docking(
        self,
        project_id: str,
        receptor_file: str = "",
        scoring_function: str = "leadfinder",
        exhaustiveness: int = 8,
    ) -> str:
        payload = json.dumps(
            {
                "project_id": project_id,
                "receptor": receptor_file,
                "scoring_function": scoring_function,
                "exhaustiveness": exhaustiveness,
            }
        )
        st, body = self._http("POST", self._url("/docking/run"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"Flare docking run failed: HTTP {st}")
        return str(json.loads(body).get("job_id", ""))

    def get_docking_results(self, job_id: str) -> List[Dict]:
        st, body = self._http("GET", self._url(f"/docking/results/{job_id}"), self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("results", [])

    def batch_prepare(
        self,
        hits: List[Dict],
        project_name: str = "AQOE_Screen",
        log_fn=None,
    ) -> Dict:
        smiles_list = [h.get("smiles", "") for h in hits]
        names = [h.get("name", "") for h in hits]
        try:
            project_id = self.load_project(project_name)
            result = self.add_ligands(project_id, smiles_list, names)
            added = result.get("added", 0)
            ligand_ids = result.get("ligand_ids", [])
            if log_fn:
                log_fn(f"[flare] project={project_id} added={added} ligands")
            return {
                "project_id": project_id,
                "added": added,
                "ligand_ids": ligand_ids,
                "errors": len(hits) - added,
            }
        except Exception as exc:
            if log_fn:
                log_fn(f"[flare] batch_prepare error: {exc}")
            raise
