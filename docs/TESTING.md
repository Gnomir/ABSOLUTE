# TESTING.md

Test accounts, test suite structure, flaky tests, CI/CD.

**Імпортується в CLAUDE.md через `@docs/TESTING.md`** — обов'язково при запуску тестів або додаванні нових тестових файлів.

---

## Test Accounts (Development)

**Admin user** (created via `auth.register_user`):
- user_id: `admin`
- password: `Admin123!`
- role: `admin` (stored in `data/users.db`)

**Test license keys** (in `data/license_server.db`):
- `STARTER-TEST-KEY-001` — starter tier, expires 2027-12-31
- `UNLIMITED-TEST-KEY-DEV` — unlimited tier, expires 2027-12-31

To reset admin password:
```python
from api.middleware.jwt_auth import get_auth_manager
auth = get_auth_manager()
auth.register_user('admin', 'NewPassword123!', role='admin')
```

---

## Testing (Current State)

> **Python interpreter:** always use the project venv, never a bare
> `python` on PATH (it has no numpy/sqlalchemy/redis):
> ```bash
> PYTHON=".venv/Scripts/python.exe"
> ```
> `.venv` is kept in sync with `requirements.txt`/`requirements.docker.txt`
> and also carries the compiled native extension (`omega_core_native`)
> and WASM bridge — use it exclusively, matching `docs/ENVIRONMENT.md`
> and `docs/AGENT_ONBOARDING_PIPELINE.md` (Етап 0).

The unit suite (`tests/unit/` + `tests/performance/test_speed.py`) spans
**318 files** in `tests/unit/` (counted 11.11.2026: `ls tests/unit/test_*.py |
wc -l`) plus `tests/performance/test_speed.py`. The figure "140" stood here
until 11.11.2026 and had not been recounted for months -- re-run that one-line
count rather than trusting this sentence. Additional suites: `up-cli` and `holomisha` (separate venvs,
see their own directories). `tests/audit/` documents known open bugs
(CA-001..005, expected to fail — backlog, not a regression signal).
`tests/integration/` requires a live server.

```bash
# Full unit smoke run (всі 318 файлів tests/unit/ + test_speed.py):
PYTHON=".venv/Scripts/python.exe"
$PYTHON scripts/test_preflight.py &&   # ISS-105: без Postgres/Redis — стоп; друкує план живлення
TEST_MODE=true PYTHONIOENCODING=utf-8 $PYTHON -m pytest tests/unit/ tests/performance/test_speed.py \
  --ignore=tests/unit/test_quantum_autograd.py \
  --ignore=tests/unit/test_aqinn.py \
  -q --tb=line

# torch-залежні (потребують окрему установку torch):
#   tests/unit/test_quantum_autograd.py
#   tests/unit/test_aqinn.py

# Швидкий core-subset (~2 хв):
TEST_MODE=true PYTHONIOENCODING=utf-8 $PYTHON -m pytest \
  tests/unit/test_wasm_bridge.py tests/performance/test_speed.py \
  tests/unit/test_industry_modules.py tests/unit/test_government_module.py \
  --tb=short -q
```

| Test file | Count | Coverage |
|-----------|-------|----------|
| `test_wasm_bridge.py` | 14 | WASM engine init & execution |
| `test_industry_modules.py` | 52 | logistics/finance/defense/pharma models |
| `test_government_module.py` | 31 | government module + Haversine |
| `test_speed.py` | 9 | performance scaling |
| `test_admin_module.py` | 48 | admin DB, license/user CRUD, health |
| `test_compute_api.py` | 26 | job create/list/get/cancel, engine status |
| `test_billing_phase5.py` | 27 | EmailService, billing plans, admin grant |
| `test_auth_endpoints.py` | 48 | login/register/refresh/logout/profile/phone-OTP/GDPR-delete |
| `test_license_endpoints.py` | 41 | info/usage/sessions/compliance/audit-log |
| `test_roi_endpoints.py` | 57 | public ROI calc (4 industries) |
| `test_benchmark.py` | 26 | _bench_engine, quick, specs |
| `test_batch_endpoints.py` | 36 | batch models, license enforcement, parallel/sequential |
| `test_engine_shared.py` | 40 | circuit breaker, _amplitude routing, _dominant, _check_license |
| `test_optimize_endpoints.py` | 28 | OptimizeRequest validation (NaN/Inf), license check, 3 engine types |
| `test_demo_endpoints.py` | 45 | DemoSession, DemoModeManager, start/status/end endpoints |
| `test_synergy_bridge.py` | 57 | A.B.S.O.L.U.T.E.×holomisha bridge: models, certificate, verification, endpoints |
| `test_adjoint_state.py` | 20 | AdjointStateMethod: fractal anchors, real linear interpolation, gradient correctness |
| `test_ai_training.py` | 101 | NAS, Hyperopt, energy certification, Pareto search |
| `test_math_bridge.py` | 38 | float64↔str transport, proof chain, tolerance |
| `test_service_auth.py` | 20 | HMAC token generation, TTL, constant-time compare |
| `test_holomisha_client.py` | 18 | HTTP/direct/stub transport, status |
| `test_license_v2.py` | 26 | LicenseV2, tier defaults, Redis atomic DECRBY |
| `test_synergy_cert_db.py` | 27 | _persist_certificate, holomisha user merge, model/migration/endpoints |
| `test_grover_approx.py` | 34 | cos²(2εθ) formula equivalence, fast_approx_phase (regimes + Mantissa Horizon), precision_report, math_bridge enrichment |
| `test_wasm_simd_accuracy.py` | 37 | WASM SIMD lanes vs mpmath cos²(2εθ), batch-position independence (SIMD lane = scalar remainder), out-of-domain → NaN, WASM-SIMD = Rust ≤1e-12 (ISS-038) |
| `test_core_freeze_integrity.py` | 3 | frozen sources + every deployed `.wasm`/`.pyd` copy match `core/freeze_manifest.json` (ISS-036/037) |
| `test_compliance.py` | 45 | EU AI Act Art.9 assessment, certificate generation (SHA-256 immutable), energy report Art.72, 5 API endpoints, all domains |
| `test_marketplace.py` | 27 | LicenseV2 credits, credit consumption (search/verify/cert), packages/tiers endpoints, balance |
| `test_ai_train.py` | 15 | WeightOptimizationRequest/NASRequest/HyperoptRequest models + 3 training endpoints (async) |
| `test_admin_ai_stats.py` | 8 | TrainingStatsResponse model + /admin/ai/statistics + /admin/ai/recent-jobs |
| `test_knowledge_base.py` | 15 | KBAddRequest/KBSearchRequest models + /kb/add + /kb/search + /kb/stats |
| `test_poincare_engine.py` | 41 | Poincaré disk engine routing, hyperbolic distance, zone mapping |
| `test_federated_network.py` | 49 | AQPU federated nodes register/compute/verify/topology/stats |
| `test_macro_horizon.py` | 71 | fast_log2_pfail_m M>1, LZCNT log₂(u64), compute_macro_horizon batch; exact regime N≤106 M>1; boundary N=106/107; log2_u64_safe precision (2^53, u64::MAX) |
| `test_specnaz_guard.py` | 66 | SpecnazGuardMiddleware: threat scoring (_score_threat), non-blocking dispatch, THRESHOLD_GUARDIAN=0.5, coalition client waterfall, coalition guard endpoint, security route extension, gateway registration |
| `test_lancedb_integration.py` | ~20 | LanceDB zero-copy storage, cryptographic verification, WASM compatibility |
| `test_chief_architect_audit.py` | ~30 | JWT lifecycle (401 authentication vs 403 authorization), BoundedDict, circuit breaker |
| `test_quantum_autograd.py` | ~15 | PyTorch hybrid quantum-classical model |
| `test_classical_sufficiency_screen.py` | 55 | Classical Sufficiency Screen: 1-opt descent vs brute force, ground-truth substitution, no-verdict-by-construction, planted failure regime, machine-readable note/confidence codes (виміряно 11.11.2026: 54 passed / 1 skipped) |
| `test_sufficiency_endpoints.py` | 31 | `POST /sufficiency/screen` + `/capabilities`: reachability through BOTH middleware allowlists, no verdict after serialisation, hard regime over HTTP, code fields (виміряно 11.11.2026) |
| `test_license_path_registration.py` | 17 | AST guard: every route calling a free-tier gate must have its prefix in `_OPTIONAL_LICENSE_PATHS` **and** `_EXEMPT_PATHS` (ISS-090/093 — інакше 402 або 403 на валідному ключі) |
| `test_non_finite_body_returns_422.py` | 17 | ISS-091 guard: a body with the `NaN`/`Infinity` literal must give 422 with a strictly-JSON body, not 500 — repo-wide, raw bytes required to reach the path |
| `test_docs_match_deployment.py` | 14 | ISS-096 guard: the docs CLAUDE.md imports (`ARCHITECTURE`/`AUTH_LIMITATIONS`/`ENVIRONMENT`) must not contradict the real `CMD` in `Dockerfile.prod` — `--preload` mentions pinned by content AND by count, worker count compared with `--workers` |
| `test_mcp_paths_pass_csrf.py` | 21 | ISS-108: every `api.post`/`post_multipart` path in `mcp_server/server.py` (AST) passes `_EXEMPT_PATHS` without Origin; `certify_result` domains ⊆ API `AISystemDomain` |
| `test_test_preflight.py` | 2 | ISS-105: `scripts/test_preflight.py` blocks the full run without Postgres/Redis unless `--allow-no-db`; power plan parsed from cp866 `powercfg` output |
| `test_issues_journal_registry.py` | 4 | ISS-103 guard: `docs/ISSUES_JOURNAL.md` Розділ 0 matches `scripts/journal_index.py`; no ID both open and closed, no ID without a status, no gaps, no U+FFFD |

**JWT lifecycle:** `ExpiredSignatureError`/`InvalidTokenError` → **401** (RFC 7235: authentication failure ≠ authorization denial, який лишається **403**).

**Audit suite (`tests/audit/`):** містить тести CA-001..CA-005 що документують відомі відкриті баги — вони очікувано падають і є backlog.

**Flaky tests:** `test_scaling_is_constant_time`, `test_single_target_min_throughput`, `test_batch_1k_min_throughput` — CPU-load dependent, stable in isolation. Throughput thresholds were calibrated on **AC power + Windows «Найкраща продуктивність» + pinned P-core**; under the «Збалансована» plan they can fail as a condition of measurement, not as a regression (`docs/RULES.md` П6). Read the active plan before judging them: `powercfg /getactivescheme` (`381b4222-…` = Збалансована, `8c5e7fda-…`/`e9a42b02-…` = висока/найкраща продуктивність).

**Order-dependent (ISS-083, OPEN):** `test_specnaz_guard.py` gives **66/66 passed in isolation** but **10 failures inside the full run** — a neighbouring file and import-time pollution have both been ruled out; the next step is a bisection over the run order. A failure there is therefore not automatically a regression in the guard itself.

**Stale `.pyc` warning:** If the test suite takes hours instead of seconds, or pytest shows `???` for source lines, delete all `__pycache__` directories:
```bash
find . -type d -name "__pycache__" -exec rmdir /s /q "{}" + 2>/dev/null
find . -name "*.pyc" -delete 2>/dev/null
```
Cause: stale bytecode referencing an old, much larger loop-count constant can turn an O(n) routine into an effective O(n²) run, inflating total suite time by orders of magnitude.

**TEST_MODE=true is required for performance tests** — prevents WASM pre-warm from creating a second JIT instance that competes with the test fixture.

**No documentation-based testing:** Always run empirically and check actual output, never trust pre-written summaries.

**CI/CD:** локальний pipeline — тестові файли на Python 3.11 + 3.12 + JS SDK на Node 18/20/22 + Docker build + smoke test.
