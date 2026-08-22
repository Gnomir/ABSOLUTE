#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
aqoe_wrapper.py — Galaxy tool wrapper for AQOE API
Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA

Modes:
  compute        — POST /api/v1/optimize (single qubits value)
  pharma_screen  — POST /api/v1/pharma/screen-smiles (tabular input)
  benchmark      — GET  /api/v1/benchmark/quick
  certify        — POST /api/v1/synergy/certified-nas
"""
import argparse
import json
import sys
import os

AQOE_ENDPOINT = "/api/v1"
AQOE_VERSION  = "1.0.0"


def _headers(api_key: str) -> dict:
    if api_key.startswith("aqoe_"):
        return {"Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"}
    return {"X-License-Key": api_key,
            "Content-Type": "application/json"}


def _request(base_url: str, api_key: str, method: str, path: str, body: str = ""):
    try:
        import requests as _req
    except ImportError:
        print("ERROR: requests not installed. Run: pip install requests", file=sys.stderr)
        sys.exit(1)

    url = base_url.rstrip("/") + AQOE_ENDPOINT + path
    h   = _headers(api_key)
    try:
        if method == "GET":
            r = _req.get(url, headers=h, timeout=30)
        else:
            r = _req.post(url, headers=h, data=body.encode(), timeout=30)
        return r.status_code, r.text
    except Exception as e:
        return 0, str(e)


def mode_compute(args):
    body = json.dumps({"qubits": int(args.qubits), "target": float(args.target)})
    status, text = _request(args.base_url, args.api_key, "POST", "/optimize", body)
    if status != 200:
        print(f"ERROR: API returned {status}: {text}", file=sys.stderr)
        sys.exit(1)
    data = json.loads(text)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write("qubits\tprobability\tengine\tcomputation_ms\n")
        f.write("{}\t{}\t{}\t{}\n".format(
            args.qubits,
            data.get("probability", ""),
            data.get("engine", ""),
            data.get("computation_ms", "")))


def mode_pharma_screen(args):
    import csv

    compounds = []
    names     = []
    with open(args.input, newline="", encoding="utf-8") as f:
        dialect = csv.Sniffer().sniff(f.read(1024))
        f.seek(0)
        reader = csv.DictReader(f, dialect=dialect)
        for row in reader:
            smiles = row.get("smiles") or row.get("SMILES") or ""
            name   = row.get("name")   or row.get("NAME")   or f"cpd_{len(compounds)+1}"
            if smiles:
                compounds.append(smiles.strip())
                names.append(name.strip())

    if not compounds:
        print("ERROR: no SMILES found in input file", file=sys.stderr)
        sys.exit(1)

    top_hits = int(args.top_hits) if hasattr(args, "top_hits") else len(compounds)
    body = json.dumps({
        "compounds":     compounds,
        "target_protein": args.target_protein,
        "top_hits":      top_hits,
    })
    status, text = _request(args.base_url, args.api_key, "POST",
                             "/pharma/screen-smiles", body)
    if status != 200:
        print(f"ERROR: /pharma/screen-smiles returned {status}: {text}", file=sys.stderr)
        sys.exit(1)

    # 2026-08-22 fix: this used to ignore the real /pharma/screen-smiles
    # response entirely and instead fire one extra, unrelated /optimize
    # call per compound with a fake "MW proxy = len(smiles)*3" input,
    # using the resulting Grover amplitude (which saturates near 1.0 for
    # typical qubit counts platform-wide) as "aqoe_score" -- a number with
    # no relationship to binding affinity, potency, or toxicity, while the
    # real, already-fetched screening data (binding_energy_kcal_mol,
    # pic50, candidate_score, qed_score, herg_risk) was discarded. Fixed
    # to read the real hit fields, matching the contract already verified
    # in aqoe-knime/knime_extension.py (fixed 2026-08-21) and
    # aqoe-pp/AQOE_Screen.py (K-36): candidate_score is the one bounded
    # [0,1], always-present composite ranking score.
    data = json.loads(text)
    hits_map = {hit.get("smiles", ""): hit for hit in data.get("hits", [])}
    engine = data.get("quantum_engine", "")

    rows = []
    for smi, name in zip(compounds, names):
        hit = hits_map.get(smi, {})
        rows.append((
            name, smi,
            float(hit.get("candidate_score", 0.0)),
            float(hit.get("binding_energy_kcal_mol", 0.0)),
            float(hit.get("pic50", 0.0)),
            str(hit.get("herg_risk", "")),
            engine,
        ))

    rows.sort(key=lambda x: -x[2])

    with open(args.output, "w", encoding="utf-8") as f:
        f.write("rank\tname\tsmiles\taqoe_score\tbinding_energy_kcal_mol\tpic50\therg_risk\tengine\n")
        for rank, (name, smi, score, binding_e, pic50, herg, eng) in enumerate(rows, 1):
            f.write(f"{rank}\t{name}\t{smi}\t{score:.6f}\t{binding_e:.4f}\t{pic50:.3f}\t{herg}\t{eng}\n")


def mode_benchmark(args):
    status, text = _request(args.base_url, args.api_key, "GET", "/benchmark/quick")
    if status != 200:
        print(f"ERROR: benchmark returned {status}", file=sys.stderr)
        sys.exit(1)
    data = json.loads(text)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write("metric\tvalue\n")
        for k, v in data.items():
            f.write(f"{k}\t{v}\n")


def mode_certify(args):
    budget = int(args.param_budget) if hasattr(args, "param_budget") else 1_000_000
    if budget < 1000:
        print("ERROR: param_budget must be >= 1000", file=sys.stderr)
        sys.exit(1)
    body = json.dumps({
        "param_budget":       budget,
        "task_type":          getattr(args, "task_type", "nlp"),
        "target":             getattr(args, "certify_target", "balanced"),
        "eu_ai_act_compliance": True,
    })
    status, text = _request(args.base_url, args.api_key, "POST",
                             "/synergy/certified-nas", body)
    if status != 200:
        print(f"ERROR: certify returned {status}", file=sys.stderr)
        sys.exit(1)
    data = json.loads(text)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write("field\tvalue\n")
        for k, v in data.items():
            f.write(f"{k}\t{v}\n")


DISPATCH = {
    "compute":       mode_compute,
    "pharma_screen": mode_pharma_screen,
    "benchmark":     mode_benchmark,
    "certify":       mode_certify,
}


def main():
    p = argparse.ArgumentParser(description="AQOE Galaxy wrapper")
    p.add_argument("--mode",           required=True, choices=list(DISPATCH))
    p.add_argument("--base_url",       default="http://localhost:8000")
    p.add_argument("--api_key",        default="")
    p.add_argument("--output",         required=True)
    # compute
    p.add_argument("--qubits",         type=int,   default=1000)
    p.add_argument("--target",         type=float, default=1.0)
    # pharma_screen
    p.add_argument("--input",          default="")
    p.add_argument("--target_protein", default="EGFR")
    p.add_argument("--top_hits",       type=int,   default=10)
    # certify
    p.add_argument("--param_budget",   type=int,   default=1_000_000)
    p.add_argument("--task_type",      default="nlp")
    p.add_argument("--certify_target", default="balanced")

    args = p.parse_args()
    DISPATCH[args.mode](args)


if __name__ == "__main__":
    main()
