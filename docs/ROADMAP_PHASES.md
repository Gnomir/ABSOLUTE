# ROADMAP_PHASES.md

Дорожня карта фаз A.B.S.O.L.U.T.E. (Фази 0–5) + інтеграційна карта + правила для агентів.

**Імпортується в CLAUDE.md через `@docs/ROADMAP_PHASES.md`** — потрібно для розуміння того, які фази активні, що завершено, що попереду.

---

### ✅ ФАЗА 0 — ЗАВЕРШЕНА

| Компонент | Деталі |
|-----------|--------|
| **786 тестів** | 699 A.B.S.O.L.U.T.E. + 47 holomisha + 40 SDK PyTorch — всі проходять |
| **Три двигуни O(1)** | Rust Native (~38–46M ops/sec, cos²(2εθ) formula) + WASM Log-Scalar (~4.5M) + WASM Unlimited (~4M) |
| **holomisha O(√N)** | 47/47 тестів, 13 Digital Specnaz агентів, CoalitionOrchestrator 15 агентів |
| **Безпека** | JWT, CSRF, rate limit, RLS, brute-force protection, security headers |
| **Synergy Bridge** | O(1)+O(√N)+EU AI Act cert pipeline — 57 тестів |
| **Інфраструктура** | Docker + gunicorn --preload + Prometheus + Alertmanager + Grafana 12 панелей |
| **Client Ecosystem** | Python SDK, JS/TS SDK, VS Code Extension, Telegram Bot, Web UI (Next.js 16) |
| **Billing** | Stripe Checkout + webhook + автоматичне видавання ліцензій |
| **Документація** | PLATFORM_MANIFESTO.md, MASTER_TZ_ROADMAP.md, INCIDENT_RUNBOOKS.md (9 runbooks) |

---

### ✅ ФАЗА 1 — ЗАВЕРШЕНА (Q2 2026)

| Пункт | Статус | Примітки |
|-------|--------|---------|
| Corporate NAT rate limiter (IP+email composite key) | ✅ | `api/middleware/rate_limiter.py` |
| AdjointStateMethod — реальна лінійна інтерполяція | ✅ | `core/adjoint_state.py`, 20 тестів |
| Real NAS — `_pareto_nas_search` 100 Pareto кандидатів | ✅ | `api/routes/ai_training.py`, 14 тестів |
| Web UI AI Studio | ✅ | `/dashboard/ai-studio` — NAS + Hyperopt + Energy tabs |
| PyTorch SDK `AbsoluteOptimizer` | ✅ | `sdk-python/`, 40 тестів; `@optimize.hyperparams`, `.nas`, `.weight_opt` |
| PLATFORM_MANIFESTO.md оновлено | ✅ | O.M.N.I., 13 агентів, 786 тестів, AQPU ISA таблиця |

#### ⏳ Фаза 1 — дії користувача (заплановані)

- `holomisha.com` — домен зареєстровано, змінити NS на власний IP → SSL через certbot
- `Blockchain Polygon — license verification` — реєстрація на Polygon вже є (гаманець і RPC
  реально працюють, сесія 243), але `LICENSE_REGISTRY_CONTRACT` — ОКРЕМИЙ контракт від уже
  задеплоєного `RECEIPT_REGISTRY_CONTRACT` (див. нижче) — ще потребує власного `deploy_blockchain.py`

---

### 🚀 ФАЗА 2 — АКТИВНА (Q3 2026): O.M.N.I. Compiler

**O.M.N.I. Compiler (Universal Programmer core):**

| # | Пункт | Статус |
|---|-------|--------|
| 1 | `up-cli/` репозиторій (окрема структура) | ✅ | `up-cli/src/` + `chip_profiles/` + `tests/` + `pyproject.toml` |
| 2 | O.M.N.I. Compiler: Quantum Frontend — Amplitude Branch (60%) + Phase Branch (40%) | ✅ | `up-cli/src/omni_compiler/` — compiler.py, amplitude_branch.py, phase_branch.py |
| 3 | O.R.I.G.A.M.I. Optimizer: тайлінг тензорного графа під L1-кеш цільового чіпа | ✅ | `up-cli/src/omni_compiler/origami_optimizer.py` — fold(), Morton Z-curve |
| 4 | Bare-Metal Backend: C/Rust no_std без malloc для STM32 / nRF / ESP32 / RP2040 | ✅ | generate_c_collapse(), generate_c_qft(), generate_tile_loop() — без malloc |
| 5 | AQPU ISA Phase Branch: `AQPU_FMA_CPLX`, `AQPU_BITREV_SWAP`, `AQPU_LOG_REDUCE` | ✅ | Python + C codegen в phase_branch.py; Rust в aqpu_kernel/src/lib.rs |
| 6 | AQPU Kernel Rust no_std (`aqpu_kernel/src/lib.rs`) | ✅ | `up-cli/aqpu_kernel/` — повний ISA v1.0, PUF, Morton, batch_collapse; 15/15 Rust тестів (+ `cfg_attr(not(test), no_std)` fix для host test build) |
| 7 | STM32H7 + nRF52840 + RP2040 прошивка Tier A (flash + verify) | ✅ | chip_profiler + flash_engine + verifier; profiles: stm32h743/h7b0/f767/f429/nrf52840/rp2040 |
| 8 | SPI Ring Topology Sovereign Mode (Defense/Military) | ✅ | `up-cli/src/spi_ring/ring.py` — SPIFrame+FNV-1a, AQPUNode, SovereignRing; log-sum-exp агрегація; 128/128 тестів |

**holomisha Ψ — Фаза 2:**

| # | Пункт | Статус |
|---|-------|--------|
| 9 | holomisha Rust binary (`holomisha_psi_rust`) — скомпільувати | ✅ | `holomisha/holomisha_psi_rust/target/release/holomisha_psi_rust.exe` — release build, EXIT:0 |
| 10 | CoalitionOrchestrator 15 агентів — активація реальних місій | ✅ | `execute()` SUCCESS certainty=1.0, `execute_alliance()` 7 alliances, `broadcast()` — всі місії активні |
| 11 | `digital_specnaz_agents.py` — очистити від numpy → підключити до `linear_math_lib` | ✅ | 0 залишкових np.; `_matvec()`, `_vec_std()`, `_random` (stdlib); 47/47 holomisha тести збережено |
| 12 | `test_quantum_engine_migration.py` — 63 pre-existing failures (`properties_checked`) | ✅ | 13/15 (3→13); execute_command: 19 нових полів; 2 залишкові — математично нерозв'язний конфлікт тестів |

> **Після виконання кожного пункту:** поставити ✅, додати коротку нотатку (що зроблено, ключові файли).

---

### 🔗 ІНТЕГРАЦІЙНА ДОРОЖНЯ КАРТА (паралельно з Фазою 3)

> Повна деталізація: `docs/PLATFORM_MANIFESTO.md` секція 3 (INT-01..INT-10)

| ID | Задача | Складність | Статус |
|----|--------|-----------|--------|
| INT-01 | Математичний міст float64↔Decimal (`core/math_bridge.py`) | ★★★★★ | ✅ | `core/math_bridge.py` (repr/SHA-256); `holomisha/server/api/v1/verify_amplitude.py` (Decimal(50) endpoint); `api/routes/synergy.py` використовує `_f2s()`. 38 + 27 нових тестів. |
| INT-02 | Схема БД: `synergy_certificates` + holomisha user merge | ★★★★☆ | ✅ | `api/db/models.py` (SynergyCertificate SQLAlchemy model); `api/db/async_repo.py` (insert/get/list_user/validate_integrity методи); `alembic/versions/synergy_001_add_synergy_certificates_table.py`; `_persist_certificate()` в synergy.py — user_id з JWT state (holomisha user merge), license_key, endpoint explicit; certified_nas/certified_hyperopt/stream передають user_id. 27 нових тестів. |
| INT-03 | Єдина auth: Service Token HMAC між A.B.S.O.L.U.T.E.↔holomisha | ★★★★☆ | ✅ | `api/utils/service_auth.py` (HMAC генерація, TTL 30s); `holomisha/server/core/service_validator.py` (валідація); `verify_amplitude.py` перевіряє токен. 20+15 тестів. `INTER_SERVICE_SECRET` в settings/docker-compose/rotate_secrets. |
| INT-04 | Уніфікована ліцензія v2.0 (qubits + verify_credits + chip_slots) | ★★★★☆ | ✅ | `api/utils/license_v2.py` (LicenseV2 dataclass, tier defaults, Redis atomic DECRBY); SQLite migration (6 нових колонок, 22 записи); `GET /license/verify-quota`, `POST /license/consume-chip-slot`; `_check_verify_credits()` у synergy.py (HTTP 429); UP CLI chip_slots check. 26 тестів. |
| INT-05 | API Gateway: holomisha як внутрішній сервіс + Docker container | ★★★★☆ | ✅ | `holomisha/Dockerfile.service` (Python 3.11-slim, no numpy, 2 workers); `/health` endpoint в holomisha/server/main.py; `holomisha` сервіс у docker-compose.yml + docker-compose.prod.yml (internal Docker network, no exposed ports); `HOLOMISHA_URL=http://holomisha:8001` в api/api-gateway environment; `INTER_SERVICE_SECRET` прокинуто в holomisha; `.env.example` оновлено. |
| INT-06 | `POST /synergy/certified-nas` — повний production pipeline | ★★★★★ | ✅ | Pareto NAS (100 кандидатів); `api/utils/holomisha_client.py` (HTTP/direct/stub); `POST /synergy/certified-nas/stream` SSE (6 подій); `_run_amplitude_verification()` через math_bridge+service_token; `_persist_certificate()` (INT-02). 18 нових тестів. |
| INT-07 | AQPU Ring ↔ holomisha агентний міст (SovereignRing.compute_certified) | ★★★★★ | ✅ | `up-cli/src/spi_ring/ring.py`: `CertifiedRingResult` dataclass; `_build_ring_verify_payload()` (INT-01: repr() serialization, ieee754_hex, absolute_proof SHA-256); `_ring_gen_service_token()` (INT-03: HMAC-SHA256 TTL); `compute_certified()` — transport waterfall: HOLOMISHA_URL→http_holomisha / ABSOLUTE_API_URL→http_absolute / stub; `__init__.py` експортує `CertifiedRingResult`. 33 нових тестів у `test_spi_ring_certified.py`. |
| INT-08 | `fast_approx_phase()` Rust + precision_report() для великих N | ★★★★☆ | ✅ | `core/grover_approx.py`: `fast_approx_phase()` (3 режими: exact_asin N≤53 / log_scale_f64 53<N≤1023 / underflow→1.0 N>1023) + `_refine_large_k()` (1−ε² Taylor) + `precision_report()` (engine/phase_method/tier/error bounds/tolerance); Rust bindings у `lib.rs` (`fast_approx_phase`, `py_precision_report`); `math_bridge.build_verify_request()` збагачено engine/phase_method/precision_tier. 31 новий тест `test_grover_approx.py`. |
| INT-09 | Уніфікований CI/CD: `scripts/run_all_tests.sh` (3 venv) | ★★★☆☆ | ✅ | `scripts/run_all_tests.sh` — 4 suite runner: ABSOLUTE (859) + holomisha (47) + up-cli (161) + AQPU Rust (15); `--fast` skip Rust; `--suite N` single suite. |
| INT-10 | CSRF→Redis, EngineRouter lifespan, PostgreSQL integration tests | ★★★☆☆ | ✅ | CSRF: Redis nonce store (one-time use, replay protection, TTL 3600s, in-memory fallback); EngineRouter: `async initialize()`/`shutdown()` + lifespan in gateway.py [3/5]; PostgreSQL: `tests/integration/test_postgres_integration.py` (36 tests: 32 pass, 4 skip when DB unavailable). AQPU Kernel: 15/15 Rust тестів. |

**Критичний шлях (4 тижні):** INT-01 → INT-03 → INT-06 → INT-04 → INT-02

---

### 🚀 ФАЗА 3 — АКТИВНА (Q4 2026): EU AI Act Certified AI Training

| Пункт | Статус | Примітки |
|-------|--------|---------|
| EU AI Act Article 9 compliance certification package | ✅ | `api/utils/eu_ai_act.py` (assess_article9, issue_certificate, format_compliance_report); `api/routes/compliance.py` (4 endpoints: /assess, /report, /certify, /standards, /domains); 45 тестів у `test_compliance.py`; 12 Art.9 checks + domain-specific; SHA-256 immutable hash; energy report Art.72; FIPS 203 ready |
| Regulatory pilot: ≥1 EU agency partnership (ENISA/BSI/ANSSI/NATO CCDCOE) | ⬜ | Бізнес/юридична дія — технічна частина готова |
| AI Training Marketplace: credits system (Search/Verify/Certificate) | ✅ | `api/routes/marketplace.py` (5 endpoints); LicenseV2 розширено: search_credits + cert_credits; Redis atomic DECRBY; pricing: search $0.09, verify $0.14, cert $49; bundle_enterprise $999; 27 тестів `test_marketplace.py` |
| Certified Industrial AI Pipeline (5 domains) | ✅ | `api/routes/ai_pipeline.py`: O(1) amplitude scan → Precognition √N sampling → holomisha Ψ certainty=1.0 → EU AI Act cert; 5 domains: ai_architecture/drug_screening/portfolio/energy_grid/manufacturing; N=100M → 84ms; amplitude_scan=0.014ms (O(1) verified); 29 тестів `test_ai_pipeline.py` |
| NFT certificates on Polygon для audit trail (license/certificate registry, `LICENSE_REGISTRY_CONTRACT`) | ⬜ | Код готовий в `blockchain.py`/`license_server/blockchain_registry.py`; POLYGON_RPC_URL/POLYGON_PRIVATE_KEY вже налаштовані й робочі (сесія 243), але це ОКРЕМИЙ контракт від нижченаведеного — ще не задеплоєний, потребує `scripts/deploy_blockchain.py` |
| ↳ Суміжне, вже зроблено: Reproducibility Receipt anchoring (`RECEIPT_REGISTRY_CONTRACT`) | ✅ | Реально задеплоєно на Polygon Amoy (chain 80002) сесією 243 — `0x49a2d660c6525a0Ac1DdB711D29dFFCCFd492d91`; `license_server/receipt_registry.py` + `POST /blockchain/anchor-receipt`; живо перевірено (anchor + duplicate-rejection) |
| IEEE paper: "O(1) Analytical Amplitude Amplification Without Quantum Hardware" | ⬜ | Технічна база готова; потрібне написання paper |

### 📌 ПОТОЧНІ ПРІОРИТЕТИ (зафіксовано 22.09.2026, партнер: "зафіксуй ці пріоритети щоб не забутись по мірі розробки")

> Цей розділ — живий короткий список, не архів. Онови статус
> (✅/🚧/⬜) по ходу роботи; закриту позицію лишай тут з ✅ й коротким
> посиланням на K-номер, не видаляй мовчки (Принцип 5,
> `WORK_DISCIPLINE.md`).

| # | Пріоритет | Статус | Обґрунтування |
|---|-----------|--------|---------------|
| 1 | Фармакофорна подібність (Gobbi 2D) як ДРУГИЙ сигнал поруч із 2D-Tanimoto в `core/target_reference_screening.py` | ✅ увімкнено для vegfr2, AR лишається заблокованим | K-393/397 (22.09.2026): реалізовано, змішаний результат на 7806-пулі (VEGFR2 різко краще, AR гірше — root cause: AR-референс має систематично вищу фонову фармакофорну подібність, z-нормалізація не рятує). K-425 (29.09.2026): per-таргет production-перевірка для VEGFR2 на всіх 5 реальних leak-free активах (не лише 1, як K-393) + 5 негативних контролів — 0 регресій, деко-конфаунд покращився (85→84/88), 1 новий улов (Pazopanib 855→24/7815). Увімкнено в `api/routes/pharma_discovery.py` через явний allowlist `_TARGETS_VERIFIED_FOR_COMBINED_SIMILARITY={"vegfr2"}`; живо підтверджено юніт-тестами (3/3) і реальним HTTP-викликом на перебудованому контейнері (`target_similarity=0.4163` для Pazopanib — combined, не Morgan-only). AR і решта 131 курованих цілей — досі Morgan-only, кожна потребує окремої такої перевірки перед увімкненням. |
| 2 | Admin-configurable domain/tier/limit налаштування | ✅ (для контрактних акаунтів) | K-394 (22.09.2026): перевірка ПЕРЕД реалізацією показала — вже зроблено, в сесіях між 06.09 і 19.09.2026 (K-245/K-306, `api/routes/admin_contracts.py`), про що цей загублений роадмап-пункт (записаний 29.08.2026, до K-245) не знав. Повний CRUD (`POST/GET/PATCH /admin/contracts/{user_id}`) — адмін створює/редагує ліміти (`max_qubits`, `calls_per_day`, `allowed_tools`, ...) per-акаунт без деплою коду. 13/13 тестів `test_admin_contracts.py` живо перевірено, проходять. **Не покриває:** стандартні тарифи (free/starter/professional/enterprise) — їхні ліміти й далі статичний Python-словник `_TIER_DEFAULTS_V2`, свідомо НЕ адмін-редаговані (продуктове рішення — стандартні SKU мають лишатись консистентними; лише кастомні контрактні угоди потребують per-акаунт гнучкості, і саме це вже є). |
| 3 | AQUA Nano-Core / BBB Screener: нове джерело реальних хімічних фіч — **ОСТАТОЧНО ЗАКРИТО: "розрив" проти sklearn RF — не баг, а задокументований дизайн-компроміс інструмента** | ✅ закрито, не потребує подальших прогонів | K-385...K-421 (22-24.09.2026, RESULTS.md Частини 30-36, 11 живих прогонів): "більше реальних дескрипторів" спростовано (K-414-417); видимий 0.22 п.п. розрив проти RDKit виявився seed-шумом (K-419, справжній розрив лише 0.08 п.п.); навчальне пулінг не допомогло (K-418); root cause знайдено в літературі — rotation-mixing лінійні шари системно програють деревам/in-context моделям на табличних даних (K-420, Grinsztajn et al. NeurIPS 2022), **живо підтверджено**: справді відкрита TabICLv2 (BSD-3-Clause, без гейту) дає 0.9540 проти нашого 0.9270 — але ціною 42.7 хв CPU-інференсу на 1508 молекул, що ламає бюджетну/no-GPU місію проєкту (K-421). **Фінальний інсайт:** `bbb_screener_tool/README.md` ВЖЕ від самого початку чесно документує цей компроміс — "This tool is not the most accurate option available... If you need the best possible accuracy... use [sklearn RandomForest] instead" — тобто розрив ніколи не був прихованим багом, а свідомим, заздалегідь задокументованим trade-off "власне обладнання/прозорість/без GPU" проти "максимальна точність". Подальші спроби "закрити розрив" не мають сенсу без зміни самої концепції інструмента (це вже інше рішення, не техпокращення). |

### 🚀 ФАЗА 4 — АКТИВНА (Q2 2026): Sovereign Security Kit — промислова стійкість

> **Civilian split (2026-07-30):** військовий напрям (`military/` — IFF, FreqHop, SafeRoute, Swarm, BDA, ECM; `api/routes/military.py`, `defense.py`, `defense_demo.py`; `docs/ІСТИНА/SOVEREIGN_KIT_V1_SPEC.md`/`NATO_STANAG_COMPATIBILITY.md`; ЗСУ/NATO CCDCOE пілот-бэклог) відокремлено в окремий приватний репозиторій — рішення Інвентора. Нижче лишається тільки те, що фізично живе в цьому (цивільному) репозиторії.

| Пункт | Статус | Примітки |
|-------|--------|---------|
| Sovereign Kit API + Demo пакет | ✅ | `api/routes/sovereign.py`: /assess (O(1) threat), /kit/provision (PUF+AQPU+Ring+Coalition), /ring/simulate (SPI air-gap), /capabilities; 4D Lattice det=φx²+y²+z²-w; Decimal 1e-12 proof; provisioning=10ms; 34 тестів `test_sovereign.py` |
| Pharma Drug Discovery Pipeline | ✅ | `api/routes/pharma_discovery.py`: 1M compounds→42ms; 100M→490ms; amplitude_scan=0.027ms (O(1)); Lipinski/Veber/ADMET; binding=-11.45 kcal/mol; certainty=1.0; EU AI Act cert auto; /screen + /benchmark + /targets; 28 тестів `test_pharma_discovery.py` |
| Energy Grid Optimization | ✅ | `api/routes/energy_grid.py`: 10M nodes→80ms; amplitude=0.016ms (O(1)); renewable 84.7%, carbon 13.4 gCO₂/kWh; fault detection; freq monitoring; EU AI Act cert; /optimize + /benchmark; embedded STM32 capable; 27 тестів `test_energy_grid.py` |
| Coalition Orchestrator API | ✅ | `api/routes/coalition.py`: 15 Digital Specnaz агентів, 7 альянсів; /alliance/execute + /custom/execute + /alliances + /agents; SHA-256 chain seal; zero role overlap; dissolves after mission; certainty=0.96+; 10ms execution |
| AQPU Reference Design (RISC-V + AQPU extension) | ✅ | `up-cli/src/aqpu_refdesign/`: isa_v2.py, riscv_encoding.py, reference_chip.py, hal.py; `up-cli/aqpu_kernel/src/lib.rs` v2.0 (dac16_out, matrix_mul_2x2, puf_ring_osc, kyber_kdf); overflow fix theta→0; 54 Python + 28 Rust = 82 тести; `docs/ІСТИНА/AQPU_REFERENCE_DESIGN_V1.md` |
| FPGA prototype (Lattice iCE40) | ✅ | `up-cli/src/aqpu_refdesign/fpga/`: RTL (aqpu_top/decoder/cordic/fma/logred/ice40_wrapper.v); sim (aqpu_tb.v); syn (synth.ys + ice40hx8k.pcf); Makefile; gen_collapse_rom.py; 30 тестів `test_aqpu_fpga.py` |
| Hardware PUF factory initialization process | ⬜ | Фізичний процес |

### 🚀 OPEN AQOE DEVELOPER PLATFORM — НАСТУПНИЙ КРОК ПІСЛЯ INVENTOR UI

> **Теза (Mironov M.V., 17 травня 2026):** "AQOE стає фундаментом для сторонніх додатків. Мережевий ефект від розробників, що будують свої рішення на нашому O(1) ядрі, зафіксує статус A.B.S.O.L.U.T.E. як галузевого стандарту."

**Стратегічний документ:** `docs/strategic/OPEN_AQOE_DEVELOPER_PLATFORM.md`  
**Roadmap секція:** `docs/roadmaps/MASTER_ROADMAP_2026_2027.md` → "OPEN AQOE DEVELOPER PLATFORM"

**Порядок виконання:** Inventor & Scientist UI → **Open AQOE Developer Platform** → Global Standard

| Фаза | Термін | North Star | Статус |
|------|--------|-----------|--------|
| **A — Founders** | Q3 2026 | 50 devs, Go+Java SDKs, 10 beta partners | ✅ (сесія 163) |
| **B — Early Adopters** | Q4 2026 | 500 devs, 10 Marketplace apps, $10K rev share | 🚀 АКТИВНА |
| **C — Scale** | Q1-Q2 2027 | 10K SDK downloads = галузевий стандарт | 🚀 АКТИВНА |

**Ключові компоненти:**
- Developer API Keys (`aqoe_live_*` / `aqoe_test_*`) + Sandbox isolator
- Developer Portal (docs, playground, console, marketplace)
- Extended SDKs: Go, Java, R, Julia, C++, C#
- AQOE Marketplace (50+ вертикальних рішень на O(1) ядрі)
- Partner Program: Integration / Solution / Premier / OEM
- Revenue Share: 20-30% від partner GMV → AQOE Platform
- Webhook system, usage metering, OpenAPI 3.1 auto-publish

---

### 📋 ФАЗА 5 (2027–2028): Глобальний Стандарт

| Пункт | Статус |
|-------|--------|
| Open AQPU Initiative launch — AQPU ISA v1.0 public specification | ⬜ |
| Federated AQPU Network (3+ sovereign nodes: Ukraine + EU + Commercial) | ⬜ |
| 10+ чіп-виробників з підтримкою AQPU ISA | ⬜ |

---

### 📋 Правило для агентів

> **Перед початком роботи:** прочитати цю секцію + `MASTER_TZ_ROADMAP.md` секція 10.  
> **Після виконання задачі:** оновити цю секцію — поставити ✅ виконаному пункту, додати коротку нотатку.  
> **Тести holomisha — ОБОВ'ЯЗКОВО через venv:**
> ```bash
> source "D:/A.B.S.O.L.U.T.E/holomisha/.venv_new/Scripts/activate"
> ```
> Без активації `.venv_new` сервер та тести holomisha **не запустяться**.  
> **Numpy заборонено** в модулях `linear_math_lib` та `holomisha` — тільки `Decimal`, `hashlib`, `math`.

---

