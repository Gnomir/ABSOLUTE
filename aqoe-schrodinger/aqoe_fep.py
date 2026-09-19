"""
AQOE FEP+ pipeline for Schrödinger Suite.

Combines AQOE O(1) pre-screening with Schrödinger FEP+ (Free Energy
Perturbation) to rank drug candidates by predicted binding ΔΔG.

Workflow:
  1. AQOE screens all candidates — O(1), sub-second per compound
  2. Build star-topology FEP map (reference ligand → each AQOE hit)
  3. Submit FEP+ job via Maestro HTTP Service
  4. Poll until completed; retrieve ΔΔG for each perturbation edge
  5. Sort by ΔΔG ascending (most negative = best predicted binder)
  6. Write ranked CSV

Interpretation of ΔΔG values:
  ΔΔG < −1.0 kcal/mol  → strong predicted gain over reference (high priority)
  −1.0 ≤ ΔΔG < 0       → modest improvement (worth further study)
  0 ≤ ΔΔG < 1.0        → similar binding to reference
  ΔΔG ≥ 1.0 kcal/mol   → weaker than reference (de-prioritise)
"""
from __future__ import annotations

import csv
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import AqoeHttpClient, HttpFunc
from aqoe_maestro import MaestroClient

# ── SMILES column detection (same priority as other AQOE adapters) ─────────────

_SMILES_COLS = ("SMILES", "Smiles", "smiles", "Structure", "s_m_smiles")


def _find_smiles_col(fieldnames: List[str]) -> Optional[str]:
    for col in _SMILES_COLS:
        if col in fieldnames:
            return col
    return None


# ── FEP data models ────────────────────────────────────────────────────────────


@dataclass
class FepPerturbation:
    """A directed edge in the FEP perturbation map (reference → mutant)."""

    from_smiles: str
    to_smiles: str
    edge_name: str
    ddg_kcal: Optional[float] = None
    ddg_err: Optional[float] = None
    convergence: str = "unknown"


@dataclass
class FepMap:
    """Star-topology FEP map: one reference ligand → N perturbation edges."""

    reference_smiles: str
    reference_name: str = "ref"
    target: str = "unknown"
    perturbations: List[FepPerturbation] = field(default_factory=list)


# ── Map construction ───────────────────────────────────────────────────────────


def build_fep_map(
    reference_smiles: str,
    candidate_smiles: List[str],
    reference_name: str = "ref",
    target: str = "unknown",
    max_edges: int = 20,
) -> FepMap:
    """
    Build a star-topology FEP map.

    All edges run from the reference ligand to each candidate.
    Star topology is FEP+ best practice when a known active ligand is available.

    Args:
        reference_smiles:  Known active (ΔΔG = 0 by definition)
        candidate_smiles:  List of SMILES to perturb to
        max_edges:         Cap on total edges (controls FEP+ compute cost)
    """
    fmap = FepMap(
        reference_smiles=reference_smiles,
        reference_name=reference_name,
        target=target,
    )
    for i, smi in enumerate(candidate_smiles[:max_edges]):
        fmap.perturbations.append(
            FepPerturbation(
                from_smiles=reference_smiles,
                to_smiles=smi,
                edge_name=f"{reference_name}_to_cpd{i + 1:03d}",
            )
        )
    return fmap


def fep_map_to_payload(fmap: FepMap) -> Dict[str, Any]:
    """Serialise FepMap for the Maestro REST API."""
    return {
        "reference_smiles": fmap.reference_smiles,
        "reference_name": fmap.reference_name,
        "target": fmap.target,
        "perturbations": [
            {
                "from_smiles": p.from_smiles,
                "to_smiles": p.to_smiles,
                "edge_name": p.edge_name,
            }
            for p in fmap.perturbations
        ],
    }


# ── Results parsing ────────────────────────────────────────────────────────────


def parse_fep_results(
    raw_results: List[Dict[str, Any]],
    fmap: FepMap,
) -> List[Dict[str, Any]]:
    """
    Merge Maestro FEP+ results back into the perturbation map.

    Returns list of result dicts sorted ΔΔG ascending (best first).
    Edges with missing ΔΔG (failed/incomplete) are placed last.
    """
    by_edge: Dict[str, Dict] = {r.get("edge_name", ""): r for r in raw_results}

    rows: List[Dict[str, Any]] = []
    for p in fmap.perturbations:
        r = by_edge.get(p.edge_name, {})
        ddg = r.get("ddg_kcal")
        rows.append(
            {
                "edge_name": p.edge_name,
                "reference_smiles": p.from_smiles,
                "candidate_smiles": p.to_smiles,
                "ddg_kcal": ddg,
                "ddg_err": r.get("ddg_err"),
                "convergence": r.get("convergence", "unknown"),
                "status": "ok" if ddg is not None else "failed",
            }
        )

    rows.sort(
        key=lambda row: (0, row["ddg_kcal"])
        if row["ddg_kcal"] is not None
        else (1, 0.0)
    )
    return rows


# ── Full pipeline ──────────────────────────────────────────────────────────────


def run_aqoe_fep_pipeline(
    candidates_csv: str,
    reference_smiles: str,
    target: str = "unknown",
    top_hits: int = 10,
    max_fep_edges: int = 20,
    aqoe_url: str = "http://localhost:8000",
    aqoe_key: str = "",
    maestro_url: str = "http://localhost:52999",
    maestro_token: str = "",
    output_csv: str = "fep_results.csv",
    job_name: str = "aqoe_fep",
    poll_timeout_s: float = 3600.0,
    log_fn=None,
    _aqoe_http_fn: Optional[HttpFunc] = None,
    _maestro_http_fn: Optional[HttpFunc] = None,
    engine: str = "",
) -> Dict[str, Any]:
    """
    Run the full AQOE → FEP+ pipeline end-to-end.

    All HTTP calls accept injectable *_http_fn kwargs — the entire pipeline
    runs in tests without a live AQOE server or Maestro license.

    Returns:
        Summary dict:
            status, job_id, total_candidates, aqoe_hits,
            fep_edges, completed_edges, best_ddg_kcal,
            best_candidate_smiles, output_csv
    """
    if log_fn is None:
        log_fn = lambda msg: print(msg, file=sys.stderr)

    # Step 1 — load CSV
    with open(candidates_csv, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)

    if not rows:
        return {"status": "no_input", "total_candidates": 0}

    smiles_col = _find_smiles_col(list(rows[0].keys()))
    if smiles_col is None:
        raise RuntimeError(
            f"No SMILES column found in {candidates_csv}. "
            f"Expected one of: {_SMILES_COLS}"
        )

    candidate_smiles = [
        r[smiles_col].strip() for r in rows if r.get(smiles_col, "").strip()
    ]
    log_fn(f"[aqoe_fep] {len(candidate_smiles)} candidates loaded from {candidates_csv}")

    # Step 2 — AQOE pre-screen
    aqoe = AqoeHttpClient(base_url=aqoe_url, api_key=aqoe_key, http_fn=_aqoe_http_fn, engine=engine)
    if not aqoe.health():
        raise RuntimeError(f"AQOE server unreachable at {aqoe_url}")

    screen = aqoe.screen(candidate_smiles, target=target, top_hits=top_hits)
    hits = screen.get("hits", [])
    log_fn(f"[aqoe_fep] AQOE screened {len(candidate_smiles)} → {len(hits)} hits")

    hit_smiles = [h["smiles"] for h in hits if h.get("smiles")][:max_fep_edges]
    if not hit_smiles:
        return {
            "status": "no_hits",
            "total_candidates": len(candidate_smiles),
            "aqoe_hits": 0,
            "fep_edges": 0,
        }

    # Step 3 — build FEP map
    fmap = build_fep_map(
        reference_smiles=reference_smiles,
        candidate_smiles=hit_smiles,
        target=target,
        max_edges=max_fep_edges,
    )
    log_fn(
        f"[aqoe_fep] FEP map: {len(fmap.perturbations)} edges "
        "(star topology, reference → each AQOE hit)"
    )

    # Step 4 — submit FEP+ job
    maestro = MaestroClient(
        base_url=maestro_url, auth_token=maestro_token, http_fn=_maestro_http_fn
    )
    payload = fep_map_to_payload(fmap)
    job_id = maestro.submit_fep_job(payload, job_name=job_name)
    log_fn(f"[aqoe_fep] FEP+ job submitted: {job_id}")

    # Step 5 — poll
    final_status = maestro.poll_job(job_id, timeout_s=poll_timeout_s, log_fn=log_fn)
    log_fn(f"[aqoe_fep] FEP+ job {job_id} finished: {final_status}")

    if final_status != "completed":
        return {
            "status": final_status,
            "job_id": job_id,
            "total_candidates": len(candidate_smiles),
            "aqoe_hits": len(hits),
            "fep_edges": len(fmap.perturbations),
        }

    # Step 6 — get results
    raw = maestro.get_results(job_id)
    ranked = parse_fep_results(raw, fmap)

    # Step 7 — write CSV
    _write_fep_csv(ranked, output_csv)
    log_fn(f"[aqoe_fep] wrote {len(ranked)} results → {output_csv}")

    completed = [r for r in ranked if r["status"] == "ok"]
    best = completed[0] if completed else None

    return {
        "status": "completed",
        "job_id": job_id,
        "total_candidates": len(candidate_smiles),
        "aqoe_hits": len(hits),
        "fep_edges": len(fmap.perturbations),
        "completed_edges": len(completed),
        "best_ddg_kcal": best["ddg_kcal"] if best else None,
        "best_candidate_smiles": best["candidate_smiles"] if best else None,
        "output_csv": output_csv,
    }


def _write_fep_csv(ranked: List[Dict[str, Any]], output_csv: str) -> None:
    _FIELDS = [
        "rank", "edge_name", "candidate_smiles", "ddg_kcal", "ddg_err",
        "convergence", "status", "reference_smiles",
    ]
    with open(output_csv, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for rank, row in enumerate(ranked, 1):
            out = dict(row)
            out["rank"] = rank
            writer.writerow(out)


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse
    p = argparse.ArgumentParser(description="AQOE → FEP+ pipeline")
    p.add_argument("--candidates-csv",    required=True)
    p.add_argument("--reference-smiles",  required=True)
    p.add_argument("--target",            default="unknown")
    p.add_argument("--top-hits",          type=int, default=10)
    p.add_argument("--max-fep-edges",     type=int, default=20)
    p.add_argument("--aqoe-url",          default=os.environ.get("AQOE_BASE_URL", "http://localhost:8000"))
    p.add_argument("--aqoe-key",          default=os.environ.get("AQOE_API_KEY", ""))
    p.add_argument("--engine",            default=os.environ.get("AQOE_ENGINE", ""),
                   choices=["", "auto", "rust_native", "wasm", "wasm_unlimited"],
                   help="Force a specific compute engine (default: auto/Poincaré-disk routing)")
    p.add_argument("--maestro-url",       default=os.environ.get("MAESTRO_URL", "http://localhost:52999"))
    p.add_argument("--maestro-token",     default=os.environ.get("MAESTRO_API_TOKEN", ""))
    p.add_argument("--output-csv",        default="fep_results.csv")
    p.add_argument("--job-name",          default="aqoe_fep")
    p.add_argument("--poll-timeout",      type=float, default=3600.0)
    args = p.parse_args()

    summary = run_aqoe_fep_pipeline(
        candidates_csv=args.candidates_csv,
        reference_smiles=args.reference_smiles,
        target=args.target,
        top_hits=args.top_hits,
        max_fep_edges=args.max_fep_edges,
        aqoe_url=args.aqoe_url,
        aqoe_key=args.aqoe_key,
        engine=args.engine,
        maestro_url=args.maestro_url,
        maestro_token=args.maestro_token,
        output_csv=args.output_csv,
        job_name=args.job_name,
        poll_timeout_s=args.poll_timeout,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _cli()
