"""
AQOE → TIBCO Spotfire REST adapter.

Pushes AQOE-scored compound data into a Spotfire analysis as a named
data table, so scientists can immediately build scatter plots, trellis
views, and filters on AQOE_Score / AQOE_Rank without leaving Spotfire.

Spotfire REST API v2: https://{server}/spotfire/api/rest/v2
Auth: OAuth2 password grant (username + password → Bearer token)
"""
from __future__ import annotations

import json
import sys
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

_SF_API = "/spotfire/api/rest/v2"


# ── Spotfire client ────────────────────────────────────────────────────────────

class SpotfireClient:
    """Thin REST wrapper for TIBCO Spotfire Server."""

    def __init__(
        self,
        base_url:  str,
        username:  str,
        password:  str,
        http_fn:   Optional[HttpFunc] = None,
    ):
        self._base     = base_url.rstrip("/")
        self._username = username
        self._password = password
        from aqoe_http import _default_http
        self._http  = http_fn or _default_http
        self._token = ""

    # ── auth ──────────────────────────────────────────────────────────────────

    def authenticate(self) -> str:
        """Obtain Bearer token via OAuth2 password grant. Returns token string."""
        payload = json.dumps({
            "grant_type": "password",
            "username":   self._username,
            "password":   self._password,
        })
        hdrs = {"Content-Type": "application/json"}
        st, body = self._http("POST", self._base + _SF_API + "/oauth/token", hdrs, payload)
        if st == 401:
            raise ValueError("Spotfire authentication failed: invalid credentials")
        if st not in (200, 201):
            raise RuntimeError(f"Spotfire /oauth/token error {st}: {body[:200]}")
        self._token = json.loads(body).get("access_token", "")
        return self._token

    def _auth_headers(self) -> Dict[str, str]:
        if not self._token:
            self.authenticate()
        return {"Authorization": f"Bearer {self._token}",
                "Content-Type":  "application/json"}

    # ── analysis helpers ──────────────────────────────────────────────────────

    def list_analyses(self) -> List[Dict]:
        st, body = self._http("GET", self._base + _SF_API + "/analyses",
                              self._auth_headers(), "")
        if st != 200:
            raise RuntimeError(f"Spotfire /analyses error {st}: {body[:200]}")
        data = json.loads(body)
        return data if isinstance(data, list) else data.get("analyses", [])

    def get_analysis(self, analysis_id: str) -> Dict:
        st, body = self._http("GET", self._base + _SF_API + f"/analyses/{analysis_id}",
                              self._auth_headers(), "")
        if st == 404:
            raise ValueError(f"Spotfire analysis '{analysis_id}' not found")
        if st != 200:
            raise RuntimeError(f"Spotfire /analyses/{analysis_id} error {st}: {body[:200]}")
        return json.loads(body)

    # ── data table helpers ────────────────────────────────────────────────────

    def get_data_table(self, analysis_id: str, table_name: str) -> List[Dict]:
        """Retrieve rows from a named data table in an analysis."""
        url = self._base + _SF_API + f"/analyses/{analysis_id}/data/tables/{table_name}/rows"
        st, body = self._http("GET", url, self._auth_headers(), "")
        if st != 200:
            raise RuntimeError(f"Spotfire get_data_table error {st}: {body[:200]}")
        data = json.loads(body)
        return data if isinstance(data, list) else data.get("rows", [])

    def update_data_table(
        self,
        analysis_id: str,
        table_name:  str,
        rows:        List[Dict],
        columns:     Optional[List[str]] = None,
    ) -> int:
        """
        Replace or append rows in a named data table.
        Returns count of rows written.
        """
        payload = json.dumps({
            "tableName": table_name,
            "columns":   columns or list(rows[0].keys()) if rows else [],
            "rows":      rows,
        })
        url = self._base + _SF_API + f"/analyses/{analysis_id}/data/tables/{table_name}"
        st, body = self._http("PUT", url, self._auth_headers(), payload)
        if st not in (200, 201):
            raise RuntimeError(f"Spotfire update_data_table error {st}: {body[:200]}")
        result = json.loads(body)
        return result.get("rows_written", len(rows))

    def create_data_table(
        self,
        analysis_id: str,
        table_name:  str,
        columns:     List[str],
        rows:        List[Dict],
    ) -> str:
        """Create a new data table. Returns table name."""
        payload = json.dumps({
            "tableName": table_name,
            "columns":   columns,
            "rows":      rows,
        })
        url = self._base + _SF_API + f"/analyses/{analysis_id}/data/tables"
        st, body = self._http("POST", url, self._auth_headers(), payload)
        if st not in (200, 201):
            raise RuntimeError(f"Spotfire create_data_table error {st}: {body[:200]}")
        result = json.loads(body)
        return result.get("tableName", table_name)


# ── high-level pipeline function ──────────────────────────────────────────────

def run_spotfire(
    compounds:   List[Dict],     # [{"smiles": str, "name": str, ...}]
    analysis_id: str,
    table_name:  str             = "AQOE_Results",
    target:      str             = "",
    top_hits:    int             = 500,
    base_url:    str             = "https://spotfire.example.com",
    username:    str             = "",
    password:    str             = "",
    aqoe_url:    str             = "http://localhost:8000",
    aqoe_key:    str             = "",
    aqoe_http_fn: Optional[HttpFunc] = None,
    sf_http_fn:   Optional[HttpFunc] = None,
    log_fn                       = None,
    engine:      str             = "",
) -> Tuple[int, str]:
    """
    Screen compounds with AQOE and push results to Spotfire analysis.

    Returns (rows_written, table_name).
    """
    def _log(msg: str) -> None:
        (log_fn or (lambda m: print(m, file=sys.stderr)))(msg)

    from aqoe_http import AqoeHttpClient

    valid = [c for c in compounds if c.get("smiles")]
    skipped = len(compounds) - len(valid)
    if skipped:
        _log(f"[spotfire] skipped {skipped} compounds with no SMILES")
    if not valid:
        raise ValueError("No valid compounds with SMILES")

    # AQOE screen
    aqoe = AqoeHttpClient(base_url=aqoe_url, api_key=aqoe_key, http_fn=aqoe_http_fn, engine=engine)
    if not aqoe.health():
        raise RuntimeError(f"AQOE server unreachable: {aqoe_url}")
    smiles = [c["smiles"] for c in valid]
    hits   = aqoe.screen(smiles, target=target, top_hits=top_hits)
    _log(f"[spotfire] AQOE returned {len(hits)} hits")

    # build rows for Spotfire
    # 2026-08-21 fix: a hit_entry from /pharma/screen-smiles
    # (api/routes/pharma.py) has no "score" field -- the real per-hit
    # composite [0,1] score is "candidate_score". This made the sort a
    # no-op and AQOE_Score always 0.0.
    smiles_to_cpd = {c["smiles"]: c for c in valid}
    rows: List[Dict] = []
    for rank, hit in enumerate(sorted(hits, key=lambda h: h.get("candidate_score", 0), reverse=True), 1):
        smi  = hit.get("smiles", "")
        orig = smiles_to_cpd.get(smi, {})
        rows.append({
            **orig,
            "SMILES":     smi,
            "Name":       orig.get("name", hit.get("name", f"hit_{rank}")),
            "AQOE_Score": round(float(hit.get("candidate_score", 0.0)), 6),
            "AQOE_Rank":  rank,
            "AQOE_Target": target,
        })

    # push to Spotfire
    sf = SpotfireClient(base_url, username, password, http_fn=sf_http_fn)
    sf.get_analysis(analysis_id)                    # verify exists
    _log(f"[spotfire] analysis '{analysis_id}' verified")

    cols = list(rows[0].keys()) if rows else []
    written = sf.update_data_table(analysis_id, table_name, rows, columns=cols)
    _log(f"[spotfire] '{table_name}' updated with {written} rows in analysis '{analysis_id}'")
    return written, table_name


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse, csv, os

    p = argparse.ArgumentParser(description="Push AQOE results to Spotfire analysis")
    p.add_argument("--input",       required=True, help="CSV with smiles,name columns")
    p.add_argument("--analysis-id", required=True)
    p.add_argument("--table-name",  default="AQOE_Results")
    p.add_argument("--target",      default="")
    p.add_argument("--top-hits",    type=int, default=500)
    p.add_argument("--sf-url",      default=os.environ.get("SF_BASE_URL",  "https://spotfire.example.com"))
    p.add_argument("--sf-username", default=os.environ.get("SF_USERNAME",  ""))
    p.add_argument("--sf-password", default=os.environ.get("SF_PASSWORD",  ""))
    p.add_argument("--aqoe-url",    default=os.environ.get("AQOE_BASE_URL","http://localhost:8000"))
    p.add_argument("--aqoe-key",    default=os.environ.get("AQOE_API_KEY", ""))
    p.add_argument("--engine",      default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    args = p.parse_args()

    with open(args.input, newline="", encoding="utf-8") as f:
        compounds = list(csv.DictReader(f))

    written, tname = run_spotfire(
        compounds=compounds,
        analysis_id=args.analysis_id,
        table_name=args.table_name,
        target=args.target,
        top_hits=args.top_hits,
        base_url=args.sf_url,
        username=args.sf_username,
        password=args.sf_password,
        aqoe_url=args.aqoe_url,
        aqoe_key=args.aqoe_key,
        log_fn=lambda m: print(m),
        engine=args.engine,
    )
    print(f"Written {written} rows to Spotfire table '{tname}'")


if __name__ == "__main__":
    _cli()
