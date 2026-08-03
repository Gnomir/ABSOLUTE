# PHARMA WEB INTERFACE GAP ANALYSIS

**Date**: 2026-05-18  
**Status**: 🔴 CRITICAL — Frontend severely outdated vs backend capabilities  
**Backend Version**: pharma.py v3.0 (Session 50, 2026-05-19)  
**Frontend Version**: page.tsx (last updated ~Session 40)

---

## EXECUTIVE SUMMARY

The web interface for the pharma module is **severely outdated** and does not reflect 80%+ of the backend enhancements that were added. The frontend is missing critical scientific features including:

- ❌ **pKa/LogS physicochemistry profiling** (Henderson-Hasselbalch, ESOL solubility)
- ❌ **PAINS alerts** (Pan-Assay Interference Compounds)
- ❌ **TPSA estimation** (Topological Polar Surface Area)
- ❌ **Reference compound comparison** (relative potency)
- ❌ **QED scoring** (Quantitative Estimate of Drug-likeness)
- ❌ **IC50/pIC50 values** (laboratory-grade potency metrics)
- ❌ **Drug potency classification** (ULTRA_POTENT → INACTIVE)
- ❌ **hERG/CYP3A4 risk levels** (cardiotoxicity, metabolism)
- ❌ **BCS classification** (FDA Biopharmaceutics Classification)
- ❌ **Oral bioavailability class** (CLASS_I/II/III)
- ❌ **ADMET detailed metrics** (Caco-2, BBB, PPB%, t½, Vd, etc.)
- ❌ **Binding threshold control** (user-configurable screening sensitivity)
- ❌ **PAINS toggle** (enable/disable interference detection)
- ❌ **Export functionality** (CSV/TSV hit export endpoint exists but not wired to UI)

**Impact**: Users cannot access the full scientific capabilities of the backend. The UI presents only basic screening (binding energy + Lipinski), while the backend returns 20+ laboratory-grade metrics per hit.

---

## DETAILED GAP ANALYSIS BY FEATURE

### 1. SCREENING ENDPOINT (`/pharma/screen`)

#### Backend Capabilities (pharma.py, Line 353-585)

**Request Parameters:**
```python
class ScreenRequest(BaseModel):
    compounds: List[Compound]  # ✅ UI has this
    target_protein: str        # ✅ UI has this
    binding_threshold_kcal: float  # ❌ MISSING — hardcoded to -7.0 (Line 553)
    include_pains: bool           # ❌ MISSING — no PAINS toggle in UI
    reference_compound: Optional[ReferenceCompound]  # ❌ MISSING — no reference input
```

**Response Metrics (per hit):**
```python
{
    "id": "Ibuprofen",                        # ✅ UI shows
    "binding_energy_kcal_mol": -9.5,          # ✅ UI shows
    "ic50_nm": 125.3,                         # ❌ MISSING
    "pic50": 6.9,                             # ❌ MISSING
    "drug_potency_class": "POTENT",           # ❌ MISSING
    "qed_score": 0.72,                        # ❌ MISSING
    "lipinski_compliant": true,               # ✅ UI shows
    "drug_size_class": "LEAD_LIKE",           # ❌ MISSING
    "oral_bioavailability_class": "CLASS_I_HIGH",  # ❌ MISSING
    "selectivity_index": 45.2,                # ❌ MISSING
    "herg_risk": "LOW",                       # ❌ MISSING
    "cyp3a4_risk": "MEDIUM",                  # ❌ MISSING
    "tpsa_estimate_A2": 37.2,                 # ❌ MISSING
    "pains_alert": {"type": "NONE", ...},     # ❌ MISSING
    "reference_comparison": {...}             # ❌ MISSING (optional)
}
```

**Top-Level Response:**
```python
{
    "compounds_screened": 1000,          # ✅ UI shows
    "hits": [...],                       # ✅ UI shows
    "hit_rate_pct": 15.2,                # ✅ UI shows
    "best_binding_energy": -11.3,        # ✅ UI shows
    "best_ic50_nm": 12.5,                # ❌ MISSING
    "best_pic50": 7.9,                   # ❌ MISSING
    "potent_hits_count": 45,             # ❌ MISSING (pIC50 ≥ 7.0)
    "pains_flagged_count": 8,            # ❌ MISSING
    "reference_compound_name": "Imatinib",  # ❌ MISSING (optional)
    "avg_screening_time_us": 42.0,       # ✅ UI shows
    "computation_time_ms": 42.0          # ✅ UI shows
}
```

#### Frontend Implementation (page.tsx, Line 34-50)

```typescript
interface ScreenResult {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  compounds_screened: number;
  hits: Array<{
    id: string;
    binding_energy_kcal_mol: number;       // Only 2 metrics shown!
    lipinski_compliant: boolean;
    drug_likeness_score: number;           // Not in backend response!
  }>;
  hit_rate_pct: number;
  best_binding_energy: number;
  avg_screening_time_us: number;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
  // ❌ MISSING: best_ic50_nm, best_pic50, potent_hits_count, pains_flagged_count
}
```

**Issues Found:**
1. `drug_likeness_score` — field does not exist in backend response (was removed in v3.0)
2. Missing 10+ new metrics from backend
3. Hardcoded `binding_threshold_kcal: -7.0` (Line 553) — user cannot adjust
4. No `include_pains` parameter sent
5. No `reference_compound` input form

---

### 2. ADMET ENDPOINT (`/pharma/admet`)

#### Backend Capabilities (pharma.py, Line 879-1097)

**Response Metrics (per compound):**
```python
{
    "id": "SMILES-0001",
    # Absorption
    "caco2_class": "HIGH",                    # ❌ UI shows generic score 0-1
    "estimated_bioavailability_pct": 85.2,    # ❌ MISSING
    "bcs_class": "I",                         # ❌ MISSING
    # Distribution
    "bbb_class": "CNS+",                      # ❌ UI shows generic score 0-1
    "plasma_protein_binding_pct": 92.5,       # ❌ MISSING
    "vd_l_kg": 1.8,                           # ❌ MISSING
    # Metabolism
    "cyp3a4_risk": "LOW",                     # ❌ UI shows generic score 0-1
    "metabolic_stability": "HIGH",            # ❌ MISSING
    "estimated_half_life_h": 12.5,            # ❌ MISSING
    # Excretion
    "excretion_route": "HEPATIC",             # ❌ MISSING
    # Toxicity
    "herg_risk": "LOW",                       # ❌ UI shows generic score 0-1
    "ames_mutagenicity_risk": "LOW",          # ❌ UI shows generic score 0-1
    "hepatotoxicity_risk": "MEDIUM",          # ❌ MISSING
    # Overall
    "overall_drug_likeness": 0.72,            # ✅ UI shows
    "verdict": "PROMISING",                   # ✅ UI shows
    "improvement_suggestions": [...]          # ❌ MISSING
}
```

#### Frontend Implementation (page.tsx, Line 81-98)

```typescript
interface ADMETResponse {
  results: Array<{
    id: string;
    absorption: number;           // ❌ WRONG — backend returns caco2_class: "HIGH"
    bbb_penetration: number;      // ❌ WRONG — backend returns bbb_class: "CNS+"
    cyp3a4_substrate: number;     // ❌ WRONG — backend returns cyp3a4_risk: "LOW"
    renal_excretion: number;      // ❌ NOT IN BACKEND
    herg_risk: number;            // ❌ WRONG — backend returns herg_risk: "LOW"
    ames_mutagenicity_risk: number;  // ❌ WRONG — backend returns risk level string
    overall_drug_likeness: number;   // ✅ Correct
    verdict: 'PROMISING' | 'BORDERLINE' | 'POOR';  // ✅ Correct
  }>;
  // ❌ MISSING: compounds_analyzed, qubits_used, computation_time_ms
}
```

**Issues Found:**
1. **Type mismatch**: UI expects numeric scores (0-1), but backend returns categorical strings ("HIGH"/"MEDIUM"/"LOW")
2. **Missing fields**: 12+ new ADMET metrics not displayed
3. **Old fields**: `renal_excretion` not in backend response
4. **No actionable suggestions**: `improvement_suggestions` array not shown

---

### 3. PHYSICOCHEMISTRY ENDPOINT (`/pharma/physicochemistry`)

#### Backend Capabilities (pharma.py, Line 1301-1438)

**Request:**
```python
class PhysChemRequest(BaseModel):
    compounds: List[PhysChemCompound]
    ph_target: float = 7.4  # ❌ MISSING — no pH input in UI
```

**Response:**
```python
{
    "ph_target": 7.4,
    "results": [{
        "id": "Aspirin",
        # pKa
        "pka_acid": 3.5,                    # ❌ MISSING
        "pka_base": null,                   # ❌ MISSING
        "ionization_type": "ACID",          # ❌ MISSING
        "pka_confidence": 0.85,             # ❌ MISSING
        # Ionization
        "ph_target": 7.4,                   # ❌ MISSING
        "fraction_ionized_pct": 99.8,       # ❌ MISSING
        "ionization_state": "ANION",        # ❌ MISSING
        # LogS / Solubility
        "logs_mol_l": -1.2,                 # ❌ MISSING
        "solubility_mol_l": 0.063,          # ❌ MISSING
        "solubility_mg_ml": 11.35,          # ❌ MISSING
        "solubility_class": "SOLUBLE",      # ❌ MISSING
        # BCS
        "bcs_solubility_flag": "BCS_HIGH_SOLUBILITY",  # ❌ MISSING
        "bcs_class": "II",                  # ❌ MISSING
        # Lipinski
        "lipinski_violations": ["MW 450 Da > 500 Da"],  # ❌ MISSING
        "lipinski_pass": true,              # ❌ MISSING
        # Recommendations
        "formulation_recommendation": [...]  # ❌ MISSING
    }]
}
```

#### Frontend Implementation

**Status**: ❌ **NO UI TAB EXISTS** for physicochemistry

The backend endpoint exists and is fully functional, but there is no corresponding tab in the web interface. Users cannot access:
- Henderson-Hasselbalch pKa calculations
- ESOL solubility predictions
- Ionization state at physiological pH
- BCS classification
- Formulation recommendations

---

### 4. EXPORT ENDPOINT (`/pharma/export`)

#### Backend Capabilities (pharma.py, Line 1445-1501)

```python
@router.post("/pharma/export")
async def export_hits(body: ExportRequest):
    """Export screening hit list as CSV or TSV"""
```

**Request:**
```python
class ExportRequest(BaseModel):
    hits: List[Dict]           # Hit list from /pharma/screen
    format: str = "csv"        # csv or tsv
    filename: str = "aqoe_screening_hits"
```

**Response:** StreamingResponse (file download)

#### Frontend Implementation

**Status**: ❌ **NOT WIRED TO BACKEND**

The UI has an "Export CSV" button (Line 784-786), but it generates CSV client-side with only 4 columns:
```typescript
// Client-side export (outdated)
id, binding_energy, lipinski_compliant, drug_likeness_score
```

**Should be**: Call `POST /pharma/export` endpoint which returns 14 columns including:
```
id, binding_energy_kcal_mol, ic50_nm, pic50, drug_potency_class,
qed_score, lipinski_compliant, drug_size_class, oral_bioavailability_class,
selectivity_index, herg_risk, cyp3a4_risk, tpsa_estimate_A2, pains_type
```

---

## UI COMPONENTS MISSING

### 1. Screening Tab Enhancements Needed

**Add to Screening Form:**
- [ ] **Binding Threshold Input**: Numeric input for `binding_threshold_kcal` (default: -7.0)
- [ ] **PAINS Toggle**: Checkbox for `include_pains` (default: true)
- [ ] **Reference Compound Section**:
  - Reference name input (e.g., "Imatinib")
  - IC50 (nM) input
  - Binding energy (kcal/mol) input
- [ ] **Advanced Filters**: Show/hide advanced screening parameters

**Update Results Table:**
Current columns: `# | Compound | MW | LogP | Lipinski | Binding`

**New columns needed:**
```
# | Compound | MW | LogP | IC50 (nM) | pIC50 | Potency Class | QED | Lipinski | hERG | CYP3A4 | TPSA | PAINS | Binding
```

**Add Summary Cards:**
- [ ] `best_ic50_nm` (e.g., "12.5 nM")
- [ ] `best_pic50` (e.g., "7.9")
- [ ] `potent_hits_count` (e.g., "45 hits with pIC50 ≥ 7.0")
- [ ] `pains_flagged_count` (e.g., "8 PAINS alerts")
- [ ] `reference_compound_name` (if provided)

### 2. New Tab: Physicochemistry Profiling

**Create new tab** with:
- [ ] Compound input (SMILES or name list)
- [ ] pH target input (default: 7.4)
- [ ] Results table showing:
  - pKa (acid/base)
  - Ionization type (ACID/BASE/AMPHOTERIC/NEUTRAL)
  - Fraction ionized (%)
  - Ionization state (ANION/CATION/ZWITTERION/NEUTRAL)
  - LogS (mol/L)
  - Solubility class (HIGHLY_SOLUBLE → INSOLUBLE)
  - BCS class (I/II/III/IV)
  - Lipinski violations (specific rules)
  - Formulation recommendations

### 3. ADMET Tab Redesign

**Current**: Shows 5 generic bar charts (absorption, BBB, CYP3A4, hERG, AMES)

**Redesign to show:**

**Absorption Panel:**
- Caco-2 class (HIGH/MEDIUM/LOW)
- Estimated bioavailability (%)
- BCS class (I/II/III/IV)

**Distribution Panel:**
- BBB penetration (CNS+/CNS-)
- Plasma protein binding (%)
- Volume of distribution (L/kg)

**Metabolism Panel:**
- CYP3A4 risk (HIGH/MEDIUM/LOW)
- Metabolic stability (HIGH/MEDIUM/LOW)
- Estimated half-life (hours)

**Excretion Panel:**
- Excretion route (RENAL/HEPATIC/MIXED)

**Toxicity Panel:**
- hERG risk (HIGH/MEDIUM/LOW)
- AMES mutagenicity (HIGH/MEDIUM/LOW)
- Hepatotoxicity risk (HIGH/MEDIUM/LOW)

**Summary:**
- Overall drug-likeness score
- Verdict (PROMISING/BORDERLINE/POOR)
- Improvement suggestions (actionable recommendations)

### 4. Export Functionality Fix

**Replace client-side CSV generation** with backend call:
```typescript
async function exportScreenCSV() {
  if (!screenResult?.hits.length) return;
  
  const response = await apiClient.post('/pharma/export', {
    hits: screenResult.hits,
    format: 'csv',
    filename: 'aqoe_screening_hits'
  }, { responseType: 'blob' });
  
  // Download file
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', 'aqoe_screening_hits.csv');
  document.body.appendChild(link);
  link.click();
  link.remove();
}
```

---

## TYPE DEFINITIONS TO UPDATE

### 1. ScreenResult Interface

**Replace:**
```typescript
interface ScreenResult {
  hits: Array<{
    id: string;
    binding_energy_kcal_mol: number;
    lipinski_compliant: boolean;
    drug_likeness_score: number;  // ❌ Does not exist
  }>;
  best_binding_energy: number;
  // ...
}
```

**With:**
```typescript
interface ScreenResult {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  compounds_screened: number;
  hits: Array<{
    id: string;
    binding_energy_kcal_mol: number;
    ic50_nm: number;
    pic50: number;
    drug_potency_class: 'ULTRA_POTENT' | 'VERY_POTENT' | 'POTENT' | 'MODERATE' | 'WEAK' | 'INACTIVE';
    qed_score: number;
    lipinski_compliant: boolean;
    drug_size_class: 'FRAGMENT' | 'LEAD_LIKE' | 'DRUG_LIKE' | 'BEYOND_RO5';
    oral_bioavailability_class: 'CLASS_I_HIGH' | 'CLASS_II_MEDIUM' | 'CLASS_III_LOW';
    selectivity_index: number;
    herg_risk: 'HIGH' | 'MEDIUM' | 'LOW';
    cyp3a4_risk: 'HIGH' | 'MEDIUM' | 'LOW';
    tpsa_estimate_A2: number;
    pains_alert: {
      type: 'NONE' | 'COLLOIDAL_AGGREGATOR' | 'REACTIVE_ELECTROPHILE' | 'REDOX_CYCLER' | 'CHELATOR' | 'PROMISCUOUS_BINDER';
      count: number;
      details: string[];
      note?: string;
    };
    reference_comparison?: {
      reference_name: string;
      reference_ic50_nm: number;
      delta_binding_kcal: number;
      delta_pic50: number;
      relative_potency: number;
      comparison: 'SUPERIOR' | 'BETTER' | 'SIMILAR' | 'WEAKER' | 'MUCH_WEAKER';
    };
  }>;
  hit_rate_pct: number;
  best_binding_energy: number;
  best_ic50_nm: number;
  best_pic50: number;
  potent_hits_count: number;
  pains_flagged_count: number;
  reference_compound_name: string | null;
  avg_screening_time_us: number;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}
```

### 2. ADMETResponse Interface

**Replace:**
```typescript
interface ADMETResponse {
  results: Array<{
    id: string;
    absorption: number;           // ❌ Wrong type
    bbb_penetration: number;      // ❌ Wrong type
    cyp3a4_substrate: number;     // ❌ Wrong type
    renal_excretion: number;      // ❌ Not in backend
    herg_risk: number;            // ❌ Wrong type
    ames_mutagenicity_risk: number;  // ❌ Wrong type
    overall_drug_likeness: number;
    verdict: 'PROMISING' | 'BORDERLINE' | 'POOR';
  }>;
}
```

**With:**
```typescript
interface ADMETResponse {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  compounds_analyzed: number;
  results: Array<{
    id: string;
    // Absorption
    caco2_class: 'HIGH' | 'MEDIUM' | 'LOW';
    estimated_bioavailability_pct: number;
    bcs_class: 'I' | 'II' | 'III' | 'IV';
    // Distribution
    bbb_class: 'CNS+' | 'CNS-';
    plasma_protein_binding_pct: number;
    vd_l_kg: number;
    // Metabolism
    cyp3a4_risk: 'HIGH' | 'MEDIUM' | 'LOW';
    metabolic_stability: 'HIGH' | 'MEDIUM' | 'LOW';
    estimated_half_life_h: number;
    // Excretion
    excretion_route: 'RENAL' | 'HEPATIC' | 'MIXED';
    // Toxicity
    herg_risk: 'HIGH' | 'MEDIUM' | 'LOW';
    ames_mutagenicity_risk: 'HIGH' | 'MEDIUM' | 'LOW';
    hepatotoxicity_risk: 'HIGH' | 'MEDIUM' | 'LOW';
    // Overall
    overall_drug_likeness: number;
    verdict: 'PROMISING' | 'BORDERLINE' | 'POOR';
    improvement_suggestions: string[];
  }>;
  computation_time_ms: number;
}
```

### 3. New Interfaces to Add

```typescript
interface PhysChemCompoundResult {
  id: string;
  // pKa
  pka_acid: number | null;
  pka_base: number | null;
  ionization_type: 'ACID' | 'BASE' | 'AMPHOTERIC' | 'NEUTRAL';
  pka_confidence: number;
  // Ionization
  ph_target: number;
  fraction_ionized_pct: number;
  ionization_state: 'NEUTRAL' | 'ANION' | 'CATION' | 'ZWITTERION';
  // LogS / Solubility
  logs_mol_l: number;
  solubility_mol_l: number;
  solubility_mg_ml: number;
  solubility_class: 'HIGHLY_SOLUBLE' | 'SOLUBLE' | 'MODERATELY_SOLUBLE' | 'SLIGHTLY_SOLUBLE' | 'POORLY_SOLUBLE' | 'INSOLUBLE';
  // BCS
  bcs_solubility_flag: 'BCS_HIGH_SOLUBILITY' | 'BCS_LOW_SOLUBILITY';
  bcs_class: 'I' | 'II' | 'III' | 'IV';
  // Lipinski
  lipinski_violations: string[];
  lipinski_pass: boolean;
  // Recommendations
  formulation_recommendation: string[];
}

interface PhysChemAPIResponse {
  status: string;
  quantum_engine: string;
  compounds_analyzed: number;
  qubits_used: number;
  ph_target: number;
  results: PhysChemCompoundResult[];
  computation_time_ms: number;
}

interface ReferenceCompoundInput {
  name: string;
  ic50_nm: number;
  binding_energy_kcal: number;
}
```

---

## PRIORITY IMPLEMENTATION ORDER

### Phase 1: Critical Fixes (Est. 4-6 hours)

1. **Update TypeScript interfaces** to match backend response
2. **Add binding threshold input** to screening form
3. **Add PAINS toggle** to screening form
4. **Fix ADMET tab** — replace numeric scores with categorical displays
5. **Wire export button** to backend `/pharma/export` endpoint

### Phase 2: Missing Metrics Display (Est. 6-8 hours)

6. **Update screening results table** — add columns for IC50, pIC50, QED, potency class, hERG, CYP3A4, TPSA, PAINS
7. **Add summary cards** — best IC50, best pIC50, potent hits count, PAINS flagged count
8. **Redesign ADMET results** — group by A/D/M/E/T categories with proper labels
9. **Add improvement suggestions** display to ADMET

### Phase 3: New Features (Est. 8-10 hours)

10. **Create physicochemistry tab** — pKa/LogS profiling UI
11. **Add reference compound comparison** — input form + results display
12. **Add reference comparison display** to screening hits table
13. **Add PAINS alert details** modal/tooltip

### Phase 4: Polish & UX (Est. 2-4 hours)

14. **Add tooltips** explaining scientific terms (pIC50, QED, TPSA, etc.)
15. **Add color coding** for risk levels (LOW=green, MEDIUM=amber, HIGH=red)
16. **Add filtering** by potency class, risk levels, BCS class
17. **Add export options** (CSV/TSV format selector)

---

## ESTIMATED TOTAL EFFORT

- **Phase 1 (Critical)**: 4-6 hours
- **Phase 2 (Metrics)**: 6-8 hours
- **Phase 3 (Features)**: 8-10 hours
- **Phase 4 (Polish)**: 2-4 hours

**Total**: 20-28 hours of frontend development

---

## RECOMMENDATION

**IMMEDIATE ACTION REQUIRED**: The frontend is severely misaligned with backend capabilities. Users are missing access to:

1. **Laboratory-grade metrics** (IC50, pIC50, QED, TPSA)
2. **Safety predictions** (hERG, CYP3A4, AMES, hepatotoxicity)
3. **Physicochemistry profiling** (pKa, LogS, ionization state)
4. **Clinical classifications** (BCS, potency class, bioavailability class)
5. **Actionable recommendations** (improvement suggestions, formulation strategies)

**Priority**: This should be addressed before any users attempt drug discovery work, as the current UI provides only ~20% of available scientific information.

---

## VERIFICATION CHECKLIST

After frontend updates, verify:

- [ ] All backend response fields are represented in TypeScript interfaces
- [ ] Screening form includes binding threshold, PAINS toggle, reference compound
- [ ] Screening results table shows all 14 hit metrics
- [ ] ADMET results display all 15 properties in A/D/M/E/T groups
- [ ] Physicochemistry tab exists and shows pKa/LogS results
- [ ] Export button calls backend endpoint (not client-side generation)
- [ ] No TypeScript compilation errors
- [ ] No runtime errors in browser console
- [ ] All tooltips display correctly
- [ ] Color coding consistent across risk levels

---

**Generated**: 2026-05-18  
**Backend Version**: pharma.py v3.0 (1614 lines)  
**Frontend Version**: page.tsx (2378 lines, needs major update)  
**Classification**: ULTRA-SECRET — Internal Development Document
