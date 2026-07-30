# Аудит Група C — API-бекенд: FastAPI routes, middleware, DB, utils

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 App Factory + Lifespan
- **`api/gateway.py`** — повний FastAPI factory: 60+ маршрутів, lifespan manager (PostgreSQL init → Redis init → parameter schema seed), middleware stack зареєстровано з явним коментарем про ЗВОРОТНІЙ порядок FastAPI.
- Порядок виконання задокументований прямо у коді (рядки 277–308): SpecnazGuard → License → EnginePreference → RateLimiter → CSRF → SecurityHeaders → PerformanceMonitor.

### 1.2 Middleware Stack (повний)
- **`jwt_auth.py`** — PostgreSQL backend (psycopg2 sync), BoundedDict для tokens (LRU + TTL 2хв, ≤100K entries), bcrypt+SHA3-512, HttpOnly cookies (C2 FIX). ✅
- **`rate_limiter.py`** — Lua atomic sliding window (EVAL, no TOCTOU), burst window (10s), adaptive penalty, subnet aggregate tracking (/24 IPv4 / /48 IPv6), per-endpoint strict limits. ✅
- **`license_checker.py`** — BoundedDict cache (100K/1h TTL), PostgreSQL lookup, brute-force protection (20/5min → 429 + Retry-After). ✅
- **`csrf_protection.py`** — HMAC-signed tokens, Redis-backed nonce store (one-time use, TTL 3600s), Origin/Referer validation. ✅
- Додатково: `SpecnazGuard` (non-blocking threat detection), `developer_key_middleware`, `prometheus_metrics_middleware`, `limit_payload_size` (10MB DoS protection). ✅

### 1.3 DB Models (api/db/models.py)
**17 моделей підтверджено:**
- `User`, `License`, `ComputeJob`, `Subscription`, `Invoice`, `CharityAllocation`, `Customer`
- `UsageLog`, `BillingRecord`, `Mission`, `VerificationLog`
- `SynergyCertificate` (INT-02, EU AI Act) ✅
- `IdentityCertificate` (sovereign identity) ✅
- `BenchmarkRun` (benchmarks history) ✅
- `ModuleResult` (industry modules history) ✅
- `DeveloperApiKey` (Open AQOE Developer Platform) ✅
- `CompoundLibrary` (personal compounds) ✅
- `CaseInsensitiveEnum` — TypeDecorator для змішаного casing в legacy DB ✅

### 1.4 Alembic Migrations
**23 файли** у `alembic/versions/` — охоплюють: initial schema, users, licenses v2, synergy_certificates, benchmark_runs, compound_library, developer_api_keys, hybrid_pipeline_jobs, security_audit_ledger, parameter_management, knowledge_base, module_results, industrial_tables, engine_preferences, credits, charity_allocations, identity_certificates. ✅

### 1.5 Developer Platform API Keys (DB-backed)
- **`api/routes/developer.py`** — ключі (POST/GET/DELETE/usage/webhook) повністю на PostgreSQL через `AsyncSessionLocal + DeveloperApiKey model`.
- SHA-256 hash зберігається, plaintext показується лише при створенні. ✅
- Redis eviction при revoke. ✅
- Sandbox catalog (`_SANDBOX_CATALOG`, 5 entries) + sandbox run/compute/responses endpoints. ✅

### 1.6 Auth Routes (api/routes/auth.py)
**12 endpoints** підтверджено: register/login/logout/refresh/me/update/change-password/send-verification/verify-phone/2fa-setup/2fa-verify/GDPR-delete. ✅
- `_AUTH_RATE_LIMIT = 1_000_000` при `TEST_MODE=true` → безпечний в тестах. ✅
- Composite rate limit key (IP+user_id) проти corporate NAT та enumeration. ✅

### 1.7 Compute Routes (api/routes/compute.py)
- `AsyncComputeRepository` для persistence. ✅
- `engine_router = EngineRouter()` singleton. ✅
- Pydantic v2 validators: qubit_count ≤ 5B (CRIT-202 fix), algorithm_params depth ≤ 5 (MED-209 fix). ✅

### 1.8 LicenseV2 (api/utils/license_v2.py)
- 3-layer model: COMPUTE / VERIFY / HARDWARE + cert_credits. ✅
- Redis atomic DECRBY для verify_credits і chip_slots. ✅
- `_TIER_DEFAULTS_V2`: starter/professional/enterprise/unlimited/sovereign. ✅

### 1.9 EU AI Act (api/utils/eu_ai_act.py)
- `RiskLevel`, `AISystemDomain`, 12 Article 9 checks. ✅
- SHA-256 immutable hash, `format_compliance_report`. ✅
- `_HIGH_RISK_DOMAINS` = {finance, defense, pharma, government}. ✅

---

## 2. НЕДООПРАЦЮВАННЯ

### FINDING C-01 🔴 HIGH — `hybrid_pipeline.py` і `industrial_dashboard.py`: `current_user.id` → AttributeError у runtime
**Файли:**
- `api/routes/hybrid_pipeline.py` рядки 141, 160, 191: `current_user.id`
- `api/routes/industrial_dashboard.py` рядки 250, 254, 258 тощо: `current_user.id`

**Проблема:**
```python
# Оголошення:
current_user: User = Depends(get_current_user)  # ← type hint: SQLAlchemy User object

# Реальне значення від get_current_user (jwt_auth.py рядок 717):
return payload  # ← це Dict[str, Any], НЕ User object
```
`get_current_user` повертає JWT payload (dict), але обидва файли використовують `current_user.id` як атрибут SQLAlchemy `User` — це `AttributeError` при першому реальному запиті.

**Scope:** `POST /api/v1/hybrid-pipeline/train`, `GET /api/v1/hybrid-pipeline/jobs`, `GET /api/v1/industrial/dashboard` та інші endpoint у цих двох файлах — всі впадуть із HTTP 500.

**Чому не виявлено:** немає жодного тестового файлу для `hybrid_pipeline` або `industrial_dashboard` у `tests/unit/`.

**Рекомендація:** Замінити `current_user.id` на `current_user.get("user_id") or current_user.get("sub")` у обох файлах — єдиний патерн по решті codebase.

---

### FINDING C-02 ⚠️ MEDIUM — Developer Portal tabs: 5 in-memory stores, скидаються при рестарті
**Файл:** `api/routes/developer.py`

| Store | Рядок | Втрачається при рестарті |
|-------|-------|--------------------------|
| `_NOTIFICATION_RULES: dict[str, list] = {}` | 1010 | Всі notification rules |
| `_PARTNER_APPS: dict[str, dict] = {}` | 1108 | Всі partner applications |
| `_RATE_LIMIT_OVERRIDES: dict[str, dict] = {}` | 1224 | Кастомні rate limits |
| `_TEAM_MEMBERS: dict[str, list] = {}` | 1534 | Team invites |
| `_DEVELOPER_SETTINGS: dict[str, dict] = {}` | 1838 | Developer preferences |

**Статус:** Задокументовано в CLAUDE.md (сесії 131–133) як "MVP without DB-migration; sufficient for Phase A."
**Розрив:** Міграцій Alembic для цих сутностей немає.
**Рекомендація:** Phase B — додати `developer_portal_data_001` migration + відповідні DB models.

---

### FINDING C-03 ⚠️ MEDIUM — `hybrid_pipeline.py`: numpy у production route + подвійний persistence path
**Файл:** `api/routes/hybrid_pipeline.py`

1. **`import numpy as np`** (рядок 30) — єдиний API route файл з прямим numpy імпортом. Порушує принцип numpy-free для production paths.
2. **Подвійний persistence path:**
   - Рядок 87: `training_jobs: Dict = {}` (in-memory, comment: "use Redis/PostgreSQL in production")
   - Рядки 139–157: `HybridPipelineJob` DB model (PostgreSQL через `Session`)
   - Обидва активні одночасно — `training_jobs` dict для старих endpoints, DB для нових → race condition якщо старий і новий код одночасно пишуть.
3. **Синхронний `Session = Depends(get_db)`** замість `AsyncSession` — може блокувати event loop.

**Модуль також не у MANIFEST.md** Group C — виявлений через `gateway.py`.

---

## 3. ЗАЙВЕ (dead code / redundant)

### FINDING C-04 ℹ️ INFO — Developer Billing: `_billing_tier_from_user` hash-based MVP, не підключено до `Subscription` table
**Файл:** `api/routes/developer.py` ~рядок 1990
**Код:** `return ["starter", "professional", "enterprise"][abs(hash(user_id)) % 3]`
**Проблема:** `api/db/models.py::Subscription` table існує з полем `plan` (CaseInsensitiveEnum) + Stripe integration, але billing tab developer portal читає tier з hash замість DB.
**Статус:** Phase A MVP, задокументовано в CLAUDE.md session 135.
**Рекомендація:** Phase B — підключити до `Subscription.plan` lookup по `user_id`.

---

### FINDING C-05 ℹ️ INFO — `federated.py`: genesis PQC keys — placeholder zeros
**Файл:** `api/routes/federated.py` рядки 53, 68, 84, 100
**Код:** `"pqc_public_key": "kyber768:ua001:" + "0" * 32`
**Статус:** Phase 5 (2027-2028), in-memory `_registered_nodes` + `_jobs` — очевидно placeholder.
**Рекомендація:** Замінити перед network launch; in-memory store замінити на DB persistence.

---

## 4. ВІДСУТНЄ

### FINDING C-06 🔴 HIGH — Тести відсутні для `hybrid_pipeline.py` і `industrial_dashboard.py`
**Підтверджено:** `tests/unit/test_hybrid_pipeline*.py` → НЕ ЗНАЙДЕНО, `tests/unit/test_industrial*.py` → НЕ ЗНАЙДЕНО.
**Наслідок:** C-01 баг (`current_user.id`) прихований — жоден тест не викликає ці endpoints.
**Рекомендація:** Додати мінімальний test suite для обох файлів. До виправлення C-01 — будь-який тест з auth показав би 500.

### FINDING C-07 ℹ️ INFO — MANIFEST Group C не охоплює ~12 route файлів зареєстрованих у gateway.py
Зареєстровано у `gateway.py` але відсутні в MANIFEST:
- `climate.py`, `hybrid_pipeline.py`, `federated.py`
- `ai_school.py`, `ai_collaborative.py`, `identity.py`
- `security.py` (security audit ledger), `admin_ecosystem.py`, `module_config.py`
- `math_tools.py`, `compute_history`, `lab_assistant`, `engine_settings`
- `industrial_dashboard.py`, `dashboard_stats.py`

**Рекомендація:** Або оновити MANIFEST.md, або позначити ці модулі як "extra — beyond Group C scope."

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — `hybrid_pipeline.py` ↔ `get_current_user` (TYPE MISMATCH)
- `get_current_user` → `Dict[str, Any]` (jwt payload)
- `hybrid_pipeline.py` → `current_user.id` (атрибут SQLAlchemy `User`)
- **Розрив:** Runtime AttributeError при першому реальному виклику

### РОЗРИВ 2 — `developer.py::_billing_tier_from_user` ↔ `Subscription.plan` (DB)
- Billing tab: `hash(user_id) % 3` → synthetic tier
- `Subscription` table: реальний tier з Stripe
- **Розрив:** Billing tab показує неправильний план

### РОЗРИВ 3 — `hybrid_pipeline.py` dual persistence (in-memory + DB)
- `training_jobs: Dict` → старий in-memory path
- `HybridPipelineJob` DB model → новий PostgreSQL path
- **Розрив:** Обидва активні, можлива неузгодженість стану

### РОЗРИВ 4 — Developer Portal tabs ↔ DB
- `_NOTIFICATION_RULES`, `_PARTNER_APPS`, `_TEAM_MEMBERS`, `_DEVELOPER_SETTINGS`, `_RATE_LIMIT_OVERRIDES` → in-memory
- Жодна з цих сутностей не має Alembic migration
- **Розрив:** Дані губляться при рестарті; немає multi-worker синхронізації

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Файл | Опис |
|----|-----------|------|------|
| C-01 | 🔴 HIGH | `hybrid_pipeline.py`, `industrial_dashboard.py` | `current_user.id` → AttributeError (dict, не User object); 0 тестів |
| C-02 | ⚠️ MEDIUM | `developer.py` | 5 in-memory stores скидаються при рестарті; немає Alembic migrations |
| C-03 | ⚠️ MEDIUM | `hybrid_pipeline.py` | numpy import + подвійний persistence + sync Session |
| C-04 | ℹ️ INFO | `developer.py::_billing_tier_from_user` | hash-based tier MVP, не підключено до Subscription DB |
| C-05 | ℹ️ INFO | `federated.py` | Placeholder PQC keys + in-memory node/job store |
| C-06 | 🔴 HIGH | `tests/unit/` | Нуль тестів для hybrid_pipeline + industrial_dashboard |
| C-07 | ℹ️ INFO | `audit/MANIFEST.md` | ~12 routes у gateway.py не охоплені MANIFEST Group C |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан для основних компонентів. Middleware stack повний і коректний. DB models (17 моделей) + 23 Alembic migrations → хороша persistence coverage. Auth, LicenseV2, EU AI Act — всі правильно реалізовані. Developer API Keys DB-backed. JWT/CSRF/RateLimit/LicenseCheck — production-ready.

**Критичні дії:**
1. **C-01 🔴**: Виправити `current_user.id` → `current_user.get("user_id")` у `hybrid_pipeline.py` і `industrial_dashboard.py` — підтверджений runtime 500 на будь-якому реальному запиті.
2. **C-06 🔴**: Додати тести для hybrid_pipeline та industrial_dashboard (відкриє C-01 автоматично).
3. **C-02 ⚠️**: Запланувати Phase B DB migration для 5 in-memory Portal stores (notifications, partner, team, settings, rate-limit overrides).
