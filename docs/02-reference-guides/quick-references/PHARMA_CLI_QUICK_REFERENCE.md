# A.B.S.O.L.U.T.E. Pharma Module — CLI Quick Reference Card

**Version**: 3.0.0  
**Last Updated**: 2026-05-19  
**Print This Page**: Keep at your desk for quick reference

---

## 🚀 Quick Start (3 Steps)

```bash
# Step 1: Start API server
python cli.py serve

# Step 2: Open new terminal, test pharma module
python cli.py api module-call pharma --demo

# Step 3: Check all available commands
python cli.py --help
```

---

## 📋 All Pharma CLI Commands

### Demo Commands (Instant Testing)

```bash
# 1. Screen compounds against target protein
python cli.py api module-call pharma --demo

# 2. Predict ADMET properties
python cli.py api module-call pharma-admet --demo

# 3. Profile physicochemistry (pKa, LogS, ionization)
python cli.py api module-call pharma-physchem --demo

# 4. Fold protein sequence
python cli.py api module-call pharma-fold --demo

# 5. Calculate quantum chemistry (VQE)
python cli.py api module-call pharma-vqe --demo

# 6. Export screening hits to CSV
python cli.py api module-call pharma-export --demo > hits.csv
```

### Custom Payload Commands (Production Use)

#### Screen Custom Compounds

```bash
python cli.py api module-call pharma --payload '{
  "compounds": [
    {"id": "MyDrug", "molecular_weight": 350, "logp": 2.5, "hbd": 2, "hba": 4, "rotatable_bonds": 5}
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

#### Batch ADMET Analysis

```bash
python cli.py api module-call pharma-admet --payload '{
  "compounds": [
    {"id": "Drug1", "molecular_weight": 300, "logp": 3.0, "hbd": 2, "hba": 3, "rotatable_bonds": 4},
    {"id": "Drug2", "molecular_weight": 280, "logp": 2.8, "hbd": 1, "hba": 4, "rotatable_bonds": 3}
  ]
}'
```

#### Physicochemistry at Custom pH

```bash
python cli.py api module-call pharma-physchem --payload '{
  "compounds": [
    {"id": "Aspirin", "molecular_weight": 180.2, "logp": 1.19, "hbd": 1, "hba": 4, "rotatable_bonds": 2}
  ],
  "ph_target": 7.4
}'
```

#### Protein Folding

```bash
python cli.py api module-call pharma-fold --payload '{
  "sequence": "MKTLLILAVLQGSQASATEK",
  "ph": 7.4,
  "temperature_k": 310.15,
  "include_dynamics": false
}'
```

#### VQE Calculation

```bash
python cli.py api module-call pharma-vqe --payload '{
  "molecule": "H2O",
  "basis_set": "sto-3g",
  "max_iterations": 100,
  "convergence_threshold": 1e-6
}'
```

---

## 🔧 Common Flags

| Flag | Short | Description | Example |
|------|-------|-------------|---------|
| `--demo` | | Use built-in demo payload | `pharma --demo` |
| `--payload 'JSON'` | `-p` | Custom JSON payload | `pharma -p '{...}'` |
| `--url http://...` | | API server URL | `--url http://localhost:8000` |
| `--license KEY` | `-l` | License key (if required) | `--license abc123` |

---

## 📖 Help Commands

```bash
# Show all CLI commands
python cli.py --help

# Show module demo help
python cli.py module demo --help

# Show API module-call help
python cli.py api module-call --help

# Show pharma module capabilities
python cli.py api capabilities pharma

# Show version info
python cli.py --version
```

---

## 💾 Output Handling

```bash
# Pretty JSON (default, prints to console)
python cli.py api module-call pharma --demo

# Save to file
python cli.py api module-call pharma --demo > output.json

# CSV export (pharma-export only)
python cli.py api module-call pharma-export --demo > hits.csv

# Pipe to jq for pretty printing (Linux/Mac)
python cli.py api module-call pharma --demo | jq .

# Pipe to python for JSON parsing (Windows)
python cli.py api module-call pharma --demo | python -m json.tool
```

---

## 🎯 Common Workflows

### Workflow 1: Virtual Screening

```bash
# Step 1: Screen library
python cli.py api module-call pharma --payload library.json > screen_results.json

# Step 2: Analyze ADMET of hits
python cli.py api module-call pharma-admet --payload hits.json > admet_results.json

# Step 3: Export final hits to CSV
python cli.py api module-call pharma-export --demo > final_hits.csv
```

### Workflow 2: Lead Optimization

```bash
# Step 1: Analyze lead compound ADMET
python cli.py api module-call pharma-admet -p '{"compounds": [{"id": "Lead", ...}]}'

# Step 2: Review improvement suggestions

# Step 3: Screen optimized analogues
python cli.py api module-call pharma -p '{"compounds": [analogue1, analogue2, ...]}'

# Step 4: Compare results and select best
```

### Workflow 3: Drug Repurposing

```bash
# Screen FDA-approved drugs against new target
python cli.py api module-call pharma -p '{
  "compounds": [FDA_drug1, FDA_drug2, ...],
  "target_protein": "NewTarget",
  "reference_compound": {"name": "KnownInhibitor", ...}
}'
```

---

## ⚠️ Troubleshooting

### Error: "Connection refused"

**Solution**: Start API server first
```bash
python cli.py serve
```

### Error: "No hits found"

**Solution**: Lower binding threshold
```json
{
  "binding_threshold_kcal": -7.0
}
```
(Instead of -9.0 or stricter)

### Error: "Invalid JSON payload"

**Solution**: Validate JSON at [jsonlint.com](https://jsonlint.com)

### Error: "PubChem lookup failed"

**Solution**: Use full descriptor format instead of compound names
```json
{
  "compounds": [
    {"id": "Aspirin", "molecular_weight": 180.2, "logp": 1.19, "hbd": 1, "hba": 4, "rotatable_bonds": 2}
  ]
}
```

---

## 📊 Compound Input Format

**Required Fields** (6 total):

| Field | Type | Example | Description |
|-------|------|---------|-------------|
| `id` | string | `"Aspirin"` | Compound identifier |
| `molecular_weight` | float | `180.2` | Molecular weight (g/mol) |
| `logp` | float | `1.19` | Partition coefficient (lipophilicity) |
| `hbd` | int | `1` | Hydrogen bond donors |
| `hba` | int | `4` | Hydrogen bond acceptors |
| `rotatable_bonds` | int | `2` | Number of rotatable bonds |

**Example Compound**:
```json
{
  "id": "Ibuprofen",
  "molecular_weight": 206.3,
  "logp": 3.97,
  "hbd": 1,
  "hba": 2,
  "rotatable_bonds": 4
}
```

**Where to Find Descriptors**:
- **PubChem**: https://pubchem.ncbi.nlm.nih.gov (search compound name)
- **ChemDraw**: Draw structure → Calculate Properties
- **RDKit**: Python library for chemical informatics

---

## 🎓 Learning Path

### Beginner (Day 1)

1. ✅ Run all 6 demo commands
2. ✅ Review JSON output structure
3. ✅ Understand basic fields (IC50, pIC50, QED)
4. ✅ Export results to CSV

### Intermediate (Week 1)

1. ✅ Create custom compound payloads
2. ✅ Screen your own compound library
3. ✅ Use reference compound comparison
4. ✅ Interpret ADMET verdicts
5. ✅ Apply PAINS filters

### Advanced (Month 1)

1. ✅ Batch process compound libraries from files
2. ✅ Integrate CLI into automated pipelines
3. ✅ Optimize leads based on ADMET suggestions
4. ✅ Perform drug repurposing studies
5. ✅ Custom protein folding and VQE calculations

---

## 📚 Additional Resources

- **User Guide**: [PHARMA_USER_GUIDE.md](file:///e:/A.B.S.O.L.U.T.E/docs/PHARMA_USER_GUIDE.md)
- **Technical Documentation**: [PHARMA_TECHNICAL_DOCUMENTATION.md](file:///e:/A.B.S.O.L.U.T.E/docs/PHARMA_TECHNICAL_DOCUMENTATION.md)
- **CLI Synchronization Report**: [CLI_PHARMA_V3_SYNCHRONIZATION_REPORT.md](file:///e:/A.B.S.O.L.U.T.E/CLI_PHARMA_V3_SYNCHRONIZATION_REPORT.md)

---

## 🚨 Quick Error Reference

| Error | Cause | Solution |
|-------|-------|----------|
| "No hits found" | Threshold too strict | Lower from -9.0 to -7.0 |
| "Connection refused" | Server not running | Run `python cli.py serve` |
| "Invalid JSON" | Syntax error | Check at jsonlint.com |
| "PubChem lookup failed" | Name not found | Use descriptor format |
| "ADMET verdict POOR" | Intrinsic liabilities | Follow improvement suggestions |
| "PAINS alert detected" | Assay interference | Review alert type, consider discarding |
| "Export file empty" | No hits to export | Relax screening threshold |

---

## 💡 Pro Tips

1. **Use `-p` shorthand** instead of `--payload` for faster typing
2. **Save common payloads** as JSON files and use `--payload @file.json`
3. **Pipe to file** for batch processing: `command > output.json`
4. **Use `jq`** (Linux/Mac) for JSON filtering: `command | jq '.hits[]'`
5. **Check capabilities** before using new module: `python cli.py api capabilities pharma`
6. **Start with `--demo`** to understand output format, then switch to custom payloads
7. **Use reference compounds** to contextualize potency results
8. **Always check PAINS alerts** before proceeding with hits
9. **Review ADMET suggestions** for lead optimization guidance
10. **Export to CSV** for spreadsheet analysis and sharing

---

## 📞 Getting Help

- **Check help text**: `python cli.py api module-call --help`
- **Review capabilities**: `python cli.py api capabilities pharma`
- **Read user guide**: See full documentation in `docs/PHARMA_USER_GUIDE.md`
- **Check server logs**: Look for errors in terminal running `python cli.py serve`

---

**Print this page and keep it at your desk for quick CLI reference!** 🖨️

**Version**: 3.0.0 | **Last Updated**: 2026-05-19
