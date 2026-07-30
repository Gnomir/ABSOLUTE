# AQOE KNIME Extension v1.0

KNIME Analytics Platform nodes for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

Drop AQOE screening and ADMET prediction directly into your existing KNIME workflows — no format conversion, no new tools to learn.

## Nodes

### AQOE Screen
**Input:** Table with SMILES column  
**Output:** Same table + `aqoe_probability`, `aqoe_ic50_nm`, `aqoe_qed`, `aqoe_admet_risk`, `aqoe_engine`

### AQOE ADMET
**Input:** Table with SMILES column  
**Output:** Same table + `aqoe_caco2_class`, `aqoe_bcs_class`, `aqoe_bbb_penetrant`, `aqoe_ppb_pct`, `aqoe_half_life_h`, `aqoe_vd_l_kg`, `aqoe_hepato_risk`, `aqoe_overall_risk`, `aqoe_qed`

## Installation

**Requirements:** KNIME Analytics Platform 5.x · Python 3.11+

```bash
# 1. Create conda environment
conda env create -f environment.yml

# 2. In KNIME: File → Preferences → KNIME → Python
#    → Set "Conda environment" to: aqoe_knime_env

# 3. In KNIME: File → Install KNIME Extensions → Local File
#    → Select this directory

# 4. Restart KNIME → nodes appear under AQOE category
```

## Typical workflow

```
File Reader (.sdf/.csv)
        ↓
  SMILES column
        ↓
  AQOE Screen ← [target_protein: ACE2] [api_key: aqoe_live_xxx]
        ↓
  Row Filter  ← [aqoe_qed > 0.5]
        ↓
  AQOE ADMET
        ↓
  Color Manager ← [aqoe_admet_risk = "low" → green]
        ↓
  CSV Writer / Table View
```

## Node settings

| Parameter | Description | Default |
|-----------|-------------|---------|
| SMILES Column | Column containing SMILES strings | (required) |
| Target Protein | Protein target name or PDB ID | (empty) |
| Top Hits | Max compounds to score | 500 |
| Apply Lipinski Filter | Pre-filter by Ro5 | off |
| AQOE Base URL | API server URL | http://localhost:8000 |
| API Key | `aqoe_*` → Bearer; other → X-License-Key | (empty) |
| Request Timeout (s) | HTTP timeout | 120 |

## Authentication

| Key format | Header sent |
|------------|-------------|
| `aqoe_*`   | `Authorization: Bearer <key>` |
| Any other  | `X-License-Key: <key>` |

## Structural validation (no KNIME needed)

```bash
pytest tests/test_aqoe_knime.py -v
```
