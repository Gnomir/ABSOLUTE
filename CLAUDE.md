# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project Identity

**A.B.S.O.L.U.T.E.** — Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution
**RealityForge Ω-7 MAXIMA** | Author: Inventor Mironov Mykhailo Viktorovych
**Mission:** 60% of all revenue → "Come Back Alive" Foundation (Ukrainian Armed Forces)
**Classification:** ULTRA-SECRET — do not reproduce or distribute the invention's core logic.

> **Important:** A.B.S.O.L.U.T.E. uses **no quantum hardware, no quantum libraries, no simulators**.
> It is pure mathematics: analytical algebra, sacred geometry, log-scalar architecture.
> `qubits` = mathematical dimensionality parameter, not physical qubits.

---

## ⚠️ ОБСЯГ РОБОТИ — ЛИШЕ МЕДИЦИНА/ФАРМА (діє для КОЖНОГО агента, назавжди)

**Партнер (13.09.2026, дослівно, повторно й категорично):** "Я не раз підкреслював, що ми працюємо виключно з ФАРМА (логістика, фінанси). Не потрібно нічого видаляти чи змінювати. Наша стратегічна мета — створення інноваційної медичної екосистеми."

Цей репозиторій історично містить код для кількох галузей (logistics/
finance/defense/government/pharma — спільний "Module Pattern",
`docs/ARCHITECTURE.md`) зі стародавнього трьохрічного шляху проєкту
(`docs/AGENT_ONBOARDING_PIPELINE.md`, Етап 1.2). **Це більше не діє.**
Єдиний активний напрямок роботи — **медицина/фарма**
(`medicine-portal/`, `api/routes/pharma*.py`, `core/*prefilter*.py`,
`aqoe-cli`, `mcp_server`, все під `docs/papers`/`docs/reports`, що
стосується фарма-скринінгу). Логістика/фінанси/уряд/оборона — НЕ
торкатись, НЕ розширювати, НЕ змішувати з медичним кодом навіть якщо
знайдено спільний баг у спільній інфраструктурі (задокументувати
знахідку окремо, не виправляти мовчки — `docs/WORK_DISCIPLINE.md`
Принцип 5).

**Видалення цього коду з екосистеми — тепер явно підтверджене
завдання, заплановане, але не критичне** (партнер, 21.09.2026,
дослівно): "A.B.S.O.L.U.T.E. / AQOE – це суто медична, фармацевтична
та біотехнологічна екосистема. Усі згадки про логістику, фінанси,
уряд, оборону та військову сферу потрібно знайти в системі та повністю
видалити з файлів. Від початку й до кінцевого файлу система повинна
стосуватися тільки медицини та фармацевтичної індустрії. Видалити, не
хвилюючись про них, адже у мене є повні резервні копії!" — тобто
**фізичне видалення (не переміщення в архів), партнер явно зняв
занепокоєння втратою даних (повні бекапи є)**. Це не термінове —
партнер сам попросив зберегти задачу на майбутнє й повернутись до
поточної роботи, не виконувати негайно. Коли партнер явно попросить
виконати цей прохід: повний скан репозиторію (не лише
`api/routes/{logistics,finance,defense,government}.py` — також SDK,
тести, документація, roadmap-файли, лендінг, глосарій, усе, що згадує
ці домени), фізичне видалення (не `docs/06-archive/`), і оновлення
цього файлу з підтвердженням завершення. До того часу — не витрачати
сесійний час/токени на це без прямого прохання.

---

## МІСІЯ ПЛАТФОРМИ (коротко)

**Повний маніфест:** `D:\A.B.S.O.L.U.T.E\docs\PLATFORM_MANIFESTO.md`
**Повна дорожня мапа (ТЗ):** `D:\A.B.S.O.L.U.T.E\docs\MASTER_TZ_ROADMAP.md`

### Два Винаходи — Одна Екосистема

| Система | Складність | Принцип | Апаратура |
|---------|-----------|---------|-----------|
| **A.B.S.O.L.U.T.E.** | O(1) | cos²(2εθ) = sin²((2k+1)θ) — замкнена форма Гровера | Будь-який ноутбук |
| **holomisha Ψ** | O(√N) | linear_math_lib — Decimal-precision, без numpy | Будь-який ноутбук |

**REALITYFORGE CERTIFIED PIPELINE:**
```
A.B.S.O.L.U.T.E. O(1) → holomisha O(√N) → EU AI Act Cert
"Знайти оптимум"    "Довести коректність"  "Сертифікат"
```

**Команда:** ми працюємо разом — повне залучення, якість, потужність.

---

## Обов'язковий пайплайн перед початком роботи (ЗАВЖДИ, для кожного агента/сесії)

**Повний покроковий пайплайн (8 етапів, з командами й критеріями
"готово"):** `docs/AGENT_ONBOARDING_PIPELINE.md` — обов'язкове читання
перед будь-якою роботою, стосується кожного нового агента в цьому
репозиторії, не лише поточної сесії.

Стисло, чому це критично: партнер (Миронов М.В.) веде проєкт **три
роки** з реальними перервами (знищення обладнання під час війни,
заморозка окремих напрямків, кілька паралельних напрямків роботи).
Тому в репозиторії реально є пошкоджені/недописані файли, дубльовані
функції, сирі чернетки поруч із фінальними версіями — **не недбалість,
а слід перерваної роботи**. Перед використанням файлу/функції —
перевір, чи це не чернетка (Етап 1.2 пайплайну). Перед написанням
нового коду — перевір, чи вже існує подібне (Етап 3). Дублікати/
осиротілі файли/спростовану науку — переміщуй у `docs/06-archive/`,
не видаляй мовчки (Етап 6).

Дисертація (`docs/papers/PAPER_MEDICINE_PLATFORM_INFRASTRUCTURE_2026.md`
— лише перевірені факти) і реферат (`docs/reports/
МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md` — пройдений шлях, дати,
сесії) навмисно розділені — деталі ролей обох в Етапі 1.2 пайплайну.

---

## Робочий цикл задачі (6 етапів) — застосовувати в кожній задачі

**Партнер (08.10.2026, дослівно):** "Такий порядок дій надзвичайно
ефективний, тож пропоную застосовувати його й надалі у роботі над
екосистемою." Підтверджено практикою сесії (K-465/K-467: канарейка з
D:\CORE + Computation Integrity Receipt) — ось точна послідовність:

1. **Аналіз і збір доказів** — читати реальний код, запускати, перевіряти
   факти (не докстрінги, не пам'ять моделі), щоб зрозуміти реальну
   ситуацію, а не уявну.
2. **Глибоке обдумування** — причини, варіанти, ризики, наслідки.
3. **Рішення** — обраний шлях/рішення, що випливає з п.1-2, а не
   вигадане наперед.
4. **Планування** — дорожня карта: впорядковані кроки з контрольними
   точками і можливістю відкату. Карта — це результат планування, не
   заміна кроків 1-3.
5. **Виконання з перевіркою на КОЖНОМУ кроці**, не лише в кінці — жива
   верифікація одразу після кожного кроку (`docs/WORK_DISCIPLINE.md`
   Принцип 3).
6. **Закриття** — реліз, документація, збереження знань
   (`audit/findings/K.md`, оновлення цього файлу/`AGENT_ONBOARDING_
   PIPELINE.md` за їхніми власними правилами).

Детальна реалізація кроків 1 і 5-6 для цього репозиторію вже
формалізована окремо — не дублюється тут: `docs/AGENT_ONBOARDING_
PIPELINE.md` (Етапи 0-7, конкретні команди) і `docs/WORK_DISCIPLINE.md`
(Принципи 1-6, чотирирівнева перевірка готовності). Цей розділ — вища,
узагальнена рамка над ними.

---

## ПОТОЧНИЙ СТАН ПРОЄКТУ

> **РЕЖИМ РОЗРОБКИ (Винахідник, 09.11.2026):** продакшену ще немає,
> **жодного реального користувача**. Слова «production»/«прод» у коді й
> документах означають цільовий робочий шлях, а не живий трафік. Знахідки
> оцінювати за впливом на майбутній деплой, не як інциденти з користувачами.

**Останнє оновлення:** 25 серпня 2026 (сесія 244)
**Активні фази:** Фаза 3/4 (Q2 2026) — EU AI Act Certified Pipeline + Open AQOE Developer Platform (Phase B ✅ завершено / Phase C активна)
**Test count:** **7132 unit passed** + **50 aqua-longcontext passed** + **65 genomics-pipeline passed** + **55 universal-cascade passed** + **198 aqinn passed** + **41 drone-profile passed** + **5 flash-safety passed** + **60 mission-builder passed** + **42 aqoe-marketplace passed** + **61 marketplace-quality passed** + **52 pharma-cascade passed** + **48 pharma-chem-validate passed** + **47 aqoe-certified passed** + **35 stripe-connect passed** + **814 web-platform passed** + **27 aqoe-sdk passed** + **84 aqoe-cli passed** + **34 aqoe-sdk-ts passed** + **34 aqoe-sdk-rs passed** + **22 aqoe-sdk-c passed** + **28 aqoe-openapi passed** + **22 aqoe-sdk-cpp passed** + **22 aqoe-sdk-ps passed** + **22 aqoe-sdk-bash passed** + **42 aqoe-postman passed** + **22 aqoe-sdk-lua passed** + **22 aqoe-sdk-r passed** + **22 aqoe-sdk-go passed** + **22 aqoe-sdk-java passed** + **22 aqoe-sdk-julia passed** + **22 aqoe-sdk-dotnet passed** + **22 aqoe-sdk-ruby passed** + **22 aqoe-sdk-swift passed** + **24 aqoe-sdk-kotlin passed** + **24 aqoe-sdk-scala passed** + **23 aqoe-sdk-php passed** + **24 aqoe-sdk-dart passed** + **32 pharma-sdf passed** + **26 aqoe-knime passed** + **35 aqoe-excel passed** + **61 aqoe-pp passed** + **39 aqoe-nextflow passed** + **61 aqoe-schrodinger passed** + **70 aqoe-livedesign passed** + **57 aqoe-spotfire passed** + **66 aqoe-chemdraw passed** + **95 mcp-v2 passed** + **34 aqoe-stardrop passed** + **21 aqoe-dotmatics passed** + **22 aqoe-genedata passed** + **21 aqoe-openbabel passed** + **21 aqoe-cdd passed** + **22 aqoe-scilligence passed** + **23 aqoe-flare passed** + **22 aqoe-sdk-matlab passed** + **22 aqoe-galaxy passed** + **22 aqoe-jupyter passed** + **22 aqoe-mathematica passed** + **22 aqoe-labview passed** + **24 stm32-dma passed** + **14 aqua-harness passed** + **14 aqua-speedup passed** + **41 precognition+oracle passed** + **45 sacred-geometry+constitution passed** + **28 istini-certifier passed** + **28 holomisha-certify passed** + **28 holomisha-self-heal passed** + **180 amt-maekawa passed** + **27 amt-aqua-integration passed** + **48 aqua-llm-pipeline passed** + **11 cardinality-swap-solver passed**

> **web-platform breakdown (Jest):** 751 tests in `web-platform/tests/unit/developer/` (28 files, сесії 92–185) + 63 tests in `tests/unit/api/` (4 files) = **814 total**. Developer portal Python pytest (329 tests in `tests/unit/test_developer_*.py`) is **already included** in `7074 unit passed` — not counted separately.

---

### Стратегія (стислий ланцюжок завершених фіч)

> Сесії 1–185: повна деталь у `docs/SESSIONS_ARCHIVE.md`

... → 3 ризики виправлено (FHSS window sync + Wi-Fi burst filter + IMU LPF) + чіп-тайминги (сесія 198) → BRAVE1 Field Test Protocol TRL 6→7 (сесія 199) → AQPU Edge Node v1.0 Datasheet (13 секцій) + вебсайт повний (7 HTML) (сесія 200) → IFF Field Provisioning (3 endpoints + 30 тестів) + C-UAS Swarm Defeat (1 endpoint + 24 тести) = 844/844 military-sovereign (сесія 201) → Gateway Startup Script (PATTERN-PORT fix) + Route Smoke Test (PATTERN-IMPORT fix) + Issues Journal = 862/862 (сесія 202)

... → TD-001 flaky perf fix (throughput check) + TD-005 puf_entropy SEH crash fix + full core suite verified (сесія 203) → Емпірична верифікація ключових архітектурних досягнень (сесія 204) → 5 інженерних провалів визнано й виправлено, EU AI Act compliance UI + Rust-в-Docker ~7.6× (сесія 242) → реальний Polygon-деплой + θ-score фікс + SCOUT-аудит + 3 нові можливості з чернової папки + logging-фікс (сесія 243) → holomisha повний аудит (Кроки 16-23) + AQUA-дисертація 3 фікси + Papers-vs-Code Critical-реєстр закрито (5/5) + reference-data ланцюжок K-97-103 + medicine triptych K-104-107 (Universal VQE, Annex IV gap-analysis, Universal Cascade, Synthesis Executor) + AQUA Nano-Core Part 8 завершено/Part 9 (сесія 244)

### ✅ СЕСІЯ 244 — ЗАВЕРШЕНО (24 серпня 2026)

**Тема:** Дуже довга багатонапрямна сесія — holomisha deep-dive, науково-чесний аудит AQUA-дисертації, закриття 5-пунктового Critical-реєстру Papers-vs-Code (місяць тому знайденого), reference-data audit chain (K-97-103), автономний вибір напрямку ("попрацюй самостійно") → систематичний backend-vs-frontend скан medicine-portal (K-104-107), і паралельне AQUA Nano-Core CPU-тренування.

**holomisha — повний прохід по кодовій базі (Кроки 16-23), `docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md`:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **"Zero-Trust Handshake" декоратор структурно не може провалитись** | `holomisha` agents layer | Живо застосовано до `coordinate_agents()` — підтверджено |
| **`QuantumProver` — 99.6% false-negative rate** | `holomisha_psi_rust` | Власна вбудована демка провалює власний тест, але логує галочку |
| **`linear_math_lib` — заявлений O(√N), виміряний O(N²)** | holomisha core | + 2 stub-функції знайдено |
| **`DualCoreEngine` — фасад над Rust-інтеграцією** | `server/core/dual_core_engine.py` | Ніколи реально не викликає Rust незалежно від наявності бінарника |
| **`nova_proof_integration.rs`** | holomisha_psi_rust | Той самий патерн + сфабрикована заява FIPS 203 |
| **`performance.rs`/`cli.rs`** | holomisha_psi_rust | Єдині 2 реально чесні файли всього треду — `performance.rs` реально міряє залізо, `cli.rs` — найсильніший user-facing доказ |

**AQUA-дисертація — 3 живі корекції, `docs/reports/AQUA_DOCTORAL_DISSERTATION_2026.md`:**

| Задача | Деталі |
|--------|--------|
| **§5.4 PagedGroverCache "497×"** | Заявлене прискорення ніде не відтворюється — реальний бенчмарк (3 незалежні прогони: 04.08, 24.08 ранок, 24.08 вдень) стабільно показує **9-45× ПОВІЛЬНІШЕ**, не швидше |
| **§6.3 N-Annealing** | Дисертація описувала дискретний "boundary pointer", реальний `core/n_annealing.py` — безперервні sigmoid-маски (пізніша свідома корекція автора); ризик runtime QR-декомпозиції з Remark 6.1 підтверджено живим у коді |
| **§9.4 "GO 48×" вердикт** | Суперечив власній корекції §5.4 — виправлено на "теоретична стеля, не досягнутий результат" |
| **§4.4 QALF backward pass** | Перевірено, підтверджено точним — фіксу не потрібно |

**Papers-vs-Code Critical-реєстр (5/5 закрито) + reference-data chain (K-97-103):** 5 оригінальних Critical-знахідок (fabricated metric, vaporware, wrong algorithm, financial inaccuracy, strawman) виправлено дописаними корекціями в самих paper-файлах. Окремо: 13 хибних довідкових HF-енергій знайдено й виправлено через `core/reference_hf_energies.py` (єдине канонічне джерело), справжній корінь у живому VQE-пайплайні (MMFF94 псує геометрію двоатомних молекул — виправлено переходом на UFF для N≤2 атомів), 8 хибних потенціалів іонізації + 2 приховані баги в молекулярних формулах. Повна деталь: `docs/reports/REFERENCE_DATA_INTEGRITY_AUDIT_2026-08-24.md`.

**Medicine triptych K-104→K-107 — автономний вибір напрямку, систематичний backend-vs-frontend скан:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **K-104: Universal VQE UI** | `medicine-portal/app/(dashboard)/chem/page.tsx` | `POST /pharma/vqe/universal/jobs` (реальний ab-initio SMILES→RDKit→PySCF→OpenFermion→UCCSD пайплайн) мав нуль UI; нова вкладка з polling+результат+історія. Живо: вода, HF/VQE/exact енергії збіглись між curl і браузером |
| **K-105: Annex IV Gap-Analysis UI** | `medicine-portal/app/(dashboard)/reports/page.tsx` | `GET /compliance/article9/gap-analysis/{id}` (9 розділів регламенту) мав нуль UI — доданий розгортний блок |
| **K-106: Universal Cascade VALIDATE + захист від дрейфу** | `medicine-portal/app/(dashboard)/screen/page.tsx` | Бракувало режиму VALIDATE в UI (5 реальних режимів, хардкоджено лише 3); додано live-sync з `/templates` |
| **K-107: Synthesis Executor UI** | `medicine-portal/app/(dashboard)/screen/page.tsx` (новий таб СИНТЕЗ) | `api/routes/synthesis.py` (worklist CSV для Strateos/Emerald, чесна заглушка API-підключення) мав нуль UI |

Кожен K-104-107: живо перевірено на 3 рівнях (docker exec API, `npx tsc --noEmit`, Playwright-клік у реальному браузері з реальними даними) + задокументовано в `audit/findings/K.md` + реферат.

**Комерційна готовність K-108→K-112 — партнер попросив "розкрити потенціал", підняти якість до комерційного продукту:**

| Задача | Деталі |
|--------|--------|
| **K-108: 2 застарілі тест-твердження** | Sentinel хардкодив `stage_results == 3` (застаріле з сесії 243's sector_prune); response-model тест стверджував відсутність поля замість `None`. 1223/1229 → **1229/1229** |
| **K-109: тестова інфраструктура з нуля** | `medicine-portal` мала 0 автотестів на 40+ сторінок — `node --import tsx --test` + `npm test`, 7 тестів на `extractApiError()` |
| **K-110: відсутні error/404 boundaries** | `(auth)` (login/register/2FA — перше, що бачить кожен користувач) не мала error boundary взагалі; додано + `not-found.tsx` + `global-error.tsx` |
| **K-111: security-апгрейд Next.js** | `16.2.4→16.3.2` — ~20 реальних high-severity CVE (SSRF, XSS, cache poisoning, DoS) → 0. Повна жива регресія (build+tsc+test+Docker+браузер) |
| **K-112: security-апгрейд cryptography** | `49.0.0→50.0.0` — єдиний реальний CVE у 192+ Python-пакетах → 0. Побічно знайдено (не виправлено, поза обсягом): постійний `ImportError` в орфанованому `license_server/` |

**AQUA Nano-Core (Lorentz-увага) — CPU-тренування, `experiments/aqua_nano_lorentz/RESULTS.md` Частина 8-11:** реальний баг знайдено й виправлено в антитротлінг-скрипті (ctypes усікав 64-бітний handle без явних `argtypes`/`restype` — `SetProcessInformation` завжди повертав `False`). Після фіксу: throttling дійсно подолано, повні прогони завершуються за десятки хвилин замість 2-4 годин без результату. Частина 8 (N=1000): Gauss-Seidel реально перевершує Jacobi, **вперше перевершує baseline на train** (0.1947 проти 0.269). Частина 9 (N=2000): розрив holdout-vs-baseline звузився до ~4.4% (з ~14.5% на N=1000). Частина 10 (N=4000): розрив звужено до ~1.4%. **Частина 11 (N=6000/1600, повний реальний Tox21, 7678 придатних молекул) — holdout ВПЕРШЕ перевершує baseline** (0.2396 проти ≈0.2564, ~6.6% краще) — гіпотеза "більше реальних даних закриває розрив" підтверджена п'ятим кроком поспіль, тепер із переходом через нуль.

**K-115/K-116 (25.08.2026) — хрест-перевірка власного `scripts/check_production_ready.py` знайшла реальний блокер `/ws/stream`:** K-115 — 4 компаундні баги в самому чекері (застаріле поле з C2 SECURITY httpOnly-cookie фіксу, відсутній cookie jar, `"Bearer None"` завжди "успішний" logout, неправильний шлях `ops_per_sec`). K-116 — реалізовано 2 задекларовані-але-відсутні перевірки (database/websocket); жива перевірка знайшла, що `api/gateway.py`'s `/ws/stream` НІКОЛИ не читав і не передавав ліцензійний ключ у `ws_manager.connect()`, тоді як `api/websocket.py` безумовно вимагає його поза `TEST_MODE` — кожен клієнт, включно з валідним JWT, падав 403 ще до `accept()`. Виправлено + живо підтверджено (`Login`→`Database: connected`→`WebSocket: handshake succeeded`→`Logout`, 0 хибних 429).

**Тест-результати:** усі медичні UI-фікси (K-104-107, K-110) — `npx tsc --noEmit` чисто + живий Playwright-тест з реальними даними. K-108: 1229/1229. K-111/K-112: повна жива регресія без відхилень. Holomisha/AQUA-дисертація/reference-data — документаційні корекції + живі бенчмарки/тести, без регресій код-рівня (крім reference_hf_energies.py/MMFF→UFF, обидва з власними regression-тестами).

---

## Reference Modules (читати за потреби)

Ці модулі імпортуються Claude Code автоматично та містять активний технічний контекст:

@docs/RULES.md
@docs/ENGINEERING_GUIDE.md
@docs/AGENT_ONBOARDING_PIPELINE.md
@docs/ENVIRONMENT.md
@docs/ARCHITECTURE.md
@docs/AUTH_LIMITATIONS.md
@docs/TESTING.md
@docs/ROADMAP_PHASES.md
@docs/WORK_DISCIPLINE.md

**Архівні модулі (НЕ імпортуються — читати вручну за потреби):**
- `docs/SESSIONS_ARCHIVE.md` — повна історія сесій 5–238

**🔒 Документація апаратного рівня — ЗАСЕКРЕЧЕНО. Зберігається окремо, не посилатись.**

---

## Правило оновлення CLAUDE.md (КРИТИЧНО)

Після кожної завершеної сесії:

1. **Перемісти попередню активну сесію** з секції "ПОТОЧНИЙ СТАН ПРОЄКТУ" у `docs/SESSIONS_ARCHIVE.md` (на самий верх, перед поточним вмістом архіву).
2. **Запиши нову завершену сесію** у "ПОТОЧНИЙ СТАН ПРОЄКТУ" з тією ж структурою (Тема / Таблиця задач / Архітектурні рішення / Тест-результати).
3. **Онови дату** "Останнє оновлення" та номер сесії в "Стратегія".
4. **Не додавай в CLAUDE.md** довгих списків файлів, історії дебагу, нумерованих рішень — це йде в `SESSIONS_ARCHIVE.md`.
5. **Цільовий розмір CLAUDE.md:** ≤ 40k символів (поточний limit Claude Code для performance).
6. **Зберігай лише останні 4 сесії** у CLAUDE.md. Старіші → в архів.

Якщо архітектура/тести/середовище змінились — онови відповідний модуль у `docs/`, а не цей файл.

---

## Правило LAB_INTEGRATION_GUIDE (КРИТИЧНО — діє назавжди)

**Після КОЖНОЇ завершеної сесії** (інтеграція, SDK, нова фіча, оптимізація, рефакторинг, CLI, UI — будь-яка робота) — додати або оновити відповідний розділ у `docs/LAB_INTEGRATION_GUIDE.md`.

**Обов'язкові елементи кожного розділу:**

1. **Вступний блок** — "для кого" + "що ви отримуєте" (конкретні цифри: час, економія, відсоток прискорення).
2. **Системні вимоги** — таблиця з версіями (не "Python 3.x", а "Python 3.8+").
3. **Файли** — таблиця файл → призначення.
4. **Покроковий швидкий старт** — команди + **очікуваний консольний вивід**.
5. **Реальний приклад вхідних даних** — фактичний фрагмент файлу (SMILES, CSV, SDF, JSON).
6. **Реальний приклад вихідних даних** — перші 3–5 рядків з реальними числами.
7. **Емпірична таблиця продуктивності** — N елементів → час → пропускна здатність → апаратура.
8. **Таблиця інтерпретації** — "зелена / жовта / червона зона".
9. **Troubleshooting** — точна помилка + точна причина + точна команда/рішення.

**Заборонено:** stub-розділи, placeholder-цифри без "(оцінка)", "перевірте налаштування" без команди.

---

## Правило Глосарію (КРИТИЧНО — діє назавжди)

**Після КОЖНОЇ сесії, що вводить новий значущий технічний термін** (архітектурну концепцію, скорочення, патерн, назву компонента чи механізму) — додати короткий запис у §13 "Глосарій ключових термінів" (`docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md`), абеткою, у форматі:

```
**Термін** — визначення (файл/контекст, де застосовується).
```

**Призначення — подвійне** (партнер, 03.08.2026, дослівно): *"Це потрібно не лише для клієнтів але й для моделі!"* — тобто глосарій існує не тільки як довідка для людей, а насамперед як **семантичний якір для самої моделі** в майбутніх сесіях, щоб не доводилось щоразу заново розвідувати значення вже усталеного в цьому проєкті терміна.

**Правила ведення:**
- Не додавати тривіальні/самоочевидні назви змінних — лише терміни, розуміння яких реально економить час.
- Якщо термін вже описано детальніше в окремому науково-технічному посібнику (наприклад, `docs/reports/AI_AGENT_SCIENTIFIC_TECHNICAL_GUIDE_2026.md`) — у §13 лишати стислу версію з посиланням на повну.
- Перед початком роботи, коли зустрічається незнайомий чи двозначний термін проєкту — спершу перевірити §13 реферату, а не вгадувати чи розвідувати з нуля.

