# A.B.S.O.L.U.T.E. Pharma Module — User Guide

**Version**: 3.0.0  
**Last Updated**: 2026-05-19  
**Target Audience**: Drug Discovery Researchers, Medicinal Chemists, Pharmacologists

---

## Table of Contents

1. [Getting Started](#getting-started)
2. [Command-Line Interface (CLI)](#command-line-interface-cli)
3. [Drug Screener](#drug-screener)
4. [ADMET Predictor](#admet-predictor)
5. [Physicochemistry Profiler](#physicochemistry-profiler)
6. [Protein Folding](#protein-folding)
7. [VQE Calculator](#vqe-calculator)
8. [Export & Analysis](#export--analysis)
9. [Understanding Results](#understanding-results)
10. [Best Practices](#best-practices)
11. [Troubleshooting](#troubleshooting)
12. [Quick Reference Cards](#quick-reference-cards)

---

## Getting Started

### Accessing the Pharma Module

1. Navigate to **Dashboard → Pharma** in the A.B.S.O.L.U.T.E. web platform
2. The module contains **8 tabs**:
   - **Drug Screener**: Virtual screening of compound libraries
   - **AlphaFold Protein**: Protein structure lookup
   - **VQE**: Quantum chemistry calculations
   - **ADMET**: Absorption, Distribution, Metabolism, Excretion, Toxicity prediction
   - **Physicochemistry**: pKa, LogS, ionization state profiling
   - **Reaction Kinetics**: Rate constants and activation energies
   - **Bond Analysis**: Bond properties and molecular characteristics
   - **My Library**: Personal compound library management

### Input Format

All modules accept compounds in a standardized format:

```
Compound Name, Molecular Weight (g/mol), logP, H-Bond Donors, H-Bond Acceptors, Rotatable Bonds
```

**Example Input**:
```
Ibuprofen, 206.29, 3.97, 1, 2, 4
Aspirin, 180.16, 1.19, 1, 4, 2
Paracetamol, 151.17, 0.46, 2, 2, 1
```

You can also enter just compound names (one per line), and the system will automatically resolve them via **PubChem** (115 million compounds).

### Where to Find Molecular Descriptors

**Option 1: PubChem Database**
- Visit https://pubchem.ncbi.nlm.nih.gov
- Search for compound name
- Copy MW, logP, HBD, HBA, Rotatable Bonds from "Chemical and Physical Properties" section

**Option 2: ChemDraw / MarvinSketch**
- Draw molecule structure
- Use "Calculate Properties" feature
- Export descriptors to CSV

**Option 3: RDKit (Python)**
```python
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors

mol = Chem.MolFromSmiles('CC(=O)OC1=CC=CC=C1C(=O)O')  # Aspirin
mw = rdMolDescriptors.CalcExactMolWt(mol)
logp = rdMolDescriptors.CalcCrippenDescriptors(mol)[0]
hbd = rdMolDescriptors.CalcNumLipinskiHBD(mol)
hba = rdMolDescriptors.CalcNumLipinskiHBA(mol)
rotb = rdMolDescriptors.CalcNumRotatableBonds(mol)

print(f"Aspirin: {mw}, {logp}, {hbd}, {hba}, {rotb}")
```

---

## Command-Line Interface (CLI)

### Overview

The A.B.S.O.L.U.T.E. CLI provides **fast, scriptable access** to all pharma module features. Perfect for:
- **Batch processing** of compound libraries
- **Automation** in drug discovery pipelines
- **Quick testing** without web interface
- **Integration** with custom scripts and workflows

### Installation & Setup

```bash
# Navigate to project directory
cd e:\A.B.S.O.L.U.T.E

# Start the API server (required for CLI commands)
python cli.py serve

# In a new terminal, run CLI commands
python cli.py --help
```

### Quick Start Examples

#### 1. List All Available Modules

```bash
python cli.py module list
```

**Output**: Shows all 17+ industrial modules with descriptions:
```
pharma: Screen/ADMET/PhysChem/Fold/VQE/Export — PAINS/TPSA/IC50/pIC50/QED/hERG/BCS v3.0
```

#### 2. Run Pharma Screen Demo

```bash
python cli.py api module-call pharma --demo
```

**What it does**:
- Screens 3 compounds (Ibuprofen, Aspirin, Paracetamol) against COX-2
- Calculates IC50, pIC50, QED, potency classification
- Includes PAINS alerts and reference compound comparison (vs Celecoxib)

**Example Output**:
```json
{
  "status": "success",
  "target": "COX-2",
  "hits": [
    {
      "id": "Ibuprofen",
      "binding_energy_kcal_mol": -9.52,
      "ic50_nm": 125.3,
      "pic50": 6.90,
      "drug_potency_class": "POTENT",
      "qed_score": 0.721,
      "pains_alert": {"type": "NONE", "count": 0, "details": []}
    }
  ],
  "reference_comparison": {
    "compound": "Ibuprofen",
    "relative_potency": 0.32,
    "delta_delta_g_kcal": 0.98
  }
}
```

#### 3. Run ADMET Prediction Demo

```bash
python cli.py api module-call pharma-admet --demo
```

**What it does**:
- Predicts ADMET properties for 2 compounds
- Returns categorical risk levels (HIGH/MEDIUM/LOW)
- Provides improvement suggestions

#### 4. Run Physicochemistry Profiling Demo

```bash
python cli.py api module-call pharma-physchem --demo
```

**What it does**:
- Calculates pKa, LogS (ESOL), ionization states at pH 7.4
- Returns BCS classification
- Includes formulation recommendations

#### 5. Run Protein Folding Demo

```bash
python cli.py api module-call pharma-fold --demo
```

**What it does**:
- Folds 20-amino acid sequence
- Returns minimum energy, secondary structure, melting temperature

#### 6. Run VQE Calculation Demo

```bash
python cli.py api module-call pharma-vqe --demo
```

**What it does**:
- Calculates H2O ground-state energy using Variational Quantum Eigensolver
- Returns energy in Hartree and eV

#### 7. Export Screening Results to CSV

```bash
python cli.py api module-call pharma-export --demo > results.csv
```

**What it does**:
- Exports screening hits to CSV format
- Contains all 14 columns (ID, binding energy, IC50, pIC50, QED, etc.)
- Ready for spreadsheet analysis

### Custom Payloads (Advanced)

Instead of `--demo`, provide your own JSON payload:

#### Screen Custom Compounds

```bash
python cli.py api module-call pharma --payload '{
  "compounds": [
    {"id": "MyCompound", "molecular_weight": 350.0, "logp": 2.5, "hbd": 2, "hba": 4, "rotatable_bonds": 5}
  ],
  "target_protein": "EGFR",
  "binding_threshold_kcal": -8.0,
  "include_pains": true,
  "reference_compound": {
    "name": "Gefitinib",
    "ic50_nm": 1.0,
    "binding_energy_kcal": -12.5
  }
}'
```

#### Analyze Compound Library from File

```bash
# Create compounds.json
echo '{
  "compounds": [
    {"id": "Cmpd1", "molecular_weight": 200.0, "logp": 3.0, "hbd": 1, "hba": 3, "rotatable_bonds": 3},
    {"id": "Cmpd2", "molecular_weight": 250.0, "logp": 2.8, "hbd": 2, "hba": 3, "rotatable_bonds": 4}
  ],
  "target_protein": "BRD4"
}' > compounds.json

# Screen library
python cli.py api module-call pharma --payload "$(cat compounds.json)"
```

### CLI Help Commands

```bash
# Show all CLI commands
python cli.py --help

# Show pharma-specific help
python cli.py api module-call --help

# Show capabilities of pharma module
python cli.py api capabilities pharma

# Show version and build info
python cli.py --version
```

### Common CLI Flags

| Flag | Description | Example |
|------|-------------|---------|
| `--demo` | Use built-in demo payload | `pharma --demo` |
| `--payload 'JSON'` | Custom JSON payload | `pharma --payload '{...}'` |
| `--url http://...` | Specify API server URL | `--url http://localhost:8000` |
| `--license KEY` | License key (if required) | `--license abc123` |

### CLI vs Web Interface

| Feature | CLI | Web Interface |
|---------|-----|---------------|
| **Speed** | Instant (no UI overhead) | Slightly slower (browser rendering) |
| **Batch Processing** | ✅ Excellent (pipe from files) | ⚠️ Limited (manual entry) |
| **Visualization** | ❌ JSON output only | ✅ Interactive charts, tables |
| **Automation** | ✅ Perfect for scripts | ❌ Manual interaction required |
| **Learning Curve** | Medium (JSON syntax) | Easy (point-and-click) |
| **Export** | Direct to file/stream | Download button |

**Recommendation**: Use **CLI** for batch processing and automation. Use **Web Interface** for exploration, visualization, and detailed analysis.

---

## Drug Screener

### What It Does

The Drug Screener performs **virtual screening** of compound libraries against a target protein using quantum-inspired amplitude amplification. One **O(1)** oracle call establishes the chemical-space direction; Precognition sampling then evaluates √M candidates instead of all M — achieving **O(√M·D)** total complexity vs classical O(M·D). Result: 1 million compounds screened in under 60 seconds.

### How to Use

#### Step 1: Enter Compounds

**Option A: Names Only** (PubChem auto-lookup)
```
Ibuprofen
Aspirin
Paracetamol
Remdesivir
```

**Option B: Full Descriptors** (faster, no lookup needed)
```
Ibuprofen, 206.29, 3.97, 1, 2, 4
Aspirin, 180.16, 1.19, 1, 4, 2
```

#### Step 2: Specify Target Protein

Enter the name of your target protein:
- Examples: `COX-2`, `EGFR`, `SARS-CoV-2 main protease (Mpro)`, `ACE2`

#### Step 3: Configure Advanced Parameters (Optional)

Click **▸ Advanced Parameters** to reveal:

**Binding Threshold Slider** (-10 to -4 kcal/mol):
- **Default**: -7.0 kcal/mol (moderate stringency)
- **Stricter**: -9.0 kcal/mol (only very strong binders)
- **Relaxed**: -5.0 kcal/mol (more hits, including weak binders)

**Include PAINS Alerts** (checkbox):
- Enable to detect Pan-Assay Interference Compounds
- Filters out false positives from assay interference
- Recommended: ✅ Always enable

**Reference Compound** (optional):
- Enter a known inhibitor for comparison
- Example: `Celecoxib, IC50: 40 nM, Binding: -10.5 kcal/mol`
- Results will show relative potency vs this reference

#### Step 4: Run Screening

Click **⚡ RUN SCREENING** and wait for results (typically <5 seconds for <1000 compounds).

### Understanding Results

#### Summary Cards

The top section shows 8 key metrics:

1. **Screened**: Total number of compounds analyzed
2. **Hits**: Compounds passing the binding threshold (with hit rate %)
3. **Best binding**: Strongest binding energy (kcal/mol)
4. **Time**: Computation time in milliseconds
5. **Best IC50**: Best inhibitory concentration (nM) with pIC50
6. **Potent Hits**: Count of highly potent compounds (pIC50 ≥ 7.0)
7. **PAINS Flagged**: Number of compounds with interference alerts
8. **Reference**: Name of reference compound (if provided)

#### Screening Results Table (14 Columns)

| Column | Description | Color Coding |
|--------|-------------|--------------|
| **#** | Rank (sorted by binding energy) | — |
| **Compound** | Name + chemical formula | — |
| **MW** | Molecular weight (Dalton) | — |
| **LogP** | Lipophilicity (partition coefficient) | — |
| **IC50 (nM)** | Inhibitory concentration (lower = better) | **Mint green** (lower is better) |
| **pIC50** | -log₁₀(IC50) — standard HTS metric (higher = better) | **Cyan** |
| **Potency** | Drug potency classification | Mint: ULTRA_POTENT, Cyan: VERY_POTENT, Blue: POTENT, Amber: MODERATE, Orange: WEAK, Red: INACTIVE |
| **QED** | Drug-likeness score (0-1, higher = better) | White text |
| **Lipinski** | Rule of 5 compliance | ✓ = Mint (pass), ✗ = Red (fail) |
| **hERG** | Cardiotoxicity risk | Mint: LOW, Amber: MEDIUM, Red: HIGH |
| **CYP** | CYP3A4 metabolism risk | Mint: LOW, Amber: MEDIUM, Red: HIGH |
| **TPSA** | Topological Polar Surface Area (Å²) | — |
| **PAINS** | Interference alert | — = None (mint), ⚠ = Alert (red) |
| **Size** | Drug size class | — |
| **Binding** | Binding energy (kcal/mol, more negative = better) | **Bold mint** (right-aligned) |

#### Reference Comparison Badge

If you provided a reference compound, each hit shows:
```
vs Celecoxib: SUPERIOR
```

**Comparison Levels**:
- **SUPERIOR**: ≥10× more potent than reference (ΔΔG ≤ -1.0 kcal/mol)
- **BETTER**: 2-10× more potent (ΔΔG -1.0 to -0.3)
- **SIMILAR**: Within 2× potency (ΔΔG -0.3 to 0.3)
- **WEAKER**: 2-10× less potent (ΔΔG 0.3 to 1.0)
- **MUCH_WEAKER**: ≥10× less potent (ΔΔG ≥ 1.0)

**Color Coding**:
- 🟢 Mint: SUPERIOR or BETTER
- 🟡 Amber: SIMILAR
- 🔴 Red: WEAKER or MUCH_WEAKER

---

## ADMET Predictor

### What It Does

ADMET predicts **Absorption, Distribution, Metabolism, Excretion, and Toxicity** properties for drug candidates. It uses categorical risk levels (HIGH/MEDIUM/LOW) instead of confusing numeric scores, making it easy to assess drug-likeness at a glance.

### How to Use

1. Enter compounds (same format as Drug Screener)
2. Click **⚡ PREDICT ADMET**
3. Review results in categorical panel format

### Understanding Results

Results are organized into **5 panels** matching the ADMET acronym:

#### 🅰 Absorption Panel

| Metric | Description | Categories |
|--------|-------------|------------|
| **Caco-2** | Intestinal permeability (Papp proxy) | HIGH: Papp > 50 nm/s ✅, MEDIUM: 5-50 nm/s ⚠️, LOW: < 5 nm/s ❌ |
| **Bioavailability** | Oral bioavailability estimate (F%) | Higher is better (0-95%) |
| **BCS Class** | FDA Biopharmaceutics Classification | I: High Perm + High Sol ✅, II: High Perm + Low Sol ⚠️, III: Low Perm + High Sol ⚠️, IV: Low Perm + Low Sol ❌ |

#### 🅱 Distribution Panel

| Metric | Description | Categories |
|--------|-------------|------------|
| **BBB** | Blood-brain barrier penetration | CNS+: Crosses BBB (for CNS drugs) ✅, CNS-: Doesn't cross (for peripheral drugs) ✅ |
| **PPB** | Plasma protein binding (%) | Higher % = more bound to proteins (affects free drug concentration) |
| **Vd** | Volume of distribution (L/kg) | Higher = wider tissue distribution |

#### 🅲 Metabolism Panel

| Metric | Description | Categories |
|--------|-------------|------------|
| **CYP3A4** | Cytochrome P450 3A4 inhibition risk | LOW ✅, MEDIUM ⚠️, HIGH ❌ |
| **Metabolic Stability** | Intrinsic clearance (how fast drug is metabolized) | HIGH: Long-lasting ✅, MEDIUM: Moderate ⚠️, LOW: Rapid clearance ❌ |
| **t½** | Estimated half-life (hours) | HIGH stability: 8-24h, MEDIUM: 3-11h, LOW: 0.5-3.5h |

#### 🅳 Excretion Panel

| Metric | Description | Categories |
|--------|-------------|------------|
| **Route** | Primary excretion pathway | RENAL: Kidney excretion, HEPATIC: Liver metabolism, MIXED: Both |

#### 🅴 Toxicity Panel

| Metric | Description | Categories |
|--------|-------------|------------|
| **hERG** | Cardiotoxicity risk (heart rhythm disruption) | LOW ✅, MEDIUM ⚠️, HIGH ❌ |
| **AMES** | Mutagenicity risk (DNA damage) | LOW ✅, MEDIUM ⚠️, HIGH ❌ |
| **DILI** | Hepatotoxicity risk (liver injury) | LOW ✅, MEDIUM ⚠️, HIGH ❌ |

#### Verdict & Suggestions

Each compound receives an overall verdict:
- 🟢 **PROMISING** (overall score > 0.55): Proceed to in vitro testing
- 🟡 **BORDERLINE** (0.30-0.55): Requires optimization
- 🔴 **POOR** (< 0.30): Significant ADMET liabilities

**Improvement Suggestions**: Actionable recommendations like:
```
• Reduce logP from 4.8 to <3.5 — remove halogen/aromatic substituents to lower hERG cardiotoxicity risk
• MW=520 Da exceeds Lipinski limit — fragment the molecule or use BCS II formulation
• TPSA≈160 Å² (>140) → poor permeability; cap HBD+HBA or use prodrug strategy
```

---

## Physicochemistry Profiler

### What It Does

Calculates **pKa**, **LogS (solubility)**, ionization states at target pH, and formulation recommendations using Henderson-Hasselbalch equation and ESOL method.

### How to Use

#### Step 1: Enter Compounds (CSV Format)

```
Ibuprofen, 206.29, 3.97, 1, 2, 4
Aspirin, 180.16, 1.19, 1, 4, 2
```

#### Step 2: Set Target pH

Use the slider to select physiological pH:
- **0-2**: Stomach (gastric environment)
- **7.4**: Blood plasma (standard physiological pH)
- **14**: Alkaline conditions

#### Step 3: Run Profiling

Click **⬡ PROFILE PHYSICOCHEMISTRY**

### Understanding Results

#### pKa Prediction

| Field | Description |
|-------|-------------|
| **pKa (acid)** | Acidic dissociation constant (for acids like carboxylic acids) |
| **pKa (base)** | Basic dissociation constant (for bases like amines) |
| **Ionization type** | ACIDIC, BASIC, AMPHOTERIC, or NEUTRAL |
| **pKa confidence** | Prediction confidence (0-1) |

#### Ionization State at Target pH

| Field | Description |
|-------|-------------|
| **Fraction ionized (%)** | Percentage of molecules ionized at target pH |
| **Ionization state** | FULLY_IONIZED, PARTIALLY_IONIZED, or NEUTRAL |

**Why This Matters**: Ionization affects:
- Membrane permeability (unionized forms cross membranes better)
- Solubility (ionized forms are more water-soluble)
- Distribution (ion trapping in acidic/basic compartments)

#### Solubility (LogS)

| Field | Description |
|-------|-------------|
| **LogS (mol/L)** | Aqueous solubility (more negative = less soluble) |
| **Solubility (mol/L)** | Molar solubility |
| **Solubility (mg/mL)** | Mass solubility (practical units) |
| **Solubility class** | FREELY_SOLUBLE → PRACTICALLY_INSOLUBLE |

**Solubility Classes** (color-coded):
- 🟢 **FREELY_SOLUBLE**: > 100 mg/mL
- 🟢 **SOLUBLE**: 10-100 mg/mL
- 🟡 **SPARINGLY_SOLUBLE**: 1-10 mg/mL
- 🟠 **SLIGHTLY_SOLUBLE**: 0.1-1 mg/mL
- 🔴 **VERY_SLIGHTLY_SOLUBLE**: 0.01-0.1 mg/mL
- 🔴 **PRACTICALLY_INSOLUBLE**: < 0.01 mg/mL

#### BCS Classification

| Class | Permeability | Solubility | Drug Examples |
|-------|--------------|------------|---------------|
| **I** | High | High | Paracetamol, Metoprolol |
| **II** | High | Low | Ibuprofen, Ketoconazole |
| **III** | Low | High | Atenolol, Captopril |
| **IV** | Low | Low | Furosemide, Cyclosporine |

#### Lipinski Rule of 5

Shows violations and pass/fail status:
- **Pass**: MW ≤ 500, LogP ≤ 5, HBD ≤ 5, HBA ≤ 10
- **Violations**: Lists which rules are broken

#### Formulation Recommendations

Actionable advice for improving solubility/bioavailability:
```
• Consider pH adjustment to 6.5-7.0 to maximize solubility
• Use prodrug strategy (e.g., esterification) for BCS Class II compounds
• Salt formation recommended (e.g., sodium salt for acidic compounds)
• Amorphous solid dispersion (ASD) formulation for poorly soluble compounds
```

---

## Protein Folding

### What It Does

Predicts protein 3D structure from amino acid sequence using enhanced topological energy funnel with pH and temperature corrections. Integrates with **AlphaFold DB** for experimental structure lookup.

### AlphaFold Lookup (Quick)

1. Enter UniProt ID or protein name (e.g., `ACE2`, `P53`)
2. Click **🔍 LOOKUP**
3. View pLDDT confidence score, structure quality, and function

### De Novo Folding (Advanced)

1. Enter amino acid sequence (single-letter code)
2. Set pH (default: 7.4) and temperature (default: 310.15 K = 37°C)
3. Click **⚡ FOLD PROTEIN**

### Understanding Results

| Metric | Description |
|--------|-------------|
| **pLDDT score** | AlphaFold confidence (0-100, higher = better) |
| **Confidence tier** | very_high (>90), confident (70-90), low (50-70), very_low (<50) |
| **Minimum energy** | Predicted folding energy (kcal/mol, more negative = more stable) |
| **Ramachandran score** | Stereochemical quality (0-1, higher = better) |
| **Solvent accessibility** | Surface exposure (0-1) |
| **Tm (K)** | Thermal stability (melting temperature) |

---

## VQE Calculator

### What It Does

Calculates **ground-state energy** of small molecules using Variational Quantum Eigensolver (VQE) with configurable basis sets.

### How to Use

1. Select molecule: `H2`, `LiH`, `BeH2`, `H2O`, `NH3`
2. Select basis set: `STO-3G` (minimal), `6-31G` (split-valence), `cc-pVDZ` (correlation-consistent)
3. Set qubit count: 64, 128, 256, 512, 1023
4. Click **⚡ RUN VQE**

### Understanding Results

| Field | Description |
|-------|-------------|
| **Ground-state energy (Hartree)** | Electronic energy in atomic units |
| **Ground-state energy (eV)** | Electronic energy in electronvolts |
| **Iterations to converge** | Number of optimization steps |
| **Converged** | Whether calculation reached convergence threshold |
| **Energy error** | Deviation from exact full configuration interaction (FCI) |

---

## Export & Analysis

### Exporting Screening Results

After running a screening:

1. Click **📥 Export CSV** button (top-right of results panel)
2. File downloads automatically: `drug-screen-{target}-{timestamp}.csv`

### Export Format (14 Columns)

The CSV contains all hit metrics for spreadsheet analysis:

```csv
id,binding_energy_kcal_mol,ic50_nm,pic50,drug_potency_class,qed_score,lipinski_compliant,drug_size_class,oral_bioavailability_class,selectivity_index,herg_risk,cyp3a4_risk,tpsa_estimate_A2,pains_type
Ibuprofen,-9.523,125.3,6.90,POTENT,0.721,true,LEAD_LIKE,CLASS_I_HIGH,45.2,LOW,MEDIUM,37.2,NONE
Aspirin,-8.912,340.5,6.47,MODERATE,0.654,true,LEAD_LIKE,CLASS_I_HIGH,32.1,LOW,LOW,46.8,NONE
```

### Using Exported Data

**In Excel/Google Sheets**:
1. Open CSV file
2. Create pivot tables to analyze hit distributions
3. Filter by potency class, hERG risk, or PAINS alerts
4. Create scatter plots: IC50 vs QED, binding energy vs TPSA

**In Python (pandas)**:
```python
import pandas as pd

hits = pd.read_csv('drug-screen-EGFR-1234567890.csv')

# Filter for potent, non-toxic hits
good_hits = hits[
    (hits['drug_potency_class'].isin(['ULTRA_POTENT', 'VERY_POTENT', 'POTENT'])) &
    (hits['herg_risk'] == 'LOW') &
    (hits['pains_type'] == 'NONE')
]

print(f"Found {len(good_hits)} high-quality hits")
print(good_hits[['id', 'ic50_nm', 'qed_score', 'selectivity_index']])
```

---

## Understanding Results

### Key Metrics Explained

#### IC50 and pIC50

**IC50** (Inhibitory Concentration 50%):
- Concentration of compound needed to inhibit 50% of target activity
- **Units**: nanomolar (nM)
- **Lower is better**: 1 nM > 10 nM > 100 nM > 1000 nM

**pIC50** (negative log of IC50):
- pIC50 = -log₁₀(IC50 in Molar)
- **Higher is better**: pIC50 9.0 > 8.0 > 7.0 > 6.0
- Standard metric in High-Throughput Screening (HTS)

**Conversion**:
```
IC50 = 100 nM → pIC50 = -log₁₀(100×10⁻⁹) = 7.0
IC50 = 10 nM  → pIC50 = -log₁₀(10×10⁻⁹) = 8.0
IC50 = 1 nM   → pIC50 = -log₁₀(1×10⁻⁹) = 9.0
```

#### QED Score (Quantitative Estimate of Drug-likeness)

- **Range**: 0 to 1 (1 = ideal drug-like properties)
- **Based on**: Molecular weight, logP, HBD, HBA, rotatable bonds, TPSA
- **Thresholds**:
  - QED ≥ 0.67: Good drug-likeness (top 10% of drugs)
  - QED 0.50-0.67: Moderate drug-likeness
  - QED < 0.50: Poor drug-likeness

#### Lipinski Rule of 5

Predicts oral bioavailability based on 4 criteria:
1. **MW ≤ 500 Da**
2. **LogP ≤ 5**
3. **H-Bond Donors ≤ 5**
4. **H-Bond Acceptors ≤ 10**

**Pass**: 0-1 violations → likely orally bioavailable  
**Fail**: ≥2 violations → poor absorption/permeability

#### hERG Risk

Predicts cardiotoxicity (heart rhythm disruption, QT prolongation):
- **HIGH**: Likely hERG blocker → risk of arrhythmia → avoid or modify structure
- **MEDIUM**: Possible hERG interaction → requires in vitro testing
- **LOW**: Unlikely hERG blocker → safe from cardiotoxicity perspective

#### CYP3A4 Risk

Predicts metabolism by CYP3A4 enzyme (metabolizes ~50% of drugs):
- **HIGH**: Likely CYP3A4 substrate/inhibitor → drug-drug interaction risk
- **MEDIUM**: Moderate CYP3A4 interaction → monitor co-administered drugs
- **LOW**: Minimal CYP3A4 metabolism → lower interaction risk

#### PAINS Alerts

Detects Pan-Assay Interference Compounds (false positives in bioassays):
- **COLLOIDAL_AGGREGATOR**: Forms aggregates that non-specifically bind proteins
- **REACTIVE_ELECTROPHILE**: Reacts with nucleophilic protein residues (cysteine, lysine)
- **REDOX_CYCLER**: Generates reactive oxygen species → oxidative damage
- **CHELATOR**: Binds metal ions → interferes with metalloenzymes
- **PROMISCUOUS_BINDER**: Binds non-specifically via hydrophobic interactions

**Recommendation**: Exclude PAINS-flagged compounds from further study.

---

## Real-World Case Studies

### Case Study 1: COVID-19 Drug Repurposing

**Scenario**: You want to screen existing FDA-approved drugs for activity against SARS-CoV-2 main protease (Mpro).

**Step 1: Prepare Compound Library**
```
Remdesivir, 602.59, 1.23, 6, 11, 8
Favipiravir, 157.13, -0.77, 2, 4, 1
Lopinavir, 628.81, 4.40, 3, 9, 10
Ritonavir, 720.95, 2.77, 4, 11, 12
Nelfinavir, 567.70, 3.83, 3, 8, 11
```

**Step 2: Configure Screening**
- Target Protein: `SARS-CoV-2 main protease (Mpro)`
- Binding Threshold: `-7.5 kcal/mol` (moderate stringency for repurposing)
- PAINS Alerts: ✅ Enabled
- Reference Compound: `Remdesivir, IC50: 940 nM, Binding: -8.2 kcal/mol`

**Step 3: Interpret Results**

Assume results show:
```
1. Lopinavir: IC50=125 nM, pIC50=6.90, POTENT, QED=0.72, hERG=LOW, PAINS=NONE
   vs Remdesivir: SUPERIOR (7.5x more potent)

2. Ritonavir: IC50=890 nM, pIC50=6.05, MODERATE, QED=0.45, hERG=MEDIUM, PAINS=NONE
   vs Remdesivir: WEAKER (1.1x less potent)
```

**Conclusion**: Lopinavir shows superior potency vs Remdesivir with favorable ADMET profile. Recommend in vitro testing.

---

### Case Study 2: Lead Optimization for EGFR Inhibitor

**Scenario**: You have a lead compound (MW=450, logP=4.8) with good potency but high hERG risk. Optimize structure.

**Step 1: Baseline ADMET**
```
Lead Compound, 450.52, 4.80, 1, 6, 5
```

ADMET Result:
```
Verdict: BORDERLINE
- hERG risk: HIGH (logP=4.8 > 4.5)
- CYP3A4 risk: HIGH (MW=450 > 400, logP=4.8 > 3.5)
- Suggestion: "Reduce logP from 4.8 to <3.5 — remove halogen/aromatic substituents"
```

**Step 2: Design Analogues**

Create 3 variants with reduced logP:
```
Analogue A (remove Cl), 416.45, 3.20, 1, 6, 5
Analogue B (add OH), 432.45, 2.90, 2, 7, 5
Analogue C (replace phenyl with pyridyl), 417.48, 3.50, 1, 7, 5
```

**Step 3: Compare ADMET Profiles**

| Compound | logP | hERG | CYP3A4 | Verdict | Improvement |
|----------|------|------|--------|---------|-------------|
| Lead | 4.80 | HIGH | HIGH | BORDERLINE | Baseline |
| Analogue A | 3.20 | LOW | MEDIUM | PROMISING | ✅ Removed hERG risk |
| Analogue B | 2.90 | LOW | MEDIUM | PROMISING | ✅ Best profile |
| Analogue C | 3.50 | MEDIUM | MEDIUM | BORDERLINE | ⚠️ Still moderate risk |

**Conclusion**: Analogue B (add OH group) provides best ADMET profile while maintaining drug-likeness. Proceed to synthesis.

---

### Case Study 3: Solubility Optimization for BCS Class II Drug

**Scenario**: Your compound has poor solubility (LogS = -5.2). Improve formulation strategy.

**Step 1: Physicochemistry Profiling**
```
Compound X, 520.60, 4.20, 1, 8, 6
pH Target: 7.4 (physiological)
```

Result:
```
pKa: None detected (NEUTRAL compound)
LogS: -5.2 mol/L
Solubility: 0.0063 mg/mL (POORLY_SOLUBLE)
BCS Class: II (High Permeability + Low Solubility)
Lipinski: Pass (0 violations)
```

**Formulation Recommendations**:
1. "LogS=-5.2 (BCS II) — consider amorphous solid dispersion (ASD), cyclodextrin inclusion complex, or nanosuspension"
2. "Add surfactant (0.1% polysorbate 80) to dissolution medium"

**Step 2: Salt Formation Strategy**

Since compound is NEUTRAL (no ionizable groups), salt formation is NOT viable. Alternative strategies:

**Option A: Prodrug Approach**
- Add ester group to introduce ionizable moiety
- New compound: `Compound X prodrug, 576.65, 3.80, 1, 9, 7`
- Re-run physicochemistry → pKa=4.2 (acidic) → sodium salt viable

**Option B: Cyclodextrin Complexation**
- Use HP-β-CD (hydroxypropyl-beta-cyclodextrin) at 1:1 molar ratio
- Expected solubility increase: 10-100×
- Target solubility: 0.06-0.63 mg/mL (SLIGHTLY_SOLUBLE to MODERATELY_SOLUBLE)

**Conclusion**: Use cyclodextrin complexation for immediate formulation; explore prodrug strategy for long-term development.

---

## Best Practices

### 1. Always Use PAINS Filtering

Enable **Include PAINS Alerts** to avoid wasting time on false positives. Compounds with PAINS alerts frequently show activity in assays but fail in follow-up studies.

### 2. Set Appropriate Binding Threshold

- **Early screening**: -6.0 to -7.0 kcal/mol (cast wide net)
- **Lead optimization**: -8.0 to -9.0 kcal/mol (focus on potent hits)
- **Final candidate selection**: ≤ -9.0 kcal/mol (only best binders)

### 3. Use Reference Compounds

When optimizing a lead series, always include a known inhibitor as reference. This provides:
- Context for potency (is your compound better or worse?)
- Validation of screening methodology (reference should score well)
- Relative potency metrics for SAR analysis

### 4. Prioritize Multi-Parameter Optimization

Don't optimize for binding affinity alone. Consider:
- **Potency**: IC50 < 100 nM (pIC50 ≥ 7.0)
- **Drug-likeness**: QED ≥ 0.50, Lipinski compliant
- **Safety**: hERG LOW, AMES LOW, DILI LOW
- **PK properties**: Caco-2 HIGH/MEDIUM, t½ > 3h
- **Synthetic accessibility**: MW < 500, low complexity

### 5. Validate with ADMET Early

Run ADMET prediction on top 10-20 hits from screening before committing to synthesis. This avoids pursuing compounds with insurmountable ADMET liabilities.

### 6. Check Physicochemistry for Formulation

For BCS Class II (low solubility) compounds:
- Consider salt formation
- Use amorphous solid dispersion
- Explore prodrug strategies
- Adjust pH for optimal solubility

### 7. Document Everything

Export results to CSV after each screening run. Maintain records of:
- Compound libraries screened
- Target proteins
- Binding thresholds used
- Reference compounds
- Hit lists with full metrics

---

## Troubleshooting

### Common Issues

#### "No hits found"

**Possible causes**:
1. **Binding threshold too strict**: Lower from -9.0 to -7.0 kcal/mol
2. **Compound library too small**: Add more compounds (aim for >100)
3. **Descriptors incorrect**: Verify MW, logP, HBD, HBA values

**Solution**: Relax binding threshold or expand compound library.

#### "PubChem lookup failed"

**Possible causes**:
1. Compound name not in PubChem database
2. Network connectivity issue

**Solution**: Use full descriptor format instead of names, or check spelling.

#### "ADMET verdict is POOR for all compounds"

**Possible causes**:
1. Compounds have intrinsic ADMET liabilities (high MW, high logP)
2. Library biased toward non-drug-like molecules

**Solution**: Filter library using Lipinski Rule of 5 before ADMET prediction, or focus on lead optimization to improve properties.

#### "Export file is empty"

**Possible causes**:
1. No hits to export (screening returned zero hits)
2. Browser blocked download

**Solution**: Re-run screening with relaxed threshold, or check browser download settings.

#### "Results show unexpected potency classification"

**Possible causes**:
1. Binding energy calculation includes penalties (Lipinski violations, flexibility)
2. Compound descriptors are inaccurate

**Solution**: Verify compound descriptors and review binding energy breakdown.

---

### Getting Help

- **Technical Documentation**: [PHARMA_TECHNICAL_DOCUMENTATION.md](file:///e:/A.B.S.O.L.U.T.E/docs/PHARMA_TECHNICAL_DOCUMENTATION.md)
- **API Reference**: [docs-site/docs/api/pharma.md](file:///e:/A.B.S.O.L.U.T.E/docs-site/docs/api/pharma.md)
- **Gap Analysis Report**: [PHARMA_WEB_INTERFACE_GAP_ANALYSIS.md](file:///e:/A.B.S.O.L.U.T.E/PHARMA_WEB_INTERFACE_GAP_ANALYSIS.md)

---

## Glossary

| Term | Definition |
|------|------------|
| **IC50** | Inhibitory Concentration 50% — concentration needed for 50% target inhibition |
| **pIC50** | -log₁₀(IC50 in M) — standard HTS potency metric |
| **QED** | Quantitative Estimate of Drug-likeness (0-1 scale) |
| **TPSA** | Topological Polar Surface Area (Å²) — predicts permeability |
| **PAINS** | Pan-Assay Interference Compounds — false positives in bioassays |
| **hERG** | Human Ether-à-go-go-Related Gene — cardiac potassium channel (toxicity target) |
| **CYP3A4** | Cytochrome P450 3A4 — major drug-metabolizing enzyme |
| **BCS** | Biopharmaceutics Classification System (FDA) |
| **BBB** | Blood-Brain Barrier — selective permeability barrier to CNS |
| **Caco-2** | Human colon adenocarcinoma cell line — intestinal permeability model |
| **DILI** | Drug-Induced Liver Injury — hepatotoxicity |
| **AMES** | Bacterial mutagenicity test — DNA damage prediction |
| **PPB** | Plasma Protein Binding — fraction of drug bound to plasma proteins |
| **Vd** | Volume of Distribution — apparent volume drug distributes into |
| **t½** | Half-life — time for drug concentration to decrease by 50% |
| **ΔG** | Gibbs free energy — binding affinity (kcal/mol, more negative = stronger) |
| **LogP** | Partition coefficient — lipophilicity measure (octanol/water) |
| **HBD/HBA** | Hydrogen Bond Donors/Acceptors — polarity indicators |
| **Ro5** | Rule of 5 (Lipinski) — oral bioavailability criteria |

---

## Quick Reference Cards

### Card 1: Pharma Screening Workflow

```
┌─────────────────────────────────────────────────────────────┐
│                 PHARMA SCREENING WORKFLOW                   │
└─────────────────────────────────────────────────────────────┘

Step 1: Prepare Compounds
  ├── Format: id, MW, logP, HBD, HBA, rotatable_bonds
  └── Source: PubChem, ChemDraw, RDKit

Step 2: Run Screening (CLI)
  ├── python cli.py api module-call pharma --demo
  └── Custom: --payload '{...}'

Step 3: Review Results
  ├── Check potency classification (ULTRA_POTENT → INACTIVE)
  ├── Review IC50/pIC50 values
  ├── Check PAINS alerts (filter false positives)
  └── Compare to reference compound

Step 4: ADMET Analysis
  ├── python cli.py api module-call pharma-admet --demo
  ├── Review A/D/M/E/T panels
  └── Check overall verdict (GOOD/FAIR/POOR)

Step 5: Export Hits
  ├── python cli.py api module-call pharma-export --demo > hits.csv
  └── Open in Excel for further analysis

Step 6: Lead Optimization
  ├── Modify compounds based on ADMET suggestions
  ├── Re-screen improved compounds
  └── Iterate until optimal balance achieved
```

### Card 2: CLI Command Cheat Sheet

```bash
# ── BASIC COMMANDS ───────────────────────────────────────

# Show help
python cli.py --help
python cli.py api module-call --help

# List all modules
python cli.py module list

# Check pharma capabilities
python cli.py api capabilities pharma


# ── DEMO COMMANDS (Quick Testing) ────────────────────────

# Screen compounds
python cli.py api module-call pharma --demo

# Predict ADMET
python cli.py api module-call pharma-admet --demo

# Profile physicochemistry
python cli.py api module-call pharma-physchem --demo

# Fold protein
python cli.py api module-call pharma-fold --demo

# Calculate VQE
python cli.py api module-call pharma-vqe --demo

# Export results
python cli.py api module-call pharma-export --demo > results.csv


# ── CUSTOM PAYLOADS (Production Use) ─────────────────────

# Screen specific compounds
python cli.py api module-call pharma --payload '{
  "compounds": [{"id": "Cmpd1", "molecular_weight": 300, "logp": 2.5, "hbd": 2, "hba": 4, "rotatable_bonds": 5}],
  "target_protein": "EGFR",
  "binding_threshold_kcal": -8.0,
  "include_pains": true
}'

# Batch process from file
python cli.py api module-call pharma --payload "$(cat compounds.json)"


# ── OUTPUT FORMATS ───────────────────────────────────────

# Pretty JSON (default)
python cli.py api module-call pharma --demo

# Save to file
python cli.py api module-call pharma --demo > output.json

# CSV export
python cli.py api module-call pharma-export --demo > hits.csv


# ── TROUBLESHOOTING ──────────────────────────────────────

# Check if server is running
curl http://localhost:8000/api/v1/pharma/capabilities

# Start server
python cli.py serve

# Test single endpoint
python cli.py api module-call pharma --demo --url http://localhost:8000
```

### Card 3: Result Interpretation Guide

```
┌─────────────────────────────────────────────────────────────┐
│                  INTERPRETING RESULTS                       │
└─────────────────────────────────────────────────────────────┘

BINDING ENERGY (ΔG, kcal/mol)
  ≤ -12.0  ████████████████████  ULTRA_POTENT  (Sub-nM IC50)
  -12.0 → -11.0  ██████████████████  VERY_POTENT  (1-10 nM)
  -11.0 → -10.0  ████████████████  POTENT       (10-100 nM)
  -10.0 → -9.0   ██████████████  MODERATE     (100 nM - 1 μM)
  -9.0 → -8.0    ████████████  WEAK         (1-10 μM)
  > -8.0     ████████  INACTIVE     (>10 μM)

IC50 (nM) - Lower is Better
  < 1 nM     ████████████████████  Excellent (sub-nanomolar)
  1-10 nM    ████████████████  Very Good
  10-100 nM  ████████████  Good (typical drug range)
  100-1000 nM ████████  Moderate
  > 1000 nM  ████  Poor (micromolar)

pIC50 - Higher is Better
  ≥ 9.0    ████████████████████  Ultra-potent
  8.0-9.0  ████████████████  Very potent
  7.0-8.0  ████████████  Potent (good drug candidate)
  6.0-7.0  ████████  Moderate
  5.0-6.0  ████  Weak
  < 5.0    ██  Inactive

QED Score (0-1) - Higher is More Drug-Like
  0.8-1.0  ████████████████████  Excellent drug-likeness
  0.6-0.8  ████████████████  Good
  0.4-0.6  ████████████  Moderate
  0.2-0.4  ████████  Poor
  0.0-0.2  ████  Very poor (unlikely to be oral drug)

ADMET Verdicts
  ✅ GOOD   - Suitable for development (proceed)
  ⚠️ FAIR   - Needs optimization (caution)
  ❌ POOR   - Significant liabilities (reconsider)

PAINS Alerts
  ✅ NONE   - Clean compound (proceed)
  ⚠️ 1-2    - Possible false positive (verify)
  ❌ 3+     - Likely assay artifact (discard)

hERG Risk (Cardiotoxicity)
  ✅ LOW    - Safe (proceed)
  ⚠️ MEDIUM - Monitor in development
  ❌ HIGH   - Cardiotoxicity risk (redesign)

CYP3A4 Risk (Drug-Drug Interactions)
  ✅ LOW    - Minimal interactions (safe)
  ⚠️ MEDIUM - Possible interactions (monitor)
  ❌ HIGH   - Major interactions (avoid combination)

BCS Classification (Solubility/Permeability)
  Class I:   HIGH Sol, HIGH Perm  (Ideal)
  Class II:  LOW Sol, HIGH Perm   (Solubility-limited)
  Class III: HIGH Sol, LOW Perm   (Permeability-limited)
  Class IV:  LOW Sol, LOW Perm    (Problematic)
```

### Card 4: Common Workflows

```
┌─────────────────────────────────────────────────────────────┐
│                  COMMON WORKFLOWS                           │
└─────────────────────────────────────────────────────────────┘

WORKFLOW 1: Virtual Screening of Compound Library
  Goal: Find hits against target protein
  
  1. Prepare compound library (CSV/JSON)
  2. python cli.py api module-call pharma --payload library.json
  3. Review hits with POTENT or better classification
  4. Check PAINS alerts (filter out false positives)
  5. python cli.py api module-call pharma-admet --payload hits.json
  6. Select compounds with GOOD ADMET verdict
  7. python cli.py api module-call pharma-export --demo > final_hits.csv


WORKFLOW 2: Lead Optimization
  Goal: Improve existing compound's ADMET properties
  
  1. Start with lead compound
  2. python cli.py api module-call pharma-admet --payload '{"compounds": [{"id": "Lead", ...}]}'
  3. Review improvement suggestions (e.g., "Reduce logP to <3.5")
  4. Design analogues with improved properties
  5. Re-screen analogues
  6. Compare ADMET profiles
  7. Select best balance of potency + ADMET


WORKFLOW 3: Drug Repurposing
  Goal: Find new uses for existing drugs
  
  1. Select FDA-approved drug library
  2. python cli.py api module-call pharma --payload '{
       "compounds": [...],
       "target_protein": "NewTarget",
       "reference_compound": {"name": "KnownInhibitor", ...}
     }'
  3. Identify drugs with high binding affinity
  4. Check ADMET (already known for approved drugs)
  5. Prioritize drugs with GOOD safety profile
  6. Plan experimental validation


WORKFLOW 4: Physicochemistry Profiling
  Goal: Understand compound behavior at physiological pH
  
  1. python cli.py api module-call pharma-physchem --payload '{
       "compounds": [{"id": "Drug", "molecular_weight": 300, ...}],
       "ph_target": 7.4
     }'
  2. Review pKa values (ionization sites)
  3. Check ionization state at pH 7.4 (NEUTRAL/CATION/ANION/ZWITTERION)
  4. Review LogS (solubility classification)
  5. Check BCS classification
  6. Plan formulation strategy based on results
```

### Card 5: Error Code Reference

```
┌─────────────────────────────────────────────────────────────┐
│                  ERROR CODES & SOLUTIONS                    │
└─────────────────────────────────────────────────────────────┘

ERROR: "No hits found"
  Cause: Binding threshold too strict or compounds weak binders
  Solution: Lower threshold from -9.0 to -7.0 kcal/mol


ERROR: "PubChem lookup failed"
  Cause: Compound name not found or network issue
  Solution: Use full descriptor format or check spelling


ERROR: "ADMET verdict is POOR"
  Cause: Compounds have ADMET liabilities
  Solution: Follow improvement suggestions or filter library


ERROR: "Invalid compound format"
  Cause: Missing required fields (id, MW, logP, HBD, HBA)
  Solution: Ensure all 5 fields present + rotatable_bonds


ERROR: "PAINS alert detected"
  Cause: Compound matches PAINS property rules
  Solution: Review alert type, consider discarding compound


ERROR: "Export file is empty"
  Cause: No hits to export
  Solution: Re-run screening with relaxed threshold


ERROR: "Connection refused"
  Cause: API server not running
  Solution: Run 'python cli.py serve' first


ERROR: "Invalid JSON payload"
  Cause: JSON syntax error
  Solution: Validate JSON at jsonlint.com
```

---

**Happy Drug Discovering! 🔬💊**
