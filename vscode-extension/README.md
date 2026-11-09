# A.B.S.O.L.U.T.E. Quantum Engine

[![Version](https://img.shields.io/badge/version-4.0.0-blue.svg)](https://marketplace.visualstudio.com/items?itemName=realityforge.absolute-quantum)
[![License](https://img.shields.io/badge/license-Proprietary-red.svg)](LICENSE)
[![VS Code](https://img.shields.io/badge/vscode-^1.85.0-blue.svg)](https://code.visualstudio.com)

**O(1) Quantum Amplitude Amplification + P0+P1+P2 Mathematical Tools** — Inline compute, snippets, status bar, benchmarks for the A.B.S.O.L.U.T.E. three-engine quantum computing system.

> **v4.0 (2026-08-08):** every command's request/response shape was audited
> against the live backend and fixed where it had drifted (most had) — see
> [CHANGELOG.md](CHANGELOG.md#400---2026-08-08) for the full list. The 8
> Defense v3.0 commands were removed (that domain now lives in a separate
> private repo); Pharma-Chem lab lookups, Drug Discovery Pipeline, Cascade
> Screening, the unified Chemistry engine, Toxicity Prediction, and EU AI
> Act Article 9 Compliance were added.

📖 **[Complete User Guide with Keyboard Shortcuts →](docs/USER_GUIDE_v3.md)**

---

## 🚀 Features

### ⚡ Inline Quantum Compute
Select any number in your code and compute quantum amplitude instantly:
- **Keyboard Shortcut:** `Ctrl+Shift+Q` (Windows/Linux) or `Cmd+Shift+Q` (Mac)
- **Context Menu:** Right-click → "A.B.S.O.L.U.T.E.: Compute Amplitude"
- **Inline Decorations:** Results shown directly in editor
- **Auto-Clear:** Decorations disappear after 8 seconds

### 📊 Real-Time Status Bar
Monitor engine health at a glance:
- **Active Engine:** Rust Native / WASM Log-Scalar / WASM Unlimited
- **Operations/sec:** Real-time performance metrics
- **System Health:** Server status, uptime, Redis connection
- **Auto-Refresh:** Configurable interval (default: 30s)

### 🏎️ Benchmark Dashboard
Compare all three engines side-by-side:
- **Rust Native:** ≤1023 qubits (271.7M ops/sec)
- **WASM Log-Scalar:** ≤5B qubits (2.2M ops/sec)
- **WASM Unlimited Sovereign:** >5B qubits (2.2M ops/sec)
- **O(1) Complexity:** Verified constant-time computation

### 🔧 Industry-Specific Commands
- **Logistics:** Route optimization for delivery networks
- **Finance:** Portfolio optimization with Sharpe ratio
- **Climate:** Disaster prediction, ocean turbulence, urban heat analysis ✅
- **Pharma:** Drug screening, protein folding, VQE electronic structure ✅
- **Government:** Budget optimization, fraud detection, urban planning, emergency dispatch ✅
- **Energy Grid:** Load balancing, renewable integration, cost optimization ✅
- **UIT:** Universal Inverse Transducer — synthesize a parameter recipe for a target property (pharma/materials/chemical/defense/energy) ✅
- **Pharma-Chem:** Live molecule/protein lookups via PubChem/AlphaFold/UniProt ✅
- **Drug Discovery / Cascade Screening:** O(1)+√N pipelines with EU AI Act certification ✅
- **Chemistry:** Unified VQE/bond/kinetics/folding engine ✅
- **EU AI Act Compliance:** Article 9 assessment + certificate issuance ✅

### 🔬 P0+P1+P2 Mathematical Tools (NEW)
- **Poincaré Disk (P1):** Geometric engine selection via hyperbolic radius R(N) = tanh(N/1023)
- **Ricci Flow (P2):** Energy landscape smoothing for protein folding using Hamilton's Ricci flow
- **Riemann Sphere (P2):** Stable VQE gradient computation near ε = 0 (North Pole stability)

### 📝 Code Snippets
Instant API integration for:
- **Python:** `abs.compute`, `abs.logistics`, `abs.finance`, `abs.climate`, `abs.pharma`, `abs.bench`, `abs.health`, `abs.poincare`, `abs.ricci`, `abs.riemann`, `abs.sdk.math`
- **TypeScript:** `abs.compute`, `abs.logistics`, `abs.finance`, `abs.climate`, `abs.client`, `abs.poincare`, `abs.ricci`, `abs.riemann`, `abs.sdk.math`
- **JavaScript:** `abs.compute`, `abs.logistics`, `abs.finance`, `abs.climate`

## 📚 Documentation

- 📘 **[User Guide (v3.0.0)](docs/USER_GUIDE_v3.md)** - Complete manual with examples (800 lines)
- 🔌 **[API Reference](docs/API_ENDPOINTS_v3.md)** - All 25 endpoints documented (996 lines)
- 📋 **[Quick Reference](docs/QUICK_REFERENCE.md)** - Keyboard shortcuts & commands
- 📝 **[Changelog](CHANGELOG.md)** - Version history
- 🔬 **[Math Tools Guide](docs/P0P1P2_USER_GUIDE.md)** - Poincaré, Ricci, Riemann

---

## 📦 Installation

### From VS Code Marketplace
1. Open VS Code
2. Press `Ctrl+Shift+X` (Extensions)
3. Search for "A.B.S.O.L.U.T.E. Quantum Engine"
4. Click **Install**

### Manual Installation
```bash
code --install-extension absolute-quantum-2.0.0.vsix
```

---

## ⚙️ Configuration

| Setting | Default | Description |
|---------|---------|-------------|
| `absolute.apiUrl` | `http://localhost:8000` | A.B.S.O.L.U.T.E. API server URL |
| `absolute.licenseKey` | `""` | Your license key (X-License-Key header) |
| `absolute.showStatusBar` | `true` | Show engine status in status bar |
| `absolute.statusBarInterval` | `30` | Status bar refresh interval (seconds) |
| `absolute.defaultQubits` | `1000` | Default qubit count for inline compute |
| `absolute.inlineDecorationsEnabled` | `true` | Show inline amplitude results |

### Setting via UI
1. Open Settings (`Ctrl+,`)
2. Search for "A.B.S.O.L.U.T.E."
3. Configure as needed

### Setting via JSON
```json
{
  "absolute.apiUrl": "http://localhost:8000",
  "absolute.licenseKey": "ABS-PRO-2026-XXXXXXXX",
  "absolute.showStatusBar": true,
  "absolute.statusBarInterval": 30
}
```

---

## 📚 Documentation

- **[P0+P1+P2 User Guide](docs/P0P1P2_USER_GUIDE.md)** — Comprehensive guide with examples, troubleshooting, and best practices
- **[CHANGELOG.md](CHANGELOG.md)** — Version history and release notes
- **[AUDIT_REPORT.md](AUDIT_REPORT.md)** — Code audit and quality report

## 🎮 Usage

### Quick Start
1. **Start A.B.S.O.L.U.T.E. API Server**
   ```bash
   python main.py
   ```

2. **Configure Extension**
   - Set API URL: `Ctrl+Shift+P` → "A.B.S.O.L.U.T.E.: Set API Server URL"
   - Set License Key: `Ctrl+Shift+P` → "A.B.S.O.L.U.T.E.: Set License Key"

3. **Compute Amplitude**
   - Type a number (e.g., `1000`)
   - Select it
   - Press `Ctrl+Shift+Q`
   - Result appears inline!

### Commands

| Command | Shortcut | Description |
|---------|----------|-------------|
| `absolute.computeSelection` | `Ctrl+Shift+Q` | Compute amplitude for selected qubits |
| `absolute.runBenchmark` | - | Run three-engine benchmark |
| `absolute.showHealth` | - | Show system health dashboard |
| `absolute.openDocs` | - | Open API documentation |
| `absolute.setApiUrl` | - | Configure API server URL |
| `absolute.setLicenseKey` | - | Set license key |
| `absolute.computeLogistics` | - | Optimize logistics route |
| `absolute.computeFinance` | - | Optimize investment portfolio |
| `absolute.computeClimatePrediction` | - | **Climate:** Disaster risk prediction |
| `absolute.computeOceanTurbulence` | - | **Climate:** Ocean turbulence analysis |
| `absolute.computeUrbanHeat` | - | **Climate:** Urban heat island mitigation |
| `absolute.computePoincare` | - | **P1:** Geometric engine selection via Poincaré disk |
| `absolute.computeRicci` | - | **P2:** Ricci flow energy landscape smoothing |
| `absolute.computeRiemann` | - | **P2:** VQE gradient stability via Riemann sphere |

---

## 🔗 Architecture

### Three-Engine Routing
```
Qubit Count ≤ 1,023     → Rust Native Engine        (271.7M ops/sec)
Qubit Count ≤ 5,000M    → WASM Log-Scalar Engine    (2.2M ops/sec)
Qubit Count > 5,000M    → WASM Unlimited Sovereign  (2.2M ops/sec)
```

### P0+P1+P2 Geometric Engine Selection
```
Hyperbolic Radius R(N) = tanh(N/1023)
  R < 0.099   → rust_native (N < 106)
  0.099-0.762 → asymptotic_crossover (106-1023)
  0.762-0.999 → wasm_log_tensor (1024-10000)
  R ≥ 0.9999  → wasm_unlimited_sovereign (N ≥ 10000)
```

### O(1) Complexity
All engines achieve **constant-time computation** via analytical quantum amplitude amplification:
- **No iterative simulation** — direct mathematical computation
- **Grover's formula:** `k = π/(4θ)` optimal iterations
- **Analytical solution:** `amplitude = sin((2k + 1)θ)`

---

## 🛠️ Development

### Prerequisites
- Node.js ≥ 18
- npm ≥ 9
- VS Code ≥ 1.85

### Build from Source
```bash
cd vscode-extension
npm install
npm run compile
```

### Watch Mode (Auto-Recompile)
```bash
npm run watch
```

### Package Extension
```bash
npm run package
# Produces: absolute-quantum-2.0.0.vsix
```

### Linting
```bash
npm run lint
```

---

## 📋 API Endpoints

The extension communicates with these A.B.S.O.L.U.T.E. API endpoints:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/optimize/compute` | POST | Quantum amplitude computation |
| `/api/v1/benchmark` | POST | Engine benchmark |
| `/api/v1/logistics/route` | POST | Route optimization |
| `/api/v1/finance/portfolio` | POST | Portfolio optimization |
| `/api/v1/climate/predict` | POST | Climate disaster prediction |
| `/api/v1/climate/ocean-turbulence` | POST | Ocean turbulence analysis |
| `/api/v1/climate/urban-heat` | POST | Urban heat island mitigation |
| `/api/v1/math/poincare/{qubits}` | GET | Poincaré disk regime selection (P1) |
| `/api/v1/math/ricci/smooth` | POST | Ricci flow energy smoothing (P2) |
| `/api/v1/math/riemann/gradient` | POST | Riemann sphere VQE gradient (P2) |
| `/health` | GET | System health check |
| `/docs` | GET | API documentation (Swagger) |

### Request Headers
```
Content-Type: application/json
X-License-Key: YOUR_LICENSE_KEY  (optional but recommended)
```

---

## 🔄 Retry Logic

The extension includes **automatic retry with exponential backoff**:

- **5xx Server Errors:** Retry up to 2 times
- **429 Rate Limit:** Retry up to 2 times
- **ECONNREFUSED:** Retry up to 2 times
- **Timeout (15s):** Retry up to 2 times
- **Backoff Delays:** 1s → 2s → 4s

---

## 🐛 Troubleshooting

### Extension Not Connecting
1. Verify API server is running: `http://localhost:8000/health`
2. Check API URL configuration
3. Verify license key (if required)
4. Check VS Code Developer Tools (`Help → Toggle Developer Tools`)

### Timeout Errors
- Increase timeout by modifying `apiRequest()` in `src/extension.ts`
- Check server performance for large qubit counts
- Verify network connectivity

### Status Bar Not Updating
1. Check `absolute.showStatusBar` is `true`
2. Verify `absolute.statusBarInterval` is set correctly
3. Restart VS Code

---

## 📊 Performance

### Typical Response Times
| Qubits | Engine | Latency |
|--------|--------|---------|
| 100 | Rust Native | <1ms |
| 1,023 | Rust Native | <2ms |
| 10,000 | WASM Log-Scalar | <5ms |
| 1,000,000 | WASM Log-Scalar | <10ms |
| 5,000,000,000 | WASM Unlimited | <50ms |

---

## 📝 Changelog

### v2.1.0 (2026-05-13)
- **Climate Module Integration**
  - Added climate disaster prediction command
  - Added ocean turbulence analysis command
  - Added urban heat island mitigation command
  - New commands: `computeClimatePrediction`, `computeOceanTurbulence`, `computeUrbanHeat`
  - Webview dashboards with EU AI Act compliance badges
  - Risk level visualization (minimal → critical)
  - Golden spiral turbulence detection
  - Voronoi-based urban planting optimization

### v2.0.0 (2026-05-06)
- **P0+P1+P2 Mathematical Tools Integration**
  - Added Poincaré disk geometric engine selection (P1)
  - Added Ricci flow energy landscape smoothing (P2)
  - Added Riemann sphere atlas for VQE gradients (P2)
  - New commands: `computePoincare`, `computeRicci`, `computeRiemann`
  - New snippets: `abs.poincare`, `abs.ricci`, `abs.riemann`, `abs.sdk.math`
  - Webview dashboards for mathematical tools with detailed explanations

### v1.0.1 (2026-04-28)
- Initial release with quantum amplitude amplification

See [CHANGELOG.md](CHANGELOG.md) for detailed version history.

---

## 📜 License

Proprietary — A.B.S.O.L.U.T.E. Quantum Computing Platform

**Author:** Inventor Mironov Mykhailo Viktorovych  
**Organization:** RealityForge Ω-7 MAXIMA

---

## 🙏 Acknowledgments

- **Three-Engine Architecture:** Rust Native, WASM Log-Scalar, WASM Unlimited Sovereign
- **O(1) Complexity:** Analytical quantum amplitude amplification
- **Grover's Algorithm:** Optimal iteration calculation
- **P0+P1+P2 Mathematical Rigor:**
  - Poincaré disk metric for geometric engine selection
  - Ricci flow for protein folding energy landscape smoothing
  - Riemann sphere atlas for stable VQE gradient computation
- **VS Code Extension API:** Microsoft Corporation

---

## 📧 Support

- **Documentation:** http://localhost:8000/docs
- **Issues:** https://github.com/realityforge/absolute-vscode/issues
- **Email:** support@realityforge.com

---

**Built with ❤️ for quantum computing pioneers**
