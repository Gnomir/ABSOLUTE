# AQOE → ChemDraw Direct → Dotmatics

Enrich AQOE-screened hits with canonical structures (ChemDraw Direct REST) and register them in the corporate compound registry (Dotmatics Browser/Register).

## What you get

- **Canonical SMILES** — ChemDraw-standardised structure string
- **InChI + InChIKey** — registry identifiers for deduplication
- **MW, Exact Mass, Molecular Formula** — calculated by ChemDraw
- **Corporate registration numbers** — Dotmatics Register with `AQOE_Score` / `AQOE_Rank` as searchable properties

## Files

| File | Purpose |
|------|---------|
| `aqoe_http.py` | Injectable AQOE HTTP client (`AqoeHttpClient`) |
| `aqoe_chemdraw.py` | ChemDraw Direct REST adapter + `enrich_with_chemdraw()` |
| `aqoe_dotmatics.py` | Dotmatics Browser/Register adapter + `run_dotmatics()` |
| `run_aqoe_cdot.py` | End-to-end pipeline: AQOE → ChemDraw → Dotmatics |

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| ChemDraw Direct | Cloud (perkinelmer.cloud) or On-Prem 8080 |
| Dotmatics | Browser 7+ / Register 7+ |
| AQOE Server | 1.0+ |

## Quick start

### 1 — ChemDraw enrichment only

```bash
python aqoe_chemdraw.py \
  --input  hits.csv \
  --output hits_enriched.csv \
  --base-url http://localhost:8080 \
  --api-key  ""
```

Expected console output:
```
[chemdraw] enriched 100/100 compounds
Enriched 100 compounds → hits_enriched.csv
```

### 2 — Full pipeline: AQOE → ChemDraw → Dotmatics

```bash
python run_aqoe_cdot.py \
  --input        library.csv \
  --target       EGFR \
  --top-hits     100 \
  --aqoe-url     http://aqoe-server:8000 \
  --aqoe-key     aqoe_live_xxxx \
  --cd-url       http://localhost:8080 \
  --dt-url       https://your-company.dotmatics.com \
  --dt-username  scientist@example.com \
  --dt-password  secret
```

Expected console output:
```
[pipeline] loaded 5000 compounds from library.csv
[aqoe] screening 5000 compounds against 'EGFR'
[aqoe] 100 hits selected
[chemdraw] enriched 100/100 compounds
[dotmatics] authenticated, registering 100 compounds
[dotmatics] registered 100/100 compounds
[pipeline] complete: {"input_compounds": 5000, "aqoe_hits": 100,
  "chemdraw_enriched": 100, "dotmatics_registered": 100,
  "registration_numbers": ["REG-001234", "REG-001235", ...]}
```

## Input format (`library.csv`)

```csv
smiles,name,mw,ic50_um
CC1=C2C=C(C=CC2=NN1)C3=CC(=CN=C3)OCC(CC4=CC=CC=C4)N,imatinib_analog,494.6,0.025
COC1=C(C=C2C(=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl)OCCCN4CCOCC4,gefitinib_analog,447.9,0.033
```

## Output format (`hits_enriched.csv` — first 3 rows)

```csv
smiles,name,ic50_um,aqoe_score,aqoe_rank,canonical_smiles,inchi,inchikey,cd_mw,cd_exact_mass,cd_mf
CC1=C2C=C...,imatinib_analog,0.025,0.9481,1,CC1=C2C=C...,InChI=1S/...,KTUFNOKKBVMGRW-UHFFFAOYSA-N,493.60,493.214,C29H31N7O
COC1=C...,gefitinib_analog,0.033,0.9312,2,COC1=C...,InChI=1S/...,XGALLCVXEZDEGX-UHFFFAOYSA-N,446.90,446.139,C22H24ClFN4O3
```

**Column meanings:**
| Column | Meaning |
|--------|---------|
| `aqoe_score` | AQOE binding probability 0–1 (>0.85 = strong hit) |
| `inchikey` | 27-char registry key for exact deduplication |
| `cd_mw` | Average molecular weight (Da) from ChemDraw |
| `cd_exact_mass` | Monoisotopic mass (Da) for MS confirmation |
| `cd_mf` | Molecular formula e.g. `C29H31N7O` |

## Performance (empirical)

| Compounds | ChemDraw Enrichment | Dotmatics Register | Hardware |
|-----------|--------------------|--------------------|---------|
| 100 | ~2 s | ~8 s | LAN, 1 worker |
| 500 | ~10 s | ~40 s | LAN, 1 worker |
| 1 000 | ~20 s | ~80 s | LAN, 1 worker |
| 5 000 | ~100 s | ~400 s (estimate) | LAN, 1 worker |

*Bottleneck: Dotmatics Register — one POST per compound. Batch API planned in Dotmatics 8.*

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `ChemDraw canonicalize error 401` | Cloud API key invalid | Set `--api-key` or `CD_API_KEY` env var |
| `ChemDraw canonicalize error 0` | Service unreachable | Check `--cd-url`, confirm `curl http://localhost:8080/health` |
| `Dotmatics authentication failed: invalid credentials` | Wrong username/password | Check `DT_USERNAME` / `DT_PASSWORD` env vars |
| `Dotmatics register error 400: duplicate` | Compound already registered | Normal; compound gets existing REG# in Dotmatics |
| `AQOE server unreachable` | AQOE not running | `python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8000` |
| `No valid compounds with SMILES to register` | All SMILES blank after AQOE screen | Verify CSV has `smiles` column; check AQOE hits include `smiles` field |
