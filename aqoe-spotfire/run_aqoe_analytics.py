"""
AQOE → Spotfire + JMP combined analytics pipeline.

Runs AQOE screening and pushes results to both:
  - Spotfire analysis (as a new/updated data table)
  - JMP-ready CSV (for drag-drop import or JSL automation)

Usage:
  python run_aqoe_analytics.py \\
    --input       library.csv \\
    --target      EGFR \\
    --top-hits    500 \\
    --aqoe-url    http://aqoe-server:8000 \\
    --aqoe-key    aqoe_live_xxxx \\
    --sf-url      https://spotfire.example.com \\
    --sf-username scientist@example.com \\
    --sf-password secret \\
    --sf-analysis ANALYSIS-001 \\
    --jmp-output  aqoe_results_jmp.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from typing import Dict, List, Optional


def run_analytics_pipeline(
    input_csv:    str,
    target:       str,
    top_hits:     int,
    aqoe_url:     str,
    aqoe_key:     str,
    # Spotfire
    sf_url:       str           = "",
    sf_username:  str           = "",
    sf_password:  str           = "",
    sf_analysis:  str           = "",
    sf_table:     str           = "AQOE_Results",
    # JMP
    jmp_output:   str           = "",
    log_fn=None,
) -> Dict:
    def _log(m): (log_fn or (lambda x: print(x, file=sys.stderr)))(m)

    with open(input_csv, newline="", encoding="utf-8") as f:
        compounds = list(csv.DictReader(f))
    _log(f"[pipeline] loaded {len(compounds)} compounds from {input_csv}")

    summary: Dict = {"input_compounds": len(compounds)}

    # Spotfire push
    if sf_url and sf_analysis:
        from aqoe_spotfire import run_spotfire
        written, tname = run_spotfire(
            compounds=compounds,
            analysis_id=sf_analysis,
            table_name=sf_table,
            target=target,
            top_hits=top_hits,
            base_url=sf_url,
            username=sf_username,
            password=sf_password,
            aqoe_url=aqoe_url,
            aqoe_key=aqoe_key,
            log_fn=log_fn,
        )
        summary["spotfire_rows_written"] = written
        summary["spotfire_table"]        = tname

    # JMP CSV enrichment
    if jmp_output:
        from aqoe_jmp import enrich_jmp_csv
        total, scored = enrich_jmp_csv(
            input_path=input_csv,
            output_path=jmp_output,
            target=target,
            top_hits=top_hits,
            base_url=aqoe_url,
            api_key=aqoe_key,
            log_fn=log_fn,
        )
        summary["jmp_total_rows"]  = total
        summary["jmp_scored_rows"] = scored
        summary["jmp_output"]      = jmp_output

    _log(f"[pipeline] complete: {json.dumps(summary)}")
    return summary


def _cli() -> None:
    p = argparse.ArgumentParser(description="AQOE → Spotfire + JMP analytics pipeline")
    p.add_argument("--input",       required=True)
    p.add_argument("--target",      default="")
    p.add_argument("--top-hits",    type=int, default=500)
    p.add_argument("--aqoe-url",    default=os.environ.get("AQOE_BASE_URL",   "http://localhost:8000"))
    p.add_argument("--aqoe-key",    default=os.environ.get("AQOE_API_KEY",    ""))
    p.add_argument("--sf-url",      default=os.environ.get("SF_BASE_URL",     ""))
    p.add_argument("--sf-username", default=os.environ.get("SF_USERNAME",     ""))
    p.add_argument("--sf-password", default=os.environ.get("SF_PASSWORD",     ""))
    p.add_argument("--sf-analysis", default="")
    p.add_argument("--sf-table",    default="AQOE_Results")
    p.add_argument("--jmp-output",  default="")
    args = p.parse_args()

    summary = run_analytics_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        aqoe_url=args.aqoe_url,
        aqoe_key=args.aqoe_key,
        sf_url=args.sf_url,
        sf_username=args.sf_username,
        sf_password=args.sf_password,
        sf_analysis=args.sf_analysis,
        sf_table=args.sf_table,
        jmp_output=args.jmp_output,
        log_fn=lambda m: print(m),
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _cli()
