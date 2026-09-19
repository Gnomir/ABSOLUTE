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
    AQOE_Toxicity, AQOE_Bioavailability, AQOE_hERG_Risk, AQOE_BBB

(2026-08-21: AQOE_LogP/AQOE_MW/AQOE_Solubility removed -- /pharma/
admet-smiles never returns logP, MW, or solubility at all, so those 3
columns could only ever have been written empty. Use Canvas's own
built-in LogP/MW properties, or a separate /pharma/physicochemistry-
smiles call, for those.)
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


# 2026-08-21 fix: 10 of these 11 source field names never existed on the
# real /pharma/admet-smiles response (api/routes/pharma.py) -- every one
# except "herg_risk" silently resolved to "" on every real call.
# "absorption"/"distribution"/"metabolism"/"excretion"/"toxicity"/
# "bioavailability" were never real ADMET response keys at all (mapped
# below to the closest real field for each ADME category); "logP"/"mw"/
# "solubility" are pure physicochemical descriptors that /pharma/
# admet-smiles never returns at all (would need a separate
# /pharma/physicochemistry-smiles call) -- those 3 columns are dropped
# rather than left permanently empty. "bbb_penetration" -> real field
# is "bbb_class" (categorical CNS+/CNS-, not the boolean the old name
# implied).
_ADMET_MAP = {
    "AQOE_Absorption":     "caco2_class",
    "AQOE_Distribution":   "vd_l_kg",
    "AQOE_Metabolism":     "metabolic_stability",
    "AQOE_Excretion":      "excretion_route",
    "AQOE_Toxicity":       "hepatotoxicity_risk",
    "AQOE_Bioavailability":"estimated_bioavailability_pct",
    "AQOE_hERG_Risk":      "herg_risk",
    "AQOE_BBB":            "bbb_class",
}


def run_canvas(
    input_path: str,
    output_path: str,
    base_url: str = "http://localhost:8000",
    api_key: str = "",
    http_fn: Optional[HttpFunc] = None,
    log_fn=None,
    engine: str = "",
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

    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn, engine=engine)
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
    parser.add_argument("--engine",   default=os.environ.get("AQOE_ENGINE", ""),
                        choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                        help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    args = parser.parse_args()
    n = run_canvas(args.input, args.output, args.base_url, args.api_key, engine=args.engine)
    print(f"[aqoe_canvas] done — {n} rows enriched", file=sys.stderr)


if __name__ == "__main__":
    _cli()
