"""AQOE HTTP client — injectable transport for ChemDraw/Dotmatics integration."""
from __future__ import annotations

import json
import urllib.request
from typing import Callable, Dict, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

VERSION = "1.0.0"
API_V1  = "/api/v1"

_DEFAULT_TIMEOUT = 60


def _default_http(method: str, url: str, headers: Dict[str, str], body: str) -> Tuple[int, str]:
    data = body.encode("utf-8") if body else None
    req  = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=_DEFAULT_TIMEOUT) as r:
            return r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as exc:
        return 0, str(exc)


class AqoeHttpClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key:  str = "",
        http_fn:  Optional[HttpFunc] = None,
        engine:   str = "",
    ):
        self._base_url = base_url.rstrip("/")
        self._api_key  = api_key
        self._http     = http_fn or _default_http
        # K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode per-request
        # header K-319 wired into aqoe-cli/mcp_server -- works with a
        # plain license key, no JWT needed.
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

    def health(self) -> bool:
        st, _ = self._http("GET", self._base_url + "/health", self._auth_headers(), "")
        return 200 <= st < 400

    def screen(self, smiles: list, target: str = "", top_hits: int = 500) -> list:
        payload = json.dumps({"compounds": smiles, "target_protein": target, "top_hits": top_hits})
        st, body = self._http("POST", self._base_url + API_V1 + "/pharma/screen-smiles",
                              self._auth_headers(), payload)
        if st != 200:
            raise RuntimeError(f"AQOE screen error {st}: {body[:200]}")
        return json.loads(body).get("hits", [])

    def admet(self, smiles: str) -> dict:
        payload = json.dumps({"smiles": smiles})
        st, body = self._http("POST", self._base_url + API_V1 + "/pharma/admet-smiles",
                              self._auth_headers(), payload)
        if st != 200:
            raise RuntimeError(f"AQOE admet error {st}: {body[:200]}")
        return json.loads(body)
