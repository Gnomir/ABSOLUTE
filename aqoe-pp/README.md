# AQOE Pipeline Pilot Extension

Three Protocol Components that bring AQOE quantum screening into Dassault Systèmes Pipeline Pilot 2018+.

## Components

| Component | Inputs | New Properties Added |
|-----------|--------|---------------------|
| **AQOE Screen** | Molecules (SMILES) | `aqoe_ic50_nm`, `aqoe_qed`, `aqoe_probability`, `aqoe_admet_risk`, `aqoe_engine` |
| **AQOE ADMET** | Molecules (SMILES) | `aqoe_qed`, `aqoe_bbb`, `aqoe_caco2_class`, `aqoe_bcs_class`, `aqoe_ppb_pct`, `aqoe_half_life_h`, `aqoe_hepatotoxicity_risk`, `aqoe_overall_risk` |
| **AQOE Compute** | Any records with integer property | `aqoe_probability`, `aqoe_engine` |

## Requirements

- Pipeline Pilot 2018+ with Python 3 Component Runtime
- AQOE API server (local or hosted)
- Python 3 packages available in PP: `urllib` (stdlib — no extra installs)

## Installation

### Option A — Automated (recommended)

```bash
python install_components.py \
  --server https://your-pp-server:9944 \
  --user   admin \
  --password your_password
```

Restart the Pipeline Pilot server after installation to activate the AQOE category.

### Option B — Manual

1. Copy all files in this directory to your PP component folder:  
   Default location: `<PP_HOME>/apps/scitegic/components/AQOE/`

2. In Pipeline Pilot Server Admin: **Component Management → Reload Components**

3. The **AQOE** category appears in the Component Library panel.

### Option C — Dry run (check files before install)

```bash
python install_components.py --server https://... --user admin --password ... --dry-run
```

## Usage

### AQOE Screen

**Typical workflow:**
```
Read SDFile ──► AQOE Screen ──► Filter (aqoe_qed > 0.5) ──► AQOE ADMET ──► Write SDFile
                target: EGFR
```

**Parameters:**

| Parameter | Default | Description |
|-----------|---------|-------------|
| AQOE Base URL | `http://localhost:8000` | AQOE API server URL |
| API Key | _(empty)_ | `aqoe_live_...` or enterprise license key |
| SMILES Property | `SMILES` | Molecule property containing SMILES string |
| Target Protein | _(empty)_ | Protein name or PDB ID (EGFR, ACE2, 1HVR…) |
| Top Hits | `500` | Max hits returned per batch API call |
| Batch Size | `100` | Molecules per HTTP request (larger = more efficient) |
| Apply Lipinski Filter | `false` | Pre-filter using Lipinski Rule of Five |

Records without SMILES are routed to the **Failed** output port.

### AQOE ADMET

Adds a full ADMET profile to every molecule:

| Property | Description |
|----------|-------------|
| `aqoe_qed` | Drug-likeness score (0–1) |
| `aqoe_bbb` | Blood-brain barrier penetration (`yes`/`no`) |
| `aqoe_caco2_class` | Caco-2 permeability (`high`/`medium`/`low`) |
| `aqoe_bcs_class` | BCS classification (`I`/`II`/`III`/`IV`) |
| `aqoe_ppb_pct` | Plasma protein binding (%) |
| `aqoe_half_life_h` | Metabolic half-life (hours) |
| `aqoe_hepatotoxicity_risk` | Liver toxicity risk (`low`/`medium`/`high`) |
| `aqoe_overall_risk` | Combined ADMET risk (`low`/`medium`/`high`) |

### AQOE Compute

Reads an integer property from each record and returns quantum probability. Useful as a fast O(1) scoring gate.

**Example:** Use `MW` (molecular weight rounded to integer) as qubits → get probability score as a pre-filter before expensive docking.

## File Structure

```
aqoe-pp/
├── aqoe_http.py          # Shared injectable HTTP client
├── AQOE_Screen.py        # Screening component
├── AQOE_Screen.xml       # Screen component descriptor
├── AQOE_ADMET.py         # ADMET component
├── AQOE_ADMET.xml        # ADMET descriptor
├── AQOE_Compute.py       # Quantum compute component
├── AQOE_Compute.xml      # Compute descriptor
├── package.xml           # Package descriptor
├── install_components.py # PP server deployment script
└── tests/
    └── test_aqoe_pp.py   # 41 structural + logic pytest (no PP required)
```

## Running Tests

```bash
cd aqoe-pp
python -m pytest tests/test_aqoe_pp.py -v
```

No Pipeline Pilot installation required — all tests use mock HTTP transports.

## Authentication

| Key format | Header sent |
|-----------|-------------|
| `aqoe_live_...` or `aqoe_test_...` | `Authorization: Bearer <key>` |
| Any other string | `X-License-Key: <key>` |
| _(empty)_ | No auth header |
