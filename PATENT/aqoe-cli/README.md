# aqoe-cli — O(1) Molecular Intelligence from the Terminal

[![PyPI](https://img.shields.io/badge/pypi-aqoe--cli-blue)](https://pypi.org/project/aqoe-cli/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)]()

Screen compound libraries, run ADMET profiles, and solve optimization problems — all from the command line. No quantum hardware needed.

## Install

```bash
pip install aqoe-cli
```

## Set your API key

```bash
aqoe auth set-key aqoe_live_YOUR_KEY_HERE
# or: export AQOE_API_KEY="aqoe_live_..."
```

Get a key at [app.realityforge.io/developer](https://app.realityforge.io/developer)

## Commands

### `aqoe screen` — Virtual screening

```bash
# Screen a CSV library against a target
aqoe screen library.csv --target COX2 --top 50

# Screen SMILES directly
aqoe screen "CC(=O)Oc1ccccc1C(=O)O,CCO,c1ccccc1" --target EGFR

# Disable Lipinski filter (include fragments and beyond-Ro5)
aqoe screen library.csv --target ACE2 --no-lipinski

# JSON output (pipe-friendly)
aqoe screen library.csv --target COX2 --json
```

### `aqoe admet` — ADMET profiling

```bash
# Full ADMET profile for one molecule
aqoe admet "CC(=O)OC1=CC=CC=C1C(=O)O"

# Classified output: BCS class, BBB penetration, hERG risk, AMES
aqoe admet "Cc1ccc(cc1Nc2nccc(n2)c3cccnc3)NC(=O)c4ccc(cc4)CN5CCN(CC5)C" --json
```

### `aqoe vqe` — Quantum chemistry

```bash
# Ground-state energy and HOMO-LUMO gap
aqoe vqe H2O
aqoe vqe "CC(=O)O" --basis 6-31g
```

### `aqoe optimize` — O(1) combinatorial optimization

```bash
# Logistics: vehicle routing
aqoe optimize problem.json --module logistics

# Finance: portfolio optimization
aqoe optimize portfolio.json --module finance

# Government: budget allocation
aqoe optimize budget.json --module government
```

### `aqoe status` — Health check

```bash
aqoe status
# Engine: rust_native — 197.8M ops/sec avg
# Latency: 12ms
# Status: operational
```

### `aqoe credits` — Balance

```bash
aqoe credits
# Balance: 4820 credits
# Used today: 180
# Plan: Lab-Research
```

### `aqoe cite` — Generate citation

```bash
# Print BibTeX for your paper
aqoe cite

# Include result certificate hash
aqoe cite result.json

# JSON format for programmatic use
aqoe cite --json
```

### `aqoe auth` — API key management

```bash
aqoe auth set-key aqoe_live_abc123...   # save key to ~/.aqoe/config.json
aqoe auth show                          # show current key and source
aqoe auth clear                         # remove saved key
```

## Output formats

All commands print a human-readable table by default. Add `--json` for machine-readable output:

```bash
aqoe screen library.csv --target COX2 --json | jq '.hits[0]'
```

## Example workflow

```bash
# 1. Set up key
aqoe auth set-key aqoe_live_...

# 2. Check connectivity
aqoe status

# 3. Screen your library
aqoe screen compounds.csv --target EGFR --top 20 > hits.txt

# 4. Profile the top hit
aqoe admet "$(head -2 hits.txt | tail -1 | cut -f1)"

# 5. Get citation for your paper
aqoe cite hits.json
```

## File formats

**Screen input:**
- CSV/TSV with `smiles`, `SMILES`, or `canonical_smiles` column
- Plain SMILES string (comma-separated for multiple)
- SDF files with `<SMILES>` property field

**Optimize input:**
- JSON file matching the module's request schema (see [API docs](https://realityforge.io/docs))

## Links

- **API docs**: [realityforge.io/docs](https://realityforge.io/docs)
- **Get API key**: [app.realityforge.io/developer](https://app.realityforge.io/developer)
- **Python SDK**: `pip install aqoe`
- **Jupyter quickstart**: [examples/quickstart.ipynb](https://github.com/realityforge/aqoe)
