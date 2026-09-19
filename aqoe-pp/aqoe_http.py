"""Shared injectable HTTP client for AQOE Pipeline Pilot components."""
from __future__ import annotations

import json
import urllib.request
import urllib.error
from typing import Any, Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

VERSION = "1.0.0"
API_V1 = "/api/v1"


def default_http(method: str, url: str, headers: Dict[str, str], body: str) -> Tuple[int, str]:
    data = body.encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as exc:
        return 0, str(exc)


class AqoeHttpClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: str = "",
        http_fn: Optional[HttpFunc] = None,
        engine: str = "",
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._http = http_fn or default_http
        # K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode per-request
        # header K-319 wired into aqoe-cli/mcp_server -- works with a
        # plain license key, no JWT needed.
        self._engine = engine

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
        url = self._base_url + API_V1 + path
        raw = json.dumps(body) if body is not None else ""
        status, text = self._http(method, url, self._auth_headers(), raw)
        if status == 0 or status >= 400:
            raise RuntimeError(f"AQOE HTTP {status}")
        return json.loads(text)

    def health(self) -> bool:
        url = self._base_url + "/health"
        status, _ = self._http("GET", url, self._auth_headers(), "")
        return 200 <= status < 400

    def screen(
        self,
        compounds: List[str],
        target: str = "unknown",
        top_hits: int = 500,
        apply_lipinski: bool = False,
    ) -> Dict[str, Any]:
        return self._call("POST", "/pharma/screen-smiles", {
            "compounds": compounds,
            "target_protein": target or "unknown",
            "top_hits": top_hits,
            "apply_lipinski_filter": apply_lipinski,
        })

    def admet(self, smiles: str) -> Dict[str, Any]:
        return self._call("POST", "/pharma/admet-smiles", {"smiles": smiles})

    def compute(self, qubits: int, target: float = 1.0) -> Dict[str, Any]:
        # 2026-08-21 fix: real /optimize (api/routes/optimize.py::OptimizeRequest)
        # requires `engine` (logistics|finance|general) and `qubit_count` -- this
        # was sending `qubits`/`target`, neither of which the model accepts,
        # causing a real 422 (missing required fields `engine`, `qubit_count`).
        # `target` is accepted by no OptimizeRequest field and is silently
        # ignored server-side even when present, so it is no longer sent.
        return self._call("POST", "/optimize", {
            "engine": "general",
            "qubit_count": int(qubits),
        })
