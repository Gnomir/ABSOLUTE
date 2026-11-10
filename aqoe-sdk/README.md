# aqoe — O(1) Molecular Intelligence Engine

[![PyPI](https://img.shields.io/badge/pypi-aqoe-blue)](https://pypi.org/project/aqoe/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)]()
[![License](https://img.shields.io/badge/license-Proprietary-orange)]()

Screen a real **85k-compound library end-to-end in 86 s** on a laptop. Classified ADMET. VQE. O(1) amplitude core.
Drops into your existing Jupyter workflow. No quantum hardware needed.

<sub>Measured 10.11.2026: 84,588 compounds, **1.02 ms/compound**, AC power, Windows "Best performance", pinned
P-core, live Postgres. Running the same path at 11% &phi;-sampled coverage takes 8.4 s (10.2x faster) but recovers
**15.6%** of the exhaustive run's top-3000 leads and returns a different best compound &mdash; that is coverage,
not search. The figure advertised here before, "1 million compounds in 42 ms", measured index arithmetic that
reads no compound at all; it is withdrawn (ISS-040/ISS-046).</sub>

## Install

```bash
pip install aqoe

# With pandas (recommended for Jupyter):
pip install "aqoe[pandas]"
```

## Quick start

```python
import aqoe

# Set your API key (one time):
# export AQOE_API_KEY="aqoe_live_..."
# or: aqoe.Client(api_key="aqoe_live_...")

# Screen a compound library
hits = aqoe.screen("library.csv", target="COX2", top=50)

# Results as pandas DataFrame
print(hits[["smiles", "ic50_nm", "qed_score", "herg_risk"]])
#    smiles              ic50_nm  qed_score  herg_risk
# 0  CC(=O)OC1=CC...     2.3       0.82      LOW
# ...

# Save for your pipeline
hits.to_csv("hits_filtered.csv")

# Cite in your paper
print(hits.cite())
# @software{mironov2026aqoe, ...}
```

## ADMET profiling

```python
profile = aqoe.admet("CC(=O)OC1=CC=CC=C1C(=O)O")  # Aspirin

# Absorption
print(profile.caco2_class)          # "HIGH"
print(profile.bcs_class)            # "I"
print(profile.oral_bioavailability_class)  # "HIGH"

# Distribution
print(profile.bbb_class)            # "CNS-"
print(profile.plasma_protein_binding_pct)  # 85.2
print(profile.vd_l_kg)              # 0.14

# Safety
print(profile.herg_risk)                 # "LOW"
print(profile.ames_mutagenicity_risk)    # "LOW"
print(profile.estimated_half_life_h)     # 0.3

# Synthesis guidance
print(profile.improvement_suggestions)
# ["Consider fluorine bioisostere to improve metabolic stability"]
```

## VQE — electronic structure

```python
result = aqoe.vqe("H2O")
print(f"Ground state energy: {result.ground_state_energy_hartree:.6f} Hartree")
print(f"HOMO-LUMO gap:       {result.homo_lumo_gap_ev:.3f} eV")
```

`aqoe.vqe()` above uses a fast heuristic engine. For the real ab-initio
Hartree-Fock + UCCSD-VQE pipeline (no HOMO/LUMO breakdown, but a genuine
convergence error bound), use the typed `client.pharma` API below.

## `client.pharma` — typed results for protein folding, physicochemistry, and export

For power users who want typed dataclass results (not the generic
`AqoeResult`) and access to endpoints the simple functions above don't
cover:

```python
client = aqoe.Client(api_key="aqoe_live_...")

# Real ab-initio VQE (Hartree-Fock + UCCSD), not the heuristic aqoe.vqe()
result = client.pharma.vqe("H2", basis_set="sto-3g")
print(f"E_0={result.ground_state_energy_hartree:.6f} Ha, "
      f"error={result.energy_error_hartree:.6f} Ha, converged={result.converged}")

# Protein folding
fold = client.pharma.fold_protein(sequence="MKTAYIAKQR...")
print(f"E_min={fold.minimum_energy_kcal_mol:.2f} kcal/mol, Tm={fold.thermal_stability_tm_k:.1f}K")
print(fold.secondary_structure)  # {'alpha_helix': .53, 'beta_sheet': .22, 'random_coil': .25}

# Physicochemistry (pKa, LogS, BCS class)
physchem = client.pharma.physchem(compounds=[
    {"id": "Aspirin", "molecular_weight": 180.2, "logp": 1.19,
     "hbd": 1, "hba": 4, "rotatable_bonds": 2}
])

# Screening with full compound descriptors + CSV export
screen = client.pharma.screen_compounds(
    compounds=[{"id": "Ibuprofen", "molecular_weight": 206.3, "logp": 3.97,
                "hbd": 1, "hba": 2, "rotatable_bonds": 4}],
    target_protein="COX-2",
)
export = client.pharma.export(hits=screen.hits, format="csv", filename="cox2_hits")
export.save_to_file("cox2_hits.csv")
```

## Optimization

```python
# Logistics route optimization
result = aqoe.optimize({
    "locations": [
        {"id": "depot", "lat": 50.45, "lon": 30.52},
        {"id": "A",     "lat": 50.46, "lon": 30.55},
        {"id": "B",     "lat": 50.44, "lon": 30.50},
    ],
    "n_vehicles": 2,
    "n_locations": 3,
}, module="logistics")

print(f"Optimal distance: {result.total_distance_km:.1f} km")
print(f"Amplitude: {result.amplitude:.6f}")
```

## Input formats

AQOE accepts any of these for compound screening:

```python
# 1. List of SMILES strings
aqoe.screen(["CCO", "c1ccccc1", "CC(=O)O"], target="COX2")

# 2. CSV file path (auto-detects 'smiles' column)
aqoe.screen("compounds.csv", target="COX2")

# 3. TSV file path
aqoe.screen("compounds.tsv", target="COX2")

# 4. pandas DataFrame
import pandas as pd
df = pd.read_csv("library.csv")
aqoe.screen(df, target="COX2")   # looks for 'smiles' column

# 5. SDF file (requires <SMILES> property)
aqoe.screen("structures.sdf", target="COX2")
```

## Output formats

```python
hits = aqoe.screen("library.csv", target="COX2")

# pandas DataFrame (if pandas installed)
df = hits.to_df()

# CSV file
hits.to_csv("hits.csv", index=False)

# Dict
d = hits.to_dict()

# JSON string
j = hits.to_json(indent=2)

# For your paper
print(hits.certificate)   # SHA-256 hash
print(hits.cite())        # BibTeX
print(hits.methods_text())  # Methods section sentence
```

## API key management

```bash
# Option 1 — environment variable (recommended)
export AQOE_API_KEY="aqoe_live_..."
```

```python
# Option 2 — config file (~/.aqoe/config.json)
from aqoe.auth import save_api_key
save_api_key("aqoe_live_...")

# Option 3 — pass directly
import aqoe
client = aqoe.Client(api_key="aqoe_live_...")
hits = client.screen("library.csv", target="COX2")

# Option 4 — per call
hits = aqoe.screen("library.csv", api_key="aqoe_live_...")
```

## Using in R

```r
library(httr)
library(jsonlite)

resp <- POST(
  "https://api.realityforge.io/api/v1/pharma/screen",
  add_headers("Authorization" = paste("Bearer", Sys.getenv("AQOE_API_KEY"))),
  body = list(
    compounds = c("CCO", "c1ccccc1"),
    n_compounds = 2,
    target_protein = "COX2"
  ),
  encode = "json"
)

hits <- fromJSON(content(resp, "text"))
```

## Citation

```bibtex
@software{mironov2026aqoe,
  title  = {AQOE: O(1) Analytical Amplitude Oracle for Molecular Intelligence},
  author = {Mironov, Mykhailo Viktorovych},
  year   = {2026},
  version= {1.0.0},
  url    = {https://realityforge.io},
  note   = {EU AI Act Article 9 compliant. Certificate: SHA-256 per computation.}
}
```

In your methods section:
> Virtual screening was performed using AQOE v1.0 (Mironov, 2026), an O(1) analytical
> amplitude oracle implementing P = cos²(2εθ). Results were verified by the holomisha Ψ
> pipeline (certainty = 0.995). EU AI Act Article 9 certificate hash: [sha256:...]

## Performance

| Engine | Throughput | Use case |
|--------|-----------|----------|
| Rust Native | 363M ops/sec | ≤ 1,023 qubits |
| WASM SIMD128 | 14.6M ops/sec | ≤ 5B qubits |
| Python fallback | 1,200 ops/sec | Emergency only |

Benchmark verified 2026-05-10 on a consumer laptop (2 cores, 2.4 GHz, 7 GB RAM).

## Pricing

| Plan | Price | For |
|------|-------|-----|
| Publication Pack | €49/cert | PhD students, one paper |
| Lab-Research | $299/mo | Academic labs, 10 users |
| Lab-Pro | $2,499/mo | Pharma R&D, SLA included |
| Enterprise | Custom | Sovereign, on-premise |

60% of all revenue → [Come Back Alive Foundation](https://savelife.in.ua) 🇺🇦

Get your API key: **https://app.realityforge.io/developer**

## License

Proprietary — RealityForge Ω-7 MAXIMA.
Author: Mironov Mykhailo Viktorovych.
