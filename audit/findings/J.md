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

### FINDING J-07 🔴 CRITICAL — ВИПРАВЛЕНО 16.08.2026 — 2 тестові файли непоправно псували `sys.modules` при collection, каскадом ламаючи ~750 несумісних тестів по всьому suite

**Контекст:** партнер попросив виправити 916 провалів повного verified test suite. Категоризація за файлами виявила, що переважна більшість (сотні провалів у geть різних доменах — pharma, chemistry, logistics, finance, увесь developer-portal) мали ОДНУ спільну сигнатуру: `TypeError: '>=' not supported between instances of 'float' and 'MagicMock'` у `api/gateway.py`'s global exception handler.

**Знайдено:** `tests/unit/test_rate_limit_hardening.py` на рівні МОДУЛЯ (виконується при імпорті/collection, до запуску будь-якого тесту в сесії) підміняв `sys.modules["api.db.config_manager"]` (і 7 інших ключів) на `MagicMock()` — без відновлення. Оскільки pytest спершу колектує (імпортує) УСІ `test_*.py` файли, а лише потім виконує тести, це псувало спільний `sys.modules` кеш для ЦІЛОЇ сесії. `api/middleware/specnaz_guard.py` (глобальний middleware, спрацьовує майже на кожен запит) робить `from api.db.config_manager import config_manager` лениво при кожному запиті — після забруднення `cfg.get_float("specnaz.threshold_*", ...)` повертав `MagicMock` замість float, і `score >= threshold_singularity` кидав `TypeError` на БУДЬ-якому HTTP-запиті через `TestClient`, у будь-якому тестовому файлі, для решти сесії.

Другий, менший полютер: `tests/unit/test_cheminformatics_regulatory.py::TestPharmaEndpointRegulatory/_load_pharma()`/`TestChemistryEndpointRegulatory::_load_chemistry()` — викликається щоразу з тестового методу (не при collection), підміняв (без відновлення) `kernel`, `engines.vita_engine`, `config.constants`, і критично — `api.routes._engine_shared` (спільний файл amplitude-хелперів для ВСІХ індустріальних модулів) через `setdefault` на низку core-залежностей.

**Перша спроба фіксу помилкова, знайдено й виправлено по ходу:** початково відновлення `sys.modules` було відкладено на `pytest.fixture(scope="module", autouse=True)` teardown — це НЕ спрацювало, бо teardown фіксується лише після виконання ВЛАСНИХ тестів файлу (виконання, алфавітний порядок 'r' — пізно), тоді як шкода стається на етапі collection (імпорт файлу, що відбувається для ВСІХ файлів одразу, до виконання БУДЬ-якого тесту, незалежно від алфавітного порядку). Підтверджено live через `pytest tests/unit/ -x` bisect: перший провал (`test_ai_pipeline.py`, файл 'a', задовго до 'r') зберігався навіть після "фіксу". Виправлено: відновлення `sys.modules` виконується НЕГАЙНО після `exec_module()`, ще під час collection, а не відкладено.

**Виправлено:**
- `test_rate_limit_hardening.py`: `_restore_patched_sys_modules()` викликається одразу після `exec_module(_rl)` (не через fixture)
- `test_cheminformatics_regulatory.py`: обидва `_load_*` методи огорнуто `_isolated_sys_modules(*keys)` контекстним менеджером (snapshot/restore навколо самого виклику — тут це коректно спрацювало одразу, бо виклик відбувається при виконанні тесту, не при collection)

**Результат — live-верифіковано:** повний verified suite **916 failed → 169 failed** (9767 passed → **10514 passed**), 462.3с. Один і той самий фікс закрив ~750 несумісних провалів у geть різних доменах одним махом.

**Не зачіпає жоден продакшн-код** — обидва файли суто тестова інфраструктура; production `api/middleware/specnaz_guard.py` і `api/db/config_manager.py` не змінювались.

---

## 4. ЗАЙВЕ

### FINDING J-06 ℹ️ INFO — 36 staged-as-deleted файлів (`D`) у git — не очищені

36 файлів з попередніх сесій видалені з working tree, але `git status` показує їх як `D` (staged deletion):
- `BRAVE1_GRANT_APPLICATION.md`, `BRAVE1_NEW_MODULES.md`, `MILITARY_TACTICAL_ANALYSIS.md`
- `PATENT/Документація/*.txt` (13 файлів)
- `docs/CLAUDE.md`, `docs/ROADMAP_*.md` (7 файлів)

Ці файли потребують `git rm` або включення у commit.

---

### FINDING J-08 🔴 HIGH — ВИПРАВЛЕНО 16.08.2026 (pharma-scoped) — `test_pharma_discovery.py`'s async DB fixtures давали 5 setup-помилок/500 лише в контексті повного suite

**Контекст:** продовження роботи над J-07 (916→169 провалів). З решти 169 партнер обрав виправити лише pharma-дотичну частину — `test_pharma_discovery.py`, 5 помилок (усі — `TestRealLibraryMode`/`TestRealLibraryAnomalyDetection`/`TestRealLibraryIdentityResolution`).

**Знайдено:** усі 52 тести файлу проходять ізольовано (`pytest tests/unit/test_pharma_discovery.py` → 52/52), але в контексті ПОВНОГО suite — `RuntimeError: Event loop is closed` при setup фікстур (`_seed_real_library`/`_seed_large_real_library`/`_seed_real_library_for_jwt_user`). Причина: `api/db/database.py`'s `engine` — модульний singleton з connection pool, створений один раз на весь pytest-процес. `pytest-asyncio`'s дефолтний fixture loop scope — per-function (кожен async-тест отримує НОВИЙ event loop). Якщо пул містить з'єднання, зачекінене на loop ІНШОГО, раніше виконаного файлу — цей loop уже закритий, і повторне використання того з'єднання кидає `RuntimeError: Event loop is closed` глибоко в asyncpg.

**Виправлено:** `await engine.dispose()` на початку КОЖНОЇ з 3 async-фікстур (примусово скидає застарілі з'єднання пулу, наступний checkout створюється на ПОТОЧНОМУ loop) — стандартний, задокументований мітигаційний патерн для цієї pytest-asyncio+SQLAlchemy-async пастки.

**Друга хвиля, знайдена по ходу:** після першого фіксу 5 setup-ERROR зникли, але 3 з цих самих тестів почали падати з `AssertionError: {"detail":"Internal server error"}` — RAW HTTP 500 (той самий баг, інший execution-контекст: тіло тесту робить реальний виклик через `TestClient(app)`, який запускає свій ANYIO-портал у ОКРЕМОМУ потоці/loop, відмінному від фікстури). Виправлено додаванням `await engine.dispose()` ТАКОЖ ОДРАЗУ ПІСЛЯ seeding (не лише перед) у всіх 3 фікстурах — гарантує, що пул не передає loop-прив'язане з'єднання фікстури в тіло тесту.

**Live-верифіковано:** повний suite — `test_pharma_discovery.py` тепер 52/52 без жодного F/E у контексті повного прогону (170 failed/10518 passed загалом, було 172/10516). Не зачіпає жоден продакшн-код (`api/db/database.py` не змінювався) — фікс суто в тестовій фікстурі.

**Не виправлено (за межами обраного обсягу):** та сама коренева причина (shared pool across event loops) потенційно зачіпає інші async DB-тести поза pharma-доменом у решті 164 невиправлених провалів групи J-07 — генералізований фікс (`NullPool` для тестового engine, або `asyncio_default_fixture_loop_scope=session` у `pytest.ini`) НЕ застосований свідомо, бо це вийшло б за межі "лише pharma"-обсягу, обраного партнером.

---

### FINDING J-09 ℹ️ INFO — ЗАДОКУМЕНТОВАНО, НЕ ВИПРАВЛЕНО (поза обраним обсягом) — решта 164 передіснуючих провалів з J-07, категоризовано за кластерами

**Контекст:** після J-07 (916→169) і J-08 (pharma-частина, -3) партнер обрав НЕ поширювати виправлення за межі pharma/medicine (чинний standing-обсяг з 13.08.2026). Нижче — чесна категоризація решти ~164 (без фіксу), щоб наступна сесія не розвідувала з нуля.

**Повторно підтверджено 17.08.2026** (партнер попросив "масовий тест" після сесії A-16/A-17 pharma-фіксів): повний прогін дав **168 failed / 10520 passed / 1 xfailed, 0 errors**, 489.5с — кластери ідентичні попередньому знімку (стабільно, без регресій від сьогоднішньої роботи над reproducibility receipts). Помітна відмінність: **0 pytest-errors цього разу проти 5-6 у попередніх прогонах** — узгоджується з J-08-фіксом (`engine.dispose()` у `test_pharma_discovery.py`'s async-фікстурах) і підтверджує, що він тримається стабільно, не лише в одноразовому live-тесті.

**Повторно підтверджено 19.08.2026** (після сесії з blockchain receipt anchoring, θ-скоринг Stage 1 у `pharma_discovery.py`/`budget_hit_selector.py`, фікс збіжності `CardinalitySwapSolver`): повний прогін дав **168 failed / 10548 passed / 1 xfailed, 0 pytest-errors** (17 рядків з "ERROR" у лозі — усі application-level логи очікуваних error-шляхів: відсутній `pyarrow`, невалідний UUID у тесті, holomisha stub-fallback — не pytest ERROR-результати), 637.9с. Список 168 провалів звірено з категоризацією вище — той самий кластер, жодного нового імені. Приріст +28 пройдених тестів = точно нові тести цієї сесії (18 `test_receipt_registry.py` + 2 `test_pharma_discovery.py` + 4 `test_budget_hit_selector.py` + 4 `test_cardinality_swap_solver.py`). Кластер лишається стабільним три прогони поспіль.

| Кластер | N | Коренева причина (зразково перевірено) |
|---|---|---|
| `test_license_security.py` | 31 | `license_server/` — окремий, раніше визнаний orphaned-сервіс (див. `project_license_server_audit_2026-08-04`); суміш drift-проблем: `ChallengeValidationRequest` документований, ніколи не реалізований; `LICENSE_SECRET_KEY` не встановлено в тестовому середовищі; `AdaptiveRateLimiter.__init__()` сигнатура розійшлась з тестом (`redis_client` kwarg); `HardwareFingerprint._run_cmd`/`WatermarkConfig.max_blind_seeds` — атрибути перейменовано/видалено |
| `test_developer_sandbox.py` | 18 | `assert 401 == 200` — auth/license drift, потребує окремого розслідування |
| `test_engine_router_compute.py` | 15 | `EngineRouter` не має атрибута `compute_amplitude` — тест випереджає реалізацію АБО метод перейменовано |
| `test_engine_router_regression.py` | 7 | Той самий клас: `EngineRouter` не має `boundary_regression_check` |
| `test_specnaz_guard.py` | 10 | Проходить ізольовано (own bisect) — ймовірно жертва ІНШОГО, ще не знайденого sys.modules/pool-забруднення (не той самий винуватець, що й J-07 — перевірено, ці 2 фікси вже застосовано) |
| `test_alo_curvature_guided.py` | 9 | `EnhancedLandscapeConfig` не має атрибута `curvature_guided` — drift |
| `test_all_solvers_participation.py` | 9 | РЕАЛЬНИЙ баг: `OmegaSolver` повертає невірну енергію (`E=-30.02 != x^T Q x = -13.43`) — знайдено live під час bisect цієї сесії, не досліджено глибше |
| `test_security_audit.py` | 8 | Проходить ізольовано — ймовірно pollution-клас, не досліджено |
| `test_notification_scheduler.py` | 8 | Проходить ізольовано — ймовірно pollution-клас, не досліджено |
| `test_auth_endpoints.py` | 8 | `ModuleNotFoundError: No module named 'pyotp'` — та сама категорія, що A-08 (rdkit): заявлена, але не встановлена залежність у `.venv` |
| `test_session61_heal_api.py` | 7 | Проходить ізольовано — ймовірно pollution-клас, не досліджено |
| `test_lancedb_integration.py` | 6+9 err | `ModuleNotFoundError: No module named 'pyarrow'` — та сама категорія, відсутня залежність |
| `test_optimization_log_cache.py` | 5 | Не досліджено |
| `test_p2_topological_ai.py` / `test_p1_geometric_optimizations.py` | 4+3 | Не pharma; не досліджено (core geometric/topological AI) |
| `test_license_checker.py` | 3 | Не досліджено, ймовірно суміжне з license_security drift |
| `test_climate_module.py` | 3 | Не досліджено |
| `test_developer_rate_limits.py` | 2 | UUID validation edge case (`invalid input for query argument $1: 'nonexistent-key'`) — тест передає non-UUID string там, де БД очікує UUID |
| `test_cheminformatics_regulatory.py` | ✅0 (був 2) | **ВИПРАВЛЕНО 19.08.2026:** `api/utils/cheminformatics.py::_rdkit_descriptors` викликав `Descriptors.ExactMolWt()` (моноізотопна маса) замість `Descriptors.MolWt()` (середня молекулярна вага) — 180.0423 vs справжніх 180.159. Реальний блаcт-радіус: `parse_smiles()` живить `POST /pharma-chem/validate`'s Lipinski MW≤500 класифікацію — систематично занижена MW могла хибно класифікувати сполуки біля межі як Lipinski-сумісні. Виправлено на `MolWt()`, живо підтверджено на Аторвастатині (mw=558.65, коректно провалює MW≤500). Друга частина (HBA=3 vs очікуваний тестом 4) виявилась хибним очікуванням ТЕСТУ, не багом коду — RDKit's `CalcNumHBA`/`Lipinski.NumHAcceptors` (реальне хімічне визначення акцептора) обидва незалежно дають 3, збігається з PubChem; лише наївний `Lipinski.NOCount` (простий підрахунок N+O атомів) дає 4. Тест виправлено на 3. 66/66 живо зелено. |
| `test_developer_playground.py` | ✅0 (був 1) | **ВИПРАВЛЕНО 17.08.2026:** `GET /developer/playground/endpoints?category=X` фільтрував лише коли X — вже відома категорія (`category in _PLAYGROUND_CATEGORIES`); невідома категорія мовчки ігнорувала фільтр і повертала ВСІ ендпоінти замість `[]`. Виправлено — фільтрація безумовна, невідома категорія природньо дає `[]`. 20/20 |
| Інші (webhook_worker, synergy_bridge, specnaz_adapters, pharma_reality_upgrade, optimization_paged_cache/amplitude_engine, mathematical_correctness, large_scale_computation, enterprise_features, batch_endpoints) | ~9 | По 1 провалу кожен, не досліджено |

**Правило для наступної сесії:** перш ніж виправляти будь-який з вищенаведених — спершу перевірити, чи він стабільний (не pollution-жертва) через ізольований прогін файлу; кілька з них (specnaz_guard, security_audit, notification_scheduler, session61_heal_api) вже підтверджено як "проходить ізольовано" — потребують того ж bisect-підходу, що виявив J-07/J-08, а не негайного фіксу коду.

---

### FINDING J-10 ✅ ВИПРАВЛЕНО 19.08.2026 — SCOUT security_audit хибно позначав стандартні операційні маршрути як "недокументований/застарілий route"

**Контекст:** партнер попросив аудит помилок, знайдених вбудованим AQOE Lab
Assistant (LLM-агентом екосистеми) під час власного 11-модульного самоаудиту
(чат "Перевір спорідненість Gefitinib...", 17.08.2026). Агент звів 3
"критичні проблеми" (C1-C3). Перевірено кожну через реальний код:

- **C1** (amplitude oracle saturated до 1.0 у синтетичному скринінгу) — **НЕ
  баг**: `api/routes/pharma_discovery.py`'s `amplitude_saturated`/
  `amplitude_note` (знахідка 12.08.2026) вже саме це чесно розкриває. Агент
  коректно процитував наявне розкриття.
- **C2** (target_protein='ACE2' не в курованих цілях, generic proxy) — **НЕ
  баг**: `/pharma/screen` вже повертає `target_match`/`methodology_notes`
  саме для цього випадку (сесія F2, 09.08.2026). Агент процитував наявне
  чесне розкриття.
- **C3** (SCOUT FAIL risk=0.20, "1 недокументований/застарілий route") —
  **РЕАЛЬНИЙ баг, хибне спрацювання, ВИПРАВЛЕНО.**

**Коренева причина (2 незалежні джерела, обидва знайдено живим тестуванням
проти реального `absolute-api`+`absolute-holomisha`):**

1. `holomisha/server/api/v1/security_audit.py::_score_routes()` позначав
   FAIL будь-який маршрут без префіксу `/api/v1` — включно зі стандартними,
   навмисно непрефіксованими операційними ендпоінтами (`/health`,
   `/metrics`, `/metrics/performance`, `/aqoe/info`, `/`, WebSocket
   `/ws/stream`) — усі 6 реальні, підтверджено `grep` в `api/gateway.py`.
   Промислово-стандартна практика (моніторинг-інфраструктура очікує
   фіксовані шляхи для health/metrics), не недогляд.
2. `api/routes/security.py::_collect_ecosystem_state()`'s фільтр
   `path.endswith("/docs")`/`endswith("/openapi.json")` пропускав власний
   FastAPI-автомаршрут `/docs/oauth2-redirect` (Swagger UI OAuth2 redirect)
   — знайдено НЕ через читання коду, а через живий запит до реального
   `app.routes` усередині контейнера `absolute-api` (grep + docstring-аналіз
   дали неповну картину, лише прямий виклик показав точну причину).

**Виправлення:**
- `_score_routes()`: доданий документований allowlist 6 операційних
  маршрутів, виключених з `exposed_without_prefix` ДО обчислення
  risk/status. Справжні сторонні маршрути (поза allowlist) досі FAIL —
  живо перевірено окремим тестом.
- `_collect_ecosystem_state()`: фільтр змінено з `endswith` на
  `startswith` для `/docs`, `/redoc`, `/openapi.json` — виключає ВСІ
  під-шляхи Swagger/ReDoc UI, не лише точний збіг.

**Живо перевірено (не лише unit-тести):**
- `docker compose build api holomisha` + `up -d --no-deps` — обидва
  контейнери healthy.
- `POST /api/v1/security/audit` (реальний HTTP-виклик до живого
  `absolute-api`→`absolute-holomisha`, той самий шлях, яким користується
  Lab Assistant): до фіксу — `SCOUT: FAIL, risk=0.05`; після 1-ї
  ітерації фіксу (лише allowlist, без docs-фільтра) — `FAIL, risk=0.025`
  (частковий прогрес, виявив 2-гу причину); після повного фіксу —
  **`SCOUT: PASS, risk=0.0`, `overall_risk_score: 0.0`, `security_verdict:
  SECURE`**.

**Тести:** `tests/unit/test_security_audit.py` — 2 нових (`_score_routes`
allowlist + still-catches-unknown-route) + 1 новий клас
(`TestCollectEcosystemState`, перевіряє `/docs/oauth2-redirect` реально
виключено з `active_routes` через справжній `FastAPI()` з увімкненим
Swagger UI). 48/48 живо зелено.

**Урок:** grep і читання коду дали хибну першу гіпотезу (запідозрив
`ScoutAgent`'s fake-random simulation fallback в іншому файлі
`holomisha/server/core/digital_specnaz_agents.py` — виявилось, реальний
шлях `/security/audit` цей файл взагалі не використовує). Лише прямий
живий запит до `app.routes` усередині контейнера дав точну другу причину.
Підтверджує стандартне для цієї сесії правило: живий тест понад
припущення з коду.

---

### FINDING J-11 ✅ ВИПРАВЛЕНО 18.08.2026 — "Остання діяльність" на дашборді: сирі snake_case коди замість українських назв + літерал "UNKNOWN_TARGET" у клієнтській історії

**Контекст:** продовження того ж аудиту (partner: "продовжуй" без конкретики
— вирішив самостійно перевірити стрічку "Остання діяльність" на
`localhost:3000`, помітивши на вигляд підозрілий рядок `cascade_screen ·
UNKNOWN_TARGET` у власній сесії роботи з 09.08.

**Знахідка 1 (ширша, ніж очікувалось):** `medicine-portal/app/(dashboard)/
page.tsx`'s `OP_META` — словник, що перекладає внутрішній backend-код
`operation` (напр. `"cascade_screen"`) в українську назву+іконку для
дашборду — мав лише **6 записів** (`screen`, `vqe`, `admet`, `alphafold`,
`kinetics`, `bond`). Живий `grep` по всіх `_persist_*_history()`-викликах
у `api/routes/*.py` (`pharma.py`, `pharma_cascade.py`,
`pharma_discovery.py`, `pharma_chem.py`, `pharma_chem_validate.py`,
`chemistry.py`) виявив **~20 реальних** значень `operation`. Лише 2 з 6
записів OP_META (`screen`, `admet`) фактично коли-небудь збігалися з
реальним backend-рядком — решта 4 (`vqe`, `alphafold`, `kinetics`,
`bond`) НІКОЛИ не матчились (реальні коди — `vqe_compute`,
`protein_folding`/`fold`, `reaction_kinetics`, `bond_analysis`), і 14
значень (`screen_selectivity`, `cascade_screen`, `discovery_screen`,
`validate`, `analyze`, `compare`, `reaction`, `lookup`,
`protein_lookup`, `binding_energy`, `dynamics`, `reaction_enthalpy`,
`electronegativity`, `ionization_potential`, `mol_properties`) не мали
запису взагалі. Наслідок: `ActivityRow`'s fallback (`item.operation`
дослівно) рендерив майже всю стрічку клієнтської активності сирими
англійськими snake_case кодами замість перекладу — підтверджено живо на
самому дашборді (`cascade_screen`, `discovery_screen`,
`screen_selectivity` видно поряд з перекладеними `Скринінг сполук`,
`ADMET-аналіз`).

**Знахідка 2:** `CascadeScreenRequest.target` (`api/routes/
pharma_cascade.py`) і сестринський `UCFRequest.target`
(`api/routes/universal_cascade.py`) мали дефолт `"UNKNOWN_TARGET"` —
поле в UI явно позначене як опціональне/довільне ("МІШЕНЬ (НАЗВА,
ДОВІЛЬНА)"), і не бере участі в самому скорингу (лише мітка). Фронтенд
(`CascadeTab` в `screen/page.tsx`) ініціалізує `target` порожнім рядком
(на відміну від `ScreeningTab`, де дефолт — `'ACE2'`), тож будь-який
запуск каскаду без ручного заповнення поля шле дослівний рядок
`"UNKNOWN_TARGET"`. Той самий дефолт дублювався в MCP-інструменті
`cascade_screen` (`mcp_server/server.py`, який реально викликає Lab
Assistant), тож і LLM-агент, і людина-користувач могли залишити цей
слід. Живо підтверджено: усі 3 записи `cascade_screen` в реальній
історії акаунту (16, 17, 18.08) — усі без винятку показують
"UNKNOWN_TARGET", жодного разу не заповнене поле за 3 дні використання.
Літерал виглядає як код помилки в постійній, клієнт-видимій історії дій
— погано для платформи, що продає себе саме на прозорості/трасованості
(EU AI Act compliance positioning).

**Виправлення:**
- `OP_META` розширено до повного реального набору (~20 записів), з
  використанням вже імпортованих іконок (без нових залежностей).
- Дефолт `"UNKNOWN_TARGET"` → `"Без мішені"` у 4 місцях: Pydantic-поле
  `CascadeScreenRequest.target`, `UCFRequest.target`, MCP tool-схема +
  `args.get()`-фолбек у `mcp_server/server.py`, фронтенд-фолбек у
  `CascadeTab.run()`. Жоден код у репозиторії не гілкується на літерал
  `"UNKNOWN_TARGET"` (підтверджено grep) — зміна суто косметична, без
  ризику для логіки.

**Живо перевірено (не лише unit-тести):**
- `TEST_MODE=true pytest tests/unit/test_pharma_cascade.py
  tests/unit/test_universal_cascade.py` — 108/108.
- `npx tsc --noEmit` (medicine-portal) — чисто.
- `docker compose build api web` + `up -d --no-deps api web` — обидва
  healthy.
- `docker exec absolute-api grep` — підтверджено новий дефолт
  `"Без мішені"` у зібраному образі.
- Реальний автентифікований `POST /api/v1/pharma/cascade-screen` без
  поля `target` (логін admin, живий JWT+CSRF) → відповідь
  `"target":"Без мішені"` (було б `"UNKNOWN_TARGET"` до фіксу).
- Перезавантажений дашборд `localhost:3000` показав новий запис
  **"Каскадний скринінг / Без мішені · 18 серп., 19:49"** на першому
  місці стрічки; 3 старі записи лишились "UNKNOWN_TARGET" (очікувано —
  вже збережені рядки БД, дефолт не ретроактивний) — цикл замкнено на
  тому самому дашборді, де знахідку виявлено.

**Урок:** ретельний перегляд власної недавньої сесійної роботи (я сам
тестував КАСКАД-вкладку 09.08 без заповнення поля мішені) — джерело
знахідки не з переказу Lab Assistant, а з прямого спостереження за живим
дашбордом. Другий кейс поспіль (після J-10), коли одна й та сама
"дрібниця" (недомальований словник відображення) виявляється значно
ширшою, ніж перший погляд підказує — вартий повного grep по всіх
джерелах `operation=`, а не точкового патчу одного значення.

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

---

### ДОДАТОК до J-10 ✅ ПЕРЕВІРЕНО 18.08.2026 — L1-L5 (методологічні обмеження з того ж self-audit чату Lab Assistant)

**Контекст:** та сама сесія `769bd3de-4d85-4365-9012-4158434610f9` ("Перевір
спорідненість Gefitinib до EGFR і розрахуй ADMET", 18 turns), що дала
C1-C3 (J-10). Той самий чат окремо звів **5 методологічних обмежень
(L1-L5)** у чек-лист "задокументувати в Methods" — перевірено кожне через
реальний код (не з переказу агента), щоб підтвердити, чи це справжній
розрив розкриття, чи агент знову цитує вже наявне.

| # | Твердження агента | Перевірка | Висновок |
|---|---|---|---|
| L1 | `chemistry`→`vqe_compute`: HOMO-LUMO gap насичується для молекул ≥10 e⁻ | `api/routes/chemistry.py:329-338` — `homo_lumo_gap_molecule_sensitive`/`homo_lumo_gap_note` вже повертаються в кожній відповіді (фікс 12.08.2026) | ✅ вже розкрито |
| L2 | `chemistry`→`reaction_kinetics`: tunneling correction насичується | `engines/vita_engine.py:889-898` — `tunneling_correction_molecule_sensitive`/`tunneling_correction_note` вже повертаються (той самий фікс 12.08.2026, `ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md` sweep) | ✅ вже розкрито |
| L3 | `pharma_discovery_screen`: синтетична демонстрація, реальних SMILES немає | `data_source="synthetic_demonstration"` + `data_source_note` в кожній відповіді (сесія 01.08.2026, підтверджено повторно під час J-11) | ✅ вже розкрито |
| L4 | `chemistry`: жорстко зашиті 24 молекули/21 зв'язок/3 basis sets | `GET /chemistry/operations` (`api/routes/chemistry.py:391-414`) явно повертає `supported_molecules`/`supported_basis_sets` — каталог не прихований | ✅ вже розкрито |
| L5 | `aqoe_compute`: qubits 2-1023 (Rust), до 5B (WASM, повільніше) | Стандартна, задокументована три-рушійна модель (`docs/ARCHITECTURE.md`), `engine`-мітка в кожній відповіді | ✅ вже розкрито |

**Висновок:** усі 5 пунктів — так само, як C1/C2 в J-10 — виявились НЕ
розривами розкриття, а коректним цитуванням агентом уже наявних
honesty-fields, здебільшого з того самого системного sweep'у 12.08.2026.
Дій з коду не потрібно. Це закриває повний цикл self-audit чату
(C1-C3 + L1-L5) — усі 8 пунктів перевірено, 2 реальні (C3/SCOUT →
J-10, дашборд-UX → J-11) виправлено й живо підтверджено, 6 підтверджені
як вже коректно розкриті.

---

### FINDING J-12 ✅ ЗАСТОСОВАНО 19.08.2026 — Fibonacci Hypersphere Sector Pruning підключено з self-test у живий каскадний скринінг + виправлено naming-неузгодженість рушіїв

**Контекст:** партнер попросив дослідити чернову папку `D:\A.B.S.O.L.U.T.E\
13.04-20.04` (55 файлів, накопичені з першого дня спільної роботи, до цього
партнер працював у QODER) на предмет корисних, ще не використаних ідей для
медичної екосистеми. Знайдено дві реальні, вже реалізовані, але
недовикористані можливості (`фібоначі.md`, `ляпунова.txt`) і один
критичний-на-вигляд баг, що виявився вже виправленим (`Виявлені
неточності.txt`, 16.07.2026), плюс одну дрібну, досі актуальну
неузгодженість. Партнер дав добро: "Працюй з тим що вже знайшов" —
реалізовано перше з двох (Fibonacci pruning), друге (POT-сертифікат
збіжності для CardinalitySwapSolver) лишається відкритою можливістю.

**Знахідка 1 — Fibonacci Hypersphere Sector Pruning, реалізовано, недовикористано:**
`core/molecular_simulation_sentinel.py` (Paper #21, 733 рядки, 8 пробів
P1-P8) валідує кутовий 36-секторний прунінг дескрипторного простору
(P3 "Hypersphere Search Efficiency" ≥80% прунінгу, P4 "Cosine Similarity
Metric" — обмежена [-1,1], симетрична, self-similarity=1.0), але
підключений лише до health-check самоперевірки на синтетичних H₂/LiH —
жоден реальний список сполук цей алгоритм ніколи не проходив.

**Виправлення:**
- `core/topological_sector_pruning.py` (NEW) — витягнута геометрична
  інваріанта (cosine similarity на одиничній гіперсфері) з
  self-test-only коду сентінела, застосовна напряму до реальних
  compound-словників (`mw`/`logp`/`hbd`/`hba`/`tpsa`/`rot_bonds`).
  Min-max нормалізація перед проекцією (без неї MW домінував би над
  HBD у куті). `keep_top_pct` (не жорсткий поріг) гарантує непорожній
  вивід для будь-якого непорожнього входу.
- `api/routes/pharma_cascade.py` — новий Stage 0 `sector_prune`,
  доданий у `_STAGE_SCORERS` і `_DEFAULT_STAGE_CONFIGS` тим самим
  патерном, що й lipinski/admet/vqe (нуль нових API-концепцій).
  Каскад тепер 4-етапний.
- `api/routes/universal_cascade.py` — той самий Stage 0 доданий до 4
  медичних шаблонів (`pharma`/`antibiotic`/`antiviral`/`genomics`);
  `materials` (не медицина) свідомо не зачеплено.
- `medicine-portal/.../screen/page.tsx` — `CASCADE_STAGE_LABEL` +
  опис вкладки КАСКАД оновлено (той самий клас багу, що й J-11,
  запобігли цього разу заздалегідь).

**Живо перевірено (не лише unit-тести):**
- `docker compose build api web` + `up -d` — обидва healthy.
- Реальний `POST /api/v1/pharma/cascade-screen` (n_compounds=1,000,000,
  живий JWT+CSRF) — **14.5% → 49.66% → 13.89% → 30.0%** (sector_prune→
  lipinski→admet→vqe), фінальні кандидати впали з ~0.45% до 0.3% від
  precognition-семпла — Stage 0 реально відсікає ~85% ще до дорожчих
  етапів.
- `target_hit_pct` у 4 медичних шаблонах `universal_cascade.py`
  перераховано на основі цього живого виміру (було 3.0/2.5/2.8/4.5,
  стало 0.3/0.25/0.28/0.45 — задокументовано в коді, не вигадано).

**Тести:** `tests/unit/test_topological_sector_pruning.py` (NEW, 14
тестів) + `TestSectorPruneStageScorer` (4 нових у
`test_pharma_cascade.py`) + 6 існуючих тестів оновлено під новий
4-етапний дефолт (жорстко закодовані "3 stages"/"lipinski перший").
126/126 живо зелено.

**Знахідка 2 — критичний баг з тієї ж папки виявився вже виправленим:**
`Виявлені неточності.txt` (структурований аудит "ORACLE", 16.07.2026)
стверджував `core/native_extension/src/lib.rs::calculate_amplitude_precise()`
рахує 1/√N замість P=cos²(2εθ) для BigDecimal-режиму (N>5B). Живо
перевірено: баг виправлено (коментар `"CTO FIX (May 2026)"` прямо в
файлі, CA-3), і додатково загартовано 16.08.2026 (2 дні до цієї сесії)
проти реально спостереженого 4-годинного зависання. Дій не потрібно —
позитивна знахідка, не розрив.

**Знахідка 3 — та сама папка, дрібна, досі актуальна:**
`api/gateway.py`'s `/aqoe/info`'s `tier_labels` показував
`["L1_Rust_Native", "L2_WASM_SIMD128", "L3_BigDecimal", "L0_Python_Fallback"]`
— не збігалось із канонічними значеннями `kernel/types.py::EngineType`
(`rust_native`/`asymptotic_crossover`/`wasm_log_tensor`/
`wasm_unlimited_sovereign`). Косметично (display-only, не впливає на
маршрутизацію обчислень), але реально вводило в оману. Виправлено —
`tier_labels` тепер точно відповідає канонічному enum, Python fallback
винесено в окреме поле `fallback` (він backup для всіх 4 рушіїв, не
5-й тир). Живо перевірено через `GET /aqoe/info`.

**Не зроблено цього разу (відкрита можливість):** POT-фреймворк
формальної збіжності (`core/mathematical_certainty.py`, 51/51 тестів на
MaxCut/SetCover/SAT/GraphColoring, нуль підключень до pharma-домену) —
міг би дати `CardinalitySwapSolver`/`budget_hit_selector` формальний,
а не лише емпіричний, сертифікат збіжності. Більший обсяг роботи
(адаптація абстракцій "проектор"/"енергія" під відбір сполук), свідомо
відкладено, не забуто.

---

### FINDING J-13 ✅ ЗАСТОСОВАНО 19.08.2026 — POT-фреймворк (справжній, не `mathematical_certainty.py`) підключено до `CardinalitySwapSolver`/`budget_hit_selector`, формальний сертифікат C2 замість лише емпіричних тестів

**Контекст:** продовження J-12 — партнер: "POT-фреймворк для CardinalitySwapSolver — берись за нього". Перша спроба знайти "POT" помилково вказала на `core/mathematical_certainty.py` (8-Predicate QUBO-верифікатор, той самий "Projection Optimization Theory" автор, але ІНША API — жодного Π/ідемпотентності/Ляпунова). Справжній фреймворк (Π²=Π, `SolutionCertificate`, `HierarchyClimber`, точно той, що видно в `ляпунова.txt`) живе в `core/pot_axiomatic.py` + `core/pot_framework.py` — знайдено через `pot_verification_experiment.py`'s реальні імпорти, а не здогад.

**Що зроблено:**
- `core/pot_framework.py::build_cardinality_selection_pos(Q, n, k_select)` — новий доменний білдер, той самий патерн, що й `build_maxcut_pos`/`build_setcover_pos`/`build_graphcoloring_pos`. Π = greedy repair за діагональною вартістю (потрібен лише для повноти аксіоми A2 на всьому Ω — сам солвер туди ніколи не потрапляє, бо його пошук ніколи не покидає Ω_valid). L = вичерпний (без семплінгу, на відміну від продакшн `_greedy_polish`'s `_POLISH_OUT_SAMPLE_CAP=300`) best-improvement 2-swap.
- `core/cardinality_swap_solver.py::certify_cardinality_selection()` — публічна точка входу: будує POS, запускає `.iterate()`, повертає сертифікат.
- **Реальна знахідка під час перевірки, не з документації:** власна C3-евристика фреймворку (`_check_c3_conditions`, "grade B — experimental") занадто слабка для cardinality-домену — її тестові точки це переважно бітові фліпи, які для задачі "точно K обрано" майже завжди НЕДОПУСТИМІ (один флип ламає Σx=K), тож перевірка "жоден сусід не кращий" звіряється майже нізвідки. Живий тест підтвердив: фреймворк реально видав `C3_GLOBAL_OPTIMUM` на цій підставі. Це та сама категорія перебільшення, від якої я застерігав партнера цієї сесії (BBBV, "$5 чіп") — тому `certify_cardinality_selection()` явно обмежує клас до `C2_LOCAL_OPTIMUM`, ніколи не пропускає `C3` далі. Тест `test_never_claims_global_optimum` це фіксує.
- Підключено опційним прапорцем `certify` у `core/budget_hit_selector.py::select_budget_subset()` і далі в `POST /pharma/screen/select-budget` (`api/routes/pharma.py`, `BudgetSelectRequest.certify`/`BudgetSelectResponse.certificate`). Якщо сертифікація знаходить реальне покращення (вичерпний пошук, який продакшн семплінг міг пропустити) — використовується покращений розв'язок, а не відкидається.

**Живо перевірено (не лише unit-тести):**
- Прямий Python-виклик на випадковому QUBO (n=30, k=5): солвер дав energy=-27.38, сертифікація підтвердила C2, `improved=False` (уже локальний оптимум). На свідомо поганому старті (перші k індексів, ігноруючи Q) — вичерпний polish покращив з -7.61 до -30.86.
- `docker compose build api` + `up -d` — healthy.
- Реальний автентифікований `POST /api/v1/pharma/screen/select-budget` (живий JWT+CSRF, 12 сполук, k_select=4, `certify:true`) → `"certificate":{"certified":true,"convergence_class":"C2_LOCAL_OPTIMUM",...}` — жодного разу не `C3_GLOBAL_OPTIMUM`, підтверджено на реальному продакшн-виклику, не лише в тестах.

**Тести:** 310/310 живо зелено — `test_pot_framework.py` (+7 нових, `TestPOSystemCardinalitySelection`), `test_cardinality_swap_solver.py` (+5 нових, `TestCertifyCardinalitySelection`, включно з `test_never_claims_global_optimum`), `test_budget_hit_selector.py` (+4 нових, `TestCertifyOptIn`), `test_pharma.py` (+2 нових на API-рівні) + весь суміжний `pot_*`/`pemf_*` набір (154 тести) без регресій.

**Урок:** навіть власний, добре спроєктований формальний фреймворк може мати слабку евристику десь усередині (C3-апгрейд тут) — підключення нового домену до існуючого коду вимагає тієї ж перевірки "чи це насправді доведено, чи лише виглядає доведеним", яку я застосовував до тверджень партнера цієї сесії. Чесність — симетрична вимога, не лише до чужих тверджень.

---

### FINDING J-14 ✅ ЗАСТОСОВАНО 19.08.2026 — Ricci Flow (третя знахідка з 13.04-20.04) підключено до `pharma_cascade.py`; два реальні баги в самому модулі знайдено й виправлено до підключення

**Контекст:** партнер: "Підключи Ricci Flow до pharma_cascade.py" — третя (з трьох знайдених) реальна, вже реалізована, але ніде не підключена спроможність з чернової папки. `core/ricci_flow.py` (Chief Architect, 2026-05-06) спроєктований для згладжування енергетичного ландшафту **згортання білка** (сітка кутів φ/ψ), нуль API-підключень будь-де, включно з власним рідним доменом `/pharma/fold`.

**Живо перевірено перед підключенням (не з докстрінгів) — знайдено 2 реальні баги:**

1. **Стан ніколи не накопичується.** `RicciFlowSolver.evolve_step()` завжди читав `self.landscape.grid` — оригінальну, ніколи не оновлювану сітку. Цикл `solve()` просто повторював той самий перший крок раз у раз. Живий тест: `max|Ric|` абсолютно ІДЕНТИЧНИЙ на 30/100/300 ітераціях (`0.3708420970348487`, без жодної зміни).
2. **Оллів'є-Річчі кривина взагалі ніколи не читає реальні значення енергії.** `OllivierRicciCurvature.compute_ricci_curvature` використовує лише координати й форму сітки (`compute_local_measure`, `wasserstein_distance_approx` — обидва оперують координатами, не значеннями). На регулярній сітці це чиста топологічна константа. **Ця сама "патологія" вже задокументована в `монографія.txt`** ("Патологія інверсії знаку та її вирішення": Оллів'є-Річчі додатна всюди на регулярних сітках незалежно від структури ландшафту; рішення — дискретний лапласіан для еволюції, Оллів'є-Річчі лишити як діагностику для нерегулярних графів) — але код ніколи не отримав цього фіксу, задокументованого у власних записках партнера.

**Виправлення `core/ricci_flow.py`:**
- Додано `EnergyLandscape.discrete_laplacian()` — реальний дискретний лапласіан ΔE(x) = Σ_d[E(x+e_d)+E(x-e_d)-2E(x)], читає фактичні значення.
- `RicciFlowSolver` тепер акумулює стан через `self._current_grid`, еволюція керується лапласіаном (реальні значення), не Оллів'є-Річчі (топологія).
- `OllivierRicciCurvature` лишено без змін — модуль конструктора, не видалено.

**Живо перевірено після фіксу:** дельта тепер монотонно спадає (0.86→0.10 за 100 ітерацій), зменшення дисперсії накопичується прогресивно (3.5%→15%→26%→50%→80% на 1/5/10/30/100 ітераціях) замість застряглого нуля.

**Тестова знахідка:** існуючий `test_solver_reduces_variance` мав допуск `* 1.1` (дозволяв зростання дисперсії на 10% і все одно проходив) — саме тому оригінальний баг ніколи не ловився. Посилено до строгого `<=`, додано `test_multi_iteration_reduces_variance_more_than_single_step` (регресія саме на цей баг), `test_laplacian_zero_on_flat_landscape`, `test_laplacian_reads_updated_grid_not_original`.

**Підключення до `pharma_cascade.py`:** новий опційний прапорець `smooth_landscape` — біне `top_candidates` у сітку MW×LogP за `cascade_score`, застосовує Ricci Flow, повертає діагностику (`variance_reduction_pct`, `top_candidate_grid_cell_stable`, `winner_curvature_class`) — **ніколи не змінює сам відбір**, лише повідомляє, чи переможець сидить у справді стабільному регіональному оптимумі, чи є ізольованим шумовим піком.

**Ще одна знахідка під час написання тестів:** спершу класифікацію переможця (`winner_curvature_class`) робив через `OllivierRicciCurvature` "як діагностику" (саме так радить `монографія.txt`) — але порада стосується **нерегулярних** графів, а моя сітка MW×LogP регулярна. Той самий корінь бага (не читає реальні значення) відтворився й тут: регресійний тест з реальним, добре підкріпленим локальним оптимумом отримав `saddle_transition` замість `local_optimum`. Замінив на знак дискретного лапласіана (реальні значення) — тест одразу пройшов.

**Емпірична знахідка (не баг, властивість дизайну):** сам 4-етапний каскад тепер настільки селективний (сектор-прунінг + 3 етапи), що навіть 1М сполук дають лише 1-3 фінальних кандидати — нижче порогу `_LANDSCAPE_MIN_CANDIDATES=6`. Це коректна, безпечна поведінка (`None` замість вигаданого сигналу з надто малих даних), підтверджена живо, а не помилка. Повний шлях перевірено окремим викликом з м'якшими кастомними етапами (126 кандидатів) — `landscape_analysis` реально спрацював.

**Живо перевірено (не лише unit-тести):**
- `docker compose build api` + `up -d` — healthy.
- Реальний `POST /api/v1/pharma/cascade-screen` з `smooth_landscape:true` + м'якшими кастомними етапами (126 фінальних кандидатів) → `"landscape_analysis":{"iterations":1,"converged":true,"variance_reduction_pct":0.0,"winner_curvature_class":"flat_region",...}` — легітимний результат (ландшафт виявився вже рівним).

**Тести:** 152/152 живо зелено (`test_ricci_flow.py` — 30 тестів, +3 нових; `test_pharma_cascade.py` — 67 тестів, +9 нових включно з `TestAnalyzeLandscapeSmoothness`; `test_universal_cascade.py` без регресій).

**Урок (третій раз поспіль той самий):** усі три знахідки з `13.04-20.04` (Fibonacci pruning, POT-фреймворк, Ricci Flow) виявились реально реалізованими, але жодна не була підключена до pharma-домену — і у двох з трьох випадків (POT C3-евристика, тепер Ricci Flow двічі) підключення виявило реальні дефекти в самому "готовому" коді, які пройшли непоміченими саме тому, що ніхто ніколи не гнав їх на реальних даних поза власним, вузьким тестовим контуром модуля.

---

### FINDING J-15 ✅ ВИПРАВЛЕНО 19.08.2026 — `api/gateway.py` ніколи не викликав `logging.basicConfig()`; весь прикладний логінг (`api/`, `core/`) був невидимий у `docker logs`

**Контекст:** партнер: "Дослідження папки завершено, продовжуй іншим напрямком" — обрав самостійно вже раніше ідентифіковану, але не виправлену знахідку з сесії 242 ("окрема знахідка (НЕ виправлено)" в CLAUDE.md) і повторно згадану в сесії E3 ("scheduler'а logger.info() не долітає до docker logs — саме тому верифікація велась через Redis-лок, а не читання логів").

**Проблема:** `api/gateway.py` (головна точка входу застосунку) ніколи не викликав `logging.basicConfig()`. Кілька глибоких модулів (`core/ai_training_engine.py`, `core/molecular_screening_sentinel.py`, `core/o1_sentinel.py` та інші) самі викликають `basicConfig()` при імпорті — але `logging.basicConfig()` є no-op на кожен виклик після першого, тож який саме модуль "виграє" гонку конфігурації кореневого логера залежало від випадкового порядку імпортів, а не свідомого рішення.

**Живо підтверджено до фіксу:** `docker logs absolute-api` показував ВИКЛЮЧНО власні access-логи uvicorn (`INFO:     <ip> - "POST ... HTTP/1.1" 200 OK`) — жодного власного `logger.info/warning/error()` виклику з `api/` чи `core/`, попри те що вони реально виконувались (підтверджено власними `logger.info`/`logger.warning` викликами з `core/ricci_flow.py`, які щойно спрацювали під час тестування цієї ж сесії, і жодного разу не з'явились у логах).

**Виправлення:** `logging.basicConfig(level=INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s", force=True)` додано найпершим виконуваним рядком `api/gateway.py`, перед `load_dotenv()` і всіма іншими імпортами. `force=True` гарантує, що цей виклик виграє гонку, навіть якщо якийсь транзитивно імпортований модуль уже викликав власний `basicConfig()` раніше.

**Живо перевірено після фіксу:** `docker compose build api` + `up -d` — healthy. `docker logs absolute-api` тепер показує реальні прикладні рядки з міткою часу/рівнем/модулем:
```
2026-08-18 21:53:26,603 INFO [apscheduler.executors.default] Running job "check_low_balances..."
2026-08-18 21:53:31,398 INFO [core.math_invariant_sentinel] MIS Fingerprint: 864c4545cadf30d3...
2026-08-18 21:53:48,628 INFO [api.middleware.jwt_auth] JWT: revocation store backed by Redis
2026-08-18 21:53:49,485 INFO [core.ricci_flow] Starting Ricci flow: max_iter=100, tol=1e-06, λ=0.01
```
Включно з APScheduler'ом (E3, notification_scheduler.py) — вперше видимий у `docker logs`, раніше верифікований лише непрямо через Redis-лок.

**Тести:** 294/294 релевантних тестів (`test_pharma.py`, `test_pharma_cascade.py`, `test_billing_phase5.py`) без регресій; 8 провалів у `test_auth_endpoints.py` — попередньо існуючий, не пов'язаний `ModuleNotFoundError: No module named 'pyotp'` (відсутня залежність у venv).

**Вплив:** це наскрізне покращення спостережуваності всієї платформи, не одного ендпоінта — кожен `logger.warning()`/`logger.error()` діагностичний виклик, написаний за 242+ сесій (включно з усіма новими цієї сесії — Ricci Flow, POT, sector pruning), тепер реально потрапляє в `docker logs`, а не мовчки губиться.

---

### FINDING J-16 ✅ ВИПРАВЛЕНО 19.08.2026 — 13 файлів реальної завершеної роботи (04–16.08.2026) ніколи не були закомічені; окремо `merge_003_consolidate_heads.py` був відсутній у git взагалі

**Контекст:** партнер: "Продовжуй іншим напрямком". Замість нової роботи — перевірив `git status` на предмет застарілого/забутого WIP перед тим, як обирати напрямок, і знайшов ~600+ рядків реальних, змістовних діфів у pharma/lab-assistant/AQUA-файлах, датованих 2026-08-04..2026-08-15 (той самий стиль коментарів і аудит-крос-референсів, що й уся ця сесія) — ніколи не закомічені, ризик втрати при будь-якому `git clean`/reset.

**Знайдено й перевірено як реальна, завершена робота (не chatGPT-галюцинація, не сторонній WIP):**
- `pharma_chem.py`/`pharma_chem_validate.py`: `certify` поле існувало на request-моделях роками, але ніколи не читалось — EU AI Act сертифікація мовчки нічого не робила; + новий публічний `GET /pharma-chem/validate/badge` (Live Accuracy badge, без авторизації, кешований).
- `pharma_library.py`: пошук сполук ділив один lowercase `:search` параметр між `name`/`smiles` — на Postgres (не SQLite, де це маскувалось) SMILES-пошук типу `"CCO"` мовчки не знаходив нічого, бо реальні SMILES регістрочутливі.
- `compliance.py`: викликав старий `_check_domain_license` замість `_check_domain_license_or_credit` — той самий клас бага, вже виправлений в іншому місці цієї сесії (commit b514cbc), просто не тут.
- `compliance_versioning.py`: **живо підтверджено** (окремим imports-тестом) — dataclass з полем без дефолту ПІСЛЯ поля з дефолтом справді кидав `TypeError` при імпорті модуля. Модуль виявився ніде не підключеним (`grep` — 0 імпортів в `api/`), тобто мертвий, але зламаний код, не production-інцидент.
- `lab_assistant.py`: durable Postgres chat-history (`lab_chat_sessions` таблиця) — сесії раніше жили лише в пам'яті + Redis TTL 24г, губились при кожному рестарті контейнера (6+ разів цієї сесії). Нові `PUT .../complete`, `GET /lab/sessions`.
- `benchmark.py`: новий `GET /benchmark/attestation` — reproducibility-receipt-підписана, live-перерахована перевірка продуктивності (вже запропонована в `ENGINE_PERFORMANCE_COMPETITIVE_2026.md`, ніколи не збудована).
- `engine_settings.py`/`publication_pack.py`: застарілі throughput-цифри (363M/2.2M) замінено на реальні заміряні (1.35B/150M, сесія 222).
- `core/aqinn_transformer.py`: gradient-safety фікс (`.detach()` перед записом у eviction-буфер) — емпірично підтверджено, що in-place slice assignment НЕ детачить тензор автоматично.
- `core/grover_attention.py`/`nano_aqua_model.py`: `set_n_qubits()`/`pull_theta_toward()` для curriculum-контролера + виправлений дефолт `n_qubits=4` (був успадкований degenerate `64`).
- `core/plateau_n_annealing_curriculum.py` (новий): state-machine контролер за пропозицією партнера, включно з `AdaptivePullScheduler` (реагує на реально заміряний loss-шок, а не на вгадану формулу).
- `core/aqua_toxicity_predictor.py`: `predict_with_explanation()` — реальна per-token увага з моделі, чесно розмежована від формальної causal-атрибуції (SHAP/IG).
- `core/nano_aqua_model_critique_experiment.py` (новий): ІЗОЛЬОВАНА копія для тестування критики (docs/reports/КРИТИКА/зміни.md) — production `nano_aqua_model.py` (сигнатурна формула) не торкається.

**Окрема, серйозніша знахідка під час коміту:** `alembic/versions/merge_003_consolidate_heads.py` — файл, від якого залежить (`down_revision`) новий `lab_chat_sessions_001`, сам ІСНУВАВ ЛИШЕ НА ДИСКУ, ніколи не був у git (`git show HEAD:...` → `fatal: path exists on disk, but not in 'HEAD'`). Будь-який свіжий checkout/CI/redeploy отримав би зламаний ланцюжок ревізій Alembic. Додатково `lab_chat_sessions_001` сам створював ДРУГИЙ head поряд із вже закомiченим `notification_alerts_001` (`alembic heads` → 2 heads) — той самий рецидивний клас бага, вже виправлений тричі раніше (merge_001/002/003). Виправлено: `merge_003_consolidate_heads.py` закомічено; новий `merge_004_consolidate_heads.py` консолідує `lab_chat_sessions_001`+`notification_alerts_001`.

**Перевірено:** 805/805 релевантних тестів зелено (повний sweep усіх торкнутих файлів + тестів). `alembic heads` → один head (`merge_004_consolidate_heads`) до й після кожного коміту. `compliance_versioning.py`'s TypeError відтворено окремим ізольованим import-тестом до фіксу, підтверджено зникнення після.

**Закомічено 6 логічними групами:** `7b0aba2` (pharma_chem/library), `96db30a` (lab-assistant durable history — частина 1), `b2220eb` (compliance), `95da7f5` (benchmark/engine_settings/publication_pack), `3900def` (AQUA curriculum), `efad55f` (merge_003 fix).

**Урок:** "продовжуй іншим напрямком" не завжди означає нову роботу — інколи найцінніша дія це `git status` перед тим, як щось нове писати.

**Знайдено при перевірці:** `96db30a` закомітив `lab_assistant.py`, який імпортує 5 функцій (`get_session_from_pg` тощо) з `api/utils/lab_agent.py` — а сам `lab_agent.py` (374 рядки того ж блоку роботи: session-lock проти реальної race-умови, ті самі функції, OpenRouter-провайдер) лишався незакомiченим. **HEAD був реально зламаний** (ImportError при старті) між `96db30a` і виправленням. Виправлено commit `8d0c792` (+ `llm_providers.py`, `credit_manager.py`'s `FOR UPDATE NOWAIT`→`FOR UPDATE` фікс, `scanner.py`).

**Живо передеплоєно й перевірено (rebuild `absolute-api` + `up -d` + healthy):**
- `POST /compliance/article9/assess` — credit-gated перевірка реально проходить, `checks_passed: 13/13`.
- `POST /pharma-chem/lookup {"certify":true}` — раніше мертвий прапорець тепер реально видає `eu_ai_act_cert` з `immutable_hash`.
- `GET /pharma-chem/validate/badge` — новий публічний endpoint, `verdict/overall_score/n_molecules` реальні, кешовано.
- **SMILES case-bug — підтверджено прямим SQL на реальних 32092 рядках `compound_library`:** старий баговий запит (`smiles LIKE LOWER(...)`) знаходив 1221 збіг на `"Cl"`, новий (виправлений) — 3695. Найпереконливіший доказ реальності бага з усієї сесії.
- `GET /benchmark/attestation` — реальний hash-підписаний attestation, 3 двигуни (`tier_1_rust_native`/`tier_2_wasm_log_tensor`/`tier_3_wasm_unlimited`).
- `lab_assistant`: повний цикл `POST /lab/session/start` → `/ask` (реальний BYOK LLM-виклик, tool `pharma_lookup` знайшов Gefitinib через PubChem) → `PUT .../complete` → `GET /lab/sessions` підтвердив `status: "completed"` реально записаний у Postgres. `/lab/sessions` також показав 4 вже існуючі durable-сесії з попередніх днів (включно з відомим Gefitinib/EGFR self-audit чатом) — підтверджує, що durable-персистентність реально відпрацьовувала й раніше.
- `AQUAToxicityPredictor.predict_with_explanation()` (усередині контейнера, `docker exec`) — реальні per-token attention weights для аспірину, 21 токен, узгоджено з реальними Tox21-передбаченнями.

**Знайдено й закомічено окремо (commit `ef6fcad`):** фронтенд-половина тієї ж роботи — `medicine-portal/app/(dashboard)/assistant/page.tsx` (628 рядків: markdown-рендеринг замість сирого `<pre>`, "Ваші чати" дашборд на `/lab/sessions`, resume старого чату, complete/delete розділені, Enter-to-send) + `package.json`/`package-lock.json` (нові `react-markdown`/`remark-gfm`). Окремо, серйозніше: `medicine-portal/Dockerfile` + `.dockerignore` — файли, які РЕАЛЬНО збирають живий контейнер `absolute-web` (публічний сайт на :3000), самі ніколи не були в git (той самий патерн, що й `merge_003_consolidate_heads.py`). `docker compose build web` пройшов повністю з кешу — підтверджено, що вже запущений 4-годинний контейнер уже обслуговує саме цей код; live-перевірено через `docker exec absolute-web grep` по `.next/static/chunks/*.js` — `react-markdown`/`remark-gfm`/`"Ваші чати"`/`lab/sessions` реально присутні в задеплоєному бандлі.

---

### FINDING J-17 ✅ ВИПРАВЛЕНО 19.08.2026 — `TestCircuitBreakerMemoryLeak` падав; застарілий тест, не продакшн-баг

**Контекст:** побіжна знахідка під час фіксу шляхів `E:\`→`D:\` (J-16), задокументована як відкрита, не виправлена одразу. Партнер: "Продовжуй іншим напрямком" — обрано самостійно закрити саме цю відкриту знахідку, а не почати нову.

**Дослідження показало: НЕ баг у продакшн-коді.** `EngineCircuitBreaker` (`api/routes/_engine_shared.py`) — навмисний 3-станий breaker (`CLOSED → OPEN → HALF_OPEN → CLOSED`, згідно з власним докстрінгом класу). `test_boundedlist_cleared_not_replaced`/`test_boundedlist_retains_bounded_behavior` (`tests/test_critical_fixes.py`) написані під СТАРІШИЙ 2-станий дизайн: припускали, що сплив cooldown сам по собі одразу закриває circuit і очищує `failure_timestamps`. Реальна поведінка: `is_open()` після спливу cooldown переводить у `HALF_OPEN` і повертає `False` — але `failure_timestamps` навмисно НЕ очищується, доки `half_open_max_probes` (за замовчуванням 2) реальних викликів `record_success()` не підтвердять справжнє відновлення двигуна. Очищення одразу на спливі cooldown (те, що очікував тест) було б реальним ризиком — транзиентне "відновлення-і-негайний-повторний-збій" мовчки забуло б попередню історію збоїв. Другий тест додатково мав захардкоджений `max_expected=10`, тоді як реальний конструктор — `BoundedList(max_size=1000)`.

**Виправлення:** тести переписано під реальну, перевірену читанням `_engine_shared.py` поведінку (HALF_OPEN не очищує, `record_success()`×`half_open_max_probes` очищує; реальний `max_size` через `cb.failure_timestamps.max_size`, не хардкод). Жодних змін у продакшн-коді — сам breaker уже працював коректно.

**Перевірено:** 11/11 тестів `tests/test_critical_fixes.py` зелено (2 pre-existing skip, не пов'язані).

---

### FINDING J-18 ✅ СПРОСТОВАНО ЕМПІРИЧНО 19.08.2026 — AQUA-Hologram суперечність (n_qubits=32 vs "decorative growth"), реальний тренувальний прогін

**Контекст:** партнер: "Візьмись за AQUA-Hologram суперечність, запусти реальний тренувальний прогін" — під час систематичного огляду `13.04-20.04/` знайдено пряму суперечність між чернеткою `навчання/Парадигма навчання ші 2.txt` ("на Tox21 NR-AR розрив зникає повністю при n_qubits=32, AQUA-RMS перевершує Softmax на +0.19%") і вже закомiченим коментарем у `core/nano_aqua_model.py` ("n_qubits>15-20 — приріст декоративний, дискримінація губиться").

**Метод:** реальний головний-до-головного тренувальний прогін через уже наявну інфраструктуру `benchmarks/tox21_aqua_benchmark.py` — справжні 7831 молекул Tox21 (MoleculeNet), 12 бінарних задач, character-level SMILES-токенізація, ідентична baseline+AQUA конфігурація (d_model=128, n_heads=4, n_layers=2, d_ff=512, epochs=10, той самий seed для baseline), три незалежні прогони при n_qubits=4/16/32. CPU-only (без GPU на цій машині) — ~93с/епоху, ~31хв на прогін, ~93хв на всі три послідовно. Запущено повністю відв'язано від інструмента (`nohup`+`disown`+`PYTHONUNBUFFERED=1`) після того, як перша спроба (backgrounded через сам інструмент) була вбита власним 10-хвилинним лімітом інструмента без жодного результату.

**Результат (реальні числа, не оцінка):**

| n_qubits | NR-AR Softmax | NR-AR AQUA | Δ NR-AR | Macro AUC Δ |
|---|---|---|---|---|
| 4 | 0.7949 | 0.7834 | -0.0115 (-1.4%) | -0.0762 (-9.6%) |
| 16 | 0.7949 | 0.7837 | -0.0112 (-1.4%) | -0.0765 (-9.6%) |
| 32 | 0.7949 | **0.7837** | **-0.0112 (-1.4%)** | **-0.0765 (-9.6%)** |

n_qubits=16 і n_qubits=32 дали побайтово ідентичні AQUA-результати — модель повністю насичується вже на n_qubits=16, нуль подальшої зміни при подвоєнні до 32. Це прямо підтверджує вже закомічений висновок `nano_aqua_model.py`. Чернетка стверджувала протилежне (розрив зникає, AQUA перевершує Softmax) — на реальних даних AQUA на n_qubits=32 усе ще на -1.4% гірша по NR-AR і на -9.6% гірша по macro AUC, жодного закриття розриву. Конкретні цифри чернетки (0.8111/0.8057) не підтверджені жодним реальним артефактом у репозиторії — `aqua_hologram_v2/results/` не містить жодного Tox21-заміру, лише загальний LM-бенчмарк (де hyperbolic-варіант теж не кращий за baseline, див. J-16 tracker).

**Висновок:** чернетка містила недостовірні (найімовірніше — згенеровані LLM, ніколи не перевірені реальним запуском) числа. Дій із застосування AQUA-Hologram чи збільшення `n_qubits` до 32 у продакшн-коді НЕ вживається — реальні дані не підтримують цю зміну. `core/nano_aqua_model.py`'s дефолт `n_qubits=4` лишається обґрунтованим.

**Процесний урок:** перша спроба запуску (три паралельні `run_in_background` виклики з `timeout=600000`) втратила ~1.5 год реального CPU-часу без жодного результату — сам параметр `timeout` вбиває процес навіть у фоновому режимі; для дійсно довгих завдань потрібен `nohup ... & disown`, а не покладання на backgrounding самого інструмента.

---

### FINDING J-19 ✅ ВІДНОВЛЕНО Й ЖИВО ПЕРЕВІРЕНО 19.08.2026 — Rust-ядро: 3 вже зааудитовані (A-09/A-10/A-11) баги ніколи не були закомічені

**Контекст:** партнер: "так" (взятись за Rust-ядро). Ще під час фіксу шляхів `E:\`→`D:\` (J-16) виявлено 3 незакомічені файли в "замороженому" ядрі (`core/native_extension/src/lib.rs`, `core/omega_core_src/src/lib.rs`, `core/omega_core_src/benches/simd_bench.rs`), свідомо не зачеплені тоді без окремого рішення. Повторний перегляд показав: діфи датовані 16.08.2026 й ТОЧНО відповідають findings A-09/A-10/A-11 з `audit/PROGRESS.md`, які вже позначені ✅ у Групі A ще з ранішої сесії — той самий патерн "зааудитовано як виправлено, але не закомічено", що й J-16.

**Три реальні фікси, відновлені:**
1. **A-11 🔴 CRITICAL:** `calculate_amplitude_precise()` не мав certainty-regime shortcut (N>1023 → P=1.0), який є всюди в решті кодової бази. Для мільярдних N (задокументований діапазон "Unlimited Sovereign") функція рахувала `2^N` як ТОЧНЕ BigInt (сотні мільйонів–мільярди десяткових цифр) і робила на ньому Newton's-method BigDecimal sqrt. Живо-пережитий баг: один виклик N=5×10⁹ рахував 4+ години без завершення під час рутинного прогону тестів.
2. **A-09/A-10:** видалено `fast_asin()` (minimax-поліном із ~1.7e-4 похибкою проти WASM-точного `libm::asin` — реальна крос-двигунна розбіжність, не прийнятний компроміс; + без domain guard екстраполював поза межами в сфабриковане скінченне сміття замість NaN). Замінено на `libm::asin(libm::sqrt(r))` — той самий підхід, що вже в WASM.
3. `omega_core_src/src/lib.rs`: `#[cfg(debug-process-buffer)]` (невалідний cfg-синтаксис, мовчки завжди false, попри реальний Cargo-feature з тією ж назвою — підтверджено мертвий код) → `#[cfg(feature = "debug-process-buffer")]`. Прибрано дубльовану SIMD log2-реалізацію (замінену на спільну `aqoe_math`). `benches/simd_bench.rs`: зайва дужка, що ламала компіляцію бенчмарку взагалі.

**Знахідка щодо середовища:** `docs/ENVIRONMENT.md` застаріла — MinGW/LLVM більше не встановлені на машині; натомість тепер є MSVC Build Tools 2022 (встановлено 22.07.2026, після написання того документа). Обидві збірки (WASM через `wasm32-unknown-unknown`, native extension через `maturin --target x86_64-pc-windows-msvc`) пройшли чисто без MinGW взагалі. Документацію оновлено.

**Живо перевірено:**
- `py_calculate_amplitude_precise(5_000_000_000, 15)` → `1.000000000000000` за 0.0с (було: 4+ год зависання).
- `core/omega_core.wasm` (git-tracked) виявився ПОБАЙТОВО ІДЕНТИЧНИМ свіжій збірці з цього самого джерела — бінарник із фіксом уже був живий і задеплоєний, лише джерело не закомічено.
- Повний тест-сьют після перебудови: 10604 passed, 170 failed, 1 xfailed — усі 170 провалів це вже задокументований непов'язаний бэклог (J-09 baseline "168 failed", +2 нових тести цієї сесії); 0 перетинів із wasm/native/amplitude/omega/asin/precise/grover_approx.

**Закомічено:** `84aadbf` (джерело), `docs/ENVIRONMENT.md` оновлено окремим комітом. `.pyd` у `.gitignore` — не комітиться, лише перебудований і задеплоєний локально.
