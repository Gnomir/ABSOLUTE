"""Shared injectable HTTP client for AQOE Schrödinger scripts."""
from __future__ import annotations
import json
import urllib.request
import urllib.error
from typing import Any, Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]
VERSION  = "1.0.0"
API_V1   = "/api/v1"


def default_http(method: str, url: str, headers: Dict[str, str], body: str) -> Tuple[int, str]:
    data = body.encode("utf-8") if body else None
    req  = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as exc:
        return 0, str(exc)


class AqoeHttpClient:
    def __init__(self, base_url: str = "http://localhost:8000", api_key: str = "",
                 http_fn: Optional[HttpFunc] = None, engine: str = "") -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key  = api_key
        self._http     = http_fn or default_http
        # K-320 (19.09.2026, партнер): "онови інтеграційні додатки до
        # шрьодінгеру та інші" -- same X-AQOE-Engine-Mode per-request
        # header K-319 wired into aqoe-cli/mcp_server (checked by
        # api/middleware/engine_pref.py before any license/tier lookup
        # at all -- works with a plain license key, no JWT needed).
        # Set once per client instance (not per-call): "auto"/
        # "rust_native"/"wasm"/"wasm_unlimited" ("python" deliberately
        # excluded, K-318: never a user-selectable choice).
        self._engine   = engine

    def _auth_headers(self) -> Dict[str, str]:
        h: Dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key.startswith("aqoe_"):
            h["Authorization"] = f"Bearer {self._api_key}"
        elif self._api_key:
            h["X-License-Key"] = self._api_key
        if self._engine:
            h["X-AQOE-Engine-Mode"] = self._engine
        return h

    def _call(self, method: str, path: str, body: Any = None) -> Any:
        url  = self._base_url + API_V1 + path
        raw  = json.dumps(body) if body is not None else ""
        st, text = self._http(method, url, self._auth_headers(), raw)
        if st == 0 or st >= 400:
            raise RuntimeError(f"AQOE HTTP {st}")
        return json.loads(text)

    def health(self) -> bool:
        st, _ = self._http("GET", self._base_url + "/health", self._auth_headers(), "")
        return 200 <= st < 400

    def screen(self, compounds: List[str], target: str = "unknown",
               top_hits: int = 500) -> Dict[str, Any]:
        return self._call("POST", "/pharma/screen-smiles", {
            "compounds": compounds, "target_protein": target or "unknown",
            "top_hits": top_hits, "apply_lipinski_filter": False,
        })

    def admet(self, smiles: str) -> Dict[str, Any]:
        return self._call("POST", "/pharma/admet-smiles", {"smiles": smiles})
