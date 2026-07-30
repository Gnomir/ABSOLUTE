"""CDD Vault REST client — compound registration + assay data."""
import json
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]


class CddVaultClient:
    """Client for CDD Vault REST API (vault.collaborativedrug.com or on-prem)."""

    def __init__(
        self,
        base_url: str = "https://app.collaborativedrug.com",
        api_token: str = "",
        vault_id: str = "1",
        http_fn: HttpFunc = None,
    ):
        self._base = base_url.rstrip("/")
        self._token = api_token
        self._vault = vault_id
        from aqoe_http import _default_http
        self._http = http_fn or _default_http

    def _url(self, path: str) -> str:
        return f"{self._base}/api/v2/vaults/{self._vault}{path}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._token:
            h["X-CDD-Token"] = self._token
        return h

    def health(self) -> bool:
        st, _ = self._http("GET", f"{self._base}/api/v2/vaults/{self._vault}", self._headers(), "")
        return 200 <= st < 300

    def list_projects(self) -> List[Dict]:
        st, body = self._http("GET", self._url("/projects"), self._headers(), "")
        if st != 200:
            return []
        return json.loads(body).get("objects", [])

    def search_molecule(self, smiles: str) -> Optional[Dict]:
        payload = json.dumps({"structure": smiles, "structure_search_type": "exact"})
        st, body = self._http("POST", self._url("/molecules/searches"), self._headers(), payload)
        if st != 200:
            return None
        objects = json.loads(body).get("objects", [])
        return objects[0] if objects else None

    def register_molecule(self, smiles: str, name: str = "", project_id: str = "") -> str:
        mol_data: Dict = {"smiles": smiles}
        if name:
            mol_data["name"] = name
        payload = json.dumps({"molecule": mol_data, "project": project_id})
        st, body = self._http("POST", self._url("/molecules"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"CDD molecule registration failed: HTTP {st}")
        data = json.loads(body)
        return str(data.get("id", ""))

    def create_protocol(self, name: str, project_id: str = "") -> str:
        payload = json.dumps({"name": name, "project": project_id})
        st, body = self._http("POST", self._url("/protocols"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"CDD protocol creation failed: HTTP {st}")
        return str(json.loads(body).get("id", ""))

    def post_run_data(
        self,
        molecule_id: str,
        protocol_id: str,
        readout_name: str,
        value: float,
        unit: str = "score",
    ) -> str:
        payload = json.dumps(
            {
                "molecule": molecule_id,
                "protocol": protocol_id,
                "readout_definitions": [{"name": readout_name, "unit": unit}],
                "readout_rows": [{"values": [str(value)]}],
            }
        )
        st, body = self._http("POST", self._url("/runs"), self._headers(), payload)
        if not (200 <= st < 300):
            raise RuntimeError(f"CDD run data post failed: HTTP {st}")
        return str(json.loads(body).get("id", ""))

    def batch_register(
        self,
        hits: List[Dict],
        protocol_id: str = "",
        readout_name: str = "aqoe_score",
        project_id: str = "",
        log_fn=None,
    ) -> Dict:
        registered = 0
        skipped = 0
        errors = 0
        molecule_ids: List[str] = []

        for hit in hits:
            smiles = hit.get("smiles", "")
            name = hit.get("name", "")
            score = hit.get("aqoe_score", 0.0)
            try:
                existing = self.search_molecule(smiles)
                if existing:
                    mol_id = str(existing.get("id", ""))
                    skipped += 1
                    if log_fn:
                        log_fn(f"[cdd] {smiles} already registered as {mol_id}")
                else:
                    mol_id = self.register_molecule(smiles, name, project_id)
                    registered += 1
                    if log_fn:
                        log_fn(f"[cdd] registered {smiles} → {mol_id}")
                molecule_ids.append(mol_id)
                if protocol_id and mol_id:
                    self.post_run_data(mol_id, protocol_id, readout_name, score)
            except Exception as exc:
                errors += 1
                molecule_ids.append("")
                if log_fn:
                    log_fn(f"[cdd] error for {smiles}: {exc}")

        return {"registered": registered, "skipped": skipped, "errors": errors, "molecule_ids": molecule_ids}
