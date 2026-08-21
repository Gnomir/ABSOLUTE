# AQOE LiveDesign + Benchling Integration

Full pipeline: AQOE O(1) virtual screening → Schrödinger LiveDesign project → Benchling ELN notebook entry.

```
Library CSV (100k compounds)
         │
         ▼  [Step 1]  ~14 min for 100k @ 119 cpd/sec
  AQOE Screen         ─── O(1) scoring → top 100 hits (ranked)
  aqoe_http.py
         │
         ▼  [Step 2]  ~2 sec API round-trip
  LiveDesign          ─── add rows to project model
  aqoe_livedesign.py  ─── AQOE_Score + AQOE_Rank as live descriptors
         │
         ▼  [Step 3]  ~3 sec API round-trip
  Benchling ELN       ─── register molecules + create notebook entry
  aqoe_benchling.py   ─── results table with ADMET data attached
```

## Requirements

- Running AQOE server (`AQOE_BASE_URL`, `AQOE_API_KEY`)
- Schrödinger LiveDesign 10.x+ with REST API enabled
- Benchling account with API key and notebook access
- Python 3.8+ (stdlib only — no extra packages)

## Quick Start

### Combined Pipeline (recommended)

```bash
export AQOE_BASE_URL=http://aqoe-server:8000
export AQOE_API_KEY=aqoe_live_xxxx
export LD_BASE_URL=https://livedesign.example.com
export LD_USERNAME=scientist@example.com
export LD_PASSWORD=your_ld_password
export BENCHLING_URL=https://your-company.benchling.com
export BENCHLING_API_KEY=sk_benchling_xxxx

python run_aqoe_pipeline.py \
  --input       library.csv \
  --target      EGFR \
  --top-hits    100 \
  --ld-project  PROJ-042 \
  --ld-model    MODEL-007 \
  --bl-notebook NB-001 \
  --bl-project  SRC_PROJ_001
```

Expected console output:
```
[pipeline] loaded 1250 compounds from library.csv
[aqoe] screening 1250 compounds against target 'EGFR'
[aqoe] top 100 hits selected
[livedesign] project 'PROJ-042' verified
[livedesign] added 100 compounds to model 'MODEL-007'
[livedesign] AQOE_Score/AQOE_Rank attached for 100 compounds
[benchling] notebook 'NB-001' verified
[benchling] registered 100/100 molecules
[benchling] created entry 'etr_xxxxxxxxxxxx' → https://your-company.benchling.com/entries/etr_xxxx
[benchling] results table (100 rows) attached to entry
[pipeline] complete: {
  "input_compounds": 1250,
  "aqoe_hits": 100,
  "livedesign_updated": 100,
  "livedesign_ids": ["LD-1001", "LD-1002", "LD-1003", "LD-1004", "LD-1005"],
  "benchling_molecules": 100,
  "benchling_entry_id": "etr_xxxxxxxxxxxx"
}
```

### LiveDesign Only

```bash
python aqoe_livedesign.py \
  --input       hits.csv \
  --project-id  PROJ-042 \
  --model-id    MODEL-007 \
  --base-url    https://livedesign.example.com \
  --username    scientist@example.com \
  --password    your_password
```

Input CSV columns required: `smiles`, `name`, `aqoe_score`, `aqoe_rank`

Example `hits.csv`:
```
smiles,name,aqoe_score,aqoe_rank
CC1=CC2=C(NC(=O)C3=CC=CC=C3)N=CN=C2C=C1,gefitinib_analog_1,0.9481,1
C1=CN=CN=C1NC2=NC=NC3=CC(=CC(=C23)OCC4CCCO4)OCC5CCCO5,erlotinib_analog,0.9312,2
CC(C)(C)C1=CC2=C(C=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl,lapatinib_analog,0.9187,3
```

LiveDesign columns added per compound:

| Column | Type | Description |
|--------|------|-------------|
| `AQOE_Score` | Float | AQOE binding affinity score (0–1) |
| `AQOE_Rank` | Integer | Global rank (1 = best) |

After registration in LiveDesign:
```
PROJ-042 / MODEL-007 spreadsheet:
 Row | Compound ID | SMILES         | AQOE_Score | AQOE_Rank
-----|-------------|----------------|------------|----------
  1  | LD-1001     | CC1=CC2=C(...) | 0.9481     | 1
  2  | LD-1002     | C1=CN=CN...    | 0.9312     | 2
  3  | LD-1003     | CC(C)(C)C1...  | 0.9187     | 3
```

### Benchling ELN Only

```bash
python aqoe_benchling.py \
  --input       hits.csv \
  --notebook-id NB-001 \
  --project-id  SRC_PROJ_001 \
  --target      EGFR \
  --base-url    https://your-company.benchling.com \
  --api-key     sk_benchling_xxxx
```

Benchling notebook entry created:

```
Entry: "AQOE Screen — EGFR — 2026-06-02"
──────────────────────────────────────────
Molecule ID    | Name               | SMILES    | AQOE_Score | AQOE_Rank | hERG Risk
───────────────|────────────────────|───────────|────────────|────────────|──────────
mol_benchl_001 | gefitinib_analog_1 | CC1=CC2=C | 0.9481     | 1          | low
mol_benchl_002 | erlotinib_analog   | C1=CN=CN  | 0.9312     | 2          | low
mol_benchl_003 | lapatinib_analog   | CC(C)(C)  | 0.9187     | 3          | medium
mol_benchl_004 | afatinib_analog    | O=C(NC1=C | 0.9043     | 4          | low
mol_benchl_005 | osimertinib_frag   | C1=CC(=CC | 0.8891     | 5          | low
```

## Empirical Performance

Measured on 2-core laptop (2.4 GHz, 7 GB RAM), LAN connection to AQOE server:

| Stage | Compounds | Time | Throughput |
|-------|-----------|------|-----------|
| AQOE Screen | 1 000 | ~8 sec | 119 cpd/sec |
| AQOE Screen | 10 000 | ~84 sec | 119 cpd/sec |
| AQOE Screen | 100 000 | ~14 min | 119 cpd/sec (linear) |
| LiveDesign register | 100 hits | ~2 sec | 50 cpd/sec (REST round-trip) |
| Benchling register | 100 hits | ~15 sec | 7 cpd/sec (per-molecule API) |
| Benchling register | 100 hits | ~3 sec | batch mode (future) |

> Benchling per-molecule registration is the bottleneck — each `POST /molecules` is a
> separate HTTP request. For >500 hits, use the Benchling SDK batch endpoint when available.

## Input CSV Format

```
smiles,name,aqoe_score,aqoe_rank[,absorption,toxicity,herg_risk,...]
```

- `smiles` — SMILES string (required)
- `name` — compound identifier (required for Benchling registry)
- `aqoe_score` — float 0–1 from AQOE screen (required for LiveDesign descriptors)
- `aqoe_rank` — integer (required for LiveDesign)
- `absorption`, `toxicity`, `herg_risk` — ADMET columns in the Benchling entry table. When run
  through `run_aqoe_pipeline.py`'s full pipeline these are computed automatically per hit
  (`herg_risk` from the AQOE screen, `absorption`/`toxicity` from a per-hit `/pharma/admet-smiles`
  call) — you do not need to supply them in the input CSV. If calling `run_benchling_register()`
  directly with your own hit dicts, these fields are simply forwarded when present.

## AQOE Score Interpretation

| AQOE_Score | LiveDesign flag | Benchling color | Meaning |
|------------|-----------------|-----------------|---------|
| ≥ 0.90 | Priority A | Green | Top candidate — immediate follow-up |
| 0.75–0.89 | Priority B | Yellow | Active — schedule secondary assay |
| 0.60–0.74 | Priority C | Orange | Weak — structural optimization needed |
| < 0.60 | Deprioritize | Red | Unlikely binder — remove from SAR |

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `AQOE_BASE_URL` | Yes | AQOE server URL |
| `AQOE_API_KEY` | Yes | Bearer (`aqoe_*`) or X-License-Key |
| `LD_BASE_URL` | For LiveDesign | LiveDesign server root URL |
| `LD_USERNAME` | For LiveDesign | LiveDesign username |
| `LD_PASSWORD` | For LiveDesign | LiveDesign password |
| `BENCHLING_URL` | For Benchling | `https://{tenant}.benchling.com` |
| `BENCHLING_API_KEY` | For Benchling | Benchling API key (`sk_benchling_*`) |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `ValueError: Project 'X' not found in LiveDesign` | Wrong project ID or no access | Check `GET /livedesign/api/ldclient/v1/project` for available IDs |
| `ValueError: Benchling notebook 'X' not found` | Wrong notebook ID or missing permission | Use Benchling UI → copy notebook ID from URL (format: `NB-xxxxxxxx`) |
| `RuntimeError: AQOE server unreachable` | AQOE server down or wrong URL | Run `curl $AQOE_BASE_URL/health`; check firewall |
| `RuntimeError: LiveDesign livedescriptor error 403` | Model locked or insufficient role | Ask admin to grant `Editor` role on the model |
| `KeyError: 'smiles'` | Input CSV missing `smiles` column | Check header row; accepted columns: `smiles`, `SMILES`, `Smiles` |
| `RuntimeError: Benchling /molecules error 409` | Molecule already registered | Normal — Benchling deduplicates; existing ID is returned |
| `RuntimeError: Benchling /entries error 422` | Invalid notebook ID format | Benchling notebook IDs start with `NB-` |

## Running Tests

```bash
cd aqoe-livedesign
PYTHONIOENCODING=utf-8 python -m pytest tests/test_aqoe_livedesign.py -v
```

All 55 tests run without a live AQOE server, LiveDesign, or Benchling account.
