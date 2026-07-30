# AQOE CDD Vault Integration

AQOE O(1) virtual screen → CDD Vault compound registration + run data.

**For medicinal chemists** using Collaborative Drug Discovery (CDD) Vault as their compound registry
and assay data platform. AQOE top hits are registered as molecules in CDD Vault and binding scores
are uploaded as run data — ready for dose-response follow-up in the same platform.

**Typical savings:** 2–3 hours of manual compound entry and data upload per campaign replaced by
a single pipeline run under 1 minute.

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| CDD Vault | cloud (app.collaborativedrug.com) or on-prem 2022+ with REST API enabled |
| AQOE server | any (with `/api/v1/screen`) |

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | AQOE HTTP transport (injectable, zero deps) |
| `aqoe_cdd.py` | `CddVaultClient` REST client |
| `run_aqoe_cdd.py` | Combined pipeline CLI + `run_cdd_pipeline()` |
| `tests/test_aqoe_cdd.py` | 21 pytest tests (no live servers) |

## Quick Start

```bash
export AQOE_BASE_URL="http://aqoe:8000"
export AQOE_API_KEY="aqoe_live_xxx"
export CDD_URL="https://app.collaborativedrug.com"
export CDD_API_TOKEN="your_cdd_token_here"
export CDD_VAULT_ID="12345"
export PYTHONIOENCODING=utf-8

python run_aqoe_cdd.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --protocol-id 987 \
    --vault-id 12345 \
    --output results.csv
```

Expected console output:
```
[pipeline] 500 candidates from candidates.csv
[pipeline] AQOE: 500 → 50 hits
[cdd] registered CCO → MOL-10042
[cdd] registered c1ccccc1 → MOL-10043
[cdd] CCO already registered as MOL-00211
...
[pipeline] CDD: registered=48 skipped=2 errors=0
[pipeline] wrote 50 rows → results.csv
{
  "status": "completed",
  "total_candidates": 500,
  "aqoe_hits": 50,
  "cdd_registered": 48,
  "cdd_skipped": 2,
  "cdd_errors": 0,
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
smiles,name,aqoe_score,aqoe_rank,cdd_molecule_id,cdd_run_id
CCO,ethanol,0.91,1,MOL-10042,RUN-4521
c1ccccc1,benzene,0.85,2,MOL-10043,RUN-4522
CC(=O)O,acetic_acid,0.79,3,MOL-00211,RUN-4523
```

`cdd_molecule_id` — CDD Vault internal molecule ID; use in CDD search to pull up structure page.
`cdd_run_id` — ID of the run data record; links to protocol result for dose-response follow-up.

## Performance (Estimate)

| Compounds in | AQOE screen | CDD registration | Total | Hardware |
|-------------|-------------|-----------------|-------|---------|
| 100 | ~0.1 s | ~3 s | ~4 s | laptop |
| 1,000 | ~0.2 s | ~25 s | ~26 s | laptop |
| 10,000 | ~0.8 s | ~4 min | ~5 min | server |

CDD Vault registration is sequential per-compound (one POST per molecule). For large libraries,
consider pre-filtering with AQOE to ≤100 hits before registration.

## AQOE Score → CDD Priority Interpretation

| `aqoe_score` | Meaning | CDD follow-up action |
|-------------|---------|---------------------|
| ≥ 0.80 | Strong predicted binder | Register + immediate dose-response assay |
| 0.60 – 0.79 | Good predicted binder | Register + single-point confirmation |
| 0.40 – 0.59 | Moderate binder | Register for structural optimisation |
| < 0.40 | Weak binder | Do not register — deprioritise |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RuntimeError: AQOE server unreachable` | AQOE health non-2xx | `curl http://aqoe:8000/health` |
| `RuntimeError: No SMILES column` | CSV missing SMILES column | Rename to `SMILES` |
| `RuntimeError: CDD molecule registration failed: HTTP 401` | Invalid CDD API token | Check `CDD_API_TOKEN` in CDD Vault → Account → API Token |
| `RuntimeError: CDD molecule registration failed: HTTP 403` | Vault ID wrong or no write access | Verify `CDD_VAULT_ID`; ensure token has write permissions |
| `cdd_errors=N` | Some registrations failed | Check CDD logs; common: SMILES contains unsupported stereo or salts |
| `cdd_skipped=N` | Already registered | Normal — molecules already in vault; run data still posted |

## Running Tests

```bash
cd E:\A.B.S.O.L.U.T.E
PYTHONIOENCODING=utf-8 python -m pytest aqoe-cdd/tests/test_aqoe_cdd.py -v
# Expected: 21 passed
```
