# A.B.S.O.L.U.T.E. Quick Reference Card v3.0.0

**29 Commands | 10 Modules | Complete Industrial Suite**

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Command |
|----------|---------|
| `Ctrl+Shift+Q` | Compute Amplitude (selection) |
| `F1` or `Ctrl+Shift+P` | Command Palette (all 29 commands) |

### Recommended Custom Shortcuts

Add to `.vscode/keybindings.json`:

```json
[
  {"key": "ctrl+shift+m", "command": "absolute.computePoincare"},
  {"key": "ctrl+shift+r", "command": "absolute.computeRicci"},
  {"key": "ctrl+shift+n", "command": "absolute.computeRiemann"},
  {"key": "ctrl+shift+c", "command": "absolute.computeClimatePrediction"},
  {"key": "ctrl+shift+p", "command": "absolute.computePharmaScreen"},
  {"key": "ctrl+shift+b", "command": "absolute.optimizeBudget"},
  {"key": "ctrl+shift+t", "command": "absolute.detectThreats"},
  {"key": "ctrl+shift+e", "command": "absolute.optimizeEnergyGrid"},
  {"key": "ctrl+shift+u", "command": "absolute.synthesizeUIT"},
  {"key": "ctrl+shift+h", "command": "absolute.showHealth"}
]
```

## 🚀 Complete Command List (Press F1, then type)

### Core Commands (6)
- `Health` → Show System Health
- `Benchmark` → Run Engine Benchmark
- `API URL` → Set API Server
- `License` → Set License Key
- `Amplitude` → Compute for Selection
- `Docs` → Open API Documentation

### Mathematical Tools P0+P1+P2 (3)
- `Poincaré` → Geometric Engine Selection
- `Ricci` → Ricci Flow Smoothing
- `Riemann` → VQE Gradient Stability

### Climate Module (3)
- `Climate` → Disaster Prediction
- `Ocean` → Turbulence Analysis
- `Urban Heat` → Heat Island Analysis

### Pharma Module (3)
- `Drug` → Drug Screening
- `Protein` → Protein Folding
- `VQE` → Electronic Structure

### Government Module (4)
- `Budget` → Budget Optimization
- `Fraud` → Fraud Detection
- `Urban` → Urban Planning
- `Emergency` → Emergency Dispatch

### Defense Module (3)
- `Threat` → Threat Detection
- `Intel` → Intelligence Analysis
- `Crypto` → Crypto Vulnerability

### Energy Grid Module (2)
- `Energy Grid` → Grid Optimization
- `Energy Benchmark` → Grid Benchmark

### UIT Module (2)
- `UIT` → Transducer Synthesis
- `UIT Benchmark` → UIT Benchmark

### Industrial Modules (2)
- `Logistics` → Route Optimization
- `Finance` → Portfolio Optimization

## 📝 Code Snippets (Type + Tab)

| Prefix | Module |
|--------|--------|
| `abs.compute` | Core |
| `abs.logistics` | Logistics |
| `abs.finance` | Finance |
| `abs.climate` | Climate |
| `abs.pharma` | Pharma |
| `abs.poincare` | Poincaré |
| `abs.ricci` | Ricci |
| `abs.riemann` | Riemann |

## 🔧 Configuration

```json
{
  "absolute.apiUrl": "http://localhost:8000",
  "absolute.licenseKey": "YOUR_KEY",
  "absolute.showStatusBar": true
}
```

## 🐛 Troubleshooting

| Problem | Solution |
|---------|----------|
| Connection refused | Start server: `python main.py` |
| 401 Unauthorized | Set license key via F1 |
| 404 Not Found | Check API URL |
| Timeout | Check server health |

## 📊 Status Bar

- `Ω RUST` → Rust Native engine
- `Ω WASM-L` → WASM Log-Scalar
- `Ω WASM-U` → WASM Unlimited
- `Health: OK` → Server healthy

---

## 📖 Documentation

- 📘 **User Guide:** `docs/USER_GUIDE_v3.md` (800 lines)
- 🔌 **API Reference:** `docs/API_ENDPOINTS_v3.md` (996 lines)
- 📋 **Quick Reference:** `docs/QUICK_REFERENCE.md` (this file)
- 📝 **Changelog:** `CHANGELOG.md`
- 🌐 **API Docs:** `http://localhost:8000/docs` (Swagger UI)

**v3.0.0** | State Property of Ukraine
