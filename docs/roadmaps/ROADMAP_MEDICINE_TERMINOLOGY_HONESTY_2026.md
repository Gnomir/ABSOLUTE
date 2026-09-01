# Дорожня карта: чесність "квантової" термінології в медичній екосистемі

**Створено:** 01.09.2026, за прямим запитом партнера ("прибрати з усієї
системи квантові згадки... плутанина призвела до лишніх та надмірних
робіт"). Уточнено в чаті: тільки медична екосистема; ця сесія —
**лише аудит + дорожня карта, без правок коду**. Повний контекст рішення
— `audit/findings/K.md` K-187.

---

## Найважливіша знахідка цієї сесії (не термінологія — реальний розрив документація↔код)

**`POST /pharma/vqe` (`api/routes/pharma.py:1781`)** — докстрінг
ендпоінта (видимий у Swagger `/docs` кожному зовнішньому розробнику, не
лише у вихідному коді) описує "VQE simulation using A.B.S.O.L.U.T.E.
amplitude amplification as the quantum ansatz optimizer", з формулами
градієнта через chain rule, "quantum circuit parameters", "Jordan-Wigner
mapping" тощо. **Реальна імплементація** (`engines/vita_engine.py::
compute_vqe()`, підтверджено власним докстрінгом сусіднього модуля
`pharma_vqe_universal.py:11-16`) — це **8-рядкова табульована таблиця
довідкових енергій за молекулярною формулою, БЕЗ жодних двоелектронних
інтегралів, БЕЗ гамільтоніана, БЕЗ реальної оптимізації**. Сам код чесний
на рівні внутрішніх коментарів (`vita_engine.py:631-655`: "HEURISTIC BOUNDS...
not a first-principles calculation"), але зовнішній, публічно видимий
докстрінг ендпоінта — ні. Це і є ймовірне джерело реальної "плутанини" —
не сама наявність слова "quantum", а розрив між тим, що обіцяє публічна
документація, і тим, що робить код.

**Паралельно існує другий, дійсно реальний VQE-пайплайн**
(`POST /pharma/vqe/universal/jobs`, `pharma_vqe_universal.py` →
`engines/universal_vqe_engine.py`) — справжній Hartree-Fock + UCCSD-VQE
на довільному SMILES. Термін "VQE" тут **точний і доречний** — не
плутати два ендпоінти між собою при виправленні.

**Рекомендація Фази 1 (найвищий пріоритет):** переписати докстрінг
`/pharma/vqe` (і будь-який відповідний UI-текст на `chem/page.tsx`, де
цей режим позначено "heuristic" лише в коментарі коду, не в самому
UI-лейблі для користувача) так, щоб зовнішній читач одразу бачив: це
табличний евристичний proxy, не VQE-оптимізація — без видалення
математично точних формул амплітудної ампліфікації, які реально й
чесно описують ІНШУ частину (O(1) ядро), не сам VQE.

**✅ ВИКОНАНО (K-188, 01.09.2026):** URL-рівнева колізія між реальним
VQE-пайплайном і евристичним усунена — `/pharma/vqe/universal/*` →
`/pharma/ab-initio-vqe/*` (старий шлях лишається робочим, прихований
зі схеми).

**✅ ВИКОНАНО (K-189, 01.09.2026):** докстрінг `/pharma/vqe` переписано
(перший абзац одразу каже "heuristic reference-energy proxy, NOT a
first-principles VQE computation" + посилання на реальний пайплайн);
`methodology_notes` у відповіді тепер завжди містить цей дисклеймер
(раніше — лише для молекул поза 8-записовою таблицею). Деталі:
`audit/findings/K.md` K-189.

---

## Два принципово різні класи "квантових" згадок — не змішувати

1. **A.B.S.O.L.U.T.E.-брендинг (Grover-похідний O(1)-рушій).** `qubits`,
   `quantum_engine`, `гровер`/`grover`, "quantum amplitude", `core/utils/
   grover_math`. Тут діє початковий запит партнера: точна математична
   атрибуція (сама формула `cos²(2εθ)`, її похідність від ампліфікації
   Гровера) — **лишається** (захищено `feedback_never_replace_core_formula`);
   вживання без контексту "не справжнє квантове залізо" поруч —
   потребує фіксу тексту (кошик B) або чесного API-аліасу (кошик C).

2. **Легітимна термінологія квантової ХІМІЇ (не квантових обчислень).**
   VQE (Variational Quantum Eigensolver — стандартна, загальновживана
   назва РЕАЛЬНОГО методу обчислювальної хімії, незалежно від того, чи
   рахує його справжнє квантове залізо, симулятор, чи класична
   апроксимація), Hartree-Fock, електронна структура, гамільтоніан,
   entanglement у фізичному сенсі багатоелектронної хвильової функції.
   **Це не бренд — це назва наукового методу.** Видаляти чи
   перейменовувати "VQE"/"Hartree-Fock" у `pharma_vqe_universal.py`
   (реальний ab initio пайплайн) було б науково хибним, не покращенням
   чесності. **Автоматична евристика цього аудиту (нижче) типово
   помилково кладе такі згадки в кошик B** — Фаза 1 повинна вручну
   виокремити їх у новий **кошик E ("легітимна наука, не чіпати")**
   під час реального виконання, а не покладатись на автоматичну мітку.

---

## Методологія цього проходу

Автоматизований grep + евристична класифікація
(`scripts/audit_quantum_terms.py`-подібний одноразовий скрипт, вихід
збережено як `experiments/` не потрібен — розхідний матеріал сесії) по
34 файлах медичної екосистеми (medicine-portal UI, `api/routes/pharma*.py`
+ `synthesis.py`/`ai_pipeline.py`, 4 pharma-суміжні `core/`-sentinel-и,
`mcp_server/server.py` — описи інструментів, які напряму бачить
LLM-викликач). **Дисертації/paper-документи (`docs/papers/`,
`docs/reports/`) свідомо поза цим проходом** — окремий, значно більший
шар, де наукова атрибуція домінує; Фаза 3 нижче.

Кошики (початкова евристична мітка, потребує ручного підтвердження
в Фазі 1, особливо межа B/E):

- **A** — точна атрибуція/технічний коментар, у контексті вже ясний.
- **B** — потенційно оманливе (UI-текст/докстрінг без диклеймера поруч)
  АБО легітимна quantum-chemistry термінологія, помилково зловлена
  тим самим патерном (потребує ручного розділення в Фазі 1).
- **C** — назва API-поля/параметра/константи (`qubits`, `quantum_engine`,
  `n_qubits_used`, `*_MAX_QUBITS` тощо) — кандидат на чесний аліас.
- **D** — уже має явний диклеймер у найближчому контексті (±2 рядки).

## Зведена таблиця (усі 34 файли, живий grep 01.09.2026)

**Разом: 345 згадок.** Із них 191 у "сирому" кошику B — після ручного
розділення B/E у Фазі 1 очікується, що суттєва частка (особливо
`core/molecular_screening.py` 24/26, `pharma_vqe_universal.py` 11/13,
значна частина `pharma_chem.py` 9/22) піде в E (легітимна хімія, не
чіпати), а не в реальний список правок.

| Файл | Хітів | A | B(сире) | C | D |
|---|---|---|---|---|---|
| `medicine-portal/app/(dashboard)/ask/page.tsx` | 7 | 0 | 3 | 4 | 0 |
| `medicine-portal/app/(dashboard)/assistant/page.tsx` | 2 | 1 | 1 | 0 | 0 |
| `medicine-portal/app/(dashboard)/billing/credits/page.tsx` | 3 | 0 | 3 | 0 | 0 |
| `medicine-portal/app/(dashboard)/billing/page.tsx` | 6 | 0 | 6 | 0 | 0 |
| `medicine-portal/app/(dashboard)/chem/page.tsx` | 17 | 0 | 13 | 4 | 0 |
| `medicine-portal/app/(dashboard)/compliance/page.tsx` | 7 | 0 | 7 | 0 | 0 |
| `medicine-portal/app/(dashboard)/discover/page.tsx` | 1 | 0 | 0 | 1 | 0 |
| `medicine-portal/app/(dashboard)/history/page.tsx` | 2 | 0 | 2 | 0 | 0 |
| `medicine-portal/app/(dashboard)/library/page.tsx` | 3 | 0 | 0 | 3 | 0 |
| `medicine-portal/app/(dashboard)/license/page.tsx` | 3 | 0 | 3 | 0 | 0 |
| `medicine-portal/app/(dashboard)/reports/page.tsx` | 4 | 0 | 4 | 0 | 0 |
| `medicine-portal/app/(dashboard)/screen/page.tsx` | 7 | 0 | 3 | 4 | 0 |
| `medicine-portal/app/(dashboard)/settings/page.tsx` | 2 | 0 | 2 | 0 | 0 |
| `medicine-portal/app/globals.css` | 3 | 0 | 1 | 2 | 0 |
| `medicine-portal/app/layout.tsx` | 1 | 0 | 1 | 0 | 0 |
| `medicine-portal/lib/api-client.test.ts` | 1 | 0 | 1 | 0 | 0 |
| `medicine-portal/lib/api-client.ts` | 1 | 1 | 0 | 0 | 0 |
| `medicine-portal/lib/services/billing-service.ts` | 2 | 0 | 2 | 0 | 0 |
| `medicine-portal/lib/services/license-service.ts` | 1 | 0 | 0 | 1 | 0 |
| `api/routes/pharma.py` | 125 | 20 | 56 | 46 | 3 |
| `api/routes/pharma_cascade.py` | 3 | 0 | 1 | 2 | 0 |
| `api/routes/pharma_chem.py` | 22 | 0 | 9 | 13 | 0 |
| `api/routes/pharma_chem_validate.py` | 3 | 0 | 2 | 1 | 0 |
| `api/routes/pharma_discovery.py` | 23 | 2 | 5 | 15 | 1 |
| `api/routes/pharma_library.py` | 3 | 0 | 1 | 2 | 0 |
| `api/routes/pharma_sdf.py` | 2 | 0 | 2 | 0 | 0 |
| `api/routes/pharma_vqe_universal.py` | 13 | 2 | 11 | 0 | 0 |
| `api/routes/synthesis.py` | 1 | 0 | 1 | 0 | 0 |
| `api/routes/ai_pipeline.py` | 10 | 0 | 2 | 6 | 2 |
| `core/molecular_screening.py` | 26 | 2 | 24 | 0 | 0 |
| `core/molecular_screening_sentinel.py` | 22 | 2 | 19 | 0 | 1 |
| `core/pharma_endpoint_health_sentinel.py` | 2 | 0 | 0 | 2 | 0 |
| `core/pharma_formula_invariant_sentinel.py` | 2 | 0 | 2 | 0 | 0 |
| `mcp_server/server.py` | 15 | 0 | 4 | 11 | 0 |
| **Разом (34 файли)** | **345** | **30** | **191** | **117** | **7** |

## Приклади класифікації (перевірено вручну, не лише евристикою)

| Місце | Кошик | Чому |
|---|---|---|
| `api/routes/pharma.py:1781-1819` (докстрінг `/pharma/vqe`) | **B, пріоритет 1** | Розрив документація↔код, деталь вище. |
| `api/routes/pharma.py:8` `Variational Quantum Eigensolver` (заголовок модуля) | **E** | Точна наукова назва методу. |
| `core/molecular_screening.py:3,17,22,34` (`Grover Technology`, `grover_math`) | **A/E** | Формула й посилання на `PAPER_TWO_GROVER_TECHNOLOGIES.md` — атрибуція, не бренд-оманливість. |
| `medicine-portal/.../screen/page.tsx` `quantum_engine` (рендериться користувачу) | **C** | Значення поля чесне (`"Rust Native"`/`"WASM SIMD128"`), назва JSON-ключа — ні. |
| `medicine-portal/.../license/page.tsx` `TIER_QUBIT_LABEL`, "MAX QUBITS" | **C** | UI-лейбл ліцензійного тіру, поруч немає диклеймера "не фізичні кубіти". |
| `api/routes/pharma_discovery.py:50` "Scientific basis (pure mathematics, no simulation)" | **D** | Зразок правильного стилю — звірятись з ним у Фазі 1. |
| `api/routes/pharma.py:60` `core.entanglement_necessity_oracle` | **B, потребує окремого читання коду** | Не перевірено цієї сесії, що саме модуль обчислює — перш ніж класифікувати як A/E чи B, треба прочитати сам `core/entanglement_necessity_oracle.py`. |

---

## Фазований план виконання (майбутні сесії)

### Фаза 1 — найвищий пріоритет, найменший ризик
1. ✅ Виправити докстрінг `/pharma/vqe` (K-189, 01.09.2026).
2. ✅ `core/entanglement_necessity_oracle.py` прочитано й класифіковано
   (01.09.2026): **кошик A/E, фікс не потрібен.** Модуль послідовно
   чесний за конструкцією — його мета саме "чи ця задача потребує
   квантового заліза" (ENI-метрика), і кожна класифікація явно каже
   "No quantum computer needed"/"Quantum NOT justified" тощо. Слова
   quantum/entanglement тут описують ПИТАННЯ, на яке відповідає
   модуль, не бренд самого A.B.S.O.L.U.T.E.
3. Вручну розділити "сирий кошик B" на реальний B (виправити) і E
   (легітимна хімія, залишити) — файл за файлом з таблиці вище,
   починаючи з найбільших (`pharma.py` 56, `molecular_screening.py` 24,
   `molecular_screening_sentinel.py` 19).
   **✅ Продовжено (K-190, 01.09.2026):** 4 найвидиміші докстрінги в
   `pharma.py` (`/pharma/screen`, `/pharma/admet`, `/pharma/fold`) +
   `GET /pharma/capabilities`'s `/pharma/vqe` запис виправлено вручну
   (не автоматичною евристикою).

   **Мануально перевірено й підтверджено ЧИСТИМИ (не потребують
   фіксу), 01.09.2026:**
   - `core/molecular_screening.py`, `core/molecular_screening_
     sentinel.py` — кошик A/E: увесь модуль — точна атрибуція формул
     до `PAPER_TWO_GROVER_TECHNOLOGIES.md`, немає жодної публічної
     заяви про квантове залізо; внутрішній algorithm-код, не
     докстрінг ендпоінта.
   - `mcp_server/server.py` — залишок після виправлення нема: 4
     "сирі B" виявились полем `qubits` (кошик C) + модульний заголовок
     "AQOE — Analytical Quantum Oracle Emulator" (усталений
     product-name на рівні всієї платформи, поза межами одноразового
     докстрінг-фіксу; лишити як є).
   - `api/routes/pharma_chem.py` — кошик C (поля) + вже чесний рядок
     на 386 ("Heuristic estimate using amplitude oracle, not ab initio
     quantum chemistry") + `pharma_chem.py:969` "quantum tunneling
     correction" — реальний фізичний термін (тунелювання в кінетиці
     реакцій), не бренд; кошик E.
   - `api/routes/pharma_discovery.py` — 5 "сирих B" виявились або
     внутрішніми коментарями (не публічний докстрінг), або вже мають
     дисклеймер у тому ж/наступному рядку (line 451 "quantum
     amplitude" → line 452 "Not a simulation" одразу поруч) — уже
     кошик D, зразок стилю K-190 і наслідувало.

   **✅ medicine-portal UI-тексти пройдено (K-191/K-192, 01.09.2026):**
   grep на буквально-видимі лейбли (не TS-поля) знайшов 6 місць
   всього по всьому `medicine-portal` — усі 6 виправлено (hover-
   tooltip, без зміни JSON-контракту): `chem/page.tsx` (2),
   `license/page.tsx` (1), `compliance/page.tsx` (2), `reports/
   page.tsx` (1). Свідомо не займано: `billing/credits/page.tsx`'s
   "QUANTUM CREDITS" (established billing-SKU бренд, окреме рішення,
   поза обсягом), і computation-footer рядки (`ask/page.tsx`,
   `screen/page.tsx` та інші) — там рендериться ЗНАЧЕННЯ поля
   (`"rust_native"` тощо), не слово "quantum", тож фіксувати нема що.

   **✅ Решта 7 файлів перевірено (K-193, 01.09.2026):**
   `pharma_cascade.py` (поле вже має чесний опис "AQOE dimensionality
   parameter" — зразок D), `pharma_chem_validate.py` (легітимна
   цитата "Modern Quantum Chemistry" підручника — E), `pharma_
   library.py`/`pharma_sdf.py` (лише поля — C), `pharma_formula_
   invariant_sentinel.py` (атрибуція до PAPER_TWO_GROVER_
   TECHNOLOGIES.md — A/E), `synthesis.py` (уже чесний коментар "No
   qubit-based license gate... not an O(1) amplitude computation" —
   D), `ai_pipeline.py` (приватна функція `_score_candidates()` з
   "quantum-inspired" у лапках — не публічний Swagger-докстрінг,
   нижчий пріоритет, залишено).

   **Фаза 1 повністю пройдена (усі 34 файли класифіковано вручну,
   01.09.2026).** Підсумок: з 345 початкових "сирих" хітів реальних
   публічних оманливих місць, що потребували текстового фіксу,
   виявилось лише ~10 (4 в `pharma.py`'s докстрінгах/capabilities +
   6 UI-лейблів) — решта розпалась на кошик C (назви полів, Фаза 2),
   E (легітимна наука/атрибуція) або вже мала дисклеймер (D).
4. Для кожного підтвердженого B — виправити текст (додати короткий
   диклеймер чи перефразувати), тим самим 4-рівневим live-циклом, що
   решта пайплайну (`docs/WORK_DISCIPLINE.md`).

### Фаза 2 — API-аліаси (кошик C, 117 кандидатів) — РОЗПОЧАТА
Додати чесні аліаси поруч зі старими полями, без ломки (підтверджено
партнером):
- `qubits_used` → `compute_dimensions_used`. ✅ **Зроблено для
  `pharma.py`** (K-194, 01.09.2026): `ScreenResponse`, `FoldResponse`,
  `VQEResponse`, `ADMETResponse`, `PhysChemResponse` — усі 5 нових
  адитивних полів заповнені й живо перевірені. `SelectivityScreenResponse`
  не має `qubits_used` взагалі (лише engine-аліас додано).
- `quantum_engine` → `compute_engine`. ✅ **Зроблено для `pharma.py`**
  (той самий коміт, усі 6 response-моделей включно з
  `SelectivityScreenResponse`).
- ✅ **`pharma_chem.py` зроблено (K-195, 01.09.2026):** 3 raw-dict
  відповіді (`analyze`/`compare`/`reaction`) отримали `compute_engine`
  ключ поруч зі старим `quantum_engine`. **Побічно знайдено й
  виправлено:** третій незалежний прояв K-189's "Accelerates VQE
  optimizer convergence" оманливої заяви, у `heuristic_note` цього
  файлу — K-190 пропустив його, прочитавши лише перший рядок
  багаторядкового тексту.
- **Перевірено й підтверджено, що НЕ потребують аліасу:**
  `pharma_discovery.py`, `pharma_cascade.py`, `pharma_library.py`,
  `ai_pipeline.py` — жодного response-поля з буквальною назвою
  `quantum_engine`/`qubits_used` (лише request-поле `qubits`, уже з
  чесним описом де перевірено). `pharma_sdf.py` — вже використовує
  нейтральну назву `"engine"` (не `"quantum_engine"`) у власній
  відповіді, лише ЧИТАЄ значення з upstream `quantum_engine`.
- **Ще не вирішено:** `mcp_server/server.py`'s власні JSON Schema для
  tool-параметра `qubits` (request-бік, не response) — окреме
  рішення: чи давати такий самий алiас на вхід, чи лишити лише
  вихідні поля.

**✅ K-196 (01.09.2026) — методологічна прогалина закрита:** увесь
початковий аудит (K-187) і мануальні перевірки використовували
латинський патерн `quantum|qubit|Grover|entangl`, пропустивши
кириличне "квант"/"кубіт". Кириличний re-scan усієї медичної
екосистеми знайшов лише 1 реальний B-хіт (`mcp_server/server.py`'s
`aqoe_compute` tool-опис — виправлено), решта — легітимна "Квантова
хімія (VQE)" фіча-назва в medicine-portal. **Ланцюжок K-187→K-196
(01.09.2026) вважається завершеним для медичної екосистеми** —
Фаза 1 повна, Фаза 2 покриває всі response-поля з буквальним
`quantum_engine`/`qubits_used`; лишається за бажанням: request-бічні
аліаси (mcp_server), пізніший файл-за-файлом розгляд `pharma_
discovery.py`/`ai_pipeline.py` для symmetричного request-аліасу
`qubits`→..., і Фаза 3 (дисертації, свідомо окремий більший прохід).
- `n_qubits_used`/`qubit_ceiling` (VQE-контекст) — окремо оцінити:
  можливо, лишаються як є (кошик E, легітимний VQE-параметр), а не
  переносяться в цю фазу — перевірити разом з Фазою 1.
- Оновити `medicine-portal` й `mcp_server/server.py` на нові аліаси
  (з fallback на старі поля для сумісності), regression-тести на
  обидва поля одночасно.

### Фаза 3 — дисертації/paper-документи
`docs/papers/`, `docs/reports/` — свідомо не сканувалось цієї сесії.
Значно більший обсяг, наукова атрибуція (Grover, VQE, амплітудна
ампліфікація) там ще домінантніша й доречніша — окремий, ретельніший
прохід, не механічне перенесення тієї самої евристики.

---

## Не зроблено цієї сесії (явно, за домовленістю з партнером)

- Жодних правок `api/routes/*.py`, `medicine-portal/*.tsx`, `core/*.py`.
- Жодного перейменування API-полів.
- `core/grover_approx.py`, `api/routes/_engine_shared.py` та інша
  платформо-спільна інфраструктура (використовується logistics/
  finance/defense/government модулями теж) — поза межами "медична
  екосистема", окреме рішення партнера, якщо колись розширювати.
- `core/entanglement_necessity_oracle.py` — виявлено, не прочитано.
