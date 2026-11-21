# ROADMAP_PHASES.md

Дорожня карта A.B.S.O.L.U.T.E.: активна фаза, наявні можливості, що залишається зробити.

**Імпортується в CLAUDE.md через `@docs/ROADMAP_PHASES.md`** — потрібно для розуміння того, які фази активні, що готово, що попереду.

---

## Активна фаза

Core Platform (три O(1) двигуни, безпека, Client Ecosystem, billing — див.
`docs/ARCHITECTURE.md`/`docs/AUTH_LIMITATIONS.md`) і holomisha-інтеграція
завершені й використовуються. Активна робота зосереджена на EU AI Act
Certified AI Training та Open AQOE Developer Platform (Phase B/C нижче).

---

## Наявні можливості

### O.M.N.I. Compiler (`up-cli/`)
- Quantum Frontend: Amplitude Branch + Phase Branch (`up-cli/src/omni_compiler/`)
- O.R.I.G.A.M.I. Optimizer — тайлінг тензорного графа під L1-кеш цільового чіпа (Morton Z-curve)
- Bare-Metal Backend: C/Rust `no_std` без malloc для STM32 / nRF / ESP32 / RP2040
- AQPU ISA Phase Branch (`AQPU_FMA_CPLX`, `AQPU_BITREV_SWAP`, `AQPU_LOG_REDUCE`) — Python+C codegen, Rust kernel (`up-cli/aqpu_kernel/`)
- STM32H7 / nRF52840 / RP2040 прошивка (flash + verify), профілі: stm32h743/h7b0/f767/f429/nrf52840/rp2040
- SPI Ring Topology Sovereign Mode (`up-cli/src/spi_ring/ring.py`) — SPIFrame+FNV-1a, AQPUNode, SovereignRing, log-sum-exp агрегація

### holomisha Ψ
- `holomisha_psi_rust` — скомпільований Rust-бінарник
- CoalitionOrchestrator — 15 Digital Specnaz агентів, 7 альянсів (`execute()`/`execute_alliance()`/`broadcast()`)
- `digital_specnaz_agents.py` — без numpy, на `linear_math_lib` (stdlib: Decimal/hashlib/math)

### Інтеграція A.B.S.O.L.U.T.E. ↔ holomisha

> Повна деталізація: `docs/PLATFORM_MANIFESTO.md` секція 3

- Математичний міст float64↔Decimal (`core/math_bridge.py`, `holomisha/server/api/v1/verify_amplitude.py`)
- `synergy_certificates` схема БД + holomisha user merge (`api/db/models.py`, `api/db/async_repo.py`)
- Єдина auth: Service Token HMAC між A.B.S.O.L.U.T.E.↔holomisha (`api/utils/service_auth.py`, TTL 30s)
- Уніфікована ліцензія v2.0: qubits + verify_credits + chip_slots (`api/utils/license_v2.py`)
- holomisha як внутрішній Docker-сервіс (`holomisha/Dockerfile.service`, internal network, no exposed ports)
- `POST /synergy/certified-nas` (+ `/stream` SSE) — Pareto NAS pipeline з амплітудною верифікацією
- AQPU Ring ↔ holomisha агентний міст: `SovereignRing.compute_certified()` (`up-cli/src/spi_ring/ring.py`)
- `fast_approx_phase()` (Rust) + `precision_report()` для великих N (`core/grover_approx.py`)
- CSRF→Redis (nonce store, replay protection), EngineRouter lifespan (`async initialize()`/`shutdown()`)

### EU AI Act Certified AI Training
- Article 9 compliance certification package: `api/utils/eu_ai_act.py` (assess_article9, issue_certificate, format_compliance_report) + `api/routes/compliance.py`
- AI Training Marketplace: credits system (search/verify/certificate), `api/routes/marketplace.py`, `LicenseV2` search_credits/cert_credits
- Certified Industrial AI Pipeline (5 domains: ai_architecture/drug_screening/portfolio/energy_grid/manufacturing) — `api/routes/ai_pipeline.py`: O(1) amplitude scan → Precognition √N sampling → holomisha Ψ certainty → EU AI Act cert
- Reproducibility Receipt anchoring на Polygon Amoy (`RECEIPT_REGISTRY_CONTRACT`) — `license_server/receipt_registry.py`, `POST /blockchain/anchor-receipt`/`verify-receipt`

### Sovereign Security Kit (цивільна частина)

Військовий напрям (IFF, FreqHop, SafeRoute, Swarm, BDA, ECM) живе в
окремому приватному репозиторії, не в цьому. Нижче — лише те, що
фізично є в цьому (цивільному) репозиторії:

- Sovereign Kit API + Demo (`api/routes/sovereign.py`): /assess (O(1) threat), /kit/provision (PUF+AQPU+Ring+Coalition), /ring/simulate (SPI air-gap)
- Pharma Drug Discovery Pipeline (`api/routes/pharma_discovery.py`): O(1) amplitude scan, Lipinski/Veber/ADMET, EU AI Act cert
- Energy Grid Optimization (`api/routes/energy_grid.py`): O(1) amplitude, renewable/carbon metrics, fault detection, embedded STM32-capable
- Coalition Orchestrator API (`api/routes/coalition.py`): 15 Digital Specnaz агентів, 7 альянсів, SHA-256 chain seal
- AQPU Reference Design — RISC-V + AQPU extension (`up-cli/src/aqpu_refdesign/`)
- FPGA prototype — Lattice iCE40 (`up-cli/src/aqpu_refdesign/fpga/`)

### Open AQOE Developer Platform

> **Теза (Mironov M.V.):** "AQOE стає фундаментом для сторонніх
> додатків. Мережевий ефект від розробників, що будують свої рішення
> на нашому O(1) ядрі, зафіксує статус A.B.S.O.L.U.T.E. як галузевого
> стандарту."

Стратегічний документ: `docs/strategic/OPEN_AQOE_DEVELOPER_PLATFORM.md`.
Порядок виконання: Inventor & Scientist UI → Open AQOE Developer
Platform → Global Standard.

**Компоненти:**
- Developer API Keys (`aqoe_live_*` / `aqoe_test_*`) + Sandbox isolator
- Developer Portal (docs, playground, console, marketplace)
- Extended SDKs: Go, Java, R, Julia, C++, C#
- AQOE Marketplace (вертикальні рішення на O(1) ядрі)
- Partner Program: Integration / Solution / Premier / OEM
- Revenue Share: 20-30% від partner GMV → AQOE Platform
- Webhook system, usage metering, OpenAPI 3.1 auto-publish

---

## Поточні пріоритети

1. **Фармакофорна подібність (Gobbi 2D)** — увімкнена як другий сигнал поруч із 2D-Tanimoto лише для цілі `vegfr2` (`api/routes/pharma_discovery.py`, allowlist `_TARGETS_VERIFIED_FOR_COMBINED_SIMILARITY`). AR та решта курованих цілей (`core/target_reference_screening.py`) лишаються на чистому Morgan-similarity — кожна потребує окремої per-target перевірки перед увімкненням.
2. **Admin-configurable ліміти** (`max_qubits`, `calls_per_day`, `allowed_tools`, ...) існують для контрактних акаунтів через повний CRUD (`POST/GET/PATCH /admin/contracts/{user_id}`, `api/routes/admin_contracts.py`). Стандартні тарифи (free/starter/professional/enterprise) лишаються статичним Python-словником (`_TIER_DEFAULTS_V2`) — свідоме продуктове рішення: стандартні SKU мають лишатись консистентними, гнучкість потрібна лише кастомним контрактним угодам.
3. **AQUA Nano-Core / BBB Screener** — точність поступається sklearn RandomForest. Це задокументований, свідомий дизайн-компроміс (`bbb_screener_tool/README.md`: власне обладнання/прозорість/без GPU проти максимальної точності), не баг і не прихований пробіл.

---

## Відомі прогалини

### Блокери перед першим деплоєм (K-473, 09.11.2026)

Знайдено під час аудиту Docker + медичного контуру; система поки лише в
розробці, тож це не інциденти, а умови готовності до деплою. Деталі й
план фіксу — `audit/findings/K.md` (K-473).

- **Резервна БД (K-328 failover) не оновлюється.** `api/db/failover.py::export_primary_to_fallback()`
  зіставляє рядки лише за PK і падає на `UNIQUE constraint failed:
  licenses.license_key`, коли ліцензію перестворено з тим самим ключем;
  одна транзакція на 4 таблиці відкочує весь експорт, помилка невидима
  (лише лог + Redis-lock маскує повторний запуск). Фікс: upsert за
  природними ключами (`license_key`, `email`), транзакція на таблицю,
  статус останнього експорту в `/admin/system/health`, перевірити
  `reconcile_fallback_to_primary()`, живий тест зупинки Postgres.
  Окремий наступний крок — fallback логіну (`jwt_auth.py`) на дзеркало.
- **Тестовий адмін** `activation-test-admin@test.com` має роль `admin` —
  прибрати або понизити.
- **`docker-compose.yml`** — прибрати fallback `CREDENTIAL_ENCRYPTION_KEY=aaaa…`
  (відсутній ключ має ламати старт, як задумано в `credential_vault.py`).
- ~~**web-platform** на `next@16.4.0` — критичний RCE (GHSA-2464-fhr4-w9xw),
  оновити до `16.4.5`.~~ **✅ ЗАКРИТО 21.11.2026 (ISS-106):** встановлено
  `16.4.5`; `tsc --noEmit` OK, Jest 828/828, `next build` EXIT=0. Залишок
  `npm audit` (не Next.js) — ISS-107. Історія: **підтверджено відкритим 11.11.2026:**
  `web-platform/package.json` тримає `"next": "^16.4.0"` і встановлено саме
  `16.4.0`. **`medicine-portal` цього блокера НЕ має** — там `^16.4.5` і
  встановлено `16.4.5`, тобто виправляти треба лише `web-platform`
  (перевірка: `grep '"next"' <pkg>/package.json` і
  `node -p "require('<pkg>/node_modules/next/package.json').version"`).
- `scripts/check_production_ready.py` перевіряє секрети в оболонці хоста,
  а не в `.env`/контейнері (7 хибних FAIL).

- Регуляторний пілот з ≥1 EU агенцією (ENISA/BSI/ANSSI/NATO CCDCOE) — бізнес/юридична дія, технічна частина готова.
- NFT-сертифікати на Polygon для audit trail (окремий контракт/фіча від уже задеплоєного Reproducibility Receipt anchoring) — код готовий у `blockchain.py`/`license_server/blockchain_registry.py`, потребує власного деплою `LICENSE_REGISTRY_CONTRACT` (`scripts/deploy_blockchain.py`).
- IEEE paper "O(1) Analytical Amplitude Amplification Without Quantum Hardware" — технічна база готова, paper не написано.
- Hardware PUF factory initialization — фізичний процес, не зроблено.
- `holomisha.com` — домен зареєстровано, NS ще не перенаправлено на власний IP (потрібно для SSL через certbot).
- Open AQPU Initiative (публічна специфікація AQPU ISA) — не запущено.
- Federated AQPU Network (3+ sovereign nodes: Ukraine + EU + Commercial) — не зроблено.
- 10+ чіп-виробників з підтримкою AQPU ISA — не досягнуто.

---

## Правило для агентів

**Тести holomisha — ОБОВ'ЯЗКОВО через venv:**
```bash
source "D:/A.B.S.O.L.U.T.E/holomisha/.venv_new/Scripts/activate"
```
Без активації `.venv_new` сервер та тести holomisha **не запустяться**.

**Numpy заборонено** в модулях `linear_math_lib` та `holomisha` — тільки `Decimal`, `hashlib`, `math`.
