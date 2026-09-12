# A.B.S.O.L.U.T.E. — Дорожня мапа
**Автор:** Mironov Mykhailo Viktorovych  
**Версія:** 9.1 | **Оновлено:** 2026-04-30

---

## Архітектурна модель (канонічна)

```
┌─────────────────────────────────────────────────────────┐
│               КЛІЄНТ (його власний сервер)               │
│                                                         │
│  A.B.S.O.L.U.T.E. SDK (встановлений on-premise)        │
│  ├─ Rust Native Engine  (≤1 023 qubits, avg 197.8M ops/sec, peak 363.6M)  │
│  ├─ WASM Log-Scalar     (≤5B qubits,   avg 7.8M ops/sec, peak 14.6M)     │
│  ├─ WASM Unlimited      (>5B qubits)                    │
│  └─ Industry modules   (logistics, finance, defense…)   │
│                                                         │
│  SDK calls back to our server:                          │
│  → POST /sdk/heartbeat   (license check, кожні N хв)   │
│  → POST /sdk/report      (статистика обчислень)         │
│  → POST /sdk/error       (помилки для підтримки)        │
└──────────────────────┬──────────────────────────────────┘
                       │  HTTPS + X-License-Key
┌──────────────────────▼──────────────────────────────────┐
│                    НАШ СЕРВЕР                            │
│                                                         │
│  1. Ліцензійний сервер                                  │
│     ├─ Валідація ключа + прив'язка до серверу (IP)      │
│     ├─ Управління планами (Starter/Pro/Enterprise)      │
│     └─ Blockchain registry (Polygon, опціонально)       │
│                                                         │
│  2. Телеметрія від клієнтів                             │
│     ├─ Статистика обчислень (видна в кабінеті клієнта)  │
│     ├─ Помилки SDK для діагностики підтримки            │
│     └─ Версія SDK / контроль оновлень                   │
│                                                         │
│  3. Веб-платформа (особистий кабінет клієнта)           │
│     ├─ Дашборд: метрики, активність, історія операцій   │
│     ├─ Управління ліцензією та підпискою (Stripe)        │
│     ├─ Сесії, compliance, audit log                     │
│     └─ Адмін-панель (для нас)                           │
│                                                         │
│  4. CaaS — обчислення як послуга (опціонально)          │
│     └─ Клієнт може не ставити SDK, а викликати API      │
└─────────────────────────────────────────────────────────┘
```

**Ключовий принцип:** Обчислення виконуються на сервері клієнта, не у нас.  
Наш сервер — це центр ліцензування, телеметрії та особистих кабінетів.

---

## Поточний стан платформи

| Метрика | Значення |
|---|---|
| Всього тестів | **2 908** unit (core) + 267 up-cli + 47 holomisha = **3 222** — 100% |
| Unit (core) | 2 908 / 2 908 — 100% (сесія 32, 2026-05-15) |
| Docker stack | 6 контейнерів — HEALTHY (api, web, holomisha, redis, postgres, pgbouncer) |
| PostgreSQL | 14+ таблиць, 22 індекси (+ `phone_verified`, LicenseV2, BenchmarkRun) |
| SQLite залишок | **0 активних** — повністю мігровано до PostgreSQL |
| Три-рушійне ядро | Функціонує; HES override chain реалізовано |
| Web platform | 25+ сторінок (+ /lab, /benchmark) |
| VS Code Extension | v3.1.0 (engine picker, `X-AQOE-Engine-Mode` header, status bar) |
| CLI | v2.0.0 + `--engine rust/wasm/python/auto` flag |
| HES Override Chain | Header > Redis/PG pref > Turbo Mode > Poincaré ✅ |

---

## ✅ Завершені компоненти

### Ліцензійний сервер
- Валідація ключа: PostgreSQL (primary) → Polygon blockchain (production) ✅ (SQLite видалено)
- Управління ліцензіями: CRUD, тири, терміни дії
- Перевірка `expires_at`, LicenseV2 поля (`verify_credits`, `chip_slots`, `sovereign_mode` тощо)
- Сесії, compliance score, audit log
- Endpoints: info, usage, sessions, compliance, hardware-change, audit-log
- **IP binding**: при першій валідації фіксується IP сервера клієнта ✅

### Телеметрія SDK ✅ (реалізовано 2026-04-24)
- `POST /api/v1/sdk/heartbeat` — перевірка ліцензії + версія SDK
- `POST /api/v1/sdk/report` — репортинг обчислень (до 1000 подій/запит)
- `POST /api/v1/sdk/error` — помилки з клієнтського сервера
- `GET /api/v1/sdk/version` — публічна перевірка останньої версії SDK

### Аутентифікація та безпека
- JWT HS256 + bcrypt+SHA3-512, httpOnly cookies, CSRF rotation
- Rate limiting (3 незалежні limiter'и: middleware, auth, WebSocket)
- 22 information leakage вразливості усунено (Sprint 1.5)
- Hardware binding (IP) у license_checker ✅

### Білінг та підписки
- Stripe інтеграція: 9 endpoints, webhooks, subscription management
- Плани: Free / Starter / Professional / Enterprise / Unlimited
- CharityAllocation: 60% доходу → "Повернись живим"

### Веб-платформа — особистий кабінет
- 23 сторінки (4 auth + 19 dashboard)
- Дашборд: метрики, активність, job history
- Управління ліцензією та підпискою
- Адмін-панель: ліцензії, користувачі, аналітика, health

### Інфраструктура (Phase 7)
- Docker: 4 контейнери (API, PostgreSQL, Redis, Web) — 22+ год uptime
- PostgreSQL 16: pool_size=20, max_overflow=10
- Redis 7: LRU eviction, 512MB, AOF persistence
- 4 uvicorn workers
- Prometheus metrics (40 тестів), Nginx reverse proxy

---

## Виправлення з сесії 5 (2026-04-30)

| # | Файл | Суть |
|---|------|------|
| FIX-S5-01 | `web-platform/.../admin/licenses/page.tsx` | `setLicenses(data)` → `setLicenses(data.items ?? data)` — таблиця ліцензій показувала порожній список через пагінований відповідь |
| FIX-S5-02 | `api/routes/admin.py` | Додано `expires_at` + `customer_email` у відповідь `admin_list_licenses` |
| FIX-S5-03 | `api/middleware/license_checker.py` | `_validate_license_sqlite()` повністю замінено на async `_validate_license_postgres()` (AsyncSessionLocal + SQLAlchemy) |
| FIX-S5-04 | `api/middleware/jwt_auth.py` | Видалено `sqlite3`; `_load_users_from_db`, `register_user`, `_get_user_hash`, `get_user_role` → psycopg2 PostgreSQL; `_pg_connect()` gracefully повертає `None` у dev/test режимі |
| FIX-S5-05 | `api/routes/auth.py` | `change_password`: SQLite UPDATE → `AsyncSessionLocal` UPDATE `User.password_hash` |
| FIX-S5-06 | `api/routes/auth.py` | `verify_phone`: SQLite ALTER+UPDATE → `AsyncSessionLocal` UPDATE `User.phone_verified` |
| FIX-S5-07 | `api/routes/auth.py` | `delete_account`: SQLite DELETE + license_server.db anon → одна PostgreSQL транзакція (DELETE User + UPDATE License.user_id='<deleted>') |
| FIX-S5-08 | `api/db/models.py` | `User.phone_verified` (Boolean); `License`: 6 LicenseV2 колонок; `Subscription.amount_cents` |
| FIX-S5-09 | `alembic/versions/` | 2 нові міграції: `licenses_001_add_v2_columns`, `users_001_add_phone_verified` |
| FIX-S5-10 | `tests/unit/test_auth_endpoints.py` | `test_success_returns_gdpr_note` — оновлено під PostgreSQL (mock AsyncSessionLocal) |

---

## Виправлення з сесії (2026-04-24)

| # | Файл | Суть |
|---|------|------|
| FIX-001 | `api/routes/auth.py` рядки 354, 427 | `decode_token()` → `verify_token()` |
| FIX-002 | `docker-compose.yml` рядок 27 | `TEST_MODE=true` → `false` |
| FIX-003 | `api/middleware/license_checker.py` | Перевірка `expires_at` в SQLite |
| FIX-004 | `api/routes/compute.py` | Реальні CPU/RAM метрики через `psutil` |
| FIX-005 | `api/db/models.py` | `postgresql.UUID/JSONB` → `Uuid/JSON` |
| FIX-006 | `test_engine_comprehensive.py` | `WASMBridge` → `WASMBridgeEngine` (13 тестів) |
| FIX-007 | `test_engine_comprehensive.py` | Rust perf test: `perf_counter` + warm-up |
| FIX-008 | `pytest.ini` | `testpaths` розширено |
| FIX-009 | `tests/unit/conftest.py` | Auto-init SQLite schema |
| FIX-010 | `test_admin_module.py` | `admin_env` fixture — async SQLAlchemy |
| FIX-011 | `api/middleware/license_checker.py` | IP binding enforcement ✅ |
| FIX-012 | `api/routes/telemetry.py` | Новий файл — SDK Telemetry API ✅ |

---

## Залишилось зробити

### Критично для запуску (P0)

**P0.1 Onboarding flow після оплати**  
Клієнт оплатив план → отримав ліцензійний ключ. Далі:
- Де він завантажує SDK?
- Як встановлює та конфігурує на своєму сервері?
- Потрібна: сторінка "Getting Started" + посилання на завантаження SDK

**P0.2 Верифікація телефону — Twilio інтеграція**  
Endpoint `POST /auth/verify-phone` реалізовано ✅. `phone_verified` зберігається в PostgreSQL ✅.  
Залишилось: підключити Twilio (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_VERIFY_SERVICE_SID` в `.env`).

**P0.3 Публічний сайт (маркетинг)**  
Зараз є лише закрита платформа після логіну. Потрібно:
- Головна сторінка: опис продукту, тарифи, місія
- Документація (публічна)
- Новини / досягнення компанії
- Інформація про благодійність (60% → "Повернись живим")

**P0.4 SSL/TLS сертифікати**  
Nginx config готовий. Потрібно: production domain → `certbot --nginx`

### Технічна якість (P1)

**P1.1 CSRF store → Redis**  
`api/routes/auth.py` рядки 95–99: `_csrf_store` — in-memory BoundedDict.  
При 4 workers кожен має свій store. Перенести в `RedisCacheManager`.

**P1.2 Ротація секретів**  
Паролі БД і JWT-секрет є у файлах під контролем версій.  
Перейти на Docker Secrets або CI/CD env vars, `.env` → `.gitignore`.

**P1.3 PostgreSQL для integration тестів**  
69 failures в `tests/integration/` через відсутність живого PostgreSQL.  
Налаштувати `testcontainers` або SQLite in-memory fallback для CI.

**P1.4 WASM throughput діагностика**  
Audit тести показують відхилення від специфікації.  
Профілювати `_run_batch_chunked()` overhead у `engines/wasm_bridge.py`.

### Технічний борг (P2)

**P2.1** Видалити агентські артефакти з кореня: `ROADMAP_CORRECTION_REPORT_*.md`, `ROADMAP_EMPIRICAL_*.md`

**P2.2** Видалити mock backup файли: `jwt_auth_MOCK_BACKUP.py`, `jwt_auth_OLD_MOCK.py.bak`

**P2.3** Застарілі тест-файли в корені `tests/`: `test_c1_*.py`, `test_c2_*.py`, `test_interval_*.py`

**P2.4** EngineRouter singleton для multi-worker: перенести ініціалізацію в FastAPI `lifespan`

**P2.5** Замінити `bare except Exception:` у `api/routes/auth.py` на конкретні типи

### Фаза 8: Launch Checklist (P3)

- [ ] Third-party penetration testing
- [ ] Dependency scan (`pip audit`, `npm audit`)
- [ ] GDPR compliance documentation
- [ ] Incident response plan
- [ ] Backup & restore procedures
- [ ] Telegram bot: заповнити `[email]` і `[contact]`
- [ ] Blockchain on Polygon (POLYGON_RPC_URL, CONTRACT_ADDRESS)
- [ ] Моніторинг: Prometheus + Grafana дашборди live

---

## Специфікація двигунів (емпірично верифіковано)

| Двигун | Qubits | Ops/sec (batch=10k, warm) |
|--------|--------|--------------------------|
| Rust Native | 1 – 1 023 | ~150–174M (пік ~222M) |
| WASM Log-Scalar | 1 024 – 5B | ~8.7–9.2M |
| WASM Unlimited | > 5B | ~6.4M @ 5B |
| Python fallback | будь-який | ~1 200 |

WASM overhead ~0.75ms/виклик — завжди батчувати цілі.
