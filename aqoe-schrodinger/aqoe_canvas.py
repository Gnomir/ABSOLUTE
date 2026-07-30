"""
AQOE Canvas custom property calculator for Schrödinger Canvas.

Reads a CSV exported from Canvas, adds AQOE ADMET columns, writes enriched CSV.
Run via:
    $SCHRODINGER/run python3 aqoe_canvas.py \\
        --input canvas_export.csv \\
        --output canvas_aqoe.csv \\
        --base-url http://aqoe:8000 \\
        --api-key aqoe_live_xxx

Output columns added (prefixed AQOE_):
    AQOE_Absorption, AQOE_Distribution, AQOE_Metabolism, AQOE_Excretion,
    AQOE_Toxicity, AQOE_Bioavailability, AQOE_hERG_Risk, AQOE_LogP,
    AQOE_MW, AQOE_BBB, AQOE_Solubility
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import AqoeHttpClient, HttpFunc

# Canvas CSV SMILES column names (tried in order)
_SMILES_COLS = ["SMILES", "Smiles", "smiles", "Structure", "structure", "s_m_smiles"]


def _find_smiles_col(fieldnames: List[str]) -> Optional[str]:
    for col in _SMILES_COLS:
        if col in fieldnames:
            return col
    return None


_ADMET_MAP = {
    "AQOE_Absorption":     "absorption",
    "AQOE_Distribution":   "distribution",
    "AQOE_Metabolism":     "metabolism",
    "AQOE_Excretion":      "excretion",
    "AQOE_Toxicity":       "toxicity",
    "AQOE_Bioavailability":"bioavailability",
    "AQOE_hERG_Risk":      "herg_risk",
    "AQOE_LogP":           "logP",
    "AQOE_MW":             "mw",
    "AQOE_BBB":            "bbb_penetration",
    "AQOE_Solubility":     "solubility",
}


def run_canvas(
    input_path: str,
    output_path: str,
    base_url: str = "http://localhost:8000",
    api_key: str = "",
    http_fn: Optional[HttpFunc] = None,
    log_fn=None,
) -> int:
    """Enrich Canvas CSV with AQOE ADMET properties. Returns number of rows processed."""
    if log_fn is None:
        log_fn = lambda msg: print(msg, file=sys.stderr)

    with open(input_path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        original_fields = list(reader.fieldnames or [])

    if not rows:
        log_fn("[aqoe_canvas] empty input — nothing to do")
        with open(output_path, "w", newline="", encoding="utf-8") as fh:
            fh.write("")
        return 0

    fieldnames = list(rows[0].keys())
    smiles_col = _find_smiles_col(fieldnames)
    if smiles_col is None:
        raise RuntimeError(
            f"No SMILES column found in {input_path}. "
            f"Expected one of: {_SMILES_COLS}"
        )

    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn)
    if not client.health():
        raise RuntimeError(f"AQOE server unreachable at {base_url}")

    aqoe_cols = list(_ADMET_MAP.keys())
    out_fields = fieldnames + [c for c in aqoe_cols if c not in fieldnames]
    out_rows: List[Dict[str, Any]] = []

    for i, row in enumerate(rows):
        smi = row.get(smiles_col, "").strip()
        log_fn(f"[aqoe_canvas] {i+1}/{len(rows)}  {smi[:40]}")
        enriched = dict(row)

        if smi:
            try:
                data = client.admet(smi)
                for out_col, api_field in _ADMET_MAP.items():
                    val = data.get(api_field, "")
                    if isinstance(val, dict):
                        val = json.dumps(val)
                    enriched[out_col] = val
            except RuntimeError as exc:
                log_fn(f"[aqoe_canvas] WARNING: ADMET failed for {smi[:40]}: {exc}")
                for out_col in aqoe_cols:
                    enriched[out_col] = ""
        else:
            for out_col in aqoe_cols:
                enriched[out_col] = ""

        out_rows.append(enriched)

    with open(output_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=out_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(out_rows)

    log_fn(f"[aqoe_canvas] wrote {len(out_rows)} rows → {output_path}")
    return len(out_rows)


def _cli() -> None:
    parser = argparse.ArgumentParser(description="AQOE ADMET enrichment for Canvas CSV")
    parser.add_argument("--input",    required=True)
    parser.add_argument("--output",   required=True)
    parser.add_argument("--base-url", default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--api-key",  default=os.environ.get("AQOE_API_KEY", ""))
    args = parser.parse_args()
    n = run_canvas(args.input, args.output, args.base_url, args.api_key)
    print(f"[aqoe_canvas] done — {n} rows enriched", file=sys.stderr)


if __name__ == "__main__":
    _cli()
