#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_aqoe_labview.py — CLI pipeline runner for LabVIEW System Exec VI
Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA

LabVIEW integration via System Exec VI (no Python Node license required):
  Command: python run_aqoe_labview.py --mode compute --qubits 1000 --output result.json
  LabVIEW: wire command string to System Exec VI; read result.json with Read File VI.

Available modes: compute | screen | benchmark | certify
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from aqoe_labview_bridge import (
    compute_amplitude, screen_smiles, run_benchmark, certify_nas, health_check
)


def main():
    p = argparse.ArgumentParser(
        description="AQOE LabVIEW bridge — callable from System Exec VI")
    p.add_argument("--base_url",       default="http://localhost:8000")
    p.add_argument("--api_key",        default="")
    p.add_argument("--mode",           required=True,
                   choices=["compute", "screen", "benchmark", "certify", "health"])
    # compute
    p.add_argument("--qubits",         type=int,   default=1000)
    p.add_argument("--target",         type=float, default=1.0)
    # screen
    p.add_argument("--smiles",         default="",
                   help="Comma-separated SMILES strings")
    p.add_argument("--target_protein", default="EGFR")
    p.add_argument("--top_hits",       type=int, default=10)
    # certify
    p.add_argument("--param_budget",   type=int, default=1_000_000)
    p.add_argument("--task_type",      default="nlp")
    p.add_argument("--certify_target", default="balanced")
    # output
    p.add_argument("--output",         default="",
                   help="Write JSON result to file (default: stdout)")
    args = p.parse_args()

    if args.mode == "compute":
        result = compute_amplitude(args.base_url, args.api_key,
                                   args.qubits, args.target)
    elif args.mode == "screen":
        result = screen_smiles(args.base_url, args.api_key,
                                args.smiles, args.target_protein, args.top_hits)
    elif args.mode == "benchmark":
        result = run_benchmark(args.base_url, args.api_key)
    elif args.mode == "certify":
        result = certify_nas(args.base_url, args.api_key,
                             args.param_budget, args.task_type, args.certify_target)
    elif args.mode == "health":
        result = health_check(args.base_url, args.api_key)
    else:
        result = {"error": f"unknown mode: {args.mode}"}

    output = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"[AQOE] Result written to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
