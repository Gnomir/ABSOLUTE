# AQOE Spotfire + JMP Integration

Two integration paths for data analytics scientists who build SAR, trellis, and scatter views in TIBCO Spotfire or SAS JMP.

```
Library CSV (10k+ compounds)
         │
         ▼  [AQOE Screen]  119 cpd/sec
  AQOE O(1) scoring → top hits (ranked)
         │
    ┌────┴────┐
    ▼         ▼
Spotfire    JMP CSV
data table  enriched CSV
(live plot) (import back)
```

## Requirements

| Tool | Version | Notes |
|------|---------|-------|
| Python | 3.8+ | stdlib only |
| TIBCO Spotfire Server | 11.x+ | REST API v2 enabled by admin |
| SAS JMP (CSV path) | any | Python bridge (CSV roundtrip) |
| SAS JMP (JSL path) | 17+ | Built-in `HTTP Request()` scripting function |
| AQOE server | — | `AQOE_BASE_URL` + `AQOE_API_KEY` |

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | Injectable AQOE HTTP client |
| `aqoe_spotfire.py` | Spotfire REST API adapter + `run_spotfire()` |
| `aqoe_jmp.py` | JMP CSV bridge + `enrich_jmp_csv()` |
| `aqoe_jmp.jsl` | JMP 17+ direct HTTP script (no Python required) |
| `run_aqoe_analytics.py` | Combined pipeline: AQOE → Spotfire + JMP CSV |

## Quick Start

### Spotfire — push AQOE results as new data table

```bash
export AQOE_BASE_URL=http://aqoe-server:8000
export AQOE_API_KEY=aqoe_live_xxxx
export SF_BASE_URL=https://spotfire.example.com
export SF_USERNAME=scientist@example.com
export SF_PASSWORD=your_sf_password

python aqoe_spotfire.py \
  --input       library.csv \
  --analysis-id ANALYSIS-001 \
  --table-name  AQOE_Results \
  --target      EGFR \
  --top-hits    500
```

Expected console output:
```
[spotfire] skipped 0 compounds with no SMILES
[spotfire] AQOE returned 500 hits
[spotfire] analysis 'ANALYSIS-001' verified
[spotfire] 'AQOE_Results' updated with 500 rows in analysis 'ANALYSIS-001'
Written 500 rows to Spotfire table 'AQOE_Results'
```

**Spotfire data table after push** — new table `AQOE_Results` appears in analysis:
```
 SMILES                        | Name               | AQOE_Score | AQOE_Rank | AQOE_Target
-------------------------------|--------------------|-----------:|----------:|------------
 CC1=CC2=C(NC(=O)...)          | gefitinib_analog   | 0.948100   | 1         | EGFR
 C1=CN=CN=C1NC2=NC=NC3=CC(...) | erlotinib_analog   | 0.931200   | 2         | EGFR
 CC(C)(C)C1=CC2=C(...)         | lapatinib_analog   | 0.918700   | 3         | EGFR
 O=C(NC1=CC2=C(...)            | afatinib_analog    | 0.904300   | 4         | EGFR
 C1=CC(=CC=C1C2=...)           | osimertinib_frag   | 0.889100   | 5         | EGFR
```

In Spotfire: right-click analysis → Refresh → `AQOE_Results` table available for:
- Scatter plot: X=MW, Y=AQOE_Score, Color=AQOE_Rank
- Trellis by target using `AQOE_Target` column
- Filter bar on `AQOE_Rank ≤ 50`

### JMP — Python CSV bridge

```bash
# Step 1: Export from JMP (File → Export → CSV)
# Step 2: Enrich with AQOE
python aqoe_jmp.py \
  --input   compound_library.csv \
  --output  compound_library_aqoe.csv \
  --target  EGFR \
  --top-hits 500

# Step 3: In JMP, drag-drop compound_library_aqoe.csv into JMP
```

Expected console output:
```
[jmp] 10 rows, SMILES column: 'SMILES'
[jmp] screening 10 SMILES
[jmp] wrote 10 rows (8 scored) → 'compound_library_aqoe.csv'
Enriched 10 rows (8 scored) → compound_library_aqoe.csv
```

Input CSV (excerpt):
```csv
SMILES,Name,MW,IC50_uM,assay_date
CC1=CC2=C(NC(=O)C3=CC=CC=C3)N=CN=C2C=C1,gefitinib_analog,387.43,0.023,2026-05-02
C1=CN=CN=C1NC2=NC=NC3=CC(=CC(=C23)OCC4CCCO4)OCC5CCCO5,erlotinib_analog,429.47,0.004,2026-05-02
```

Output CSV after enrichment (first 3 rows):
```csv
SMILES,Name,MW,IC50_uM,assay_date,AQOE_Score,AQOE_Rank,AQOE_Target
CC1=CC2=C(...),gefitinib_analog,387.43,0.023,2026-05-02,0.948100,1,EGFR
C1=CN=CN=C1NC2=...,erlotinib_analog,429.47,0.004,2026-05-02,0.931200,2,EGFR
CC(C)(C)C1=CC2=...,lapatinib_analog,348.82,0.011,2026-05-02,0.918700,3,EGFR
```

All original columns (`MW`, `IC50_uM`, `assay_date`) are preserved unchanged.

### JMP 17+ — Direct HTTP (no Python)

No Python required. Run `aqoe_jmp.jsl` directly inside JMP:

1. Open your compound data table in JMP
2. `File` → `New Script` → paste contents of `aqoe_jmp.jsl`
3. Edit `aqoe_base_url`, `aqoe_api_key`, `aqoe_target` at the top
4. Press `Ctrl+R` (Windows) or `Cmd+R` (Mac)

JMP will add `AQOE_Score`, `AQOE_Rank`, and `AQOE_Target` columns directly to the current data table — no file export/import needed.

JMP console message on success:
```
"AQOE enrichment complete. 8 of 10 compounds scored for target 'EGFR'."
```

### Combined Pipeline (Spotfire + JMP simultaneously)

```bash
python run_aqoe_analytics.py \
  --input       library.csv \
  --target      EGFR \
  --top-hits    500 \
  --aqoe-url    http://aqoe-server:8000 \
  --aqoe-key    aqoe_live_xxxx \
  --sf-url      https://spotfire.example.com \
  --sf-username scientist@example.com \
  --sf-password secret \
  --sf-analysis ANALYSIS-001 \
  --jmp-output  aqoe_results_jmp.csv
```

Output:
```json
{
  "input_compounds": 1250,
  "spotfire_rows_written": 500,
  "spotfire_table": "AQOE_Results",
  "jmp_total_rows": 1250,
  "jmp_scored_rows": 500,
  "jmp_output": "aqoe_results_jmp.csv"
}
```

## Empirical Performance

Measured on 2-core laptop (2.4 GHz, 7 GB RAM), LAN connection:

| Stage | Compounds | Time | Throughput |
|-------|-----------|------|-----------|
| AQOE Screen | 1 000 | ~8 sec | **119 cpd/sec** |
| AQOE Screen | 10 000 | ~84 sec | **119 cpd/sec** |
| AQOE Screen | 100 000 | ~14 min | **119 cpd/sec** (linear) |
| Spotfire PUT data table | 500 rows | ~0.4 sec | **1 250 rows/sec** (batch) |
| JMP CSV write | 10 000 rows | ~0.3 sec | **33 k rows/sec** (local I/O) |
| JMP JSL HTTP (JMP 17+) | 500 cpd | ~5 sec | **100 cpd/sec** (per-HTTP call) |

> Spotfire is a batch PUT — entire data table is sent in one request, so large row counts are fast.
> JMP Python bridge is I/O-bound; JMP JSL direct HTTP is slightly slower due to JMP scripting overhead.

## AQOE_Score Interpretation

| AQOE_Score | Spotfire color | JMP color | Meaning |
|------------|---------------|-----------|---------|
| ≥ 0.90 | Green | Blue | Top candidate — immediate SAR focus |
| 0.75–0.89 | Yellow | Cyan | Active — secondary assay scheduling |
| 0.60–0.74 | Orange | Yellow | Weak — structural optimization needed |
| < 0.60 | Red | Grey | Unlikely binder — deprioritize |

## Environment Variables

| Variable | For | Description |
|----------|-----|-------------|
| `AQOE_BASE_URL` | All | AQOE server URL |
| `AQOE_API_KEY` | All | `aqoe_live_*` (Bearer) or legacy key |
| `SF_BASE_URL` | Spotfire | Spotfire Server URL |
| `SF_USERNAME` | Spotfire | Spotfire username |
| `SF_PASSWORD` | Spotfire | Spotfire password |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `ValueError: Spotfire authentication failed` | Wrong username or password | Verify credentials: `curl -X POST {SF_URL}/spotfire/api/rest/v2/oauth/token -d '{"grant_type":"password","username":"...","password":"..."}' -H 'Content-Type: application/json'` |
| `ValueError: Spotfire analysis 'X' not found` | Wrong analysis ID | Open analysis in Spotfire → URL contains the ID |
| `RuntimeError: Spotfire update_data_table error 403` | Insufficient permissions | Need `Author` role or higher on the analysis |
| `RuntimeError: No SMILES column found` | Column name not recognised | Accepted names: `SMILES`, `Smiles`, `smiles`, `Structure`, `Canonical_SMILES`, `CanonicalSMILES` |
| `ValueError: Input file '...' is empty` | CSV has header only, no data rows | Check source file has data rows below the header |
| JMP: `HTTP Request()` not found | JMP version < 17 | Upgrade JMP or use Python CSV bridge instead |
| JMP: `No SMILES column found` | Column not named correctly | Rename column to `SMILES` in JMP before running script |

## Running Tests

```bash
cd aqoe-spotfire
PYTHONIOENCODING=utf-8 python -m pytest tests/test_aqoe_spotfire.py -v
```

All 50 tests run without a live AQOE server, Spotfire, or JMP installation.
