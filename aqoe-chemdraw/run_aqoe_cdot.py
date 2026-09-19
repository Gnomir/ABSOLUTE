"""
Full AQOE → ChemDraw → Dotmatics pipeline.

Steps:
  1. AQOE Screen   — score compound library, select top hits
  2. ChemDraw      — enrich hits: canonical SMILES, InChI/InChIKey, MW, MF, exact mass
  3. Dotmatics     — register hits in corporate registry with AQOE fields as properties

Usage:
  python run_aqoe_cdot.py \\
    --input        library.csv \\
    --target       EGFR \\
    --top-hits     100 \\
    --aqoe-url     http://aqoe-server:8000 \\
    --aqoe-key     aqoe_live_xxxx \\
    --cd-url       http://localhost:8080 \\
    --dt-url       https://your-company.dotmatics.com \\
    --dt-username  scientist@example.com \\
    --dt-password  secret
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from typing import Dict, List, Optional


def _aqoe_screen(
    compounds:  List[Dict],
    target:     str,
    top_hits:   int,
    aqoe_url:   str,
    aqoe_key:   str,
    batch_size: int = 1000,
    http_fn=None,
    log_fn=None,
    engine:     str = "",
) -> List[Dict]:
    """Screen compounds with AQOE, return enriched hit list."""
    from aqoe_http import AqoeHttpClient

    def _log(m): (log_fn or (lambda x: print(x, file=sys.stderr)))(m)

    client = AqoeHttpClient(base_url=aqoe_url, api_key=aqoe_key, http_fn=http_fn, engine=engine)
    if not client.health():
        raise RuntimeError(f"AQOE server unreachable: {aqoe_url}")

    smiles_list = [c["smiles"] for c in compounds if c.get("smiles")]
    _log(f"[aqoe] screening {len(smiles_list)} compounds against '{target}'")

    all_hits: List[Dict] = []
    for i in range(0, len(smiles_list), batch_size):
        hits = client.screen(smiles_list[i: i + batch_size], target=target, top_hits=top_hits)  # noqa: E501
        all_hits.extend(hits)

    # 2026-08-21 fix: a hit_entry from /pharma/screen-smiles
    # (api/routes/pharma.py) has no "score" field -- the real per-hit
    # composite [0,1] score is "candidate_score". This made the sort a
    # no-op and aqoe_score always 0.0.
    all_hits.sort(key=lambda h: h.get("candidate_score", 0), reverse=True)
    all_hits = all_hits[:top_hits]

    smiles_to_cpd = {c["smiles"]: c for c in compounds if c.get("smiles")}
    result = []
    for rank, hit in enumerate(all_hits, 1):
        smi  = hit.get("smiles", "")
        orig = smiles_to_cpd.get(smi, {})
        result.append({
            **orig,
            "smiles":     smi,
            "name":       orig.get("name", f"hit_{rank}"),
            "aqoe_score": round(float(hit.get("candidate_score", 0.0)), 6),
            "aqoe_rank":  rank,
        })

    _log(f"[aqoe] {len(result)} hits selected")
    return result


def run_cdot_pipeline(
    input_csv:   str,
    target:      str,
    top_hits:    int,
    aqoe_url:    str,
    aqoe_key:    str,
    cd_url:      str,
    cd_key:      str,
    dt_url:      str,
    dt_username: str,
    dt_password: str,
    log_fn=None,
    _aqoe_http_fn=None,
    _cd_http_fn=None,
    _dt_http_fn=None,
    engine: str = "",
) -> Dict:
    def _log(m): (log_fn or (lambda x: print(x, file=sys.stderr)))(m)

    # 1. read compounds
    with open(input_csv, newline="", encoding="utf-8") as f:
        compounds = list(csv.DictReader(f))
    _log(f"[pipeline] loaded {len(compounds)} compounds from {input_csv}")

    # 2. AQOE screen
    hits = _aqoe_screen(compounds, target, top_hits, aqoe_url, aqoe_key,
                        http_fn=_aqoe_http_fn, log_fn=log_fn, engine=engine)

    # 3. ChemDraw enrichment
    from aqoe_chemdraw import enrich_with_chemdraw
    hits = enrich_with_chemdraw(hits, base_url=cd_url, api_key=cd_key,
                                http_fn=_cd_http_fn, log_fn=log_fn)

    # 4. Dotmatics registration
    from aqoe_dotmatics import run_dotmatics
    count, reg_nums = run_dotmatics(
        hits,
        base_url=dt_url,
        username=dt_username,
        password=dt_password,
        http_fn=_dt_http_fn,
        log_fn=log_fn,
    )

    summary = {
        "input_compounds":     len(compounds),
        "aqoe_hits":           len(hits),
        "chemdraw_enriched":   len([h for h in hits if h.get("inchikey")]),
        "dotmatics_registered": count,
        "registration_numbers": reg_nums[:5],
    }
    _log(f"[pipeline] complete: {json.dumps(summary)}")
    return summary


def _cli() -> None:
    p = argparse.ArgumentParser(description="AQOE → ChemDraw → Dotmatics pipeline")
    p.add_argument("--input",       required=True)
    p.add_argument("--target",      default="")
    p.add_argument("--top-hits",    type=int, default=100)
    p.add_argument("--aqoe-url",    default=os.environ.get("AQOE_BASE_URL",   "http://localhost:8000"))
    p.add_argument("--aqoe-key",    default=os.environ.get("AQOE_API_KEY",    ""))
    p.add_argument("--engine",      default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    p.add_argument("--cd-url",      default=os.environ.get("CD_BASE_URL",     "http://localhost:8080"))
    p.add_argument("--cd-key",      default=os.environ.get("CD_API_KEY",      ""))
    p.add_argument("--dt-url",      default=os.environ.get("DT_BASE_URL",     "https://your-company.dotmatics.com"))
    p.add_argument("--dt-username", default=os.environ.get("DT_USERNAME",     ""))
    p.add_argument("--dt-password", default=os.environ.get("DT_PASSWORD",     ""))
    args = p.parse_args()

    summary = run_cdot_pipeline(
        input_csv=args.input, target=args.target, top_hits=args.top_hits,
        aqoe_url=args.aqoe_url, aqoe_key=args.aqoe_key,
        cd_url=args.cd_url, cd_key=args.cd_key,
        dt_url=args.dt_url, dt_username=args.dt_username, dt_password=args.dt_password,
        log_fn=lambda m: print(m),
        engine=args.engine,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _cli()
