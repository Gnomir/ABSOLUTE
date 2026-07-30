"""HTTP client — тонка обгортка над нашим FastAPI на localhost:8000."""
import os
import httpx

_BASE = os.getenv("AQOE_API_URL", "http://localhost:8000/api/v1")
_TIMEOUT = 30.0
_LICENSE_KEY = os.getenv("AQOE_LICENSE_KEY", "UNLIMITED-TEST-KEY-DEV")


def _headers() -> dict:
    return {"X-License-Key": _LICENSE_KEY}


async def post(path: str, body: dict) -> dict:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
        r = await c.post(f"{_BASE}{path}", json=body, headers=_headers())
        r.raise_for_status()
        return r.json()


async def get(path: str, params: dict | None = None) -> dict:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
        r = await c.get(f"{_BASE}{path}", params=params or {}, headers=_headers())
        r.raise_for_status()
        return r.json()
