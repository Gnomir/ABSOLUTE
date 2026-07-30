"""
A.B.S.O.L.U.T.E. SDK — HTTP transport layer

Supports both sync (urllib) and async (aiohttp/httpx if available) modes.
Zero required dependencies — works with stdlib only.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .exceptions import (
    AbsoluteError,
    AuthenticationError,
    ConnectionError as AbsoluteConnectionError,
    LicenseError,
    RateLimitError,
    ServerError,
)

_DEFAULT_TIMEOUT = 30


def _build_headers(
    license_key: str,
    extra: dict[str, str] | None = None,
    developer_key: str = "",
) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "absolute-sdk-python/4.0.0",
    }
    if developer_key:
        headers["Authorization"] = f"Bearer {developer_key}"
    elif license_key:
        headers["X-License-Key"] = license_key
    if extra:
        headers.update(extra)
    return headers


def _raise_for_status(status: int, body: bytes, url: str) -> None:
    try:
        data = json.loads(body)
        detail = data.get("detail", body.decode("utf-8", errors="replace")[:300])
    except Exception:
        detail = body.decode("utf-8", errors="replace")[:300]

    if status == 401:
        raise AuthenticationError(
            f"Authentication failed ({url}): {detail}", status_code=401, detail=detail
        )
    if status == 403:
        raise LicenseError(
            f"License invalid or quota exceeded ({url}): {detail}", status_code=403, detail=detail
        )
    if status == 429:
        raise RateLimitError(f"Rate limit exceeded ({url}): {detail}")
    if status >= 500:
        raise ServerError(
            f"Server error {status} ({url}): {detail}", status_code=status, detail=detail
        )
    if status >= 400:
        raise AbsoluteError(
            f"HTTP {status} ({url}): {detail}", status_code=status, detail=detail
        )


# ─── Synchronous transport ────────────────────────────────────────────────────

class SyncTransport:
    def __init__(
        self,
        base_url: str,
        license_key: str,
        timeout: int = _DEFAULT_TIMEOUT,
        developer_key: str = "",
    ):
        self.base_url = base_url.rstrip("/")
        self.license_key = license_key
        self.developer_key = developer_key
        self.timeout = timeout

    def request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        url = self.base_url + path
        headers = _build_headers(self.license_key, extra_headers, self.developer_key)
        payload = json.dumps(body).encode("utf-8") if body is not None else None

        req = urllib.request.Request(url, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
                if not raw:
                    return {}
                return json.loads(raw)
        except urllib.error.HTTPError as e:
            raw = e.read()
            _raise_for_status(e.code, raw, url)
            raise  # unreachable but satisfies type checker
        except urllib.error.URLError as e:
            raise AbsoluteConnectionError(
                f"Cannot connect to A.B.S.O.L.U.T.E. server at {self.base_url}: {e.reason}"
            ) from e
        except TimeoutError as e:
            raise AbsoluteConnectionError(
                f"Request timed out after {self.timeout}s ({url})"
            ) from e

    def request_raw(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> bytes:
        """Like request() but returns raw bytes (for streaming/binary responses)."""
        url = self.base_url + path
        headers = _build_headers(self.license_key, extra_headers, self.developer_key)
        payload = json.dumps(body).encode("utf-8") if body is not None else None

        req = urllib.request.Request(url, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            _raise_for_status(e.code, raw, url)
            raise
        except urllib.error.URLError as e:
            raise AbsoluteConnectionError(
                f"Cannot connect to A.B.S.O.L.U.T.E. server at {self.base_url}: {e.reason}"
            ) from e

    def get(self, path: str, **kwargs: Any) -> dict[str, Any]:
        return self.request("GET", path, **kwargs)

    def get_raw(self, path: str) -> bytes:
        """GET request returning raw bytes (for NDJSON / binary exports)."""
        return self.request_raw("GET", path)

    def post(self, path: str, body: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        return self.request("POST", path, body=body, **kwargs)

    def put(self, path: str, body: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        return self.request("PUT", path, body=body, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> dict[str, Any]:
        return self.request("DELETE", path, **kwargs)


# ─── Async transport (requires aiohttp or httpx) ──────────────────────────────

class AsyncTransport:
    """
    Async HTTP transport.

    Prefers ``aiohttp`` → ``httpx`` → falls back to asyncio + urllib
    (stdlib asyncio does not have native async HTTP, so this falls back to
    running the sync transport in a thread pool executor).
    """

    def __init__(
        self,
        base_url: str,
        license_key: str,
        timeout: int = _DEFAULT_TIMEOUT,
        developer_key: str = "",
    ):
        self.base_url = base_url.rstrip("/")
        self.license_key = license_key
        self.developer_key = developer_key
        self.timeout = timeout
        self._sync = SyncTransport(base_url, license_key, timeout, developer_key)
        self._session: Any = None  # aiohttp.ClientSession when open

    async def _ensure_session(self) -> Any:
        if self._session is None:
            try:
                import aiohttp  # type: ignore[import]
                self._session = aiohttp.ClientSession(
                    headers=_build_headers(self.license_key, developer_key=self.developer_key),
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                )
                self._backend = "aiohttp"
            except ImportError:
                self._backend = "threadpool"
        return self._session

    async def request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        await self._ensure_session()

        if self._backend == "aiohttp":
            import aiohttp  # type: ignore[import]

            url = self.base_url + path
            kwargs: dict[str, Any] = {}
            if body is not None:
                kwargs["json"] = body

            try:
                async with self._session.request(method, url, **kwargs) as resp:
                    raw = await resp.read()
                    if resp.status >= 400:
                        _raise_for_status(resp.status, raw, url)
                    return json.loads(raw)
            except aiohttp.ClientConnectionError as e:
                raise AbsoluteConnectionError(
                    f"Cannot connect to A.B.S.O.L.U.T.E. server at {self.base_url}: {e}"
                ) from e
        else:
            # Fallback: run sync transport in thread pool
            import asyncio
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(
                None, lambda: self._sync.request(method, path, body)
            )

    async def get(self, path: str) -> dict[str, Any]:
        return await self.request("GET", path)

    async def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return await self.request("POST", path, body=body)

    async def close(self) -> None:
        if self._session is not None and self._backend == "aiohttp":
            await self._session.close()
            self._session = None
