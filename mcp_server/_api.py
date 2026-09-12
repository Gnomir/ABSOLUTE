"""HTTP client — тонка обгортка над нашим FastAPI на localhost:8000."""
import os
import httpx

_BASE = os.getenv("AQOE_API_URL", "http://localhost:8000/api/v1")
_TIMEOUT = 30.0
_LICENSE_KEY = os.getenv("AQOE_LICENSE_KEY", "UNLIMITED-TEST-KEY-DEV")
# Personal developer API key (aqoe_live_*/aqoe_test_*, created by the client
# themselves in the web portal's /developer tab). X-License-Key controls
# compute quota/tier and stays shared/static; this key is what lets the
# backend attribute a run to the SPECIFIC client running this MCP server, so
# results actually persist into their account history (api/routes/pharma.py
# ::_persist_pharma_history via api/utils/org_manager.py::resolve_account_id)
# instead of silently going unsaved. Optional — omit it and the server still
# works exactly as before, just without per-account persistence.
_DEVELOPER_KEY = os.getenv("AQOE_DEVELOPER_KEY", "")


def _headers() -> dict:
    headers = {"X-License-Key": _LICENSE_KEY}
    if _DEVELOPER_KEY:
        headers["Authorization"] = f"Bearer {_DEVELOPER_KEY}"
    return headers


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


async def get_raw(path: str, params: dict | None = None) -> tuple[bytes, dict]:
    """GET a non-JSON response (e.g. K-270's docking-export SDF file) --
    returns (raw body bytes, response headers) instead of parsing JSON."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
        r = await c.get(f"{_BASE}{path}", params=params or {}, headers=_headers())
        r.raise_for_status()
        return r.content, dict(r.headers)


async def post_multipart(path: str, filename: str, file_bytes: bytes, data: dict) -> dict:
    """multipart/form-data POST -- needed for /pharma/prefilter/upload (K-255),
    the first MCP tool that has to send a real file, not a JSON body. httpx's
    `files=`/`data=` kwargs build the multipart body itself; the shared JSON
    Content-Type in _headers() would be wrong here, so pass only the auth
    headers (never set Content-Type manually — httpx computes the multipart
    boundary itself)."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
        r = await c.post(
            f"{_BASE}{path}",
            files={"file": (filename, file_bytes, "text/csv")},
            data=data,
            headers=_headers(),
        )
        r.raise_for_status()
        return r.json()
