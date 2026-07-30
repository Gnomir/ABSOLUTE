# AQOE Dotmatics Studies Integration

AQOE O(1) virtual screen → Dotmatics Studies compound registration + assay data.

**For medicinal chemists** using Dotmatics Studies as their compound registry and ELN.
AQOE top hits are registered automatically in Studies and AQOE binding scores are posted
as assay results — no manual copy-paste from spreadsheets.

**Typical savings:** 1–2 hours of manual data entry per campaign replaced by a 30-second pipeline run.

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| Dotmatics Studies | 3.5+ with REST API module enabled |
| AQOE server | any (with `/api/v1/screen`) |

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | AQOE HTTP transport (injectable, zero deps) |
| `aqoe_dotmatics.py` | `DotmaticsClient` REST client |
| `run_aqoe_dotmatics.py` | Combined pipeline CLI + `run_dotmatics_pipeline()` |
| `tests/test_aqoe_dotmatics.py` | 22 pytest tests (no live servers) |

## Quick Start

```bash
export AQOE_BASE_URL="http://aqoe:8000"
export AQOE_API_KEY="aqoe_live_xxx"
export DOTMATICS_URL="http://studies:8090"
export DOTMATICS_API_KEY="dtx_key_xxx"
export PYTHONIOENCODING=utf-8

python run_aqoe_dotmatics.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --assay AQOE_Virtual_Screen \
    --output results.csv
```

Expected console output:
```
[pipeline] 500 candidates from candidates.csv
[pipeline] AQOE: 500 → 50 hits
[dotmatics] registered CCO → DTX-042
[dotmatics] registered c1ccccc1 → DTX-043
[dotmatics] CC(=O)O already registered as DTX-011
...
[pipeline] Dotmatics: registered=48 skipped=2 errors=0
[pipeline] wrote 50 rows → results.csv
{
  "status": "completed",
  "total_candidates": 500,
  "aqoe_hits": 50,
  "dtx_registered": 48,
  "dtx_skipped": 2,
  "dtx_errors": 0,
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
smiles,name,aqoe_score,aqoe_rank,studies_compound_id,studies_result_id
CCO,ethanol,0.91,1,DTX-042,
c1ccccc1,benzene,0.85,2,DTX-043,
CC(=O)O,acetic_acid,0.79,3,DTX-044,
```

## Performance (Estimate)

| Compounds in | AQOE screen | Dotmatics batch | Total | Hardware |
|-------------|-------------|----------------|-------|---------|
| 100 | ~0.1 s | ~2 s | ~3 s | laptop |
| 1,000 | ~0.2 s | ~15 s | ~16 s | laptop |
| 10,000 | ~0.8 s | ~120 s | ~122 s | server |

## Studies Assay Score Interpretation

| `aqoe_score` | Meaning | Action |
|-------------|---------|--------|
| ≥ 0.80 | Strong predicted binder | Prioritise for synthesis |
| 0.60 – 0.79 | Good predicted binder | Evaluate with ADME data |
| 0.40 – 0.59 | Moderate binder | Structural optimisation recommended |
| < 0.40 | Weak binder | Deprioritise |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RuntimeError: AQOE server unreachable` | AQOE health non-2xx | `curl http://aqoe:8000/health` |
| `RuntimeError: No SMILES column` | CSV missing SMILES column | Rename to `SMILES` |
| `RuntimeError: Dotmatics compound registration failed: HTTP 401` | Invalid API key | Check `DOTMATICS_API_KEY` |
| `RuntimeError: Dotmatics compound registration failed: HTTP 403` | REST API module not licensed | Dotmatics admin → enable REST API module |
| `dtx_errors=N` with compound-specific failures | SMILES rejected by Studies | Check Studies logs; common: stereo not handled, SMILES > 300 chars |

## Running Tests

```bash
cd E:\A.B.S.O.L.U.T.E
PYTHONIOENCODING=utf-8 python -m pytest aqoe-dotmatics/tests/test_aqoe_dotmatics.py -v
# Expected: 22 passed
```
