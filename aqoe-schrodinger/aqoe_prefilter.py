"""
AQOE pre-filter for Schrödinger Glide docking workflows.

Reads a multi-compound SDF file, screens via AQOE, and writes a filtered SDF
containing only hits above the score threshold — drastically reducing the number
of compounds sent to expensive Glide SP/XP docking.

Usage (called by $SCHRODINGER/run python3):
    $SCHRODINGER/run python3 aqoe_prefilter.py \\
        --input library.sdf \\
        --output filtered.sdf \\
        --target EGFR \\
        --top-hits 500 \\
        --base-url http://aqoe:8000 \\
        --api-key aqoe_live_xxx

The script adds AQOE properties to each surviving structure:
    AQOE_Score, AQOE_Rank, AQOE_Target, AQOE_Filtered (= 1)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import AqoeHttpClient, HttpFunc, default_http

# ── minimal SDF parser / writer (no RDKit dependency) ────────────────────────

def _parse_sdf(path: str) -> List[Dict[str, Any]]:
    """Parse SDF into list of {molblock: str, props: {name: value}}."""
    records: List[Dict[str, Any]] = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        content = fh.read()
    for chunk in content.split("$$$$"):
        chunk = chunk.strip()
        if not chunk:
            continue
        lines = chunk.splitlines()
        # Extract title (first line) and props after M  END
        molblock_lines, prop_lines = [], []
        in_props = False
        for line in lines:
            if line.startswith("M  END"):
                molblock_lines.append(line)
                in_props = True
            elif in_props:
                prop_lines.append(line)
            else:
                molblock_lines.append(line)
        molblock = "\n".join(molblock_lines)
        props: Dict[str, str] = {}
        i = 0
        while i < len(prop_lines):
            if prop_lines[i].startswith(">") and "<" in prop_lines[i]:
                name = prop_lines[i].split("<")[1].split(">")[0]
                val_lines = []
                i += 1
                while i < len(prop_lines) and prop_lines[i] != "":
                    val_lines.append(prop_lines[i])
                    i += 1
                props[name] = "\n".join(val_lines)
            else:
                i += 1
        records.append({"molblock": molblock, "props": props})
    return records


def _extract_smiles_from_record(record: Dict[str, Any]) -> str:
    """Return SMILES if present in SDF properties, else empty string."""
    props = record["props"]
    for key in ("SMILES", "Smiles", "smiles", "AQOE_SMILES"):
        if key in props:
            return props[key].strip()
    # Fallback: title line of molblock
    lines = record["molblock"].splitlines()
    title = lines[0].strip() if lines else ""
    # Heuristic: if title looks like SMILES (contains ring/bond chars), use it
    if any(c in title for c in ("=", "#", "(", ")", "[", "]")):
        return title
    return ""


def _write_sdf(records: List[Dict[str, Any]], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(rec["molblock"])
            fh.write("\n")
            for name, value in rec["props"].items():
                fh.write(f">  <{name}>\n{value}\n\n")
            fh.write("$$$$\n")


# ── core logic ────────────────────────────────────────────────────────────────

def run_prefilter(
    input_path: str,
    output_path: str,
    target: str = "unknown",
    top_hits: int = 500,
    batch_size: int = 200,
    base_url: str = "http://localhost:8000",
    api_key: str = "",
    http_fn: Optional[HttpFunc] = None,
    log_fn=None,
    engine: str = "",
) -> Tuple[int, int]:
    """
    Screen SDF compounds through AQOE, write filtered SDF.
    Returns (total_input, hits_written).
    """
    if log_fn is None:
        log_fn = lambda msg: print(msg, file=sys.stderr)

    records = _parse_sdf(input_path)
    total = len(records)
    log_fn(f"[aqoe_prefilter] loaded {total} structures from {input_path}")

    client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn, engine=engine)
    if not client.health():
        raise RuntimeError(f"AQOE server unreachable at {base_url}")

    # Map SMILES → record index (for score annotation)
    smiles_list: List[str] = []
    for rec in records:
        smi = _extract_smiles_from_record(rec)
        smiles_list.append(smi)

    # Screen in batches, collect hit SMILES with scores
    hits_map: Dict[str, Dict[str, Any]] = {}
    valid_smiles = [(i, s) for i, s in enumerate(smiles_list) if s]
    log_fn(f"[aqoe_prefilter] {len(valid_smiles)}/{total} have extractable SMILES")

    indices = [i for i, _ in valid_smiles]
    smi_only = [s for _, s in valid_smiles]

    for start in range(0, len(smi_only), batch_size):
        batch_smi = smi_only[start : start + batch_size]
        batch_idx = indices[start : start + batch_size]
        end = min(start + batch_size, len(smi_only))
        log_fn(f"[aqoe_prefilter] batch {start+1}–{end} / {len(smi_only)}")

        try:
            result = client.screen(batch_smi, target=target, top_hits=len(batch_smi))
        except RuntimeError as exc:
            log_fn(f"[aqoe_prefilter] WARNING: batch failed: {exc}")
            continue

        hits = result.get("hits") or result.get("results") or []
        # Build SMILES → hit map; also support positional index fallback
        batch_hits_by_pos: Dict[int, Dict] = {}
        for pos, hit in enumerate(hits):
            hit_smi = hit.get("smiles") or ""
            if hit_smi:
                hits_map[hit_smi] = hit
            batch_hits_by_pos[pos] = hit

        for pos, (orig_idx, orig_smi) in enumerate(zip(batch_idx, batch_smi)):
            if orig_smi not in hits_map and pos in batch_hits_by_pos:
                hits_map[orig_smi] = batch_hits_by_pos[pos]

    # 2026-08-22 fix: "score" and "compound" were never real
    # /pharma/screen-smiles hit fields (api/routes/pharma.py's ScreenHit) --
    # AQOE_Score was always "" for every real hit, so _score() below always
    # returned 0.0 (via the ValueError catch), making the sort a no-op:
    # this script's entire stated purpose ("drastically reducing the number
    # of compounds sent to expensive Glide SP/XP docking") was silently
    # defeated -- it sent the first N compounds in arrival order to
    # expensive docking, not the actual top-scoring N. candidate_score is
    # the real, always-present, bounded [0,1] composite ranking field.
    filtered: List[Dict[str, Any]] = []
    for i, (rec, smi) in enumerate(zip(records, smiles_list)):
        hit = hits_map.get(smi)
        if hit is not None:
            rec["props"]["AQOE_Score"]    = str(hit.get("candidate_score", ""))
            rec["props"]["AQOE_Rank"]     = str(hit.get("rank", ""))
            rec["props"]["AQOE_Target"]   = target
            rec["props"]["AQOE_Filtered"] = "1"
            filtered.append(rec)

    # Sort by score descending and honour top_hits
    def _score(r: Dict) -> float:
        try:
            return float(r["props"].get("AQOE_Score", 0) or 0)
        except ValueError:
            return 0.0

    filtered.sort(key=_score, reverse=True)
    filtered = filtered[:top_hits]

    _write_sdf(filtered, output_path)
    log_fn(f"[aqoe_prefilter] wrote {len(filtered)} / {total} structures → {output_path}")
    return total, len(filtered)


# ── CLI ───────────────────────────────────────────────────────────────────────

def _cli() -> None:
    parser = argparse.ArgumentParser(
        description="AQOE pre-filter for Schrödinger Glide workflows"
    )
    parser.add_argument("--input",      required=True, help="Input SDF file")
    parser.add_argument("--output",     required=True, help="Output filtered SDF file")
    parser.add_argument("--target",     default="unknown", help="Target protein")
    parser.add_argument("--top-hits",   type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=200)
    parser.add_argument("--base-url",   default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--api-key",    default=os.environ.get("AQOE_API_KEY", ""))
    parser.add_argument("--engine",     default=os.environ.get("AQOE_ENGINE", ""),
                        choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                        help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    args = parser.parse_args()

    total, hits = run_prefilter(
        input_path=args.input,
        output_path=args.output,
        target=args.target,
        top_hits=args.top_hits,
        batch_size=args.batch_size,
        base_url=args.base_url,
        api_key=args.api_key,
        engine=args.engine,
    )
    reduction = 100.0 * (total - hits) / total if total else 0
    print(f"[aqoe_prefilter] {hits}/{total} passed ({reduction:.1f}% reduction)", file=sys.stderr)


if __name__ == "__main__":
    _cli()
