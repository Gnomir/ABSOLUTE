"""
AQOE → Schrödinger LiveDesign REST adapter.

Registers AQOE-scored compounds into a LiveDesign project (model rows) and
attaches AQOE_Score / AQOE_Rank as live descriptors so they appear as
columns in the LiveDesign spreadsheet.

LiveDesign REST API base: POST/GET /livedesign/api/ldclient/v1/
"""
from __future__ import annotations

import base64
import json
import sys
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]


# ── LiveDesign HTTP client ────────────────────────────────────────────────────

class LiveDesignClient:
    """Thin REST wrapper for Schrödinger LiveDesign."""

    _LD_API = "/livedesign/api/ldclient/v1"

    def __init__(
        self,
        base_url:  str,
        username:  str,
        password:  str,
        http_fn:   Optional[HttpFunc] = None,
    ):
        self._base = base_url.rstrip("/")
        _cred = base64.b64encode(f"{username}:{password}".encode()).decode()
        self._auth_hdr = {"Authorization": f"Basic {_cred}",
                          "Content-Type":  "application/json"}
        from aqoe_http import _default_http
        self._http = http_fn or _default_http

    # ── project helpers ───────────────────────────────────────────────────────

    def list_projects(self) -> List[Dict]:
        st, body = self._http("GET", self._base + self._LD_API + "/project",
                              self._auth_hdr, "")
        if st != 200:
            raise RuntimeError(f"LiveDesign /project error {st}: {body[:200]}")
        data = json.loads(body)
        return data if isinstance(data, list) else data.get("projects", [])

    def get_project(self, project_id: str) -> Dict:
        st, body = self._http("GET", self._base + self._LD_API + f"/project/{project_id}",
                              self._auth_hdr, "")
        if st == 404:
            raise ValueError(f"Project '{project_id}' not found in LiveDesign")
        if st != 200:
            raise RuntimeError(f"LiveDesign /project/{project_id} error {st}: {body[:200]}")
        return json.loads(body)

    # ── compound helpers ──────────────────────────────────────────────────────

    def add_compounds(
        self,
        model_id:   str,
        compounds:  List[Dict],   # [{"smiles": ..., "name": ...}]
    ) -> List[str]:
        """Add compounds to a LiveDesign model row. Returns list of compound IDs."""
        if not compounds:
            raise ValueError("compounds list is empty")
        rows = [{"smiles": c["smiles"], "name": c.get("name", "")} for c in compounds]
        payload = json.dumps({"model_id": model_id, "rows": rows})
        st, body = self._http("POST", self._base + self._LD_API + "/compound",
                              self._auth_hdr, payload)
        if st not in (200, 201):
            raise RuntimeError(f"LiveDesign add_compounds error {st}: {body[:200]}")
        result = json.loads(body)
        return result.get("compound_ids", [])

    def get_project_compounds(self, project_id: str) -> List[Dict]:
        st, body = self._http("GET",
                              self._base + self._LD_API + f"/project/{project_id}/compound",
                              self._auth_hdr, "")
        if st != 200:
            raise RuntimeError(f"LiveDesign get_compounds error {st}: {body[:200]}")
        data = json.loads(body)
        return data if isinstance(data, list) else data.get("compounds", [])

    # ── property (live descriptor) helpers ────────────────────────────────────

    def update_aqoe_scores(
        self,
        model_id:     str,
        compound_ids: List[str],
        scores:       List[float],
        ranks:        List[int],
    ) -> int:
        """Attach AQOE_Score and AQOE_Rank as live descriptors. Returns success count."""
        rows = [
            {"compound_id": cid, "AQOE_Score": sc, "AQOE_Rank": rk}
            for cid, sc, rk in zip(compound_ids, scores, ranks)
        ]
        payload = json.dumps({"model_id": model_id, "descriptors": rows})
        st, body = self._http("POST", self._base + self._LD_API + "/livedescriptor",
                              self._auth_hdr, payload)
        if st not in (200, 201):
            raise RuntimeError(f"LiveDesign livedescriptor error {st}: {body[:200]}")
        result = json.loads(body)
        return result.get("updated", len(rows))

    # ── export ────────────────────────────────────────────────────────────────

    def export_project(self, project_id: str, columns: Optional[List[str]] = None) -> List[Dict]:
        """Export project rows with selected columns. Returns list of row dicts."""
        payload = json.dumps({"project_id": project_id, "columns": columns or []})
        st, body = self._http("POST", self._base + self._LD_API + "/export",
                              self._auth_hdr, payload)
        if st != 200:
            raise RuntimeError(f"LiveDesign export error {st}: {body[:200]}")
        data = json.loads(body)
        return data if isinstance(data, list) else data.get("rows", [])


# ── high-level pipeline function ──────────────────────────────────────────────

def run_livedesign(
    compounds:   List[Dict],   # [{"smiles": str, "name": str, "aqoe_score": float, "aqoe_rank": int}]
    project_id:  str,
    model_id:    str,
    base_url:    str           = "https://livedesign.example.com",
    username:    str           = "",
    password:    str           = "",
    http_fn:     Optional[HttpFunc] = None,
    log_fn                     = None,
) -> Tuple[int, List[str]]:
    """
    Register AQOE-scored compounds in LiveDesign project.

    Returns (success_count, compound_ids).
    """
    def _log(msg: str) -> None:
        if log_fn:
            log_fn(msg)
        else:
            print(msg, file=sys.stderr)

    valid = [c for c in compounds if c.get("smiles")]
    skipped = len(compounds) - len(valid)
    if skipped:
        _log(f"[livedesign] skipped {skipped} compounds with no SMILES")
    if not valid:
        raise ValueError("No valid compounds with SMILES to register")

    client = LiveDesignClient(base_url, username, password, http_fn=http_fn)

    # verify project exists
    client.get_project(project_id)
    _log(f"[livedesign] project '{project_id}' verified")

    # add compounds as rows
    compound_ids = client.add_compounds(model_id, valid)
    _log(f"[livedesign] added {len(compound_ids)} compounds to model '{model_id}'")

    # attach AQOE scores as live descriptors
    scores = [float(c.get("aqoe_score", 0.0)) for c in valid]
    ranks  = [int(c.get("aqoe_rank",  0))     for c in valid]
    updated = client.update_aqoe_scores(model_id, compound_ids, scores, ranks)
    _log(f"[livedesign] AQOE_Score/AQOE_Rank attached for {updated} compounds")

    return updated, compound_ids


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse, csv, os

    p = argparse.ArgumentParser(description="Register AQOE hits in LiveDesign")
    p.add_argument("--input",      required=True, help="CSV with smiles,name,aqoe_score,aqoe_rank columns")
    p.add_argument("--project-id", required=True)
    p.add_argument("--model-id",   required=True)
    p.add_argument("--base-url",   default=os.environ.get("LD_BASE_URL",  "https://livedesign.example.com"))
    p.add_argument("--username",   default=os.environ.get("LD_USERNAME",  ""))
    p.add_argument("--password",   default=os.environ.get("LD_PASSWORD",  ""))
    args = p.parse_args()

    with open(args.input, newline="", encoding="utf-8") as f:
        compounds = list(csv.DictReader(f))

    count, ids = run_livedesign(
        compounds=compounds,
        project_id=args.project_id,
        model_id=args.model_id,
        base_url=args.base_url,
        username=args.username,
        password=args.password,
        log_fn=lambda m: print(m),
    )
    print(f"Registered {count} compounds. IDs: {ids[:5]}{'...' if len(ids) > 5 else ''}")


if __name__ == "__main__":
    _cli()
