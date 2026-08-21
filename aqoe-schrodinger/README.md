# AQOE Schrödinger Integration

Use AQOE O(1) virtual screening as a pre-filter before expensive Glide SP/XP docking.
Reduces docking workload by 90–99% while retaining top candidates.

## Requirements

- Schrödinger Suite (Glide, Canvas) with valid license
- Python 3.8+ via `$SCHRODINGER/run python3` or system Python
- Running AQOE server (license required for >500 compounds)

## Workflow Overview

```
Library SDF (100k compounds)
         │
         ▼  [Step 1]
  AQOE pre-filter       ─── O(1) screening → 500 top hits (SDF)
  aqoe_prefilter.py
         │
         ▼  [Step 2]
  Glide SP docking      ─── 500 compounds → docking poses
         │
         ▼  [Step 3, optional]
  Glide XP re-scoring   ─── top 50 → high-accuracy XP scores
```

## Quick Start

### Automated Pipeline (Bash)

```bash
export SCHRODINGER=/opt/schrodinger
export AQOE_BASE_URL=http://your-aqoe-server:8000
export AQOE_API_KEY=aqoe_live_xxxx

bash run_aqoe_glide.sh \
  --input   library_100k.sdf \
  --grid    EGFR_receptor.zip \
  --target  EGFR \
  --top-hits 500

# With Glide XP re-scoring of top 50:
bash run_aqoe_glide.sh --input library.sdf --grid EGFR.zip --target EGFR --xp
```

Results written to `aqoe_glide_results/`:
- `aqoe_hits.sdf` — AQOE top-scored structures (with AQOE_Score / AQOE_Rank properties)
- `glide_sp/` — Glide SP docking output
- `run.log` — full pipeline log

### Manual Pre-filter Only

```bash
$SCHRODINGER/run python3 aqoe_prefilter.py \
  --input   library.sdf \
  --output  aqoe_hits.sdf \
  --target  EGFR \
  --top-hits 500 \
  --base-url http://aqoe:8000 \
  --api-key  aqoe_live_xxxx
```

SDF properties added to each hit:
- `AQOE_Score` — binding affinity score
- `AQOE_Rank` — global rank (1 = best)
- `AQOE_Target` — target protein
- `AQOE_Filtered` — always `1` (filter marker)

### Canvas ADMET Enrichment

Enrich a Canvas CSV export with AQOE ADMET properties:

```bash
$SCHRODINGER/run python3 aqoe_canvas.py \
  --input  canvas_export.csv \
  --output canvas_aqoe.csv \
  --base-url http://aqoe:8000 \
  --api-key  aqoe_live_xxxx
```

Input CSV must have a SMILES column (`SMILES`, `Smiles`, `smiles`, or `s_m_smiles`).

AQOE columns added:

| Column | Description |
|--------|-------------|
| `AQOE_Absorption` | Caco-2 permeability class (HIGH/MEDIUM/LOW) |
| `AQOE_Distribution` | Volume of distribution (L/kg) |
| `AQOE_Metabolism` | Metabolic stability (HIGH/MEDIUM/LOW) |
| `AQOE_Excretion` | Excretion route (RENAL/HEPATIC/MIXED) |
| `AQOE_Toxicity` | Hepatotoxicity risk (LOW/MEDIUM/HIGH) |
| `AQOE_Bioavailability` | Estimated oral bioavailability (%) |
| `AQOE_hERG_Risk` | low / medium / high |
| `AQOE_BBB` | Blood-brain barrier penetration (CNS+/CNS-) |

(2026-08-21: `AQOE_LogP`/`AQOE_MW`/`AQOE_Solubility` removed --
`/pharma/admet-smiles` never returns logP, MW, or solubility; use
Canvas's own built-in properties for those.)

## Input SDF Requirements

AQOE extracts SMILES from SDF properties in this priority order:
1. `SMILES` property
2. `Smiles` property
3. `smiles` property
4. `AQOE_SMILES` property
5. Molecule title line (if it looks like a SMILES string)

If no SMILES can be extracted for a record, it is excluded from scoring.

## Performance at Scale

| Library Size | AQOE Pre-filter | Glide SP (500 hits) | Total |
|-------------|----------------|--------------------|-|
| 10,000 | ~30 sec | ~2 h | ~2 h |
| 100,000 | ~5 min | ~2 h | ~2 h 5 min |
| 1,000,000 | ~50 min | ~2 h | ~2 h 50 min |

Without AQOE pre-filter, Glide SP on 1M compounds would take ~400 hours.

## Environment Variables

- `AQOE_BASE_URL` — AQOE server URL (default: `http://localhost:8000`)
- `AQOE_API_KEY` — API key (Bearer for `aqoe_*` keys, X-License-Key otherwise)
- `SCHRODINGER` — Schrödinger installation directory

## FEP+ Pipeline (Maestro HTTP Service)

Use AQOE to pre-select candidates before expensive FEP+ simulations.
The pipeline submits a star-topology perturbation map to Schrödinger FEP+ via the
Maestro HTTP Service and ranks candidates by predicted binding ΔΔG.

```bash
# Requires Maestro HTTP Service running on port 52999:
# $SCHRODINGER/maestro -httpport 52999 -batch

export AQOE_BASE_URL=http://your-aqoe-server:8000
export AQOE_API_KEY=aqoe_live_xxxx
export MAESTRO_URL=http://localhost:52999
export MAESTRO_API_TOKEN=<token>

bash run_aqoe_fep.sh \
  --candidates candidates.csv \
  --reference  "c1ccc2c(c1)cc(nc2N)Nc1ncnc2c1cccc2" \
  --target     EGFR \
  --top-hits   10 \
  --output     egfr_fep_results.csv
```

Output CSV columns:

| Column | Description |
|--------|-------------|
| `rank` | Position (1 = best predicted binder) |
| `candidate_smiles` | Candidate SMILES |
| `ddg_kcal` | ΔΔG vs reference (kcal/mol, negative = better) |
| `ddg_err` | Statistical uncertainty (kcal/mol) |
| `convergence` | FEP+ convergence quality: good / ok / poor |
| `status` | `ok` or `failed` (incomplete edges) |

### Python API

```python
from aqoe_fep import run_aqoe_fep_pipeline

summary = run_aqoe_fep_pipeline(
    candidates_csv="candidates.csv",
    reference_smiles="c1ccc2c(c1)cc(nc2N)Nc1ncnc2c1cccc2",
    target="EGFR",
    top_hits=10,
    output_csv="fep_results.csv",
)
print(f"Best ΔΔG: {summary['best_ddg_kcal']:.2f} kcal/mol")
print(f"Candidate: {summary['best_candidate_smiles']}")
```

### Maestro Client (standalone)

```python
from aqoe_maestro import MaestroClient

maestro = MaestroClient(base_url="http://localhost:52999", auth_token="<token>")
job_id = maestro.submit_fep_job(fep_map_payload)
status = maestro.poll_job(job_id, timeout_s=3600)
results = maestro.get_results(job_id)
```

---

## Running Tests

```bash
cd aqoe-schrodinger
PYTHONIOENCODING=utf-8 python -m pytest tests/test_aqoe_schrodinger.py -v
```

All 61 tests run without a live AQOE server or Schrödinger license.
