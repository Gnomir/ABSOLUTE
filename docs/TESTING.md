# TESTING.md

Test accounts, full verified test suite, flaky tests, stale .pyc warnings, CI/CD.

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

> **⚠️ CRITICAL — Python interpreter:** Always use the project venv,
> never bare `python` (a bare `python`/`hermes venv` on PATH has no
> numpy/sqlalchemy/redis):
> ```bash
> PYTHON=".venv/Scripts/python.exe"
> ```
> This superseded an earlier version of this note that pointed at the
> raw `C:\...\Python311\python.exe` install directly — that install has
> independently drifted its own site-packages over 3 years of sessions
> (confirmed live 07.09.2026: 143 packages there vs 160 in `.venv`, only
> partially overlapping — e.g. `pyotp`/`qrcode`, declared dependencies
> for `/auth/2fa/*`, were present in the raw install but missing from
> `.venv` until fixed that day). `.venv` is the one kept in sync with
> `requirements.txt`/`requirements.docker.txt` and also carries the
> compiled native extension (`omega_core_native`) and WASM bridge — use
> it exclusively, matching `docs/ENVIRONMENT.md` and
> `docs/AGENT_ONBOARDING_PIPELINE.md` (Етап 0).

**Verified test suite: 7011+ unit passed. 140 файлів у `tests/unit/` + `tests/performance/test_speed.py`. Додатково: 267 up-cli + 47 holomisha. Audit suite `tests/audit/` — CA-001..005 очікувано падають (backlog). `tests/integration/` потребує живий сервер.**

```bash
# Full unit smoke run (всі 140 файлів):
PYTHON=".venv/Scripts/python.exe"
TEST_MODE=true PYTHONIOENCODING=utf-8 $PYTHON -m pytest tests/unit/ tests/performance/test_speed.py \
  --ignore=tests/unit/test_quantum_autograd.py \
  --ignore=tests/unit/test_aqinn.py \
  -q --tb=line

# torch-залежні (потребують окрему установку torch):
#   tests/unit/test_quantum_autograd.py  (~15 tests)
#   tests/unit/test_aqinn.py             (148 tests)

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
| `test_ai_training.py` | 101 | NAS, Hyperopt, energy certification, Pareto search (14 TestParetoNASSearch) |
| `test_math_bridge.py` | 38 | INT-01: float64↔str transport, proof chain, tolerance |
| `test_service_auth.py` | 20 | INT-03: HMAC token generation, TTL, constant-time compare |
| `test_holomisha_client.py` | 18 | INT-06: HTTP/direct/stub transport, status |
| `test_license_v2.py` | 26 | INT-04: LicenseV2, tier defaults, Redis atomic DECRBY |
| `test_synergy_cert_db.py` | 27 | INT-02: _persist_certificate, holomisha user merge, model/migration/endpoints |
| `test_grover_approx.py` | 34 | INT-08: cos²(2εθ) formula equivalence, fast_approx_phase (regimes + Mantissa Horizon), precision_report (engine/tier/tolerance), math_bridge enrichment |
| `test_compliance.py` | 45 | Фаза 3: EU AI Act Art.9 assessment, certificate generation (SHA-256 immutable), energy report Art.72, 5 API endpoints, all domains |
| `test_marketplace.py` | 27 | Фаза 3: LicenseV2 credits, credit consumption (search/verify/cert), packages/tiers endpoints, balance |
| `test_ai_train.py` | 15 | Фаза 3: WeightOptimizationRequest/NASRequest/HyperoptRequest models + 3 training endpoints (async) |
| `test_admin_ai_stats.py` | 8 | Фаза 3: TrainingStatsResponse model + /admin/ai/statistics + /admin/ai/recent-jobs |
| `test_knowledge_base.py` | 15 | Фаза 3: KBAddRequest/KBSearchRequest models + /kb/add + /kb/search + /kb/stats |
| `test_poincare_engine.py` | 41 | Phase 10-F: Poincaré disk engine routing, hyperbolic distance, zone mapping |
| `test_federated_network.py` | 49 | Фаза 5: AQPU federated nodes register/compute/verify/topology/stats |
| `test_macro_horizon.py` | 71 | Phase 10-G: fast_log2_pfail_m M>1, LZCNT log₂(u64), compute_macro_horizon batch; exact regime N≤106 M>1; boundary N=106/107; log2_u64_safe precision (2^53, u64::MAX) |
| `test_specnaz_guard.py` | 60 | SpecnazGuardMiddleware: threat scoring (_score_threat), non-blocking dispatch, THRESHOLD_GUARDIAN=0.5, coalition client waterfall, coalition guard endpoint, security route extension, gateway registration |
| `test_lancedb_integration.py` | ~20 | LanceDB zero-copy storage, cryptographic verification, WASM compatibility |
| `test_chief_architect_audit.py` | ~30 | JWT lifecycle (401 authentication vs 403 authorization), BoundedDict, circuit breaker |
| `test_quantum_autograd.py` | ~15 | PyTorch hybrid quantum-classical model |

**JWT lifecycle:** `ExpiredSignatureError`/`InvalidTokenError` → **401** (RFC 7235: authentication failure ≠ authorization denial, який лишається **403**).

**Audit suite (`tests/audit/`):** містить тести CA-001..CA-005 що документують відомі відкриті баги — вони очікувано падають і є backlog.

**Flaky tests:** `test_scaling_is_constant_time`, `test_single_target_min_throughput`, `test_batch_1k_min_throughput` — CPU-load dependent, stable in isolation.

**Stale `.pyc` warning:** If the test suite takes hours instead of seconds, or pytest shows `???` for source lines, delete all `__pycache__` directories:
```bash
find . -type d -name "__pycache__" -exec rmdir /s /q "{}" + 2>/dev/null
find . -name "*.pyc" -delete 2>/dev/null
```
Root cause: old bytecode loops `_AUTH_RATE_LIMIT = 1_000_000` times → O(n²) → 6-hour run. Fixed by cache purge.

**TEST_MODE=true is required for performance tests** — prevents WASM pre-warm from creating a second JIT instance that competes with the test fixture.

**No documentation-based testing:** Always run empirically and check actual output, never trust pre-written summaries.

**CI/CD:** локальний pipeline — 17 тестових файлів на Python 3.11 + 3.12 + JS SDK на Node 18/20/22 + Docker build + smoke test.
