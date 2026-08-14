"""Injectable HTTP transport -- same pattern as the platform's aqoe-* lab
integration packages (see aqoe-cdd/aqoe_http.py). stdlib-only, so this
package has zero required dependencies for its non-LLM half.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable, Dict, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]


def default_http(method: str, url: str, headers: Dict[str, str], body: str) -> Tuple[int, str]:
    data = body.encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")
    except Exception as exc:
        raise RuntimeError(str(exc)) from exc


class PublicApiClient:
    """Thin client for A.B.S.O.L.U.T.E.'s PUBLIC pharma REST API.

    This is the only network surface this shell ever touches on our side --
    the same endpoints any external customer/SDK calls, over plain HTTPS.
    It never imports api.routes.* or core.* (see tests/test_no_core_imports.py).
    """

    def __init__(self, base_url: str = "https://api.realityforge.io",
                 license_key: str = "", http_fn: HttpFunc = None):
        self._base = base_url.rstrip("/")
        self._key = license_key
        self._http = http_fn or default_http

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._key:
            headers["X-License-Key"] = self._key
        return headers

    def post(self, path: str, payload: Dict) -> Dict:
        body = json.dumps(payload)
        status, text = self._http("POST", f"{self._base}{path}", self._headers(), body)
        if status != 200:
            raise RuntimeError(f"{path} failed: HTTP {status} -- {text[:300]}")
        return json.loads(text)
