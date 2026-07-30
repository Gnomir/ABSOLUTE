# Quickstart — 5 Minutes to First Calculation

This guide will get you from zero to your first quantum-inspired molecular calculation in under 5 minutes.

---

## Prerequisites

- Python 3.11 or higher
- Docker Desktop (for full stack)
- Git
- 8GB RAM minimum

---

## Step 1: Clone Repository

```bash
git clone https://github.com/your-org/A.B.S.O.L.U.T.E.git
cd A.B.S.O.L.U.T.E
```

---

## Step 2: Quick Local Test (No Docker Required)

If you just want to test the core engine immediately:

```bash
# Install Python dependencies
pip install -r requirements.txt

# Run a quick protein folding test
python -c "
from engines.vita_engine import VITAEngine

# Initialize engine
engine = VITAEngine(enable_simd=True, cache_size=128)

# Fold a small protein (21 residues)
sequence = 'MKWVTFISLLFILFFLFIFFI'
result = engine.fold_protein(sequence)

print('✅ Protein folding successful!')
print(f'Sequence length: {result[\"sequence_length\"]} residues')
print(f'Qubits used: {result[\"qubits_used\"]}')
print(f'Minimum energy: {result[\"minimum_energy_kcal_mol\"]} kcal/mol')
print(f'Amplitude: {result[\"amplitude\"]}')
"
```

**Expected Output:**
```
✅ Protein folding successful!
Sequence length: 21 residues
Qubits used: 42
Minimum energy: -17.85 kcal/mol
Amplitude: 0.999...
```

---

## Step 3: Start Full Stack (Docker)

For complete API access with all services:

```bash
# Copy environment template
cp .env.example .env

# Start all services (API, PostgreSQL, Redis, License Server)
docker-compose up -d

# Wait for services to be healthy (30 seconds)
sleep 30

# Check health
curl http://localhost:8000/health
```

**Expected Output:**
```json
{
  "status": "healthy",
  "database": "connected",
  "redis": "connected",
  "license_server": "connected"
}
```

---

## Step 4: Run Your First API Call

### Example 1: Drug Screening

```bash
curl -X POST http://localhost:8000/api/v1/pharma/screen \
  -H "Content-Type: application/json" \
  -H "X-License-Key: YOUR_LICENSE_KEY" \
  -d '{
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
    "binding_threshold_kcal": -7.0
  }'
```

### Example 2: Protein Folding

```bash
curl -X POST http://localhost:8000/api/v1/pharma/fold \
  -H "Content-Type: application/json" \
  -H "X-License-Key: YOUR_LICENSE_KEY" \
  -d '{
    "sequence": "MKWVTFISLLFILFFLFIFFI",
    "ph": 7.4,
    "temperature_k": 310.15
  }'
```

### Example 3: VQE Calculation

```bash
curl -X POST http://localhost:8000/api/v1/pharma/vqe \
  -H "Content-Type: application/json" \
  -H "X-License-Key: YOUR_LICENSE_KEY" \
  -d '{
    "molecule": "H2O",
    "basis_set": "sto-3g"
  }'
```

---

## Step 5: Run Test Suite

Verify everything is working:

```bash
# Run full test suite (77 tests)
python -m pytest tests/empirical_validation_medical_pharma.py \
                 tests/empirical_validation_phase2_advanced.py \
                 -v

# Expected: 77 passed
```

---

## Next Steps

- 📐 Read the [Architecture Overview](architecture/overview.md)
- 🔬 Explore the [API Reference](api/pharma.md)
- 🐳 Learn about [Docker Deployment](deployment/docker.md)
- 🆘 Check [Troubleshooting Guide](troubleshooting/common-issues.md)

---

## Common Issues

### Issue: Import Error

```
ModuleNotFoundError: No module named 'omega_core_native'
```

**Solution:** The Rust native engine is optional. The system will fall back to WASM or Python automatically.

### Issue: Docker Ports Already in Use

```
Error: Port 8000 is already in use
```

**Solution:** Stop the conflicting service or change the port in `docker-compose.yml`.

### Issue: Database Connection Failed

```
sqlalchemy.exc.OperationalError: could not connect to server
```

**Solution:** Ensure PostgreSQL is running:
```bash
docker-compose ps
docker-compose logs postgres
```

---

**Need Help?** Check the [Troubleshooting Guide](troubleshooting/common-issues.md) or contact support.
