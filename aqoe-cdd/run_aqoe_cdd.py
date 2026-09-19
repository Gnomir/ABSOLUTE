"""AQOE → CDD Vault pipeline CLI."""
import argparse
import csv
import json
import os
import sys
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

_OUT_FIELDS = ["smiles", "name", "aqoe_score", "aqoe_rank", "cdd_molecule_id", "cdd_run_id"]


def run_cdd_pipeline(
    input_csv: str,
    target: str = "unknown",
    top_hits: int = 50,
    protocol_id: str = "",
    readout_name: str = "aqoe_score",
    project_id: str = "",
    aqoe_url: str = "",
    aqoe_key: str = "",
    cdd_url: str = "",
    cdd_token: str = "",
    vault_id: str = "1",
    output_csv: str = "results.csv",
    log_fn=None,
    _aqoe_http_fn: HttpFunc = None,
    _cdd_http_fn: HttpFunc = None,
    engine: str = "",
) -> Dict:
    from aqoe_http import AqoeHttpClient
    from aqoe_cdd import CddVaultClient

    if log_fn is None:
        log_fn = lambda msg: print(msg, flush=True)

    # Load candidates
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
        return {"status": "completed", "total_candidates": len(rows), "aqoe_hits": 0, "cdd_registered": 0, "cdd_skipped": 0, "cdd_errors": 0, "output_csv": output_csv}

    cdd = CddVaultClient(
        cdd_url or os.environ.get("CDD_URL", "https://app.collaborativedrug.com"),
        cdd_token or os.environ.get("CDD_API_TOKEN", ""),
        vault_id or os.environ.get("CDD_VAULT_ID", "1"),
        _cdd_http_fn,
    )
    result = cdd.batch_register(hits, protocol_id, readout_name, project_id, log_fn)
    log_fn(f"[pipeline] CDD: registered={result['registered']} skipped={result['skipped']} errors={result['errors']}")

    out_rows = []
    for i, hit in enumerate(hits):
        mol_id = result["molecule_ids"][i] if i < len(result["molecule_ids"]) else ""
        out_rows.append({
            "smiles": hit["smiles"],
            "name": hit["name"],
            "aqoe_score": hit["aqoe_score"],
            "aqoe_rank": hit["aqoe_rank"],
            "cdd_molecule_id": mol_id,
            "cdd_run_id": "",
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
        "cdd_registered": result["registered"],
        "cdd_skipped": result["skipped"],
        "cdd_errors": result["errors"],
        "output_csv": output_csv,
    }
    print(json.dumps(summary, indent=2))
    return summary


def _cli():
    parser = argparse.ArgumentParser(description="AQOE → CDD Vault pipeline")
    parser.add_argument("--input", required=True)
    parser.add_argument("--target", default="unknown")
    parser.add_argument("--top-hits", type=int, default=50)
    parser.add_argument("--protocol-id", default="")
    parser.add_argument("--vault-id", default="1")
    parser.add_argument("--output", default="results.csv")
    parser.add_argument("--engine", default=os.environ.get("AQOE_ENGINE", ""),
                        choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                        help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    args = parser.parse_args()
    run_cdd_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        protocol_id=args.protocol_id,
        vault_id=args.vault_id,
        output_csv=args.output,
        engine=args.engine,
    )


if __name__ == "__main__":
    _cli()
