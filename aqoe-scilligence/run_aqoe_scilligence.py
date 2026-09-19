"""AQOE → Scilligence ELN pipeline CLI."""
import argparse
import csv
import json
import os
import sys
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

_OUT_FIELDS = ["smiles", "name", "aqoe_score", "aqoe_rank", "scilligence_compound_id", "scilligence_entry_id"]


def run_scilligence_pipeline(
    input_csv: str,
    target: str = "unknown",
    top_hits: int = 50,
    notebook_id: str = "",
    assay_name: str = "AQOE_Virtual_Screen",
    aqoe_url: str = "",
    aqoe_key: str = "",
    scilligence_url: str = "",
    scilligence_key: str = "",
    output_csv: str = "results.csv",
    log_fn=None,
    _aqoe_http_fn: HttpFunc = None,
    _scilligence_http_fn: HttpFunc = None,
    engine: str = "",
) -> Dict:
    from aqoe_http import AqoeHttpClient
    from aqoe_scilligence import ScilligenceClient

    if log_fn is None:
        log_fn = lambda msg: print(msg, flush=True)

    rows: List[Dict] = []
    with open(input_csv, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(dict(row))

    smiles_col = next((k for k in (rows[0] if rows else {}) if k.upper() == "SMILES"), None)
    if not smiles_col:
        raise RuntimeError("No SMILES column in input CSV")

    log_fn(f"[pipeline] {len(rows)} candidates from {input_csv}")

    aqoe = AqoeHttpClient(aqoe_url or os.environ.get("AQOE_BASE_URL", ""), aqoe_key or os.environ.get("AQOE_API_KEY", ""), _aqoe_http_fn, engine=engine)
    if not aqoe.health():
        raise RuntimeError("AQOE server unreachable")

    compounds = [r[smiles_col] for r in rows]
    hits_raw = aqoe.screen(compounds, target, top_hits)

    # 2026-08-21 fix: aqoe_score was a fabricated placeholder
    # (0.95, 0.94, 0.93, ... by array position) that never read anything
    # from the real API response -- the real per-hit composite [0,1]
    # score is "candidate_score" (api/routes/pharma.py's hit_entry).
    name_map = {r[smiles_col]: r.get("Name", r.get("name", "")) for r in rows}
    hits = []
    for i, h in enumerate(hits_raw, 1):
        smiles = h if isinstance(h, str) else h.get("smiles", "")
        score = 0.0 if isinstance(h, str) else round(float(h.get("candidate_score", 0.0)), 4)
        hits.append({"smiles": smiles, "name": name_map.get(smiles, ""), "aqoe_score": score, "aqoe_rank": i})
    log_fn(f"[pipeline] AQOE: {len(compounds)} → {len(hits)} hits")

    if not hits:
        with open(output_csv, "w", newline="", encoding="utf-8") as fh:
            csv.DictWriter(fh, fieldnames=_OUT_FIELDS).writeheader()
        return {"status": "completed", "total_candidates": len(rows), "aqoe_hits": 0, "scilligence_registered": 0, "scilligence_skipped": 0, "scilligence_errors": 0, "output_csv": output_csv}

    sc = ScilligenceClient(
        scilligence_url or os.environ.get("SCILLIGENCE_URL", ""),
        scilligence_key or os.environ.get("SCILLIGENCE_API_KEY", ""),
        _scilligence_http_fn,
    )
    result = sc.batch_register(hits, notebook_id, assay_name, log_fn)
    log_fn(f"[pipeline] Scilligence: registered={result['registered']} skipped={result['skipped']} errors={result['errors']}")

    out_rows = []
    for i, hit in enumerate(hits):
        cid = result["compound_ids"][i] if i < len(result["compound_ids"]) else ""
        eid = result["entry_ids"][i] if i < len(result["entry_ids"]) else ""
        out_rows.append({
            "smiles": hit["smiles"],
            "name": hit["name"],
            "aqoe_score": hit["aqoe_score"],
            "aqoe_rank": hit["aqoe_rank"],
            "scilligence_compound_id": cid,
            "scilligence_entry_id": eid,
        })

    with open(output_csv, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=_OUT_FIELDS)
        writer.writeheader()
        writer.writerows(out_rows)
    log_fn(f"[pipeline] wrote {len(out_rows)} rows → {output_csv}")

    summary = {
        "status": "completed",
        "total_candidates": len(rows),
        "aqoe_hits": len(hits),
        "scilligence_registered": result["registered"],
        "scilligence_skipped": result["skipped"],
        "scilligence_errors": result["errors"],
        "output_csv": output_csv,
    }
    print(json.dumps(summary, indent=2))
    return summary


def _cli():
    parser = argparse.ArgumentParser(description="AQOE → Scilligence ELN pipeline")
    parser.add_argument("--input", required=True)
    parser.add_argument("--target", default="unknown")
    parser.add_argument("--top-hits", type=int, default=50)
    parser.add_argument("--notebook-id", default="")
    parser.add_argument("--assay-name", default="AQOE_Virtual_Screen")
    parser.add_argument("--output", default="results.csv")
    parser.add_argument("--engine", default=os.environ.get("AQOE_ENGINE", ""),
                        choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                        help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    args = parser.parse_args()
    run_scilligence_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        notebook_id=args.notebook_id,
        assay_name=args.assay_name,
        output_csv=args.output,
        engine=args.engine,
    )


if __name__ == "__main__":
    _cli()
