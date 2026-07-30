# AQOE Nextflow / Snakemake Integration

Run AQOE virtual screening + ADMET profiling as an HPC pipeline step.
Screens 100k+ compounds across SLURM / LSF clusters with automatic batching.

## Requirements

- Python 3.8+, stdlib only (no extra pip packages for core scripts)
- Nextflow ≥ 22.10 **or** Snakemake ≥ 7.0
- Running AQOE server (license required for >500 compounds)

## Quick Start — Nextflow

```bash
# 1. Prepare input (one SMILES per line)
echo "CC(=O)Oc1ccccc1C(=O)O" > compounds.smi

# 2. Run locally
nextflow run main.nf \
  --input compounds.smi \
  --target EGFR \
  --base-url http://your-aqoe-server:8000 \
  --api-key aqoe_live_xxxx

# 3. Run on SLURM cluster
nextflow run main.nf \
  -profile cluster \
  --input /scratch/compounds_100k.smi \
  --target EGFR \
  --top-hits 1000

# 4. Skip ADMET step (screen only)
nextflow run main.nf --input compounds.smi --run_admet false
```

Output files written to `results/`:
- `results/screen/hits.csv` — top hits with scores
- `results/admet/admet_profile.csv` — ADMET properties for each hit
- `results/report.html` — Nextflow execution report
- `results/timeline.html` — task timeline

## Quick Start — Snakemake

```bash
# 1. Edit config.yaml with your server URL and API key
vim config.yaml

# 2. Dry-run (preview tasks)
snakemake --cores 4 -n

# 3. Run
snakemake --cores 4 --configfile config.yaml

# 4. SLURM cluster
snakemake --cores 100 --cluster "sbatch -p gpu -c 4 --mem 8G" \
  --configfile config.yaml
```

## Standalone Scripts

Both scripts work standalone without Nextflow or Snakemake:

```bash
# Screen 100k compounds
python scripts/aqoe_screen.py \
  --input compounds_100k.smi \
  --output hits.csv \
  --target EGFR \
  --top-hits 1000 \
  --batch-size 500 \
  --base-url http://aqoe:8000 \
  --api-key aqoe_live_xxxx

# ADMET profile the hits
python scripts/aqoe_admet.py \
  --input hits.csv \
  --output admet_profile.csv \
  --base-url http://aqoe:8000 \
  --api-key aqoe_live_xxxx
```

Environment variables accepted (override CLI flags):
- `AQOE_BASE_URL` — server URL
- `AQOE_API_KEY` — API key

## Input Format

SMILES file (`.smi`): one SMILES per line, `#` comments ignored.

```
# My compound library
CC(=O)Oc1ccccc1C(=O)O
c1ccc2c(c1)ccc(c2)C(=O)O
```

CSV file (`.csv`): SMILES must be in the first column.

```csv
smiles,name,source
CC(=O)Oc1ccccc1C(=O)O,aspirin,internal
```

## Output Columns

**hits.csv** (screening output):

| Column | Description |
|--------|-------------|
| `smiles` | SMILES string |
| `score` | Binding affinity score |
| `rank` | Global rank (1 = best) |
| `*` | Any extra fields from API |

**admet_profile.csv** (ADMET output, all screening columns +):

| Column | Description |
|--------|-------------|
| `absorption` | Oral absorption probability |
| `distribution` | Plasma protein binding |
| `metabolism` | CYP3A4 substrate probability |
| `excretion` | Renal clearance prediction |
| `toxicity` | AMES / hERG combined score |
| `bioavailability` | F (oral bioavailability %) |
| `herg_risk` | low / medium / high |
| `logP` | Lipophilicity |
| `mw` | Molecular weight (Da) |

## Performance at Scale

| Compounds | Batch Size | Network | Approx. Time |
|-----------|-----------|---------|-------------|
| 10,000 | 200 | LAN | ~3 min |
| 100,000 | 500 | LAN | ~25 min |
| 1,000,000 | 1000 | 10G LAN | ~4 hours |

For cluster runs, set `--batch-size 500` and let Nextflow parallelize across nodes.

## Running Tests

```bash
cd aqoe-nextflow
PYTHONIOENCODING=utf-8 python -m pytest tests/test_aqoe_nextflow.py -v
```

All 28 tests run without a live AQOE server — injectable HTTP client pattern.
