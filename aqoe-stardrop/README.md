# AQOE StarDrop + ActivityBase Integration

AQOE O(1) virtual screen → Optibrium StarDrop MPO scoring → IDBS ActivityBase registration.

**For medicinal chemists and DMPK scientists** who want to automatically post AQOE top hits into
their existing ActivityBase ELN/database without manual copy-paste.

What you get:
- StarDrop MPO composite score (0–1) on every AQOE hit — dual-criteria compound prioritisation
- Auto-registration of new compounds in ActivityBase with AQOE + MPO scores as assay results
- Full CSV output with all fields for further analysis in Spotfire / JMP / Excel

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | AQOE HTTP client (injectable transport, reused across adapters) |
| `aqoe_stardrop.py` | `StarDropClient` + `enrich_with_stardrop()` |
| `aqoe_activitybase.py` | `ActivityBaseClient` with lazy Bearer-token auth |
| `run_aqoe_stardrop.py` | Combined pipeline CLI + `run_stardrop_pipeline()` function |
| `tests/test_aqoe_stardrop.py` | 34 pytest tests (no live servers required) |

## Requirements

| Dependency | Version |
|-----------|---------|
| Python | 3.8+ |
| pytest | 7.0+ (tests only) |
| Optibrium StarDrop | 7.0+ with REST Server enabled (`Port 9000` default) |
| IDBS ActivityBase | XE 11+ or E-WorkBook with REST API enabled |
| AQOE server | any version with `/api/v1/screen` endpoint |

All transport is via stdlib `urllib` — **zero third-party dependencies** for production code.

## Quick Start

```bash
# 1. Set environment variables
export AQOE_BASE_URL="http://aqoe:8000"
export AQOE_API_KEY="aqoe_live_xxx"
export STARDROP_URL="http://stardrop:9000"
export STARDROP_API_KEY="sd_key_xxx"
export AB_URL="http://activitybase:8080"
export AB_USERNAME="admin"
export AB_PASSWORD="secret"
export PYTHONIOENCODING=utf-8

# 2. Run the pipeline
python run_aqoe_stardrop.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --profile oral_drug \
    --output results.csv
```

Expected console output:
```
[pipeline] 500 candidates from candidates.csv
[pipeline] AQOE: 500 → 50 hits
[stardrop] enriched 50 hits with MPO profile 'oral_drug'
[activitybase] registered CCO → AB-042
[activitybase] registered c1ccccc1 → AB-043
...
[pipeline] ActivityBase: registered=48 skipped=2 errors=0
[pipeline] wrote 50 rows → results.csv
{
  "status": "completed",
  "total_candidates": 500,
  "aqoe_hits": 50,
  "mpo_scored": 50,
  "ab_registered": 48,
  "ab_skipped": 2,
  "ab_errors": 0,
  "output_csv": "results.csv"
}
```

## Input Example

`candidates.csv`:
```csv
SMILES,Name,MW
CCO,ethanol,46.07
c1ccccc1,benzene,78.11
CC(=O)O,acetic_acid,60.05
NC1=CC=CC=C1,aniline,93.13
OC1=CC=CC=C1,phenol,94.11
```

Accepted SMILES column names: `SMILES`, `Smiles`, `smiles`, `Structure`, `s_m_smiles`.

## Output Example

`results.csv` (first 3 rows after header):
```csv
smiles,name,aqoe_score,aqoe_rank,stardrop_mpo_score,stardrop_desirability,ab_compound_id,ab_result_id
CCO,ethanol,0.91,1,0.82,excellent,AB-042,
c1ccccc1,benzene,0.85,2,0.55,acceptable,AB-043,
CC(=O)O,acetic_acid,0.79,3,0.71,good,AB-044,
```

Column meanings:
- `aqoe_score` — AQOE O(1) binding amplitude (0–1, higher = stronger predicted binder)
- `aqoe_rank` — rank within AQOE top-hits list
- `stardrop_mpo_score` — StarDrop composite MPO score (0–1, higher = better drug-like profile)
- `stardrop_desirability` — human-readable MPO tier (see interpretation table below)
- `ab_compound_id` — ActivityBase compound ID for ELN linking (empty if registration failed)
- `ab_result_id` — not tracked per-hit in batch mode (blank by design)

## MPO Score Interpretation

| `stardrop_mpo_score` | `stardrop_desirability` | Action |
|---------------------|------------------------|--------|
| ≥ 0.80 | excellent | Prioritise for synthesis |
| 0.60 – 0.79 | good | Consider with minor optimisation |
| 0.40 – 0.59 | acceptable | Flagged for ADME review |
| < 0.40 | poor | Deprioritise; structural rework needed |

Dual-criteria selection strategy (recommended):
- **Primary triage:** `aqoe_score ≥ 0.75` (strong AQOE binder)
- **Secondary filter:** `stardrop_mpo_score ≥ 0.60` (drug-like by MPO)

## Performance (Estimate)

| Compounds in | AQOE screen | StarDrop batch | ActivityBase batch | Total | Hardware |
|-------------|-------------|---------------|-------------------|-------|---------|
| 100 | ~0.1 s | ~0.5 s | ~2 s | ~3 s | laptop |
| 1,000 | ~0.2 s | ~1 s | ~15 s | ~17 s | laptop |
| 10,000 | ~0.8 s | ~5 s | ~120 s | ~126 s | laptop |
| 100,000 | ~6 s | ~45 s | ~20 min | ~22 min | server |

All estimates assume local network (LAN) round-trips. ActivityBase batch is I/O-bound (one REST call per compound).

## Python API

```python
from run_aqoe_stardrop import run_stardrop_pipeline

summary = run_stardrop_pipeline(
    input_csv="candidates.csv",
    target="EGFR",
    top_hits=50,
    profile_id="oral_drug",
    aqoe_url="http://aqoe:8000",
    aqoe_key="aqoe_live_xxx",
    stardrop_url="http://stardrop:9000",
    stardrop_key="sd_key_xxx",
    ab_url="http://activitybase:8080",
    ab_username="admin",
    ab_password="secret",
    output_csv="results.csv",
)
print(summary["ab_registered"])  # 48
```

Inject mock transports for testing (no live servers needed):

```python
summary = run_stardrop_pipeline(
    input_csv="test_data.csv",
    _aqoe_http_fn=my_aqoe_mock,
    _stardrop_http_fn=my_sd_mock,
    _ab_http_fn=my_ab_mock,
)
```

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RuntimeError: AQOE server unreachable` | AQOE health check returns non-2xx | `curl http://aqoe:8000/health` — confirm server is up |
| `RuntimeError: No SMILES column` | CSV lacks recognised SMILES column | Rename column to `SMILES`; accepted: `SMILES`, `Smiles`, `smiles`, `Structure`, `s_m_smiles` |
| `RuntimeError: StarDrop profile 'X' not found` | Profile ID typo or profile not published | `python -c "from aqoe_stardrop import StarDropClient; print(StarDropClient().list_profiles())"` |
| `RuntimeError: ActivityBase login failed: HTTP 401` | Wrong username/password | Check `AB_USERNAME` / `AB_PASSWORD` env vars; confirm REST API enabled in ActivityBase admin |
| `RuntimeError: ActivityBase login failed: HTTP 403` | User lacks API access role | ActivityBase admin → assign "REST API User" role |
| `ab_registered=0, ab_errors=N` | All compounds fail registration | Check AB server logs; common cause: SMILES too long (>400 chars) or ActivityBase license limit |
| `stardrop_mpo_score` missing for some hits | SMILES not parseable by StarDrop | Check StarDrop server logs; replace exotic atom types; hits without score keep original fields |

## Running Tests

```bash
cd D:\A.B.S.O.L.U.T.E
PYTHONIOENCODING=utf-8 python -m pytest aqoe-stardrop/tests/test_aqoe_stardrop.py -v
# Expected: 34 passed in ~2 s
```
