# Changelog

All notable changes to the A.B.S.O.L.U.T.E. Quantum Engine VS Code Extension will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [4.0.0] - 2026-08-08

### 🩺 **Major Release: Bring the extension back in sync with the live backend**

A full audit against the current `api/routes/*.py` found the extension's
request/response shapes had drifted heavily from the real API across almost
every domain (wrong field names, wrong units/scale, wrong URLs, an
activation-breaking duplicate command registration, and 8 commands pointing
at a `defense.py` module that no longer exists in this repo). This release
fixes every command that was actually broken, and adds coverage for the
pharma/compliance capabilities built since v3.2.

### Fixed (severity-ranked)

- **Activation-breaking bug:** `absolute.computePharmaScreen` was registered
  twice in `activate()` — `vscode.commands.registerCommand()` throws on a
  duplicate ID, which silently broke registration of every command after it
  (Pharma ADMET/PhysChem/Export, all Defense v3.0, Security, Credits).
- **Systemic response-shape bug:** nearly every command expected a
  `{"result": {...}}` JSON envelope; the real backend returns flat objects
  everywhere. Fixed across ~25 commands.
- `absolute.computeSelection` (Ctrl+Shift+Q, the flagship command) posted to
  the nonexistent `/optimize/compute` with the wrong body shape — now uses
  the real `/optimize` contract.
- `absolute.runBenchmark` used `POST` with a fictional body against a `GET`,
  no-body endpoint, and read a `benchmarks[]` array that doesn't exist —
  fixed to `GET` and the real `metrics.engines` dict shape.
- `absolute.showHealth` / the status bar read `uptime_seconds`,
  `rust_available`/`wasm_available` booleans, and a `redis_connected`
  boolean that don't exist on `/health` — rewritten against the real
  `engine`/`kernel`/`redis`/`kernel_stats` shape.
- Climate: `computeOceanTurbulence` sent `{location:{lat,lon}}` to an
  endpoint that takes a named `ClimateRegion` enum, and both ocean/urban-heat
  commands hit hyphenated URLs (`ocean-turbulence`, `urban-heat`) — real
  routes use underscores.
- `computeLogistics` / `computeFinance` (portfolio) sent a bare qubit count
  instead of real `locations[]`/`assets[]` payloads — both 422'd on every
  call; rewritten to generate a valid synthetic payload.
- Finance v3.0 (Black-Scholes, Fixed Income, Credit Risk, VaR): wrong field
  names and wrong units (fractions sent where the API expects percentages)
  across all four. Credit Risk was rebuilt entirely around the real
  Altman Z'/Basel III inputs (`debt_to_equity`, `interest_coverage`, ...).
- Government v4.0 (Tax Gap, Compliance, Debt, RIA, KPI, Procurement): field
  name/unit mismatches in 5 of 6; Procurement's tender shape was rebuilt
  from scratch.
- Pharma ADMET / PhysChem / Export: ADMET didn't wrap its single compound in
  the required `compounds[]` array; Export assumed a JSON body with file
  content, but `/pharma/export` actually streams a raw CSV/TSV file — added
  a raw-text HTTP client (`apiRequestRaw`) instead of forcing it through the
  JSON-only `apiRequest`.
- Energy Grid, UIT Synthesis, Security Audit, Credits Balance: each sent a
  fictional payload to a real endpoint with a completely different, real
  contract — all rewritten (UIT is now a genuine inverse-design tool: give
  it a target property value, it returns the parameter recipe).
- `apiRequest`/`apiRequestRaw` error handling now parses the backend's
  `{"detail": "..."}` shape (standard FastAPI error body, and what the new
  free/credit-tier 402/403 responses use) instead of showing a raw truncated
  JSON blob.

### Removed

- **8 Defense v3.0 commands** (`detectThreats`, `analyzeIntelligence`,
  `assessCrypto`, `computeDefensePUF/SitRep/STANAG/ISR/EW`) — the military
  domain (`api/routes/defense.py` and friends) was split into a separate
  private repository; these always 404'd in this codebase.

### Added

- **Pharma-Chem lab lookups:** `computePharmaChemLookup` (name/SMILES →
  PubChem profile), `computePharmaChemBatchLookup`, `computePharmaChemProtein`
  (AlphaFold/UniProt).
- **Drug Discovery Pipeline** (`computePharmaDiscoveryScreen`) — the
  O(1) + Precognition √N + EU AI Act cert pipeline.
- **Multi-Stage Cascade Screening** (`computePharmaCascadeScreen`).
- **Unified Chemistry Engine** (`computeChemistry`) — VQE, bond analysis,
  reaction kinetics/enthalpy, protein folding, electronegativity, ionization
  potential via the single `/chemistry` endpoint.
- **Toxicity Prediction** (`computePharmaToxicityPredict`) — real trained
  Tox21/AQUA transformer classifier, not a heuristic.
- **EU AI Act Article 9 Compliance** (`computeComplianceAssess` +
  `computeComplianceCertify`) — assess chains straight into certify via a
  remembered `assessment_id`.

---

## [3.0.0] - 2026-05-13

### 🚀 **Major Release: Complete Industrial Module Integration**

This release adds **20 new commands** covering all A.B.S.O.L.U.T.E. industrial modules,
transforming the extension into a comprehensive quantum computing development environment.

### Added

#### **P0+P1+P2 Mathematical Tools (3 commands)**
- `absolute.computePoincare` - Poincaré Disk Geometric Engine Selection
- `absolute.computeRicci` - Ricci Flow Energy Landscape Smoothing
- `absolute.computeRiemann` - Riemann Sphere VQE Gradient Computation

#### **Climate Module (3 commands)**
- `absolute.computeClimatePrediction` - Climate Disaster Prediction with early warning system
- `absolute.computeOceanTurbulence` - Ocean Turbulence Analysis with vortex detection
- `absolute.computeUrbanHeat` - Urban Heat Island Analysis with optimization recommendations

#### **Pharma Module (3 commands)**
- `absolute.computePharmaScreen` - Drug Screening with binding energy analysis
- `absolute.computeProteinFold` - Protein Folding with RMSD calculation
- `absolute.computeVQE` - VQE Electronic Structure for molecular modeling

#### **Government Module (4 commands)**
- `absolute.optimizeBudget` - Budget Optimization across multiple departments
- `absolute.detectFraud` - Fraud Detection in procurement with risk indexing
- `absolute.optimizeUrban` - Urban Infrastructure Planning with load balancing
- `absolute.dispatchEmergency` - Emergency Response Dispatch with priority assignment

#### **Defense Module (3 commands)**
- `absolute.detectThreats` - Network Threat Detection with severity analysis
- `absolute.analyzeIntelligence` - Intelligence Source Analysis with pattern recognition
- `absolute.assessCrypto` - Cryptographic Vulnerability Assessment for post-quantum security

#### **Energy Grid Module (2 commands)**
- `absolute.optimizeEnergyGrid` - Grid Load Balancing with renewable integration
- `absolute.benchmarkEnergyGrid` - Performance Benchmarking for grid optimization

#### **UIT Module (2 commands)**
- `absolute.synthesizeUIT` - Universal Inverse Transducer Synthesis
- `absolute.benchmarkUIT` - UIT Performance Benchmarking

#### **Webview Dashboards (14 panels)**
- Interactive HTML dashboards for all new modules with:
  - Real-time metrics display
  - Color-coded severity indicators
  - Tabular result views
  - Performance statistics

#### **TypeScript Interfaces (25 types)**
- Complete type definitions for all API responses
- Strong typing for all industrial module results
- Nested type support for complex data structures

### Changed

- **Version:** Bumped from 2.1.0 to 3.0.0 (major release)
- **Package.json:** Added 14 new command entries
- **README.md:** Updated feature matrix with all modules marked as complete ✅
- **Extension.ts:** Expanded from 641 to 1,993 lines (+210% codebase growth)

### Technical Details

- **Total Commands:** 29 (9 existing + 20 new)
- **Total Webview Helpers:** 14 (all new)
- **Total TypeScript Interfaces:** 28 (3 existing + 25 new)
- **Compilation:** ✅ Zero errors
- **Code Quality:** All commands follow existing patterns
- **Error Handling:** Comprehensive try-catch with user-friendly messages

### Architecture

All new commands follow the established pattern:
1. User input validation via `showInputBox` / `showQuickPick`
2. Progress notification via `withProgress`
3. API call via `apiRequest<T>` with type safety
4. Result display via dedicated webview panel
5. Error handling with contextual messages

---

## [2.1.0] - Previous Release

### Added
- Climate Module integration (3 commands)
- P0+P1+P2 Mathematical Tools (3 commands)
- Climate prediction, ocean turbulence, urban heat analysis
- Poincaré, Ricci, Riemann mathematical computations

### Existing Features (from 2.0.0 and earlier)
- Core quantum amplitude amplification
- Logistics route optimization
- Finance portfolio optimization
- Real-time status bar monitoring
- Benchmark dashboard
- Code snippets (Python, TypeScript, JavaScript)
- Inline decorations
- API configuration

---

## Summary

### Version Progression
- **v2.0.0:** Core quantum computing + Logistics + Finance
- **v2.1.0:** Climate Module + Mathematical Tools
- **v3.0.0:** Complete industrial module integration (Pharma, Government, Defense, Energy, UIT)

### Module Coverage
| Module | Commands | Status |
|--------|----------|--------|
| Core | 6 | ✅ Complete |
| Logistics | 1 | ✅ Complete |
| Finance | 1 | ✅ Complete |
| Math Tools (P0+P1+P2) | 3 | ✅ Complete |
| Climate | 3 | ✅ Complete |
| Pharma | 3 | ✅ Complete |
| Government | 4 | ✅ Complete |
| Defense | 3 | ✅ Complete |
| Energy Grid | 2 | ✅ Complete |
| UIT | 2 | ✅ Complete |
| **TOTAL** | **29** | **✅ Complete** |

---

**Author:** Inventor Mironov Mykhailo Viktorovych  
**License:** Proprietary - State Property of Ukraine  
**Classification:** RESTRICTED
