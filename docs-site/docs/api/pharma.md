# Pharmaceutical API Reference

Complete API documentation for pharmaceutical operations including drug screening, protein folding, VQE calculations, and ADMET prediction.

---

## Authentication

All pharmaceutical API endpoints require authentication via the `X-License-Key` header:

```bash
curl -X POST http://localhost:8000/api/v1/pharma/screen \
  -H "X-License-Key: YOUR_LICENSE_KEY" \
  ...
```

### License Tiers

| Tier | Qubit Limit | Endpoints Available |
|------|-------------|---------------------|
| Free | 100 | All (limited scale) |
| Starter | 20,000 | All (small scale) |
| Professional | 200,000 | All (medium scale) |
| Enterprise | 1,000,000 | All (large scale) |
| Unlimited | 5,000,000,000 | All (full scale) |

---

## POST /api/v1/pharma/screen

**Virtual Drug Screening via Quantum Amplitude Amplification**

Screen compound libraries with quantum-inspired amplitude amplification. Supports up to 1M compounds.

### COMPLEXITY ANALYSIS (Empirically Verified - May 14, 2026)

**IMPORTANT:** The complexity breakdown has been corrected based on empirical testing and mathematical review.

**Total Complexity: O(M log M)** for M compounds

1. **Amplitude Computation:** O(1)
   - Single `_amplitude()` call with total qubits
   - Analytical closed-form Grover formula
   - Time: <2ms regardless of compound count

2. **Compound Processing:** O(M)
   - Iterate through M compounds
   - Calculate binding energy per compound
   - Lipinski Rule of 5 validation

3. **Result Sorting:** O(M log M)
   - Sort hits by binding energy
   - Dominates total complexity for large M

**What This Means:**
- Quantum oracle is O(1) - constant time
- Database iteration is O(M) - linear in compound count
- Overall screening is O(M log M) due to sorting
- For M=1M compounds: ~1-5 seconds total

### Request

**Headers:**
- `Content-Type: application/json`
- `X-License-Key: <your_license_key>`

**Body:**
```json
{
  "compounds": [
    {
      "id": "COMP_001",
      "smiles": "CCO",
      "molecular_weight": 46.07,
      "logp": -0.31,
      "hbd": 1,
      "hba": 1,
      "rotatable_bonds": 0
    }
  ],
  "target_protein": "EGFR",
  "binding_threshold_kcal": -7.0,
  "max_hits": 500
}
```

**Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| compounds | Array | ✅ | List of compounds to screen |
| target_protein | String | ✅ | Target protein name |
| binding_threshold_kcal | Float | ❌ | Binding energy threshold (default: -7.0) |
| max_hits | Integer | ❌ | Maximum hits to return (default: 500) |

**Compound Schema:**
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | String | ✅ | Unique compound identifier |
| smiles | String | ✅ | SMILES notation |
| molecular_weight | Float | ✅ | Molecular weight (g/mol) |
| logp | Float | ✅ | Partition coefficient |
| hbd | Integer | ✅ | Hydrogen bond donors |
| hba | Integer | ✅ | Hydrogen bond acceptors |
| rotatable_bonds | Integer | ✅ | Number of rotatable bonds |

### Response

**Success (200):**
```json
{
  "compounds_screened": 1000,
  "hits": [
    {
      "id": "COMP_042",
      "smiles": "CC1=CC=C(C=C1)NC(=O)C2=CC=C(Cl)C=C2",
      "binding_energy_kcal": -9.5,
      "probability": 0.95,
      "lipinski_violations": 0
    }
  ],
  "hit_rate": 0.15,
  "computation_time_ms": 245.3,
  "engine_used": "wasm_log_tensor",
  "qubits_used": 8500
}
```

**Response Fields:**
| Field | Type | Description |
|-------|------|-------------|
| compounds_screened | Integer | Total compounds processed |
| hits | Array | Compounds meeting threshold |
| hit_rate | Float | Fraction of compounds that are hits |
| computation_time_ms | Float | Processing time |
| engine_used | String | Engine selected |
| qubits_used | Integer | Qubits consumed |

### Error Responses

**401 Unauthorized:**
```json
{
  "detail": "License validation required. Provide X-License-Key header."
}
```

**403 Forbidden:**
```json
{
  "detail": "Qubit count 250000 exceeds starter tier limit of 20000. Upgrade your license."
}
```

**422 Validation Error:**
```json
{
  "detail": [
    {
      "loc": ["body", "compounds", 0, "molecular_weight"],
      "msg": "ensure this value is greater than 0",
      "type": "value_error.number.not_gt"
    }
  ]
}
```

**503 Service Unavailable:**
```json
{
  "detail": "Quantum engines temporarily unavailable. Circuit breaker activated due to repeated failures. Please retry in 30 seconds."
}
```

### Performance

| Compounds | Expected Time | Qubits Used |
|-----------|---------------|-------------|
| 100 | <1s | ~1,000 |
| 1,000 | <5s | ~10,000 |
| 10,000 | <10s | ~100,000 |
| 100,000 | <30s | ~1,000,000 |

---

## POST /api/v1/pharma/fold

**Protein Folding via Amplitude-Guided Conformational Search**

Predict minimum-energy conformation of amino acid sequences. Supports up to 5,000 residues.

### Request

```json
{
  "sequence": "MKWVTFISLLFILFFLFIFFI",
  "ph": 7.4,
  "temperature_k": 310.15
}
```

**Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| sequence | String | ✅ | Amino acid sequence (20 standard AA) |
| ph | Float | ❌ | pH level (default: 7.4) |
| temperature_k | Float | ❌ | Temperature in Kelvin (default: 310.15) |

### Response

```json
{
  "sequence_length": 21,
  "qubits_used": 42,
  "minimum_energy_kcal_mol": -17.85,
  "amplitude": 0.999,
  "probability": 0.998,
  "engine_used": "rust_native",
  "computation_time_ms": 8.5
}
```

### Error Responses

**422 Invalid Sequence:**
```json
{
  "detail": "Invalid amino acids: X, Y, Z. Use standard 20 amino acids only."
}
```

**422 Empty Sequence:**
```json
{
  "detail": "Empty sequence provided. Sequence must contain at least 1 residue."
}
```

**422 Sequence Too Long:**
```json
{
  "detail": "Sequence length 6000 exceeds maximum of 5000 residues."
}
```

### Performance

| Residues | Qubits | Expected Time | Engine |
|----------|--------|---------------|--------|
| 10 | 20 | <10ms | Rust Native |
| 100 | 200 | <20ms | Rust Native |
| 500 | 1,000 | <50ms | WASM Log-Scalar |
| 5,000 | 10,000 | <1000ms | WASM Log-Scalar |

---

## POST /api/v1/pharma/vqe

**Variational Quantum Eigensolver for Ground State Energy Calculations**

Calculate ground state energy for molecules using VQE. Supports 24 reference molecules.

### Request

```json
{
  "molecule": "H2O",
  "basis_set": "sto-3g"
}
```

**Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| molecule | String | ✅ | Molecule formula |
| basis_set | String | ❌ | Basis set (default: "sto-3g") |

**Supported Molecules:**
- H₂, He, LiH, H₂O, NH₃, CH₄, C₂H₆, C₆H₆
- And 16 more reference molecules

**Supported Basis Sets:**
- sto-3g (minimal)
- 6-31g (split-valence)
- cc-pvdz (correlation-consistent)

### Response

```json
{
  "molecule": "H2O",
  "basis_set": "sto-3g",
  "ground_state_energy_hartree": -74.95,
  "ground_state_energy_ev": -2039.5,
  "iterations": 15,
  "convergence": true,
  "qubits_used": 14,
  "engine_used": "rust_native",
  "computation_time_ms": 125.3
}
```

### Performance

| Molecule | Basis Set | Qubits | Expected Time |
|----------|-----------|--------|---------------|
| H₂ | sto-3g | 4 | <50ms |
| H₂O | 6-31g | 14 | <200ms |
| C₆H₆ | cc-pvdz | 72 | <500ms |

---

## POST /api/v1/pharma/admet

**ADMET Property Prediction**

Predict Absorption, Distribution, Metabolism, Excretion, and Toxicity properties for compounds.

### Request

```json
{
  "compounds": [
    {
      "id": "COMP_001",
      "smiles": "CCO",
      "molecular_weight": 46.07,
      "logp": -0.31,
      "hbd": 1,
      "hba": 1,
      "rotatable_bonds": 0
    }
  ]
}
```

### Response

```json
{
  "compounds_analyzed": 1,
  "results": [
    {
      "id": "COMP_001",
      "absorption": 0.85,
      "distribution": 0.72,
      "metabolism": 0.65,
      "excretion": 0.80,
      "toxicity": 0.15,
      "drug_likeness_score": 0.75,
      "verdict": "PROMISING"
    }
  ],
  "computation_time_ms": 45.2
}
```

**Verdict Categories:**
- **PROMISING:** Drug-likeness score ≥ 0.7
- **BORDERLINE:** Drug-likeness score 0.4-0.7
- **POOR:** Drug-likeness score < 0.4

### Performance

| Compounds | Expected Time |
|-----------|---------------|
| 10 | <100ms |
| 100 | <500ms |
| 1,000 | <5s |
| 10,000 | <30s |

---

## Code Examples

### Python

```python
import requests

# Drug screening
response = requests.post(
    "http://localhost:8000/api/v1/pharma/screen",
    headers={"X-License-Key": "YOUR_KEY"},
    json={
        "compounds": [
            {
                "id": "COMP_001",
                "smiles": "CCO",
                "molecular_weight": 46.07,
                "logp": -0.31,
                "hbd": 1,
                "hba": 1,
                "rotatable_bonds": 0
            }
        ],
        "target_protein": "EGFR"
    }
)

result = response.json()
print(f"Hits: {result['hits']}")
```

### cURL

```bash
curl -X POST http://localhost:8000/api/v1/pharma/screen \
  -H "Content-Type: application/json" \
  -H "X-License-Key: YOUR_KEY" \
  -d '{
    "compounds": [{"id": "COMP_001", "smiles": "CCO", "molecular_weight": 46.07, "logp": -0.31, "hbd": 1, "hba": 1, "rotatable_bonds": 0}],
    "target_protein": "EGFR"
  }'
```

---

## Rate Limiting

- **Free tier:** 100 requests/minute
- **Starter tier:** 500 requests/minute
- **Professional tier:** 2,000 requests/minute
- **Enterprise tier:** 10,000 requests/minute
- **Unlimited tier:** 100,000 requests/minute

---

## Best Practices

1. **Batch compounds:** Send multiple compounds per request instead of individual requests
2. **Use appropriate max_hits:** Don't request more hits than you need
3. **Cache results:** Identical requests return identical results (100% determinism)
4. **Monitor qubit usage:** Track qubit consumption to avoid tier limits
5. **Handle 503 errors:** Implement retry logic with exponential backoff

---

**API Version:** 1.0.0  
**Last Updated:** May 14, 2026  
**Support:** support@absolute-platform.com
