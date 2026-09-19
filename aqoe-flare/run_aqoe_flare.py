"""AQOE → Cresset Flare docking preparation pipeline CLI."""
import argparse
import csv
import json
import os
import sys
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

_OUT_FIELDS = ["smiles", "name", "aqoe_score", "aqoe_rank", "flare_ligand_id", "flare_project_id"]


def run_flare_pipeline(
    input_csv: str,
    target: str = "unknown",
    top_hits: int = 50,
    project_name: str = "AQOE_Screen",
    aqoe_url: str = "",
    aqoe_key: str = "",
    flare_url: str = "",
    flare_key: str = "",
    output_csv: str = "results.csv",
    log_fn=None,
    _aqoe_http_fn: HttpFunc = None,
    _flare_http_fn: HttpFunc = None,
    engine: str = "",
) -> Dict:
    from aqoe_http import AqoeHttpClient
    from aqoe_flare import FlareClient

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
        return {"status": "completed", "total_candidates": len(rows), "aqoe_hits": 0, "flare_added": 0, "flare_errors": 0, "flare_project_id": "", "output_csv": output_csv}

    flare = FlareClient(
        flare_url or os.environ.get("FLARE_URL", ""),
        flare_key or os.environ.get("FLARE_API_KEY", ""),
        _flare_http_fn,
    )
    result = flare.batch_prepare(hits, project_name, log_fn)
    project_id = result.get("project_id", "")
    ligand_ids = result.get("ligand_ids", [])
    added = result.get("added", 0)
    errors = result.get("errors", 0)
    log_fn(f"[pipeline] Flare: project={project_id} added={added} errors={errors}")

    out_rows = []
    for i, hit in enumerate(hits):
        lid = ligand_ids[i] if i < len(ligand_ids) else ""
        out_rows.append({
            "smiles": hit["smiles"],
            "name": hit["name"],
            "aqoe_score": hit["aqoe_score"],
            "aqoe_rank": hit["aqoe_rank"],
            "flare_ligand_id": lid,
            "flare_project_id": project_id,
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
        "flare_added": added,
        "flare_errors": errors,
        "flare_project_id": project_id,
        "output_csv": output_csv,
    }
    print(json.dumps(summary, indent=2))
    return summary


def _cli():
    parser = argparse.ArgumentParser(description="AQOE → Cresset Flare pipeline")
    parser.add_argument("--input", required=True)
    parser.add_argument("--target", default="unknown")
    parser.add_argument("--top-hits", type=int, default=50)
    parser.add_argument("--project-name", default="AQOE_Screen")
    parser.add_argument("--output", default="results.csv")
    parser.add_argument("--engine", default=os.environ.get("AQOE_ENGINE", ""),
                        choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                        help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    args = parser.parse_args()
    run_flare_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        project_name=args.project_name,
        output_csv=args.output,
        engine=args.engine,
    )


if __name__ == "__main__":
    _cli()
