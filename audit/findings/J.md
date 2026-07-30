# Аудит Група J — Наскрізне: auth, безпека, тести, персистентність

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 Dockerfile.prod — production-ready

**Файл:** `Dockerfile.prod`

| Параметр | Значення | Статус |
|---------|---------|--------|
| Базовий образ | `python:3.11-slim-bookworm` (multi-stage) | ✅ |
| Non-root user | `absolute` (UID 1000) + `USER absolute` | ✅ |
| gunicorn `--preload` | 4 UvicornWorker workers | ✅ |
| HEALTHCHECK | `curl -f http://localhost:8000/health` 30s interval | ✅ |
| `--timeout 120` | Запобігає передчасному kill при cold WASM start | ✅ |
| PYTHONIOENCODING=utf-8 | ENV var встановлено | ✅ |

### 1.2 CI/CD Pipeline — `.github/workflows/ci.yml`

**Файл:** `.github/workflows/ci.yml` (untracked — детально нижче в J-02)

| Перевірка | Статус |
|---------|--------|
| Python 3.11 + 3.12 matrix | ✅ |
| Core test suite (17 files) + SDK tests | ✅ |
| JS SDK (Node 18/20/22) | ✅ |
| VS Code Extension compile + .vsix package | ✅ |
| Docker build + smoke test `/health` | ✅ |
| TEST_MODE=true + JWT/CSRF/LICENSE_SECRET_KEY CI values | ✅ |

### 1.3 Alembic Migrations — 24 файли

**Директорія:** `alembic/versions/` — 24 migrations підтверджено.

Основні міграції: initial schema, users, licenses v2, synergy_certificates, benchmark_runs, compound_library, developer_api_keys, hybrid_pipeline_jobs, security_audit_ledger, parameter_management, knowledge_base, module_results, industrial_tables, engine_preferences, credits, charity_allocations, identity_certificates.

### 1.4 Auth Security Architecture

| Компонент | Стан |
|-----------|-----|
| JWT HS256 + bcrypt+SHA3-512 | ✅ (jwt_auth.py) |
| Redis sliding window rate limit | ✅ (rate_limiter.py Lua atomic) |
| CSRF HMAC + Redis nonce store | ✅ (csrf_protection.py) |
| License brute-force (20/5min → 429) | ✅ (license_checker.py) |
| SpecnazGuard non-blocking | ✅ (specnaz_guard.py) |
| SQL parameterized queries | ✅ |
| Non-root Docker user | ✅ |
| CSP/HSTS/X-Frame-Options headers | ✅ |

---

## 2. КРИТИЧНІ ПРОБЛЕМИ

### FINDING J-01 🔴 CRITICAL — Увесь проєкт з сесії 74 не закомічений: 877 untracked + 129 modified + 36 deleted

**Git статус:**
```
Total files outside git: 1042
?? untracked: 877
 M modified:  129
 D deleted:   36
```

**Останній коміт:** `53965634` — "docs: AQPU Warfare Doctrine v1.0" (сесія 73)

**Що НЕ в git (вибірка критичних директорій):**
```
?? .github/            ← CI/CD pipeline
?? tests/unit/         ← 121 файлів (весь test suite від сесій 74-138)
?? api/routes/hybrid_pipeline.py      ← C-01 критичний баг
?? api/routes/industrial_dashboard.py ← C-01 критичний баг
?? aqoe-sdk-*/         ← всі 21 SDK (≥420 тестів)
?? aqoe-*/             ← всі 15 lab adapters (≥500 тестів)
?? mcp_server/tests/   ← 49 тестів
?? web-platform/app/(dashboard)/developer/  ← 3621 рядків production code
?? web-platform/tests/unit/developer/       ← 375 Jest тестів
?? docs/               ← 36 нових doc файлів
?? holomisha/          ← вся holomisha директорія (47+ тестів)
?? up-cli/             ← весь up-cli директорій (370+ тестів)
```

**Масштаб:** 65 сесій роботи (сесії 74–138) — жоден файл не закомічений.

**Ризик:**
1. `git clean -fd` видалить увесь цей код
2. CI/CD ніколи не запускається на реальних файлах (тільки те, що в git)
3. Немає version history після сесії 73
4. Code review неможливий

---

### FINDING J-02 🔴 HIGH — `.github/workflows/` untracked — CI/CD pipeline ніколи не виконується

**Файли:** `.github/workflows/ci.yml`, `.github/workflows/release.yml` — `?? .github/`

**Наслідок:** Навіть якщо push відбувається, GitHub/CI не знає про `ci.yml` — він не у репозиторії. Pipeline не виконується. Docker build, тести, SDK перевірки — ніколи не запускались автоматично.

**CI тести, що не знайдуть файлів:**
```yaml
tests/unit/test_auth_endpoints.py      ← ?? untracked
tests/unit/test_industry_modules.py    ← ?? untracked  
tests/unit/test_wasm_bridge.py         ← M modified
...etc
```

---

### FINDING J-03 🔴 HIGH — Test suite: 121 тест-файл в `tests/unit/` — untracked

**Git status:** `git status --short "tests/unit/"` → 121 `??` + 3 `M`

Весь наявний verified test suite (6672 unit tests) існує на диску, але не в git.

**Exception:** Лише `test_government_module.py`, `test_industry_modules.py`, `test_wasm_bridge.py` — `M` (modified, але є в git history).

**Наслідок:** `git checkout -- tests/unit/` відновить лише 3 файли + видалить 121 нових.

---

## 3. СЕРЕДНІ ПРОБЛЕМИ

### FINDING J-04 ⚠️ MEDIUM — Developer Portal in-memory stores: 5 stores без Alembic migration

(Підтверджено C-02, консолідовано тут)

`alembic/versions/` перевірено — **жодної міграції** для:
- `_NOTIFICATION_RULES` → `developer_notification_rules` table
- `_PARTNER_APPS` → `developer_partner_apps` table
- `_TEAM_MEMBERS` → `developer_team_members` table
- `_DEVELOPER_SETTINGS` → `developer_settings` table
- `_RATE_LIMIT_OVERRIDES` → `developer_rate_limit_overrides` table

Є `developer_keys_001_add_developer_api_keys.py` — тільки для ключів. In-memory stores втрачають стан при рестарті.

---

### FINDING J-05 ⚠️ MEDIUM — C-01 bug файли (`hybrid_pipeline.py`, `industrial_dashboard.py`) — untracked

(Підтверджено C-01, git perspective)

`api/routes/hybrid_pipeline.py` та `api/routes/industrial_dashboard.py` — обидва `??` untracked.  
Виправлення C-01 (`current_user.id` → `current_user.get("user_id")`) потрібне ПІСЛЯ закомічення файлів.

---

## 4. ЗАЙВЕ

### FINDING J-06 ℹ️ INFO — 36 staged-as-deleted файлів (`D`) у git — не очищені

36 файлів з попередніх сесій видалені з working tree, але `git status` показує їх як `D` (staged deletion):
- `BRAVE1_GRANT_APPLICATION.md`, `BRAVE1_NEW_MODULES.md`, `MILITARY_TACTICAL_ANALYSIS.md`
- `PATENT/Документація/*.txt` (13 файлів)
- `docs/CLAUDE.md`, `docs/ROADMAP_*.md` (7 файлів)

Ці файли потребують `git rm` або включення у commit.

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — `ci.yml` тести ↔ git working tree

- `ci.yml` (untracked) посилається на `tests/unit/test_auth_endpoints.py` (untracked)
- **Розрив:** CI pipeline не знає ні про себе, ні про тести, що мав би запускати

### РОЗРИВ 2 — Alembic migrations ↔ developer portal stores

- 5 in-memory stores активні в production code
- Жодної migration для відповідних таблиць
- **Розрив:** Multi-worker deploy → кожен worker має власну копію state; state губиться при рестарті

### РОЗРИВ 3 — git working tree ↔ git history (65 сесій поза git)

- Весь код від сесій 74–138 — тільки у файловій системі
- **Розрив:** Жодної можливості `git diff origin`, `git blame`, `git bisect` для будь-якого коду написаного протягом 65 сесій

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Артефакт | Опис |
|----|-----------|----------|------|
| J-01 | 🔴 CRITICAL | Весь репозиторій | 877 untracked + 129 modified = 65 сесій поза git; ризик git clean |
| J-02 | 🔴 HIGH | `.github/workflows/` | CI/CD pipeline untracked — ніколи не виконується |
| J-03 | 🔴 HIGH | `tests/unit/` | 121 тест-файл untracked (весь suite 6672 tests) |
| J-04 | ⚠️ MEDIUM | `api/routes/developer.py` | 5 in-memory stores без Alembic migration |
| J-05 | ⚠️ MEDIUM | `api/routes/hybrid_pipeline.py` + `industrial_dashboard.py` | C-01 баг у untracked файлах |
| J-06 | ℹ️ INFO | Git working tree | 36 staged-as-deleted файлів потребують git rm / commit |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ production runtime (Dockerfile.prod, auth middleware, DB migrations для core моделей), але КРИТИЧНИЙ стан версіонування. 65 сесій роботи — весь код, всі тести, весь CI/CD — ніколи не закомічені після сесії 73.

**Критичні дії (пріоритет 1 — до будь-якого деплою):**

1. **J-01 🔴**: `git add` + commit для всього: api/, tests/, mcp_server/, docs/, holomisha/, up-cli/, aqoe-sdk-*/, aqoe-*/, web-platform/, .github/.
2. **J-02 🔴**: Закомітити `.github/workflows/` — CI/CD ніколи не запускається без цього.
3. **J-03 🔴**: Закомітити `tests/unit/` — 121 тест-файл, інакше `git clean` знищить весь test suite.
4. **J-04 ⚠️**: Phase B — Alembic migration для 5 developer portal stores.
5. **J-05 ⚠️**: Після закомічення — виправити C-01 (`current_user.id` → `current_user.get("user_id")`) і написати тести.
