# VSCode Extension Documentation Index

**Extension:** A.B.S.O.L.U.T.E. Quantum Engine  
**Version:** 3.1.0  
**Last Updated:** 2026-05-15

---

## 📚 Available Documents

| Document | Description | Size |
|----------|-------------|------|
| [README.md](README.md) | **User Guide** - Complete installation, configuration, and usage instructions | 7.8 KB |
| [CHANGELOG.md](CHANGELOG.md) | **Version History** - All changes from v1.0.0 to v3.1.0 | 3.5 KB |
| [AUDIT_REPORT.md](AUDIT_REPORT.md) | **Audit Report** - Full technical audit, fixes, and production readiness | 9.7 KB |

---

## 🎯 Quick Navigation

### For Users
- **Start here:** [README.md](README.md)
  - Installation instructions
  - Configuration guide
  - Usage examples
  - Troubleshooting

### For Developers
- **Code location:** `vscode-extension/src/extension.ts`
- **Build instructions:** See [README.md](README.md#-development)
- **Changelog:** [CHANGELOG.md](CHANGELOG.md)

### For QA/Review
- **Audit report:** [AUDIT_REPORT.md](AUDIT_REPORT.md)
  - Issues found and fixed
  - Security analysis
  - Performance metrics
  - Production readiness checklist

---

## 📦 Extension Overview

The A.B.S.O.L.U.T.E. VS Code Extension provides:

- ⚡ **Inline Quantum Compute** - Compute amplitudes directly in editor
- 📊 **Real-Time Status Bar** - Monitor engine health
- 🏎️ **Benchmark Dashboard** - Compare all three engines
- 📝 **Code Snippets** - Python, TypeScript, JavaScript
- 🔧 **Industry Commands** - Logistics, Finance optimization

### Key Features in v3.1.0
- ✅ **Engine Mode Picker** — `setEngineMode` QuickPick: Auto / Rust Native / WASM SIMD128 / Python
- ✅ **`engineMode` setting** — persists across sessions (`"auto"` / `"rust_native"` / `"wasm"` / `"python"`)
- ✅ **`X-AQOE-Engine-Mode` header** — injected automatically in every API request when mode ≠ auto
- ✅ **Status bar engine display** — format `⚡ ABSOLUTE [ActiveEngine|Mode]`
- ✅ Click status bar to open engine picker instantly

### Key Features in v1.0.1
- ✅ Retry logic with exponential backoff
- ✅ Increased timeout (15s)
- ✅ Enhanced error messages
- ✅ Proper timer management

---

## 🔗 Related Documentation

| Resource | Location |
|----------|----------|
| API Reference | [`docs/technical/API_REFERENCE.md`](../../technical/API_REFERENCE.md) |
| Usage Guide | [`docs/for-clients/USAGE_GUIDE.md`](../USAGE_GUIDE.md) |
| Technical Whitepaper | [`docs/technical/TECHNICAL_WHITEPAPER.md`](../../technical/TECHNICAL_WHITEPAPER.md) |
| Main Documentation Index | [`docs/INDEX.md`](../../INDEX.md) |

---

## 📊 Version Status

```
Version: 3.1.0
Status: ✅ PRODUCTION READY
Compiled: YES  (absolute-quantum-3.1.0.vsix — 78.08 KB, 22 files)
Tested: YES
Documented: YES
Audited: YES
```

---

**Last audited:** 2026-05-15  
**Audited by:** AI Chief Architect  
**Approved for:** Production deployment
