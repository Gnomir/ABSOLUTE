"""
AQOE Health — Pipeline Pilot Protocol Component
Verifies AQOE API connectivity and emits a single status record.

Place this component at the START of any AQOE protocol to confirm the
connection before processing thousands of molecules. If unreachable, the
protocol fails fast with a clear message instead of producing empty results.

Compatible with Pipeline Pilot 2018+ (Python 3 runtime).
"""
from __future__ import annotations
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from aqoe_http import AqoeHttpClient, default_http

try:
    import scitegic.component as _sc
    _PP_AVAILABLE = True
except ImportError:
    _sc = None
    _PP_AVAILABLE = False

COMPONENT_NAME = "AQOE Health"
VERSION = "1.0.0"


def _param(comp_api, name: str, default: str = "") -> str:
    try:
        v = comp_api.GetPropertyValue(name)
        return v if v is not None else default
    except Exception:
        return default


def run_health(comp_api, http_fn=None) -> dict:
    """
    Check AQOE API connectivity. Returns a status dict regardless of outcome.
    Testable without Pipeline Pilot.

    Returns:
        {
            "aqoe_url":       str,
            "aqoe_status":    "ok" | "unreachable" | "error: ...",
            "aqoe_engine":    str,   # e.g. "rust_native"
            "aqoe_version":   str,   # API version
            "aqoe_reachable": bool,
        }
    """
    base_url = _param(comp_api, "BaseURL", "http://localhost:8000").rstrip("/")
    api_key  = _param(comp_api, "APIKey", "")

    _http = http_fn or default_http

    headers: dict = {}
    if api_key.startswith("aqoe_"):
        headers["Authorization"] = f"Bearer {api_key}"
    elif api_key:
        headers["X-License-Key"] = api_key

    result = {
        "aqoe_url":       base_url,
        "aqoe_status":    "unreachable",
        "aqoe_engine":    "",
        "aqoe_version":   "",
        "aqoe_reachable": False,
    }

    try:
        status, text = _http("GET", base_url + "/health", headers, "")
        if 200 <= status < 400:
            data = json.loads(text) if text else {}
            result.update({
                "aqoe_status":    data.get("status", "ok"),
                "aqoe_engine":    data.get("engine", ""),
                "aqoe_version":   str(data.get("version", "")),
                "aqoe_reachable": True,
            })
        else:
            result["aqoe_status"] = f"HTTP {status}"
    except Exception as exc:
        result["aqoe_status"] = f"error: {exc}"

    return result


if _PP_AVAILABLE:
    class AqoeHealthComponent(_sc.Component):  # type: ignore[misc]
        def RunBegin(self):
            self._api  = _sc.Component
            self._fail = _param(self._api, "FailOnUnreachable", "true").lower() == "true"

        def Run(self):
            status = run_health(self._api)

            if not status["aqoe_reachable"] and self._fail:
                raise RuntimeError(
                    f"AQOE Health check FAILED — {status['aqoe_status']} — "
                    f"URL: {status['aqoe_url']}"
                )

            record = _sc.DataRecord()
            for key, val in status.items():
                record.SetPropertyValue(key, val)
            self._api.AddToOutputPortByName("Output", record)
