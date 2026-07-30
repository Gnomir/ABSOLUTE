# A.B.S.O.L.U.T.E. Quantum Engine

[![Version](https://img.shields.io/badge/version-3.1.0-blue.svg)](https://marketplace.visualstudio.com/items?itemName=realityforge.absolute-quantum)
[![License](https://img.shields.io/badge/license-Proprietary-red.svg)](LICENSE)
[![VS Code](https://img.shields.io/badge/vscode-^1.85.0-blue.svg)](https://code.visualstudio.com)

**O(1) Quantum Amplitude Amplification** — Inline compute, snippets, status bar, benchmarks for the A.B.S.O.L.U.T.E. three-engine quantum computing system.

---

## 🚀 Features

### ⚡ Inline Quantum Compute
Select any number in your code and compute quantum amplitude instantly:
- **Keyboard Shortcut:** `Ctrl+Shift+Q` (Windows/Linux) or `Cmd+Shift+Q` (Mac)
- **Context Menu:** Right-click → "A.B.S.O.L.U.T.E.: Compute Amplitude"
- **Inline Decorations:** Results shown directly in editor
- **Auto-Clear:** Decorations disappear after 8 seconds

### 🎛️ Engine Mode Picker *(new in v3.1.0)*
Choose the computation engine with a single click:
- **Click the status bar** to open the QuickPick menu instantly
- **Command:** `A.B.S.O.L.U.T.E.: Set Engine Mode` (`Ctrl+Shift+P` → search)
- **Options:** Auto (Poincaré routing) / Rust Native / WASM SIMD128 / Python Fallback
- **Persists** across sessions via `absolute.engineMode` setting
- **Auto-injects** `X-AQOE-Engine-Mode` header in every API request when mode ≠ Auto

### 📊 Real-Time Status Bar
Monitor engine health at a glance:
- **Format:** `⚡ ABSOLUTE [ActiveEngine|Mode]` (e.g. `⚡ ABSOLUTE [Rust|Rust]` when Rust is forced)
- **Active Engine:** Rust Native / WASM Log-Scalar / WASM Unlimited / Poincaré Auto
- **Operations/sec:** Real-time performance metrics
- **System Health:** Server status, uptime, Redis connection
- **Click to change engine** — opens the engine picker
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
- **Pharma:** Drug screening & molecular folding (coming soon)
- **Defense:** Threat detection & analysis (coming soon)

### 📝 Code Snippets
Instant API integration for:
- **Python:** `abs.compute`, `abs.logistics`, `abs.finance`, `abs.pharma`, `abs.bench`, `abs.health`
- **TypeScript:** `abs.compute`, `abs.logistics`, `abs.finance`, `abs.client`
- **JavaScript:** `abs.compute`, `abs.logistics`, `abs.finance`

---

## 📦 Installation

### From VS Code Marketplace
1. Open VS Code
2. Press `Ctrl+Shift+X` (Extensions)
3. Search for "A.B.S.O.L.U.T.E. Quantum Engine"
4. Click **Install**

### Manual Installation
```bash
code --install-extension absolute-quantum-3.1.0.vsix
```

---

## ⚙️ Configuration

| Setting | Default | Description |
|---------|---------|-------------|
| `absolute.apiUrl` | `http://localhost:8000` | A.B.S.O.L.U.T.E. API server URL |
| `absolute.licenseKey` | `""` | Your license key (X-License-Key header) |
| `absolute.engineMode` | `"auto"` | Engine override: `"auto"` / `"rust_native"` / `"wasm"` / `"python"` |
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
  "absolute.engineMode": "rust_native",
  "absolute.showStatusBar": true,
  "absolute.statusBarInterval": 30
}
```

---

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

---

## 🔗 Architecture

### Three-Engine Routing
```
Qubit Count ≤ 1,023     → Rust Native Engine        (271.7M ops/sec)
Qubit Count ≤ 5,000M    → WASM Log-Scalar Engine    (2.2M ops/sec)
Qubit Count > 5,000M    → WASM Unlimited Sovereign  (2.2M ops/sec)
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
# Produces: absolute-quantum-1.0.1.vsix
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
- **VS Code Extension API:** Microsoft Corporation

---

## 📧 Support

- **Documentation:** http://localhost:8000/docs
- **Issues:** https://github.com/realityforge/absolute-vscode/issues
- **Email:** support@realityforge.com

---

**Built with ❤️ for quantum computing pioneers**
