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

Defaults (`--threshold -3.0`, `--binding-model legacy`, `--rank-by affinity`,
`--ph 7.4`) match the website's `/screen` page exactly — same compounds,
same target, same result either way.

```bash
# Screen a CSV library against a target
aqoe screen library.csv --target COX2 --top 50

# Screen SMILES directly
aqoe screen "CC(=O)Oc1ccccc1C(=O)O,CCO,c1ccccc1" --target EGFR

# Disable Lipinski filter (include fragments and beyond-Ro5)
aqoe screen library.csv --target ACE2 --no-lipinski

# Different binding-affinity physics model + certificate (website toggles)
aqoe screen library.csv --target EGFR --binding-model hamiltonian_v1 --certify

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

Calls the same endpoint as the website's ХІМІЯ→VQE tab (`POST /pharma/vqe`)
— identical numbers either way. Takes a molecule **formula**, not SMILES
(`H2O`, not `O`). Only 8 formulas have a real tabulated reference (H2, LiH,
H2O, BeH2, CH4, NH3, CO, N2); anything else returns an honestly-disclosed
placeholder value (see the printed `Notes:` section).

```bash
# Ground-state energy
aqoe vqe H2O
aqoe vqe CH4 --basis 6-31g
```

### `aqoe optimize` — O(1) combinatorial optimization

```bash
# Government: budget allocation
aqoe optimize budget.json --module government

# Energy: grid optimization
aqoe optimize grid.json --module energy
```

Only `government`/`energy` are valid `--module` values today (`logistics`/
`finance` were removed from the platform 2026-09-21).

### `aqoe status` — Health check

```bash
aqoe status
# API key: UNLIMITED-TE...
# Status:  healthy
# Engine:  initialized
# Version: 1.0.0
```

### `aqoe credits` — Balance

Requires a management token (`aqoe login`, or `aqoe auth set-token`) —
not the regular API key above.

```bash
aqoe login && aqoe credits
#
# Credit Balance
# ------------------------------
#   Balance                  14546041
#   Calls remaining (est.)   14546041
#   Low balance              False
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

### `aqoe login` — Browser-based login

Gets a **management token** (needed for `aqoe keys` and `aqoe credits` —
the developer-portal side, separate from the API key above) without
copy-pasting a JWT by hand. Opens your browser, you log in there, the
token comes back automatically.

```bash
aqoe login
# Opening your browser to log in...
#   https://app.realityforge.io/cli-auth?port=51842&state=...
# Waiting for login (timeout: 180s)...
# Login successful.
# Management token saved: ~/.aqoe/config.json
```

If your browser and terminal are on different machines (e.g. over SSH),
the `/cli-auth` page shows the token for a manual `aqoe auth set-token`.

### `aqoe auth` — API key / token management

```bash
aqoe auth set-key aqoe_live_abc123...   # save API key to ~/.aqoe/config.json
aqoe auth show                          # show current key and source
aqoe auth clear                         # remove saved key
aqoe auth set-token eyJ...              # save a management token manually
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
