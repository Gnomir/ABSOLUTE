# AQOE Scilligence ELN Integration

AQOE O(1) virtual screen → Scilligence ELN compound registration + notebook entries.

**For chemists** using Scilligence ELN as their electronic lab notebook and compound tracking system.
AQOE top hits are registered as compounds in Scilligence and ELN entries are created automatically —
with AQOE binding scores linked as assay results directly in the notebook.

**Typical savings:** 45–90 minutes of manual ELN entry per virtual screening campaign reduced to
under 2 minutes.

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| Scilligence ELN | 6.0+ with REST API enabled |
| AQOE server | any (with `/api/v1/screen`) |

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | AQOE HTTP transport (injectable, zero deps) |
| `aqoe_scilligence.py` | `ScilligenceClient` REST client |
| `run_aqoe_scilligence.py` | Combined pipeline CLI + `run_scilligence_pipeline()` |
| `tests/test_aqoe_scilligence.py` | 22 pytest tests (no live servers) |

## Quick Start

```bash
export AQOE_BASE_URL="http://aqoe:8000"
export AQOE_API_KEY="aqoe_live_xxx"
export SCILLIGENCE_URL="http://scilligence:8200"
export SCILLIGENCE_API_KEY="sc_key_xxx"
export PYTHONIOENCODING=utf-8

python run_aqoe_scilligence.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --notebook-id NB-2026-Q2 \
    --assay-name AQOE_Virtual_Screen \
    --output results.csv
```

Expected console output:
```
[pipeline] 500 candidates from candidates.csv
[pipeline] AQOE: 500 → 50 hits
[scilligence] registered CCO → SC-1042
[scilligence] registered c1ccccc1 → SC-1043
[scilligence] CC(=O)O already registered as SC-0021
...
[pipeline] Scilligence: registered=48 skipped=2 errors=0
[pipeline] wrote 50 rows → results.csv
{
  "status": "completed",
  "total_candidates": 500,
  "aqoe_hits": 50,
  "scilligence_registered": 48,
  "scilligence_skipped": 2,
  "scilligence_errors": 0,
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
smiles,name,aqoe_score,aqoe_rank,scilligence_compound_id,scilligence_entry_id
CCO,ethanol,0.91,1,SC-1042,ENTRY-2026-001
c1ccccc1,benzene,0.85,2,SC-1043,ENTRY-2026-002
CC(=O)O,acetic_acid,0.79,3,SC-0021,ENTRY-2026-003
```

`scilligence_compound_id` — compound registry ID in Scilligence; links to compound detail page.
`scilligence_entry_id` — ELN entry ID; open in Scilligence ELN to view full notebook context.

## Performance (Estimate)

| Compounds in | AQOE screen | Scilligence registration | Total | Hardware |
|-------------|-------------|------------------------|-------|---------|
| 100 | ~0.1 s | ~4 s | ~5 s | laptop |
| 1,000 | ~0.2 s | ~30 s | ~31 s | laptop |
| 10,000 | ~0.8 s | ~5 min | ~5 min | server |

Scilligence registration creates one compound + one ELN entry per hit. For large screens,
filter with AQOE to the most relevant hits (top 50–100) before registration.

## AQOE Score → ELN Priority Interpretation

| `aqoe_score` | Meaning | ELN entry action |
|-------------|---------|-----------------|
| ≥ 0.80 | Strong predicted binder | Create ELN entry + priority synthesis flag |
| 0.60 – 0.79 | Good predicted binder | Create ELN entry + single-point assay |
| 0.40 – 0.59 | Moderate binder | Register compound only |
| < 0.40 | Weak binder | Exclude from ELN — do not register |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RuntimeError: AQOE server unreachable` | AQOE health non-2xx | `curl http://aqoe:8000/health` |
| `RuntimeError: No SMILES column` | CSV missing SMILES column | Rename to `SMILES` |
| `RuntimeError: Scilligence compound registration failed: HTTP 401` | Invalid API key | Check `SCILLIGENCE_API_KEY` in Scilligence Admin → API Keys |
| `RuntimeError: Scilligence compound registration failed: HTTP 403` | REST API disabled | Scilligence admin → Settings → REST API → enable |
| `RuntimeError: Scilligence ELN entry creation failed: HTTP 404` | Notebook ID not found | Verify `--notebook-id` matches an existing notebook |
| `scilligence_errors=N` | Some registrations failed | Check SMILES validity; Scilligence rejects mixtures (`.` separator) |

## Running Tests

```bash
cd E:\A.B.S.O.L.U.T.E
PYTHONIOENCODING=utf-8 python -m pytest aqoe-scilligence/tests/test_aqoe_scilligence.py -v
# Expected: 22 passed
```
