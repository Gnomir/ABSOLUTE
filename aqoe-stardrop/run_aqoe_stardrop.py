"""
AQOE → StarDrop → ActivityBase combined pipeline.

Workflow:
  1. Load CSV with SMILES column
  2. AQOE screens candidates (O(1), selects top binders)
  3. StarDrop MPO scores AQOE top hits
  4. ActivityBase registers hits + posts AQOE/MPO scores as assay results
  5. Write output CSV: smiles, aqoe_score, mpo_score, desirability, ab_compound_id

Usage:
    python run_aqoe_stardrop.py \\
        --input candidates.csv \\
        --target EGFR \\
        --top-hits 50 \\
        --profile oral_drug \\
        --aqoe-url http://aqoe:8000 --aqoe-key aqoe_live_xxx \\
        --stardrop-url http://stardrop:9000 --stardrop-key sd_key_xxx \\
        --ab-url http://activitybase:8080 --ab-user admin --ab-pass secret \\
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
from aqoe_stardrop import StarDropClient, enrich_with_stardrop
from aqoe_activitybase import ActivityBaseClient

_SMILES_COLS = ("SMILES", "Smiles", "smiles", "Structure", "s_m_smiles")
_OUT_FIELDS = [
    "smiles", "name", "aqoe_score", "aqoe_rank",
    "stardrop_mpo_score", "stardrop_desirability",
    "ab_compound_id", "ab_result_id",
]


def _find_smiles_col(fieldnames: List[str]) -> Optional[str]:
    for col in _SMILES_COLS:
        if col in fieldnames:
            return col
    return None


def run_stardrop_pipeline(
    input_csv: str,
    target: str = "unknown",
    top_hits: int = 50,
    profile_id: str = "default",
    aqoe_url: str = "http://localhost:8000",
    aqoe_key: str = "",
    stardrop_url: str = "http://localhost:9000",
    stardrop_key: str = "",
    ab_url: str = "http://localhost:8080",
    ab_username: str = "",
    ab_password: str = "",
    assay_name: str = "AQOE_Virtual_Screen",
    output_csv: str = "stardrop_results.csv",
    log_fn=None,
    _aqoe_http_fn: Optional[HttpFunc] = None,
    _stardrop_http_fn: Optional[HttpFunc] = None,
    _ab_http_fn: Optional[HttpFunc] = None,
    engine: str = "",
) -> Dict[str, Any]:
    """
    Run AQOE → StarDrop → ActivityBase pipeline.

    All network calls accept injectable *_http_fn kwargs — the full pipeline
    runs in tests without live servers.

    Returns:
        Summary: total_candidates, aqoe_hits, mpo_scored, ab_registered,
                 ab_skipped, ab_errors, output_csv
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

    # Add id + name to each hit
    for i, hit in enumerate(hits):
        hit.setdefault("id", f"cpd_{i:04d}")
        if name_col:
            row = next((r for r in rows if r.get(smiles_col, "") == hit.get("smiles", "")), {})
            hit.setdefault("name", row.get(name_col, ""))
        # 2026-08-21 fix: a hit_entry from /pharma/screen-smiles
        # (api/routes/pharma.py) has no "aqoe_score" field -- this
        # pipeline never set it at all, so ActivityBase's
        # batch_register_results() `if "aqoe_score" in item` was always
        # False and the output CSV's aqoe_score column was always blank.
        # The real per-hit composite [0,1] score is "candidate_score".
        hit.setdefault("aqoe_score", round(float(hit.get("candidate_score", 0.0)), 6))

    # ── Step 3: StarDrop MPO score ─────────────────────────────────────────
    hits = enrich_with_stardrop(
        hits,
        profile_id=profile_id,
        base_url=stardrop_url,
        api_key=stardrop_key,
        http_fn=_stardrop_http_fn,
        log_fn=log_fn,
    )
    log_fn(f"[pipeline] StarDrop: {len(hits)} hits scored with profile '{profile_id}'")

    # ── Step 4: ActivityBase registration ─────────────────────────────────
    ab = ActivityBaseClient(
        base_url=ab_url,
        username=ab_username,
        password=ab_password,
        http_fn=_ab_http_fn,
    )
    ab_summary = ab.batch_register_results(
        hits, assay_name=assay_name, log_fn=log_fn
    )
    log_fn(
        f"[pipeline] ActivityBase: registered={ab_summary['registered']} "
        f"skipped={ab_summary['skipped']} errors={ab_summary['errors']}"
    )

    # Map compound_id back to hits
    ab_ids = ab_summary.get("compound_ids", [])
    for i, hit in enumerate(hits):
        hit["ab_compound_id"] = ab_ids[i] if i < len(ab_ids) else ""
        hit["ab_result_id"] = ""  # result IDs not tracked per-hit in batch

    # ── Step 5: Write CSV ──────────────────────────────────────────────────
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
        "mpo_scored": sum(1 for h in hits if h.get("stardrop_mpo_score") is not None),
        "ab_registered": ab_summary["registered"],
        "ab_skipped": ab_summary["skipped"],
        "ab_errors": ab_summary["errors"],
        "output_csv": output_csv,
    }


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    p = argparse.ArgumentParser(description="AQOE → StarDrop → ActivityBase pipeline")
    p.add_argument("--input",        required=True)
    p.add_argument("--target",       default="unknown")
    p.add_argument("--top-hits",     type=int, default=50)
    p.add_argument("--profile",      default="default")
    p.add_argument("--aqoe-url",     default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    p.add_argument("--aqoe-key",     default=os.environ.get("AQOE_API_KEY", ""))
    p.add_argument("--engine",       default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    p.add_argument("--stardrop-url", default=os.environ.get("STARDROP_URL", "http://localhost:9000"))
    p.add_argument("--stardrop-key", default=os.environ.get("STARDROP_API_KEY", ""))
    p.add_argument("--ab-url",       default=os.environ.get("AB_URL", "http://localhost:8080"))
    p.add_argument("--ab-user",      default=os.environ.get("AB_USERNAME", ""))
    p.add_argument("--ab-pass",      default=os.environ.get("AB_PASSWORD", ""))
    p.add_argument("--assay-name",   default="AQOE_Virtual_Screen")
    p.add_argument("--output",       default="stardrop_results.csv")
    args = p.parse_args()

    summary = run_stardrop_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        profile_id=args.profile,
        aqoe_url=args.aqoe_url,
        aqoe_key=args.aqoe_key,
        stardrop_url=args.stardrop_url,
        stardrop_key=args.stardrop_key,
        ab_url=args.ab_url,
        ab_username=args.ab_user,
        ab_password=args.ab_pass,
        assay_name=args.assay_name,
        output_csv=args.output,
        engine=args.engine,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _cli()
