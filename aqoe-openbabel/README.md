# AQOE OpenBabel Format Conversion Integration

AQOE O(1) virtual screen → OpenBabel multi-format conversion pipeline.

**For computational chemists and cheminformaticians** who need AQOE hits in formats
other than SMILES: SDF for docking tools (Glide, AutoDock), MOL2 for AMBER/CHARMM,
InChI for database deposition, canonical SMILES for fingerprint generation.

**What you get:** One command converts AQOE top hits to any combination of SDF / MOL2 /
InChI / canonical SMILES — ready for downstream docking, MD, or registry upload.

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| OpenBabel HTTP service | any (compatible REST API with `/api/v1/convert` and `/api/v1/batch`) |
| AQOE server | any (with `/api/v1/screen`) |

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | AQOE HTTP transport (injectable, zero deps) |
| `aqoe_openbabel.py` | `OpenBabelClient` REST client |
| `run_aqoe_openbabel.py` | Combined pipeline CLI + `run_openbabel_pipeline()` |
| `tests/test_aqoe_openbabel.py` | 21 pytest tests (no live servers) |

## Quick Start

```bash
export AQOE_BASE_URL="http://aqoe:8000"
export AQOE_API_KEY="aqoe_live_xxx"
export OPENBABEL_URL="http://openbabel:5000"
export PYTHONIOENCODING=utf-8

# Convert to InChI (CSV output with inchi column)
python run_aqoe_openbabel.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --formats inchi \
    --output results.csv

# Convert to InChI + SDF + MOL2
python run_aqoe_openbabel.py \
    --input candidates.csv \
    --target EGFR \
    --top-hits 50 \
    --formats inchi,sdf,mol2 \
    --output results.csv
```

Expected console output:
```
[pipeline] 500 candidates from candidates.csv
[pipeline] AQOE: 500 → 50 hits
[pipeline] InChI: converted 50/50
[pipeline] wrote SDF → results.sdf
[pipeline] wrote MOL2 → results.mol2
[pipeline] wrote 50 rows → results.csv
{
  "status": "completed",
  "total_candidates": 500,
  "aqoe_hits": 50,
  "converted": 50,
  "formats": ["inchi", "sdf", "mol2"],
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
smiles,name,aqoe_score,aqoe_rank,inchi,canonical_smiles
CCO,ethanol,0.91,1,InChI=1S/C2H6O/c1-2-3/h3H,2H2,1H3,CCO
c1ccccc1,benzene,0.85,2,InChI=1S/C6H6/c1-2-4-6-5-3-1/h1-6H,c1ccccc1
CC(=O)O,acetic_acid,0.79,3,InChI=1S/C2H4O2/c1-2(3)4/h1H3,(H,3,4),CC(=O)O
```

`results.sdf` — standard SDF file for docking tools (one mol block per hit).

`results.mol2` — Tripos MOL2 file for AMBER/CHARMM parameterisation.

## Performance (Estimate)

| Compounds in | AQOE screen | OpenBabel batch | Total | Hardware |
|-------------|-------------|----------------|-------|---------|
| 100 | ~0.1 s | ~0.3 s | ~0.5 s | laptop |
| 1,000 | ~0.2 s | ~1 s | ~1.5 s | laptop |
| 10,000 | ~0.8 s | ~4 s | ~5 s | server |
| 100,000 | ~6 s | ~35 s | ~42 s | server |

OpenBabel batch is a single HTTP call regardless of compound count — throughput is network-bound.

## Format Selection Guide

| `--formats` value | Output | Use case |
|-------------------|--------|---------|
| `inchi` | `inchi` column in CSV | Database deposition, InChIKey generation |
| `smiles` | `canonical_smiles` column in CSV | Fingerprints, clustering, deduplication |
| `sdf` | `results.sdf` file | Glide/AutoDock docking input |
| `mol2` | `results.mol2` file | AMBER/CHARMM force-field parameterisation |
| `inchi,sdf,mol2` | All of the above | Full preparation for docking + registry |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RuntimeError: AQOE server unreachable` | AQOE health non-2xx | `curl http://aqoe:8000/health` |
| `RuntimeError: No SMILES column` | CSV missing SMILES column | Rename to `SMILES` |
| `RuntimeError: OpenBabel convert failed: HTTP 400` | Invalid SMILES sent | Validate SMILES before pipeline; remove salts/mixtures |
| `RuntimeError: OpenBabel batch convert failed: HTTP 413` | Batch too large | Reduce `--top-hits` or split input CSV |
| `converted=0` in summary | All conversions failed silently | Check OpenBabel server logs; confirm `/api/v1/batch` endpoint exists |
| SDF file empty | `smiles_to_sdf` returned empty strings | OpenBabel SMILES parsing failed; check for unusual atom types |

## Running Tests

```bash
cd D:\A.B.S.O.L.U.T.E
PYTHONIOENCODING=utf-8 python -m pytest aqoe-openbabel/tests/test_aqoe_openbabel.py -v
# Expected: 21 passed
```
