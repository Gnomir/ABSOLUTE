"""
AQOE Virtual Screening script for Nextflow / Snakemake.

Standalone usage:
    python aqoe_screen.py --input compounds.smi --output hits.csv \\
        --target EGFR --top-hits 500 --batch-size 200 \\
        --base-url http://aqoe:8000 --api-key aqoe_live_xxx

Nextflow (called via `script:` block, no arguments needed — uses task.* params).
Snakemake (called via `script:` block, reads snakemake.input/output/params/config).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# Allow both direct invocation and import from sibling script: dir
_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import AqoeHttpClient, HttpFunc, default_http

# ── helpers ──────────────────────────────────────────────────────────────────

def _read_smiles(path: str) -> List[str]:
    """Read SMILES from .smi / .csv / .txt — one SMILES per line or first column."""
    smiles: List[str] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # CSV: take first column
            first = line.split(",")[0].strip()
            if first:
                smiles.append(first)
    return smiles


def _write_csv(rows: List[Dict[str, Any]], path: str) -> None:
    if not rows:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            fh.write("smiles,score,rank\n")
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# ── core logic (injectable, testable without Nextflow / Snakemake) ────────────

def run_screen(
    input_smiles: List[str],
    output_path: str,
    target: str = "unknown",
    top_hits: int = 500,
    batch_size: int = 200,
    base_url: str = "http://localhost:8000",
    api_key: str = "",
    http_fn: Optional[HttpFunc] = None,
    log_fn=None,
    engine: str = "",
) -> int:
    """
    Screen input_smiles against target, write hits to output_path (CSV).
    Returns number of hits written.
    """
    if log_fn is None:
        log_fn = lambda msg: print(msg, file=sys.stderr)

    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn, engine=engine)

    if not client.health():
        raise RuntimeError(f"AQOE server unreachable at {base_url}")

    total   = len(input_smiles)
    all_hits: List[Dict[str, Any]] = []

    for start in range(0, total, batch_size):
        batch = input_smiles[start : start + batch_size]
        end   = min(start + batch_size, total)
        log_fn(f"[aqoe_screen] batch {start+1}–{end} / {total}")

        try:
            result = client.screen(batch, target=target, top_hits=top_hits)
        except RuntimeError as exc:
            log_fn(f"[aqoe_screen] WARNING: batch {start+1}–{end} failed: {exc}")
            continue

        hits = result.get("hits") or result.get("results") or []
        for idx, item in enumerate(hits):
            row: Dict[str, Any] = {}
            # "compound" was never a real /pharma/screen-smiles field either
            # (found alongside the score fix via core/integration_contract_
            # sentinel.py, K-58) -- smiles can legitimately be None on a
            # real hit ("None if not supplied" -- api/routes/pharma.py), so
            # the fallback to this batch's own input SMILES stays.
            row["smiles"] = item.get("smiles") or (
                batch[idx] if idx < len(batch) else ""
            )
            # 2026-08-22 fix: "score"/"binding_affinity" never existed on a
            # real /pharma/screen-smiles hit (api/routes/pharma.py) -- this
            # silently fell back to "" for every real hit, so the sort below
            # ranked on 0.0 for everything (effectively arrival order, not
            # quality). candidate_score is the real, always-present, bounded
            # [0,1] composite ranking field (see pharma.py's RankBy docstring).
            row["score"]  = item.get("candidate_score", "")
            row["rank"]   = item.get("rank", len(all_hits) + 1)
            # preserve any extra fields the API returns
            for k, v in item.items():
                if k not in row:
                    row[k] = v
            all_hits.append(row)

    # stable rank across batches
    all_hits.sort(key=lambda r: float(r.get("score", 0) or 0), reverse=True)
    for i, row in enumerate(all_hits, 1):
        row["rank"] = i

    # honour top_hits across all batches
    all_hits = all_hits[:top_hits]
    _write_csv(all_hits, output_path)
    log_fn(f"[aqoe_screen] wrote {len(all_hits)} hits → {output_path}")
    return len(all_hits)


# ── Snakemake entry-point ─────────────────────────────────────────────────────

def _run_snakemake(snakemake) -> None:  # type: ignore[no-untyped-def]
    p = snakemake.params
    cfg = getattr(snakemake, "config", {})
    run_screen(
        input_smiles=_read_smiles(snakemake.input[0]),
        output_path=str(snakemake.output[0]),
        target=p.get("target", cfg.get("aqoe", {}).get("target", "unknown")),
        top_hits=int(p.get("top_hits", cfg.get("aqoe", {}).get("top_hits", 500))),
        batch_size=int(p.get("batch_size", cfg.get("aqoe", {}).get("batch_size", 200))),
        base_url=cfg.get("aqoe", {}).get("base_url", "http://localhost:8000"),
        api_key=cfg.get("aqoe", {}).get("api_key", ""),
        engine=p.get("engine", cfg.get("aqoe", {}).get("engine", "")),
    )


# ── Nextflow / CLI entry-point ────────────────────────────────────────────────

def _cli() -> None:
    parser = argparse.ArgumentParser(description="AQOE Virtual Screening")
    parser.add_argument("--input",      required=True, help="Input SMILES file (.smi/.csv)")
    parser.add_argument("--output",     required=True, help="Output CSV file")
    parser.add_argument("--target",     default="unknown", help="Target protein")
    parser.add_argument("--top-hits",   type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=200)
    parser.add_argument("--base-url",   default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--api-key",    default=os.environ.get("AQOE_API_KEY", ""))
    # K-320 (19.09.2026, партнер): request-choice compute engine override --
    # auto/rust_native/wasm/wasm_unlimited (never "python", K-318).
    parser.add_argument("--engine",     default=os.environ.get("AQOE_ENGINE", ""),
                         choices=("", "auto", "rust_native", "wasm", "wasm_unlimited"))
    args = parser.parse_args()

    smiles = _read_smiles(args.input)
    print(f"[aqoe_screen] loaded {len(smiles)} compounds from {args.input}", file=sys.stderr)

    n = run_screen(
        input_smiles=smiles,
        output_path=args.output,
        target=args.target,
        top_hits=args.top_hits,
        batch_size=args.batch_size,
        base_url=args.base_url,
        api_key=args.api_key,
        engine=args.engine,
    )
    print(f"[aqoe_screen] done — {n} hits", file=sys.stderr)


# ── dispatch ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Snakemake injects `snakemake` object into the script's global namespace
    if "snakemake" in dir():
        _run_snakemake(snakemake)  # type: ignore[name-defined]  # noqa: F821
    else:
        _cli()
