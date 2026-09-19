"""
Full AQOE → LiveDesign → Benchling pipeline.

Pipeline:
  1. AQOE Screen   — score compound library, get top hits
  2. AQOE ADMET    — enrich hits with absorption/toxicity (per-hit)
  3. LiveDesign    — register hits in project model with AQOE scores as live descriptors
  4. Benchling ELN — create notebook entry with molecule IDs and results table

Usage:
  python run_aqoe_pipeline.py \\
    --input          library.csv \\
    --target         EGFR \\
    --top-hits       100 \\
    --aqoe-url       http://aqoe-server:8000 \\
    --aqoe-key       aqoe_live_xxxx \\
    --ld-url         https://livedesign.example.com \\
    --ld-username    scientist@example.com \\
    --ld-password    secret \\
    --ld-project     PROJ-042 \\
    --ld-model       MODEL-007 \\
    --bl-url         https://your-company.benchling.com \\
    --bl-key         sk_benchling_xxxx \\
    --bl-notebook    NB-001 \\
    --bl-project     SRC_PROJ_001
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from typing import List, Dict

# ── AQOE screen step ───────────────────────────────────────────────────────────

def _aqoe_screen(
    compounds:   List[Dict],
    target:      str,
    top_hits:    int,
    base_url:    str,
    api_key:     str,
    batch_size:  int = 1000,
    http_fn=None,
    log_fn=None,
    engine:      str = "",
) -> List[Dict]:
    """Call AQOE /screen endpoint in batches; return enriched compound dicts."""
    from aqoe_http import AqoeHttpClient

    def _log(m): (log_fn or (lambda x: print(x, file=sys.stderr)))(m)

    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn, engine=engine)
    if not client.health():
        raise RuntimeError(f"AQOE server unreachable: {base_url}")

    smiles_list = [c["smiles"] for c in compounds if c.get("smiles")]
    _log(f"[aqoe] screening {len(smiles_list)} compounds against target '{target}'")

    all_hits: List[Dict] = []
    for i in range(0, len(smiles_list), batch_size):
        batch = smiles_list[i: i + batch_size]
        hits  = client.screen(batch, target=target, top_hits=top_hits)
        all_hits.extend(hits)

    # keep top_hits globally, sort by score desc
    # 2026-08-21 fix: a hit_entry from /pharma/screen-smiles
    # (api/routes/pharma.py) has no "score" field -- the real per-hit
    # composite [0,1] score is "candidate_score". This made the sort a
    # no-op and aqoe_score always 0.0.
    all_hits.sort(key=lambda h: h.get("candidate_score", 0), reverse=True)
    all_hits = all_hits[:top_hits]

    # merge back with original compound metadata
    smiles_to_cpd = {c["smiles"]: c for c in compounds if c.get("smiles")}
    result = []
    for rank, hit in enumerate(all_hits, 1):
        smiles   = hit.get("smiles", "")
        original = smiles_to_cpd.get(smiles, {})
        result.append({
            **original,
            "smiles":     smiles,
            "name":       original.get("name", hit.get("name", f"hit_{rank}")),
            "aqoe_score": round(float(hit.get("candidate_score", 0.0)), 6),
            "aqoe_rank":  rank,
            # herg_risk is already computed per-hit by /pharma/screen-smiles
            # (api/routes/pharma.py) -- carry it through so
            # aqoe_benchling.py's results table isn't permanently blank.
            "herg_risk":  hit.get("herg_risk", ""),
        })

    _log(f"[aqoe] top {len(result)} hits selected")
    return result


# ── AQOE ADMET enrichment step ───────────────────────────────────────────────────
# 2026-08-21: aqoe_benchling.py's results table has always had "absorption"
# and "toxicity" columns (hit.get("absorption"/"toxicity", "")), but nothing
# in this pipeline ever set them -- a real backend capability
# (/pharma/admet-smiles) with zero connection, the same audit pattern as the
# rest of this session. AqoeHttpClient.admet() only takes one SMILES per
# call, so hits are enriched one at a time; a per-hit failure is logged and
# leaves that hit's fields blank rather than failing the whole pipeline
# (same resilience pattern as aqoe_chemdraw.py's enrich_with_chemdraw()).

def _aqoe_admet_enrich(
    hits:      List[Dict],
    base_url:  str,
    api_key:   str,
    http_fn=None,
    log_fn=None,
    engine:    str = "",
) -> List[Dict]:
    """Enrich hits in place with "absorption" (Caco-2 class) and "toxicity"
    (hepatotoxicity risk) from /pharma/admet-smiles. Returns the same list."""
    from aqoe_http import AqoeHttpClient

    def _log(m): (log_fn or (lambda x: print(x, file=sys.stderr)))(m)

    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn, engine=engine)
    enriched = 0
    for hit in hits:
        smiles = hit.get("smiles", "")
        if not smiles:
            hit.setdefault("absorption", "")
            hit.setdefault("toxicity", "")
            continue
        try:
            data = client.admet(smiles)
        except RuntimeError as exc:
            _log(f"[aqoe] WARNING: ADMET failed for {smiles[:40]}: {exc}")
            hit.setdefault("absorption", "")
            hit.setdefault("toxicity", "")
            continue
        hit["absorption"] = data.get("caco2_class", "")
        hit["toxicity"] = data.get("hepatotoxicity_risk", "")
        enriched += 1

    _log(f"[aqoe] ADMET: enriched {enriched}/{len(hits)} hits")
    return hits


# ── main pipeline ──────────────────────────────────────────────────────────────

def run_pipeline(
    input_csv:   str,
    target:      str,
    top_hits:    int,
    aqoe_url:    str,
    aqoe_key:    str,
    ld_url:      str,
    ld_username: str,
    ld_password: str,
    ld_project:  str,
    ld_model:    str,
    bl_url:      str,
    bl_key:      str,
    bl_notebook: str,
    bl_project:  str = "",
    bl_folder:   str = "",
    log_fn=None,
    _aqoe_http_fn=None,
    _ld_http_fn=None,
    _bl_http_fn=None,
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

    # 2b. AQOE ADMET enrichment (absorption/toxicity for the Benchling table)
    hits = _aqoe_admet_enrich(hits, aqoe_url, aqoe_key,
                              http_fn=_aqoe_http_fn, log_fn=log_fn, engine=engine)

    # 3. LiveDesign
    from aqoe_livedesign import run_livedesign
    ld_count, ld_ids = run_livedesign(
        compounds=hits,
        project_id=ld_project,
        model_id=ld_model,
        base_url=ld_url,
        username=ld_username,
        password=ld_password,
        http_fn=_ld_http_fn,
        log_fn=log_fn,
    )

    # 4. Benchling
    from aqoe_benchling import run_benchling_register
    bl_count, entry_id = run_benchling_register(
        hits=hits,
        notebook_id=bl_notebook,
        base_url=bl_url,
        api_key=bl_key,
        project_id=bl_project,
        folder_id=bl_folder,
        target=target,
        http_fn=_bl_http_fn,
        log_fn=log_fn,
    )

    summary = {
        "input_compounds":    len(compounds),
        "aqoe_hits":          len(hits),
        "admet_enriched":     sum(1 for h in hits if h.get("absorption") or h.get("toxicity")),
        "livedesign_updated": ld_count,
        "livedesign_ids":     ld_ids[:5],
        "benchling_molecules": bl_count,
        "benchling_entry_id":  entry_id,
    }
    _log(f"[pipeline] complete: {json.dumps(summary)}")
    return summary


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    p = argparse.ArgumentParser(description="AQOE → LiveDesign → Benchling pipeline")
    p.add_argument("--input",       required=True)
    p.add_argument("--target",      default="")
    p.add_argument("--top-hits",    type=int, default=100)
    # AQOE
    p.add_argument("--aqoe-url",    default=os.environ.get("AQOE_BASE_URL",    "http://localhost:8000"))
    p.add_argument("--aqoe-key",    default=os.environ.get("AQOE_API_KEY",     ""))
    p.add_argument("--engine",      default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    # LiveDesign
    p.add_argument("--ld-url",      default=os.environ.get("LD_BASE_URL",      "https://livedesign.example.com"))
    p.add_argument("--ld-username", default=os.environ.get("LD_USERNAME",      ""))
    p.add_argument("--ld-password", default=os.environ.get("LD_PASSWORD",      ""))
    p.add_argument("--ld-project",  required=True)
    p.add_argument("--ld-model",    required=True)
    # Benchling
    p.add_argument("--bl-url",      default=os.environ.get("BENCHLING_URL",    "https://your-company.benchling.com"))
    p.add_argument("--bl-key",      default=os.environ.get("BENCHLING_API_KEY",""))
    p.add_argument("--bl-notebook", required=True)
    p.add_argument("--bl-project",  default="")
    p.add_argument("--bl-folder",   default="")
    args = p.parse_args()

    summary = run_pipeline(
        input_csv=args.input,
        target=args.target,
        top_hits=args.top_hits,
        aqoe_url=args.aqoe_url,
        aqoe_key=args.aqoe_key,
        ld_url=args.ld_url,
        ld_username=args.ld_username,
        ld_password=args.ld_password,
        ld_project=args.ld_project,
        ld_model=args.ld_model,
        bl_url=args.bl_url,
        bl_key=args.bl_key,
        bl_notebook=args.bl_notebook,
        bl_project=args.bl_project,
        bl_folder=args.bl_folder,
        log_fn=lambda m: print(m),
        engine=args.engine,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _cli()
