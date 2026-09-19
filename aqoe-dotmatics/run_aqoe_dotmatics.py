"""
AQOE → Dotmatics Studies combined pipeline.

Workflow:
  1. Load CSV with SMILES column
  2. AQOE screens candidates (O(1), selects top binders)
  3. Dotmatics Studies registers hits + posts AQOE scores as assay results
  4. Write output CSV: smiles, name, aqoe_score, aqoe_rank, studies_compound_id

Usage:
    python run_aqoe_dotmatics.py \\
        --input candidates.csv \\
        --target EGFR \\
        --top-hits 50 \\
        --assay AQOE_Virtual_Screen \\
        --aqoe-url http://aqoe:8000 --aqoe-key aqoe_live_xxx \\
        --dotmatics-url http://studies:8090 --dotmatics-key dtx_key_xxx \\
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
from aqoe_dotmatics import DotmaticsClient

_SMILES_COLS = ("SMILES", "Smiles", "smiles", "Structure", "s_m_smiles")
_OUT_FIELDS = [
    "smiles", "name", "aqoe_score", "aqoe_rank",
    "studies_compound_id", "studies_result_id",
]


def _find_smiles_col(fieldnames: List[str]) -> Optional[str]:
    for col in _SMILES_COLS:
        if col in fieldnames:
            return col
    return None


def run_dotmatics_pipeline(
    input_csv: str,
    target: str = "unknown",
    top_hits: int = 50,
    assay_id: str = "AQOE_Virtual_Screen",
    aqoe_url: str = "http://localhost:8000",
    aqoe_key: str = "",
    dotmatics_url: str = "http://localhost:8090",
    dotmatics_key: str = "",
    output_csv: str = "dotmatics_results.csv",
    log_fn=None,
    _aqoe_http_fn: Optional[HttpFunc] = None,
    _dotmatics_http_fn: Optional[HttpFunc] = None,
    engine: str = "",
) -> Dict[str, Any]:
    """
    Run AQOE → Dotmatics Studies pipeline.

    All network calls accept injectable *_http_fn kwargs — runs without live servers in tests.

    Returns:
        Summary: total_candidates, aqoe_hits, dtx_registered, dtx_skipped,
                 dtx_errors, output_csv
    """
    if log_fn is None:
        log_fn = lambda m: print(m, file=sys.stderr)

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
        # pipeline never set it at all, so DotmaticsClient.batch_register's
        # `if "aqoe_score" in item` was always False and the output CSV's
        # aqoe_score column was always blank. Real field: "candidate_score".
        hit.setdefault("aqoe_score", round(float(hit.get("candidate_score", 0.0)), 6))

    # ── Step 3: Dotmatics register ─────────────────────────────────────────
    dtx = DotmaticsClient(
        base_url=dotmatics_url,
        api_key=dotmatics_key,
        http_fn=_dotmatics_http_fn,
    )
    dtx_summary = dtx.batch_register(hits, assay_id=assay_id, log_fn=log_fn)
    log_fn(
        f"[pipeline] Dotmatics: registered={dtx_summary['registered']} "
        f"skipped={dtx_summary['skipped']} errors={dtx_summary['errors']}"
    )

    dtx_ids = dtx_summary.get("compound_ids", [])
    for i, hit in enumerate(hits):
        hit["studies_compound_id"] = dtx_ids[i] if i < len(dtx_ids) else ""
        hit["studies_result_id"] = ""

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
        "dtx_registered": dtx_summary["registered"],
        "dtx_skipped": dtx_summary["skipped"],
        "dtx_errors": dtx_summary["errors"],
        "output_csv": output_csv,
    }


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    p = argparse.ArgumentParser(description="AQOE → Dotmatics Studies pipeline")
    p.add_argument("--input",         required=True)
    p.add_argument("--target",        default="unknown")
    p.add_argument("--top-hits",      type=int, default=50)
    p.add_argument("--assay",         default="AQOE_Virtual_Screen")
    p.add_argument("--aqoe-url",      default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    p.add_argument("--aqoe-key",      default=os.environ.get("AQOE_API_KEY", ""))
    p.add_argument("--engine",        default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    p.add_argument("--dotmatics-url", default=os.environ.get("DOTMATICS_URL", "http://localhost:8090"))
    p.add_argument("--dotmatics-key", default=os.environ.get("DOTMATICS_API_KEY", ""))
    p.add_argument("--output",        default="dotmatics_results.csv")
    args = p.parse_args()

    summary = run_dotmatics_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        assay_id=args.assay,
        aqoe_url=args.aqoe_url,
        aqoe_key=args.aqoe_key,
        dotmatics_url=args.dotmatics_url,
        dotmatics_key=args.dotmatics_key,
        output_csv=args.output,
        engine=args.engine,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _cli()
