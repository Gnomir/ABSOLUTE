# Change Log

All notable changes to the A.B.S.O.L.U.T.E. Quantum Engine VS Code Extension will be documented in this file.

## [3.1.0] - 2026-05-15

### Added
- **Engine Mode Selection** (`absolute.setEngineMode` command)
  - QuickPick menu to choose engine: Auto (Poincaré) / Rust Native / WASM SIMD128 / Python
  - Saved globally in VS Code settings as `absolute.engineMode`
  - Click the status bar to open the engine picker instantly
- **`engineMode` configuration setting**
  - Values: `"auto"` (default), `"rust_native"`, `"wasm"`, `"python"`
  - Persists across sessions via VS Code settings
- **`X-AQOE-Engine-Mode` header injected in all API requests**
  - When `engineMode ≠ "auto"`, the header is sent with every compute request
  - Enables per-request engine override without changing server-side saved preferences
  - Server priority: header > saved pref > tier default > Poincaré routing
- **Engine mode display in status bar**
  - Format: `⚡ ABSOLUTE [ActiveEngine|Mode]` when forced
  - Example: `⚡ ABSOLUTE [Rust|Rust]` when both active and configured engine are Rust
  - Tooltip shows: `Active engine`, `Mode override`, `Computations`, `Uptime`, `Redis status`
- **PUT method support in `apiRequest()`**
  - Required for future `/api/v1/engine-settings` integration

### Changed
- Status bar click now opens `absolute.setEngineMode` picker (was `absolute.showHealth`)
- Status bar tooltip expanded with engine mode override info and "Click to change engine mode"
- Asymptotic crossover engine displayed as `Rust∞` in status bar (was raw string)

---

## [1.0.1] - 2026-04-20

### Added
- **Retry logic with exponential backoff** for API requests
  - Automatic retry on 5xx server errors
  - Automatic retry on 429 rate limit responses
  - Automatic retry on ECONNREFUSED connection errors
  - Configurable retry count (default: 2 attempts)
  - Exponential backoff: 1s, 2s, 4s delays

- **Enhanced error messages** with context
  - Shows retry attempt status to user
  - Clear timeout error messages
  - HTTP status code visibility

### Changed
- **Increased request timeout** from 10s to 15s
  - Better support for large qubit computations
  - Reduces false timeout failures

- **Status bar timer management**
  - Properly restarts timer on configuration change
  - Prevents multiple concurrent timers
  - Cleaner resource cleanup

### Fixed
- Timer leak when changing `statusBarInterval` configuration
- Missing retry logic for transient failures
- Insufficient timeout for complex computations

### Technical
- Added `startStatusBarTimer()` helper function
- Refactored `apiRequest()` to support retry mechanism
- Improved error type casting for NodeJS errors

---

## [1.0.0] - 2026-01-15

### Initial Release

#### Features
- **Inline Quantum Compute** - Select qubit count, get amplitude instantly
- **Status Bar Integration** - Real-time engine health monitoring
- **Benchmark Dashboard** - Three-engine performance comparison
- **System Health Panel** - Complete system diagnostics
- **Logistics Optimization** - Route optimization via quantum computing
- **Finance Portfolio** - Portfolio optimization with Sharpe ratio
- **Code Snippets** - Python, TypeScript, JavaScript integration
- **Keyboard Shortcut** - Ctrl+Shift+Q for quick compute
- **Context Menu** - Right-click quantum compute
- **Configuration** - API URL, license key, display options

#### Commands
- `absolute.computeSelection` - Compute amplitude for selected qubits
- `absolute.runBenchmark` - Run three-engine benchmark
- `absolute.showHealth` - Show system health dashboard
- `absolute.openDocs` - Open API documentation
- `absolute.setApiUrl` - Configure API server URL
- `absolute.setLicenseKey` - Set license key
- `absolute.computeLogistics` - Optimize logistics route
- `absolute.computeFinance` - Optimize investment portfolio

#### Integrations
- Python snippets (abs.compute, abs.logistics, abs.finance, abs.pharma, abs.bench, abs.health)
- TypeScript snippets (abs.compute, abs.logistics, abs.finance, abs.client)
- JavaScript snippets (abs.compute, abs.logistics, abs.finance)

---

## Version Format
- Uses [Semantic Versioning](https://semver.org/)
- Format: MAJOR.MINOR.PATCH

## Types of Changes
- **Added** - New features
- **Changed** - Changes in existing functionality
- **Deprecated** - Soon-to-be removed features
- **Removed** - Now removed features
- **Fixed** - Bug fixes
- **Security** - Security improvements
