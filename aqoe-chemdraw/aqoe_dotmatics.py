"""
AQOE → Dotmatics Browser/Register REST adapter.

Registers AQOE-screened hits in the corporate compound registry
(Dotmatics Register) and makes them searchable in Dotmatics Browser
with AQOE_Score / AQOE_Rank as searchable custom fields.

Dotmatics REST API base: https://your-company.dotmatics.com
  Auth:     POST /browser/auth/login → session token (X-DT-Token header)
  Register: POST /register/api/v1/compounds
  Browser:  GET/POST /browser/api/v1/compounds
"""
from __future__ import annotations

import json
import sys
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

_DT_AUTH     = "/browser/auth/login"
_DT_REGISTER = "/register/api/v1/compounds"
_DT_BROWSER  = "/browser/api/v1/compounds"
_DT_SEARCH   = "/browser/api/v1/search"


# ── Dotmatics client ──────────────────────────────────────────────────────────

class DotmaticsClient:
    """Thin REST wrapper for Dotmatics Browser/Register."""

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        http_fn:  Optional[HttpFunc] = None,
    ):
        self._base     = base_url.rstrip("/")
        self._username = username
        self._password = password
        from aqoe_http import _default_http
        self._http  = http_fn or _default_http
        self._token = ""

    # ── auth ──────────────────────────────────────────────────────────────────

    def authenticate(self) -> str:
        """POST /browser/auth/login → returns session token string."""
        payload = json.dumps({"username": self._username, "password": self._password})
        hdrs    = {"Content-Type": "application/json"}
        st, body = self._http("POST", self._base + _DT_AUTH, hdrs, payload)
        if st == 401:
            raise ValueError("Dotmatics authentication failed: invalid credentials")
        if st not in (200, 201):
            raise RuntimeError(f"Dotmatics auth error {st}: {body[:200]}")
        self._token = json.loads(body).get("token", "")
        return self._token

    def _auth_headers(self) -> Dict[str, str]:
        if not self._token:
            self.authenticate()
        return {"X-DT-Token": self._token, "Content-Type": "application/json"}

    # ── compound search ───────────────────────────────────────────────────────

    def search_by_smiles(self, smiles: str, search_type: str = "exact") -> List[Dict]:
        """Search Browser for compounds by SMILES (exact/substructure/similarity)."""
        payload = json.dumps({"smiles": smiles, "searchType": search_type, "limit": 20})
        st, body = self._http("POST", self._base + _DT_SEARCH,
                              self._auth_headers(), payload)
        if st != 200:
            raise RuntimeError(f"Dotmatics search error {st}: {body[:200]}")
        data = json.loads(body)
        return data if isinstance(data, list) else data.get("compounds", [])

    def get_compound(self, compound_id: str) -> Dict:
        """Retrieve a single compound record by registry ID."""
        st, body = self._http("GET", self._base + _DT_BROWSER + f"/{compound_id}",
                              self._auth_headers(), "")
        if st == 404:
            raise ValueError(f"Dotmatics compound '{compound_id}' not found")
        if st != 200:
            raise RuntimeError(f"Dotmatics /compounds/{compound_id} error {st}: {body[:200]}")
        return json.loads(body)

    # ── compound registration ──────────────────────────────────────────────────

    def register_compound(
        self,
        smiles:     str,
        name:       str,
        properties: Optional[Dict] = None,
    ) -> Dict:
        """
        Register a compound in Dotmatics Register.
        Returns dict with 'registration_number' and 'id'.
        """
        payload = json.dumps({
            "smiles":     smiles,
            "name":       name,
            "properties": properties or {},
        })
        st, body = self._http("POST", self._base + _DT_REGISTER,
                              self._auth_headers(), payload)
        if st not in (200, 201):
            raise RuntimeError(f"Dotmatics register error {st}: {body[:200]}")
        return json.loads(body)

    def batch_register(self, compounds: List[Dict]) -> List[Dict]:
        """
        Register multiple compounds, returning list of registration results.
        Each result has 'registration_number', 'id', and optionally 'error'.
        Per-compound error isolation: one failure doesn't stop the batch.
        """
        results = []
        for cpd in compounds:
            try:
                props = {k: v for k, v in cpd.items()
                         if k not in ("smiles", "name")}
                reg = self.register_compound(cpd["smiles"], cpd.get("name", ""), props)
                reg["_input_smiles"] = cpd["smiles"]
                results.append(reg)
            except Exception as exc:
                results.append({"error": str(exc), "_input_smiles": cpd.get("smiles", "")})
        return results


# ── high-level pipeline function ──────────────────────────────────────────────

def run_dotmatics(
    compounds:  List[Dict],   # [{"smiles", "name", "aqoe_score", "aqoe_rank", ...}]
    base_url:   str           = "https://your-company.dotmatics.com",
    username:   str           = "",
    password:   str           = "",
    http_fn:    Optional[HttpFunc] = None,
    log_fn                    = None,
) -> Tuple[int, List[str]]:
    """
    Register AQOE-screened compounds in Dotmatics Register.

    Returns (registered_count, registration_numbers).
    """
    def _log(msg: str) -> None:
        (log_fn or (lambda m: print(m, file=sys.stderr)))(msg)

    valid = [c for c in compounds if c.get("smiles", "").strip()]
    if not valid:
        raise ValueError("No valid compounds with SMILES to register")
    skipped = len(compounds) - len(valid)
    if skipped:
        _log(f"[dotmatics] skipped {skipped} compounds with no SMILES")

    client = DotmaticsClient(base_url, username, password, http_fn=http_fn)
    client.authenticate()
    _log(f"[dotmatics] authenticated, registering {len(valid)} compounds")

    results = client.batch_register(valid)
    ok      = [r for r in results if "error" not in r]
    reg_nums = [r.get("registration_number", r.get("id", "")) for r in ok]
    _log(f"[dotmatics] registered {len(ok)}/{len(valid)} compounds")

    return len(ok), reg_nums


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse, csv, os

    p = argparse.ArgumentParser(description="Register AQOE hits in Dotmatics")
    p.add_argument("--input",    required=True, help="CSV with smiles,name,aqoe_score columns")
    p.add_argument("--base-url", default=os.environ.get("DT_BASE_URL",  "https://your-company.dotmatics.com"))
    p.add_argument("--username", default=os.environ.get("DT_USERNAME",  ""))
    p.add_argument("--password", default=os.environ.get("DT_PASSWORD",  ""))
    args = p.parse_args()

    with open(args.input, newline="", encoding="utf-8") as f:
        compounds = list(csv.DictReader(f))

    count, reg_nums = run_dotmatics(
        compounds=compounds,
        base_url=args.base_url,
        username=args.username,
        password=args.password,
        log_fn=lambda m: print(m),
    )
    print(f"Registered {count} compounds. Reg#: {reg_nums[:5]}{'...' if len(reg_nums) > 5 else ''}")


if __name__ == "__main__":
    _cli()
