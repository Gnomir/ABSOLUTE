# AQOE Genedata Screener Integration

AQOE O(1) virtual screen → Genedata Screener experiment upload.

**For HTS scientists** using Genedata Screener as the central platform for screening data.
AQOE top hits are uploaded as a virtual screening experiment in Screener, enabling
direct side-by-side comparison with wet-lab dose-response results.

**Typical savings:** Manual plate-map / compound registration that takes 45 min is automated in under 1 min.

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| Genedata Screener | 17.0+ with REST interface enabled |
| AQOE server | any (with `/api/v1/screen`) |

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | AQOE HTTP transport (injectable, zero deps) |
| `aqoe_genedata.py` | `GenedataClient` REST client |
| `run_aqoe_genedata.py` | Combined pipeline CLI + `run_genedata_pipeline()` |
| `tests/test_aqoe_genedata.py` | 22 pytest tests (no live servers) |

## Quick Start

```bash
export AQOE_BASE_URL="http://aqoe:8000"
export AQOE_API_KEY="aqoe_live_xxx"
export GENEDATA_URL="http://screener:8100"
export GENEDATA_API_KEY="gd_key_xxx"
export PYTHONIOENCODING=utf-8

python run_aqoe_genedata.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --experiment-name "AQOE_EGFR_2026_Q2" \
    --output results.csv
```

Expected console output:
```
[pipeline] 500 candidates from candidates.csv
[pipeline] AQOE: 500 → 50 hits
[genedata] created experiment EXP-042
[genedata] uploaded=50 failed=0
[pipeline] Genedata: experiment=EXP-042 uploaded=50 errors=0
[pipeline] wrote 50 rows → results.csv
{
  "status": "completed",
  "total_candidates": 500,
  "aqoe_hits": 50,
  "screener_experiment_id": "EXP-042",
  "uploaded": 50,
  "failed": 0,
  "errors": 0,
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

```csv
smiles,name,aqoe_score,aqoe_rank,screener_experiment_id
CCO,ethanol,0.91,1,EXP-042
c1ccccc1,benzene,0.85,2,EXP-042
CC(=O)O,acetic_acid,0.79,3,EXP-042
```

All hits share the same `screener_experiment_id` — link this to the Screener UI to view results.

## Performance (Estimate)

| Compounds in | AQOE screen | Screener upload | Total | Hardware |
|-------------|-------------|----------------|-------|---------|
| 100 | ~0.1 s | ~0.5 s | ~1 s | laptop |
| 1,000 | ~0.2 s | ~1 s | ~2 s | laptop |
| 10,000 | ~0.8 s | ~3 s | ~4 s | server |
| 100,000 | ~6 s | ~20 s | ~27 s | server |

Genedata batch upload is a single POST per call (not per compound) — much faster than ActivityBase/Dotmatics.

## Inhibition / Score Interpretation

| `aqoe_score` | Screener inhibition equivalent | Action |
|-------------|-------------------------------|--------|
| ≥ 0.80 | ~80–100% inhibition predicted | Confirm with dose-response |
| 0.60 – 0.79 | ~50–80% inhibition predicted | Confirm in single-point assay |
| 0.40 – 0.59 | ~30–50% inhibition predicted | Low priority |
| < 0.40 | < 30% predicted | Deprioritise |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RuntimeError: AQOE server unreachable` | AQOE health non-2xx | `curl http://aqoe:8000/health` |
| `RuntimeError: No SMILES column` | CSV missing SMILES column | Rename to `SMILES` |
| `RuntimeError: Genedata experiment creation failed: HTTP 401` | Invalid API key | Check `GENEDATA_API_KEY` |
| `RuntimeError: Genedata experiment creation failed: HTTP 403` | REST interface disabled | Screener admin → Settings → REST API → enable |
| `uploaded=0, errors=1` | Compound upload rejected | Check Screener logs; ensure SMILES are valid |

## Running Tests

```bash
cd D:\A.B.S.O.L.U.T.E
PYTHONIOENCODING=utf-8 python -m pytest aqoe-genedata/tests/test_aqoe_genedata.py -v
# Expected: 22 passed
```
