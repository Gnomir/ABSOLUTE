"""
AQOE → OpenBabel format conversion pipeline.

Workflow:
  1. Load CSV with SMILES column
  2. AQOE screens candidates (O(1), selects top binders)
  3. OpenBabel converts top hits to target format(s): InChI, SDF, MOL2
  4. Write output CSV with aqoe_score + inchi + canonical_smiles columns
  5. Optionally write separate SDF / MOL2 file

Usage:
    python run_aqoe_openbabel.py \\
        --input candidates.csv \\
        --target EGFR \\
        --top-hits 50 \\
        --formats inchi,sdf \\
        --aqoe-url http://aqoe:8000 --aqoe-key aqoe_live_xxx \\
        --openbabel-url http://openbabel:5000 \\
        --output results.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import AqoeHttpClient, HttpFunc
from aqoe_openbabel import OpenBabelClient

_SMILES_COLS = ("SMILES", "Smiles", "smiles", "Structure", "s_m_smiles")
_OUT_FIELDS = [
    "smiles", "name", "aqoe_score", "aqoe_rank", "inchi", "canonical_smiles",
]


def _find_smiles_col(fieldnames: List[str]) -> Optional[str]:
    for col in _SMILES_COLS:
        if col in fieldnames:
            return col
    return None


def run_openbabel_pipeline(
    input_csv: str,
    target: str = "unknown",
    top_hits: int = 50,
    formats: str = "inchi",
    aqoe_url: str = "http://localhost:8000",
    aqoe_key: str = "",
    openbabel_url: str = "http://localhost:5000",
    openbabel_key: str = "",
    output_csv: str = "openbabel_results.csv",
    log_fn=None,
    _aqoe_http_fn: Optional[HttpFunc] = None,
    _openbabel_http_fn: Optional[HttpFunc] = None,
    engine: str = "",
) -> Dict[str, Any]:
    """
    Run AQOE → OpenBabel conversion pipeline.

    All network calls accept injectable *_http_fn kwargs — runs without live servers in tests.

    Args:
        formats: Comma-separated list of output formats to generate.
                 Supported: "inchi", "sdf", "mol2", "smiles".
                 "inchi" and "smiles" are added to CSV columns.
                 "sdf" writes <output_csv>.sdf alongside the CSV.
                 "mol2" writes <output_csv>.mol2 alongside the CSV.

    Returns:
        Summary: total_candidates, aqoe_hits, converted, formats, output_csv
    """
    if log_fn is None:
        log_fn = lambda m: print(m, file=sys.stderr)

    fmt_list = [f.strip().lower() for f in formats.split(",") if f.strip()]

    # ── Step 1: Load CSV ───────────────────────────────────────────────────
    with open(input_csv, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)

    if not rows:
        return {"status": "no_input", "total_candidates": 0}

    smiles_col = _find_smiles_col(list(rows[0].keys()))
    if smiles_col is None:
        raise RuntimeError(
            f"No SMILES column in {input_csv}. Expected one of: {_SMILES_COLS}"
        )

    name_col = next(
        (c for c in rows[0].keys() if c.lower() in ("name", "id", "compound_id")),
        None,
    )
    smiles_list = [r[smiles_col].strip() for r in rows if r.get(smiles_col, "").strip()]
    log_fn(f"[pipeline] {len(smiles_list)} candidates from {input_csv}")

    # ── Step 2: AQOE screen ────────────────────────────────────────────────
    aqoe = AqoeHttpClient(base_url=aqoe_url, api_key=aqoe_key, http_fn=_aqoe_http_fn, engine=engine)
    if not aqoe.health():
        raise RuntimeError(f"AQOE server unreachable at {aqoe_url}")

    hits = aqoe.screen(smiles_list, target=target, top_hits=top_hits)
    log_fn(f"[pipeline] AQOE: {len(smiles_list)} → {len(hits)} hits")

    if not hits:
        return {
            "status": "no_hits",
            "total_candidates": len(smiles_list),
            "aqoe_hits": 0,
        }

    for i, hit in enumerate(hits):
        hit.setdefault("id", f"cpd_{i:04d}")
        if name_col:
            row = next(
                (r for r in rows if r.get(smiles_col, "") == hit.get("smiles", "")), {}
            )
            hit.setdefault("name", row.get(name_col, ""))
        # 2026-08-21 fix: a hit_entry from /pharma/screen-smiles
        # (api/routes/pharma.py) has no "aqoe_score" field -- this
        # pipeline never set it at all, so the output CSV's aqoe_score
        # column was always blank. Real field: "candidate_score".
        hit.setdefault("aqoe_score", round(float(hit.get("candidate_score", 0.0)), 6))

    # ── Step 3: OpenBabel conversion ───────────────────────────────────────
    ob = OpenBabelClient(
        base_url=openbabel_url,
        api_key=openbabel_key,
        http_fn=_openbabel_http_fn,
    )
    hit_smiles = [h.get("smiles", "") for h in hits]
    converted = 0

    if "inchi" in fmt_list:
        try:
            inchi_list = ob.batch_to_inchi(hit_smiles)
            for i, hit in enumerate(hits):
                hit["inchi"] = inchi_list[i] if i < len(inchi_list) else ""
                if hit["inchi"]:
                    converted += 1
            log_fn(f"[pipeline] InChI: converted {converted}/{len(hits)}")
        except RuntimeError as exc:
            log_fn(f"[pipeline] WARNING InChI conversion failed: {exc}")
            for hit in hits:
                hit.setdefault("inchi", "")

    if "smiles" in fmt_list:
        try:
            can_list = ob.batch_convert(hit_smiles, "smiles", "smiles")
            for i, hit in enumerate(hits):
                hit["canonical_smiles"] = can_list[i] if i < len(can_list) else ""
            log_fn(f"[pipeline] canonical SMILES: {len(can_list)} converted")
        except RuntimeError as exc:
            log_fn(f"[pipeline] WARNING canonical SMILES failed: {exc}")
            for hit in hits:
                hit.setdefault("canonical_smiles", "")

    for hit in hits:
        hit.setdefault("inchi", "")
        hit.setdefault("canonical_smiles", "")

    if "sdf" in fmt_list:
        try:
            sdf_content = ob.smiles_to_sdf(hit_smiles)
            sdf_path = str(output_csv).replace(".csv", ".sdf")
            if not sdf_path.endswith(".sdf"):
                sdf_path += ".sdf"
            with open(sdf_path, "w", encoding="utf-8") as fh:
                fh.write(sdf_content)
            log_fn(f"[pipeline] wrote SDF → {sdf_path}")
        except RuntimeError as exc:
            log_fn(f"[pipeline] WARNING SDF output failed: {exc}")

    if "mol2" in fmt_list:
        try:
            mol2_content = ob.smiles_to_mol2(hit_smiles)
            mol2_path = str(output_csv).replace(".csv", ".mol2")
            if not mol2_path.endswith(".mol2"):
                mol2_path += ".mol2"
            with open(mol2_path, "w", encoding="utf-8") as fh:
                fh.write(mol2_content)
            log_fn(f"[pipeline] wrote MOL2 → {mol2_path}")
        except RuntimeError as exc:
            log_fn(f"[pipeline] WARNING MOL2 output failed: {exc}")

    # ── Step 4: Write CSV ──────────────────────────────────────────────────
    with open(output_csv, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=_OUT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for rank, hit in enumerate(hits, 1):
            hit.setdefault("aqoe_rank", rank)
            writer.writerow(hit)

    log_fn(f"[pipeline] wrote {len(hits)} rows → {output_csv}")

    return {
        "status": "completed",
        "total_candidates": len(smiles_list),
        "aqoe_hits": len(hits),
        "converted": converted,
        "formats": fmt_list,
        "output_csv": output_csv,
    }


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    p = argparse.ArgumentParser(description="AQOE → OpenBabel conversion pipeline")
    p.add_argument("--input",          required=True)
    p.add_argument("--target",         default="unknown")
    p.add_argument("--top-hits",       type=int, default=50)
    p.add_argument("--formats",        default="inchi", help="Comma-separated: inchi,sdf,mol2,smiles")
    p.add_argument("--aqoe-url",       default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    p.add_argument("--aqoe-key",       default=os.environ.get("AQOE_API_KEY", ""))
    p.add_argument("--engine",         default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    p.add_argument("--openbabel-url",  default=os.environ.get("OPENBABEL_URL", "http://localhost:5000"))
    p.add_argument("--openbabel-key",  default=os.environ.get("OPENBABEL_API_KEY", ""))
    p.add_argument("--output",         default="openbabel_results.csv")
    args = p.parse_args()

    summary = run_openbabel_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        formats=args.formats,
        aqoe_url=args.aqoe_url,
        aqoe_key=args.aqoe_key,
        openbabel_url=args.openbabel_url,
        openbabel_key=args.openbabel_key,
        output_csv=args.output,
        engine=args.engine,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _cli()
