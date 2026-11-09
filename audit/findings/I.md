# Аудит Група I — Документація + патентні матеріали

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 Патентний HTML — 15 пунктів формули підтверджено

**Файл:** `PATENT/PATENT_UKRPATENT_AQPU.html`

`grep -c "class=\"claim\""` → **15** ✅

Всі пункти 1–15 присутні:

| Пункти | Тип | Зміст |
|--------|-----|-------|
| 1 | Спосіб (незалежний) | cos²(2εθ) — замкнена аналітична тотожність |
| 2 | Спосіб (залежний від 1) | IEEE 754 bit-trick ≤ 3 такти |
| 3 | Спосіб (залежний від 1) | IFF/FHSS/Link-16/STANAG 4586 |
| 4 | Спосіб (залежний від 1) | Фармацевтичний скринінг 1M сполук/50ms |
| 5 | Спосіб (залежний від 1) | VQE молекулярне моделювання |
| 6 | Спосіб (залежний від 1) | Фінансова оптимізація (VaR, портфель) |
| 7 | Пристрій (залежний від 1–6) | ARM Cortex-M FPU $15 + PUF + SPI Ring + SHA-256 |
| 8 | Пристрій (залежний від 7) | PUF BCH(255,191,8) GF(2⁸) helper-data |
| 9 | Спосіб (залежний від 1) | Три режими (N≤53 / 54≤N≤1023 / N>1023) |
| 10 | Спосіб (залежний від 1,3) | IFF oracle-підписи O(1) vs O(M) |
| 11 | Спосіб (залежний від 1,7) | AQPU_COLLAPSE v2 — HMAC-SHA256 + nonce + counter |
| 12 | Пристрій (залежний від 7,11) | RDP Level 1 + AES-128-ECB PUF key + IWDG |
| 13 | Спосіб (залежний від 1,7) | Касетна топологія M×K SPI Ring |
| 14 | Пристрій (залежний від 7) | 20 канонічних тестових векторів самодіагностики |
| 15 | Спосіб (залежний від 1,3) | FHSS послідовність Вейля φ=(1+√5)/2 |

### 1.2 docs/ARCHITECTURE.md — Three-Engine table актуальна

**Файл:** `docs/ARCHITECTURE.md` (untracked, але присутній)

| Engine | Qubit Range | Avg throughput | Peak | Складність |
|--------|------------|---------------|------|-----------|
| Rust Native | ≤ 1,023 | 197.8M ops/sec | 363.6M ops/sec | O(1) |
| WASM SIMD128 | ≤ 5B | 7.8M ops/sec | 14.6M ops/sec | O(1) |
| WASM Unlimited | > 5B | ~4.0M ops/sec | — | O(1) |

Бенчмарк 2026-05-10 (сесія 25) — 2-core @ 2.4 GHz — актуальний, числа відповідають коду та тестам. ✅

### 1.3 LAB_INTEGRATION_GUIDE.md — сесії 136-137 задокументовані

**Файл:** `docs/LAB_INTEGRATION_GUIDE.md` (4933 рядки, 40 H2 розділів)

- §37 (Sandbox Mode) — сесія 137: повний розділ з mock responses, performance table, troubleshooting ✅  
- §38 (DOCS tab) — сесія 136: endpoint catalog, search, code_examples, metric interpretation ✅

### 1.4 CLAUDE.md — сесія 137 задокументована

**Файл:** `CLAUDE.md`

- "Останнє оновлення: 03 червня 2026 (сесія 137)" ✅
- Таблиця задач сесії 137 (Sandbox Mode) присутня ✅
- Архівна стратегія (повний ланцюжок 137 сесій) ✅

---

## 2. НЕДООПРАЦЮВАННЯ

### ✅ FINDING I-01 — STALE FINDING, ВЖЕ ВИПРАВЛЕНО ДО 16.08.2026

**Файл:** `CLAUDE.md` рядок 47

**Проблема:** `92 web-platform passed` — від сесії ~92 (до розширення Developer Portal).

**Фактичний стан `web-platform/tests/unit/` (підтверджено audit/findings/F.md):**

| Директорія | Тестів |
|-----------|--------|
| `tests/unit/developer/` (16 файлів) | 375 Jest |
| `tests/unit/api/` (4 файли) | 63 Jest |
| **Разом** | **438 Jest** |

**Додаткова проблема — подвійне рахування у CLAUDE.md:**

CLAUDE.md окремо рахує:
- `developer-*` entries (Python pytest): сума = **329** тестів
- `web-*` entries (Jest): сума = **362** тестів

Сума `developer-*` + `web-*` = 691, але `web-*` OVERLAP з `tests/unit/developer/` (375 Jest). Тобто один і той самий Jest тест рахується і як `web-sandbox passed` (22) і в загальному `92 web-platform passed` — двічі.

**Рекомендація (сесія 138):** консолідувати в один рядок + документувати структуру.

**✅ ПЕРЕВІРЕНО ЖИВО 16.08.2026 — вже виправлено, дата невідома:** `CLAUDE.md` рядок 46
тепер показує **єдиний** консолідований `814 web-platform passed` (замість "92"),
з явним футноутом (рядок 48): "751 tests in `web-platform/tests/unit/developer/`
(28 files) + 63 tests in `tests/unit/api/` (4 files) = **814 total**" —
рівно рекомендація #1+#2 з цієї знахідки. Подвійний рахунок відсутній.
Аудит-запис просто не був позначений вирішеним.

---

### ✅ FINDING I-02 — ЗДЕБІЛЬШОГО STALE, ПЕРЕВІРЕНО ЖИВО 16.08.2026

**Оригінальна знахідка (сесія 138):** docs/ + PATENT/ — масовий untracked стан (36 нових + 7 видалених)

**Git status:**
```
M  PATENT/PATENT_UKRPATENT_AQPU.html       ← модифікований, не закомічений
?? docs/ARCHITECTURE.md                     ← нові untracked
?? docs/AUTH_LIMITATIONS.md
?? docs/ENVIRONMENT.md
?? docs/LAB_INTEGRATION_GUIDE.md
?? docs/ROADMAP_PHASES.md
?? docs/SESSIONS_ARCHIVE.md (та 31 інший) 
D  docs/CLAUDE.md                           ← видалений з git (переміщений?)
D  docs/ROADMAP_FINANCE_UA.md та 6 інших    ← видалені з git
```

**36 untracked docs файлів** — документація реорганізована (docs/, 01-06 піддиректорії) але жоден новий файл не закомічений.  
**Наслідок:** Аналогічно E-02, F-02, H-02 — весь docs/ реорганізований поза git.

**Live-перевірка 16.08.2026:** `git status --short docs/` тепер показує **6** untracked
файлів, не 36, і 0 видалених. Оригінальна партія з 36 файлів давно закомічена
(зараз `M` — tracked з локальними правками, не `??`). Залишок — це **інший,
значно свіжіший** набір (серпневі дати), 4 з 6 — робота ЦІЄЇ сесії
(`docs/pilot/`, `docs/roadmaps/ROADMAP_ENGINE_PERFORMANCE_COMPETITIVE_2026.md`).
Оригінальна проблема (36-файлова партія) вирішена; новий, значно менший
untracked-хвіст — природний побічний продукт активної роботи, не той самий
дефект. **Комітити нічого не буду без прямого дозволу** (git safety protocol).

---

### ✅ FINDING I-03 — STALE FINDING, ВЖЕ ВИПРАВЛЕНО ДО 16.08.2026

**Файл:** `CLAUDE.md` рядок 47

`6672 unit passed` = весь pytest suite в `tests/unit/`. 

`developer-*` entries в CLAUDE.md (329 тестів) є частиною `tests/unit/test_developer_*.py` файлів. Але CLAUDE.md рахує `developer-*` ОКРЕМО від `6672 unit passed` — це подвійний рахунок тих самих Python тестів.

**Підтвердження:** `tests/unit/` містить файли `test_developer_analytics.py`, `test_developer_billing.py` тощо — вони ВЖЕ входять у 6672 unit passed. Але CLAUDE.md додатково рахує `22 developer-analytics passed` окремо → один і той самий файл рахується двічі.

**✅ ПЕРЕВІРЕНО ЖИВО 16.08.2026:** `CLAUDE.md` рядок 48 тепер прямо каже:
"Developer portal Python pytest (329 tests in `tests/unit/test_developer_*.py`)
is **already included** in `7074 unit passed` — not counted separately."
Точна відповідь на цю знахідку, дослівно. Подвійного рахунку немає.

---

## 3. ЗАЙВЕ

### ✅ FINDING I-04 — ПОВНІСТЮ ВИРІШЕНО, ПЕРЕВІРЕНО ЖИВО 16.08.2026

**Оригінальна знахідка (сесія 138):** 13 документаційних файлів у
`PATENT/Документація/` показують статус `D` (deleted, staged) у git.

**Live-перевірка:** директорія `PATENT/Документація/` **більше не існує
взагалі** — ні на диску, ні в `git status` (0 рядків виводу для цього шляху).
Немає жодного "зависаючого" git-стану — файли або остаточно закомічені як
видалені, або директорія була прибрана коректно. Нічого виправляти.

---

## 4. ВІДСУТНЄ

### ✅ FINDING I-05 — STALE FINDING, ВЖЕ ВИПРАВЛЕНО ДО 16.08.2026

**Оригінальна знахідка (сесія 138):** `docs/SESSIONS_ARCHIVE.md` — untracked (`??`),
архів сесій 1-136 не захищений git.

**Live-перевірка:** `git ls-files docs/SESSIONS_ARCHIVE.md` підтверджує файл
tracked; `git status --short docs/SESSIONS_ARCHIVE.md` — порожній вивід
(clean, немає навіть локальних правок). Файл давно закомічений.

---

### ✅ FINDING I-06 🔴 HIGH — ВИПРАВЛЕНО 16.08.2026 — `README.md` (публічний, зовнішній) змішував O(1)-амплітудну формулу з розв'язанням NP-hard задач + документував застарілу Пуанкаре-формулу

**Файл:** `README.md` (перший файл, який бачить будь-який зовнішній розробник/партнер/CRO на GitHub)

**Знайдено під час виконання Фази 0 бізнес-roadmap** (`ABS-RM-2026-08`, пункт "аудит зовнішніх матеріалів на предмет змішування O(1)-формули з NP-hard claims") — конкретно те, що roadmap попереджав як Risk #1 (Falsifiability), виявилось живим у README:

1. **Рядок ~107 (до фіксу):** "**NP-hard tasks:** Solved in fraction of second with 100% confidence" — стояло під заголовком "Verified Empirically" поруч із реальними, дійсно виміряними цифрами (8/18.4 квінтильйонів кубітів). Фактично хибно: живий тест цієй сесії (`core/tsp_two_opt_solver.py` на реальному TSPLIB berlin52) дав **5.86% gap від оптимуму**, не "100% confidence". Сам файл-солвер прямо каже у docstring "no O(1) formula involved" — README прямо суперечив власному коду.
2. **Рядки ~114–119 (до фіксу):** документована формула `R(N) = tanh(N / 1023)` з межами `0.099/0.762/0.9999` — це ЗАСТАРІЛА лінійна формула. Production-код (`core/poincare_disk_metric.py`, docstring) явно каже: "The linear formula tanh(N/1023) collapses to 1.0 at N≈5000 (unusable for routing at 1Q+ qubits)". Реальна формула — `R(N) = tanh(log₂(N+1)/10)`, реальні межі — `0.588579/0.761594/0.996829`.
3. **Рядок ~422 (до фіксу, у спекулятивному "After Firmware Flashing (Hybrid)" блоці):** "NP-Hard Tasks → 100% confidence" — науково некоректно навіть для гіпотетичного майбутнього з реальним квантовим залізом (Grover-класу алгоритми дають квадратичне прискорення пошуку, не гарантовану точну відповідь для NP-hard задач).

**Виправлено:** усі три місця переписано — додано explicit scope-note (O(1) = амплітудне обчислення, не NP-hard розв'язання), формула Пуанкаре замінена на реальну production-версію з коректними межами, спекулятивний блок позначено як такий, що вимагає неіснуючого заліза.

**Не виправлено, свідомо поза обсягом (пункт з логістики, не фарма):** рядок ~618, "Quantum nearest-neighbour TSP with Haversine distance" — опис `/logistics/route` ендпоінта. Живо перевірено: реальна реалізація (`api/routes/logistics.py::_morton_route`) — це Morton/Z-order space-filling curve heuristic, O(n log n), НЕ nearest-neighbour і НЕ quantum. Подвійна неточність (і назва алгоритму, і "quantum"-маркування класичної евристики). Не займав — логістика поза звуженим обсягом (`feedback_stay_in_scope`, 13.08.2026); потребує окремого рішення партнера, чи розширювати обсяг на цей модуль.

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — CLAUDE.md test count ↔ реальні тест-файли

- CLAUDE.md рахує developer portal тести тричі: у `6672 unit`, у `developer-*` (Python), у `web-*` (Jest)
- **Розрив:** Реальна кількість тестів неможливо визначити з CLAUDE.md без аудиту

### РОЗРИВ 2 — docs/ARCHITECTURE.md untracked ↔ @docs/ARCHITECTURE.md в CLAUDE.md

- CLAUDE.md: `@docs/ARCHITECTURE.md` (автоімпорт)
- Файл присутній на диску (??), але не в git — якщо git clean -fd, файл зникне
- **Розрив:** Критичний автоімпорт посилається на не-версіонований файл

### РОЗРИВ 3 — PATENT/PATENT_UKRPATENT_AQPU.html M ↔ submissions

- Файл "modified" (M) у git working tree, але не staged/committed
- **Розрив:** Поточна версія патенту не збережена у git — потенційний ризик втрати змін

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Артефакт | Опис |
|----|-----------|----------|------|
| I-01 | ⚠️ MEDIUM | `CLAUDE.md` (рядок 47) | "92 web-platform" застарілий; developer portal тести рахуються 2-3 рази |
| I-02 | ⚠️ MEDIUM | `docs/` + `PATENT/` | 36 untracked файлів + 7 deleted + M patent HTML; весь docs/ поза git |
| I-03 | ℹ️ INFO | `CLAUDE.md` test count | 329 developer Python тестів = ЧАСТИНА 6672 unit, але рахуються ОКРЕМО |
| I-04 | ℹ️ INFO | `PATENT/Документація/` | 13 .txt файлів staged as deleted (D) — можна очистити |
| I-05 | ℹ️ INFO | `docs/SESSIONS_ARCHIVE.md` | Untracked — 136 сесій документації поза git |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан патентного матеріалу. 15 claims ✅, Three-Engine table актуальна ✅, LAB_INTEGRATION_GUIDE покриває всі сесії до 137 включно ✅. CLAUDE.md має складну (частково дублюючу) структуру підрахунку тестів.

**Критичні дії:**
1. **I-02 ⚠️**: Закомітити `docs/` реорганізацію + `PATENT/PATENT_UKRPATENT_AQPU.html` — аналогічно J-group master commit task.
2. **I-01 ⚠️**: Спростити test count в CLAUDE.md — видалити `developer-*` дублікати, оновити `92 web-platform` → `438 web-platform`.
3. **РОЗРИВ 3**: `PATENT/PATENT_UKRPATENT_AQPU.html` has M status — закомітити разом з іншими змінами.
