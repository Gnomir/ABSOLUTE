"""
AQOE ADMET profiling script for Nextflow / Snakemake.

Standalone usage:
    python aqoe_admet.py --input hits.csv --output admet.csv \\
        --base-url http://aqoe:8000 --api-key aqoe_live_xxx

Input CSV must have a 'smiles' column (produced by aqoe_screen.py).
Snakemake: reads snakemake.input/output/params/config.
Nextflow: called via `script:` block.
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

from aqoe_http import AqoeHttpClient, HttpFunc, default_http

# ── helpers ───────────────────────────────────────────────────────────────────

def _read_csv(path: str) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(dict(row))
    return rows


def _read_smiles_plain(path: str) -> List[str]:
    smiles: List[str] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#"):
                smiles.append(line.split(",")[0].strip())
    return smiles


def _write_csv(rows: List[Dict[str, Any]], path: str) -> None:
    if not rows:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            fh.write("smiles\n")
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# 2026-08-21 fix: 9 of these 15 field names never existed on the real
# /pharma/admet-smiles response (api/routes/pharma.py) -- the fallback
# loop below (line ~89) already re-adds any real field under its own
# name when it isn't already a row key, so real data was never actually
# lost, but every one of these wrong names still added a permanently
# empty, misleading duplicate column alongside the real one. Corrected
# to the real field names (herg_risk was already right); solubility,
# permeability, logP, mw, hbd, hba, tpsa dropped entirely -- none of
# them exist in the ADMET response at all (pure physicochemical
# descriptors, would need a separate /pharma/physicochemistry-smiles
# call), so they could only ever have been empty.
_ADMET_FIELDS = [
    "caco2_class", "vd_l_kg", "metabolic_stability", "excretion_route",
    "hepatotoxicity_risk", "estimated_bioavailability_pct", "herg_risk",
    "bbb_class",
]

def _flatten_admet(smiles: str, data: Dict[str, Any], base_row: Dict[str, str]) -> Dict[str, Any]:
    row = dict(base_row)
    row["smiles"] = smiles
    for field in _ADMET_FIELDS:
        val = data.get(field, "")
        if isinstance(val, dict):
            # nested dicts: flatten one level
            for sub_k, sub_v in val.items():
                row[f"{field}_{sub_k}"] = sub_v
        else:
            row[field] = val
    # preserve any extra top-level fields
    for k, v in data.items():
        if k not in row and not isinstance(v, dict):
            row[k] = v
    return row


# ── core logic ────────────────────────────────────────────────────────────────

def run_admet(
    input_path: str,
    output_path: str,
    base_url: str = "http://localhost:8000",
    api_key: str = "",
    http_fn: Optional[HttpFunc] = None,
    log_fn=None,
    engine: str = "",
) -> int:
    """Profile each compound in input_path, write ADMET CSV to output_path."""
    if log_fn is None:
        log_fn = lambda msg: print(msg, file=sys.stderr)

    # support both CSV-with-smiles-column and plain SMILES files
    if input_path.endswith(".csv"):
        rows = _read_csv(input_path)
        smiles_col = next(
            (k for k in (rows[0].keys() if rows else []) if k.lower() == "smiles"), None
        )
        if smiles_col:
            base_rows = rows
        else:
            smiles_col = next(iter(rows[0])) if rows else "smiles"
            base_rows = rows
    else:
        plain = _read_smiles_plain(input_path)
        base_rows = [{"smiles": s} for s in plain]
        smiles_col = "smiles"

    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn, engine=engine)
    if not client.health():
        raise RuntimeError(f"AQOE server unreachable at {base_url}")

    out_rows: List[Dict[str, Any]] = []
    total = len(base_rows)

    for i, base_row in enumerate(base_rows):
        smi = base_row.get(smiles_col, "").strip()
        if not smi:
            continue
        log_fn(f"[aqoe_admet] {i+1}/{total}  {smi[:40]}")
        try:
            data = client.admet(smi)
        except RuntimeError as exc:
            log_fn(f"[aqoe_admet] WARNING: {smi[:40]} failed: {exc}")
            row = dict(base_row)
            row["admet_error"] = str(exc)
            out_rows.append(row)
            continue

        out_rows.append(_flatten_admet(smi, data, base_row))

    _write_csv(out_rows, output_path)
    log_fn(f"[aqoe_admet] wrote {len(out_rows)} rows → {output_path}")
    return len(out_rows)


# ── Snakemake entry-point ─────────────────────────────────────────────────────

def _run_snakemake(snakemake) -> None:  # type: ignore[no-untyped-def]
    cfg = getattr(snakemake, "config", {})
    aqoe_cfg = cfg.get("aqoe", {})
    run_admet(
        input_path=str(snakemake.input[0]),
        output_path=str(snakemake.output[0]),
        base_url=aqoe_cfg.get("base_url", "http://localhost:8000"),
        api_key=aqoe_cfg.get("api_key", ""),
        engine=aqoe_cfg.get("engine", ""),
    )


# ── CLI entry-point ───────────────────────────────────────────────────────────

def _cli() -> None:
    parser = argparse.ArgumentParser(description="AQOE ADMET Profiling")
    parser.add_argument("--input",    required=True, help="Input CSV (with smiles column) or .smi file")
    parser.add_argument("--output",   required=True, help="Output CSV file")
    parser.add_argument("--base-url", default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--api-key",  default=os.environ.get("AQOE_API_KEY", ""))
    # K-320 (19.09.2026, партнер): request-choice compute engine override --
    # auto/rust_native/wasm/wasm_unlimited (never "python", K-318).
    parser.add_argument("--engine",   default=os.environ.get("AQOE_ENGINE", ""),
                         choices=("", "auto", "rust_native", "wasm", "wasm_unlimited"))
    args = parser.parse_args()

    n = run_admet(
        input_path=args.input,
        output_path=args.output,
        base_url=args.base_url,
        api_key=args.api_key,
        engine=args.engine,
    )
    print(f"[aqoe_admet] done — {n} rows", file=sys.stderr)


if __name__ == "__main__":
    if "snakemake" in dir():
        _run_snakemake(snakemake)  # type: ignore[name-defined]  # noqa: F821
    else:
        _cli()
