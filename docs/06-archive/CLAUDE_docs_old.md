# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project Identity

**A.B.S.O.L.U.T.E.** — Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution  
**RealityForge Ω-7 MAXIMA** | Author: Inventor Mironov Mykhailo Viktorovych  
**Mission:** 60% of all revenue → "Come Back Alive" Foundation (Ukrainian Armed Forces)  
**Classification:** ULTRA-SECRET — do not reproduce or distribute the invention's core logic.

---

## Environment Requirements

- **Platform:** Windows 10 (win32), Python 3.11
- **CRITICAL:** Always use `encoding="utf-8"` when opening any file in Python
- **CRITICAL:** Always prefix Python execution with `PYTHONIOENCODING=utf-8`
- **Shell:** bash (Git Bash) — use Unix paths and syntax

---

## Common Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Start API server (development, auto-reload)
PYTHONIOENCODING=utf-8 python main.py

# Start API server (production)
APP_ENV=production PYTHONIOENCODING=utf-8 python main.py

# Run full test suite
PYTHONIOENCODING=utf-8 python -m pytest tests/ -v

# Run a single test file
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_wasm_bridge.py -v

# Run a specific test by name
PYTHONIOENCODING=utf-8 python -m pytest tests/ -k "test_name" -v

# Run with coverage
PYTHONIOENCODING=utf-8 python -m pytest tests/ --cov=. --cov-report=term-missing

# Run JWT verification (empirical, not documentation-based)
PYTHONIOENCODING=utf-8 python test_jwt_complete_verification.py

# Run quick JWT check
PYTHONIOENCODING=utf-8 python test_jwt_quick.py

# Docker production build
docker build -f Dockerfile.prod -t realityforge-absolute .
docker run -p 8000:8000 --env-file .env realityforge-absolute
```

**API endpoints after startup:**
- `http://localhost:8000/docs` — Swagger UI
- `http://localhost:8000/health` — Health + KERNEL stats
- `http://localhost:8000/metrics` — Performance metrics

---

## Architecture

### Three-Engine Computation Model

The core innovation is routing computations to one of three engines based on qubit count, managed by `kernel/engine_router.py`:

| Engine | Qubit Range | Performance | Complexity |
|--------|------------|-------------|------------|
| Rust Native | ≤ 106 | **80M ops/sec** (verified) | **O(1)** |
| WASM Log-Scalar | ≤ 5,000,000,000 | 4–5M ops/sec | O(1) |
| WASM Unlimited Sovereign | > 5B | 100M+ ops/sec | O(1) |

The WASM bridge (`engines/wasm_bridge.py`) **silently falls back to the Python engine** when `omega_core.wasm` is not initialized — always verify `simd_initialized` status in responses.

### Request Flow

```
HTTP Request
  → Middleware stack (rate_limiter → piracy_detector → license_checker
                       → performance_monitor → security_headers)
  → api/gateway.py route
  → kernel/core_processor.py  (SINGLE ENTRY POINT for all computations)
      → LicenseOrchestrator.validate()
      → ResourceManager.check()
      → EngineRouter.select_engine()
      → [AmplitudeEngine | WASMBridgeEngine | VitaEngine].run()
      → SessionManager.track()
      → KernelMonitor.record()
  → ComputationResult → JSON response
```

### Key Modules

- **`core/amplitude_engine.py`** — O(1) analytical amplitude amplification. For qubits > 512, uses log-scale approximation with intentional clamp at `log_theta = -700` (Python engine limitation — expected behaviour).
- **`core/log_tensor.py`** — IEEE 754 F64 bypass via logarithmic scaling for 10M+ qubits.
- **`core/bridge_cython.cp311-win_amd64.pyd`** — Pre-compiled Cython bridge. **Platform-specific to Windows amd64 / Python 3.11.** Do not attempt to recompile without the full Cython build environment.
- **`engines/wasm_bridge.py`** + **`core/omega_core.wasm`** — Two copies of the WASM binary exist (`core/` and `engines/`). They must remain identical versions.
- **`kernel/core_processor.py`** — The single orchestrator. All computation goes through `CoreProcessor.process()`.
- **`kernel/license_orchestrator.py`** — Validates against `https://license.absolute-quantum.com` (must be deployed before production use). Has 24-hour in-memory cache and offline fallback.
- **`api/middleware/jwt_auth.py`** — JWT HS256 + SHA3-512/bcrypt passwords. Token revocation is **in-memory only** (lost on restart) — a known production gap requiring Redis persistence.
- **`license_server/`** — Separate deployable service with its own `main.py`, database adapters, blockchain registry, and threat detection.

### License Tiers (kernel/types.py)

```
STARTER      → ≤ 1,023 qubits    ($1K/month)
PROFESSIONAL → ≤ 5B qubits       ($5K/month)
ENTERPRISE   → ≤ 5B qubits       ($25K/month)
UNLIMITED    → u64::MAX qubits    ($1M/month)
```

---

## Critical Environment Variables

These **must** be set before production deployment (see `.env.example` for generation commands):

```
JWT_SECRET_KEY       # If unset: auto-generated per-restart → all tokens invalidate on restart
LICENSE_SECRET_KEY   # Required for license server
DATABASE_URL         # PostgreSQL: postgresql://user:pass@127.0.0.1:5432/absolute_licenses
ALLOWED_ORIGINS      # Change from localhost defaults for production
```

**Warning:** The app starts without these set but issues `RuntimeWarning` and degrades gracefully (JWT tokens become ephemeral). This is intentional for development, not for production.

---

## Known Production Gaps (Phase 4 in progress)

1. **JWT revocation storage** — currently in-memory (`set`). Must be migrated to Redis (`core/redis_cache.py` already exists).
2. **License server domain** — `https://license.absolute-quantum.com` must be live before real license validation works.
3. **WASM versions** — `core/omega_core.wasm` and `engines/omega_core.wasm` must be kept in sync manually.
4. **Dockerfile.prod** — missing `PYTHONIOENCODING=utf-8`, `LANG=C.UTF-8`, `LC_ALL=C.UTF-8` environment variables.
5. **Test suite** — `tests/` folder contains only `test_wasm_bridge.py` (unit) and `test_speed.py` (performance). The archived 119-test claim refers to `tests/architect_verification_suite.py`, not the standard pytest suite.

---

## Testing Discipline

> **Do not trust pre-written test summaries.** Several test files (e.g. `test_jwt_complete_verification.py`) contain hardcoded "✅ WORKING" summaries written before execution. Always run tests empirically and read actual output.

The `tests/architect_verification_suite.py` (35K lines) is a standalone verification script, not standard pytest. Run it directly:
```bash
PYTHONIOENCODING=utf-8 python tests/architect_verification_suite.py
```

Standard pytest discovers only `tests/unit/`, `tests/integration/`, `tests/performance/`.
