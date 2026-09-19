"""
AQOE Compute — Pipeline Pilot Protocol Component
Appends O(1) quantum amplitude probability to each record.

Reads a numeric property (e.g. "Qubits" or any integer column) and writes
back the quantum probability. Useful as a decision gate in PP protocols.

Compatible with Pipeline Pilot 2018+ (Python 3 runtime).
"""
from __future__ import annotations
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from aqoe_http import AqoeHttpClient

try:
    import scitegic.component as _sc
    _PP_AVAILABLE = True
except ImportError:
    _sc = None
    _PP_AVAILABLE = False

COMPONENT_NAME = "AQOE Compute"
VERSION = "1.0.0"


def _param(comp_api, name: str, default: str = "") -> str:
    try:
        v = comp_api.GetPropertyValue(name)
        return v if v is not None else default
    except Exception:
        return default


def run_compute(comp_api, record_iter, http_fn=None):
    """
    Core compute logic — testable without Pipeline Pilot.

    Reads QubitProperty from each record (integer), calls /optimize,
    writes aqoe_probability back. Returns list of processed records.
    """
    base_url       = _param(comp_api, "BaseURL", "http://localhost:8000").rstrip("/")
    api_key        = _param(comp_api, "APIKey", "")
    # K-320 (19.09.2026, партнер): optional "Engine" component property --
    # same X-AQOE-Engine-Mode per-request header K-319 wired into
    # aqoe-cli/mcp_server (a REQUEST choice of which engine to force, not
    # to be confused with the aqoe_engine OUTPUT field below, which
    # reports which engine actually ran per-record).
    request_engine = _param(comp_api, "Engine", "")
    qubit_prop     = _param(comp_api, "QubitProperty", "Qubits") or "Qubits"
    default_qubits = int(_param(comp_api, "DefaultQubits", "1024") or 1024)
    amplitude_target = float(_param(comp_api, "AmplitudeTarget", "1.0") or 1.0)

    client = AqoeHttpClient(base_url, api_key, http_fn, engine=request_engine)
    out: list = []

    for record in record_iter:
        raw = record.get(qubit_prop)
        try:
            qubits = int(raw) if raw is not None else default_qubits
        except (ValueError, TypeError):
            qubits = default_qubits
        try:
            data = client.compute(qubits, amplitude_target)
            # 2026-08-21 fix: /optimize's real response nests the amplitude
            # under result.{probability,quantum_engine} (OptimizeResponse in
            # api/routes/optimize.py) -- the top level only has status/engine
            # (echoes the request's engine="general", not the compute engine
            # label)/qubit_count/result/computation_time/confidence.
            result = data.get("result", {}) or {}
            record["aqoe_probability"] = result.get("probability", 0.0)
            record["aqoe_engine"]      = result.get("quantum_engine", "")
        except Exception:
            record["aqoe_probability"] = 0.0
            record["aqoe_engine"]      = "error"
        out.append(record)

    return out


if _PP_AVAILABLE:
    class AqoeComputeComponent(_sc.Component):  # type: ignore[misc]
        def RunBegin(self):
            self._api = _sc.Component
            self._qubit_prop     = _param(self._api, "QubitProperty", "Qubits") or "Qubits"
            self._default_qubits = int(_param(self._api, "DefaultQubits", "1024") or 1024)
            self._amp_target     = float(_param(self._api, "AmplitudeTarget", "1.0") or 1.0)
            self._client = AqoeHttpClient(
                _param(self._api, "BaseURL", "http://localhost:8000").rstrip("/"),
                _param(self._api, "APIKey", ""),
                engine=_param(self._api, "Engine", ""),
            )

        def Run(self, record):
            raw = record.GetPropertyValue(self._qubit_prop)
            try:
                qubits = int(raw) if raw is not None else self._default_qubits
            except (ValueError, TypeError):
                qubits = self._default_qubits
            try:
                data = self._client.compute(qubits, self._amp_target)
                result = data.get("result", {}) or {}
                record.SetPropertyValue("aqoe_probability", result.get("probability", 0.0))
                record.SetPropertyValue("aqoe_engine",      result.get("quantum_engine", ""))
            except Exception as exc:
                self._api.SetStatus(f"AQOE warning: {exc}")
                record.SetPropertyValue("aqoe_probability", 0.0)
            self._api.AddToOutputPortByName("Output", record)
