# ARCHITECTURE.md

Architecture: Three-Engine Computation Model, WASM Singleton, Request Flow, Security, Project Structure, Pydantic V2, Module Pattern.

**Імпортується в CLAUDE.md через `@docs/ARCHITECTURE.md`** — обов'язково для роботи з API, engines, модулями.

---

## Architecture

**Core independence contract:** `core/` is frozen, hash-verified (see
`core/CORE_FREEZE_CERTIFICATE.md`), and must never import anything from
`api/`, domain modules, or third-party web/DB frameworks — the dependency
direction is always consumer → core, never the reverse. Canonical
terminology, the exact public contract, required invariants, and the
integration rules that keep it that way are in `docs/CORE_GLOSSARY.md`.
Read it before adding any new code that touches `core/*.py`.

### Three-Engine Computation Model (Current Implementation)

All six industry modules (logistics, finance, defense, pharma, government, plus optimize/chemistry/benchmark) use identical three-tier engine routing:

| Engine | Qubit Range | Throughput (batch 10k, warm) | Peak | Complexity | Usage |
|--------|------------|------------------------------|------|------------|-------|
| Rust Native — real computation (asin/Horner) | 1 – 53 | **91–160M ops/sec** avg (scales with N) | **160M ops/sec** peak (N=53) | **O(1)** | Starter tier |
| Rust Native — constant-fill (`slice::fill`) | 54 – 1,023 | **1.21B ops/sec** avg | **1.35B ops/sec** peak | **O(1)** | Starter tier |
| WASM SIMD128 | ≤ 5,000,000,000 | **135M ops/sec** avg | **150M ops/sec** peak | O(1) | Professional tier |
| WASM Unlimited Sovereign | > 5B | ~4.0M ops/sec @ 5B qubits | scales with batch | O(1) | Enterprise/Unlimited |
| Python fallback | Any | **22.8M ops/sec** avg | **23.5M ops/sec** peak | O(1) | Emergency only |

> **K-459 (04.10.2026, audit/findings/K.md) — the old single "Rust Native | ≤1,023 | 1.25B/1.35B" row mixed two
> qualitatively different mechanisms under one headline number.** `benchmark_native_vs_wasm.py` fixes `qubits=1000`
> (see its own header comment) — qubits≥54 is theta-underflow territory where the engine just fills the output array
> with a constant via `slice::fill()` (memory-bandwidth-bound, not compute-bound), confirmed live: throughput jumps
> ~7.5× at the exact qubits=53→54 boundary (159.7M → 1219.5M ops/sec, measured 04.10.2026, same hardware class as
> below). The real per-element `asin`/Horner-polynomial computation only happens for qubits≤53 (the row this table
> used to label "1.25B" for the *whole* ≤1,023 range never actually reflected the Golden-Zone compute cost a real
> small-batch screen pays). Split into two rows above so neither number overstates the other's regime. Found by
> applying the same before/after-regime benchmark methodology used to catch an equivalent mislabeled figure in a
> separate, unrelated codebase audited the same day.

> **Benchmark hardware:** consumer laptop, **8 cores, 16 GB RAM, no GPU**; `benchmark_native_vs_wasm.py`, batch=10 000, qubits=1 000, iterations=200, 10 warmup runs (constant-fill row). Golden-Zone row (1-53) measured 04.10.2026 via direct `OmegaNativeEngine.run_batch()` calls, batch=10 000, 20 timed runs, 5 warmup. Speedup: Native (constant-fill) vs Python **54.7×**, Native (constant-fill) vs WASM **9.2×**.
>
> **Important — this is a single-core speed gain, NOT a core-count gain.** `process_amplification_batch()` in `core/native_extension/src/lib.rs` deliberately runs single-threaded — 8 Rayon threads measure 30% *slower* than 1 thread for this exact workload (thread-pool overhead + false sharing dominate when per-item work is sub-microsecond). Adding more cores/nodes does not multiply this specific single-batch number; it helps three *different* things instead: (1) serving many concurrent customer requests in parallel (horizontal scaling), (2) running many more parallel multi-start restarts for the NP-hard solvers (genuine solution-quality gain, not raw ops/sec), and (3) unlocking GPU-only paths (e.g. the AQUA Triton attention kernel in `core/aqua_triton_kernel.py`, which only activates when `x.is_cuda`).
>
> **AQUA Triton attention kernel (`core/aqua_triton_kernel.py`) — current status, GPU-only (Tesla T4):**
> 1. **Memory scaling is real:** at context length 16384/32768, vanilla Softmax attention (with Flash Attention) crashes with CUDA OOM; both AQUA PyTorch and AQUA Triton complete successfully.
> 2. **Wall-clock speed:** AQUA is 3-9× *slower* than Softmax at every context length Softmax can complete. The Triton JIT kernel beats plain AQUA PyTorch only at short contexts (~1.7-2× at 1024-2048) and is statistically indistinguishable from it at long contexts.
> 3. **Open limitation:** cosine similarity between AQUA's attention output and real Softmax attention output measures only ≈0.63 (n_qubits=32/64, raw and row-normalized) — AQUA's output is not a close numerical match to standard attention by this metric; the gap is not localized to normalization (theta_N scaling / tau / learned params remain candidate causes, unresolved).
>
> A separate, reproducible positive result: on a real Tox21 NR-AR classification task (7265 molecules), the `aqua_rms` attention variant slightly beats Softmax on validation AUC (0.8105 vs 0.8087).
>
> **`target-cpu` build flag:** the Linux Docker build target (`x86_64-unknown-linux-gnu`) compiles with `[target.x86_64-unknown-linux-gnu] rustflags = ["-C", "target-cpu=x86-64-v3"]` (`core/native_extension/.cargo/config.toml`) — a portable AVX2+FMA+BMI2 baseline, deliberately not `target-cpu=native` (a Docker image built once may run on different hardware than it was built on, and `native` risks SIGILL on an older host CPU; `x86-64-v3` is supported by effectively every x86-64 CPU since 2013). This gives LLVM auto-vectorization (AVX2 VFMADD256) for the **qubits≤53 regime** (`process_amplification_native`'s per-element Horner-polynomial loop): ~163M ops/sec. The **qubits>53 regime** is unaffected by this flag — theta is computed once (O(1)) and the batch filled via `slice::fill()`, which is memory-bandwidth-bound, not compute-bound, so wider vector registers don't help there. Practical impact: this speeds up realistic small-batch interactive screens (a researcher testing 5-20 named compounds through the web UI, `qubits = n_compounds × 4or5` ≤ 53) far more than the large-N synthetic benchmark number suggests.

**WASM throughput is batch-dependent:**

| Batch size (targets/call) | WASM throughput | Rust Native (qubits=1000) |
|--------------------------|----------------|--------------------------|
| 1 | ~930 ops/sec (1.07ms/call) | ~360,000 ops/sec |
| 100 | ~140,000 ops/sec | ~21.9M ops/sec |
| 1,000 | ~1,050,000 ops/sec | ~13.1M ops/sec |
| 10,000 | **~4,450,000 ops/sec** | **~38,400,000 ops/sec** |
| 100,000 | ~4,670,000 ops/sec | ~27,700,000 ops/sec |

Root cause: wasmtime-py bridge overhead (~0.75ms/call) is fixed per-call regardless of batch size. For peak throughput always batch targets — never call `run(qubits, [single_value])` in a loop.

**Core formula:** `P = cos²(2εθ)` where `ε = k − k_raw ∈ [-0.5, 0.5]` (rounding overshoot). This is the exact identity `sin²((2k+1)θ) = cos²(2εθ)`. Computing cos of the tiny angle `2εθ` instead of sin of the large angle `(2k+1)θ ≈ π/2` avoids catastrophic cancellation. For large N, `θ → 0` so `cos²(0) = 1.0` exactly — no special branch needed.

**Amplitude components (x, y):** For large qubits (>100), optimal Grover iterations place amplitude in y-component: `y = cos(2εθ) ≈ 1`, `x = -sin(2εθ) ≈ 0`. Always use: `dominant_amp = max(abs(x), abs(y))` (NOT just x).

**Log-scalar failure-probability theorem — the actual solution to the large-N precision problem — verified π-free, 0% error at 100-digit precision.** For N large enough that `P` itself saturates to `1.0` (float64 can't represent `1 - P_fail` for tiny `P_fail`), the platform tracks `log₂(P_fail)` directly instead: `log₂(P_fail) = 2 + 2·log₂|ε| + log₂(M) − N`. This formula contains **no π** — π only ever appears in the optimal iteration count `k_opt = π/(4θ)`, never in `θ = arcsin(√(M/2^N)) ≈ √(M/2^N)` itself, so it drops out of the `P_fail = sin²(2εθ) ≈ (2εθ)²` derivation entirely. Verified twice: (1) at N=100, the π-free formula gives `P_fail ≈ 7.89×10⁻³¹`; incorrectly injecting a π² factor would give `≈1.94×10⁻²⁹` — a 24.6× overestimate. (2) Cross-checked against a 100-digit `Decimal` exact computation: the π-free formula's ratio to the exact value is `1.0000000000000000...` (0% error), vs. `2.4674011002723396...` (~147% error) for the π-injected version. Full derivation: `docs/ІСТИНА/03-scientific-papers/mathematical-foundation/MATEMATYCHNYI_PARADYGMALNYI_ZSUV_ANALIZ.md` (lines 2084–2209). Live in production: `core/grover_approx.py::_fast_log2_pfail_py()` — the `N > _LOG2_PFAIL_EXACT_LIMIT` branch returns exactly `-n_qubits` (i.e. `log₂(P_fail) ≤ −N`, the same π-free worst-case bound).

### Multi-Worker WASM Singleton

Each of the 4 gunicorn workers (`Dockerfile.prod`) performs its own
independent WASM engine init (no `--preload`) — RAM cost measured at
~1.85GB total for 4 workers at idle, comfortably under the container's
4GB limit.

> **Пастка на майбутнє:** не вмикати `gunicorn --preload` для цього
> образу. A shared WASM JIT via copy-on-write fork is not fork-safe —
> it produces a reproducible post-fork deadlock (`futex_do_wait` on an
> fd inherited from the master at `fork()` time, never released in the
> child): every worker hangs on its first request and is SIGKILLed on
> gunicorn's own timeout, in an endless crash loop. Without `--preload`
> — `/health` responds in <0.4s at worker counts 1–4.

`api/routes/_engine_shared.py` calls `_warm_wasm_engine()` at module import. This is guarded:
```python
import os as _os
if _os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_wasm_engine()
```
Without the guard, performance tests (which also create a WASM fixture) get two competing JIT instances → throughput drops below threshold. Always set `TEST_MODE=true` when running tests.

### Request Flow (FastAPI)

```
HTTP Request
  ↓
Middleware stack (order matters):
  → security_headers         (CSP, HSTS, X-Frame-Options)
  → performance_monitor      (response time metrics)
  → piracy_detector          (behavioral pattern analysis)
  → license_checker          (X-License-Key + IP /24 binding + brute-force protection)
  → rate_limiter             (Redis sliding window, trusted-proxy-aware IP)
  → CSRF protection          (Origin/Referer + Redis-backed token store)
  → RLS enforcement          (PostgreSQL row-level security)
  → JWT auth                 (HS256 + bcrypt+SHA3-512)
  ↓
api/gateway.py route handler
  ↓
Industry module (logistics/finance/defense/pharma/government):
  1. _check_license(request, qubits) — validates tier quota
  2. _amplitude(qubits) → (prob, x, y, engine_label)
  3. _dominant(x, y) → dominant amplitude
  4. Domain logic (scaling by amplitude, applying constraints)
  5. Return typed Response
  ↓
JSON response
```

### Security Architecture (Key Details)

**Trusted-proxy IP extraction** (`utils/validators.py::get_real_client_ip`):
- Only trusts `X-Real-IP` / `X-Forwarded-For` if the TCP peer is in RFC 1918 CIDR
- Prevents external clients from spoofing their IP to bypass rate limits
- Configurable via `TRUSTED_PROXY_CIDRS` env var (default: `10.0.0.0/8,172.16.0.0/12,192.168.0.0/16`)
- Used by both `rate_limiter.py` and `license_checker.py`

**License brute-force protection** (`license_checker.py`):
- Redis sliding window: 20 failed validation attempts within 5 min → IP blocked for 5 min
- Returns HTTP 429 with `Retry-After: 300` header
- BoundedDict in-memory fallback when Redis unavailable

### Project Structure (Current)

```
api/
├── gateway.py                    # FastAPI app + middleware registration
├── routes/
│   ├── _engine_shared.py         # Shared amplitude helpers + WASM pre-warm
│   ├── logistics.py              # Budget/fleet/demand quantum optimization
│   ├── finance.py                # Fraud, portfolio, risk quantization
│   ├── defense.py                # Threat, intelligence, crypto assessment
│   ├── pharma.py                 # Drug screening, folding, VQE, ADMET
│   ├── government.py             # Budget, audit, urban planning, emergency dispatch
│   ├── optimize.py               # Core quantum endpoint
│   ├── chemistry.py              # Protein folding (VITAEngine integration)
│   ├── benchmark.py              # Three-engine verification benchmarks
│   ├── auth.py                   # Login/register/profile/phone-OTP/GDPR-delete
│   ├── admin.py                  # Admin panel API
│   ├── compute.py                # Job management
│   ├── subscriptions.py          # Stripe billing
│   ├── license.py                # License info/usage/compliance/audit
│   ├── roi.py                    # Public ROI calculator (no auth required)
│   ├── architecture_monitor.py   # Universal architecture monitoring service:
│   │                              #   GET /monitoring/architecture/{status,events} — engine
│   │                              #   online/offline + circuit breaker state + event history
│   └── [batch, demo, blockchain, telemetry, kernel_route]
├── utils/
│   └── architectural_events.py   # Event store backing architecture_monitor.py — records
│                                  #   circuit breaker transitions, engine status flips,
│                                  #   WASM cold start (bounded ring buffer, never raises)
├── middleware/
│   ├── jwt_auth.py               # JWT HS256 + bcrypt+SHA3-512 + Redis revocation
│   ├── rate_limiter.py           # Redis sliding window (trusted-proxy IP extraction)
│   ├── license_checker.py        # X-License-Key + IP binding + brute-force protection
│   └── csrf_protection.py        # Redis-backed CSRF token store
└── websocket.py

core/
├── amplitude_engine.py           # Pure Python O(1) fallback
├── redis_cache.py                # RedisCacheManager wrapper (in-memory fallback)
└── [auth, kernel implementations]

utils/
└── validators.py                 # get_real_client_ip() — trusted-proxy-aware

engines/
└── wasm_bridge.py                # WASMBridgeEngine + wasmtime + SIMD128

monitoring/
├── prometheus.yml                # Scrape config (4 targets)
├── alert_rules.yml               # 14 Prometheus alert rules (4 groups)
└── alertmanager.yml              # Telegram routing + inhibition rules

tests/
├── unit/                         # 601 passing unit tests (15 files)
├── performance/                  # Throughput scaling tests
├── integration/                  # End-to-end endpoint tests
├── audit/                        # Security + mathematical precision audits
├── load/                         # Locust load tests
└── conftest.py                   # Shared fixtures

docs/for-admin/
└── INCIDENT_RUNBOOKS.md          # 9 runbooks: API down, WASM degradation, JWT leak, etc.

Dockerfile.prod                   # gunicorn --preload, 4 workers, --timeout 120
docker-compose.yml                # Dev stack (${VAR:-dev_default} pattern — no hardcoded secrets)
docker-compose.prod.yml           # Production: + nginx(ssl), prometheus+alertmanager(monitoring)
```

---

## Critical Environment Variables

```bash
# Required for production (must be non-empty — app refuses to start with defaults):
JWT_SECRET_KEY=           # Generate: python -c "import secrets; print(secrets.token_hex(64))"
LICENSE_SECRET_KEY=       # Generate: python -c "import secrets; print(secrets.token_hex(32))"
CREDENTIAL_ENCRYPTION_KEY= # BYOK client LLM keys (AES-256). Generate: python -c "import secrets; print(secrets.token_hex(32))"
CSRF_SECRET_KEY=          # Generate: python -c "import secrets; print(secrets.token_hex(32))"
REDIS_PASSWORD=           # Generate: python -c "import secrets; print(secrets.token_hex(32))"
DB_PASSWORD=              # Generate: python -c "import secrets; print(secrets.token_hex(24))"
ALLOWED_ORIGINS=          # e.g. https://your-domain.com

# Required for monitoring (optional but needed for Telegram alerts):
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALERT_CHAT_ID=

# Optional integrations:
POLYGON_RPC_URL=          # Blockchain license registry
POLYGON_PRIVATE_KEY=
LICENSE_REGISTRY_CONTRACT=
TWILIO_ACCOUNT_SID=       # SMS OTP (phone verification)
TWILIO_AUTH_TOKEN=
TWILIO_VERIFY_SERVICE_SID=

# Always required:
PYTHONIOENCODING=utf-8    # Windows 10 mandatory
```

**Graceful degradation:** The app starts without Redis/JWT_SECRET_KEY but issues warnings and uses in-memory fallbacks. This is intentional for development.

**dev docker-compose.yml uses `${VAR:-dev_default}` pattern** — zero-friction local dev, but real `.env` values override. Never commit `.env` to git.

---

## Pydantic V2 Conventions (Current)

All new modules follow Pydantic V2 patterns:

```python
from pydantic import BaseModel, Field, field_validator

class Request(BaseModel):
    items: List[Item] = Field(..., min_length=1, max_length=10_000)  # NOT min_items/max_items
    
    @field_validator("category")
    @classmethod
    def validate_category(cls, v):
        if v not in ("a", "b"):
            raise ValueError("invalid")
        return v
```

**Common mistakes:**
- ❌ `@validator` without `@classmethod` → fails
- ❌ `min_items=X` → deprecation warning
- ✅ `@field_validator` with `@classmethod`
- ✅ `min_length=X`

---

## Module Pattern (All Industry Routes)

Every industry module (`logistics.py`, `finance.py`, `defense.py`, `pharma.py`, `government.py`) includes:

1. **Constants:**
   ```python
   _RUST_MAX_QUBITS = 1_023
   _WASM_MAX_QUBITS = 5_000_000_000
   _LICENSE_LIMITS = {"starter": 1_023, "professional": 5_000_000_000, ...}
   ```

2. **Helpers:**
   ```python
   def _amplitude(qubits: int, target: float = 1.0) -> Tuple[float, float, float, str]:
       # Route to Rust/WASM/Python; return (prob, x, y, engine_label)

   def _dominant(x: float, y: float) -> float:
       # Return max(abs(x), abs(y))  — not just x!

   def _check_license(request: Request, qubits: int) -> str:
       # Validate qubit quota, raise HTTPException if exceeded
   ```

3. **Pydantic models:** Request, Response

4. **Router endpoints:** POST routes + capabilities GET

5. **Capabilities:** `GET /module/capabilities` returns JSON with features

---

## Pydantic V2 Conventions (Current)

All new modules follow Pydantic V2 patterns:

```python
from pydantic import BaseModel, Field, field_validator

class Request(BaseModel):
    items: List[Item] = Field(..., min_length=1, max_length=10_000)  # NOT min_items/max_items
    
    @field_validator("category")
    @classmethod
    def validate_category(cls, v):
        if v not in ("a", "b"):
            raise ValueError("invalid")
        return v
```

**Common mistakes:**
- ❌ `@validator` without `@classmethod` → fails
- ❌ `min_items=X` → deprecation warning
- ✅ `@field_validator` with `@classmethod`
- ✅ `min_length=X`

---

## Module Pattern (All Industry Routes)

Every industry module (`logistics.py`, `finance.py`, `defense.py`, `pharma.py`, `government.py`) includes:

1. **Constants:**
   ```python
   _RUST_MAX_QUBITS = 1_023
   _WASM_MAX_QUBITS = 5_000_000_000
   _LICENSE_LIMITS = {"starter": 1_023, "professional": 5_000_000_000, ...}
   ```

2. **Helpers:**
   ```python
   def _amplitude(qubits: int, target: float = 1.0) -> Tuple[float, float, float, str]:
       # Route to Rust/WASM/Python; return (prob, x, y, engine_label)

   def _dominant(x: float, y: float) -> float:
       # Return max(abs(x), abs(y))  — not just x!

   def _check_license(request: Request, qubits: int) -> str:
       # Validate qubit quota, raise HTTPException if exceeded
   ```

3. **Pydantic models:** Request, Response

4. **Router endpoints:** POST routes + capabilities GET

5. **Capabilities:** `GET /module/capabilities` returns JSON with features

---

