"""
AQOE → Benchling ELN REST adapter.

Registers AQOE-screened compound hits in Benchling:
  1. Creates / looks up molecules by SMILES in Benchling Registry
  2. Creates a Notebook Entry in the target notebook with a results table
  3. Updates the entry with AQOE scores, ADMET data, and hit metadata

Benchling REST API v2: https://{tenant}.benchling.com/api/v2
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]


# ── Benchling HTTP client ─────────────────────────────────────────────────────

class BenchlingClient:
    """Thin REST wrapper for Benchling API v2."""

    _API = "/api/v2"

    def __init__(
        self,
        base_url: str,
        api_key:  str,
        http_fn:  Optional[HttpFunc] = None,
    ):
        self._base = base_url.rstrip("/")
        self._hdrs = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type":  "application/json",
        }
        from aqoe_http import _default_http
        self._http = http_fn or _default_http

    # ── project helpers ───────────────────────────────────────────────────────

    def list_projects(self) -> List[Dict]:
        st, body = self._http("GET", self._base + self._API + "/projects",
                              self._hdrs, "")
        if st != 200:
            raise RuntimeError(f"Benchling /projects error {st}: {body[:200]}")
        data = json.loads(body)
        return data.get("projects", data) if isinstance(data, dict) else data

    def get_notebook(self, notebook_id: str) -> Dict:
        st, body = self._http("GET", self._base + self._API + f"/notebooks/{notebook_id}",
                              self._hdrs, "")
        if st == 404:
            raise ValueError(f"Benchling notebook '{notebook_id}' not found")
        if st != 200:
            raise RuntimeError(f"Benchling /notebooks error {st}: {body[:200]}")
        return json.loads(body)

    # ── molecule registry ─────────────────────────────────────────────────────

    def register_molecule(self, smiles: str, name: str, folder_id: str = "") -> Dict:
        """Register or retrieve a molecule by SMILES in Benchling Registry."""
        payload = json.dumps({
            "canonicalSmiles": smiles,
            "name":            name,
            "folderId":        folder_id,
        })
        st, body = self._http("POST", self._base + self._API + "/molecules",
                              self._hdrs, payload)
        if st not in (200, 201):
            raise RuntimeError(f"Benchling /molecules error {st}: {body[:200]}")
        return json.loads(body)

    def batch_register_molecules(
        self,
        compounds: List[Dict],   # [{"smiles": str, "name": str}]
        folder_id: str = "",
    ) -> List[Dict]:
        """Register multiple molecules, returning list of Benchling molecule dicts."""
        results = []
        for c in compounds:
            try:
                mol = self.register_molecule(c["smiles"], c.get("name", ""), folder_id)
                mol["_input_smiles"] = c["smiles"]
                results.append(mol)
            except Exception as exc:
                results.append({"error": str(exc), "_input_smiles": c.get("smiles", "")})
        return results

    # ── entry / notebook ──────────────────────────────────────────────────────

    def create_entry(
        self,
        notebook_id: str,
        title:       str,
        project_id:  str = "",
    ) -> Dict:
        """Create a new ELN entry. Returns entry dict with 'id' and 'webURL'."""
        payload = json.dumps({
            "notebookId": notebook_id,
            "name":       title,
            "projectId":  project_id,
        })
        st, body = self._http("POST", self._base + self._API + "/entries",
                              self._hdrs, payload)
        if st not in (200, 201):
            raise RuntimeError(f"Benchling /entries error {st}: {body[:200]}")
        return json.loads(body)

    def update_entry(self, entry_id: str, fields: Dict) -> Dict:
        """Patch an entry with custom fields (AQOE results table, notes, etc.)."""
        payload = json.dumps(fields)
        st, body = self._http("PATCH", self._base + self._API + f"/entries/{entry_id}",
                              self._hdrs, payload)
        if st not in (200, 201):
            raise RuntimeError(f"Benchling /entries/{entry_id} PATCH error {st}: {body[:200]}")
        return json.loads(body)

    def get_entry(self, entry_id: str) -> Dict:
        st, body = self._http("GET", self._base + self._API + f"/entries/{entry_id}",
                              self._hdrs, "")
        if st != 200:
            raise RuntimeError(f"Benchling /entries/{entry_id} error {st}: {body[:200]}")
        return json.loads(body)


# ── high-level pipeline function ──────────────────────────────────────────────

def run_benchling_register(
    hits:        List[Dict],   # AQOE hits: [{"smiles", "name", "aqoe_score", "aqoe_rank", ...}]
    notebook_id: str,
    base_url:    str           = "https://your-company.benchling.com",
    api_key:     str           = "",
    project_id:  str           = "",
    folder_id:   str           = "",
    target:      str           = "",
    http_fn:     Optional[HttpFunc] = None,
    log_fn                     = None,
) -> Tuple[int, str]:
    """
    Register AQOE hits in Benchling ELN.

    Steps:
      1. Verify notebook exists
      2. Register all hit molecules in Benchling Registry
      3. Create a notebook entry titled "AQOE Screen — {target} — {date}"
      4. Update entry with AQOE results table (molecule IDs + scores + ADMET)

    Returns (registered_count, entry_id).
    """
    def _log(msg: str) -> None:
        if log_fn:
            log_fn(msg)
        else:
            print(msg, file=sys.stderr)

    if not hits:
        raise ValueError("hits list is empty — nothing to register")

    client = BenchlingClient(base_url, api_key, http_fn=http_fn)

    # verify notebook
    client.get_notebook(notebook_id)
    _log(f"[benchling] notebook '{notebook_id}' verified")

    # register molecules
    molecules = client.batch_register_molecules(hits, folder_id=folder_id)
    ok_mols   = [m for m in molecules if "error" not in m]
    _log(f"[benchling] registered {len(ok_mols)}/{len(hits)} molecules")

    # build molecule_id → hit lookup for table
    mol_id_map: Dict[str, Dict] = {}
    for mol, hit in zip(molecules, hits):
        if "id" in mol:
            mol_id_map[mol["id"]] = hit

    # create entry
    date_str = datetime.utcnow().strftime("%Y-%m-%d")
    title    = f"AQOE Screen — {target or 'General'} — {date_str}"
    entry    = client.create_entry(notebook_id, title, project_id=project_id)
    entry_id = entry.get("id", "")
    entry_url = entry.get("webURL", "")
    _log(f"[benchling] created entry '{entry_id}' → {entry_url}")

    # build results table for entry update
    rows = []
    for mol, hit in zip(molecules, hits):
        row = {
            "molecule_id":  mol.get("id", ""),
            "name":         hit.get("name", ""),
            "smiles":       hit.get("smiles", ""),
            "aqoe_score":   hit.get("aqoe_score", ""),
            "aqoe_rank":    hit.get("aqoe_rank",  ""),
            "absorption":   hit.get("absorption",  ""),
            "toxicity":     hit.get("toxicity",    ""),
            "herg_risk":    hit.get("herg_risk",   ""),
        }
        rows.append(row)

    client.update_entry(entry_id, {
        "fields": {
            "aqoe_results_table": rows,
            "aqoe_target":        target,
            "aqoe_screen_date":   date_str,
            "molecule_ids":       [m.get("id", "") for m in molecules if "id" in m],
        }
    })
    _log(f"[benchling] results table ({len(rows)} rows) attached to entry")

    return len(ok_mols), entry_id


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse, csv, os

    p = argparse.ArgumentParser(description="Register AQOE hits in Benchling ELN")
    p.add_argument("--input",       required=True, help="CSV with smiles,name,aqoe_score,aqoe_rank")
    p.add_argument("--notebook-id", required=True)
    p.add_argument("--project-id",  default="")
    p.add_argument("--folder-id",   default="")
    p.add_argument("--target",      default="")
    p.add_argument("--base-url",    default=os.environ.get("BENCHLING_URL",    "https://your-company.benchling.com"))
    p.add_argument("--api-key",     default=os.environ.get("BENCHLING_API_KEY",""))
    args = p.parse_args()

    with open(args.input, newline="", encoding="utf-8") as f:
        hits = list(csv.DictReader(f))

    count, entry_id = run_benchling_register(
        hits=hits,
        notebook_id=args.notebook_id,
        base_url=args.base_url,
        api_key=args.api_key,
        project_id=args.project_id,
        folder_id=args.folder_id,
        target=args.target,
        log_fn=lambda m: print(m),
    )
    print(f"Registered {count} molecules. Entry: {entry_id}")


if __name__ == "__main__":
    _cli()
