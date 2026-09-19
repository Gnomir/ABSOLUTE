"""AQOE HTTP transport — injectable for testing."""
import json
import urllib.request
import urllib.error
from typing import Callable, Dict, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]


def _default_http(method: str, url: str, headers: Dict[str, str], body: str) -> Tuple[int, str]:
    data = body.encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")
    except Exception as exc:
        raise RuntimeError(str(exc)) from exc


class AqoeHttpClient:
    def __init__(self, base_url: str, api_key: str = "", http_fn: HttpFunc = None, engine: str = ""):
        self._base = base_url.rstrip("/")
        self._key = api_key
        self._http = http_fn or _default_http
        # K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode per-request
        # header K-319 wired into aqoe-cli/mcp_server -- works with a
        # plain license key, no JWT needed.
        self._engine = engine

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._key:
            # BUG FIX (2026-08-14): api/middleware/license_checker.py only ever
            # reads X-License-Key -- this sent X-API-Key, which the middleware
            # silently ignores (falls through to the unlicensed/free-tier path,
            # or 401s outright), so every real call from this client failed
            # authentication regardless of a valid key being supplied.
            h["X-License-Key"] = self._key
        if self._engine:
            h["X-AQOE-Engine-Mode"] = self._engine
        return h

    def health(self) -> bool:
        st, _ = self._http("GET", f"{self._base}/health", self._headers(), "")
        return 200 <= st < 300

    def screen(self, smiles_list, target: str = "unknown", top_hits: int = 50):
        payload = json.dumps({"compounds": smiles_list, "target_protein": target, "top_hits": top_hits})
        st, body = self._http("POST", f"{self._base}/api/v1/pharma/screen-smiles", self._headers(), payload)
        if st != 200:
            raise RuntimeError(f"AQOE screen failed: HTTP {st}")
        return json.loads(body).get("hits", [])
