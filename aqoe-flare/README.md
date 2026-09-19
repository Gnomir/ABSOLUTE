# AQOE Cresset Flare Integration

AQOE O(1) virtual screen → Cresset Flare docking preparation pipeline.

**For computational chemists** using Cresset Flare for structure-based design and docking.
AQOE top hits are loaded into a Flare project as a ligand set — ready for LeadFinder docking,
electrostatic potential mapping, and FEP calculations without manual SMILES import.

**Typical savings:** Manual ligand preparation and import into Flare projects that takes 30–60 min
per campaign is automated in under 30 seconds.

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| Cresset Flare HTTP service | 5.0+ with HTTP API enabled |
| AQOE server | any (with `/api/v1/screen`) |

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | AQOE HTTP transport (injectable, zero deps) |
| `aqoe_flare.py` | `FlareClient` REST client |
| `run_aqoe_flare.py` | Combined pipeline CLI + `run_flare_pipeline()` |
| `tests/test_aqoe_flare.py` | 23 pytest tests (no live servers) |

## Quick Start

```bash
export AQOE_BASE_URL="http://aqoe:8000"
export AQOE_API_KEY="aqoe_live_xxx"
export FLARE_URL="http://flare:8300"
export FLARE_API_KEY="flare_key_xxx"
export PYTHONIOENCODING=utf-8

python run_aqoe_flare.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --project-name AQOE_EGFR_Q2_2026 \
    --output results.csv
```

Expected console output:
```
[pipeline] 500 candidates from candidates.csv
[pipeline] AQOE: 500 → 50 hits
[flare] project=PROJ-042 added=50 ligands
[pipeline] Flare: project=PROJ-042 added=50 errors=0
[pipeline] wrote 50 rows → results.csv
{
  "status": "completed",
  "total_candidates": 500,
  "aqoe_hits": 50,
  "flare_added": 50,
  "flare_errors": 0,
  "flare_project_id": "PROJ-042",
  "output_csv": "results.csv"
}
```

## Input Example

```csv
SMILES,Name,MW
CCO,ethanol,46.07
c1ccccc1,benzene,78.11
CC(=O)O,acetic_acid,60.05
```

## Output Example

`results.csv`:
```csv
smiles,name,aqoe_score,aqoe_rank,flare_ligand_id,flare_project_id
CCO,ethanol,0.91,1,LIG-001,PROJ-042
c1ccccc1,benzene,0.85,2,LIG-002,PROJ-042
CC(=O)O,acetic_acid,0.79,3,LIG-003,PROJ-042
```

`flare_ligand_id` — ligand ID in the Flare project; use to reference results after docking.
`flare_project_id` — Flare project ID; open in Flare GUI to run LeadFinder docking.

## Performance (Estimate)

| Compounds in | AQOE screen | Flare ligand load | Total | Hardware |
|-------------|-------------|------------------|-------|---------|
| 100 | ~0.1 s | ~0.5 s | ~1 s | laptop |
| 1,000 | ~0.2 s | ~1.5 s | ~2 s | laptop |
| 10,000 | ~0.8 s | ~8 s | ~9 s | server |

Flare `add_ligands` is a single batch POST regardless of compound count — ligand loading is fast.
The bottleneck is AQOE scoring and Flare 3D conformer generation (done internally by Flare).

## AQOE Score → Docking Priority Interpretation

| `aqoe_score` | Meaning | Flare docking action |
|-------------|---------|---------------------|
| ≥ 0.80 | Strong predicted binder | Run full LeadFinder docking + FEP |
| 0.60 – 0.79 | Good predicted binder | Run LeadFinder docking only |
| 0.40 – 0.59 | Moderate binder | Run fast docking (exhaustiveness=4) |
| < 0.40 | Weak binder | Exclude from docking |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RuntimeError: AQOE server unreachable` | AQOE health non-2xx | `curl http://aqoe:8000/health` |
| `RuntimeError: No SMILES column` | CSV missing SMILES column | Rename to `SMILES` |
| `RuntimeError: Flare project load failed: HTTP 401` | Invalid API key | Check `FLARE_API_KEY` in Flare settings |
| `RuntimeError: Flare project load failed: HTTP 404` | HTTP service not enabled | Flare → Tools → Python Console → enable HTTP service |
| `RuntimeError: Flare add ligands failed: HTTP 400` | SMILES rejected | Validate SMILES before pipeline; Flare requires valid InChI-convertible structures |
| `flare_errors=N` in summary | Some ligands failed 3D conversion | Check Flare logs; common: unusual valence, metal atoms, or disconnected fragments |

## Running Tests

```bash
cd D:\A.B.S.O.L.U.T.E
PYTHONIOENCODING=utf-8 python -m pytest aqoe-flare/tests/test_aqoe_flare.py -v
# Expected: 23 passed
```
