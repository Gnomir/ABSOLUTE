"""
AQOE ADMET — Pipeline Pilot Protocol Component
Appends full ADMET profile to each molecule record.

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

COMPONENT_NAME = "AQOE ADMET"
VERSION = "1.0.0"

# 2026-08-21 fix: real /pharma/admet-smiles response (api/routes/pharma.py)
# never had "qed" (that's a screening-result field, not an ADMET one --
# dropped, an aqoe_qed column that could only ever be empty would be more
# misleading than not having it), "bbb" (real field: bbb_class), "ppb_pct"
# (real field: plasma_protein_binding_pct), "half_life_h" (real field:
# estimated_half_life_h), or "overall_risk" (closest real field: verdict,
# a POOR/MODERATE/GOOD-style category). Output PP property names
# (aqoe_bbb, aqoe_ppb_pct, aqoe_half_life_h, aqoe_overall_risk) are kept
# unchanged so existing Pipeline Pilot protocols referencing them by name
# don't break -- only the source field read from the API response changes.
_ADMET_FIELDS = (
    ("bbb", "bbb_class"),
    ("caco2_class", "caco2_class"),
    ("bcs_class", "bcs_class"),
    ("ppb_pct", "plasma_protein_binding_pct"),
    ("half_life_h", "estimated_half_life_h"),
    ("hepatotoxicity_risk", "hepatotoxicity_risk"),
    ("overall_risk", "verdict"),
)


def _param(comp_api, name: str, default: str = "") -> str:
    try:
        v = comp_api.GetPropertyValue(name)
        return v if v is not None else default
    except Exception:
        return default


def run_admet(comp_api, record_iter, http_fn=None):
    """
    Core ADMET logic — testable without Pipeline Pilot.

    Calls /pharma/admet-smiles per record (no batching — each molecule
    gets its own ADMET profile). Failed records get {"_aqoe_failed": True}.
    Returns list of all processed records.
    """
    base_url    = _param(comp_api, "BaseURL", "http://localhost:8000").rstrip("/")
    api_key     = _param(comp_api, "APIKey", "")
    # K-320 (19.09.2026, партнер): optional "Engine" component property --
    # same X-AQOE-Engine-Mode per-request header K-319 wired into
    # aqoe-cli/mcp_server.
    engine      = _param(comp_api, "Engine", "")
    smiles_prop = _param(comp_api, "SmilesProperty", "SMILES") or "SMILES"

    client = AqoeHttpClient(base_url, api_key, http_fn, engine=engine)
    out: list = []

    for record in record_iter:
        smiles = (record.get(smiles_prop) or "").strip()
        if not smiles:
            record["_aqoe_failed"] = True
            out.append(record)
            continue
        try:
            data = client.admet(smiles)
        except Exception:
            data = {}
        for out_field, src_field in _ADMET_FIELDS:
            record[f"aqoe_{out_field}"] = data.get(src_field, "")
        out.append(record)

    return out


if _PP_AVAILABLE:
    class AqoeAdmetComponent(_sc.Component):  # type: ignore[misc]
        def RunBegin(self):
            self._api = _sc.Component
            self._smiles_prop = _param(self._api, "SmilesProperty", "SMILES") or "SMILES"
            self._client = AqoeHttpClient(
                _param(self._api, "BaseURL", "http://localhost:8000").rstrip("/"),
                _param(self._api, "APIKey", ""),
                engine=_param(self._api, "Engine", ""),
            )

        def Run(self, record):
            smiles = (record.GetPropertyValue(self._smiles_prop) or "").strip()
            if not smiles:
                self._api.AddToOutputPortByName("Failed", record)
                return
            try:
                data = self._client.admet(smiles)
            except Exception as exc:
                self._api.SetStatus(f"AQOE warning: {exc}")
                data = {}
            for out_field, src_field in _ADMET_FIELDS:
                record.SetPropertyValue(f"aqoe_{out_field}", data.get(src_field, ""))
            self._api.AddToOutputPortByName("Output", record)
