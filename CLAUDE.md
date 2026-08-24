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

## Обов'язкові дії перед початком роботи (ЗАВЖДИ, для кожного агента/сесії)

Це стосується кожного нового агента, що заходить у цей репозиторій — не лише
поточної сесії. Пропуск цього кроку веде до хибних висновків про якість
кодової бази й повторної роботи, яку вже зроблено раніше.

1. **Прочитати цей файл (`CLAUDE.md`) повністю перед будь-якою роботою** —
   включно з "Reference Modules" нижче (`docs/ENVIRONMENT.md`,
   `docs/ARCHITECTURE.md`, `docs/TESTING.md`, `docs/WORK_DISCIPLINE.md`,
   `docs/ROADMAP_PHASES.md`) і, для медичного напрямку — обидва документи з
   різними ролями:
   - **Дисертація** (`docs/papers/PAPER_MEDICINE_PLATFORM_INFRASTRUCTURE_2026.md`)
     — лише те, що реально перевірено й працює сьогодні, фактами, без дат
     сесій і без наративу "знайшли-виправили".
   - **Реферат** (`docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md`,
     `docs/SESSIONS_ARCHIVE.md`) — пройдений шлях: дати, сесії, знахідки,
     фікси, тести, що вже зроблено й що ще ні. Разом з `audit/findings/*.md`
     (K.md, J.md, D.md) — сирий журнал повної деталізації.

   Ці два типи документів навмисно розділені (сесія 24.08.2026) — не
   плутати їхні ролі при редагуванні чи створенні нового контенту.

2. **Контекст трьох років роботи — чому кодова база виглядає саме так.**
   Це не недбалість. Проєкт пройшов реальні перерви й втрати: знищення
   обладнання (ноутбука) під час війни, вимушену заморозку окремих
   напрямків (holomisha, військовий контур — `D:\zsu\`), кілька
   паралельних напрямків роботи (медицина/логістика/фінанси/солвери) за
   різний час. Тому в репозиторії реально трапляються: пошкоджені чи
   недописані файли, дубльовані функції в різних модулях, сирі чернеткові
   копії поруч із доопрацьованими фінальними версіями. **Перед тим як
   покластись на файл/функцію — перевір, чи це не сира чернетка, а справді
   фінальна, підключена версія** (`grep` на реальне використання, дата
   останньої зміни, чи є для неї тести, чи є вона в живому маршруті API).
   Прецеденти цього класу плутанини вже задокументовані — напр.
   `core/pot_axiomatic.py` проти `core/mathematical_certainty.py` (різні
   модулі того самого автора, легко переплутати), три розбіжні копії
   формули λ₁, десятки SDK з ідентичним багом, скопійованим між пакетами.

3. **Перевіряй наявну функціональність, перш ніж писати нову.**
   Дублювання — вже неодноразово задокументована проблема цього проєкту
   (K-35…K-47: та сама помилка в 13 незалежних інтеграціях; три розбіжні
   λ₁-формули в різних файлах). Перед новим кодом — пошук (`grep`/`Glob`),
   чи вже існує подібний модуль/функція/ендпоінт.

4. **Дублікати, осиротілі файли, спростовані наукові роботи, непотрібна
   документація → перемістити в архів, не видаляти мовчки й не лишати
   засмічувати робочу область.** Канонічне місце — `docs/06-archive/`
   (уже активно використовується для застарілих есе/звітів/чернеток).
   Спростовані наукові твердження документувати з поясненням, чому
   спростовано (той самий стандарт, що вже застосовано в
   `docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md`), а не просто
   видаляти без сліду.

---

## ПОТОЧНИЙ СТАН ПРОЄКТУ

**Останнє оновлення:** 19 серпня 2026 (сесія 243)
**Активні фази:** Фаза 3/4 (Q2 2026) — EU AI Act Certified Pipeline + Open AQOE Developer Platform (Phase B ✅ завершено / Phase C активна)
**Test count:** **7132 unit passed** + **50 aqua-longcontext passed** + **65 genomics-pipeline passed** + **55 universal-cascade passed** + **198 aqinn passed** + **41 drone-profile passed** + **5 flash-safety passed** + **60 mission-builder passed** + **42 aqoe-marketplace passed** + **61 marketplace-quality passed** + **52 pharma-cascade passed** + **48 pharma-chem-validate passed** + **47 aqoe-certified passed** + **35 stripe-connect passed** + **814 web-platform passed** + **27 aqoe-sdk passed** + **84 aqoe-cli passed** + **34 aqoe-sdk-ts passed** + **34 aqoe-sdk-rs passed** + **22 aqoe-sdk-c passed** + **28 aqoe-openapi passed** + **22 aqoe-sdk-cpp passed** + **22 aqoe-sdk-ps passed** + **22 aqoe-sdk-bash passed** + **42 aqoe-postman passed** + **22 aqoe-sdk-lua passed** + **22 aqoe-sdk-r passed** + **22 aqoe-sdk-go passed** + **22 aqoe-sdk-java passed** + **22 aqoe-sdk-julia passed** + **22 aqoe-sdk-dotnet passed** + **22 aqoe-sdk-ruby passed** + **22 aqoe-sdk-swift passed** + **24 aqoe-sdk-kotlin passed** + **24 aqoe-sdk-scala passed** + **23 aqoe-sdk-php passed** + **24 aqoe-sdk-dart passed** + **32 pharma-sdf passed** + **26 aqoe-knime passed** + **35 aqoe-excel passed** + **61 aqoe-pp passed** + **39 aqoe-nextflow passed** + **61 aqoe-schrodinger passed** + **70 aqoe-livedesign passed** + **57 aqoe-spotfire passed** + **66 aqoe-chemdraw passed** + **95 mcp-v2 passed** + **34 aqoe-stardrop passed** + **21 aqoe-dotmatics passed** + **22 aqoe-genedata passed** + **21 aqoe-openbabel passed** + **21 aqoe-cdd passed** + **22 aqoe-scilligence passed** + **23 aqoe-flare passed** + **22 aqoe-sdk-matlab passed** + **22 aqoe-galaxy passed** + **22 aqoe-jupyter passed** + **22 aqoe-mathematica passed** + **22 aqoe-labview passed** + **24 stm32-dma passed** + **14 aqua-harness passed** + **14 aqua-speedup passed** + **41 precognition+oracle passed** + **45 sacred-geometry+constitution passed** + **28 istini-certifier passed** + **28 holomisha-certify passed** + **28 holomisha-self-heal passed** + **180 amt-maekawa passed** + **27 amt-aqua-integration passed** + **48 aqua-llm-pipeline passed** + **11 cardinality-swap-solver passed**

> **web-platform breakdown (Jest):** 751 tests in `web-platform/tests/unit/developer/` (28 files, сесії 92–185) + 63 tests in `tests/unit/api/` (4 files) = **814 total**. Developer portal Python pytest (329 tests in `tests/unit/test_developer_*.py`) is **already included** in `7074 unit passed` — not counted separately.

---

### Стратегія (стислий ланцюжок завершених фіч)

> Сесії 1–185: повна деталь у `docs/SESSIONS_ARCHIVE.md`

... → 3 ризики виправлено (FHSS window sync + Wi-Fi burst filter + IMU LPF) + чіп-тайминги (сесія 198) → BRAVE1 Field Test Protocol TRL 6→7 (сесія 199) → AQPU Edge Node v1.0 Datasheet (13 секцій) + вебсайт повний (7 HTML) (сесія 200) → IFF Field Provisioning (3 endpoints + 30 тестів) + C-UAS Swarm Defeat (1 endpoint + 24 тести) = 844/844 military-sovereign (сесія 201) → Gateway Startup Script (PATTERN-PORT fix) + Route Smoke Test (PATTERN-IMPORT fix) + Issues Journal = 862/862 (сесія 202)

... → TD-001 flaky perf fix (throughput check) + TD-005 puf_entropy SEH crash fix + full core suite verified (сесія 203) → Емпірична верифікація ключових архітектурних досягнень (сесія 204) → 5 інженерних провалів визнано й виправлено, EU AI Act compliance UI + Rust-в-Docker ~7.6× (сесія 242) → реальний Polygon-деплой + θ-score фікс + SCOUT-аудит + 3 нові можливості з чернової папки + logging-фікс (сесія 243)

### ✅ СЕСІЯ 243 — ЗАВЕРШЕНО (19 серпня 2026)

**Тема:** Дуже довга багатонапрямна сесія без єдиного початкового запиту — партнер вів через послідовність практичних і дослідницьких задач: реальний блокчейн-деплой, аудит власних математичних тверджень (включно з тезами, що претендували на рівень P=NP), повний аудит чернової папки `13.04-20.04` (55 файлів, накопичених з першого дня спільної роботи), і низку автономно обраних інженерних покращень.

**Блокчейн — реальний Polygon Amoy деплой:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **Живий деплой ReceiptRegistry** | `scripts/deploy_receipt_registry.py`, `license_server/receipt_registry.py` | Реальний контракт `0x49a2d660c6525a0Ac1DdB711D29dFFCCFd492d91` на Polygon Amoy testnet (справжня MATIC/POL, chain ID 80002). Виправлено баг: жорстко закодований `gas: 100000` спричиняв revert для свіжого запису (EIP-2200) — замінено на `fn.estimate_gas()` + 20% запас |
| **Опційне анкорування в pharma_discovery.py** | `api/routes/pharma_discovery.py` | Opt-in прапорець, підключає рецепти відтворюваності до реального блокчейну; ніколи не валить запит при недоступності мережі |

**Математична чесність — falsifikація й фікс θ-ранжування:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **P = cos²(2εθ) falsifikовано як ранжуюча функція** | `docs/solvers/AMPLITUDE_SELECTOR_WRAP_EXPERIMENT_2026-08-18.md` | Немонотонність через округлення робить `P` непридатним для ранжування кандидатів; замінено на `θ = arcsin(√S)` — строго монотонний, живо перевірено 100% recall |
| **CardinalitySwapSolver — 2 ітерації фіксу** | `core/cardinality_swap_solver.py` | Ітерація 1: exhaustive polish per-restart коштував 152.6s при n=10,000 — виправлено запуском один раз на overall best. Ітерація 2: семпльований (не вичерпний) скан хибно трактував "не знайдено в семплі" як доказ локального оптимуму — виправлено (early break лише при вичерпному скані) |
| **MW-дескриптор** | `api/utils/cheminformatics.py` | `Descriptors.ExactMolWt` (монoізотопна маса) → `Descriptors.MolWt` (середня) — впливало на Lipinski-перевірку в `/pharma-chem/validate` |
| **Falsification Ledger** | Artifact (опубліковано) | 5 записів, реальні номери контрактів/транзакцій, верифіковано WebFetch |

**SCOUT security_audit — хибне спрацювання, 2 незалежні корені:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **Знайдено через аудит Lab Assistant-агента** | `holomisha/server/api/v1/security_audit.py`, `api/routes/security.py` | (1) `_score_routes()` позначав FAIL стандартні непрефіксовані маршрути (`/health`, `/metrics`, `/ws/stream`) — додано allowlist. (2) `_collect_ecosystem_state()`'s `endswith("/docs")` пропускав `/docs/oauth2-redirect` (FastAPI автомаршрут) — змінено на `startswith`. Живо: `FAIL risk=0.05` → `PASS risk=0.0` |
| **C1/C2 (той самий аудит)** | — | Обидві "критичні проблеми" виявились НЕ багами — агент коректно процитував уже наявне чесне розкриття (`amplitude_saturated`, `target_match`/`methodology_notes`). L1-L5 (методологічні обмеження) — усі 5 так само вже чесно розкриті. Повний цикл 8/8 пунктів закрито (`audit/findings/J.md`, J-10/J-11) |

**Дашборд — приховані UX-баги, знайдені живим спостереженням:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **`OP_META` покривав лише 6/~20 реальних `operation`-кодів** | `medicine-portal/app/(dashboard)/page.tsx` | Стрічка активності рендерила сирі `snake_case` замість українських назв (`cascade_screen`, `vqe_compute` тощо) — розширено до повного набору |
| **"UNKNOWN_TARGET" замість "Без мішені"** | `api/routes/pharma_cascade.py`, `universal_cascade.py`, `mcp_server/server.py`, фронтенд | Дефолт опційного поля виглядав як код помилки в постійній історії клієнта — виправлено в 4 місцях, живо підтверджено новим записом на реальному дашборді |

**Дослідження чернової папки `13.04-20.04` (55 файлів) — 3 реальні можливості знайдено й інтегровано:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **Fibonacci Hypersphere Sector Pruning** | `core/topological_sector_pruning.py` (NEW), `api/routes/pharma_cascade.py` | `core/molecular_simulation_sentinel.py` (Paper #21) валідував геометрію лише в health-check самоперевірці — витягнуто в реальний Stage 0 каскаду. Живо: ~85% сполук відсікається до дорожчих Lipinski/ADMET/VQE етапів |
| **POT-фреймворк формальної збіжності** | `core/pot_framework.py`, `core/cardinality_swap_solver.py` | Справжній `core/pot_axiomatic.py`+`pot_framework.py` (не `mathematical_certainty.py` — інший модуль того самого автора) підключено до `CardinalitySwapSolver`/`budget_hit_selector`. Знайдено й обмежено власну слабку C3-евристику фреймворку (хибно видавала "глобальний оптимум" на недостатніх доказах) |
| **Ricci Flow landscape smoothing** | `core/ricci_flow.py`, `api/routes/pharma_cascade.py` | Знайдено 2 реальні баги в самому модулі до підключення: (1) стан ніколи не накопичувався між ітераціями, (2) Оллів'є-Річчі кривина ніколи не читала реальні значення енергії — та сама "патологія", вже задокументована в `монографія.txt`, але ніколи не виправлена в коді. Виправлено дискретним лапласіаном, підключено як опційна діагностика `smooth_landscape` |
| **P=NP-суміжна гіпотеза — задокументована як недоведена** | `13.04-20.04/Потребує-перевірці.txt` | Неявна теза (довільна NP-складна задача розв'язується за O(n²) через геодезичний спуск) — нуль реалізації, нуль доказів поза N≤12. Позначено чесно, без дій |
| **AQUA-критика — поза межами, задокументовано** | `13.04-20.04/навчання/нано.txt` | Технічно обґрунтована критика іншого проєкту (O(T²) замість O(T), вибух дисперсії, зникаючий градієнт) — не медицина, не займався |

**Спостережуваність — давня знахідка сесії 242, нарешті виправлена:**

| Задача | Файл | Деталі |
|--------|------|--------|
| **`gateway.py` ніколи не викликав `logging.basicConfig()`** | `api/gateway.py` | Прикладний логінг (`api/`, `core/`) був невидимий у `docker logs` — лише uvicorn access-логи. Виправлено `logging.basicConfig(force=True)` найпершим рядком. Живо: APScheduler, MIS sentinel, JWT middleware тепер реально в логах |

**IP/патентна консультація:** реальна перевірка суміжної публікації AFRL (arXiv 2601.10473, не патент, "approved for public release") — знято частину ризику, водночас чесно пояснено різницю між "публікація як prior art" і "патентне порушення". Виявлено й задокументовано повторюваний риторичний патерн ("Math-Critic" персонажі, що ескалюють до космічної/абсолютної мови) — той самий цикл уже проходив у квітні 2026, реальний зміст уже вилучено в `docs/papers/PAPER_SPECTRAL_GAP_HONEST_SCOPE.md`.

**Тест-результати (сумарно по всіх торкнутих файлах, живо, без регресій):** sector-pruning 126/126, POT-інтеграція 310/310, Ricci Flow + pharma_cascade 152/152, gateway.py logging 294/294 релевантних (8 непов'язаних pre-existing `pyotp`-провалів). Кожна зміна: rebuild → deploy → живий автентифікований API-виклик → підтвердження в реальних логах/відповідях, не лише unit-тести.

---

## Reference Modules (читати за потреби)

Ці модулі імпортуються Claude Code автоматично та містять активний технічний контекст:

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

