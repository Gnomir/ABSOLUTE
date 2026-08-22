"""HTTP transport — stdlib only, zero required dependencies."""

import json
import urllib.request
import urllib.error
import time
from typing import Any

from aqoe.exceptions import (
    AqoeError,
    AuthenticationError,
    RateLimitError,
    QuotaExceededError,
    AqoeConnectionError,
)

_DEFAULT_TIMEOUT = 30
_DEFAULT_BASE_URL = "https://api.realityforge.io"


class HttpTransport:
    """Minimal HTTP client using urllib (stdlib only).

    Sends JSON requests to the AQOE API and handles errors.
    """

    def __init__(
        self,
        api_key: str | None,
        base_url: str = _DEFAULT_BASE_URL,
        timeout: int = _DEFAULT_TIMEOUT,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _headers(self) -> dict:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "aqoe-sdk/1.0.0 python",
        }
        if self.api_key:
            # Support both developer API keys and license keys
            if self.api_key.startswith("aqoe_"):
                h["Authorization"] = f"Bearer {self.api_key}"
            else:
                h["X-License-Key"] = self.api_key
        return h

    def post(self, path: str, body: dict) -> dict:
        url = f"{self.base_url}/api/v1{path}"
        data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers=self._headers(), method="POST")
        return self._send(req)

    def post_raw(self, path: str, body: dict) -> str:
        """Like post(), but returns the raw decoded response body instead of
        json.loads()-ing it. Needed for endpoints that stream a non-JSON
        payload (e.g. POST /pharma/export returns text/csv or
        text/tab-separated-values, not JSON) -- calling post() against
        those always raised AqoeError("Invalid JSON response...") since
        json.loads() can never parse CSV."""
        url = f"{self.base_url}/api/v1{path}"
        data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers=self._headers(), method="POST")
        return self._send_raw(req)

    def get(self, path: str, params: dict | None = None) -> dict:
        url = f"{self.base_url}/api/v1{path}"
        if params:
            from urllib.parse import urlencode
            url = f"{url}?{urlencode(params)}"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        return self._send(req)

    def get_direct(self, path: str) -> dict:
        """GET without /api/v1 prefix — for root-level endpoints like /health."""
        url = f"{self.base_url}{path}"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        return self._send(req)

    def delete(self, path: str) -> dict:
        url = f"{self.base_url}/api/v1{path}"
        req = urllib.request.Request(url, headers=self._headers(), method="DELETE")
        return self._send(req)

    def _send(self, req: urllib.request.Request) -> dict:
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read().decode()
                return json.loads(body)
        except urllib.error.HTTPError as e:
            self._raise_http_error(e)
        except urllib.error.URLError as e:
            self._raise_url_error(e)
        except json.JSONDecodeError as e:
            raise AqoeError(f"Invalid JSON response from API: {e}")

    def _send_raw(self, req: urllib.request.Request) -> str:
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read().decode()
        except urllib.error.HTTPError as e:
            self._raise_http_error(e)
        except urllib.error.URLError as e:
            self._raise_url_error(e)

    def _raise_http_error(self, e: urllib.error.HTTPError) -> None:
        status = e.code
        try:
            body = json.loads(e.read().decode())
            msg = body.get("detail") or body.get("message") or str(body)
        except Exception:
            msg = str(e)

        if status == 401:
            raise AuthenticationError(
                f"Invalid API key. Get yours at https://app.realityforge.io/developer\n{msg}",
                status_code=401,
            )
        if status == 429:
            retry = int(e.headers.get("Retry-After", 60))
            raise RateLimitError(msg, retry_after=retry)
        if status == 402:
            raise QuotaExceededError(
                f"Credit balance exhausted. Top up at https://app.realityforge.io/billing\n{msg}",
                status_code=402,
            )
        raise AqoeError(msg, status_code=status)

    def _raise_url_error(self, e: urllib.error.URLError) -> None:
        raise AqoeConnectionError(
            f"Cannot connect to AQOE API ({self.base_url}): {e.reason}\n"
            "Check your internet connection or set a custom base_url."
        )
