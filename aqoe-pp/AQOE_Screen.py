"""
AQOE Screen — Pipeline Pilot Protocol Component
Appends quantum screening scores (IC50, QED, ADMET) to each molecule record.

Compatible with Pipeline Pilot 2018+ (Python 3 runtime).
"""
from __future__ import annotations
import sys
import os

# Allow importing aqoe_http when running inside PP server
sys.path.insert(0, os.path.dirname(__file__))
from aqoe_http import AqoeHttpClient

try:
    import scitegic.component as _sc
    _PP_AVAILABLE = True
except ImportError:
    _sc = None
    _PP_AVAILABLE = False

COMPONENT_NAME = "AQOE Screen"
VERSION = "1.0.0"


# ── Testable core ─────────────────────────────────────────────────────────────

def _param(comp_api, name: str, default: str = "") -> str:
    try:
        v = comp_api.GetPropertyValue(name)
        return v if v is not None else default
    except Exception:
        return default


def run_screen(comp_api, record_iter, http_fn=None):
    """
    Core screening logic — works with real PP comp_api or a mock dict-like object.

    Records are plain dicts: {"SMILES": "...", "Name": "..."}.
    Results are written in-place; failed records get {"_aqoe_failed": True}.
    Returns list of all processed records.
    """
    base_url = _param(comp_api, "BaseURL", "http://localhost:8000").rstrip("/")
    api_key  = _param(comp_api, "APIKey", "")
    # K-320 (19.09.2026, партнер): optional "Engine" component property --
    # same X-AQOE-Engine-Mode per-request header K-319 wired into
    # aqoe-cli/mcp_server. Valid: ""/"auto"/"rust_native"/"wasm"/
    # "wasm_unlimited" (never "python", K-318).
    engine         = _param(comp_api, "Engine", "")
    smiles_prop    = _param(comp_api, "SmilesProperty", "SMILES") or "SMILES"
    target         = _param(comp_api, "TargetProtein", "unknown") or "unknown"
    top_hits       = int(_param(comp_api, "TopHits", "500") or 500)
    batch_size     = int(_param(comp_api, "BatchSize", "100") or 100)
    apply_lipinski = _param(comp_api, "ApplyLipinski", "false").lower() == "true"

    client = AqoeHttpClient(base_url, api_key, http_fn, engine=engine)

    out: list = []
    buf_records: list = []
    buf_smiles: list  = []

    def _flush():
        if not buf_smiles:
            return
        try:
            data = client.screen(buf_smiles, target, top_hits, apply_lipinski)
            hits = data.get("hits", [])
            # Primary lookup: exact SMILES key; fallback: positional index
            hits_map = {h.get("smiles", ""): h for h in hits}
            engine = data.get("quantum_engine", "")
        except Exception:
            hits, hits_map, engine = [], {}, ""
        # 2026-08-21 fix: a hit_entry from /pharma/screen-smiles (see
        # api/routes/pharma.py's hit_entry dict) never had "probability",
        # "qed", "admet_risk", or a per-hit "engine" -- these silently read
        # as the fallback default on every real call. candidate_score is
        # the closest real per-hit composite [0,1] score; qed_score is the
        # real field name; herg_risk is the one per-hit risk signal actually
        # present without a separate ADMET call (narrower than "admet_risk"
        # implies -- it is specifically cardiac hERG risk, not full ADMET);
        # the compute engine label is per-batch (quantum_engine), not per-hit.
        for idx, (rec, smi) in enumerate(zip(buf_records, buf_smiles)):
            hit = hits_map.get(smi) or (hits[idx] if idx < len(hits) else {})
            rec["aqoe_probability"] = hit.get("candidate_score", 0.0)
            rec["aqoe_ic50_nm"]     = hit.get("ic50_nm", 0.0)
            rec["aqoe_qed"]         = hit.get("qed_score", 0.0)
            rec["aqoe_admet_risk"]  = hit.get("herg_risk", "")
            rec["aqoe_engine"]      = engine
            out.append(rec)
        buf_records.clear()
        buf_smiles.clear()

    for record in record_iter:
        smiles = (record.get(smiles_prop) or "").strip()
        if not smiles:
            record["_aqoe_failed"] = True
            out.append(record)
            continue
        buf_records.append(record)
        buf_smiles.append(smiles)
        if len(buf_records) >= batch_size:
            _flush()

    _flush()
    return out


# ── Pipeline Pilot entry point ────────────────────────────────────────────────

if _PP_AVAILABLE:
    class AqoeScreenComponent(_sc.Component):  # type: ignore[misc]
        def RunBegin(self):
            self._api = _sc.Component
            self._smiles_prop = _param(self._api, "SmilesProperty", "SMILES") or "SMILES"
            self._target      = _param(self._api, "TargetProtein", "unknown") or "unknown"
            self._top_hits    = int(_param(self._api, "TopHits", "500") or 500)
            self._batch_size  = int(_param(self._api, "BatchSize", "100") or 100)
            self._client = AqoeHttpClient(
                _param(self._api, "BaseURL", "http://localhost:8000").rstrip("/"),
                _param(self._api, "APIKey", ""),
                engine=_param(self._api, "Engine", ""),
            )
            self._buf_rec: list = []
            self._buf_smi: list = []

        def Run(self, record):
            smiles = (record.GetPropertyValue(self._smiles_prop) or "").strip()
            if not smiles:
                self._api.AddToOutputPortByName("Failed", record)
                return
            self._buf_rec.append(record)
            self._buf_smi.append(smiles)
            if len(self._buf_rec) >= self._batch_size:
                self._flush()

        def RunEnd(self):
            self._flush()

        def _flush(self):
            if not self._buf_smi:
                return
            try:
                data = self._client.screen(self._buf_smi, self._target, self._top_hits)
                hits_map = {h.get("smiles", ""): h for h in data.get("hits", [])}
                engine = data.get("quantum_engine", "")
            except Exception as exc:
                self._api.SetStatus(f"AQOE warning: {exc}")
                hits_map, engine = {}, ""
            for rec, smi in zip(self._buf_rec, self._buf_smi):
                hit = hits_map.get(smi, {})
                rec.SetPropertyValue("aqoe_probability", hit.get("candidate_score", 0.0))
                rec.SetPropertyValue("aqoe_ic50_nm",     hit.get("ic50_nm", 0.0))
                rec.SetPropertyValue("aqoe_qed",         hit.get("qed_score", 0.0))
                rec.SetPropertyValue("aqoe_admet_risk",  hit.get("herg_risk", ""))
                rec.SetPropertyValue("aqoe_engine",      engine)
                self._api.AddToOutputPortByName("Output", rec)
            self._buf_rec.clear()
            self._buf_smi.clear()
