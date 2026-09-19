"""
AQOE → SAS JMP CSV bridge.

JMP workflow:
  1. In JMP: File → Export → CSV (your data table with SMILES column)
  2. Run this script: python aqoe_jmp.py --input table.csv --output enriched.csv
  3. In JMP: File → Import → enriched.csv  (or drag-drop)

AQOE_Score and AQOE_Rank are added as new columns alongside the original data.

For JMP 17+ direct HTTP:  see aqoe_jmp.jsl (runs entirely inside JMP without Python).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

_SMILES_COLS = ["SMILES", "Smiles", "smiles", "Structure", "Canonical_SMILES",
                "CanonicalSMILES", "canonical_smiles"]


def _find_smiles_col(fieldnames: List[str]) -> Optional[str]:
    """Return the SMILES column name, priority-ordered."""
    for name in _SMILES_COLS:
        if name in fieldnames:
            return name
    for name in fieldnames:
        if "smiles" in name.lower():
            return name
    return None


def enrich_jmp_csv(
    input_path:  str,
    output_path: str,
    target:      str             = "",
    top_hits:    int             = 500,
    base_url:    str             = "http://localhost:8000",
    api_key:     str             = "",
    batch_size:  int             = 500,
    http_fn:     Optional[HttpFunc] = None,
    log_fn                       = None,
    engine:      str             = "",
) -> Tuple[int, int]:
    """
    Enrich a JMP-exported CSV with AQOE_Score and AQOE_Rank columns.

    Returns (total_rows, scored_rows).
    """
    def _log(msg: str) -> None:
        (log_fn or (lambda m: print(m, file=sys.stderr)))(msg)

    from aqoe_http import AqoeHttpClient

    # read input
    with open(input_path, newline="", encoding="utf-8-sig") as f:
        reader    = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows      = list(reader)

    if not rows:
        raise ValueError(f"Input file '{input_path}' is empty")

    smiles_col = _find_smiles_col(fieldnames)
    if smiles_col is None:
        raise RuntimeError(
            f"No SMILES column found in '{input_path}'. "
            f"Expected one of: {_SMILES_COLS}"
        )
    _log(f"[jmp] {len(rows)} rows, SMILES column: '{smiles_col}'")

    # AQOE screen
    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn, engine=engine)
    if not client.health():
        raise RuntimeError(f"AQOE server unreachable: {base_url}")

    all_smiles = [r[smiles_col] for r in rows if r.get(smiles_col, "").strip()]
    _log(f"[jmp] screening {len(all_smiles)} SMILES")

    all_hits: List[Dict] = []
    for i in range(0, len(all_smiles), batch_size):
        batch = all_smiles[i: i + batch_size]
        hits  = client.screen(batch, target=target, top_hits=top_hits)
        all_hits.extend(hits)

    # build score lookup: smiles → (score, rank)
    # 2026-08-21 fix: a hit_entry from /pharma/screen-smiles
    # (api/routes/pharma.py) has no "score" field -- the real per-hit
    # composite [0,1] score is "candidate_score". This made the sort a
    # no-op (every hit compared equal at the 0 fallback) and AQOE_Score
    # always 0.0.
    all_hits.sort(key=lambda h: h.get("candidate_score", 0), reverse=True)
    score_map: Dict[str, Tuple[float, int]] = {}
    for rank, hit in enumerate(all_hits[:top_hits], 1):
        score_map[hit.get("smiles", "")] = (round(float(hit.get("candidate_score", 0.0)), 6), rank)

    # enrich rows
    out_fieldnames = fieldnames + ["AQOE_Score", "AQOE_Rank", "AQOE_Target"]
    scored = 0
    enriched: List[Dict] = []
    for row in rows:
        smi  = row.get(smiles_col, "").strip()
        sc, rk = score_map.get(smi, ("", ""))
        row["AQOE_Score"]  = sc
        row["AQOE_Rank"]   = rk
        row["AQOE_Target"] = target
        if sc != "":
            scored += 1
        enriched.append(row)

    # write output
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fieldnames)
        writer.writeheader()
        writer.writerows(enriched)

    _log(f"[jmp] wrote {len(enriched)} rows ({scored} scored) → '{output_path}'")
    return len(enriched), scored


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse, os

    p = argparse.ArgumentParser(description="Enrich JMP-exported CSV with AQOE scores")
    p.add_argument("--input",    required=True,  help="JMP-exported CSV with SMILES column")
    p.add_argument("--output",   required=True,  help="Output CSV with AQOE_Score/Rank added")
    p.add_argument("--target",   default="")
    p.add_argument("--top-hits", type=int, default=500)
    p.add_argument("--base-url", default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    p.add_argument("--api-key",  default=os.environ.get("AQOE_API_KEY",  ""))
    p.add_argument("--engine",   default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    args = p.parse_args()

    total, scored = enrich_jmp_csv(
        input_path=args.input,
        output_path=args.output,
        target=args.target,
        top_hits=args.top_hits,
        base_url=args.base_url,
        api_key=args.api_key,
        log_fn=lambda m: print(m),
        engine=args.engine,
    )
    print(f"Enriched {total} rows ({scored} scored) → {args.output}")


if __name__ == "__main__":
    _cli()
